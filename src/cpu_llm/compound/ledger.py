"""Shared claim and evidence ledger with contradiction detection (Design 01 steps 4-5).

The ledger is append-only for one run. Identical claims are deduplicated without
double-counting their evidence; agreement between producers adds no evidence.
Two claims conflict only when they are *aligned* - same subject and predicate
after normalization, and quantities in the same unit - and differ in polarity or
value. A conflict is never resolved by majority vote or confidence averaging; it
is quarantined and disclosed.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from typing import Iterable

from cpu_llm.compound.schemas import (Claim, EpistemicStatus, EvidenceRef, PUBLISHABLE_FACT_STATUSES,
                                      normalize_proposition)

_COPULA = re.compile(
    r"^(?P<subject>.+?)\s+(?P<predicate>is not|isn't|are not|aren't|was not|wasn't|were not|weren't|does not|"
    r"doesn't|did not|didn't|cannot|is|are|was|were|has|have|had|costs?|equals?|weighs?|measures?|contains?|"
    r"requires?|reduces?|increases?|causes?|limits?|constrains?)\s+(?P<object>.+?)[.!]?$", re.I)
_UNIT_VALUE = re.compile(r"(?P<value>[-+]?\d+(?:,\d{3})*(?:\.\d+)?)\s*(?P<unit>%|[a-zA-Zµ°$€£]{1,6})?")
_STOP = frozenset("the a an of to in on for by with at from and or its their this that these those".split())
_NEGATED = {"is not": "is", "isn't": "is", "are not": "are", "aren't": "are", "was not": "was", "wasn't": "was",
            "were not": "were", "weren't": "were", "does not": "does", "doesn't": "does", "did not": "did",
            "didn't": "did", "cannot": "can"}
_PLURAL_FORMS = {"are": "is", "were": "was", "have": "has", "costs": "cost", "equals": "equal"}


def _content(text: str) -> frozenset[str]:
    return frozenset(t.rstrip("s") for t in re.findall(r"[a-z0-9]+", text.casefold()) if t not in _STOP)


@dataclass(frozen=True)
class Structure:
    subject: frozenset[str]
    predicate: str
    polarity: str
    object_text: str
    quantities: tuple[tuple[float, str], ...]


def structure(claim: Claim) -> Structure | None:
    """A conservative parse. ``None`` means the claim is not comparable; never a guess."""
    text = claim.text.strip()
    match = _COPULA.match(text)
    if not match:
        return None
    predicate = match["predicate"].casefold()
    polarity = "negative" if predicate in _NEGATED or claim.polarity == "negative" else "positive"
    predicate = _NEGATED.get(predicate, predicate)
    predicate = _PLURAL_FORMS.get(predicate, predicate)
    subject = _content(match["subject"])
    if not subject:
        return None
    quantities = []
    for item in _UNIT_VALUE.finditer(match["object"]):
        try:
            quantities.append((float(item["value"].replace(",", "")), (item["unit"] or "").casefold()))
        except ValueError:
            continue
    return Structure(subject, predicate, polarity, normalize_proposition(match["object"]), tuple(quantities))


@dataclass(frozen=True)
class Conflict:
    left: str
    right: str
    kind: str          # polarity | value
    detail: str

    def public(self) -> dict[str, str]:
        return dict(left=self.left, right=self.right, kind=self.kind, detail=self.detail)


# Formal mathematical statements (Derive) are checked by Derive itself; the sentence heuristics below would read
# "divisible by 3" and "divisible by 4" as a value conflict between two independently checked lemmas.
FORMAL_SCOPE = "formal_statement"


@dataclass
class ClaimLedger:
    claims: dict[str, Claim] = field(default_factory=dict)
    evidence: dict[str, EvidenceRef] = field(default_factory=dict)
    order: list[str] = field(default_factory=list)
    conflicts: list[Conflict] = field(default_factory=list)
    duplicates: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def add(self, claim: Claim) -> bool:
        """Append a claim. Returns False for an exact duplicate (no evidence double-counting)."""
        with self._lock:
            key = self._dedup_key(claim)
            existing = next((c for c in self.claims.values() if self._dedup_key(c) == key), None)
            if existing is not None:
                self.duplicates += 1
                return False
            self.claims[claim.claim_id] = claim
            self.order.append(claim.claim_id)
            for ref in claim.evidence:
                self.evidence.setdefault(ref.evidence_id, ref)
            self._detect(claim)
            return True

    def extend(self, claims: Iterable[Claim]) -> int:
        return sum(self.add(c) for c in claims)

    def replace(self, claim: Claim) -> None:
        """Record a status change (for example after verification). The id stays stable."""
        with self._lock:
            if claim.claim_id not in self.claims:
                self.order.append(claim.claim_id)
            self.claims[claim.claim_id] = claim
            for ref in claim.evidence:
                self.evidence.setdefault(ref.evidence_id, ref)

    @staticmethod
    def _dedup_key(claim: Claim) -> tuple:
        return (normalize_proposition(claim.text), claim.polarity, claim.status,
                tuple(sorted(e.evidence_id for e in claim.evidence)))

    def _detect(self, new: Claim) -> None:
        if new.status not in PUBLISHABLE_FACT_STATUSES or new.scope == FORMAL_SCOPE:
            return
        mine = structure(new)
        if mine is None:
            return
        for other_id in self.order:
            other = self.claims[other_id]
            if other.claim_id == new.claim_id or other.status not in PUBLISHABLE_FACT_STATUSES \
                    or other.scope == FORMAL_SCOPE:
                continue
            theirs = structure(other)
            if theirs is None or theirs.predicate != mine.predicate:
                continue
            overlap = len(mine.subject & theirs.subject) / max(1, len(mine.subject | theirs.subject))
            if overlap < 0.8:
                continue
            if mine.polarity != theirs.polarity and (mine.object_text == theirs.object_text
                                                     or _content(mine.object_text) == _content(theirs.object_text)):
                self.conflicts.append(Conflict(other.claim_id, new.claim_id, "polarity",
                                               f"{other.text!r} vs {new.text!r}"))
                continue
            if mine.quantities and theirs.quantities and mine.polarity == theirs.polarity:
                units_a = {u for _, u in mine.quantities}
                units_b = {u for _, u in theirs.quantities}
                if units_a == units_b and sorted(v for v, _ in mine.quantities) != sorted(v for v, _ in theirs.quantities):
                    self.conflicts.append(Conflict(other.claim_id, new.claim_id, "value",
                                                   f"{other.text!r} vs {new.text!r}"))

    def conflicted_ids(self) -> set[str]:
        return {c.left for c in self.conflicts} | {c.right for c in self.conflicts}

    def by_status(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for claim in self.claims.values():
            counts[claim.status.value] = counts.get(claim.status.value, 0) + 1
        return dict(sorted(counts.items()))

    def summary(self) -> dict:
        return dict(claims=len(self.claims), evidence=len(self.evidence), duplicates=self.duplicates,
                    by_status=self.by_status(), conflicts=[c.public() for c in self.conflicts],
                    hypotheses_promoted=0)

    def published_facts(self) -> list[Claim]:
        conflicted = self.conflicted_ids()
        return [self.claims[i] for i in self.order if self.claims[i].status in PUBLISHABLE_FACT_STATUSES
                and i not in conflicted]


def is_hypothesis(claim: Claim) -> bool:
    return claim.status in (EpistemicStatus.UNVERIFIED_HYPOTHESIS, EpistemicStatus.EXTERNAL_UNVERIFIED)
