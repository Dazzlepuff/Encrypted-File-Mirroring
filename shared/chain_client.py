"""Read and record acknowledged file versions on the local Ganache chain."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from web3 import Web3
from web3.exceptions import Web3Exception

from shared.protocol import TransferMetadata


DEFAULT_RPC_URL = "http://127.0.0.1:8545"
DEFAULT_ARTIFACT = Path(__file__).resolve().parents[1] / "build/contracts/FileRegistry.json"


class ChainError(ValueError):
    """The local chain is unavailable or conflicts with the transfer."""


class ChainClient:
    def __init__(
        self, rpc_url: str = DEFAULT_RPC_URL, artifact_path: Path = DEFAULT_ARTIFACT
    ) -> None:
        self.web3 = Web3(Web3.HTTPProvider(rpc_url, request_kwargs={"timeout": 5}))
        if not self.web3.is_connected():
            raise ChainError(f"Cannot connect to Ganache at {rpc_url}")

        network_id = self.web3.net.version
        try:
            artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
            address = Web3.to_checksum_address(artifact["networks"][network_id]["address"])
            abi = artifact["abi"]
        except (OSError, KeyError, TypeError, ValueError) as error:
            raise ChainError(
                f"Cannot load FileRegistry for network {network_id} from {artifact_path}. "
                "Run the Truffle migration on this Ganache instance."
            ) from error
        if not self.web3.eth.get_code(address):
            raise ChainError("FileRegistry has no code at the artifact address. Run the migration.")
        self.registry = self.web3.eth.contract(address=address, abi=abi)

    def read_record(self, file_id: str) -> tuple[str, int]:
        digest, version = self.registry.functions.records(bytes.fromhex(file_id)).call()
        return digest.hex(), version

    def check_version(self, metadata: TransferMetadata) -> bool:
        """Return True if the requested record already exists."""
        digest, version = self.read_record(metadata.file_id)
        if metadata.version == version and metadata.digest == digest:
            return True
        if metadata.version != version + 1:
            raise ChainError(
                f"On-chain version is {version} for {metadata.relative_path}. "
                f"The next version is {version + 1}."
            )
        return False

    def record_verified(self, metadata: TransferMetadata) -> str | None:
        """Write the verified metadata and return the transaction hash if submitted."""
        owner = self.registry.functions.owner().call()
        # Read the confirmed nonce first so competing retries cannot mine two writes
        # for the same version. Ganache must keep the owner account unlocked.
        nonce = self.web3.eth.get_transaction_count(owner)
        if self.check_version(metadata):
            return None

        expected = (metadata.digest, metadata.version)
        try:
            tx = self.registry.functions.record(
                bytes.fromhex(metadata.file_id), bytes.fromhex(metadata.digest)
            ).transact({"from": owner, "nonce": nonce})
            receipt = self.web3.eth.wait_for_transaction_receipt(tx, timeout=15)
        except (OSError, Web3Exception):
            if self.read_record(metadata.file_id) == expected:
                return None
            raise

        if receipt.status != 1:
            raise ChainError("FileRegistry transaction reverted")
        if self.read_record(metadata.file_id) != expected:
            raise ChainError("FileRegistry readback does not match the acknowledged transfer")
        return Web3.to_hex(tx)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("filename", type=Path)
    parser.add_argument("--rpc-url", default=DEFAULT_RPC_URL)
    parser.add_argument("--artifact", type=Path, default=DEFAULT_ARTIFACT)
    args = parser.parse_args()

    try:
        chain = ChainClient(args.rpc_url, args.artifact)
        file_id = sha256(args.filename.name.encode("utf-8")).hexdigest()
        digest, version = chain.read_record(file_id)
    except (OSError, ValueError, Web3Exception) as error:
        parser.exit(1, f"FileRegistry error: {error}\n")
    print(f"FileRegistry {args.filename.name} v{version}")
    print(f"SHA-256 {digest}")


if __name__ == "__main__":
    main()
