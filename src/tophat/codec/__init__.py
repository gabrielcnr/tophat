"""Codec implementations for TopHat."""

from tophat.codec.base import Codec, CompositeCodec
from tophat.codec.plain import PlainCodec
from tophat.codec.compression import CompressionCodec
from tophat.codec.encryption import EncryptedCodec

__all__ = [
    "Codec",
    "CompositeCodec",
    "PlainCodec",
    "CompressionCodec",
    "EncryptedCodec",
]
