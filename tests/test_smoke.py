"""Smoke tests for TopHat - verify basic functionality without Redis."""

import tempfile
from pathlib import Path

from tophat.codec import CompositeCodec, CompressionCodec, EncryptedCodec, PlainCodec
from tophat.codegen import generate_code, validate_code
from tophat.config import Config
from tophat.models import Session, TransferMetadata
from tophat.utils.archive import create_tarball, extract_tarball


class TestImports:
    """Verify all modules can be imported."""

    def test_storage_imports(self):
        from tophat.storage import RedisStorage, StorageBackend

    def test_codec_imports(self):
        from tophat.codec import (
            Codec,
            CompositeCodec,
            CompressionCodec,
            EncryptedCodec,
            PlainCodec,
        )

    def test_model_imports(self):
        from tophat.models import Session, TransferMetadata

    def test_transfer_imports(self):
        from tophat.session import SessionManager
        from tophat.transfer import TransferManager

    def test_config_imports(self):
        from tophat.config import Config

    def test_cli_imports(self):
        from tophat.cli import app


class TestCodegen:
    """Test code generation."""

    def test_generate_code_default(self):
        code = generate_code()
        parts = code.split("-")
        assert len(parts) == 3
        assert all(part.isalpha() and part.islower() for part in parts)

    def test_generate_code_custom_length(self):
        code = generate_code(num_words=5)
        parts = code.split("-")
        assert len(parts) == 5

    def test_validate_code_valid(self):
        assert validate_code("apple-banana-cherry")
        assert validate_code("one-two")

    def test_validate_code_invalid(self):
        assert not validate_code("single")
        assert not validate_code("has-123-numbers")
        assert not validate_code("HAS-CAPS")
        assert not validate_code("")


class TestCodecs:
    """Test codec implementations."""

    def test_plain_codec_roundtrip(self):
        codec = PlainCodec()
        data = b"Hello, World!"
        assert codec.decode(codec.encode(data)) == data

    def test_compression_codec_roundtrip(self):
        codec = CompressionCodec()
        data = b"Hello, World!" * 100
        encoded = codec.encode(data)
        assert codec.decode(encoded) == data

    def test_compression_reduces_size(self):
        codec = CompressionCodec()
        data = b"A" * 10000
        encoded = codec.encode(data)
        assert len(encoded) < len(data)

    def test_encryption_codec_roundtrip(self):
        codec = EncryptedCodec("test-secret-code")
        data = b"Sensitive data here"
        encoded = codec.encode(data)
        assert encoded != data
        assert codec.decode(encoded) == data

    def test_composite_codec_roundtrip(self):
        codec = CompositeCodec(
            CompressionCodec(),
            EncryptedCodec("my-secret"),
        )
        data = b"Test data for composite codec" * 50
        encoded = codec.encode(data)
        assert codec.decode(encoded) == data

    def test_composite_codec_empty(self):
        codec = CompositeCodec()
        data = b"No codecs applied"
        assert codec.encode(data) == data
        assert codec.decode(data) == data


class TestModels:
    """Test data models."""

    def test_transfer_metadata_roundtrip(self):
        meta = TransferMetadata(
            type="file",
            filename="test.txt",
            total_size=1024,
            original_size=2048,
            chunk_count=2,
            checksum="abc123",
            delete_on_read=True,
            encrypted=True,
        )
        json_data = meta.to_json()
        restored = TransferMetadata.from_json(json_data)

        assert restored.type == meta.type
        assert restored.filename == meta.filename
        assert restored.total_size == meta.total_size
        assert restored.original_size == meta.original_size
        assert restored.chunk_count == meta.chunk_count
        assert restored.checksum == meta.checksum
        assert restored.delete_on_read == meta.delete_on_read
        assert restored.encrypted == meta.encrypted

    def test_transfer_metadata_defaults(self):
        meta = TransferMetadata(
            type="clipboard",
            total_size=100,
            original_size=100,
            chunk_count=1,
            checksum="xyz",
        )
        assert meta.filename is None
        assert meta.delete_on_read is False
        assert meta.encrypted is False
        assert meta.created_at is not None

    def test_session_roundtrip(self):
        session = Session(
            id="test-session-code",
            peer_a_id="uuid-a",
            peer_b_id="uuid-b",
        )
        json_data = session.to_json()
        restored = Session.from_json(json_data)

        assert restored.id == session.id
        assert restored.peer_a_id == session.peer_a_id
        assert restored.peer_b_id == session.peer_b_id


class TestArchive:
    """Test archive utilities."""

    def test_create_and_extract_tarball(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create a test directory structure
            src_dir = tmpdir / "source"
            src_dir.mkdir()
            (src_dir / "file1.txt").write_text("Hello")
            (src_dir / "file2.txt").write_text("World")
            subdir = src_dir / "subdir"
            subdir.mkdir()
            (subdir / "nested.txt").write_text("Nested content")

            # Create tarball
            tarball_data = create_tarball(src_dir)
            assert len(tarball_data) > 0

            # Extract to new location
            dest_dir = tmpdir / "dest"
            dest_dir.mkdir()
            extracted = extract_tarball(tarball_data, dest_dir)

            # Verify contents
            assert (extracted / "file1.txt").read_text() == "Hello"
            assert (extracted / "file2.txt").read_text() == "World"
            assert (extracted / "subdir" / "nested.txt").read_text() == "Nested content"


class TestConfig:
    """Test configuration."""

    def test_config_defaults(self):
        config = Config()
        assert config.redis_url == "redis://localhost:6379"
        assert config.ttl == 3600
        assert config.chunk_size == 1024 * 1024

    def test_config_set_get(self):
        config = Config()
        config.set("redis_url", "redis://other:6380")
        assert config.get("redis_url") == "redis://other:6380"

        config.set("ttl", "7200")
        assert config.get("ttl") == 7200

    def test_config_invalid_key(self):
        config = Config()
        try:
            config.set("invalid_key", "value")
            assert False, "Should have raised ValueError"
        except ValueError:
            pass
