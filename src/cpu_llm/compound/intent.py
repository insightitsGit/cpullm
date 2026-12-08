"""Deterministic intent classification and task decomposition (Design 01 section 5, step 1).

The classifier reuses the existing route seeds (Math, Frontier, Deepen, inference,
CrossDomain, invention, document, finance) so the orchestrator understands a
prompt exactly the way the standalone routes do. It never calls a learned model.
Compound prompts are split with the existing request planner, so every source
offset is preserved and no task is silently dropped.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

INTENT_SCHEMA = "compound-intent-v1"

_ARITHMETIC = re.compile(
    r"\b(?:calculate|compute|what\s+is|what's)\b[^?]*?\d[\d.,]*\s*(?:\+|-|\*|/|x|times|plus|minus|divided by|"
    r"multiplied by|over|percent of|% of)\s*\d", re.I)
_HEALTH = re.compile(
    r"\b(?:patient|symptoms?|vital signs?|differential(?: diagnosis)?|clinical|triage|red[- ]flags?|"
    r"chest pain|shortness of breath|fever|blood pressure|heart rate|spo2|oxygen saturation|diagnos(?:e|is|tic)|"
    r"physician|clinician)\b", re.I)
# First-person symptom reports from patients: an unambiguous symptom word, or pain in a named body part.
_BODY = (r"(?:head|chest|stomach|belly|abdomen|back|neck|throat|ear|ears|eye|eyes|leg|legs|arm|arms|knee|knees|"
         r"joints?|foot|feet|ankle|hip|shoulder|tooth|teeth|skin|heart)")
_PATIENT_REPORT = re.compile(
    r"\b(?:i|i'm|i've|im|ive|my|me)\b[^.?!]{0,60}?\b(?:dizz(?:y|iness)|light-?headed|faint(?:ed|ing)?|"
    r"nause(?:a|ous)|vomit(?:ing|ed)?|threw up|throwing up|rash|diarrh(?:o)?ea|headaches?|migraines?|fever(?:ish)?|"
    r"cough(?:ing)?|sore throat|short of breath|breathless|can'?t breathe|palpitations?|numbness|tingling|slurred|"
    r"blurr(?:y|ed) vision|swollen)\b"
    r"|\bmy " + _BODY + r"\b[^.?!]{0,20}?\b(?:hurts?|hurting|aches?|aching|pain|is sore|is swollen|feels tight|"
    r"is pounding|pounds)\b"
    r"|\b(?:pain|ache|tightness) in my (?:\w+ )?" + _BODY + r"\b", re.I)
_FINANCE = re.compile(
    r"\b(?:reconcil(?:e|iation)|ledger|journal entr(?:y|ies)|trial balance|balance sheet|closing balance|"
    r"opening balance|cash[- ]flow|bank statement|transactions?|debits?|credits?|accounts? payable|"
    r"accounts? receivable|general ledger)\b", re.I)
_COMPARE = re.compile(r"^\s*(?:please\s+)?(?:compare|contrast)\b|\bdiffer(?:ence)?s? between\b", re.I)
_RESEARCH = re.compile(r"^\s*(?:please\s+)?(?:research|investigate|explore)\b(?!.*\busing kbs?\b)", re.I)
# Explicit specialist commands inside one sentence group start their own task.
_COMMAND_SPLIT = re.compile(r"(?<=[.?!;])\s+(?:(?:also|and|then)\s*,?\s+)?(?=(?:frontier|deepen|math|derive|compute|"
                            r"crossdomain|constraint check|nammade|research|synthesi[sz]e|discovery synthesis)\s*:)", re.I)
_SYNTHESIS = re.compile(r"^\s*(?:please\s+)?(?:synthesi[sz]e|discovery synthesis)\s*:\s*", re.I)
_DISCOVER = re.compile(r"^\s*(?:please\s+)?(?:discover|find)\s+(?:new\s+|untested\s+|novel\s+)?"
                       r"(?:hypothes[ie]s|connections|mechanisms|explanations)\b", re.I)

# Derive: an explicit command, a statement in the Derive grammar, or a proof request about mathematics.
_DERIVE_COMMAND = re.compile(r"^\s*(?:please\s+)?derive\s*:\s*", re.I)
_PROOF_REQUEST = re.compile(r"^\s*(?:please\s+)?(?:prove|disprove|show|verify)(?:\s+that)?\b", re.I)
_MATH_WORDS = re.compile(r"\b(?:conjecture|theorem|lemma|integers?|prime numbers?|primes|divisible|divides|"
                         r"irrational|natural numbers?|modulo|parity|factorial|polynomial|unit fractions?|egyptian fractions?|"
                         r"(?:is|are) (?:even|odd)|(?:even|odd) (?:integers?|numbers?))\b|\*\*|\^", re.I)

_EXPLAIN_ARITHMETIC = re.compile(r"^\s*(?:please\s+)?explain\s+(?P<body>[^?]*[-+*/^=][^?]*)$", re.I)


def derive_request(text: str) -> str | None:
    """The problem text when the prompt asks Derive for a proof, or None."""
    from cpu_llm.derive_assist import open_problem
    from cpu_llm.derive_node import _parse_problem
    command = _DERIVE_COMMAND.match(text)
    if command:
        return text[command.end():].strip() or None
    if _PROOF_REQUEST.match(text):
        parsed = _parse_problem(text)
        if not parsed.get('error') and parsed.get('kind') != 'simplify':
            return text
        if _MATH_WORDS.search(text):
            return text
    explain = _EXPLAIN_ARITHMETIC.match(text)
    if explain and not re.search(r"[A-Za-z]{3,}", explain["body"]):
        return text                      # "Explain 3*4 = 12": symbols and numbers only, not "Explain why ..."
    if open_problem(text) and re.search(r"\b(?:prove|proof|solve|solvable|true|holds?|settle)\b", text, re.I):
        return text
    return None


@dataclass(frozen=True)
class TaskSpec:
    """One atomic task in the plan, before capability selection."""

    task_key: str
    intent: str
    query: str
    payload: dict[str, Any] = field(default_factory=dict)
    source_span: tuple[int, int] | None = None
    depends_on: tuple[str, ...] = ()


def _classify_one(query: str) -> tuple[str, dict[str, Any]]:
    from cpu_llm.classifier import specialist_plan
    from cpu_llm.deepen import deepen_seed
    from cpu_llm.document_workflow import plan_document
    from cpu_llm.finance import finance_trigger
    from cpu_llm.frontier import frontier_seed
    from cpu_llm.hypothesis_routes import natural_deepen_target, natural_frontier_topic
    from cpu_llm.inference import request_from
    from cpu_llm.math_node import math_seed

    text = query.strip()
    if _SYNTHESIS.match(text):
        return "discovery_synthesis", dict(topic=_SYNTHESIS.sub("", text).strip(" .?!") or text)
    target = deepen_seed(text)
    if target is None:
        natural = natural_deepen_target(text)
        target = natural if isinstance(natural, (str, dict)) else None
    if isinstance(target, (str, dict)):
        return "deepen", dict(hypothesis=target)
    problem = math_seed(text)
    if problem is not None:
        return "math", dict(problem=problem[0])
    statement = derive_request(text)
    if statement is not None:
        return "derive", dict(problem=statement)
    topic = frontier_seed(text) or natural_frontier_topic(text)
    if topic:
        return "frontier", dict(topic=topic)
    if _DISCOVER.match(text):
        return "research", dict(topic=_DISCOVER.sub("", text).strip(" :.?!") or text)
    try:
        inference = request_from(text, None)
    except ValueError:
        inference = None
    if inference is not None and re.match(r"^(?:please\s+)?infer whether\b", text, re.I):
        return "inference", {}
    seeds = specialist_plan(text, invent=False, nammade=False)["seeds"]
    if seeds.get("crossdomin"):
        return "cross_domain", dict(seed=seeds["crossdomin"])
    if seeds.get("invention"):
        return "invention", dict(seed=seeds["invention"])
    if seeds.get("nammade"):
        return "nammade", dict(seed=seeds["nammade"])
    if _HEALTH.search(text) or _PATIENT_REPORT.search(text):
        return "healthcare", {}
    if finance_trigger(text) or _FINANCE.search(text):
        return "finance", dict(existing_checks=bool(finance_trigger(text)))
    if plan_document(text) is not None:
        return "document", {}
    if _RESEARCH.match(text) or seeds.get("research"):
        return "research", dict(topic=seeds.get("research") or _RESEARCH.sub("", text).strip(" :.?!"))
    if _ARITHMETIC.search(text):
        return "arithmetic", {}
    if _COMPARE.search(text):
        return "comparison", {}
    return "factual", {}


def decompose(message: str) -> tuple[list[TaskSpec], dict[str, Any]]:
    """Split a prompt into atomic tasks. Returns the tasks and the planner receipt."""
    from cpu_llm.request_planner import separate_request

    plan = separate_request(message)
    if plan.get("status") == "multi" and plan.get("tasks"):
        pieces = [(str(t["id"]), t["query"], (t.get("source_start"), t.get("source_end")),
                   tuple(str(d) for d in t.get("depends_on") or ())) for t in plan["tasks"]]
    else:
        pieces = [("q1", plan.get("content_query") or message, (0, len(message)), ())]
    split = []
    for key, query, span, depends in pieces:
        parts = _COMMAND_SPLIT.split(query)
        if len(parts) == 1:
            split.append((key, query, span, depends))
            continue
        offset = span[0] if isinstance(span[0], int) else None
        cursor = 0
        for index, part in enumerate(parts, 1):
            start = query.index(part, cursor)
            cursor = start + len(part)
            part_span = (offset + start, offset + cursor) if offset is not None else (None, None)
            split.append((f"{key}{chr(96 + index)}" if index > 1 else key, part.strip(), part_span, depends))
    pieces = split
    specs = []
    for key, query, span, depends in pieces:
        intent, payload = _classify_one(query)
        valid_span = span if all(isinstance(v, int) for v in span) else None
        specs.append(TaskSpec(task_key=key, intent=intent, query=query, payload=payload, source_span=valid_span,
                              depends_on=depends))
    receipt = dict(schema=INTENT_SCHEMA, planner_status=plan.get("status"),
                   tasks=[dict(key=s.task_key, intent=s.intent, query=s.query) for s in specs])
    if plan.get("status") not in ("single", "multi"):
        receipt["planner_reason"] = plan.get("reason")
    return specs, receipt


def classify_intents(message: str) -> tuple[list[str], list[str]]:
    specs, _ = decompose(message)
    return list(dict.fromkeys(s.intent for s in specs)), [s.query for s in specs] if len(specs) > 1 else []
