from __future__ import annotations

import hmac
import json
import os
import threading
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from .diagnosis import diagnose_trace
from .integrity import verify_integrity
from .integrations import integration_status
from .replay import replay_trace
from .schema import validate_trace
from .security import append_audit_event
from .storage import TraceBundle
from .version import __version__
from .webapp import render_trace_html, trace_payload

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


@dataclass(slots=True)
class ServerConfig:
    store: Path
    token: str | None = None
    allow_execution: bool = False
    audit_log: Path | None = None


def parse_listen(listen: str) -> tuple[str, int]:
    if listen.startswith("["):
        host, rest = listen[1:].split("]", 1)
        if not rest.startswith(":"):
            raise ValueError("listen must be HOST:PORT")
        return host, int(rest[1:])
    host, port = listen.rsplit(":", 1)
    return host, int(port)


def serve_api(
    listen: str = "127.0.0.1:8765",
    *,
    store: str | Path = ".af/traces",
    token: str | None = None,
    allow_execution: bool = False,
) -> None:
    host, port = parse_listen(listen)
    token = token or os.environ.get("AF_SERVER_TOKEN")
    if host not in LOOPBACK_HOSTS and not token:
        raise ValueError("A bearer token is required when binding outside loopback")
    config = ServerConfig(Path(store).expanduser().resolve(), token, allow_execution)
    config.store.mkdir(parents=True, exist_ok=True)
    config.audit_log = config.store / "server-audit.jsonl"
    server = ThreadingHTTPServer((host, port), handler_factory(config))
    print(f"Agent Forensics server listening on http://{listen} (execution={'enabled' if allow_execution else 'read-only'})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def handler_factory(config: ServerConfig):
    audit_lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        server_version = f"AgentForensics/{__version__}"

        def do_GET(self) -> None:  # noqa: N802
            if not self._authorized():
                return
            parts = [unquote(part) for part in urlparse(self.path).path.split("/") if part]
            try:
                if not parts:
                    self._html(render_dashboard(config.store))
                    return
                if parts == ["api", "v1", "health"]:
                    self._json({"status": "ok", "version": __version__, "execution_enabled": config.allow_execution})
                    return
                if parts == ["api", "v1", "metrics"]:
                    self._json(store_metrics(config.store))
                    return
                if parts == ["api", "v1", "integrations"]:
                    self._json({"integrations": [item.to_dict() for item in integration_status()]})
                    return
                if parts == ["api", "v1", "openapi.json"]:
                    self._json(openapi_document())
                    return
                if parts == ["api", "v1", "traces"]:
                    self._json({"traces": list_traces(config.store)})
                    return
                if len(parts) >= 4 and parts[:3] == ["api", "v1", "traces"]:
                    trace_id = _safe_segment(parts[3])
                    trace = _trace_path(config.store, trace_id)
                    if len(parts) == 4:
                        self._json(trace_payload(trace))
                        return
                    if parts[4:] == ["events"]:
                        self._json({"events": [event.to_dict() for event in TraceBundle(trace).load_events()]})
                        return
                    if parts[4:] == ["validate"]:
                        self._json(validate_trace(trace, strict=True).to_dict())
                        return
                    if parts[4:] == ["integrity"]:
                        self._json(verify_integrity(trace, allow_untracked=True).to_dict())
                        return
                    if len(parts) == 6 and parts[4] == "artifacts":
                        self._artifact(trace, _safe_segment(parts[5]))
                        return
                if len(parts) == 2 and parts[0] == "traces":
                    self._html(render_trace_html(_trace_path(config.store, _safe_segment(parts[1]))))
                    return
                self._error(HTTPStatus.NOT_FOUND, "not_found")
            except FileNotFoundError:
                self._error(HTTPStatus.NOT_FOUND, "trace_not_found")
            except (ValueError, OSError, json.JSONDecodeError) as exc:
                self._error(HTTPStatus.BAD_REQUEST, str(exc))

        def do_POST(self) -> None:  # noqa: N802
            if not self._authorized():
                return
            parts = [unquote(part) for part in urlparse(self.path).path.split("/") if part]
            try:
                if len(parts) == 5 and parts[:3] == ["api", "v1", "traces"] and parts[4] in {"replay", "diagnose"}:
                    if not config.allow_execution:
                        self._error(HTTPStatus.FORBIDDEN, "execution_disabled")
                        return
                    trace = _trace_path(config.store, _safe_segment(parts[3]))
                    body = self._read_json()
                    if parts[4] == "replay":
                        result = replay_trace(
                            trace,
                            timeout=float(body.get("timeout", 600)),
                            sandbox=str(body.get("sandbox", "local")),
                            docker_image=str(body.get("docker_image", "python:3.13-slim")),
                            docker_network=str(body.get("docker_network", "none")),
                        )
                        self._audit("replay", parts[3], result.to_dict())
                        self._json(result.to_dict())
                    else:
                        report = diagnose_trace(
                            trace,
                            trials=int(body.get("trials", 3)),
                            timeout=float(body.get("timeout", 120)),
                            workers=int(body.get("workers", 4)),
                            max_candidates=int(body.get("max_candidates", 50)),
                            use_cache=bool(body.get("use_cache", True)),
                            sandbox=str(body.get("sandbox", "local")),
                            docker_image=str(body.get("docker_image", "python:3.13-slim")),
                            docker_network=str(body.get("docker_network", "none")),
                        )
                        self._audit("diagnose", parts[3], {"top_cause": report.top_cause, "cached": report.cached})
                        self._json(report.to_dict())
                    return
                self._error(HTTPStatus.NOT_FOUND, "not_found")
            except FileNotFoundError:
                self._error(HTTPStatus.NOT_FOUND, "trace_not_found")
            except (ValueError, OSError, json.JSONDecodeError, RuntimeError) as exc:
                self._error(HTTPStatus.BAD_REQUEST, str(exc))

        def _authorized(self) -> bool:
            if not config.token:
                return True
            if not hmac.compare_digest(self.headers.get("authorization", ""), f"Bearer {config.token}"):
                body = b'{"error":"unauthorized"}'
                self.send_response(HTTPStatus.UNAUTHORIZED)
                self.send_header("www-authenticate", "Bearer")
                self._security_headers()
                self.send_header("content-type", "application/json; charset=utf-8")
                self.send_header("content-length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return False
            return True

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("content-length", "0") or 0)
            if length > 1_000_000:
                raise ValueError("request body too large")
            value = json.loads(self.rfile.read(length) if length else b"{}")
            if not isinstance(value, dict):
                raise ValueError("JSON body must be an object")
            return value

        def _artifact(self, trace: Path, name: str) -> None:
            path = trace / name
            if not path.is_file() or path.parent.resolve() != trace.resolve():
                raise FileNotFoundError(name)
            content = path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self._security_headers()
            self.send_header("content-type", "application/octet-stream")
            self.send_header("content-disposition", f'attachment; filename="{name}"')
            self.send_header("content-length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def _json(self, value: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
            body = json.dumps(value, ensure_ascii=False, indent=2, default=str).encode("utf-8")
            self.send_response(status)
            self._security_headers()
            self.send_header("content-type", "application/json; charset=utf-8")
            self.send_header("cache-control", "no-store")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _html(self, value: str) -> None:
            body = value.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self._security_headers()
            self.send_header("content-type", "text/html; charset=utf-8")
            self.send_header("content-security-policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; connect-src 'self'")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _security_headers(self) -> None:
            self.send_header("x-content-type-options", "nosniff")
            self.send_header("x-frame-options", "DENY")
            self.send_header("referrer-policy", "no-referrer")
            self.send_header("permissions-policy", "camera=(), microphone=(), geolocation=()")

        def _error(self, status: HTTPStatus, message: str) -> None:
            self._json({"error": message}, status)

        def _audit(self, action: str, trace_id: str, result: dict[str, Any]) -> None:
            if config.audit_log:
                with audit_lock:
                    append_audit_event(config.audit_log, action, {"trace_id": trace_id, "client": self.client_address[0], "result": result})

        def log_message(self, fmt: str, *args: object) -> None:
            return

    return Handler


def list_traces(store: str | Path) -> list[dict[str, Any]]:
    root = Path(store).expanduser().resolve()
    if not root.exists():
        return []
    traces: list[dict[str, Any]] = []
    for path in sorted(root.iterdir(), reverse=True):
        if not path.is_dir() or not (path / "manifest.json").is_file():
            continue
        try:
            bundle = TraceBundle(path)
            manifest = bundle.load_manifest()
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            continue
        traces.append({
            "trace_id": manifest.trace_id,
            "name": manifest.name,
            "created_at": manifest.created_at,
            "status": manifest.status,
            "exit_code": manifest.exit_code,
            "duration_ms": manifest.duration_ms,
            "event_count": bundle.event_count(),
            "diagnosed": bundle.artifact("diagnosis.json").is_file(),
        })
    traces.sort(key=lambda item: str(item["created_at"]), reverse=True)
    return traces


def store_metrics(store: str | Path) -> dict[str, Any]:
    traces = list_traces(store)
    return {
        "traces": len(traces),
        "passed": sum(item["status"] == "passed" for item in traces),
        "failed": sum(item["status"] == "failed" for item in traces),
        "diagnosed": sum(bool(item["diagnosed"]) for item in traces),
        "events": sum(int(item["event_count"]) for item in traces),
        "duration_ms": sum(int(item.get("duration_ms") or 0) for item in traces),
    }


def openapi_document() -> dict[str, Any]:
    trace_parameter = {
        "name": "trace_id",
        "in": "path",
        "required": True,
        "schema": {"type": "string"},
    }
    secured = [{"bearerAuth": []}]
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "Agent Forensics API",
            "version": __version__,
            "description": "Read-only trace inventory plus opt-in deterministic replay and causal diagnosis.",
        },
        "security": secured,
        "paths": {
            "/api/v1/health": {"get": {"summary": "Health and package version"}},
            "/api/v1/metrics": {"get": {"summary": "Aggregate trace-store metrics"}},
            "/api/v1/integrations": {"get": {"summary": "Local integration readiness matrix"}},
            "/api/v1/openapi.json": {"get": {"summary": "This OpenAPI document"}},
            "/api/v1/traces": {"get": {"summary": "List traces"}},
            "/api/v1/traces/{trace_id}": {"get": {"summary": "Trace manifest, graph and diagnosis", "parameters": [trace_parameter]}},
            "/api/v1/traces/{trace_id}/events": {"get": {"summary": "Trace events", "parameters": [trace_parameter]}},
            "/api/v1/traces/{trace_id}/validate": {"get": {"summary": "Validate stable trace schema", "parameters": [trace_parameter]}},
            "/api/v1/traces/{trace_id}/integrity": {"get": {"summary": "Verify artifact hashes", "parameters": [trace_parameter]}},
            "/api/v1/traces/{trace_id}/artifacts/{name}": {"get": {"summary": "Download one trace artifact", "parameters": [trace_parameter, {"name": "name", "in": "path", "required": True, "schema": {"type": "string"}}]}},
            "/api/v1/traces/{trace_id}/replay": {"post": {"summary": "Replay trace; server must enable execution", "parameters": [trace_parameter]}},
            "/api/v1/traces/{trace_id}/diagnose": {"post": {"summary": "Run counterfactual diagnosis; server must enable execution", "parameters": [trace_parameter]}},
        },
        "components": {
            "securitySchemes": {"bearerAuth": {"type": "http", "scheme": "bearer"}},
            "schemas": {
                "Error": {"type": "object", "properties": {"error": {"type": "string"}}, "required": ["error"]},
            },
        },
    }


def render_dashboard(store: str | Path) -> str:
    data = json.dumps(list_traces(store), ensure_ascii=False).replace("</", "<\\/")
    metrics = json.dumps(store_metrics(store), ensure_ascii=False)
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Agent Forensics Dashboard</title>
<style>:root{{--bg:#07111f;--panel:#0d1b2a;--text:#e8f0f8;--muted:#8da4b8;--cyan:#54d6c8;--line:#27455f;--good:#74e39a;--bad:#ff6b7a}}*{{box-sizing:border-box}}body{{margin:0;background:linear-gradient(135deg,#07111f,#0b132b);color:var(--text);font:14px system-ui,sans-serif}}header{{padding:34px 28px 20px;max-width:1180px;margin:auto}}h1{{font-size:36px;margin:0}}p{{color:var(--muted)}}main{{max-width:1180px;margin:auto;padding:0 28px 48px}}.cards{{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin:10px 0 24px}}.card{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px}}.card b{{font-size:26px;display:block;color:var(--cyan)}}table{{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--line);border-radius:12px;overflow:hidden}}th,td{{padding:13px;text-align:left;border-bottom:1px solid var(--line)}}th{{color:var(--muted)}}a{{color:var(--cyan);text-decoration:none}}.passed{{color:var(--good)}}.failed{{color:var(--bad)}}code{{font-family:ui-monospace,monospace}}@media(max-width:800px){{.cards{{grid-template-columns:repeat(2,1fr)}}}}</style></head>
<body><header><h1>Agent Forensics {__version__}</h1><p>Trace inventory, deterministic replay and counterfactual diagnosis · <a href="/api/v1/openapi.json">OpenAPI</a></p></header><main><div class="cards" id="cards"></div><table><thead><tr><th>Trace</th><th>Status</th><th>Created</th><th>Events</th><th>Duration</th></tr></thead><tbody id="rows"></tbody></table></main>
<script id="data" type="application/json">{data}</script><script id="metrics" type="application/json">{metrics}</script><script>const rows=JSON.parse(document.getElementById('data').textContent),m=JSON.parse(document.getElementById('metrics').textContent);document.getElementById('cards').innerHTML=[['Traces',m.traces],['Passed',m.passed],['Failed',m.failed],['Diagnosed',m.diagnosed],['Events',m.events]].map(x=>`<div class="card"><span>${{x[0]}}</span><b>${{x[1]}}</b></div>`).join('');document.getElementById('rows').innerHTML=rows.map(t=>`<tr><td><a href="/traces/${{encodeURIComponent(t.trace_id)}}"><code>${{t.trace_id}}</code></a><br><small>${{t.name}}</small></td><td class="${{t.status}}">${{t.status}}</td><td>${{t.created_at}}</td><td>${{t.event_count}}</td><td>${{t.duration_ms||0}} ms</td></tr>`).join('')||'<tr><td colspan="5">No traces found.</td></tr>';</script></body></html>'''


def _safe_segment(value: str) -> str:
    if not value or value in {".", ".."} or "/" in value or "\\" in value or "\x00" in value:
        raise ValueError("invalid path segment")
    return value


def _trace_path(store: Path, trace_id: str) -> Path:
    path = (store / trace_id).resolve()
    if path.parent != store.resolve() or not (path / "manifest.json").is_file():
        raise FileNotFoundError(trace_id)
    return path
