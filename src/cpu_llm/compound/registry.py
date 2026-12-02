"""Intelligence Capability Registry (Design 06, Design 01 section 3, Design 07).

Every engine - existing CPU nodes, external providers, discovery services and
domain assistants - registers one ``CapabilityManifest``. The orchestrator plans
only from manifests; it never imports engines directly. Eligibility is decided
by policy first (hard filter), then by capability match.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Any, Callable, Iterable, Mapping

from cpu_llm.compound.domains import IntelligenceDomain
from cpu_llm.compound.policy import (DataClass, Decision, Feature, FeatureFlags, TenantPolicy,
                                     valid_identifier)
from cpu_llm.compound.schemas import canonical_json, digest

if TYPE_CHECKING:  # pragma: no cover
    from cpu_llm.compound.context import RequestContext

MANIFEST_SCHEMA = "capability-manifest-v1"


class RiskTier(str, Enum):
    READ_ONLY = "read_only"               # low-risk analysis
    REVIEW_REQUIRED = "review_required"   # recommendation needing a qualified human
    CONSEQUENTIAL = "consequential"       # action; needs a bound approval


class ValidationStatus(str, Enum):
    VALIDATED = "validated"
    EXPERIMENTAL = "experimental"
    UNVALIDATED = "unvalidated"   # never receives production requests


@dataclass(frozen=True)
class CapabilityManifest:
    capability_id: str
    version: str
    domain: IntelligenceDomain
    task_types: frozenset[str]
    description: str
    input_schema: str = "text-query-v1"
    output_schema: str = "compound-result-v1"
    required_evidence: str = "authorized_snapshot"     # none | authorized_snapshot | supplied_fields
    dependencies: tuple[str, ...] = ()                   # capability ids that must run first
    produces: frozenset[str] = frozenset()               # epistemic statuses it may emit
    limitations: tuple[str, ...] = ()
    failure_codes: tuple[str, ...] = ()
    verification: str = "existing_node_checks"
    permissions: frozenset[str] = frozenset()            # caller roles required (empty: any reader)
    incompatible_with: frozenset[str] = frozenset()
    concurrency_safe: bool = False
    cacheable: bool = False                              # deterministic output for identical input+scope
    external: bool = False                               # sends data off the appliance
    generative: bool = False                             # learned generation (disabled in strict mode)
    hypothesis: bool = False                             # emits unverified hypotheses (disabled in strict)
    strict_compatible: bool = False                      # may run under strict evidence
    risk_tier: RiskTier = RiskTier.READ_ONLY
    validation: ValidationStatus = ValidationStatus.VALIDATED
    default_enabled: bool = True
    feature: Feature | None = None                       # feature flag that gates it
    data_classes: frozenset[DataClass] = frozenset()     # classes it reads beyond tenant default
    estimated_latency_ms: int = 1000
    estimated_cost_micro_usd: int = 0
    priority: int = 100                                  # fixed policy priority; lower runs first
    deterministic_key: str = ""

    def __post_init__(self) -> None:
        if not valid_identifier(self.capability_id):
            raise ValueError(f"invalid capability id {self.capability_id!r}")
        if not self.version or not self.task_types:
            raise ValueError("a manifest needs a version and at least one task type")
        if self.external and self.strict_compatible:
            raise ValueError("an external capability can never be strict-compatible")
        if (self.generative or self.hypothesis) and self.strict_compatible:
            raise ValueError("generative and hypothesis capabilities are not strict-compatible")
        if not self.deterministic_key:
            object.__setattr__(self, "deterministic_key", f"{self.priority:05d}:{self.capability_id}")

    @property
    def manifest_digest(self) -> str:
        return digest(self.describe())

    def describe(self) -> dict[str, Any]:
        """Public description sent to planners or (sanitized) to an input interpreter."""
        return dict(schema=MANIFEST_SCHEMA, capability_id=self.capability_id, version=self.version,
                    domain=self.domain.value, task_types=sorted(self.task_types), description=self.description,
                    input_schema=self.input_schema, output_schema=self.output_schema,
                    required_evidence=self.required_evidence, dependencies=list(self.dependencies),
                    produces=sorted(self.produces), limitations=list(self.limitations),
                    failure_codes=list(self.failure_codes), verification=self.verification,
                    permissions=sorted(self.permissions), incompatible_with=sorted(self.incompatible_with),
                    concurrency_safe=self.concurrency_safe, cacheable=self.cacheable, external=self.external, generative=self.generative,
                    hypothesis=self.hypothesis, strict_compatible=self.strict_compatible,
                    risk_tier=self.risk_tier.value, validation=self.validation.value,
                    default_enabled=self.default_enabled,
                    feature=None if self.feature is None else self.feature.value,
                    data_classes=sorted(c.value for c in self.data_classes),
                    estimated_latency_ms=self.estimated_latency_ms,
                    estimated_cost_micro_usd=self.estimated_cost_micro_usd, priority=self.priority)


class Engine:
    """Base class for an executable capability. Subclasses set ``manifest`` and implement ``run``."""

    manifest: CapabilityManifest

    def run(self, ctx: "RequestContext", task, services) -> Any:  # pragma: no cover - interface
        raise NotImplementedError

    def health(self) -> str:
        return "ok"


class RegistryError(ValueError):
    pass


class CapabilityRegistry:
    """Thread-safe, versioned registry. Re-registering the same id needs a new version."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._engines: dict[str, Engine] = {}
        self._history: list[tuple[str, str, str]] = []

    def register(self, engine: Engine, *, replace: bool = False) -> None:
        manifest = getattr(engine, "manifest", None)
        if not isinstance(manifest, CapabilityManifest):
            raise RegistryError("an engine needs a CapabilityManifest")
        canonical_json(manifest.describe())  # validates serializability
        with self._lock:
            current = self._engines.get(manifest.capability_id)
            if current is not None and not replace:
                raise RegistryError(f"{manifest.capability_id} is already registered")
            if current is not None and current.manifest.version == manifest.version \
                    and current.manifest.manifest_digest != manifest.manifest_digest:
                raise RegistryError("a changed manifest needs a new version")
            for dependency in manifest.dependencies:
                if dependency == manifest.capability_id:
                    raise RegistryError("a capability cannot depend on itself")
            self._engines[manifest.capability_id] = engine
            self._history.append((manifest.capability_id, manifest.version, manifest.manifest_digest))

    def unregister(self, capability_id: str) -> None:
        with self._lock:
            self._engines.pop(capability_id, None)

    def get(self, capability_id: str) -> Engine:
        with self._lock:
            engine = self._engines.get(capability_id)
        if engine is None:
            raise RegistryError(f"unknown capability {capability_id!r}")
        return engine

    def has(self, capability_id: str) -> bool:
        with self._lock:
            return capability_id in self._engines

    def manifests(self) -> list[CapabilityManifest]:
        with self._lock:
            engines = list(self._engines.values())
        return sorted((e.manifest for e in engines), key=lambda m: m.deterministic_key)

    def for_task_type(self, task_type: str) -> list[CapabilityManifest]:
        return [m for m in self.manifests() if task_type in m.task_types]

    def versions(self) -> dict[str, str]:
        return {m.capability_id: m.version for m in self.manifests()}

    def authorize(self, manifest: CapabilityManifest, *, policy: TenantPolicy, flags: FeatureFlags,
                  strict: bool, caller_roles: Iterable[str] = (), environment: str | None = None) -> Decision:
        """Hard policy filter. Runs before any engine, cache or snapshot access."""
        if strict and not manifest.strict_compatible:
            return Decision(False, "strict evidence mode disables this capability")
        if manifest.feature is not None and not flags.enabled(manifest.feature):
            return Decision(False, f"feature {manifest.feature.value} is disabled")
        if manifest.capability_id in policy.disabled_capabilities:
            return Decision(False, "disabled by tenant policy")
        enabled = policy.enabled_capabilities
        if enabled is not None and manifest.capability_id not in enabled:
            return Decision(False, "not enabled for this tenant")
        if enabled is None and not manifest.default_enabled:
            return Decision(False, "requires explicit tenant enablement")
        env = environment or policy.environment
        if manifest.validation is ValidationStatus.UNVALIDATED and env == "production":
            return Decision(False, "unvalidated capabilities cannot receive production requests")
        missing = set(manifest.permissions) - set(caller_roles)
        if missing:
            return Decision(False, "caller lacks role: " + ", ".join(sorted(missing)))
        if manifest.external and not policy.disclosure.allow_external:
            return Decision(False, "external disclosure is disabled for this tenant")
        try:
            health = self.get(manifest.capability_id).health()
        except RegistryError:
            return Decision(False, "not registered")
        if health != "ok":
            return Decision(False, f"capability health: {health}")
        return Decision(True, "eligible")

    def eligible(self, task_type: str, **kwargs) -> list[tuple[CapabilityManifest, Decision]]:
        return [(m, self.authorize(m, **kwargs)) for m in self.for_task_type(task_type)]


def manifest(capability_id: str, version: str, domain: IntelligenceDomain, task_types: Iterable[str],
             description: str, **values: Any) -> CapabilityManifest:
    """Concise constructor accepting plain iterables."""
    for key in ("produces", "permissions", "incompatible_with", "data_classes"):
        if key in values:
            values[key] = frozenset(values[key])
    for key in ("dependencies", "limitations", "failure_codes"):
        if key in values:
            values[key] = tuple(values[key])
    return CapabilityManifest(capability_id=capability_id, version=version, domain=domain,
                              task_types=frozenset(task_types), description=description, **values)


class FunctionEngine(Engine):
    """Wrap a plain function as an engine (used by tests and lightweight adapters)."""

    def __init__(self, manifest_: CapabilityManifest, function: Callable[..., Any],
                 health: Callable[[], str] | None = None) -> None:
        self.manifest = manifest_
        self._function = function
        self._health = health

    def run(self, ctx, task, services):
        return self._function(ctx, task, services)

    def health(self) -> str:
        return "ok" if self._health is None else self._health()


def describe_registry(registry: CapabilityRegistry) -> list[Mapping[str, Any]]:
    return [m.describe() for m in registry.manifests()]
