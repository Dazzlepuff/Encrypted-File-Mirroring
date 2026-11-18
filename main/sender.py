"""Send one encrypted file and record MIRROR's authenticated acknowledgment."""

import argparse
import socket
import time
from pathlib import Path

from cryptography.hazmat.primitives.serialization import load_pem_public_key
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from web3.exceptions import Web3Exception

from shared.chain_client import DEFAULT_ARTIFACT, DEFAULT_RPC_URL, ChainClient

from shared.crypto_utils import encrypt_file
from shared.protocol import (
    MAX_FILE_BYTES,
    PORT,
    SOCKET_TIMEOUT,
    TransferMetadata,
    expect_ack,
    read_ack_key,
    send_transfer,
)


def load_mirror_public_key(path: Path) -> RSAPublicKey:
    public_key = load_pem_public_key(path.read_bytes())
    if not isinstance(public_key, RSAPublicKey) or public_key.key_size != 3072:
        raise ValueError("MIRROR's public key must use RSA-3072")
    return public_key


def read_source(path: Path) -> bytes:
    with path.open("rb") as source:
        plaintext = source.read(MAX_FILE_BYTES + 1)
    if len(plaintext) > MAX_FILE_BYTES:
        raise ValueError(f"Source file exceeds {MAX_FILE_BYTES} bytes")
    return plaintext


def send_snapshot(
    metadata: TransferMetadata, plaintext: bytes, public_key: RSAPublicKey,
    ack_key: bytes, port: int, chain: ChainClient,
) -> str | None:
    chain.check_version(metadata)
    encrypted = encrypt_file(plaintext, public_key, associated_data=metadata.associated_data())
    for attempt in range(3):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=SOCKET_TIMEOUT) as connection:
                send_transfer(connection, metadata, encrypted)
                expect_ack(connection, metadata, encrypted.nonce, ack_key)
            break
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2**attempt)
    return chain.record_verified(metadata)


def send_file(
    path: Path, public_key: RSAPublicKey, ack_key: bytes, port: int, version: int,
    chain: ChainClient,
) -> tuple[TransferMetadata, str | None]:
    plaintext = read_source(path)
    metadata = TransferMetadata.for_file(path.name, version, plaintext)
    tx = send_snapshot(metadata, plaintext, public_key, ack_key, port, chain)
    return metadata, tx


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--public-key", type=Path, required=True)
    parser.add_argument("--ack-key", type=Path, required=True)
    parser.add_argument("--rpc-url", default=DEFAULT_RPC_URL)
    parser.add_argument("--artifact", type=Path, default=DEFAULT_ARTIFACT)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--version", type=int, default=1)
    args = parser.parse_args()

    try:
        public_key = load_mirror_public_key(args.public_key)
        ack_key = read_ack_key(args.ack_key)
        chain = ChainClient(args.rpc_url, args.artifact)
        metadata, tx = send_file(args.path, public_key, ack_key, args.port, args.version, chain)
    except (OSError, ValueError, Web3Exception) as error:
        parser.exit(1, f"Transfer failed: {error}\n")
    print(f"MIRROR acknowledged {metadata.relative_path} v{metadata.version}")
    print(f"FileRegistry confirmed version {metadata.version}")
    print(f"SHA-256 {metadata.digest}")
    if tx is not None:
        print(f"Transaction {tx}")


if __name__ == "__main__":
    main()
