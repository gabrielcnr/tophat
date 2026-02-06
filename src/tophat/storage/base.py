"""Abstract storage backend protocol."""

from typing import Optional, Protocol, runtime_checkable


@runtime_checkable
class StorageBackend(Protocol):
    """Protocol for storage backends."""

    def put(self, key: str, data: bytes, ttl: int = 3600) -> None:
        """Store data with TTL (default 1 hour).

        Args:
            key: Unique identifier for the data.
            data: Binary data to store.
            ttl: Time-to-live in seconds.
        """
        ...

    def get(self, key: str) -> Optional[bytes]:
        """Retrieve data by key.

        Args:
            key: Unique identifier for the data.

        Returns:
            The stored data, or None if not found.
        """
        ...

    def delete(self, key: str) -> None:
        """Delete data by key.

        Args:
            key: Unique identifier for the data.
        """
        ...

    def exists(self, key: str) -> bool:
        """Check if key exists.

        Args:
            key: Unique identifier to check.

        Returns:
            True if the key exists, False otherwise.
        """
        ...

    def lpush(self, key: str, data: bytes, ttl: int = 3600) -> None:
        """Push data to the left of a list.

        Args:
            key: List key.
            data: Binary data to push.
            ttl: Time-to-live in seconds.
        """
        ...

    def rpop(self, key: str) -> Optional[bytes]:
        """Pop data from the right of a list.

        Args:
            key: List key.

        Returns:
            The popped data, or None if list is empty.
        """
        ...

    def llen(self, key: str) -> int:
        """Get the length of a list.

        Args:
            key: List key.

        Returns:
            Length of the list.
        """
        ...

    def publish(self, channel: str, message: str) -> None:
        """Publish a message to a channel.

        Args:
            channel: Channel name.
            message: Message to publish.
        """
        ...

    def subscribe(self, channel: str):
        """Subscribe to a channel.

        Args:
            channel: Channel name.

        Returns:
            A pubsub object that can be iterated for messages.
        """
        ...
