"""One-shot transfer manager for sending and receiving files/clipboard."""

import hashlib
from pathlib import Path
from typing import Optional, Union

from tophat.codec import CompositeCodec, CompressionCodec, EncryptedCodec, PlainCodec
from tophat.codegen import generate_code
from tophat.models import TransferMetadata
from tophat.storage.base import StorageBackend
from tophat.utils.archive import create_tarball, extract_tarball
from tophat.utils.clipboard import get_clipboard, set_clipboard

# Default chunk size: 1MB
CHUNK_SIZE = 1024 * 1024


class TransferManager:
    """Manages one-shot file and clipboard transfers."""

    def __init__(
        self,
        storage: StorageBackend,
        ttl: int = 3600,
        chunk_size: int = CHUNK_SIZE,
    ) -> None:
        """Initialize the transfer manager.

        Args:
            storage: Storage backend to use.
            ttl: Time-to-live for transfers in seconds.
            chunk_size: Size of chunks for large files.
        """
        self._storage = storage
        self._ttl = ttl
        self._chunk_size = chunk_size

    def send_file(
        self,
        path: Path,
        encrypt: bool = False,
        delete_on_read: bool = False,
        code: Optional[str] = None,
    ) -> str:
        """Send a file.

        Args:
            path: Path to the file to send.
            encrypt: Whether to encrypt the data.
            delete_on_read: Whether to delete after first receive.
            code: Optional custom code (generated if not provided).

        Returns:
            The transfer code.

        Raises:
            FileNotFoundError: If the file doesn't exist.
        """
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")

        data = path.read_bytes()
        original_size = len(data)

        code = code or generate_code()
        codec = self._build_codec(encrypt, code)
        encoded_data = codec.encode(data)

        return self._store_transfer(
            code=code,
            data=encoded_data,
            transfer_type="file",
            filename=path.name,
            original_size=original_size,
            delete_on_read=delete_on_read,
            encrypted=encrypt,
        )

    def send_directory(
        self,
        path: Path,
        encrypt: bool = False,
        delete_on_read: bool = False,
        code: Optional[str] = None,
    ) -> str:
        """Send a directory as a tarball.

        Args:
            path: Path to the directory to send.
            encrypt: Whether to encrypt the data.
            delete_on_read: Whether to delete after first receive.
            code: Optional custom code (generated if not provided).

        Returns:
            The transfer code.

        Raises:
            NotADirectoryError: If the path is not a directory.
        """
        if not path.is_dir():
            raise NotADirectoryError(f"Not a directory: {path}")

        data = create_tarball(path)
        original_size = len(data)

        code = code or generate_code()
        codec = self._build_codec(encrypt, code)
        encoded_data = codec.encode(data)

        return self._store_transfer(
            code=code,
            data=encoded_data,
            transfer_type="directory",
            filename=path.name,
            original_size=original_size,
            delete_on_read=delete_on_read,
            encrypted=encrypt,
        )

    def send_clipboard(
        self,
        encrypt: bool = False,
        delete_on_read: bool = False,
        code: Optional[str] = None,
    ) -> str:
        """Send clipboard content.

        Args:
            encrypt: Whether to encrypt the data.
            delete_on_read: Whether to delete after first receive.
            code: Optional custom code (generated if not provided).

        Returns:
            The transfer code.
        """
        content = get_clipboard()
        data = content.encode("utf-8")
        original_size = len(data)

        code = code or generate_code()
        codec = self._build_codec(encrypt, code)
        encoded_data = codec.encode(data)

        return self._store_transfer(
            code=code,
            data=encoded_data,
            transfer_type="clipboard",
            filename=None,
            original_size=original_size,
            delete_on_read=delete_on_read,
            encrypted=encrypt,
        )

    def receive(
        self,
        code: str,
        destination: Optional[Path] = None,
    ) -> Union[Path, str, None]:
        """Receive a transfer.

        Args:
            code: The transfer code.
            destination: Destination directory for files/directories.

        Returns:
            For files/directories: Path to the received content.
            For clipboard: The clipboard content as a string.
            None if the transfer doesn't exist.

        Raises:
            ValueError: If the transfer doesn't exist.
        """
        meta_key = f"{code}:meta"
        meta_data = self._storage.get(meta_key)

        if meta_data is None:
            raise ValueError(f"Transfer not found: {code}")

        metadata = TransferMetadata.from_json(meta_data)
        codec = self._build_codec(metadata.encrypted, code)

        # Retrieve all chunks
        chunks = []
        for i in range(metadata.chunk_count):
            chunk_key = f"{code}:chunk:{i}"
            chunk_data = self._storage.get(chunk_key)
            if chunk_data is None:
                raise ValueError(f"Missing chunk {i} for transfer: {code}")
            chunks.append(chunk_data)

        encoded_data = b"".join(chunks)

        # Verify checksum
        if hashlib.sha256(encoded_data).hexdigest() != metadata.checksum:
            raise ValueError("Checksum mismatch - data may be corrupted")

        data = codec.decode(encoded_data)

        # Handle delete-on-read
        if metadata.delete_on_read:
            self._delete_transfer(code, metadata.chunk_count)

        # Process based on type
        if metadata.type == "clipboard":
            content = data.decode("utf-8")
            set_clipboard(content)
            return content

        destination = destination or Path.cwd()

        if metadata.type == "file":
            file_path = destination / metadata.filename
            file_path.write_bytes(data)
            return file_path

        if metadata.type == "directory":
            return extract_tarball(data, destination)

        return None

    def get_metadata(self, code: str) -> Optional[TransferMetadata]:
        """Get transfer metadata without receiving.

        Args:
            code: The transfer code.

        Returns:
            The transfer metadata, or None if not found.
        """
        meta_key = f"{code}:meta"
        meta_data = self._storage.get(meta_key)
        if meta_data is None:
            return None
        return TransferMetadata.from_json(meta_data)

    def _build_codec(self, encrypt: bool, code: str) -> CompositeCodec:
        """Build the codec pipeline.

        Args:
            encrypt: Whether to include encryption.
            code: The transfer code (used for encryption key).

        Returns:
            A composite codec.
        """
        codecs = [CompressionCodec()]
        if encrypt:
            codecs.append(EncryptedCodec(code))
        return CompositeCodec(*codecs)

    def _store_transfer(
        self,
        code: str,
        data: bytes,
        transfer_type: str,
        filename: Optional[str],
        original_size: int,
        delete_on_read: bool,
        encrypted: bool,
    ) -> str:
        """Store a transfer in the backend.

        Args:
            code: The transfer code.
            data: Encoded data to store.
            transfer_type: Type of transfer (file, directory, clipboard).
            filename: Original filename (if applicable).
            original_size: Size before compression.
            delete_on_read: Whether to delete after first receive.
            encrypted: Whether encryption was used.

        Returns:
            The transfer code.
        """
        # Calculate checksum of encoded data
        checksum = hashlib.sha256(data).hexdigest()

        # Split into chunks
        chunks = [
            data[i : i + self._chunk_size]
            for i in range(0, len(data), self._chunk_size)
        ]

        # Create metadata
        metadata = TransferMetadata(
            type=transfer_type,
            filename=filename,
            total_size=len(data),
            original_size=original_size,
            chunk_count=len(chunks),
            checksum=checksum,
            delete_on_read=delete_on_read,
            encrypted=encrypted,
        )

        # Store metadata
        self._storage.put(f"{code}:meta", metadata.to_json(), self._ttl)

        # Store chunks
        for i, chunk in enumerate(chunks):
            self._storage.put(f"{code}:chunk:{i}", chunk, self._ttl)

        return code

    def _delete_transfer(self, code: str, chunk_count: int) -> None:
        """Delete a transfer from the backend.

        Args:
            code: The transfer code.
            chunk_count: Number of chunks to delete.
        """
        self._storage.delete(f"{code}:meta")
        for i in range(chunk_count):
            self._storage.delete(f"{code}:chunk:{i}")
