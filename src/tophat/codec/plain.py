"""Plain codec (passthrough, no transformation)."""


class PlainCodec:
    """No-op codec that passes data through unchanged."""

    def encode(self, data: bytes) -> bytes:
        """Return data unchanged.

        Args:
            data: Raw data.

        Returns:
            Same data, unchanged.
        """
        return data

    def decode(self, data: bytes) -> bytes:
        """Return data unchanged.

        Args:
            data: Encoded data.

        Returns:
            Same data, unchanged.
        """
        return data
