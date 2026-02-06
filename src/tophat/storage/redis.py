"""Redis storage backend implementation."""

from typing import Optional

import redis


class RedisStorage:
    """Redis-based storage backend."""

    def __init__(self, url: str = "redis://localhost:6379") -> None:
        """Initialize Redis connection.

        Args:
            url: Redis connection URL.
        """
        self._client = redis.from_url(url, decode_responses=False)
        self._pubsub_client = redis.from_url(url, decode_responses=True)

    def put(self, key: str, data: bytes, ttl: int = 3600) -> None:
        """Store data with TTL.

        Args:
            key: Unique identifier for the data.
            data: Binary data to store.
            ttl: Time-to-live in seconds.
        """
        self._client.setex(key, ttl, data)

    def get(self, key: str) -> Optional[bytes]:
        """Retrieve data by key.

        Args:
            key: Unique identifier for the data.

        Returns:
            The stored data, or None if not found.
        """
        result = self._client.get(key)
        if result is None:
            return None
        return bytes(result) if not isinstance(result, bytes) else result

    def delete(self, key: str) -> None:
        """Delete data by key.

        Args:
            key: Unique identifier for the data.
        """
        self._client.delete(key)

    def exists(self, key: str) -> bool:
        """Check if key exists.

        Args:
            key: Unique identifier to check.

        Returns:
            True if the key exists, False otherwise.
        """
        return bool(self._client.exists(key))

    def lpush(self, key: str, data: bytes, ttl: int = 3600) -> None:
        """Push data to the left of a list.

        Args:
            key: List key.
            data: Binary data to push.
            ttl: Time-to-live in seconds.
        """
        self._client.lpush(key, data)
        self._client.expire(key, ttl)

    def rpop(self, key: str) -> Optional[bytes]:
        """Pop data from the right of a list.

        Args:
            key: List key.

        Returns:
            The popped data, or None if list is empty.
        """
        result = self._client.rpop(key)
        if result is None:
            return None
        return bytes(result) if not isinstance(result, bytes) else result

    def llen(self, key: str) -> int:
        """Get the length of a list.

        Args:
            key: List key.

        Returns:
            Length of the list.
        """
        return self._client.llen(key)

    def publish(self, channel: str, message: str) -> None:
        """Publish a message to a channel.

        Args:
            channel: Channel name.
            message: Message to publish.
        """
        self._pubsub_client.publish(channel, message)

    def subscribe(self, channel: str):
        """Subscribe to a channel.

        Args:
            channel: Channel name.

        Returns:
            A pubsub object that can be iterated for messages.
        """
        pubsub = self._pubsub_client.pubsub()
        pubsub.subscribe(channel)
        return pubsub

    def close(self) -> None:
        """Close the Redis connections."""
        self._client.close()
        self._pubsub_client.close()
