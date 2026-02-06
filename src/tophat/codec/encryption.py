"""Encryption codec using Fernet (AES-128-CBC + HMAC)."""

import base64
import hashlib

from cryptography.fernet import Fernet


class EncryptedCodec:
    """Fernet encryption codec with key derived from transfer code."""

    def __init__(self, code: str) -> None:
        """Initialize encryption codec with a transfer code.

        The code is used to derive a Fernet-compatible key using SHA-256.

        Args:
            code: Human-readable transfer code (e.g., "banana-tiger-cloud").
        """
        # Derive a 32-byte key from the code using SHA-256
        key_bytes = hashlib.sha256(code.encode("utf-8")).digest()
        # Fernet requires base64-encoded 32-byte key
        self._fernet = Fernet(base64.urlsafe_b64encode(key_bytes))

    def encode(self, data: bytes) -> bytes:
        """Encrypt data using Fernet.

        Args:
            data: Raw data to encrypt.

        Returns:
            Encrypted data.
        """
        return self._fernet.encrypt(data)

    def decode(self, data: bytes) -> bytes:
        """Decrypt Fernet-encrypted data.

        Args:
            data: Encrypted data.

        Returns:
            Decrypted data.
        """
        return self._fernet.decrypt(data)
