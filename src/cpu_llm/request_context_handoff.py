"""Opt-in transport of explicit scenario context, never a source of facts."""
from hashlib import sha256
import os
import re

from cpu_llm.access import source_allowed

_EXPLICIT = re.compile(r"\s*Context:[ \t]*\n?(?P<scenario>.+?)\n[ \t]*Questions?:[ \t]*\n?(?P<question>.+?\?)\s*", re.I | re.S)
_SPECIAL = ("discover", "imagine", "deep", "math", "finance", "account", "grade",
            "child_safety", "payment", "authority", "objective", "hypothesis",
            "causal_graph", "session_id", "as_of", "strict_evidence", "recovery",
            "_retrieval_hint", "_retained_hits", "_response_budget")
_MAX_REFS = 80


def enabled():
    return os.getenv("CPU_LLM_CONTEXT_HANDOFF") == "1"


def _hash(text):
    return sha256(text.encode("utf-8")).hexdigest()


def single_context(message, plan, propositions, options):
    """Return a lossless native query only for a bounded, explicit single task.

    Planner cardinality and presentation decisions remain authoritative.
    Context is Group A input; no facts, rules, or verified evidence are created.
    """
    if (not enabled() or propositions is not None
            or any(options.get(key) is not None and options.get(key) is not False
                   for key in _SPECIAL)
            or options.get("realization", "deterministic") != "deterministic"
            or plan.get("status") != "multi" or len(plan.get("tasks", [])) != 1
            or plan.get("presentation") is not None or not plan.get("background")):
        return None
    match = _EXPLICIT.fullmatch(message)
    if match is None:
        return None
    from cpu_llm.scenario_context import parse_scenario
    parsed = parse_scenario(message)
    if parsed is None:
        return None
    scenario, question = parsed["scenario"], parsed["question"]
    if scenario != match["scenario"].strip() or question != match["question"].strip():
        return None
    if any(token in message for token in ("\x00", "\r", chr(96)*3, "\n>", "\n#")):
        return None
    query = question + " " + scenario
    return query, dict(schema="request-context-handoff-v1", status="retained",
                       route="native_single", scenario_status="user_supplied_unverified",
                       question_sha256=_hash(question), scenario_sha256=_hash(scenario),
                       native_query_sha256=_hash(query), index_write=False,
                       proof_admitted=False)


def candidate_receipt(entries, allowed):
    """Bounded per-task retrieval observations, not answer evidence.

    Do not copy source text or promote related hits to proof. Each observation
    has its own role, source and digest; identical observations are deduplicated.
    """
    refs, seen = [], set()
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            continue
        child = entry.get("result") or {}
        if entry.get("status") == "blocked" or child.get("access_error") or child.get("guard_decision") not in (None, "allow"):
            continue
        for role in ("passages", "related"):
            for row in child.get(role) or []:
                if not isinstance(row, dict):
                    continue
                doc = row.get("document_id")
                body = row.get("chunk_text") or row.get("text")
                if not isinstance(doc, str) or not doc or not source_allowed(doc, allowed) or not isinstance(body, str) or not body:
                    continue
                digest = _hash(body)
                key = (entry["id"], role, doc, digest)
                if key in seen:
                    continue
                if len(refs) == _MAX_REFS:
                    return dict(schema="request-candidate-receipt-v1", candidates=refs,
                                truncated=True, proof_admitted=False, index_write=False)
                seen.add(key)
                refs.append(dict(task_id=entry["id"], role=role, document_id=doc, text_sha256=digest))
    return dict(schema="request-candidate-receipt-v1", candidates=refs,
                truncated=False, proof_admitted=False, index_write=False)
