"""Per-appliance compound services and per-run state.

``services_for(app)`` attaches one ``CompoundServices`` to an appliance on first
use. Nothing is created for an appliance that never opts in, so the default
appliance is unchanged.
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any

from cpu_llm.compound.audit import GLOBAL_REDACTOR, AuditLog, Redactor
from cpu_llm.compound.budget import ExecutionBudget
from cpu_llm.compound.ledger import ClaimLedger
from cpu_llm.compound.oversight import ApprovalService
from cpu_llm.compound.policy import FeatureFlags, PolicyStore
from cpu_llm.compound.registry import CapabilityRegistry

_ATTACH = threading.Lock()


class ReceiptCache:
    """Bounded LRU keyed by tenant scope, snapshot, capability version and task fingerprint."""

    def __init__(self, capacity: int = 256) -> None:
        self._data: OrderedDict[str, Any] = OrderedDict()
        self._lock = threading.Lock()
        self.capacity = capacity
        self.hits = 0

    def get(self, key: str):
        with self._lock:
            if key in self._data:
                self._data.move_to_end(key)
                self.hits += 1
                return self._data[key]
        return None

    def put(self, key: str, value: Any) -> None:
        with self._lock:
            self._data[key] = value
            self._data.move_to_end(key)
            while len(self._data) > self.capacity:
                self._data.popitem(last=False)


@dataclass
class CompoundServices:
    registry: CapabilityRegistry
    policies: PolicyStore
    audit: AuditLog
    approvals: ApprovalService
    redactor: Redactor = field(default_factory=lambda: GLOBAL_REDACTOR)
    cache: ReceiptCache = field(default_factory=ReceiptCache)
    providers: Any = None          # ProviderRegistry (Phase 3), created on demand
    credentials: Any = None        # CredentialBroker (Phase 3), configured by the operator
    healthcare_engine: Any = None  # ClinicalDecisionEngine adapter (Phase 7)
    snapshot_loader: Any = None    # optional override of the authorized snapshot reader (tests, benchmarks)

    @property
    def flags(self) -> FeatureFlags:
        return self.policies.flags

    @staticmethod
    def create(*, flags: FeatureFlags | None = None, audit_path=None, register_defaults: bool = True) -> "CompoundServices":
        audit = AuditLog(audit_path)
        services = CompoundServices(registry=CapabilityRegistry(), policies=PolicyStore(flags=flags), audit=audit,
                                    approvals=ApprovalService(audit=audit))
        if register_defaults:
            register_default_engines(services)
        return services


def register_default_engines(services: CompoundServices) -> None:
    from cpu_llm.compound.engines.cpu_nodes import register_cpu_engines
    register_cpu_engines(services.registry)
    try:
        from cpu_llm.compound.engines.discovery import register_discovery_engines
    except ImportError:  # pragma: no cover - optional during incremental builds
        pass
    else:
        register_discovery_engines(services.registry)
    from cpu_llm.compound.engines.derive import register_derive_engines
    register_derive_engines(services.registry)
    try:
        from cpu_llm.compound.assistants import register_assistants
    except ImportError:  # pragma: no cover
        pass
    else:
        register_assistants(services)


def services_for(app: Any) -> CompoundServices:
    services = getattr(app, "_compound", None)
    if services is None:
        with _ATTACH:
            services = getattr(app, "_compound", None)
            if services is None:
                services = CompoundServices.create()
                app._compound = services
    return services


@dataclass
class RunState:
    """Mutable state for exactly one orchestrated request."""

    app: Any
    services: CompoundServices
    budget: ExecutionBudget
    options: dict[str, Any]
    ledger: ClaimLedger = field(default_factory=ClaimLedger)
    events: list[dict[str, Any]] = field(default_factory=list)
    external_calls: list[dict[str, Any]] = field(default_factory=list)
    recorded_outputs: dict[str, Any] = field(default_factory=dict)   # replay store for provider outputs
    intents: list[str] = field(default_factory=list)
    hybrid: dict[str, Any] | None = None      # validated hybrid options; discovery engines use them for external work
    snapshot_loader: Any = None    # callable(app, ctx) -> claims.Snapshot; defaults to the authorized reader
    _snapshot: Any = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def snapshot(self, ctx):
        """One frozen authorized snapshot per run, loaded on first use."""
        with self._lock:
            if self._snapshot is None:
                loader = self.snapshot_loader or getattr(self.services, "snapshot_loader", None)
                if loader is None:
                    from cpu_llm.compound.claims import snapshot_for as loader
                self._snapshot = loader(self.app, ctx)
            return self._snapshot

    def event(self, kind: str, **details: Any) -> None:
        with self._lock:
            self.events.append(dict(seq=len(self.events), kind=kind, **details))

    @property
    def registry(self) -> CapabilityRegistry:
        return self.services.registry
