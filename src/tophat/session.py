"""Session manager for persistent collaboration mode."""

import json
import threading
import uuid
from pathlib import Path
from typing import Callable, Optional

from tophat.codec import CompositeCodec, CompressionCodec
from tophat.codegen import generate_code
from tophat.models import Session, TransferMetadata
from tophat.storage.base import StorageBackend
from tophat.transfer import TransferManager
from tophat.utils.clipboard import get_clipboard, set_clipboard


class SessionManager:
    """Manages persistent collaboration sessions between two peers."""

    def __init__(
        self,
        storage: StorageBackend,
        ttl: int = 3600,
    ) -> None:
        """Initialize the session manager.

        Args:
            storage: Storage backend to use.
            ttl: Time-to-live for session data in seconds.
        """
        self._storage = storage
        self._ttl = ttl
        self._transfer = TransferManager(storage, ttl)
        self._session: Optional[Session] = None
        self._peer_id: Optional[str] = None
        self._pubsub = None
        self._listener_thread: Optional[threading.Thread] = None
        self._running = False
        self._on_clipboard: Optional[Callable[[str], None]] = None
        self._on_file: Optional[Callable[[str], None]] = None

    @property
    def session(self) -> Optional[Session]:
        """Get the current session."""
        return self._session

    @property
    def peer_id(self) -> Optional[str]:
        """Get our peer ID."""
        return self._peer_id

    def create(
        self,
        on_peer_joined: Optional[Callable[[], None]] = None,
        on_clipboard: Optional[Callable[[str], None]] = None,
        on_file: Optional[Callable[[str], None]] = None,
    ) -> str:
        """Create a new session.

        Args:
            on_peer_joined: Callback when peer joins.
            on_clipboard: Callback when clipboard is received.
            on_file: Callback when file notification is received.

        Returns:
            The session code.
        """
        session_id = generate_code()
        self._peer_id = str(uuid.uuid4())
        self._on_clipboard = on_clipboard
        self._on_file = on_file

        self._session = Session(
            id=session_id,
            peer_a_id=self._peer_id,
        )

        # Store session metadata
        meta_key = f"session:{session_id}:meta"
        self._storage.put(meta_key, self._session.to_json(), self._ttl)

        # Subscribe to pubsub channel
        channel = f"session:{session_id}:pubsub"
        self._pubsub = self._storage.subscribe(channel)

        # Start listener thread
        self._running = True
        self._listener_thread = threading.Thread(
            target=self._listen,
            args=(on_peer_joined,),
            daemon=True,
        )
        self._listener_thread.start()

        return session_id

    def join(
        self,
        session_id: str,
        on_clipboard: Optional[Callable[[str], None]] = None,
        on_file: Optional[Callable[[str], None]] = None,
    ) -> bool:
        """Join an existing session.

        Args:
            session_id: The session code to join.
            on_clipboard: Callback when clipboard is received.
            on_file: Callback when file notification is received.

        Returns:
            True if joined successfully, False otherwise.
        """
        meta_key = f"session:{session_id}:meta"
        meta_data = self._storage.get(meta_key)

        if meta_data is None:
            return False

        self._session = Session.from_json(meta_data)
        self._peer_id = str(uuid.uuid4())
        self._on_clipboard = on_clipboard
        self._on_file = on_file

        # Update session with peer B
        self._session.peer_b_id = self._peer_id
        self._storage.put(meta_key, self._session.to_json(), self._ttl)

        # Subscribe to pubsub channel
        channel = f"session:{session_id}:pubsub"
        self._pubsub = self._storage.subscribe(channel)

        # Publish joined event
        self._storage.publish(channel, json.dumps({"event": "joined", "peer": self._peer_id}))

        # Start listener thread
        self._running = True
        self._listener_thread = threading.Thread(
            target=self._listen,
            args=(None,),
            daemon=True,
        )
        self._listener_thread.start()

        return True

    def send_clipboard(self) -> None:
        """Send current clipboard content to the session.

        The other peer will receive it automatically via pubsub.
        """
        if not self._session:
            raise RuntimeError("No active session")

        content = get_clipboard()
        data = content.encode("utf-8")

        # Compress the content
        codec = CompositeCodec(CompressionCodec())
        encoded = codec.encode(data)

        # Store in session clipboard key
        clip_key = f"session:{self._session.id}:clipboard"
        self._storage.put(clip_key, encoded, self._ttl)

        # Notify via pubsub
        channel = f"session:{self._session.id}:pubsub"
        self._storage.publish(
            channel,
            json.dumps({"event": "clipboard", "peer": self._peer_id}),
        )

    def send_file(self, path: Path) -> str:
        """Send a file to the session queue.

        Args:
            path: Path to the file or directory.

        Returns:
            The transfer code for this file.
        """
        if not self._session:
            raise RuntimeError("No active session")

        # Determine which queue to use based on our peer ID
        if self._peer_id == self._session.peer_a_id:
            queue_key = f"session:{self._session.id}:files:a"
        else:
            queue_key = f"session:{self._session.id}:files:b"

        # Create a transfer code for this file
        if path.is_dir():
            code = self._transfer.send_directory(path)
        else:
            code = self._transfer.send_file(path)

        # Add to queue
        queue_item = json.dumps({"code": code, "filename": path.name}).encode("utf-8")
        self._storage.lpush(queue_key, queue_item, self._ttl)

        # Notify via pubsub
        channel = f"session:{self._session.id}:pubsub"
        self._storage.publish(
            channel,
            json.dumps({"event": "file", "peer": self._peer_id, "filename": path.name}),
        )

        return code

    def receive_file(self, destination: Optional[Path] = None) -> Optional[Path]:
        """Receive the next file from the session queue.

        Args:
            destination: Where to save the file.

        Returns:
            Path to the received file, or None if queue is empty.
        """
        if not self._session:
            raise RuntimeError("No active session")

        # Determine which queue to pop from (the other peer's queue)
        if self._peer_id == self._session.peer_a_id:
            queue_key = f"session:{self._session.id}:files:b"
        else:
            queue_key = f"session:{self._session.id}:files:a"

        item = self._storage.rpop(queue_key)
        if item is None:
            return None

        queue_data = json.loads(item.decode("utf-8"))
        code = queue_data["code"]

        result = self._transfer.receive(code, destination)
        if isinstance(result, Path):
            return result
        return None

    def get_pending_count(self) -> int:
        """Get the number of pending files in the queue.

        Returns:
            Number of pending files.
        """
        if not self._session:
            return 0

        # Check the other peer's queue
        if self._peer_id == self._session.peer_a_id:
            queue_key = f"session:{self._session.id}:files:b"
        else:
            queue_key = f"session:{self._session.id}:files:a"

        return self._storage.llen(queue_key)

    def end(self) -> None:
        """End the current session."""
        self._running = False

        # Close pubsub connection to unblock the listener thread
        if self._pubsub:
            try:
                self._pubsub.close()
            except Exception:
                pass
            self._pubsub = None

        # Wait for listener thread to finish
        if self._listener_thread and self._listener_thread.is_alive():
            self._listener_thread.join(timeout=1.0)
        self._listener_thread = None

        self._session = None
        self._peer_id = None

    def _listen(self, on_peer_joined: Optional[Callable[[], None]]) -> None:
        """Listen for pubsub messages.

        Args:
            on_peer_joined: Callback when peer joins (for session creator).
        """
        if not self._pubsub:
            return

        try:
            for message in self._pubsub.listen():
                if not self._running:
                    break

                if message["type"] != "message":
                    continue

                try:
                    data = json.loads(message["data"])
                    event = data.get("event")
                    peer = data.get("peer")

                    # Ignore our own messages
                    if peer == self._peer_id:
                        continue

                    if event == "joined" and on_peer_joined:
                        # Refresh session metadata
                        meta_key = f"session:{self._session.id}:meta"
                        meta_data = self._storage.get(meta_key)
                        if meta_data:
                            self._session = Session.from_json(meta_data)
                        on_peer_joined()

                    elif event == "clipboard" and self._on_clipboard:
                        # Receive clipboard content
                        clip_key = f"session:{self._session.id}:clipboard"
                        encoded = self._storage.get(clip_key)
                        if encoded:
                            codec = CompositeCodec(CompressionCodec())
                            content = codec.decode(encoded).decode("utf-8")
                            set_clipboard(content)
                            self._on_clipboard(content)

                    elif event == "file" and self._on_file:
                        filename = data.get("filename", "unknown")
                        self._on_file(filename)

                except (json.JSONDecodeError, KeyError):
                    continue
        except Exception:
            # Connection closed, exit gracefully
            pass
