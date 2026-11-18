"""Watch MAIN for stable files and mirror new contents in version order."""

import argparse
import os
import sqlite3
import stat
import sys
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from queue import Empty, Queue
from time import monotonic

from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer
from web3.exceptions import Web3Exception

from main.sender import load_mirror_public_key, read_source, send_snapshot
from shared.chain_client import DEFAULT_ARTIFACT, DEFAULT_RPC_URL, ChainClient, ChainError
from shared.protocol import PORT, ProtocolError, TransferMetadata, is_safe_filename, read_ack_key


DEBOUNCE_SECONDS = 0.6
RETRY_SECONDS = 5.0
TEMP_SUFFIXES = {".bak", ".crdownload", ".part", ".swp", ".swx", ".temp", ".tmp"}


class FileChanges(FileSystemEventHandler):
    def __init__(self, changes: Queue[str]) -> None:
        self.changes = changes

    def on_any_event(self, event: FileSystemEvent) -> None:
        if event.is_directory or event.event_type not in {"created", "modified", "moved"}:
            return
        path = event.dest_path if event.event_type == "moved" else event.src_path
        if path:
            self.changes.put(Path(os.fsdecode(path)).name)


class PendingTransfers:
    """Persist one immutable in-flight version per filename."""

    def __init__(self, database: sqlite3.Connection) -> None:
        self.database = database
        self.database.execute(
            "CREATE TABLE IF NOT EXISTS pending "
            "(name TEXT PRIMARY KEY, version TEXT NOT NULL, contents BLOB NOT NULL)"
        )

    def names(self) -> list[str]:
        return [row[0] for row in self.database.execute("SELECT name FROM pending")]

    def get(self, name: str) -> tuple[int, bytes] | None:
        row = self.database.execute(
            "SELECT version, contents FROM pending WHERE name = ?", (name,)
        ).fetchone()
        return (int(row[0]), row[1]) if row is not None else None

    def add(self, metadata: TransferMetadata, contents: bytes) -> bool:
        with self.database:
            result = self.database.execute(
                "INSERT INTO pending (name, version, contents) VALUES (?, ?, ?) "
                "ON CONFLICT(name) DO NOTHING",
                (metadata.relative_path, str(metadata.version), contents),
            )
        return result.rowcount == 1

    def complete(self, metadata: TransferMetadata) -> None:
        with self.database:
            self.database.execute(
                "DELETE FROM pending WHERE name = ? AND version = ?",
                (metadata.relative_path, str(metadata.version)),
            )


def _signature(details: os.stat_result) -> tuple[int, int, int, int, int]:
    return (
        details.st_dev, details.st_ino, details.st_size,
        details.st_mtime_ns, details.st_ctime_ns,
    )


def _stable_contents(path: Path) -> bytes | None:
    try:
        before = path.stat(follow_symlinks=False)
        if not stat.S_ISREG(before.st_mode):
            return None
        contents = read_source(path)
        after = path.stat(follow_symlinks=False)
    except FileNotFoundError:
        return None
    except ValueError as error:
        print(f"Skipping {path.name}: {error}", file=sys.stderr, flush=True)
        return None
    if not stat.S_ISREG(after.st_mode) or _signature(before) != _signature(after):
        raise BlockingIOError("File is still changing")
    return contents


class FolderMirror:
    def __init__(
        self, directory: Path, pending: PendingTransfers, chain: ChainClient,
        public_key: RSAPublicKey, ack_key: bytes, port: int,
    ) -> None:
        self.directory = directory
        self.pending = pending
        self.chain = chain
        self.public_key = public_key
        self.ack_key = ack_key
        self.port = port

    def sync(self, name: str) -> bool:
        """Send one version. Return True to recheck the source after completion."""
        saved = self.pending.get(name)
        if saved is None:
            contents = _stable_contents(self.directory / name)
            if contents is None:
                return False
            candidate = TransferMetadata.for_file(name, 1, contents)
            digest, version = self.chain.read_record(candidate.file_id)
            if candidate.digest == digest and version > 0:
                return False
            metadata = replace(candidate, version=version + 1)
            if not self.pending.add(metadata, contents):
                return True
        else:
            version, contents = saved
            metadata = TransferMetadata.for_file(name, version, contents)
            if self.chain.check_version(metadata):
                self.pending.complete(metadata)
                print(f"FileRegistry already confirmed {name} v{version}", flush=True)
                return True

        tx = send_snapshot(
            metadata, contents, self.public_key, self.ack_key, self.port, self.chain
        )
        self.pending.complete(metadata)
        print(f"Mirrored {name} v{metadata.version} | SHA-256 {metadata.digest}", flush=True)
        if tx is not None:
            print(f"Transaction {tx}", flush=True)
        return True

    def watch(self) -> None:
        changes: Queue[str] = Queue()
        due: dict[str, float] = {}
        observer = Observer()
        observer.schedule(FileChanges(changes), str(self.directory), recursive=False)
        observer.start()
        try:
            # Start observing before scanning so edits during startup are picked up.
            for name in self.pending.names():
                _schedule(due, name)
            for path in self.directory.iterdir():
                _schedule(due, path.name)
            print(f"Watching {self.directory}", flush=True)
            while True:
                try:
                    _schedule(due, changes.get(timeout=0.2))
                    while True:
                        _schedule(due, changes.get_nowait())
                except Empty:
                    pass

                now = monotonic()
                for name, ready_at in list(due.items()):
                    if ready_at > now:
                        continue
                    del due[name]
                    try:
                        if self.sync(name):
                            _schedule(due, name)
                    except BlockingIOError:
                        _schedule(due, name)
                    except (OSError, Web3Exception, ProtocolError, ChainError) as error:
                        print(f"Retrying {name}: {error}", file=sys.stderr, flush=True)
                        due[name] = monotonic() + RETRY_SECONDS
                    # Process file events between transfers, including during retries.
                    break
        finally:
            observer.stop()
            observer.join()


def _schedule(due: dict[str, float], name: str) -> None:
    if is_safe_filename(name) and Path(name).suffix.lower() not in TEMP_SUFFIXES:
        due[name] = max(due.get(name, 0), monotonic() + DEBOUNCE_SECONDS)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path, default=Path("main_files"))
    parser.add_argument("--state-dir", type=Path)
    parser.add_argument("--public-key", type=Path, required=True)
    parser.add_argument("--ack-key", type=Path, required=True)
    parser.add_argument("--rpc-url", default=DEFAULT_RPC_URL)
    parser.add_argument("--artifact", type=Path, default=DEFAULT_ARTIFACT)
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()

    try:
        directory = args.directory.resolve()
        default_state = directory.with_name(f".{directory.name}-state")
        state_dir = (args.state_dir or default_state).resolve()
        if any(
            path.resolve().is_relative_to(directory)
            for path in (state_dir, args.public_key, args.ack_key)
        ):
            raise ValueError("Keep transfer state and key files outside the watched directory")
        public_key = load_mirror_public_key(args.public_key)
        ack_key = read_ack_key(args.ack_key)
        chain = ChainClient(args.rpc_url, args.artifact)
        # Pending versions belong to this watch directory and this contract deployment.
        identity = f"{directory}\n{chain.web3.net.version}\n{chain.registry.address}"
        state_id = sha256(identity.encode("utf-8")).hexdigest()
        directory.mkdir(parents=True, exist_ok=True)
        state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(state_dir / f"{state_id}.sqlite3")) as database:
            pending = PendingTransfers(database)
            FolderMirror(directory, pending, chain, public_key, ack_key, args.port).watch()
    except (OSError, ValueError, sqlite3.Error, Web3Exception) as error:
        parser.exit(1, f"Watcher error: {error}\n")
    except KeyboardInterrupt:
        print("\nMAIN watcher stopped")


if __name__ == "__main__":
    main()
