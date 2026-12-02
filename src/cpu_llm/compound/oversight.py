"""Reusable human-in-the-loop approval protocol (Design 06, Design 07).

A consequential action never executes on model or engine output alone. The
protocol creates a pending approval bound to the tenant, requester, exact payload
hash, evidence snapshot, policy version, expiry and required reviewer role. A
human reviewer approves, rejects or escalates. ``authorize_execution``
re-validates everything immediately before an approved action and consumes the
approval exactly once (idempotency).

Rules enforced here:

* Only human principals review. Model, provider or engine principals are refused.
* Separation of duties: the requester can never approve; optionally N distinct approvers.
* A changed payload, expiry, rejection, revocation or lost role blocks execution.
* Every transition is appended to the audit log.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Any, Callable, Mapping

from cpu_llm.compound.audit import AuditLog
from cpu_llm.compound.registry import RiskTier
from cpu_llm.compound.schemas import canonical_json, digest

APPROVAL_SCHEMA = "approval-request-v1"
_NON_HUMAN = ("model:", "provider:", "engine:", "llm:", "system:")


class ApprovalState(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    ESCALATED = "escalated"
    EXPIRED = "expired"
    REVOKED = "revoked"
    CONSUMED = "consumed"


class OversightError(PermissionError):
    pass


@dataclass(frozen=True)
class Principal:
    """An authenticated actor. ``kind`` must be ``human`` to review."""

    principal_id: str
    tenant_id: str
    roles: frozenset[str] = frozenset()
    kind: str = "human"

    @property
    def is_human(self) -> bool:
        return self.kind == "human" and not self.principal_id.startswith(_NON_HUMAN)


@dataclass(frozen=True)
class ApprovalPolicy:
    required_role: str
    approvals_required: int = 1
    ttl_seconds: float = 3600.0
    separation_of_duties: bool = True
    escalation_role: str | None = None


DEFAULT_POLICIES: Mapping[str, ApprovalPolicy] = {
    "finance.action": ApprovalPolicy(required_role="finance_approver", approvals_required=2,
                                     ttl_seconds=900, escalation_role="finance_controller"),
    "finance.review": ApprovalPolicy(required_role="finance_reviewer", ttl_seconds=86400),
    "healthcare.review": ApprovalPolicy(required_role="physician", ttl_seconds=86400,
                                        escalation_role="attending_physician"),
    "healthcare.action": ApprovalPolicy(required_role="physician", approvals_required=1, ttl_seconds=900,
                                        escalation_role="attending_physician"),
}


def payload_hash(payload: Any) -> str:
    return digest(payload, length=64)


@dataclass(frozen=True)
class ApprovalRequest:
    approval_id: str
    tenant_id: str
    requested_by: str
    action: str                     # policy key, for example "finance.action"
    risk_tier: RiskTier
    payload_sha256: str
    summary: str
    rationale: str
    uncertainty: str
    consequences: str
    evidence_snapshot: str | None
    policy_version: str
    required_role: str
    approvals_required: int
    created_at: float
    expires_at: float
    state: ApprovalState = ApprovalState.PENDING
    approvals: tuple[str, ...] = ()
    decisions: tuple[Mapping[str, Any], ...] = ()
    priority: str = "routine"       # routine | urgent
    schema_version: str = APPROVAL_SCHEMA

    def public(self) -> dict[str, Any]:
        return dict(schema=self.schema_version, approval_id=self.approval_id, tenant_id=self.tenant_id,
                    action=self.action, risk_tier=self.risk_tier.value, state=self.state.value,
                    payload_sha256=self.payload_sha256, summary=self.summary, rationale=self.rationale,
                    uncertainty=self.uncertainty, consequences=self.consequences,
                    evidence_snapshot=self.evidence_snapshot, policy_version=self.policy_version,
                    required_role=self.required_role, approvals_required=self.approvals_required,
                    approvals=len(self.approvals), expires_at=self.expires_at, priority=self.priority)


class ApprovalService:
    def __init__(self, *, audit: AuditLog | None = None, policies: Mapping[str, ApprovalPolicy] | None = None,
                 clock: Callable[[], float] = time.time,
                 role_resolver: Callable[[str, str], frozenset[str]] | None = None) -> None:
        self._lock = threading.RLock()
        self._requests: dict[str, ApprovalRequest] = {}
        self.audit = audit or AuditLog()
        self.policies = dict(DEFAULT_POLICIES if policies is None else policies)
        self.clock = clock
        # Current roles at execution time (roles may have been revoked since review).
        self.role_resolver = role_resolver

    # -- creation ---------------------------------------------------------------------------------
    def request(self, *, tenant_id: str, requested_by: Principal, action: str, payload: Any, summary: str,
                rationale: str, uncertainty: str, consequences: str, evidence_snapshot: str | None,
                policy_version: str, risk_tier: RiskTier = RiskTier.CONSEQUENTIAL,
                priority: str = "routine") -> ApprovalRequest:
        if requested_by.tenant_id != tenant_id:
            raise OversightError("requester belongs to another tenant")
        policy = self.policies.get(action)
        if policy is None:
            raise OversightError(f"no approval policy for action {action!r}")
        if priority not in ("routine", "urgent"):
            raise ValueError("priority must be routine or urgent")
        now = self.clock()
        item = ApprovalRequest(
            approval_id="apr-" + uuid.uuid4().hex[:20], tenant_id=tenant_id, requested_by=requested_by.principal_id,
            action=action, risk_tier=risk_tier, payload_sha256=payload_hash(payload), summary=summary,
            rationale=rationale, uncertainty=uncertainty, consequences=consequences,
            evidence_snapshot=evidence_snapshot, policy_version=policy_version, required_role=policy.required_role,
            approvals_required=policy.approvals_required, created_at=now, expires_at=now + policy.ttl_seconds,
            priority=priority, state=ApprovalState.ESCALATED if priority == "urgent" else ApprovalState.PENDING)
        with self._lock:
            self._requests[item.approval_id] = item
        self.audit.append("approval.requested", tenant_id=tenant_id, actor=requested_by.principal_id,
                          approval_id=item.approval_id, action=action, payload_sha256=item.payload_sha256,
                          priority=priority, risk_tier=risk_tier.value)
        return item

    def get(self, tenant_id: str, approval_id: str) -> ApprovalRequest:
        with self._lock:
            item = self._requests.get(approval_id)
        if item is None or item.tenant_id != tenant_id:
            raise OversightError("approval not found")   # never reveal another tenant's approvals
        return self._expire(item)

    def pending(self, tenant_id: str, role: str | None = None) -> list[ApprovalRequest]:
        with self._lock:
            items = [i for i in self._requests.values() if i.tenant_id == tenant_id]
        items = [self._expire(i) for i in items]
        return sorted((i for i in items if i.state in (ApprovalState.PENDING, ApprovalState.ESCALATED)
                       and (role is None or i.required_role == role)),
                      key=lambda i: (i.priority != "urgent", i.created_at))

    # -- review -----------------------------------------------------------------------------------
    def _reviewer_check(self, item: ApprovalRequest, reviewer: Principal, *, role: str | None = None) -> None:
        if not reviewer.is_human:
            raise OversightError("only a human reviewer can decide an approval")
        if reviewer.tenant_id != item.tenant_id:
            raise OversightError("approval not found")
        needed = role or item.required_role
        if needed not in reviewer.roles:
            raise OversightError(f"reviewer lacks the {needed} role")
        policy = self.policies[item.action]
        if policy.separation_of_duties and reviewer.principal_id == item.requested_by:
            raise OversightError("separation of duties: the requester cannot approve")
        if reviewer.principal_id in item.approvals:
            raise OversightError("this reviewer has already approved")

    def approve(self, tenant_id: str, approval_id: str, reviewer: Principal, *, payload: Any,
                note: str = "") -> ApprovalRequest:
        """Approval binds to the payload the reviewer actually saw."""
        with self._lock:
            item = self._expire(self.get(tenant_id, approval_id))
            if item.state not in (ApprovalState.PENDING, ApprovalState.ESCALATED):
                raise OversightError(f"approval is {item.state.value}")
            self._reviewer_check(item, reviewer)
            if payload_hash(payload) != item.payload_sha256:
                raise OversightError("payload differs from the approval request")
            approvals = (*item.approvals, reviewer.principal_id)
            state = ApprovalState.APPROVED if len(approvals) >= item.approvals_required else item.state
            item = replace(item, approvals=approvals, state=state, decisions=(*item.decisions, dict(
                decision="approve", reviewer=reviewer.principal_id, at=self.clock(), note=note[:500])))
            self._requests[approval_id] = item
        self.audit.append("approval.approved", tenant_id=tenant_id, actor=reviewer.principal_id,
                          approval_id=approval_id, state=item.state.value, approvals=len(item.approvals))
        return item

    def reject(self, tenant_id: str, approval_id: str, reviewer: Principal, *, reason: str) -> ApprovalRequest:
        return self._decide(tenant_id, approval_id, reviewer, ApprovalState.REJECTED, reason)

    def escalate(self, tenant_id: str, approval_id: str, reviewer: Principal, *, reason: str) -> ApprovalRequest:
        item = self._decide(tenant_id, approval_id, reviewer, ApprovalState.ESCALATED, reason)
        policy = self.policies[item.action]
        if policy.escalation_role:
            with self._lock:
                item = replace(item, required_role=policy.escalation_role)
                self._requests[approval_id] = item
        return item

    def revoke(self, tenant_id: str, approval_id: str, actor: Principal, *, reason: str) -> ApprovalRequest:
        if actor.principal_id != self.get(tenant_id, approval_id).requested_by:
            self._reviewer_check(self.get(tenant_id, approval_id), actor)
        return self._decide(tenant_id, approval_id, actor, ApprovalState.REVOKED, reason, check=False)

    def _decide(self, tenant_id, approval_id, reviewer, state, reason, *, check=True):
        with self._lock:
            item = self._expire(self.get(tenant_id, approval_id))
            if item.state in (ApprovalState.CONSUMED, ApprovalState.REJECTED, ApprovalState.EXPIRED,
                              ApprovalState.REVOKED):
                raise OversightError(f"approval is {item.state.value}")
            if check:
                if not reviewer.is_human or reviewer.tenant_id != tenant_id or item.required_role not in reviewer.roles:
                    raise OversightError("reviewer is not authorized for this approval")
            item = replace(item, state=state, decisions=(*item.decisions, dict(
                decision=state.value, reviewer=reviewer.principal_id, at=self.clock(), note=reason[:500])))
            self._requests[approval_id] = item
        self.audit.append(f"approval.{state.value}", tenant_id=tenant_id, actor=reviewer.principal_id,
                          approval_id=approval_id, reason=reason[:500])
        return item

    def _expire(self, item: ApprovalRequest) -> ApprovalRequest:
        if item.state in (ApprovalState.PENDING, ApprovalState.ESCALATED, ApprovalState.APPROVED) \
                and self.clock() >= item.expires_at:
            item = replace(item, state=ApprovalState.EXPIRED)
            self._requests[item.approval_id] = item
            self.audit.append("approval.expired", tenant_id=item.tenant_id, actor=None,
                              approval_id=item.approval_id)
        return item

    # -- execution gate ---------------------------------------------------------------------------
    def authorize_execution(self, tenant_id: str, approval_id: str, *, executor: Principal, payload: Any,
                            policy_version: str) -> ApprovalRequest:
        """Revalidate immediately before an action and consume the approval exactly once."""
        with self._lock:
            item = self._expire(self.get(tenant_id, approval_id))
            reason = None
            if item.state is not ApprovalState.APPROVED:
                reason = f"approval is {item.state.value}"
            elif payload_hash(payload) != item.payload_sha256:
                reason = "payload changed after approval"
            elif policy_version != item.policy_version:
                reason = "policy version changed after approval"
            elif executor.tenant_id != tenant_id:
                reason = "approval not found"
            elif self.role_resolver is not None:
                for reviewer in item.approvals:
                    if item.required_role not in self.role_resolver(tenant_id, reviewer):
                        reason = "an approver no longer holds the required role"
                        break
            if reason is not None:
                self.audit.append("approval.execution_denied", tenant_id=tenant_id, actor=executor.principal_id,
                                  outcome="denied", approval_id=approval_id, reason=reason)
                raise OversightError(reason)
            item = replace(item, state=ApprovalState.CONSUMED)
            self._requests[approval_id] = item
        self.audit.append("approval.consumed", tenant_id=tenant_id, actor=executor.principal_id,
                          approval_id=approval_id, payload_sha256=item.payload_sha256)
        return item

    def history(self, tenant_id: str, approval_id: str) -> list[dict[str, Any]]:
        return [e for e in self.audit.entries(tenant_id=tenant_id) if e["details"].get("approval_id") == approval_id]


def review_notice(item: ApprovalRequest) -> dict[str, Any]:
    """What a client displays to the reviewer (no hidden fields, no secrets)."""
    return dict(item.public(), display=canonical_json(dict(summary=item.summary, rationale=item.rationale,
                                                           uncertainty=item.uncertainty,
                                                           consequences=item.consequences)))
