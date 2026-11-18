"""Receive, verify, and atomically save encrypted files on MIRROR."""

import argparse
import os
import secrets
import socket
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey

from shared.crypto_utils import decrypt_file, generate_mirror_key
from shared.protocol import (
    ACK_KEY_BYTES,
    PORT,
    SOCKET_TIMEOUT,
    ProtocolError,
    TransferMetadata,
    make_ack,
    read_ack_key,
    receive_transfer,
    send_header,
)


def _write_new_key(path: Path, contents: bytes, mode: int) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        with os.fdopen(descriptor, "wb") as key_file:
            key_file.write(contents)
    except OSError:
        path.unlink(missing_ok=True)
        raise


def create_keys(key_dir: Path) -> None:
    key_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    private_path = key_dir / "mirror_private.pem"
    public_path = key_dir / "mirror_public.pem"
    key = generate_mirror_key()
    private_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    public_pem = key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    _write_new_key(private_path, private_pem, 0o600)
    try:
        _write_new_key(public_path, public_pem, 0o644)
    except OSError:
        private_path.unlink()
        raise
    print(f"Share the public key at {public_path}")


def create_ack_key(key_dir: Path) -> None:
    key_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    ack_path = key_dir / "ack_key.bin"
    _write_new_key(ack_path, secrets.token_bytes(ACK_KEY_BYTES), 0o600)
    print(f"Created the shared ACK key at {ack_path}")


def _save_file(destination: Path, plaintext: bytes) -> None:
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as handle:
            temporary_path = Path(handle.name)
            handle.write(plaintext)
        os.replace(temporary_path, destination)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def receive_file(
    connection: socket.socket,
    private_key: RSAPrivateKey,
    output_dir: Path,
    latest: dict[str, TransferMetadata],
) -> tuple[TransferMetadata, bytes]:
    metadata, encrypted = receive_transfer(connection)
    plaintext = decrypt_file(encrypted, private_key, associated_data=metadata.associated_data())
    if sha256(plaintext).hexdigest() != metadata.digest:
        raise ProtocolError("Plaintext SHA-256 does not match the header")

    lookup_name = metadata.relative_path.lower()
    previous = latest.get(lookup_name)
    if previous is not None:
        if previous.file_id != metadata.file_id:
            raise ProtocolError("Filename conflicts with a previously saved name")
        if metadata.version < previous.version:
            raise ProtocolError("File version is out of date")
        if metadata.version == previous.version and metadata.digest != previous.digest:
            raise ProtocolError("File version is already in use for a different digest")

    _save_file(output_dir / metadata.relative_path, plaintext)
    latest[lookup_name] = metadata
    return metadata, encrypted.nonce


def serve(private_key: RSAPrivateKey, ack_key: bytes, output_dir: Path, port: int) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    latest: dict[str, TransferMetadata] = {}
    with socket.create_server(("127.0.0.1", port)) as listener:
        print(f"MIRROR listening on 127.0.0.1:{listener.getsockname()[1]}", flush=True)
        while True:
            connection, _ = listener.accept()
            with connection:
                connection.settimeout(SOCKET_TIMEOUT)
                try:
                    metadata, nonce = receive_file(connection, private_key, output_dir, latest)
                except (OSError, ValueError, InvalidTag) as error:
                    reason = str(error) or type(error).__name__
                    print(f"Transfer rejected: {reason}", file=sys.stderr, flush=True)
                    try:
                        send_header(connection, {"status": "error"})
                    except OSError:
                        pass
                    continue

                print(f"Saved {metadata.relative_path} v{metadata.version}: {metadata.digest}", flush=True)
                try:
                    send_header(connection, make_ack(metadata, nonce, ack_key))
                except OSError:
                    print("File saved, acknowledgment delivery failed", file=sys.stderr, flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    keygen = commands.add_parser("keygen", help="create MIRROR's RSA key pair")
    keygen.add_argument("--key-dir", type=Path, required=True)
    ack_keygen = commands.add_parser("ack-keygen", help="create the shared acknowledgment key")
    ack_keygen.add_argument("--key-dir", type=Path, required=True)
    receiver = commands.add_parser("serve", help="listen for transfers on localhost")
    receiver.add_argument("--private-key", type=Path, required=True)
    receiver.add_argument("--ack-key", type=Path, required=True)
    receiver.add_argument("--output-dir", type=Path, default=Path("mirror_files"))
    receiver.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()

    try:
        if args.command == "keygen":
            create_keys(args.key_dir)
        elif args.command == "ack-keygen":
            create_ack_key(args.key_dir)
        else:
            private_key = serialization.load_pem_private_key(args.private_key.read_bytes(), password=None)
            if not isinstance(private_key, RSAPrivateKey) or private_key.key_size != 3072:
                raise ValueError("MIRROR's private key must use RSA-3072")
            serve(private_key, read_ack_key(args.ack_key), args.output_dir, args.port)
    except (OSError, ValueError) as error:
        parser.exit(1, f"MIRROR error: {error}\n")
    except KeyboardInterrupt:
        print("\nMIRROR stopped")


if __name__ == "__main__":
    main()
