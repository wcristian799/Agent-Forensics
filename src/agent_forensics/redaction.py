from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Iterable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_SECRET_KEY = re.compile(r"(?i)(authorization|api[-_]?key|token|secret|password|passwd|cookie|set-cookie|private[-_]?key|client[-_]?secret|session)")
_BEARER = re.compile(r"(?i)bearer\s+[A-Za-z0-9._~+/-]+=*")
_API_KEY = re.compile(r"\b(?:sk|rk|pk|ghp|github_pat|glpat)-[A-Za-z0-9_-]{12,}\b")
_ASSIGNMENT = re.compile(r"(?i)\b(api[-_]?key|token|secret|password|passwd|client[-_]?secret)\s*[:=]\s*([^\s,;]+)")
_JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_PEM = re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----.*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", re.DOTALL)
_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

REDACTED = "[REDACTED]"


@dataclass(slots=True)
class RedactionPolicy:
    redact_emails: bool = False
    custom_patterns: list[re.Pattern[str]] = field(default_factory=list)
    sensitive_query_keys: set[str] = field(default_factory=lambda: {"token", "api_key", "apikey", "key", "secret", "password", "signature", "sig", "code"})

    @classmethod
    def from_patterns(cls, patterns: Iterable[str], *, redact_emails: bool = False) -> "RedactionPolicy":
        return cls(redact_emails=redact_emails, custom_patterns=[re.compile(pattern) for pattern in patterns])


DEFAULT_POLICY = RedactionPolicy()


def redact_text(value: str, policy: RedactionPolicy | None = None) -> str:
    policy = policy or DEFAULT_POLICY
    value = _PEM.sub(REDACTED, value)
    value = _BEARER.sub("Bearer [REDACTED]", value)
    value = _API_KEY.sub(REDACTED, value)
    value = _JWT.sub(REDACTED, value)
    value = _ASSIGNMENT.sub(lambda m: f"{m.group(1)}={REDACTED}", value)
    if policy.redact_emails:
        value = _EMAIL.sub(REDACTED, value)
    for pattern in policy.custom_patterns:
        value = pattern.sub(REDACTED, value)
    return value


def redact_url(value: str, policy: RedactionPolicy | None = None) -> str:
    policy = policy or DEFAULT_POLICY
    try:
        parts = urlsplit(value)
    except ValueError:
        return redact_text(value, policy)
    query = []
    for key, item in parse_qsl(parts.query, keep_blank_values=True):
        query.append((key, REDACTED if key.lower() in policy.sensitive_query_keys or _SECRET_KEY.search(key) else redact_text(item, policy)))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def redact_mapping(value: dict[str, Any], policy: RedactionPolicy | None = None) -> dict[str, Any]:
    policy = policy or DEFAULT_POLICY
    result: dict[str, Any] = {}
    for key, item in value.items():
        if _SECRET_KEY.search(str(key)):
            result[key] = REDACTED
        else:
            result[key] = redact_value(item, policy)
    return result


def redact_value(value: Any, policy: RedactionPolicy | None = None) -> Any:
    policy = policy or DEFAULT_POLICY
    if isinstance(value, str):
        return redact_text(value, policy)
    if isinstance(value, dict):
        return redact_mapping(value, policy)
    if isinstance(value, list):
        return [redact_value(item, policy) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_value(item, policy) for item in value)
    return value
