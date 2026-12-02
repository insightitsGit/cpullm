"""Immutable shared execution context (Design 01 section 4, Design 06).

A ``RequestContext`` is created once per request after authentication. It freezes
the tenant, caller scope, policy version, original prompt and its hash. Engines
receive it read-only; it carries no credential material.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field, replace
from typing import Any, Mapping

from cpu_llm.compound.schemas import digest, text_sha256


@dataclass(frozen=True)
class RequestContext:
    request_id: str
    tenant_id: str
    question: str
    question_sha256: str
    caller_id: str | None = None
    allowed_sources: frozenset[str] | None = None   # None: unscoped single-tenant appliance
    roles: frozenset[str] = frozenset()
    strict: bool = False
    policy_version: str = "1"
    snapshot_id: str | None = None
    as_of: int | None = None
    mode: str = "adaptive"
    presentation: Mapping[str, Any] = field(default_factory=dict)
    locale: str = "en"
    caller: Any = field(default=None, repr=False, compare=False)  # original caller object for existing nodes

    @staticmethod
    def create(*, tenant_id: str, question: str, caller_context: Any = None, caller: Any = None,
               strict: bool = False, policy_version: str = "1", as_of: int | None = None, mode: str = "adaptive",
               roles: frozenset[str] = frozenset(), presentation: Mapping[str, Any] | None = None,
               request_id: str | None = None) -> "RequestContext":
        allowed = None
        caller_id = None
        if caller_context is not None:
            allowed = frozenset(caller_context.allowed_sources)
            caller_id = caller_context.caller_id
            request_id = request_id or caller_context.request_id
            if getattr(caller_context, "role", None):
                roles = frozenset(roles) | {caller_context.role}
        return RequestContext(
            request_id=request_id or uuid.uuid4().hex, tenant_id=tenant_id, question=question,
            question_sha256=text_sha256(question), caller_id=caller_id, allowed_sources=allowed,
            roles=frozenset(roles), strict=strict, policy_version=policy_version, as_of=as_of, mode=mode,
            presentation=dict(presentation or {}), caller=caller)

    def with_snapshot(self, snapshot_id: str) -> "RequestContext":
        return replace(self, snapshot_id=snapshot_id)

    @property
    def scope_key(self) -> str:
        """Cache partition: tenant, authorization scope, snapshot and policy."""
        return digest([self.tenant_id, sorted(self.allowed_sources) if self.allowed_sources is not None else None,
                       self.snapshot_id, self.as_of, self.policy_version, self.strict])

    def public(self) -> dict[str, Any]:
        return dict(request_id=self.request_id, tenant_id=self.tenant_id, question_sha256=self.question_sha256,
                    caller_id=self.caller_id, scoped=self.allowed_sources is not None, strict=self.strict,
                    policy_version=self.policy_version, snapshot_id=self.snapshot_id, as_of=self.as_of,
                    mode=self.mode)
