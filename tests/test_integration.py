"""Integration tests for TopHat - requires Redis running on localhost:6379."""

import tempfile
import threading
import time
from pathlib import Path

import pytest

from tophat.session import SessionManager
from tophat.storage.redis import RedisStorage
from tophat.transfer import TransferManager


def redis_available() -> bool:
    """Check if Redis is available."""
    try:
        storage = RedisStorage()
        storage._client.ping()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not redis_available(),
    reason="Redis not available on localhost:6379",
)


class TestOneShot:
    """Test one-shot transfer mode."""

    def setup_method(self):
        self.storage = RedisStorage()
        self.transfer = TransferManager(self.storage, ttl=60)

    def teardown_method(self):
        self.storage.close()

    def test_file_transfer(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create source file
            src = tmpdir / "source.txt"
            src.write_text("Hello, World!")

            # Send
            code = self.transfer.send_file(src)
            assert code

            # Receive
            dest = tmpdir / "dest"
            dest.mkdir()
            result = self.transfer.receive(code, dest)

            assert result == dest / "source.txt"
            assert result.read_text() == "Hello, World!"

    def test_encrypted_file_transfer(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            src = tmpdir / "secret.txt"
            src.write_text("Secret content")

            code = self.transfer.send_file(src, encrypt=True)

            dest = tmpdir / "dest"
            dest.mkdir()
            result = self.transfer.receive(code, dest)

            assert result.read_text() == "Secret content"

    def test_directory_transfer(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create source directory
            src = tmpdir / "mydir"
            src.mkdir()
            (src / "file1.txt").write_text("File 1")
            (src / "subdir").mkdir()
            (src / "subdir" / "file2.txt").write_text("File 2")

            code = self.transfer.send_directory(src)

            dest = tmpdir / "dest"
            dest.mkdir()
            result = self.transfer.receive(code, dest)

            assert (result / "file1.txt").read_text() == "File 1"
            assert (result / "subdir" / "file2.txt").read_text() == "File 2"

    def test_delete_on_read(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            src = tmpdir / "ephemeral.txt"
            src.write_text("One-time content")

            code = self.transfer.send_file(src, delete_on_read=True)

            dest = tmpdir / "dest"
            dest.mkdir()

            # First receive should work
            result = self.transfer.receive(code, dest)
            assert result.read_text() == "One-time content"

            # Second receive should fail
            with pytest.raises(ValueError, match="Transfer not found"):
                self.transfer.receive(code, dest)

    def test_large_file_chunking(self):
        """Test that large files are properly chunked."""
        import os

        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create a file larger than chunk size (use small chunk for test)
            # Use random data that doesn't compress well
            small_chunk_transfer = TransferManager(self.storage, ttl=60, chunk_size=1024)

            src = tmpdir / "large.bin"
            content = os.urandom(5000)  # 5KB of random data (won't compress much)
            src.write_bytes(content)

            code = small_chunk_transfer.send_file(src)

            # Verify metadata shows multiple chunks
            meta = small_chunk_transfer.get_metadata(code)
            assert meta.chunk_count > 1, f"Expected >1 chunks, got {meta.chunk_count} (size: {meta.total_size})"

            dest = tmpdir / "dest"
            dest.mkdir()
            result = small_chunk_transfer.receive(code, dest)

            assert result.read_bytes() == content


class TestSession:
    """Test session collaboration mode."""

    def setup_method(self):
        self.storage = RedisStorage()

    def teardown_method(self):
        self.storage.close()

    def test_create_and_join_session(self):
        """Test session creation and joining."""
        peer_a = SessionManager(self.storage, ttl=60)
        peer_b = SessionManager(self.storage, ttl=60)

        joined_event = threading.Event()

        def on_peer_joined():
            joined_event.set()

        # Peer A creates session
        session_id = peer_a.create(on_peer_joined=on_peer_joined)
        assert session_id

        # Peer B joins
        assert peer_b.join(session_id)

        # Wait for join notification
        assert joined_event.wait(timeout=5)

        # Verify both have session info
        assert peer_a.session.id == session_id
        assert peer_b.session.id == session_id
        assert peer_a.session.peer_b_id == peer_b.peer_id

        peer_a.end()
        peer_b.end()

    def test_session_file_transfer(self):
        """Test file transfer within a session."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            peer_a = SessionManager(self.storage, ttl=60)
            peer_b = SessionManager(self.storage, ttl=60)

            file_event = threading.Event()
            received_filename = []

            def on_file(filename):
                received_filename.append(filename)
                file_event.set()

            # Setup session
            session_id = peer_a.create()
            peer_b.join(session_id, on_file=on_file)
            time.sleep(0.5)  # Let pubsub connect

            # Peer A sends file
            src = tmpdir / "shared.txt"
            src.write_text("Shared content")
            peer_a.send_file(src)

            # Wait for notification
            assert file_event.wait(timeout=5)
            assert received_filename[0] == "shared.txt"

            # Peer B receives
            dest = tmpdir / "dest"
            dest.mkdir()
            result = peer_b.receive_file(dest)

            assert result is not None
            assert result.read_text() == "Shared content"

            peer_a.end()
            peer_b.end()

    def test_session_clipboard_sync(self):
        """Test clipboard synchronization within a session."""
        peer_a = SessionManager(self.storage, ttl=60)
        peer_b = SessionManager(self.storage, ttl=60)

        clipboard_event = threading.Event()
        received_content = []

        def on_clipboard(content):
            received_content.append(content)
            clipboard_event.set()

        # Setup session
        session_id = peer_a.create()
        peer_b.join(session_id, on_clipboard=on_clipboard)
        time.sleep(0.5)  # Let pubsub connect

        # Mock clipboard for testing (store directly instead of using system clipboard)
        # We'll test the storage mechanism directly
        from tophat.codec import CompositeCodec, CompressionCodec

        content = "Test clipboard content"
        codec = CompositeCodec(CompressionCodec())
        encoded = codec.encode(content.encode("utf-8"))

        clip_key = f"session:{session_id}:clipboard"
        self.storage.put(clip_key, encoded, 60)

        # Publish notification
        import json

        channel = f"session:{session_id}:pubsub"
        self.storage.publish(channel, json.dumps({"event": "clipboard", "peer": peer_a.peer_id}))

        # Wait for notification
        assert clipboard_event.wait(timeout=5)
        assert received_content[0] == content

        peer_a.end()
        peer_b.end()

    def test_session_pending_count(self):
        """Test pending file count."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            peer_a = SessionManager(self.storage, ttl=60)
            peer_b = SessionManager(self.storage, ttl=60)

            session_id = peer_a.create()
            peer_b.join(session_id)
            time.sleep(0.5)

            # Initially no pending files
            assert peer_b.get_pending_count() == 0

            # Send files from A
            for i in range(3):
                f = tmpdir / f"file{i}.txt"
                f.write_text(f"Content {i}")
                peer_a.send_file(f)

            time.sleep(0.5)
            assert peer_b.get_pending_count() == 3

            # Receive one
            dest = tmpdir / "dest"
            dest.mkdir()
            peer_b.receive_file(dest)

            assert peer_b.get_pending_count() == 2

            peer_a.end()
            peer_b.end()
