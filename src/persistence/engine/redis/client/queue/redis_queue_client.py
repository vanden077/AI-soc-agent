import logging
import os
from typing import Any, cast

from src.persistence.engine.redis.driver.redis_driver import RedisDriver
from src.persistence.interfaces.i_queue_engine import IQueueEngine

logger = logging.getLogger(__name__)


class RedisQueueClient(IQueueEngine):
    """
    Redis client for FIFO background job queuing (Streams) and completion tracking (List) in RESP3.
    """

    def __init__(
        self,
        driver: RedisDriver,
        pending_key: str,
        done_key: str,
        max_done_history: int = 100,
        consumer_group: str = "workers",
        consumer_name: str | None = None,
    ) -> None:
        self._driver = driver
        self._pending_key = pending_key
        self._done_key = done_key
        self._max_done_history = max_done_history
        self._consumer_group = consumer_group
        self._consumer_name = consumer_name or os.getenv("HOSTNAME", "default-worker")
        self._inflight: dict[str, str] = {}

    def initialize(self) -> None:
        """Create the pending stream and its consumer group idempotently at startup."""
        client = self._driver.redis_client
        if client.exists(self._pending_key):
            existing_groups = cast(
                list[dict[Any, Any]], client.xinfo_groups(self._pending_key)
            )
            if any(
                group.get("name") == self._consumer_group for group in existing_groups
            ):
                logger.info(
                    f"Consumer group '{self._consumer_group}' already exists on '{self._pending_key}'."
                )
                return

        client.xgroup_create(
            name=self._pending_key,
            groupname=self._consumer_group,
            id="0",
            mkstream=True,
        )
        logger.info(
            f"Created consumer group '{self._consumer_group}' on '{self._pending_key}'."
        )

    def enqueue(self, job_id: str) -> int:
        """Append a job ID to the pending stream and return the updated queue size."""
        try:
            pipe = self._driver.redis_client.pipeline(transaction=False)
            pipe.xadd(name=self._pending_key, fields={"job_id": job_id})
            pipe.xlen(self._pending_key)
            results = pipe.execute()
            return int(results[1]) if len(results) > 1 else 0
        except Exception as err:
            logger.error(f"Queue client error while enqueuing job '{job_id}': {err}")
            raise

    def dequeue(self) -> str | None:
        """Claim the next unread job from the stream and track its message ID in-flight."""
        try:
            response = self._driver.redis_client.xreadgroup(
                groupname=self._consumer_group,
                consumername=self._consumer_name,
                streams={self._pending_key: ">"},
                count=1,
            )
            entry = self._extract_first_entry(response)
            if not entry:
                return None

            msg_id, job_id = entry
            self._inflight[job_id] = msg_id
            return job_id
        except Exception as err:
            logger.error(
                f"Queue client error while dequeuing from '{self._pending_key}': {err}"
            )
            raise

    def mark_done(self, job_id: str) -> int:
        """Acknowledge the job in the pending stream and record it in the done history."""
        try:
            self._acknowledge_pending(job_id)
            return self._record_done(job_id)
        except Exception as err:
            logger.error(
                f"Queue client error while marking job '{job_id}' as done: {err}"
            )
            raise

    def pending_size(self) -> int:
        """Return the number of unread jobs waiting in the stream (excluding in-flight jobs)."""
        try:
            groups = cast(
                list[dict[Any, Any]],
                self._driver.redis_client.xinfo_groups(self._pending_key),
            )
            for group in groups:
                if group.get("name") == self._consumer_group:
                    lag = group.get("lag")
                    # redis return -1 if stream is empty or if lag is unknown
                    return max(0, int(lag)) if lag is not None else 0
            return 0
        except Exception as err:
            logger.error(f"Queue client error while reading pending size: {err}")
            raise

    def get_pending(self) -> list[str]:
        """Return all pending job keys in FIFO order."""
        try:
            raw_entries = self._driver.redis_client.xrange(
                self._pending_key, min="-", max="+"
            )
            entries = cast(list[tuple[Any, dict[Any, Any]]], raw_entries)
            return [
                str(fields["job_id"]) for _, fields in entries if "job_id" in fields
            ]
        except Exception as err:
            logger.error(f"Queue client error while listing pending jobs: {err}")
            raise

    def get_done(self) -> list[str]:
        """Return all completed job keys (most recent first)."""
        try:
            items = self._driver.redis_client.lrange(self._done_key, 0, -1)
            return [str(item) for item in items]
        except Exception as err:
            logger.error(f"Queue client error while listing done jobs: {err}")
            raise

    def _extract_first_entry(self, response: Any) -> tuple[str, str] | None:
        """Parse the first (msg_id, job_id) pair from a XREADGROUP response."""
        if not response or self._pending_key not in response:
            return None

        entries = response[self._pending_key][0]
        if not entries:
            return None

        msg_id, fields = entries[0]
        job_id = fields.get("job_id")
        return (str(msg_id), str(job_id)) if job_id is not None else None

    def _acknowledge_pending(self, job_id: str) -> None:
        """Acknowledge and delete the in-flight message from the pending stream."""
        msg_id = self._inflight.pop(job_id, None)
        if not msg_id:
            return

        pipe = self._driver.redis_client.pipeline(transaction=False)
        pipe.xack(self._pending_key, self._consumer_group, msg_id)
        pipe.xdel(self._pending_key, msg_id)
        pipe.execute()

    def _record_done(self, job_id: str) -> int:
        """Push the completed job ID to the capped done list and return the updated count."""
        pipe = self._driver.redis_client.pipeline(transaction=False)
        pipe.lpush(self._done_key, job_id)
        pipe.ltrim(self._done_key, 0, self._max_done_history - 1)
        pipe.llen(self._done_key)
        results = pipe.execute()
        return int(results[2]) if len(results) > 2 else 0

    def health(self) -> bool:
        """Checks whether the underlying queue broker connection is healthy."""
        return self._driver.health()

    def close(self) -> None:
        """Gracefully releases underlying queue broker connections."""
        self._driver.close()
