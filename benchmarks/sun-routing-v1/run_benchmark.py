"""Offline SUN routing benchmark pilot.

Arm A uses CPULLM's existing compound intent classifier.
Arm B is a deliberately small, transparent semantic compiler baseline, not
production SUN. Arm C maps Arm B's semantic intents to capability proposals.
No graph nodes are invoked and no source/index writes occur.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from collections import Counter
from pathlib import Path

from cpu_llm.compound.intent import decompose
from cpu_llm.classifier import (creative_writing_trigger, deep_search_trigger,\n    summary_trigger, explain_trigger, list_trigger, source_trigger, math_trigger, finance_trigger)\n
ROOT = Path(__file__).resolve().parent
CORPUS = ROOT / "corpus.jsonl"

MAPPING_V1 = {
    "frontier": ("frontier",), "deepen": ("deepen",),
    "research": ("research",), "comparison": ("compare",),
    "math": ("math",), "arithmetic": ("math",),
    "derive": ("derive",), "inference": ("inference",),
    "finance": ("finance",), "document": ("document",),
    "invention": ("invention",), "nammade": ("nammade",),
    "healthcare": ("healthcare",), "discovery_synthesis": ("frontier",),
    "factual": (), "abstain": (),
}

# Prototype semantic interpretation rules. This is not production SUN.
RULES = (
    ("creative", r"^\s*(?:write|compose|create|imagine|tell me a story)\b"),
    ("deep", r"\b(?:deep search|search all|look everywhere)\b"),
    ("compare", r"^\s*(?:please\s+)?(?:compare|contrast)\b|\bdifferences? between\b"),
    ("summarize", r"\b(?:summari[sz]e|summary|tl;dr)\b"),
    ("explain", r"^\s*(?:please\s+)?(?:explain|why|how come)\b"),
    ("list", r"^\s*(?:please\s+)?(?:list|enumerate)\b"),
    ("sources", r"\b(?:cite|citations?|sources)\b"),
    ("math", r"\b(?:calculate|compute)\b|\d\s*(?:[+*/-]|times|plus|minus)\s*\d"),
    ("finance", r"\b(?:ledger|journal entr(?:y|ies)|balance sheet|transactions?)\b"),
    ("document", r"^\s*(?:write|draft|create)\s+(?:a |an )?(?:detailed )?(?:design )?(?:document|memo|report)\b"),
    ("frontier", r"\b(?:new hypotheses|generate hypotheses|discover hypotheses)\b"),
    ("deepen", r"\b(?:examine|deepen)\b.*\bhypothesis\b"),
    ("research", r"^\s*(?:research|investigate|explore)\b"),
    ("inference", r"^\s*infer whether\b"),
    ("invention", r"^\s*create a new concept\b"),
)

def semantic_compile(prompt: str) -> dict:
    """Return conservative intent proposals; abstain on unresolved references."""
    masked = re.sub(r'\`\`\`[\s\S]*?\`\`\`|“[^”]*”|"[^"]*"|\'[^\']*\'', " ", prompt)
    if re.match(r"^\s*(?:do it|compare it|handle the previous request)\b", masked, re.I):
        return {"status": "abstain", "intents": [], "reason": "unresolved_reference"}
    intents = []
    for intent, pattern in RULES:
        match = re.search(pattern, masked, re.I)
        if not match:
            continue
        prefix = masked[max(0, match.start()-40):match.start()]
        if re.search(r"\b(?:do not|don't|never|not to)\s*$", prefix, re.I):
            continue
        intents.append(intent)
    return {"status": "interpreted" if intents else "abstain",
            "intents": list(dict.fromkeys(intents)),
            "reason": None if intents else "no_supported_intent"}

def _arm_a(prompt: str) -> list[str]:
    """Current deterministic request classifier/trigger baseline, no execution."""
    specs, _ = decompose(prompt)
    caps = []
    for spec in specs:
        caps.extend(MAPPING_V1.get(spec.intent, ()))
    trigger_checks = (
        ("creative", creative_writing_trigger),
        ("deep", deep_search_trigger),
        ("summarize", summary_trigger),
        ("explain", explain_trigger),
        ("list", list_trigger),
        ("sources", source_trigger),
        ("math", math_trigger),
        ("finance", finance_trigger),
    )
    for capability, trigger in trigger_checks:
        if trigger(prompt):
            caps.append(capability)
    return sorted(set(caps))

def _arm_b(prompt: str) -> dict:
    return semantic_compile(prompt)

def _arm_c(compiled: dict) -> list[str]:
    supported = {"deep", "creative", "compare", "summarize", "explain", "list",
                 "sources", "math", "finance", "frontier", "deepen", "research",
                 "inference", "document", "invention"}
    return sorted({intent for intent in compiled["intents"] if intent in supported})

def _scores(predicted: set[str], gold: set[str]) -> dict:
    tp, fp, fn = len(predicted & gold), len(predicted - gold), len(gold - predicted)
    p = tp / (tp + fp) if tp + fp else (1.0 if not gold else 0.0)
    r = tp / (tp + fn) if tp + fn else (1.0 if not gold else 0.0)
    return {"tp": tp, "fp": fp, "fn": fn, "precision": p, "recall": r,
            "f1": 2*p*r/(p+r) if p+r else 0.0}

def run() -> dict:
    cases = [json.loads(line) for line in CORPUS.read_text(encoding="utf-8").splitlines() if line.strip()]
    arms = {name: [] for name in ("A_current", "B_semantic", "C_assisted_simulation")}
    timings = Counter()
    for case in cases:
        prompt, gold = case["prompt"], set(case["gold_capabilities"])
        start = time.perf_counter(); a = _arm_a(prompt); timings["A"] += time.perf_counter()-start
        start = time.perf_counter(); b = _arm_b(prompt); timings["B"] += time.perf_counter()-start
        start = time.perf_counter(); c = _arm_c(b); timings["C"] += time.perf_counter()-start
        arms["A_current"].append({"id": case["id"], "gold": sorted(gold), "predicted": a, "score": _scores(set(a), gold)})
        arms["B_semantic"].append({"id": case["id"], "gold": sorted(gold), "intents": b["intents"], "status": b["status"]})
        arms["C_assisted_simulation"].append({"id": case["id"], "gold": sorted(gold), "predicted": c, "score": _scores(set(c), gold)})
    summary = {}
    for name in ("A_current", "C_assisted_simulation"):
        rows = arms[name]
        totals = {k: sum(row["score"][k] for row in rows) for k in ("tp", "fp", "fn")}
        p = totals["tp"]/(totals["tp"]+totals["fp"]) if totals["tp"]+totals["fp"] else 0.0
        r = totals["tp"]/(totals["tp"]+totals["fn"]) if totals["tp"]+totals["fn"] else 0.0
        summary[name] = {**totals, "micro_precision": p, "micro_recall": r,
                         "micro_f1": 2*p*r/(p+r) if p+r else 0.0}
    summary["B_semantic"] = {"cases": len(cases),
        "intent_outputs": sum(bool(x["intents"]) for x in arms["B_semantic"]),
        "abstentions": sum(not x["intents"] for x in arms["B_semantic"])}
    return {"schema": "sun-routing-results-v1", "corpus": "sun-routing-pilot-v1",
        "case_count": len(cases), "status": "pilot_not_held_out",
        "mapping_version": "sun-capability-map-v1", "summary": summary,
        "timing_seconds_total": dict(timings), "arms": arms,
        "limitations": ["Arm B is a regex prototype, not production SUN.",
            "Arm C is offline simulation only; runtime ACL/guard checks are not exercised.",
            "Corpus labels are provisional and not independently adjudicated.",
            "No end-to-end execution trace or CPU/memory profiling is included."]}

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "results.json")
    args = parser.parse_args()
    result = run()
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
