from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import shutil
import struct
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .models import utc_now

_MAGIC = b"AFENC1\0"


def encrypt_file(source: str | Path, output: str | Path, passphrase: str, *, iterations: int = 600_000) -> Path:
    if not passphrase:
        raise ValueError("passphrase must not be empty")
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.hazmat.primitives import hashes
    except ImportError as exc:
        raise RuntimeError("Install agent-forensics[crypto] to use encrypted archives") from exc
    source_path = Path(source).resolve()
    output_path = Path(output).resolve()
    salt = os.urandom(16)
    nonce = os.urandom(12)
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=iterations)
    key = kdf.derive(passphrase.encode("utf-8"))
    ciphertext = AESGCM(key).encrypt(nonce, source_path.read_bytes(), _MAGIC)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(_MAGIC + struct.pack(">I", iterations) + salt + nonce + ciphertext)
    return output_path


def decrypt_file(source: str | Path, output: str | Path, passphrase: str) -> Path:
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.hazmat.primitives import hashes
    except ImportError as exc:
        raise RuntimeError("Install agent-forensics[crypto] to use encrypted archives") from exc
    raw = Path(source).read_bytes()
    if not raw.startswith(_MAGIC) or len(raw) < len(_MAGIC) + 32:
        raise ValueError("Not an Agent Forensics encrypted file")
    offset = len(_MAGIC)
    iterations = struct.unpack(">I", raw[offset:offset + 4])[0]
    offset += 4
    salt, nonce, ciphertext = raw[offset:offset + 16], raw[offset + 16:offset + 28], raw[offset + 28:]
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=iterations)
    key = kdf.derive(passphrase.encode("utf-8"))
    plaintext = AESGCM(key).decrypt(nonce, ciphertext, _MAGIC)
    output_path = Path(output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(plaintext)
    return output_path


def sign_file(path: str | Path, secret: str, *, output: str | Path | None = None) -> Path:
    if not secret:
        raise ValueError("secret must not be empty")
    source = Path(path).resolve()
    digest = hmac.new(secret.encode("utf-8"), source.read_bytes(), hashlib.sha256).hexdigest()
    signature = Path(output).resolve() if output else source.with_suffix(source.suffix + ".sig.json")
    value = {"algorithm": "HMAC-SHA256", "file": source.name, "sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "signature": digest, "created_at": utc_now()}
    signature.write_text(json.dumps(value, indent=2, sort_keys=True), encoding="utf-8")
    return signature


def verify_signature(path: str | Path, signature: str | Path, secret: str) -> bool:
    source = Path(path).resolve()
    value = json.loads(Path(signature).read_text(encoding="utf-8"))
    expected = hmac.new(secret.encode("utf-8"), source.read_bytes(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(str(value.get("signature", "")), expected) and value.get("sha256") == hashlib.sha256(source.read_bytes()).hexdigest()


def append_audit_event(path: str | Path, action: str, payload: dict[str, Any]) -> dict[str, Any]:
    audit = Path(path).resolve()
    audit.parent.mkdir(parents=True, exist_ok=True)
    previous = "0" * 64
    if audit.exists():
        lines = [line for line in audit.read_text(encoding="utf-8").splitlines() if line.strip()]
        if lines:
            previous = str(json.loads(lines[-1]).get("hash", previous))
    event = {"timestamp": utc_now(), "action": action, "payload": payload, "previous_hash": previous}
    encoded = json.dumps(event, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    event["hash"] = hashlib.sha256(previous.encode("ascii") + encoded).hexdigest()
    with audit.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
    return event


def verify_audit_log(path: str | Path) -> dict[str, Any]:
    audit = Path(path).resolve()
    previous = "0" * 64
    count = 0
    if not audit.exists():
        return {"valid": True, "events": 0}
    for number, line in enumerate(audit.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        event = json.loads(line)
        current = str(event.pop("hash", ""))
        if event.get("previous_hash") != previous:
            return {"valid": False, "events": count, "line": number, "reason": "previous_hash mismatch"}
        encoded = json.dumps(event, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        expected = hashlib.sha256(previous.encode("ascii") + encoded).hexdigest()
        if not hmac.compare_digest(current, expected):
            return {"valid": False, "events": count, "line": number, "reason": "hash mismatch"}
        previous = current
        count += 1
    return {"valid": True, "events": count, "head": previous}


def purge_traces(store: str | Path, *, older_than_days: int, dry_run: bool = False) -> dict[str, Any]:
    if older_than_days < 0:
        raise ValueError("older_than_days must be >= 0")
    root = Path(store).expanduser().resolve()
    cutoff = time.time() - older_than_days * 86400
    selected: list[str] = []
    bytes_selected = 0
    if root.exists():
        for child in root.iterdir():
            if not child.is_dir() or not (child / "manifest.json").exists():
                continue
            if child.stat().st_mtime <= cutoff:
                selected.append(child.name)
                bytes_selected += sum(p.stat().st_size for p in child.rglob("*") if p.is_file())
                if not dry_run:
                    shutil.rmtree(child)
    return {"dry_run": dry_run, "traces": len(selected), "trace_ids": sorted(selected), "bytes": bytes_selected}
