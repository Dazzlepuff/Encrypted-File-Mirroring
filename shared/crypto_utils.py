"""Hybrid encryption for files sent from MAIN to MIRROR."""

import os
from dataclasses import dataclass

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


AES_KEY_BYTES = 32
NONCE_BYTES = 12


@dataclass(frozen=True, slots=True)
class EncryptedFile:
    """The binary fields needed to decrypt a file on MIRROR."""

    wrapped_key: bytes
    nonce: bytes
    ciphertext: bytes


def generate_mirror_key() -> rsa.RSAPrivateKey:
    """Generate MIRROR's RSA-3072 private key. Share only its public key."""
    return rsa.generate_private_key(public_exponent=65537, key_size=3072)


def _oaep_sha256() -> padding.OAEP:
    return padding.OAEP(
        mgf=padding.MGF1(algorithm=hashes.SHA256()),
        algorithm=hashes.SHA256(),
        label=None,
    )


def encrypt_file(
    plaintext: bytes,
    mirror_public_key: rsa.RSAPublicKey,
    *,
    associated_data: bytes | None = None,
) -> EncryptedFile:
    """Encrypt file bytes and optionally authenticate caller-supplied metadata."""
    key = AESGCM.generate_key(bit_length=AES_KEY_BYTES * 8)
    nonce = os.urandom(NONCE_BYTES)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, associated_data)
    wrapped_key = mirror_public_key.encrypt(key, _oaep_sha256())
    return EncryptedFile(wrapped_key, nonce, ciphertext)


def decrypt_file(
    encrypted: EncryptedFile,
    mirror_private_key: rsa.RSAPrivateKey,
    *,
    associated_data: bytes | None = None,
) -> bytes:
    """Recover file bytes using the same associated data supplied on MAIN."""
    if len(encrypted.nonce) != NONCE_BYTES:
        raise ValueError("Expected a 12-byte AES-GCM nonce")

    key = mirror_private_key.decrypt(encrypted.wrapped_key, _oaep_sha256())
    if len(key) != AES_KEY_BYTES:
        raise ValueError("Expected a 32-byte AES-256 key")

    return AESGCM(key).decrypt(
        encrypted.nonce, encrypted.ciphertext, associated_data
    )
