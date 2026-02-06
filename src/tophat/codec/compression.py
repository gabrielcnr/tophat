"""Compression codec using gzip."""

import gzip


class CompressionCodec:
    """Gzip compression codec."""

    def __init__(self, level: int = 6) -> None:
        """Initialize compression codec.

        Args:
            level: Compression level (0-9, default 6).
        """
        self._level = level

    def encode(self, data: bytes) -> bytes:
        """Compress data using gzip.

        Args:
            data: Raw data to compress.

        Returns:
            Compressed data.
        """
        return gzip.compress(data, compresslevel=self._level)

    def decode(self, data: bytes) -> bytes:
        """Decompress gzip data.

        Args:
            data: Compressed data.

        Returns:
            Decompressed data.
        """
        return gzip.decompress(data)
