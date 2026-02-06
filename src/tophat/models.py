"""Data models for TopHat."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal, Optional
import json


@dataclass
class TransferMetadata:
    """Metadata for a transfer."""

    type: Literal["file", "directory", "clipboard"]
    total_size: int
    original_size: int
    chunk_count: int
    checksum: str
    filename: Optional[str] = None
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    delete_on_read: bool = False
    encrypted: bool = False

    def to_json(self) -> bytes:
        """Serialize to JSON bytes."""
        return json.dumps(
            {
                "type": self.type,
                "filename": self.filename,
                "total_size": self.total_size,
                "original_size": self.original_size,
                "chunk_count": self.chunk_count,
                "created_at": self.created_at,
                "checksum": self.checksum,
                "delete_on_read": self.delete_on_read,
                "encrypted": self.encrypted,
            }
        ).encode("utf-8")

    @classmethod
    def from_json(cls, data: bytes) -> "TransferMetadata":
        """Deserialize from JSON bytes."""
        obj = json.loads(data.decode("utf-8"))
        return cls(
            type=obj["type"],
            filename=obj.get("filename"),
            total_size=obj["total_size"],
            original_size=obj["original_size"],
            chunk_count=obj["chunk_count"],
            created_at=obj["created_at"],
            checksum=obj["checksum"],
            delete_on_read=obj.get("delete_on_read", False),
            encrypted=obj.get("encrypted", False),
        )


@dataclass
class Session:
    """Session for persistent collaboration."""

    id: str
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    peer_a_id: str = ""
    peer_b_id: Optional[str] = None

    def to_json(self) -> bytes:
        """Serialize to JSON bytes."""
        return json.dumps(
            {
                "id": self.id,
                "created_at": self.created_at,
                "peer_a_id": self.peer_a_id,
                "peer_b_id": self.peer_b_id,
            }
        ).encode("utf-8")

    @classmethod
    def from_json(cls, data: bytes) -> "Session":
        """Deserialize from JSON bytes."""
        obj = json.loads(data.decode("utf-8"))
        return cls(
            id=obj["id"],
            created_at=obj["created_at"],
            peer_a_id=obj["peer_a_id"],
            peer_b_id=obj.get("peer_b_id"),
        )
