from __future__ import annotations

import base64
import hashlib
import json
import threading
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping

from .models import utc_now


@dataclass(slots=True)
class Exchange:
    key: str
    method: str
    path: str
    request_body_sha256: str
    status: int
    response_headers: dict[str, str]
    response_body_base64: str
    recorded_at: str

    @property
    def response_body(self) -> bytes:
        return base64.b64decode(self.response_body_base64.encode("ascii"))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "Exchange":
        return cls(**value)


def request_key(method: str, path: str, body: bytes, vary_headers: Mapping[str, str] | None = None) -> str:
    digest = hashlib.sha256()
    digest.update(method.upper().encode("utf-8"))
    digest.update(b"\0")
    digest.update(path.encode("utf-8", errors="replace"))
    digest.update(b"\0")
    digest.update(hashlib.sha256(body).digest())
    if vary_headers:
        for key, value in sorted((str(k).lower(), str(v)) for k, v in vary_headers.items()):
            digest.update(b"\0")
            digest.update(key.encode("utf-8"))
            digest.update(b"=")
            digest.update(value.encode("utf-8", errors="replace"))
    return digest.hexdigest()


class Cassette:
    """Append-only deterministic network cassette.

    Request credentials are deliberately not persisted.  Response bodies are stored
    byte-for-byte so replay is deterministic; keep cassette files private when the
    upstream can return sensitive data.
    """

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        if not self.path.exists():
            self.path.touch()

    def append(
        self,
        *,
        method: str,
        path: str,
        request_body: bytes,
        status: int,
        response_headers: Mapping[str, str],
        response_body: bytes,
        vary_headers: Mapping[str, str] | None = None,
    ) -> Exchange:
        key = request_key(method, path, request_body, vary_headers)
        exchange = Exchange(
            key=key,
            method=method.upper(),
            path=path,
            request_body_sha256=hashlib.sha256(request_body).hexdigest(),
            status=int(status),
            response_headers={str(k): str(v) for k, v in response_headers.items()},
            response_body_base64=base64.b64encode(response_body).decode("ascii"),
            recorded_at=utc_now(),
        )
        with self._lock, self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(exchange.to_dict(), ensure_ascii=False, sort_keys=True) + "\n")
        return exchange

    def lookup(
        self,
        method: str,
        path: str,
        request_body: bytes,
        vary_headers: Mapping[str, str] | None = None,
    ) -> Exchange | None:
        key = request_key(method, path, request_body, vary_headers)
        found: Exchange | None = None
        with self._lock, self.path.open("r", encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                candidate = Exchange.from_dict(json.loads(line))
                if candidate.key == key:
                    found = candidate
        return found

    def count(self) -> int:
        with self._lock, self.path.open("r", encoding="utf-8") as handle:
            return sum(1 for line in handle if line.strip())
