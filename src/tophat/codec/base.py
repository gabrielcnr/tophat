"""Abstract codec protocol and composite codec."""

from typing import Protocol, Sequence, runtime_checkable


@runtime_checkable
class Codec(Protocol):
    """Protocol for data codecs."""

    def encode(self, data: bytes) -> bytes:
        """Transform data before storage.

        Args:
            data: Raw data to encode.

        Returns:
            Encoded data.
        """
        ...

    def decode(self, data: bytes) -> bytes:
        """Transform data after retrieval.

        Args:
            data: Encoded data to decode.

        Returns:
            Decoded data.
        """
        ...


class CompositeCodec:
    """Chain multiple codecs: data → codec1 → codec2 → ... → store."""

    def __init__(self, *codecs: Codec) -> None:
        """Initialize with a sequence of codecs.

        Args:
            codecs: Codecs to chain, applied in order during encode.
        """
        self._codecs: Sequence[Codec] = codecs

    def encode(self, data: bytes) -> bytes:
        """Apply all codecs in order.

        Args:
            data: Raw data to encode.

        Returns:
            Data after applying all codecs.
        """
        result = data
        for codec in self._codecs:
            result = codec.encode(result)
        return result

    def decode(self, data: bytes) -> bytes:
        """Apply all codecs in reverse order.

        Args:
            data: Encoded data to decode.

        Returns:
            Original data after reversing all codecs.
        """
        result = data
        for codec in reversed(self._codecs):
            result = codec.decode(result)
        return result
