from collections.abc import Callable, Generator
from unittest.mock import MagicMock

import pytest
from src.persistence.engine.redis.client.queue.redis_queue_client import (
    RedisQueueClient,
)
from src.persistence.engine.redis.driver.redis_driver import RedisDriver

# @pytest.fixture(scope="function")
# def queue_client(
#     redis_driver_factory: Callable[..., RedisDriver],
# ) -> Generator[RedisQueueClient]:
#     """Provide an initialized RedisQueueClient backed by an isolated FakeRedis driver."""
#     driver = redis_driver_factory(decode_responses=True, ssl=False, db=0)
#     driver.init_pool()
#
#     # FakeRedis returns RESP2 list format for XREADGROUP
#     # whereas true Redis returns response in RESP3.
#     # adapt it to RESP3 dict format.
#     original_xreadgroup = driver.redis_client.xreadgroup
#
#     def _resp3_xreadgroup(*args: object, **kwargs: object) -> object:
#         raw = original_xreadgroup(*args, **kwargs)
#         if isinstance(raw, list):
#             return {stream: [entries] for stream, entries in raw}
#         return raw
#
#     driver.redis_client.xreadgroup = _resp3_xreadgroup  # type: ignore[method-assign]
#
#     client = RedisQueueClient(
#         driver=driver,
#         pending_key="soc:test:pending",
#         done_key="soc:test:done",
#         max_done_history=2,
#     )
#     client.initialize()
#     yield client
#     client._driver.flush_db()
#     client.close()

STREAM_COMMANDS = (
    "xgroup_create",
    "xinfo_groups",
    "xadd",
    "xlen",
    "xreadgroup",
    "xrange",
    "xack",
    "xdel",
)


@pytest.fixture(scope="function")
def queue_client(
    redis_driver_factory: Callable[..., RedisDriver],
    mocker,
) -> Generator[RedisQueueClient]:
    """
    Provide a RedisQueueClient backed by FakeRedis with mocked Stream (x*) commands.

    Note:
        FakeRedis reliably handles standard Redis primitives (Lists, Keys, DB lifecycle)
        used for the done history, but lags behind Redis 7+ on RESP3 Stream formats
        and Consumer Group lag metrics. Patching only the Stream commands keeps the
        setup lightweight and realistic without monkey-patching FakeRedis internals.
    """
    driver = redis_driver_factory(decode_responses=True, ssl=False, db=0)
    driver.init_pool()

    stream_mocks: dict[str, MagicMock] = {}
    for cmd in STREAM_COMMANDS:
        mock_cmd = MagicMock()
        stream_mocks[cmd] = mock_cmd
        mocker.patch.object(driver.redis_client, cmd, mock_cmd)

    original_pipeline = driver.redis_client.pipeline

    def _pipeline_with_mocked_streams(*args: object, **kwargs: object) -> object:
        pipe = original_pipeline(*args, **kwargs)
        for index, mocked_command in stream_mocks.items():
            mocker.patch.object(pipe, index, mocked_command)
        return pipe

    mocker.patch.object(
        driver.redis_client,
        "pipeline",
        side_effect=_pipeline_with_mocked_streams,
    )

    client = RedisQueueClient(
        driver=driver,
        pending_key="soc:test:pending",
        done_key="soc:test:done",
        max_done_history=2,
    )
    client.initialize()
    driver.redis_client.xgroup_create.reset_mock()  # type: ignore[attr-defined]
    driver.redis_client.xinfo_groups.reset_mock()  # type: ignore[attr-defined]
    yield client
    client._driver.flush_db()
    client.close()
