"""Storage backends for TopHat."""

from tophat.storage.base import StorageBackend
from tophat.storage.redis import RedisStorage

__all__ = ["StorageBackend", "RedisStorage"]
