"""Append-only, hash-chained audit log with secret redaction.

Every compound event that matters for accountability (credential operations,
approvals, external calls, publication decisions) is appended here. Entries are
chained by SHA-256 so tampering with history is detectable. Values pass through
``Redactor`` first; secrets never reach the log.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterable

from cpu_llm.compound.schemas import canonical_json

_PATTERNS = [
    (re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{16,}\b"), "[REDACTED_KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}\b"), "[REDACTED_KEY]"),
    (re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._~+/\-]{12,}=*"), r"\1 [REDACTED_TOKEN]"),
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\b"), "[REDACTED_JWT]"),
    (re.compile(r"(?i)\b(api[_-]?key|password|secret|token)\b(\s*[:=]\s*)['\"]?[^\s'\",;]{6,}"),
     r"\1\2[REDACTED]"),
]
_IDENTIFIERS = [
    (re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"), "[EMAIL]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[SSN]"),
    (re.compile(r"\b(?:\d[ -]?){13,19}\b"), "[CARD_OR_ACCOUNT]"),
    (re.compile(r"(?<!\w)\+?\d{1,2}[\s.-]?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b"), "[PHONE]"),
]


class Redactor:
    """Scrubs known secret shapes plus every secret value registered at runtime."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._secrets: set[str] = set()

    def register(self, secret: str) -> None:
        if secret and len(secret) >= 6:
            with self._lock:
                self._secrets.add(secret)

    def forget(self, secret: str) -> None:
        with self._lock:
            self._secrets.discard(secret)

    def scrub(self, text: str, *, identifiers: bool = False) -> str:
        if not isinstance(text, str):
            return text
        with self._lock:
            secrets = sorted(self._secrets, key=len, reverse=True)
        for secret in secrets:
            text = text.replace(secret, "[REDACTED_SECRET]")
        for pattern, replacement in _PATTERNS:
            text = pattern.sub(replacement, text)
        if identifiers:
            for pattern, replacement in _IDENTIFIERS:
                text = pattern.sub(replacement, text)
        return text

    def scrub_value(self, value: Any, *, identifiers: bool = False) -> Any:
        if isinstance(value, str):
            return self.scrub(value, identifiers=identifiers)
        if isinstance(value, dict):
            return {k: ("[REDACTED]" if re.search(r"(?i)secret|password|api_key|token$", str(k))
                        and isinstance(v, str) else self.scrub_value(v, identifiers=identifiers))
                    for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [self.scrub_value(v, identifiers=identifiers) for v in value]
        return value


GLOBAL_REDACTOR = Redactor()


class AuditLog:
    """In-memory chain with an optional JSON-lines file (created with 0600 permissions)."""

    def __init__(self, path: str | Path | None = None, *, redactor: Redactor | None = None,
                 clock: Callable[[], float] = time.time) -> None:
        self._lock = threading.Lock()
        self._entries: list[dict[str, Any]] = []
        self._path = Path(path) if path else None
        self.redactor = redactor or GLOBAL_REDACTOR
        self.clock = clock
        self._head = "0" * 64
        if self._path is not None and self._path.exists():
            for line in self._path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    entry = json.loads(line)
                    self._entries.append(entry)
                    self._head = entry["hash"]

    def append(self, event: str, *, tenant_id: str, actor: str | None = None, outcome: str = "ok",
               **details: Any) -> dict[str, Any]:
        with self._lock:
            body = dict(seq=len(self._entries), ts=round(self.clock(), 3), event=event, tenant_id=tenant_id,
                        actor=actor, outcome=outcome,
                        details=self.redactor.scrub_value(details, identifiers=False), prev=self._head)
            body["hash"] = hashlib.sha256(canonical_json(body).encode()).hexdigest()
            self._entries.append(body)
            self._head = body["hash"]
            if self._path is not None:
                new = not self._path.exists()
                self._path.parent.mkdir(parents=True, exist_ok=True)
                with open(self._path, "a", encoding="utf-8") as handle:
                    handle.write(json.dumps(body, sort_keys=True) + "\n")
                if new:
                    os.chmod(self._path, 0o600)
            return dict(body)

    def entries(self, *, tenant_id: str | None = None, event: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            rows = list(self._entries)
        return [dict(r) for r in rows if (tenant_id is None or r["tenant_id"] == tenant_id)
                and (event is None or r["event"] == event)]

    def verify_chain(self) -> bool:
        head = "0" * 64
        with self._lock:
            rows = list(self._entries)
        for row in rows:
            body = {k: v for k, v in row.items() if k != "hash"}
            if body["prev"] != head or hashlib.sha256(canonical_json(body).encode()).hexdigest() != row["hash"]:
                return False
            head = row["hash"]
        return True

    def export(self, tenant_id: str) -> str:
        return "\n".join(json.dumps(r, sort_keys=True) for r in self.entries(tenant_id=tenant_id))


def contains_secret(texts: Iterable[str], secrets: Iterable[str]) -> bool:
    joined = "\n".join(t for t in texts if isinstance(t, str))
    return any(s and s in joined for s in secrets)
