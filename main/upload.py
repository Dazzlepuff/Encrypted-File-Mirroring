"""Accept authenticated HTTP uploads into MAIN's watched directory."""

import argparse
import json
import os
import re
import secrets
import ssl
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from ipaddress import IPv4Address
from pathlib import Path
from urllib.parse import unquote

from shared.files import atomic_write, is_watchable_filename
from shared.protocol import MAX_FILE_BYTES


DEFAULT_PORT = 8085
REQUEST_TIMEOUT = 15
UPLOAD_PREFIX = "/files/"
TOKEN_VALUE = re.compile(rb"[A-Za-z0-9_-]{43}")
CONTENT_LENGTH = re.compile(r"[0-9]{1,10}")


def create_token(path: Path) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    token = secrets.token_urlsafe(32).encode("ascii")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(token)
    except OSError:
        path.unlink(missing_ok=True)
        raise
    print(f"Created an upload token at {path}")


def read_token(path: Path) -> bytes:
    token = path.read_bytes().strip()
    if not TOKEN_VALUE.fullmatch(token):
        raise ValueError("Invalid upload token file. Use the create-token command.")
    return token


class UploadServer(HTTPServer):
    def __init__(
        self, address: tuple[str, int], directory: Path, token: bytes,
        tls: ssl.SSLContext | None,
    ) -> None:
        self.directory = directory
        self.token = token
        self.tls = tls
        super().__init__(address, UploadHandler)

    def get_request(self):
        connection, address = super().get_request()
        try:
            connection.settimeout(REQUEST_TIMEOUT)
            if self.tls is not None:
                connection = self.tls.wrap_socket(connection, server_side=True)
        except OSError:
            connection.close()
            raise
        return connection, address


class UploadHandler(BaseHTTPRequestHandler):
    server: UploadServer

    def _authorized(self) -> bool:
        headers = self.headers.get_all("Authorization", [])
        if len(headers) != 1:
            return False
        scheme, _, token = headers[0].partition(" ")
        return (
            scheme.lower() == "bearer"
            and token.isascii()
            and secrets.compare_digest(token.encode("ascii"), self.server.token)
        )

    def _reply(self, status: HTTPStatus, fields: dict) -> None:
        body = json.dumps(fields).encode("utf-8")
        self.send_response(status)
        if status == HTTPStatus.UNAUTHORIZED:
            self.send_header("WWW-Authenticate", 'Bearer realm="MAIN uploads"')
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _reject(self, status: HTTPStatus, message: str) -> None:
        self._reply(status, {"status": "error", "message": message})

    def _read_body(self) -> bytes | None:
        if "Transfer-Encoding" in self.headers:
            self._reject(HTTPStatus.BAD_REQUEST, "Send a fixed-length request body")
            return None
        lengths = self.headers.get_all("Content-Length", [])
        if not lengths:
            self._reject(HTTPStatus.LENGTH_REQUIRED, "Content-Length is required")
            return None
        if len(lengths) != 1 or not CONTENT_LENGTH.fullmatch(lengths[0]):
            self._reject(HTTPStatus.BAD_REQUEST, "Invalid Content-Length")
            return None

        length = int(lengths[0])
        if length > MAX_FILE_BYTES:
            self._reject(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "File exceeds 16 MiB")
            return None
        try:
            body = self.rfile.read(length)
        except TimeoutError:
            self._reject(HTTPStatus.REQUEST_TIMEOUT, "Upload timed out")
            return None
        if len(body) != length:
            self._reject(HTTPStatus.BAD_REQUEST, "Request body ended before Content-Length")
            return None
        return body

    def _save_upload(self, filename: str, body: bytes) -> HTTPStatus:
        directory = self.server.directory
        for entry in directory.iterdir():
            if entry.name.casefold() != filename.casefold():
                continue
            if entry.name != filename or entry.is_symlink() or not entry.is_file():
                return HTTPStatus.CONFLICT
            atomic_write(entry, body)
            return HTTPStatus.OK
        atomic_write(directory / filename, body)
        return HTTPStatus.CREATED

    def do_PUT(self) -> None:
        self.close_connection = True
        if not self.path.startswith(UPLOAD_PREFIX):
            self._reject(HTTPStatus.NOT_FOUND, "Use PUT /files/<filename>")
            return
        if not self._authorized():
            self._reject(HTTPStatus.UNAUTHORIZED, "A valid upload token is required")
            return

        try:
            filename = unquote(self.path[len(UPLOAD_PREFIX):], errors="strict")
        except UnicodeError:
            filename = ""
        if not is_watchable_filename(filename):
            self._reject(HTTPStatus.BAD_REQUEST, "Use a simple, non-temporary filename")
            return

        body = self._read_body()
        if body is None:
            return
        try:
            status = self._save_upload(filename, body)
        except OSError as error:
            self.log_error("Upload save failed: %s", error)
            self._reject(HTTPStatus.INTERNAL_SERVER_ERROR, "Could not save the upload")
            return
        if status == HTTPStatus.CONFLICT:
            self._reject(status, "Filename conflicts with an existing entry")
            return
        self._reply(status, {"status": "accepted", "filename": filename, "bytes": len(body)})


def serve(
    directory: Path, token_file: Path, bind: IPv4Address, port: int,
    tls_cert: Path | None, tls_key: Path | None,
) -> None:
    directory = directory.resolve()
    config_files = (path for path in (token_file, tls_cert, tls_key) if path is not None)
    if any(path.resolve().is_relative_to(directory) for path in config_files):
        raise ValueError("Keep the token and TLS files outside the watched directory")
    if bind.is_unspecified:
        raise ValueError("Bind to a specific interface address")
    if (tls_cert is None) != (tls_key is None):
        raise ValueError("Specify both --tls-cert and --tls-key")
    if not bind.is_loopback and tls_cert is None:
        raise ValueError("A non-loopback bind requires TLS. Use an SSH tunnel for loopback HTTP.")

    token = read_token(token_file)
    tls = None
    if tls_cert is not None and tls_key is not None:
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(tls_cert, tls_key)
    directory.mkdir(parents=True, exist_ok=True)
    with UploadServer((str(bind), port), directory, token, tls) as server:
        scheme = "https" if tls is not None else "http"
        print(f"MAIN upload endpoint at {scheme}://{bind}:{server.server_port}/files/", flush=True)
        server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    token_parser = commands.add_parser("create-token", help="generate MAIN's upload token")
    token_parser.add_argument("--token-file", type=Path, required=True)
    server_parser = commands.add_parser("serve", help="accept browser or command-line uploads")
    server_parser.add_argument("directory", type=Path)
    server_parser.add_argument("--token-file", type=Path, required=True)
    server_parser.add_argument("--bind", type=IPv4Address, default=IPv4Address("127.0.0.1"))
    server_parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    server_parser.add_argument("--tls-cert", type=Path)
    server_parser.add_argument("--tls-key", type=Path)
    args = parser.parse_args()

    try:
        if args.command == "create-token":
            create_token(args.token_file)
        else:
            serve(args.directory, args.token_file, args.bind, args.port, args.tls_cert, args.tls_key)
    except (OSError, ValueError, OverflowError) as error:
        parser.exit(1, f"MAIN upload error: {error}\n")
    except KeyboardInterrupt:
        print("\nMAIN upload endpoint stopped")


if __name__ == "__main__":
    main()
