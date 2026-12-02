"""Healthcare Intelligence Assistant contract (Design 07). Disabled by default.

CPU-LLM does not contain clinical knowledge. Clinical reasoning comes from a
deterministic clinical decision engine behind the versioned ``clinical-adapter-v1``
contract. The intended engine is Hello Doctor; its repository was not accessible
when this was built, so ``HelloDoctorAdapter`` loads an operator-configured module
(``CPU_LLM_HELLODOCTOR_MODULE``) and validates everything it returns. Until that
integration is verified with its owners and clinically validated, the capability
is registered ``unvalidated`` and behind the ``healthcare_assistant`` feature flag,
so it can never receive production requests.

What this layer guarantees regardless of the engine:

* Output is "differential considerations for clinician review", never a diagnosis,
  prescription or treatment order. Determinism means reproducibility, not
  correctness.
* Urgent red flags are surfaced immediately and escalated (urgent approvals are
  created in the escalated state); routine approval never delays urgent care.
* Every result needs physician review (a ``healthcare.review`` approval request).
* Observations are tenant-scoped PHI (data class ``phi``): never sent to an
  external model unless the tenant explicitly allows ``phi`` for that provider.
* Patient-facing and clinician-facing output follow separate presentation policies.
"""

from __future__ import annotations

import importlib
import os
from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol, Sequence

from cpu_llm.compound.schemas import digest

CLINICAL_CONTRACT = "clinical-adapter-v1"
HEALTHCARE_SCHEMA = "healthcare-assistant-v1"
AUDIENCES = ("clinician", "patient")
_URGENCY = ("urgent", "soon", "routine")


class ClinicalEngineError(RuntimeError):
    pass


@dataclass(frozen=True)
class Observation:
    name: str
    value: Any
    unit: str | None = None
    timestamp: str | None = None
    source: str | None = None
    status: str = "present"             # present | absent | unknown (missingness is explicit)

    @staticmethod
    def parse(item: Mapping[str, Any], index: int) -> "Observation":
        if not isinstance(item, Mapping) or not isinstance(item.get("name"), str) or not item["name"].strip():
            raise ValueError(f"observations[{index}] needs a name")
        value = item.get("value")
        if isinstance(value, float):
            value = str(value)
        if isinstance(value, (int, str)) and not isinstance(value, bool) and _numeric(value) and not item.get("unit"):
            raise ValueError(f"observations[{index}] ({item['name']}): a numeric value needs a unit")
        status = str(item.get("status") or ("unknown" if value is None else "present"))
        if status not in ("present", "absent", "unknown"):
            raise ValueError(f"observations[{index}].status must be present, absent or unknown")
        return Observation(name=item["name"].strip(), value=value, unit=item.get("unit"),
                           timestamp=item.get("timestamp"), source=item.get("source"), status=status)


def _numeric(value: Any) -> bool:
    try:
        float(str(value))
        return True
    except ValueError:
        return False


class ClinicalDecisionEngine(Protocol):
    """clinical-adapter-v1: deterministic, versioned, side-effect free."""

    engine_id: str
    engine_version: str

    def evaluate(self, observations: Sequence[Observation]) -> Mapping[str, Any]: ...


def validate_engine_output(raw: Any) -> dict[str, Any]:
    """Strict shape check of an engine result; anything else is an engine error, not a clinical answer."""
    if not isinstance(raw, Mapping):
        raise ClinicalEngineError("engine output is not an object")
    out: dict[str, Any] = {}
    considerations = raw.get("considerations", [])
    if not isinstance(considerations, list):
        raise ClinicalEngineError("considerations must be a list")
    out["considerations"] = []
    for item in considerations[:20]:
        if not isinstance(item, Mapping) or not isinstance(item.get("name"), str):
            raise ClinicalEngineError("each consideration needs a name")
        out["considerations"].append(dict(
            name=item["name"][:200], rule_path=[str(r)[:120] for r in item.get("rule_path", [])][:20],
            supporting=[str(s)[:120] for s in item.get("supporting", [])][:20],
            against=[str(s)[:120] for s in item.get("against", [])][:20],
            evidence=[str(s)[:200] for s in item.get("evidence", [])][:10]))
    flags = raw.get("red_flags", [])
    if not isinstance(flags, list):
        raise ClinicalEngineError("red_flags must be a list")
    out["red_flags"] = []
    for item in flags[:20]:
        if not isinstance(item, Mapping) or not isinstance(item.get("flag"), str) or item.get("urgency") not in _URGENCY:
            raise ClinicalEngineError("each red flag needs a flag and an urgency")
        out["red_flags"].append(dict(flag=item["flag"][:200], urgency=item["urgency"],
                                     rule=str(item.get("rule", ""))[:120], action=str(item.get("action", ""))[:300]))
    for key in ("missing_information", "limitations"):
        value = raw.get(key, [])
        if not isinstance(value, list):
            raise ClinicalEngineError(f"{key} must be a list")
        out[key] = [str(v)[:300] for v in value[:20]]
    return out


class HelloDoctorAdapter:
    """Loads the Hello Doctor engine from an operator-configured module (``module:callable``)."""

    engine_id = "hellodoctor"

    def __init__(self, target: str | None = None) -> None:
        target = target or os.environ.get("CPU_LLM_HELLODOCTOR_MODULE")
        if not target or ":" not in target:
            raise ClinicalEngineError("Hello Doctor is not configured (CPU_LLM_HELLODOCTOR_MODULE=module:callable)")
        module, name = target.split(":", 1)
        try:
            self._engine = getattr(importlib.import_module(module), name)
        except (ImportError, AttributeError) as exc:
            raise ClinicalEngineError("Hello Doctor engine could not be loaded") from exc
        self.engine_version = str(getattr(self._engine, "version", getattr(importlib.import_module(module),
                                                                           "__version__", "unknown")))

    def evaluate(self, observations: Sequence[Observation]) -> Mapping[str, Any]:
        return self._engine([o.__dict__ for o in observations])


class FictionalReferenceEngine:
    """A FICTIONAL rule graph for contract tests only. It encodes no medical knowledge."""

    engine_id = "fictional-reference"
    engine_version = "test-1"

    def evaluate(self, observations: Sequence[Observation]) -> Mapping[str, Any]:
        present = {o.name for o in observations if o.status == "present"}
        considerations, flags = [], []
        if "sign_alpha" in present:
            considerations.append(dict(name="Fictional condition A", rule_path=["R1: sign_alpha"],
                                       supporting=["sign_alpha"], against=sorted({"sign_beta"} & present)))
        if {"sign_alpha", "sign_beta"} <= present:
            considerations.append(dict(name="Fictional condition B", rule_path=["R2: sign_alpha+sign_beta"],
                                       supporting=["sign_alpha", "sign_beta"]))
        if "sign_omega" in present:
            flags.append(dict(flag="Fictional urgent sign omega", urgency="urgent", rule="RF1",
                              action="Escalate to a clinician immediately."))
        missing = [f"sign_{n} not recorded" for n in ("beta", "gamma") if f"sign_{n}" not in
                   {o.name for o in observations}]
        return dict(considerations=considerations, red_flags=flags, missing_information=missing,
                    limitations=["Fictional test graph; not clinical knowledge."])


@dataclass
class HealthcareResult:
    status: str
    text: str
    receipt: dict[str, Any] = field(default_factory=dict)


def assess(observations_raw: Any, engine: ClinicalDecisionEngine, *, audience: str = "clinician") -> dict[str, Any]:
    """Pure core: validate observations, run the engine, apply safety and presentation policy."""
    if audience not in AUDIENCES:
        raise ValueError("audience must be clinician or patient")
    if not isinstance(observations_raw, list) or not observations_raw:
        raise ValueError("send a non-empty list of observations with units, timestamps and sources")
    observations = [Observation.parse(item, i) for i, item in enumerate(observations_raw[:200])]
    result = validate_engine_output(engine.evaluate(observations))
    urgent = [f for f in result["red_flags"] if f["urgency"] == "urgent"]
    missing_units = [o.name for o in observations if o.status == "present" and o.unit is None and _numeric(o.value)]
    return dict(schema=HEALTHCARE_SCHEMA, contract=CLINICAL_CONTRACT, engine_id=engine.engine_id,
                engine_version=engine.engine_version, audience=audience,
                observations_digest=digest([o.__dict__ for o in observations]),
                observations=len(observations), missing_observations=[o.name for o in observations if o.status != "present"],
                considerations=result["considerations"], red_flags=result["red_flags"], urgent=bool(urgent),
                missing_information=result["missing_information"] + [f"unit missing for {n}" for n in missing_units],
                limitations=result["limitations"] + [
                    "Deterministic rules give reproducible output, not guaranteed clinical correctness.",
                    "Not a diagnosis, prescription or treatment order."],
                review_required="physician", claim_status="REVIEW_REQUIRED")


def render(receipt: Mapping[str, Any]) -> str:
    lines = []
    if receipt["urgent"]:
        lines.append("URGENT: a red flag was detected. Seek immediate assessment by a clinician or emergency "
                     "services; do not wait for this review.")
        for flag in receipt["red_flags"]:
            if flag["urgency"] == "urgent":
                lines.append(f"- {flag['flag']}" + (f": {flag['action']}" if flag["action"] else ""))
    if receipt["audience"] == "patient":
        lines.append("This summary is for discussion with your clinician. It is not a diagnosis or treatment advice.")
        if receipt["considerations"]:
            lines.append(f"A clinician will review {len(receipt['considerations'])} possibility(ies) with you.")
    else:
        lines.append("Differential considerations for clinician review (not a diagnosis):")
        for item in receipt["considerations"]:
            path = " -> ".join(item["rule_path"]) or "no rule path"
            lines.append(f"- {item['name']} (rule path: {path}; supporting: {', '.join(item['supporting']) or 'none'}"
                         + (f"; against: {', '.join(item['against'])}" if item["against"] else "") + ")")
        if not receipt["considerations"]:
            lines.append("- No consideration was produced by the decision engine for these observations.")
    for item in receipt["missing_information"]:
        lines.append("Missing: " + item)
    lines.append(f"Engine {receipt['engine_id']} {receipt['engine_version']} ({receipt['contract']}). "
                 "Physician review is required before any use.")
    return "\n".join(lines)
