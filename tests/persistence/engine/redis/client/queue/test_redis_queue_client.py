import logging
from typing import Any, cast
from unittest.mock import MagicMock, patch

import pytest
from src.persistence.engine.redis.client.queue.redis_queue_client import (
    RedisQueueClient,
)
from src.persistence.engine.redis.driver.redis_driver import RedisDriver


def _stream_mock(queue_client: RedisQueueClient, command: str) -> MagicMock:
    """Helper returning the mocked stream command on the underlying Redis client."""
    return cast(MagicMock, getattr(queue_client._driver.redis_client, command))


# ---------------------------------------------------------------------------
# Init consumer group
# ---------------------------------------------------------------------------
def test_queue_client_initialize_creates_stream_and_group(
    queue_client: RedisQueueClient,
    caplog,
) -> None:
    """Create the pending stream and consumer group when the stream does not exist."""
    with caplog.at_level(logging.INFO):
        queue_client.initialize()

    _stream_mock(queue_client, "xinfo_groups").assert_not_called()
    _stream_mock(queue_client, "xgroup_create").assert_called_once_with(
        name="soc:test:pending",
        groupname="workers",
        id="0",
        mkstream=True,
    )
    assert "Created consumer group 'workers' on 'soc:test:pending'." in caplog.messages


def test_queue_client_initialize_is_idempotent(
    queue_client: RedisQueueClient,
    caplog,
) -> None:
    """Skip xgroup_create when the consumer group already exists on the stream."""
    queue_client._driver.redis_client.set("soc:test:pending", "placeholder")
    _stream_mock(queue_client, "xinfo_groups").return_value = [{"name": "workers"}]

    with caplog.at_level(logging.INFO):
        queue_client.initialize()

    _stream_mock(queue_client, "xgroup_create").assert_not_called()
    assert (
        "Consumer group 'workers' already exists on 'soc:test:pending'."
        in caplog.messages
    )


def test_queue_client_initialize_adds_new_group_on_existing_stream(
    queue_client: RedisQueueClient,
    caplog,
) -> None:
    """Create consumer group when the stream exists with other groups only."""
    queue_client._driver.redis_client.set("soc:test:pending", "placeholder")
    _stream_mock(queue_client, "xinfo_groups").return_value = [
        {"name": "other-workers"}
    ]

    with caplog.at_level(logging.INFO):
        queue_client.initialize()

    _stream_mock(queue_client, "xgroup_create").assert_called_once_with(
        name="soc:test:pending",
        groupname="workers",
        id="0",
        mkstream=True,
    )
    assert "Created consumer group 'workers' on 'soc:test:pending'." in caplog.messages


# ---------------------------------------------------------------------------
# Enqueue (add jobs to queue)
# ---------------------------------------------------------------------------
def test_queue_client_enqueue(queue_client: RedisQueueClient) -> None:
    """Append job to the pending stream via pipeline and return an integer length."""
    result = queue_client.enqueue("job-1")

    assert isinstance(result, int)
    _stream_mock(queue_client, "xadd").assert_called_once_with(
        name="soc:test:pending",
        fields={"job_id": "job-1"},
    )
    _stream_mock(queue_client, "xlen").assert_called_once_with("soc:test:pending")


@pytest.mark.parametrize(
    "failing_method",
    ["xadd", "xlen", "execute"],
)
def test_queue_client_enqueue_exception(
    mocker,
    queue_client: RedisQueueClient,
    caplog,
    failing_method: str,
) -> None:
    """Log error and re-raise when xadd, xlen, or pipeline execute fails on enqueue."""
    if failing_method == "execute":
        mocker.patch(
            "redis.client.Pipeline.execute",
            side_effect=Exception("Mocked exception"),
        )
    else:
        _stream_mock(queue_client, failing_method).side_effect = Exception(
            "Mocked exception"
        )

    with pytest.raises(Exception, match="Mocked exception"):
        queue_client.enqueue("job-1")

    assert (
        "Queue client error while enqueuing job 'job-1': Mocked exception"
        in caplog.messages
    )


# ---------------------------------------------------------------------------
# Dequeue (remove jobs from queue FIFO order)
# ---------------------------------------------------------------------------
def test_queue_client_dequeue_fifo(queue_client: RedisQueueClient) -> None:
    """Claim the oldest unread job in FIFO order and track its message ID in _inflight."""
    xreadgroup_mock = _stream_mock(queue_client, "xreadgroup")
    xreadgroup_mock.side_effect = [
        {"soc:test:pending": [[("1700000000000-0", {"job_id": "job-1"})]]},
        {"soc:test:pending": [[("1700000000001-0", {"job_id": "job-2"})]]},
        {},
    ]

    assert queue_client.dequeue() == "job-1"
    assert queue_client._inflight == {"job-1": "1700000000000-0"}

    assert queue_client.dequeue() == "job-2"
    assert queue_client._inflight == {
        "job-1": "1700000000000-0",
        "job-2": "1700000000001-0",
    }

    assert queue_client.dequeue() is None
    xreadgroup_mock.assert_called_with(
        groupname="workers",
        consumername=queue_client._consumer_name,
        streams={"soc:test:pending": ">"},
        count=1,
    )


def test_queue_client_dequeue_empty(queue_client: RedisQueueClient) -> None:
    """Return None and leave _inflight untouched when the pending stream is empty."""
    _stream_mock(queue_client, "xreadgroup").return_value = {}

    assert queue_client.dequeue() is None
    assert queue_client._inflight == {}


@pytest.mark.parametrize(
    "target_attr",
    ["xreadgroup", "_extract_first_entry"],
)
def test_queue_client_dequeue_exception(
    mocker,
    queue_client: RedisQueueClient,
    caplog,
    target_attr: str,
) -> None:
    """Log error and re-raise when xreadgroup or entry parsing fails on dequeue."""
    if target_attr == "xreadgroup":
        _stream_mock(queue_client, "xreadgroup").side_effect = Exception(
            "Mocked exception"
        )
    else:
        mocker.patch.object(
            queue_client,
            "_extract_first_entry",
            side_effect=Exception("Mocked exception"),
        )

    with pytest.raises(Exception, match="Mocked exception"):
        queue_client.dequeue()

    assert (
        "Queue client error while dequeuing from 'soc:test:pending': Mocked exception"
        in caplog.messages
    )


# ---------------------------------------------------------------------------
# Mark done (delete job from "pending list" and local cache inflight,
# and push the job to the "done list")
# ---------------------------------------------------------------------------
def test_queue_client_mark_done_and_trim(
    queue_client: RedisQueueClient,
) -> None:
    """Acknowledge in-flight jobs, record them newest-first, and cap to max_done_history."""
    queue_client._inflight["job-1"] = "1700000000000-0"

    assert queue_client.mark_done("job-1") == 1
    assert "job-1" not in queue_client._inflight
    _stream_mock(queue_client, "xack").assert_called_once_with(
        "soc:test:pending", "workers", "1700000000000-0"
    )
    _stream_mock(queue_client, "xdel").assert_called_once_with(
        "soc:test:pending", "1700000000000-0"
    )

    assert queue_client.mark_done("job-2") == 2
    assert queue_client.mark_done("job-3") == 2

    assert queue_client.get_done() == ["job-3", "job-2"]


def test_queue_client_mark_done_not_inflight(
    queue_client: RedisQueueClient,
) -> None:
    """Record job in done history even if it is not currently tracked in _inflight.
    Mostly for observability. What this job is doing here ??"""
    assert queue_client.mark_done("job-orphan") == 1
    assert queue_client.get_done() == ["job-orphan"]
    _stream_mock(queue_client, "xack").assert_not_called()
    _stream_mock(queue_client, "xdel").assert_not_called()


@pytest.mark.parametrize(
    "target_method",
    ["_acknowledge_pending", "_record_done"],
)
def test_queue_client_mark_done_exception(
    mocker,
    queue_client: RedisQueueClient,
    caplog,
    target_method: str,
) -> None:
    """Log error and re-raise when acknowledging or recording done fails."""
    mocker.patch.object(
        queue_client,
        target_method,
        side_effect=Exception("Mocked exception"),
    )

    with pytest.raises(Exception, match="Mocked exception"):
        queue_client.mark_done("job-1")

    assert (
        "Queue client error while marking job 'job-1' as done: Mocked exception"
        in caplog.messages
    )


# ---------------------------------------------------------------------------
# Pending size (number of jobs currently waiting into the queue)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("groups_payload", "expected_size"),
    [
        ([{"name": "other-group", "lag": 10}, {"name": "workers", "lag": 3}], 3),
        ([{"name": "workers", "lag": 0}], 0),
        ([{"name": "workers", "lag": -1}], 0),
        ([{"name": "workers", "lag": None}], 0),
        ([{"name": "other-group", "lag": 5}], 0),
        ([], 0),
    ],
)
def test_queue_client_pending_size(
    queue_client: RedisQueueClient,
    groups_payload: list[dict[str, Any]],
    expected_size: int,
) -> None:
    """Return non-negative lag for the configured consumer group or 0 if absent."""
    xinfo_mock = _stream_mock(queue_client, "xinfo_groups")
    xinfo_mock.return_value = groups_payload

    assert queue_client.pending_size() == expected_size
    xinfo_mock.assert_called_once_with("soc:test:pending")


def test_queue_client_pending_size_exception(
    queue_client: RedisQueueClient,
    caplog,
) -> None:
    """Log error and re-raise when xinfo_groups fails on pending_size."""
    _stream_mock(queue_client, "xinfo_groups").side_effect = Exception(
        "Mocked exception"
    )

    with pytest.raises(Exception, match="Mocked exception"):
        queue_client.pending_size()

    assert (
        "Queue client error while reading pending size: Mocked exception"
        in caplog.messages
    )


# ---------------------------------------------------------------------------
# Get pending jobs
# ---------------------------------------------------------------------------
def test_queue_client_get_pending(queue_client: RedisQueueClient) -> None:
    """Return pending job IDs in FIFO order from xrange and ignore malformed entries."""
    xrange_mock = _stream_mock(queue_client, "xrange")
    xrange_mock.return_value = [
        ("1700000000000-0", {"job_id": "job-1"}),
        ("1700000000001-0", {"unexpected": "ignored"}),
        ("1700000000002-0", {"job_id": "job-2"}),
    ]

    result = queue_client.get_pending()

    assert result == ["job-1", "job-2"]
    xrange_mock.assert_called_once_with(
        "soc:test:pending",
        min="-",
        max="+",
    )


def test_queue_client_get_pending_empty(queue_client: RedisQueueClient) -> None:
    """Return an empty list when the pending stream contains no entries."""
    _stream_mock(queue_client, "xrange").return_value = []
    assert queue_client.get_pending() == []


def test_queue_client_get_pending_exception(
    queue_client: RedisQueueClient,
    caplog,
) -> None:
    """Log error and re-raise when xrange fails on get_pending."""
    _stream_mock(queue_client, "xrange").side_effect = Exception("Mocked exception")

    with pytest.raises(Exception, match="Mocked exception"):
        queue_client.get_pending()

    assert (
        "Queue client error while listing pending jobs: Mocked exception"
        in caplog.messages
    )


# ---------------------------------------------------------------------------
# Get done jobs
# ---------------------------------------------------------------------------
def test_queue_client_get_done(queue_client: RedisQueueClient) -> None:
    """Return completed job identifiers in most-recent-first order."""
    assert queue_client.get_done() == []

    queue_client.mark_done("job-1")
    queue_client.mark_done("job-2")

    assert queue_client.get_done() == ["job-2", "job-1"]


def test_queue_client_get_done_exception(
    mocker,
    queue_client: RedisQueueClient,
    caplog,
) -> None:
    """Log error and re-raise when lrange fails on get_done."""
    mocker.patch(
        "redis.commands.core.ListCommands.lrange",
        side_effect=Exception("Mocked exception"),
    )

    with pytest.raises(Exception, match="Mocked exception"):
        queue_client.get_done()

    assert (
        "Queue client error while listing done jobs: Mocked exception"
        in caplog.messages
    )


# ---------------------------------------------------------------------------
# Extract first entry (private method),
# get the first pointer of the first job in FIFO queue related to a specific hash
# ---------------------------------------------------------------------------
def test_queue_client_extract_first_entry_valid_resp3(
    queue_client: RedisQueueClient,
) -> None:
    """Extract and stringify the first (msg_id, job_id) pair from a RESP3 payload."""
    resp3_payload = {
        "soc:test:pending": [
            [
                ("1700000000000-0", {"job_id": "job-42"}),
                ("1700000000001-0", {"job_id": "job-43"}),
            ]
        ]
    }

    assert queue_client._extract_first_entry(resp3_payload) == (
        "1700000000000-0",
        "job-42",
    )


@pytest.mark.parametrize(
    "invalid_payload",
    [
        None,
        {},
        {"other:stream": [[("1700000000000-0", {"job_id": "job-1"})]]},
        {"soc:test:pending": [[]]},
        {"soc:test:pending": [[("1700000000000-0", {"unexpected_field": "val"})]]},
    ],
)
def test_queue_client_extract_first_entry_invalid_or_empty(
    queue_client: RedisQueueClient,
    invalid_payload: object,
) -> None:
    """Return None when response is empty, missing stream key, or lacks job_id."""
    assert queue_client._extract_first_entry(invalid_payload) is None


# ---------------------------------------------------------------------------
# Acknowledge pending
# ---------------------------------------------------------------------------
def test_queue_client_acknowledge_pending_inflight(
    queue_client: RedisQueueClient,
) -> None:
    """Pop msg_id from _inflight and execute XACK + XDEL on the pending stream."""
    queue_client._inflight["job-1"] = "1700000000000-0"

    queue_client._acknowledge_pending("job-1")

    assert "job-1" not in queue_client._inflight
    _stream_mock(queue_client, "xack").assert_called_once_with(
        "soc:test:pending", "workers", "1700000000000-0"
    )
    _stream_mock(queue_client, "xdel").assert_called_once_with(
        "soc:test:pending", "1700000000000-0"
    )


def test_queue_client_acknowledge_pending_noop_when_not_inflight(
    queue_client: RedisQueueClient,
) -> None:
    """Skip stream XACK/XDEL commands when job_id is not tracked in _inflight."""
    queue_client._acknowledge_pending("unknown-job")

    _stream_mock(queue_client, "xack").assert_not_called()
    _stream_mock(queue_client, "xdel").assert_not_called()


@pytest.mark.parametrize(
    "failing_method",
    ["xack", "xdel", "execute"],
)
def test_queue_client_acknowledge_pending_exception(
    mocker,
    queue_client: RedisQueueClient,
    failing_method: str,
) -> None:
    """Propagate pipeline errors when acknowledging or deleting a pending message."""
    queue_client._inflight["job-1"] = "1700000000000-0"

    if failing_method == "execute":
        mocker.patch(
            "redis.client.Pipeline.execute",
            side_effect=Exception("Mocked exception"),
        )
    else:
        _stream_mock(queue_client, failing_method).side_effect = Exception(
            "Mocked exception"
        )

    with pytest.raises(Exception, match="Mocked exception"):
        queue_client._acknowledge_pending("job-1")


# ---------------------------------------------------------------------------
# Record done
# ---------------------------------------------------------------------------
def test_queue_client_record_done_pushes_and_trims(
    queue_client: RedisQueueClient,
) -> None:
    """Push completed jobs newest-first, cap to max_done_history, and return list length."""
    assert queue_client._record_done("job-1") == 1
    assert queue_client._record_done("job-2") == 2
    assert queue_client._record_done("job-3") == 2

    assert queue_client.get_done() == ["job-3", "job-2"]


@pytest.mark.parametrize(
    "target_method",
    [
        "redis.commands.core.ListCommands.lpush",
        "redis.commands.core.ListCommands.ltrim",
        "redis.commands.core.ListCommands.llen",
        "redis.client.Pipeline.execute",
    ],
)
def test_queue_client_record_done_exception(
    mocker,
    queue_client: RedisQueueClient,
    target_method: str,
) -> None:
    """Propagate pipeline errors when recording a completed job."""
    mocker.patch(
        target_method,
        side_effect=Exception("Mocked exception"),
    )

    with pytest.raises(Exception, match="Mocked exception"):
        queue_client._record_done("job-1")


# ---------------------------------------------------------------------------
# Driver methods call
# ---------------------------------------------------------------------------
def test_queue_client_health_delegates_to_driver(
    queue_client: RedisQueueClient,
) -> None:
    """Verify health() delegates directly to the underlying driver."""
    with patch.object(RedisDriver, "health", return_value=True) as mock_health:
        assert queue_client.health() is True
        mock_health.assert_called_once()


def test_queue_client_close_delegates_to_driver(
    queue_client: RedisQueueClient,
) -> None:
    """Verify close() delegates connection pool shutdown directly to the underlying driver."""
    with patch.object(RedisDriver, "close") as mock_close:
        queue_client.close()
        mock_close.assert_called_once()
