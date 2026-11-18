"""Bounded TCP framing and metadata for encrypted file transfers."""

import base64
import hmac
import json
import re
import struct
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from socket import socket

from shared.crypto_utils import NONCE_BYTES, EncryptedFile


PORT = 5050
SOCKET_TIMEOUT = 5
ACK_KEY_BYTES = 32
MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_HEADER_BYTES = 65536
GCM_TAG_BYTES = 16
WRAPPED_KEY_BYTES = 3072 // 8
HEADER_LENGTH = struct.Struct("!I")
SIMPLE_FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,199}")
WINDOWS_DEVICE = re.compile(r"CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]", re.IGNORECASE)
SHA256_HEX = re.compile(r"[0-9a-f]{64}")


class ProtocolError(ValueError):
    """The peer sent an invalid frame or rejected a transfer."""


def _json_bytes(fields: dict) -> bytes:
    return json.dumps(fields, sort_keys=True, separators=(",", ":")).encode("utf-8")


def is_safe_filename(name: str) -> bool:
    return (
        isinstance(name, str)
        and SIMPLE_FILENAME.fullmatch(name) is not None
        and not name.endswith(".")
        and WINDOWS_DEVICE.fullmatch(name.partition(".")[0]) is None
    )


@dataclass(frozen=True, slots=True)
class TransferMetadata:
    relative_path: str
    file_id: str
    version: int
    digest: str

    def __post_init__(self) -> None:
        name = self.relative_path
        if not is_safe_filename(name):
            raise ProtocolError("Expected a simple filename")
        if self.file_id != sha256(name.encode("utf-8")).hexdigest():
            raise ProtocolError("File ID does not match filename")
        if type(self.version) is not int or not 1 <= self.version < 2**256:
            raise ProtocolError("Invalid file version")
        if not isinstance(self.digest, str) or not SHA256_HEX.fullmatch(self.digest):
            raise ProtocolError("Expected a lowercase SHA-256 digest")

    @classmethod
    def for_file(cls, name: str, version: int, plaintext: bytes) -> "TransferMetadata":
        return cls(name, sha256(name.encode("utf-8")).hexdigest(), version,
                   sha256(plaintext).hexdigest())

    def associated_data(self) -> bytes:
        return _json_bytes(asdict(self))


def read_ack_key(path: Path) -> bytes:
    key = path.read_bytes()
    if len(key) != ACK_KEY_BYTES:
        raise ProtocolError("ACK key file must contain exactly 32 bytes")
    return key


def make_ack(metadata: TransferMetadata, nonce: bytes, ack_key: bytes) -> dict:
    fields = {
        "status": "ok",
        "file_id": metadata.file_id,
        "version": metadata.version,
        "digest": metadata.digest,
        "nonce": nonce.hex(),
    }
    return {**fields, "hmac": hmac.digest(ack_key, _json_bytes(fields), "sha256").hex()}


def recv_exact(connection: socket, size: int) -> bytes:
    data = bytearray()
    while len(data) < size:
        chunk = connection.recv(min(size - len(data), 65536))
        if not chunk:
            raise ConnectionError("Connection closed before frame was complete")
        data.extend(chunk)
    return bytes(data)


def send_header(connection: socket, fields: dict) -> None:
    raw = _json_bytes(fields)
    if not 0 < len(raw) < MAX_HEADER_BYTES:
        raise ProtocolError("Header exceeds size limit")
    connection.sendall(HEADER_LENGTH.pack(len(raw)) + raw)


def read_header(connection: socket) -> dict:
    (size,) = HEADER_LENGTH.unpack(recv_exact(connection, HEADER_LENGTH.size))
    if not 0 < size < MAX_HEADER_BYTES:
        raise ProtocolError("Invalid header length")
    try:
        fields = json.loads(recv_exact(connection, size).decode("utf-8"))
    except (ValueError, RecursionError) as error:
        raise ProtocolError("Invalid JSON header") from error
    if not isinstance(fields, dict):
        raise ProtocolError("Expected a JSON object")
    return fields


def send_transfer(
    connection: socket, metadata: TransferMetadata, encrypted: EncryptedFile
) -> None:
    send_header(connection, {
        **asdict(metadata),
        "wrapped_key": base64.b64encode(encrypted.wrapped_key).decode("ascii"),
        "nonce": base64.b64encode(encrypted.nonce).decode("ascii"),
        "ciphertext_length": len(encrypted.ciphertext),
    })
    connection.sendall(encrypted.ciphertext)


def _binary_field(header: dict, name: str, size: int) -> bytes:
    value = header.get(name)
    if not isinstance(value, str):
        raise ProtocolError(f"Missing or invalid {name}")
    try:
        decoded = base64.b64decode(value, validate=True)
    except ValueError as error:
        raise ProtocolError(f"Invalid Base64 {name}") from error
    if len(decoded) != size:
        raise ProtocolError(f"Invalid {name} length")
    return decoded


def receive_transfer(connection: socket) -> tuple[TransferMetadata, EncryptedFile]:
    header = read_header(connection)
    metadata = TransferMetadata(
        header.get("relative_path"), header.get("file_id"),
        header.get("version"), header.get("digest"),
    )
    size = header.get("ciphertext_length")
    if type(size) is not int or not GCM_TAG_BYTES <= size <= MAX_FILE_BYTES + GCM_TAG_BYTES:
        raise ProtocolError("Invalid ciphertext length")
    wrapped_key = _binary_field(header, "wrapped_key", WRAPPED_KEY_BYTES)
    nonce = _binary_field(header, "nonce", NONCE_BYTES)
    return metadata, EncryptedFile(wrapped_key, nonce, recv_exact(connection, size))


def expect_ack(
    connection: socket, metadata: TransferMetadata, nonce: bytes, ack_key: bytes
) -> None:
    ack = read_header(connection)
    if ack.get("status") == "error":
        raise ProtocolError("MIRROR rejected the transfer. Check the receiver log.")

    received_mac = ack.pop("hmac", None)
    expected = make_ack(metadata, nonce, ack_key)
    expected_mac = expected.pop("hmac")
    if type(ack.get("version")) is not int or ack != expected:
        raise ProtocolError("MIRROR acknowledgment does not match the transfer")
    if (
        not isinstance(received_mac, str)
        or not SHA256_HEX.fullmatch(received_mac)
        or not hmac.compare_digest(received_mac, expected_mac)
    ):
        raise ProtocolError("MIRROR acknowledgment authentication failed")
