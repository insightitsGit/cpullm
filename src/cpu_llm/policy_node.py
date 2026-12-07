"""Compile one bounded, source-scoped Boolean policy and evaluate it on CPU."""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import product
import re

from psycopg import Error as PostgresError
from prismthinker.core.schemas import FactValue, Hypothesis, PolicyRule, ReasoningContext
from prismthinker.evaluators.policy import PolicyEvaluator

from cpu_llm.source_ids import id_in_prefix
from cpu_llm.strict_evidence_engine import proof


MAX_CHUNKS = 128
MAX_TEXT = 65_536
MAX_RULES = 24
MAX_UNKNOWN = 6
_TOPIC = r"[a-z][a-z0-9 -]{0,79}"
_SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
_ATOM = re.compile(r"[a-z][a-z0-9 -]{0,79}\Z")
_REQUEST = re.compile(
    rf"\APolicy: (?P<topic>{_TOPIC})\s*\nSource: (?P<source>{_SLUG})\s*\n"
    r"Scenario:\s*(?P<scenario>.*)\Z", re.IGNORECASE | re.DOTALL,
)
_HEADING = re.compile(rf"Policy for ({_TOPIC}):", re.IGNORECASE)
_RULE = re.compile(
    r"(?:Rule (?P<rule>[a-z0-9-]+)|Exception (?P<exception>[a-z0-9-]+)"
    r" overrides (?P<parent>[a-z0-9-]+)): (?P<outcome>Allow|Deny) "
    r"(?P<condition>always\.?|when .+)", re.IGNORECASE,
)
_FACT = re.compile(r"(.+?)\s*=\s*(true|false|unknown)\.?\Z", re.IGNORECASE)


class PolicyFormatError(ValueError):
    """A source or scenario has no unambiguous interpretation in this profile."""


class PolicyApprovalMissing(ValueError):
    """The requested policy lacks a current, consistent approval."""


@dataclass
class Clause:
    id: str
    allowed: bool
    overrides: str | None
    groups: list[list[tuple[str, bool]]]
    evidence: list[dict] = field(default_factory=list)


def _atom(text):
    text = " ".join(text.casefold().split())
    if not _ATOM.fullmatch(text) or set(text.split()) & {"and", "or", "not", "except", "unless"}:
        raise PolicyFormatError("A condition must name one Boolean fact.")
    return text


def _literal(text):
    text = text.strip().rstrip(".").casefold()
    return (_atom(text[4:]), False) if text.startswith("not ") else (_atom(text), True)


def _lines(rows):
    for row in rows:
        text = row["chunk_text"]
        if not text.strip():
            continue
        base = proof(row)
        for match in re.finditer(r"[^\r\n]+", text):
            line = match[0].strip()
            if line:
                start = match.start() + len(match[0]) - len(match[0].lstrip())
                yield line, {**base, "quote": line, "start": start, "end": start + len(line)}


def compile_policy(rows, topic):
    active = False
    headings = []
    clauses = {}
    pending = None

    def finish_list():
        if pending and not any(pending[0].groups):
            raise PolicyFormatError("A condition list cannot be empty.")

    for line, evidence in _lines(rows):
        if heading := _HEADING.fullmatch(line):
            finish_list()
            pending = None
            active = heading[1].casefold().strip() == topic
            if active:
                headings.append(evidence)
            continue
        if line.casefold() == "end policy.":
            finish_list()
            pending = None
            active = False
            continue
        if not active:
            continue
        if pending and line.startswith("- "):
            clause, require_all = pending
            literal = _literal(line[2:])
            if require_all:
                clause.groups[0].append(literal)
            else:
                clause.groups.append([literal])
            clause.evidence.append(evidence)
            continue
        finish_list()
        pending = None
        match = _RULE.fullmatch(line)
        if not match:
            raise PolicyFormatError("The selected policy section contains an unsupported clause.")
        key = (match["rule"] or match["exception"]).casefold()
        if key in clauses or len(clauses) >= MAX_RULES:
            raise PolicyFormatError("The policy has duplicate rule IDs or too many rules.")
        condition = match["condition"].casefold().rstrip(".")
        parent = match["parent"]
        clause = Clause(key, match["outcome"].casefold() == "allow", parent.casefold() if parent else None,
                        [], [headings[-1], evidence])
        clauses[key] = clause
        if condition == "always":
            clause.groups = [[]]
        elif condition in {"when all of:", "when any of:"}:
            require_all = condition == "when all of:"
            clause.groups = [[]] if require_all else []
            pending = (clause, require_all)
        else:
            clause.groups = [[_literal(term) for term in branch.split(" and ")]
                             for branch in condition.removeprefix("when ").split(" or ")]
    finish_list()
    if len(headings) > 1:
        raise PolicyFormatError("The snapshot contains multiple sections for this policy.")
    ancestors = {}
    for key, clause in clauses.items():
        parents = set()
        parent = clause.overrides
        while parent:
            if parent not in clauses or parent in parents or parent == key:
                raise PolicyFormatError("An override is cyclic or references an absent rule.")
            parents.add(parent)
            parent = clauses[parent].overrides
        ancestors[key] = parents
    return clauses, ancestors


def _facts(scenario, atoms):
    facts = {}
    for line in filter(None, map(str.strip, scenario.splitlines())):
        if match := _FACT.fullmatch(line):
            key, text = _atom(match[1]), match[2].casefold()
            value = {"true": True, "false": False, "unknown": None}[text]
        else:
            key, value = _literal(line)
        if key not in atoms:
            raise PolicyFormatError("A scenario statement does not name a fact in the selected policy.")
        if key in facts and facts[key] is not value:
            raise PolicyFormatError("A scenario fact has conflicting values.")
        facts[key] = value
    return facts


def evaluate_policy(clauses, ancestors, scenario):
    atoms = sorted({atom for clause in clauses.values() for group in clause.groups for atom, _ in group})
    values = _facts(scenario, atoms)
    unknown = [atom for atom in atoms if values.get(atom) is None]
    if len(unknown) > MAX_UNKNOWN:
        raise PolicyFormatError("Too many unresolved facts for complete evaluation.")
    keys = {atom: f"p{i}" for i, atom in enumerate(atoms)}
    rules = {}
    for key, clause in clauses.items():
        # The policy head checks an obligation per clause. Its approve/reject
        # verdict is a predicate match here, before outcome and override logic.
        if clause.groups != [[]]:
            text = " or ".join(
                "(" + " and ".join(f"fact.{keys[atom]} == {str(value).lower()}" for atom, value in group) + ")"
                for group in clause.groups if group
            )
            rules[key] = PolicyRule(id=key, modality="obligation", severity="block", predicate=text)
    evaluator = PolicyEvaluator()
    hypothesis = Hypothesis(id="policy-clause", statement="The policy condition applies.")
    branches = []
    for assignment in product((False, True), repeat=len(unknown)):
        world = {k: v for k, v in values.items() if v is not None} | dict(zip(unknown, assignment))
        facts = {keys[k]: FactValue(key=keys[k], value=v) for k, v in world.items()}
        active = set(clauses) - set(rules)
        for key, rule in rules.items():
            context = ReasoningContext(query=hypothesis.statement, policy_rules=[rule], structured_facts=facts)
            verdict = evaluator.evaluate(context, hypothesis).verdict.value
            if verdict == "approve":
                active.add(key)
            elif verdict != "reject":
                raise PolicyFormatError("A typed condition could not be evaluated.")
        suppressed = set().union(*(ancestors[key] for key in active))
        survivors = sorted(active - suppressed)
        outcomes = {clauses[key].allowed for key in survivors}
        decision = ("conflict" if len(outcomes) > 1 else "insufficient" if not outcomes
                    else "allow" if outcomes.pop() else "deny")
        branches.append({"assignment": dict(zip(unknown, assignment)), "active_rules": sorted(active),
                         "governing_rules": survivors, "decision": decision})
    outcomes = {branch["decision"] for branch in branches}
    decisive = []
    if len(outcomes) > 1 and "conflict" not in outcomes:
        decisions = {tuple(branch["assignment"].values()): branch["decision"] for branch in branches}
        decisive = [atom for i, atom in enumerate(unknown)
                    if any(decision != decisions[world[:i] + (not world[i],) + world[i + 1:]]
                           for world, decision in decisions.items())]
    decision = ("conflict" if "conflict" in outcomes else "insufficient" if "insufficient" in outcomes
                else "clarify" if decisive else outcomes.pop())
    return {"decision": decision, "facts": values, "decisive_unknowns": decisive, "branches": branches}


def read_policy_source(app, prefix, *, as_of=None):
    rows, snapshot = app.index.strict_source_rows({prefix}, as_of=as_of, max_rows=MAX_CHUNKS)
    ids = [re.sub(r"-v[0-9]+$", "", row["document_id"]) for row in rows]
    if (any(not id_in_prefix(row["document_id"], prefix) for row in rows)
            or len(set(ids)) != len(ids)
            or sum(len(row["chunk_text"]) for row in rows) > MAX_TEXT):
        raise PolicyFormatError("The scoped policy snapshot could not be validated.")
    return rows, snapshot


def execute_policy(app, message, *, caller=None, as_of=None, strict=False, recovery=None):
    from cpu_llm.pipeline import _caller_for

    def response(status, text, details=None, evidence=None):
        return {"message": message, "tenant_id": app.tenant_id, "status": status,
                "answer_status": status, "answer": text if status == "derived_inference" else None,
                "needs_clarification": status == "needs_clarification",
                "reply": {"text": text, "answer_status": status}, "answer_evidence": evidence or [],
                "policy": {"schema": "policy-decision-v1", **(details or {})}}

    if app.guard.check(message).decision != "allow":
        return response("blocked", "Request blocked.")
    if strict:
        return response("unsupported", "Strict evidence mode supports exact source lookup.")
    approved = message.lstrip().casefold().startswith("approved policy:")
    if approved:
        from cpu_llm.policy_ingestion import APPROVED_REQUEST

    request_pattern = APPROVED_REQUEST if approved else _REQUEST
    parsed_message = message.strip()
    if approved and recovery and recovery["date"]:
        parsed_message = re.sub(r"(?im)^(Effective on: )today[ \t]*(?=\r?\nScenario:)",
                                lambda match: match[1] + recovery["date"], parsed_message, count=1)
    if len(message) > MAX_TEXT or not (request := request_pattern.fullmatch(parsed_message)):
        if approved:
            return response("needs_clarification", "Provide Approved policy, Source, Effective on, and Scenario.")
        return response("needs_clarification", "Provide Policy, Source, and Scenario on separate lines.")
    context = _caller_for(app, caller)
    prefix = request["source"].casefold() + "-p"
    if context is not None and prefix not in context.allowed_sources:
        return response("insufficient_evidence", "The complete policy source is outside the caller's scope.")
    try:
        rows, snapshot = read_policy_source(app, prefix, as_of=as_of)
    except (PostgresError, RuntimeError):
        return response("unavailable", "The policy snapshot could not be read.")
    except ValueError:
        return response("insufficient_evidence", "The policy snapshot could not be read within validation limits.")
    details = {"stage": "policy_rule", "source": prefix, "as_of": snapshot}
    if parsed_message != message.strip():
        details["date_resolution"] = {"value": recovery["date"], "source": "declared_timezone"}
    try:
        topic = request["topic"].casefold().strip()
        if approved:
            from cpu_llm.policy_ingestion import load_policy

            clauses, ancestors, publication = load_policy(app, prefix, topic, request["date"], rows)
            details["publication"] = publication
        else:
            clauses, ancestors = compile_policy(rows, topic)
    except PolicyApprovalMissing as exc:
        return response("insufficient_evidence", str(exc), details)
    except (PostgresError, RuntimeError):
        return response("unavailable", "The approved policy could not be read.")
    except PolicyFormatError as exc:
        return response("unsupported", str(exc), details)
    if not clauses:
        return response("insufficient_evidence", "No supported section for the requested policy was found.", details)

    assistant = (getattr(app, "policy_assistant", None)
                 if approved and (recovery is None or recovery["model"]) else None)

    def add_suggestions(facts):
        if assistant is not None:
            from cpu_llm.policy_assist import suggest_policy_checks

            suggestions = suggest_policy_checks(assistant, topic, request["scenario"], clauses, facts)
            if suggestions is not None:
                details["assistance"] = suggestions

    try:
        result = evaluate_policy(clauses, ancestors, request["scenario"])
    except PolicyFormatError as exc:
        add_suggestions({})
        return response("needs_clarification", str(exc), details)
    result["rules"] = [{"id": key, "allowed": rule.allowed, "overrides": rule.overrides,
                        "conditions": rule.groups, "evidence": rule.evidence}
                       for key, rule in clauses.items()]
    evidence = []
    for rule in clauses.values():
        for span in rule.evidence:
            if span not in evidence:
                evidence.append(span)
    details.update(result)
    outcome = result["decision"]
    if outcome in {"clarify", "insufficient"}:
        add_suggestions(result["facts"])
    if outcome == "clarify" or outcome == "insufficient" and result["decisive_unknowns"]:
        text = "The decision depends on: " + ", ".join(result["decisive_unknowns"]) + "."
        return response("needs_clarification", text, details, evidence)
    if outcome == "conflict":
        return response("conflicting", "Applicable policy rules disagree.", details, evidence)
    if outcome == "insufficient":
        return response("insufficient_evidence", "The policy leaves at least one possible case undecided.", details, evidence)
    text = "The policy allows this." if outcome == "allow" else "The policy denies this."
    return response("derived_inference", text, details, evidence)
