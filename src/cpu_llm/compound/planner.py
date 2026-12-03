"""Deterministic meta-planner (Design 01 section 5, steps 1-2).

Intent -> task type -> eligible capabilities (policy first) -> one engine per task,
chosen by fixed policy priority with stable tie-breaking. No learned router.
Tasks that no eligible engine can serve become explicit plan gaps with a reason;
a general model never impersonates a disabled specialist.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from cpu_llm.compound.intent import TaskSpec
from cpu_llm.compound.registry import CapabilityManifest
from cpu_llm.compound.schemas import TaskEnvelope, digest

PLAN_SCHEMA = "compound-plan-v1"

# Intent -> ordered task types. Research fans out to independent producers.
TASK_TYPES: dict[str, tuple[str, ...]] = {
    "factual": ("factual",), "comparison": ("comparison",), "arithmetic": ("arithmetic",),
    "strict_lookup": ("strict_lookup",), "math": ("math",), "inference": ("inference",),
    "frontier": ("frontier",), "deepen": ("deepen",), "invention": ("invention",),
    "cross_domain": ("cross_domain",), "document": ("document",), "finance": ("finance",),
    "healthcare": ("healthcare",), "research": ("research",), "nammade": ("nammade",),
    "conversation": ("conversation",), "discovery_synthesis": ("discovery_synthesis",),
    "discovery_repair": ("discovery_repair",), "derive": ("derive",),
}
# Under strict evidence only literal lookups and exact arithmetic are possible.
STRICT_TASK_TYPES = {"factual": "strict_lookup", "comparison": "strict_lookup", "arithmetic": "strict_lookup",
                     "strict_lookup": "strict_lookup", "document": "strict_lookup"}


@dataclass(frozen=True)
class PlanGap:
    task_key: str
    intent: str
    query: str
    reason: str
    status: str = "unsupported"   # unsupported | blocked


@dataclass
class Plan:
    tasks: list[TaskEnvelope] = field(default_factory=list)
    gaps: list[PlanGap] = field(default_factory=list)
    specs: list[TaskSpec] = field(default_factory=list)
    decisions: list[dict[str, Any]] = field(default_factory=list)

    def public(self) -> dict[str, Any]:
        return dict(schema=PLAN_SCHEMA,
                    tasks=[dict(task_id=t.task_id, capability=t.capability_id, goal=t.goal,
                                depends_on=list(t.dependencies), origin=t.origin) for t in self.tasks],
                    gaps=[dict(task=g.task_key, intent=g.intent, reason=g.reason, status=g.status) for g in self.gaps],
                    decisions=self.decisions)

    @property
    def digest(self) -> str:
        return digest(self.public())


def _choose(candidates: list[tuple[CapabilityManifest, Any]], *, preferred: str | None = None):
    eligible = [m for m, decision in candidates if decision.allowed]
    if preferred:
        for m in eligible:
            if m.capability_id == preferred:
                return m
    return eligible[0] if eligible else None


def build_plan(specs: list[TaskSpec], *, ctx, services, options: dict[str, Any]) -> Plan:
    policy = services.policies.get(ctx.tenant_id)
    authorize = dict(policy=policy, flags=services.flags, strict=ctx.strict, caller_roles=ctx.roles)
    plan = Plan(specs=list(specs))
    ids_for_key: dict[str, list[str]] = {}
    for spec in specs:
        types = TASK_TYPES.get(spec.intent, ("factual",))
        if ctx.strict:
            mapped = STRICT_TASK_TYPES.get(spec.intent)
            if mapped is None:
                plan.gaps.append(PlanGap(spec.task_key, spec.intent, spec.query,
                                         f"Strict evidence mode disables {spec.intent} requests.", "unsupported"))
                continue
            types = (mapped,)
        chosen: list[CapabilityManifest] = []
        reasons = []
        for task_type in types:
            candidates = services.registry.eligible(task_type, **authorize)
            reasons.extend(f"{m.capability_id}: {d.reason}" for m, d in candidates if not d.allowed)
            if task_type == "research":
                # Independent producers: every eligible discovery engine for the type, synthesis last.
                chosen.extend(m for m, d in candidates if d.allowed)
            elif task_type == "finance":
                pick = _choose(candidates, preferred="finance.checks" if spec.payload.get("existing_checks")
                               else "domain.finance")
                if pick:
                    chosen.append(pick)
            else:
                pick = _choose(candidates)
                if pick:
                    chosen.append(pick)
        plan.decisions.append(dict(task=spec.task_key, intent=spec.intent, types=list(types),
                                   chosen=[m.capability_id for m in chosen], rejected=sorted(reasons)))
        if not chosen:
            reason = ("No eligible engine is enabled for this request"
                      + (f" ({'; '.join(sorted(reasons))})." if reasons else "."))
            if spec.intent == "nammade":
                reason = "Submit Nammade as a standalone request; it has no orchestration adapter."
            plan.gaps.append(PlanGap(spec.task_key, spec.intent, spec.query, reason))
            continue
        depends = tuple(i for key in spec.depends_on for i in ids_for_key.get(key, ()))
        produced = [m for m in chosen if not m.dependencies]
        consumers = [m for m in chosen if m.dependencies]
        task_ids = []
        for m in produced:
            task_id = f"{spec.task_key}.{m.capability_id}"
            plan.tasks.append(TaskEnvelope(task_id=task_id, capability_id=m.capability_id, goal=spec.intent,
                                           typed_input=dict(query=spec.query, intent=spec.intent, **spec.payload),
                                           dependencies=depends, priority=m.priority, policy_ref=policy.policy_version,
                                           snapshot_id=ctx.snapshot_id))
            task_ids.append(task_id)
        for m in consumers:
            needed = tuple(f"{spec.task_key}.{d}" for d in m.dependencies if f"{spec.task_key}.{d}" in task_ids)
            if not needed:
                plan.decisions[-1].setdefault("skipped", []).append(f"{m.capability_id}: prerequisites absent")
                continue
            task_id = f"{spec.task_key}.{m.capability_id}"
            plan.tasks.append(TaskEnvelope(task_id=task_id, capability_id=m.capability_id, goal=spec.intent,
                                           typed_input=dict(query=spec.query, intent=spec.intent, **spec.payload),
                                           dependencies=depends + needed, priority=m.priority,
                                           policy_ref=policy.policy_version, snapshot_id=ctx.snapshot_id))
            task_ids.append(task_id)
        ids_for_key[spec.task_key] = task_ids
    return plan
