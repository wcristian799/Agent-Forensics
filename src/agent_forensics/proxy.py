from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import Request, urlopen
from uuid import uuid4

from .cassette import Cassette
from .integrity import write_integrity_manifest
from .models import Event, TraceManifest, utc_now
from .redaction import redact_mapping, redact_text, redact_url
from .storage import TraceBundle

MAX_REQUEST_BODY = 32 * 1024 * 1024

HOP_BY_HOP = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "host",
}


def build_upstream_url(upstream: str, path: str) -> str:
    return urljoin(upstream.rstrip("/") + "/", path.lstrip("/"))


def serve_proxy(
    listen: str,
    upstream: str | None,
    store: str | Path = ".af/proxy-traces",
    *,
    mode: str = "record",
    cassette_path: str | Path | None = None,
) -> None:
    if mode not in {"record", "replay", "auto"}:
        raise ValueError("proxy mode must be record, replay or auto")
    if mode in {"record", "auto"} and not upstream:
        raise ValueError("--upstream is required in record and auto modes")
    host, port_text = listen.rsplit(":", 1)
    cassette = Cassette(cassette_path or Path(store) / "network-cassette.jsonl")
    server = ThreadingHTTPServer((host, int(port_text)), _handler_factory(upstream, Path(store), mode, cassette))
    destination = upstream or "cassette-only"
    print(f"Agent Forensics proxy listening on http://{listen} -> {destination} [{mode}]")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def _handler_factory(upstream: str | None, store: Path, mode: str, cassette: Cassette):
    class ProxyHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self) -> None:  # noqa: N802
            self._forward()

        def do_POST(self) -> None:  # noqa: N802
            self._forward()

        def do_PUT(self) -> None:  # noqa: N802
            self._forward()

        def do_PATCH(self) -> None:  # noqa: N802
            self._forward()

        def do_DELETE(self) -> None:  # noqa: N802
            self._forward()

        def do_HEAD(self) -> None:  # noqa: N802
            self._forward(write_body=False)

        def do_OPTIONS(self) -> None:  # noqa: N802
            self._forward()

        def _forward(self, *, write_body: bool = True) -> None:
            try:
                length = int(self.headers.get("content-length", "0") or 0)
            except ValueError:
                self.send_error(400, "invalid content-length")
                return
            if length < 0 or length > MAX_REQUEST_BODY:
                self.send_error(413, "request body too large")
                return
            body = self.rfile.read(length) if length else b""
            headers = {key: value for key, value in self.headers.items() if key.lower() not in HOP_BY_HOP}
            trace_id = f"proxy_{uuid4().hex[:12]}"
            manifest = TraceManifest(
                trace_id=trace_id,
                name="llm-proxy-request",
                created_at=utc_now(),
                command=[],
                cwd="",
                metadata={"network_mode": mode, "cassette": str(cassette.path)},
            )
            bundle = TraceBundle.create(store, manifest)
            bundle.append_event(
                Event(
                    "llm.request",
                    self.command,
                    {
                        "path": redact_url(self.path),
                        "headers": redact_mapping(headers),
                        "body": _safe_body(body),
                    },
                )
            )

            exchange = cassette.lookup(self.command, self.path, body) if mode in {"replay", "auto"} else None
            replayed = exchange is not None
            if exchange is not None:
                response_body = exchange.response_body
                status = exchange.status
                response_headers = exchange.response_headers
            elif mode == "replay":
                response_body = json.dumps({"error": "cassette_miss", "method": self.command, "path": self.path}).encode("utf-8")
                status = 599
                response_headers = {"content-type": "application/json"}
            else:
                assert upstream is not None
                request = Request(build_upstream_url(upstream, self.path), data=body or None, headers=headers, method=self.command)
                try:
                    with urlopen(request, timeout=120) as response:
                        response_body = response.read()
                        status = response.status
                        response_headers = dict(response.headers.items())
                except HTTPError as exc:
                    response_body = exc.read()
                    status = exc.code
                    response_headers = dict(exc.headers.items())
                cassette.append(
                    method=self.command,
                    path=self.path,
                    request_body=body,
                    status=status,
                    response_headers=response_headers,
                    response_body=response_body,
                )

            bundle.append_event(
                Event(
                    "llm.response",
                    str(status),
                    {
                        "status": status,
                        "headers": redact_mapping(response_headers),
                        "body": _safe_body(response_body),
                        "replayed": replayed,
                    },
                )
            )
            manifest.status = "passed" if status < 400 else "failed"
            manifest.exit_code = 0 if status < 400 else 1
            bundle.save_manifest(manifest)
            write_integrity_manifest(bundle.path)

            self.send_response(status)
            for key, value in response_headers.items():
                if key.lower() not in HOP_BY_HOP and key.lower() != "content-length":
                    self.send_header(key, value)
            self.send_header("content-length", str(len(response_body)))
            self.send_header("x-agent-forensics-replay", "1" if replayed else "0")
            self.end_headers()
            if write_body:
                self.wfile.write(response_body)

        def log_message(self, fmt: str, *args: object) -> None:
            print(f"[proxy] {self.address_string()} {fmt % args}")

    return ProxyHandler


def _safe_body(value: bytes) -> object:
    text = value.decode("utf-8", errors="replace")
    try:
        return json.loads(redact_text(text))
    except json.JSONDecodeError:
        return redact_text(text)
