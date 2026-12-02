"""Tenant authorization, disclosure policy and feature flags (Design 06).

Hard rules enforced here cannot be changed by any model output:

* External disclosure is deny-by-default.
* Strict evidence forbids every external, generative and hypothesis capability.
* A capability that is disabled, unvalidated or not enabled for the tenant is never eligible.
* Health data never leaves the appliance unless the tenant policy names the provider
  *and* the ``phi`` data class explicitly.
"""

from __future__ import annotations

import os
import re
import threading
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Iterable, Mapping

POLICY_SCHEMA = "compound-policy-v1"


class DataClass(str, Enum):
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    PERSONAL = "personal"     # PII
    HEALTH = "phi"            # protected health information
    FINANCIAL = "financial"
    CREDENTIAL = "credential"  # never transferable


NEVER_DISCLOSED = frozenset({DataClass.CREDENTIAL})


@dataclass(frozen=True)
class DisclosurePolicy:
    """What may leave the appliance, and to whom. The default allows nothing."""

    allow_external: bool = False
    allowed_providers: frozenset[str] = frozenset()   # provider instance ids
    allowed_data_classes: frozenset[DataClass] = frozenset({DataClass.PUBLIC})
    share_document_text: bool = False                  # False: claims and IDs only, no quotes
    redact_identifiers: bool = True
    max_excerpt_chars: int = 600

    def permits(self, provider_id: str, data_classes: Iterable[DataClass]) -> tuple[bool, str]:
        classes = set(data_classes)
        if not self.allow_external:
            return False, "external disclosure is disabled for this tenant"
        if provider_id not in self.allowed_providers:
            return False, f"provider {provider_id!r} is not allowed by tenant policy"
        if classes & NEVER_DISCLOSED:
            return False, "credential material is never disclosed"
        missing = classes - set(self.allowed_data_classes)
        if missing:
            return False, "data class not permitted: " + ", ".join(sorted(c.value for c in missing))
        return True, "permitted"


class Feature(str, Enum):
    ORCHESTRATION = "orchestration"
    EXTERNAL_INTELLIGENCE = "external_intelligence"
    INPUT_INTERPRETER = "input_interpreter"
    DISCOVERY_SEED = "discovery_seed"
    DISCOVERY_SYNTHESIS = "discovery_synthesis"
    ADAPTIVE_BRIDGE = "adaptive_bridge"
    FINANCE_ASSISTANT = "finance_assistant"
    HEALTHCARE_ASSISTANT = "healthcare_assistant"


# Opt-in request parameters still need their feature on. External intelligence defaults off. The healthcare
# prototype is on; its capability is unvalidated, so the registry refuses it in production environments.
DEFAULT_FEATURES: Mapping[Feature, bool] = {
    Feature.ORCHESTRATION: True,
    Feature.EXTERNAL_INTELLIGENCE: False,
    Feature.INPUT_INTERPRETER: False,
    Feature.DISCOVERY_SEED: True,
    Feature.DISCOVERY_SYNTHESIS: True,
    Feature.ADAPTIVE_BRIDGE: True,
    Feature.FINANCE_ASSISTANT: True,
    Feature.HEALTHCARE_ASSISTANT: True,
}


@dataclass(frozen=True)
class FeatureFlags:
    values: Mapping[Feature, bool] = field(default_factory=lambda: dict(DEFAULT_FEATURES))

    def enabled(self, feature: Feature | str) -> bool:
        return bool(self.values.get(Feature(feature), False))

    def with_overrides(self, overrides: Mapping[str, bool] | None) -> "FeatureFlags":
        if not overrides:
            return self
        values = dict(self.values)
        for key, value in overrides.items():
            if type(value) is not bool:
                raise ValueError(f"feature {key} must be a boolean")
            values[Feature(key)] = value
        return FeatureFlags(values)

    @staticmethod
    def from_env(environ: Mapping[str, str] | None = None) -> "FeatureFlags":
        """``CPU_LLM_FEATURES="external_intelligence,-adaptive_bridge"`` enables or disables features."""
        text = (environ if environ is not None else os.environ).get("CPU_LLM_FEATURES", "")
        values = dict(DEFAULT_FEATURES)
        for item in filter(None, (part.strip() for part in text.split(","))):
            off = item.startswith("-")
            values[Feature(item.lstrip("+-"))] = not off
        return FeatureFlags(values)


@dataclass(frozen=True)
class TenantPolicy:
    tenant_id: str
    enabled_capabilities: frozenset[str] | None = None   # None: every default-enabled capability
    disabled_capabilities: frozenset[str] = frozenset()
    disclosure: DisclosurePolicy = field(default_factory=DisclosurePolicy)
    roles: Mapping[str, frozenset[str]] = field(default_factory=dict)  # caller_id -> roles
    ceilings: Mapping[str, float] = field(default_factory=dict)
    data_classes: frozenset[DataClass] = frozenset({DataClass.INTERNAL})  # classification of tenant sources
    environment: str = "development"                    # development | pilot | production
    policy_version: str = "1"

    def roles_for(self, caller_id: str | None) -> frozenset[str]:
        return frozenset(self.roles.get(caller_id or "", frozenset()))


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str

    def __bool__(self) -> bool:
        return self.allowed


class PolicyStore:
    """Tenant-scoped policies. Lookups never fall back to another tenant's policy."""

    def __init__(self, policies: Iterable[TenantPolicy] = (), *, flags: FeatureFlags | None = None) -> None:
        self._lock = threading.Lock()
        self._policies = {p.tenant_id: p for p in policies}
        self.flags = flags or FeatureFlags.from_env()

    def get(self, tenant_id: str) -> TenantPolicy:
        with self._lock:
            return self._policies.get(tenant_id) or TenantPolicy(tenant_id=tenant_id)

    def put(self, policy: TenantPolicy) -> None:
        with self._lock:
            self._policies[policy.tenant_id] = policy

    def update(self, tenant_id: str, **changes) -> TenantPolicy:
        with self._lock:
            policy = replace(self._policies.get(tenant_id) or TenantPolicy(tenant_id=tenant_id), **changes)
            self._policies[tenant_id] = policy
            return policy


_ID = re.compile(r"^[a-z][a-z0-9_.-]{1,80}$")


def valid_identifier(value: str) -> bool:
    return bool(_ID.match(value or ""))
