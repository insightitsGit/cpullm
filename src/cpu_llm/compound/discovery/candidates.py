"""Discovery candidate contract and producer adapters (Design 03 section 3, Design 04 inputs).

A ``Candidate`` is one typed hypothesis: subjects, predicate, object and mediators,
with source-supported premises kept apart from speculative parent premises. IDs are
content-derived, so the same hypothesis from the same parents always has the same
ID. A parent hypothesis is never cited as factual evidence.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field, replace
from typing import Any, Iterable, Mapping

from cpu_llm.compound.schemas import EvidenceRef, digest, to_plain

CANDIDATE_SCHEMA = "discovery-candidate-v1"
CLAIM_STATUS = "UNVERIFIED_HYPOTHESIS"
POSITIVE = frozenset({"increases", "causes", "supports", "drives", "raises", "enables", "jointly_drive",
                      "jointly_support", "produces", "generates"})
NEGATIVE = frozenset({"decreases", "constrains", "limits", "reduces", "undermines", "lowers", "inhibits",
                      "jointly_undermine", "co_constrain", "jointly_reduce", "offset"})


def sign(predicate: str) -> int:
    p = (predicate or "").casefold()
    return 1 if p in POSITIVE else -1 if p in NEGATIVE else 0


def compose_predicate(predicates: Iterable[str]) -> str:
    """Sign algebra over a chain: unknown links make the chain ``affects``."""
    total = 1
    for p in predicates:
        s = sign(p)
        if s == 0:
            return "affects"
        total *= s
    return "increases" if total > 0 else "decreases"


def key(term: str) -> str:
    from cpu_llm.frontier import term_key
    return term_key(term or "") or (term or "").casefold().strip()


def same_term(left: str, right: str) -> bool:
    from cpu_llm.frontier import related
    a, b = key(left), key(right)
    return bool(a) and bool(b) and (a == b or related(a, b))


@dataclass(frozen=True)
class Premise:
    """One source-backed relation (subject, predicate, object) with its exact span."""

    subject: str
    predicate: str
    object: str
    evidence: EvidenceRef

    def public(self) -> dict[str, Any]:
        return dict(subject=self.subject, predicate=self.predicate, object=self.object,
                    evidence=to_plain(self.evidence))


@dataclass(frozen=True)
class Candidate:
    subjects: tuple[str, ...]
    predicate: str
    object: str
    text: str
    producer: str                                   # frontier | invention | cpu_synthesis | external:<provider>
    pattern: str = "chain"                          # chain | convergent | divergent | direct | design
    via: tuple[str, ...] = ()
    polarity: str = "positive"
    modality: str = "hypothetical"
    scope: str = "authorized snapshot"
    mechanism: str = ""
    operator: str = "seed"                          # seed | recombination | alternative_mechanism | competing_explanation | external_synthesis | external_investigation
    premises: tuple[Premise, ...] = ()
    parent_ids: tuple[str, ...] = ()
    inherited: tuple[str, ...] = ()                 # what came from parents, as text
    added: str = ""                                 # what this candidate adds
    assumptions: tuple[str, ...] = ()
    predictions: tuple[str, ...] = ()
    falsification: str = ""
    generation: int = 0
    model: str | None = None
    origin_scores: Mapping[str, Any] = field(default_factory=dict)   # producer's own semantics, never re-labelled
    origin_id: str | None = None

    @property
    def candidate_id(self) -> str:
        return "cand-" + digest([sorted(key(s) for s in self.subjects), self.predicate, key(self.object),
                                 [key(v) for v in self.via], self.polarity, sorted(self.parent_ids), self.operator])

    @property
    def semantic_key(self) -> str:
        """Dedup key: same endpoints, mediators, direction and polarity. Different polarity never merges."""
        return digest([sorted(key(s) for s in self.subjects), sign(self.predicate), key(self.object),
                       [key(v) for v in self.via], self.polarity])

    @property
    def mechanism_key(self) -> str:
        """Cluster key for diversity: the mediating or hub term, else the object."""
        return key(self.via[-1]) if self.via else key(self.object)

    @property
    def terms(self) -> tuple[str, ...]:
        return (*self.subjects, *self.via, self.object)

    @property
    def evidence(self) -> tuple[EvidenceRef, ...]:
        seen, refs = set(), []
        for p in self.premises:
            if p.evidence.evidence_id not in seen:
                seen.add(p.evidence.evidence_id)
                refs.append(p.evidence)
        return tuple(refs)

    def with_(self, **changes) -> "Candidate":
        return replace(self, **changes)

    def public(self) -> dict[str, Any]:
        return dict(schema=CANDIDATE_SCHEMA, candidate_id=self.candidate_id, text=self.text, pattern=self.pattern,
                    subjects=list(self.subjects), predicate=self.predicate, object=self.object, via=list(self.via),
                    polarity=self.polarity, modality=self.modality, scope=self.scope, mechanism=self.mechanism,
                    producer=self.producer, model=self.model, operator=self.operator, generation=self.generation,
                    parent_ids=list(self.parent_ids), inherited=list(self.inherited), added=self.added,
                    premises=[p.public() for p in self.premises], assumptions=list(self.assumptions),
                    predictions=list(self.predictions), falsification_test=self.falsification,
                    origin_id=self.origin_id, origin_scores=dict(self.origin_scores),
                    claim_status=CLAIM_STATUS, promotion="blocked")


def _ref(item: Mapping[str, Any]) -> EvidenceRef | None:
    if not item.get("document_id") or not isinstance(item.get("quote"), str):
        return None
    return EvidenceRef.from_citation(dict(item))


def _premises(citations: Iterable[Mapping[str, Any]]) -> tuple[Premise, ...]:
    out = []
    for item in citations or ():
        ref = _ref(item)
        if ref is None:
            continue
        out.append(Premise(subject=str(item.get("subject") or ""), predicate=str(item.get("relation") or ""),
                           object=str(item.get("object") or ""), evidence=ref))
    return tuple(out)


_READ_AS = re.compile(r"\s*\(read as [^)]*\)\s*$", re.I)


def _plain(term: Any) -> str:
    """Frontier annotates head-noun bridges as 'x (read as y)'; the typed term is the surface term."""
    return _READ_AS.sub("", str(term or "")).strip()


def from_frontier(entry: Mapping[str, Any]) -> Candidate:
    """Normalize one Frontier hypothesis without padding or rescoring."""
    pattern = entry.get("pattern") or "chain"
    anchors = [_plain(a) for a in entry.get("anchors") or []]
    if pattern == "chain" and len(anchors) >= 2:
        subjects, obj = (anchors[0],), anchors[-1]
    elif len(anchors) >= 3:
        subjects, obj = (anchors[0], anchors[1]), anchors[2]
    else:
        subjects, obj = tuple(anchors[:1]), anchors[-1] if anchors else ""
    assumptions = entry.get("assumptions") or ()
    if isinstance(assumptions, str):
        assumptions = (assumptions,)
    return Candidate(subjects=tuple(subjects), predicate=str(entry.get("relation") or "affects"), object=str(obj),
                     via=tuple(_plain(v) for v in entry.get("via") or ()), pattern=pattern, text=str(entry.get("text") or ""),
                     producer="frontier", mechanism=str(entry.get("hub") or ""), premises=_premises(entry.get("citations")),
                     assumptions=tuple(assumptions), falsification=str(entry.get("falsification_test") or ""),
                     origin_scores=dict(entry.get("scores") or {}), origin_id=entry.get("id"))


def from_invention(proposal: Mapping[str, Any]) -> Candidate:
    premises = []
    for item in proposal.get("premises") or ():
        ref = _ref(item)
        if ref is not None:
            premises.append(Premise(subject=str(item.get("subject") or ""), predicate=str(item.get("relation") or ""),
                                    object=str(item.get("object") or ""), evidence=ref))
    assumptions = proposal.get("assumptions") or ()
    if isinstance(assumptions, str):
        assumptions = (assumptions,)
    text = str(proposal.get("proposal") or "")
    return Candidate(subjects=(str(proposal.get("subject") or ""),), predicate=str(proposal.get("relation") or "affects"),
                     object=str(proposal.get("object") or ""), pattern="design", text=text, producer="invention",
                     mechanism=str(proposal.get("tradeoff") or ""), premises=tuple(premises),
                     assumptions=tuple(assumptions), falsification=str(proposal.get("test") or ""),
                     origin_id=hashlib.sha256(text.encode()).hexdigest()[:12])


def frontier_candidates(topic: str, rows: list[dict], *, limits=None, screen=None) -> tuple[list[Candidate], dict]:
    """Run the pure Frontier core on an authorized snapshot."""
    from cpu_llm.frontier import run_frontier
    receipt = run_frontier(topic, rows, limits=limits, screen=screen)
    return [from_frontier(h) for h in receipt.get("hypotheses") or ()], dict(
        producer="frontier", status=receipt.get("status"), returned=len(receipt.get("hypotheses") or ()),
        survivors=receipt.get("survivors"), relation_edges=receipt.get("relation_edges"),
        scoped_edges=receipt.get("scoped_edges"), candidates_generated=receipt.get("candidates_generated"),
        candidates_passed=receipt.get("candidates_passed"), candidates_rejected=receipt.get("candidates_rejected"),
        topic_terms=receipt.get("topic_terms"), focus_terms=receipt.get("focus_terms"),
        topic_match=receipt.get("topic_match"),
        incomplete=receipt.get("incomplete"), stop_reason=receipt.get("stop_reason"))


def invention_candidates(app, seed: str, rows: list[dict]) -> tuple[list[Candidate], dict]:
    """Run the Invention core on the same snapshot (encoder used when the appliance has one)."""
    from types import SimpleNamespace

    from cpu_llm.invention import _innovation_options

    def result(status, text, invention=None):
        return dict(answer_status=status, reply=dict(text=text), invention=invention or {})

    index = getattr(app, "index", None)
    host = app if index is not None and hasattr(index, "pipeline") else SimpleNamespace(
        index=SimpleNamespace(pipeline=None, engine=None))
    receipt = dict(triggered=True, proposals=[], complete=True)
    response = _innovation_options(host, seed, rows, None, receipt, result)
    proposals = (response.get("invention") or {}).get("proposals") or []
    producer_receipt = dict(
        producer="invention", status=response.get("answer_status"), returned=len(proposals),
        relationships=len((response.get("invention") or {}).get("relationships") or ()),
        complete=(response.get("invention") or {}).get("complete"))
    # Invention found no seed: reach for conceptually related evidence with the reasoning nodes (advisory only).
    if not proposals and hasattr(app, "reasoning_recovery"):
        producer_receipt["reasoning_recovery"] = app.reasoning_recovery(seed, rows=rows)
    return [from_invention(p) for p in proposals], producer_receipt
