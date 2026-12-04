"""Claim extraction and CPU claim-level verification (Design 02 section 4).

External text is split into atomic claims with their original offsets, polarity,
modality and quantities. Each claim is checked against the run's frozen,
authorized source snapshot - never against the model's own citations - and
receives one of the Design 02 statuses.

The entailment check is a deterministic, conservative *lexical* proxy:

* ``supported`` needs one source sentence covering at least 85% of the claim's
  content words, every claim number, the same polarity and the same word order of
  matched terms (so "A causes B" is not supported by "B causes A").
* ``contradicted`` needs an aligned sentence (subject and object terms present)
  with opposite polarity or a different number in the same unit.
* Support and contradiction together give ``conflicting_evidence``.
* Hedged claims ("may", "could") stay ``unverified_hypothesis`` even when the words
  occur in a source. Arithmetic claims are recomputed exactly.

Absence of support is ``insufficient_evidence``, never "false". Paraphrases that
use different words are not recognized (false ``insufficient_evidence``); this
limitation is reported rather than hidden.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Iterable, Sequence

from cpu_llm.compound.schemas import Claim, EpistemicStatus, EvidenceRef, Provenance, digest

MAX_CLAIMS = 32
_SENTENCE = re.compile(r"[^.!?\n]+(?:[.!?]+|$)")
_CLAUSE_SPLIT = re.compile(r";\s+|\s+(?:but|whereas|while|however)\s+", re.I)
_WORD = re.compile(r"[a-z0-9]+(?:\.\d+)?")
_NUMBER = re.compile(r"(?<![\w.])([-+]?\d+(?:,\d{3})*(?:\.\d+)?)\s*(%|[a-zA-Zµ°$€£]{1,6})?")
_NEGATION = re.compile(r"\b(?:not|no|never|neither|nor|without|cannot|none)\b|n't", re.I)
_HEDGE = re.compile(r"\b(?:may|might|could|possibly|perhaps|likely|unlikely|suggests?|hypothes\w+|potentially)\b",
                    re.I)
_STOP = frozenset("""a an the of to in on for by with at from and or its it their this that these those is are was
were be been being has have had do does did as into than then there which who whom whose what when where why how
also very more most much many some any each every can will would should shall about over under also""".split())
_ARITH = re.compile(r"(-?\d+(?:\.\d+)?)\s*(\+|-|\*|x|×|/|plus|minus|times|multiplied by|divided by)\s*"
                    r"(-?\d+(?:\.\d+)?)\s*(?:=|is|equals|gives)\s*(-?\d+(?:\.\d+)?)", re.I)
_IS_NUMBER = re.compile(r"\d+(?:\.\d+)?")
_OPS = {"+": "add", "plus": "add", "-": "sub", "minus": "sub", "*": "mul", "x": "mul", "×": "mul", "times": "mul",
        "multiplied by": "mul", "/": "div", "divided by": "div"}


def _stem(token: str) -> str:
    if len(token) > 5 and token.endswith(("sses", "shes", "ches", "xes", "zes")):
        return token[:-2]
    for suffix in ("ing", "ed", "s"):
        if len(token) > len(suffix) + 3 and token.endswith(suffix) and not token.endswith("ss"):
            return token[: -len(suffix)]
    return token


def _fold(text: str) -> str:
    """Accents dropped, so "Erdős" is one word, "erdos", not "erd" and "s"."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def content_terms(text: str) -> list[str]:
    return [_stem(t) for t in _WORD.findall(_fold(text).casefold()) if t not in _STOP and not _NEGATION.fullmatch(t)]


def numbers(text: str) -> list[tuple[Fraction, str]]:
    found = []
    for match in _NUMBER.finditer(text):
        try:
            found.append((Fraction(match.group(1).replace(",", "")), (match.group(2) or "").casefold()))
        except ValueError:
            continue
    return found


@dataclass(frozen=True)
class ExtractedClaim:
    text: str
    start: int
    end: int
    polarity: str
    modality: str


def extract_claims(text: str, *, limit: int = MAX_CLAIMS) -> tuple[list[ExtractedClaim], bool]:
    """Atomic clauses with offsets. Returns (claims, truncated). Never drops a clause silently."""
    claims: list[ExtractedClaim] = []
    for sentence in _SENTENCE.finditer(text or ""):
        raw = sentence.group(0)
        offset = sentence.start()
        pieces, cursor = [], 0
        for match in _CLAUSE_SPLIT.finditer(raw):
            pieces.append((cursor, match.start()))
            cursor = match.end()
        pieces.append((cursor, len(raw)))
        for begin, end in pieces:
            clause = raw[begin:end].strip()
            if len(content_terms(clause)) < 2:
                continue
            lead = raw[begin:end].index(clause[0]) if clause else 0
            start = offset + begin + lead
            claims.append(ExtractedClaim(
                text=clause.rstrip(" ,;"), start=start, end=start + len(clause.rstrip(" ,;")),
                polarity="negative" if _NEGATION.search(clause) else "positive",
                modality="hedged" if _HEDGE.search(clause) else "asserted"))
    return claims[:limit], len(claims) > limit


@dataclass
class Snapshot:
    """A frozen, authorized set of source chunks for one run."""

    rows: list[dict[str, Any]]
    snapshot_id: str = ""
    _sentences: list[tuple[str, int, int, str, str]] = field(default_factory=list, repr=False)

    def __post_init__(self) -> None:
        if not self.snapshot_id:
            self.snapshot_id = "snap-" + digest(sorted(
                (str(r.get("document_id")), hashlib.sha256(str(r.get("chunk_text", "")).encode()).hexdigest())
                for r in self.rows))
        for row in self.rows:
            chunk = str(row.get("chunk_text") or "")
            sha = hashlib.sha256(chunk.encode()).hexdigest()
            for match in _SENTENCE.finditer(chunk):
                sentence = match.group(0).strip()
                if len(sentence) < 8:
                    continue
                start = chunk.index(sentence, match.start())
                self._sentences.append((str(row["document_id"]), start, start + len(sentence), sentence, sha))

    def sentences(self):
        return self._sentences


def _order_ok(claim_terms: list[str], sentence_terms: list[str]) -> bool:
    positions = []
    for term in claim_terms:
        if term in sentence_terms:
            positions.append(sentence_terms.index(term))
    if len(positions) < 3:
        return True
    pairs = [(a, b) for i, a in enumerate(positions) for b in positions[i + 1:]]
    concordant = sum(1 for a, b in pairs if a <= b)
    return concordant / len(pairs) >= 0.8


def check_arithmetic(text: str) -> EpistemicStatus | None:
    match = _ARITH.search(text)
    if not match:
        return None
    a, op, b, c = Fraction(match.group(1)), _OPS[match.group(2).casefold()], Fraction(match.group(3)), \
        Fraction(match.group(4))
    if op == "div" and b == 0:
        return EpistemicStatus.INVALID
    value = {"add": a + b, "sub": a - b, "mul": a * b, "div": a / b if b else None}[op]
    return EpistemicStatus.COMPUTED_VERIFIED if value == c else EpistemicStatus.CONTRADICTED


@dataclass
class Verdict:
    claim: Claim
    supporting: list[EvidenceRef]
    opposing: list[EvidenceRef]
    coverage: float
    reason: str

    def public(self) -> dict[str, Any]:
        return dict(claim_id=self.claim.claim_id, text=self.claim.text, verdict=self.claim.status.value,
                    coverage=round(self.coverage, 3), reason=self.reason,
                    supporting=[e.evidence_id for e in self.supporting], opposing=[e.evidence_id for e in self.opposing],
                    span=list(self.claim.span) if self.claim.span else None)


class ClaimVerifier:
    def __init__(self, snapshot: Snapshot, *, support_threshold: float = 0.85, partial_threshold: float = 0.5) -> None:
        self.snapshot = snapshot
        self.support_threshold = support_threshold
        self.partial_threshold = partial_threshold
        self._index = [(doc, start, end, sentence, sha, content_terms(sentence), numbers(sentence),
                        bool(_NEGATION.search(sentence))) for doc, start, end, sentence, sha in snapshot.sentences()]

    def verify(self, text: str, *, provenance: Provenance, span: tuple[int, int] | None = None) -> Verdict:
        features = Claim.surface_features(text)
        base = dict(text=text, provenance=provenance, span=span, polarity=features["polarity"],
                    modality=features["modality"], quantities=features["quantities"])
        arithmetic = check_arithmetic(text)
        if arithmetic is not None:
            return Verdict(Claim(status=arithmetic, proof_ids=("exact_rational_recompute",), **base), [], [], 1.0,
                           "recomputed exactly")
        terms = content_terms(text)
        if len(terms) < 2:
            return Verdict(Claim(status=EpistemicStatus.INVALID, **base), [], [], 0.0, "not an atomic claim")
        # Numbers are compared separately, so word overlap aligns on the non-numeric terms.
        unique = {t for t in terms if not _IS_NUMBER.fullmatch(t)} or set(terms)
        claim_numbers = numbers(text)
        negative = features["polarity"] == "negative"
        supporting, opposing, best = [], [], 0.0
        for doc, start, end, sentence, sha, s_terms, s_numbers, s_negative in self._index:
            overlap = len(unique & set(s_terms)) / len(unique)
            best = max(best, overlap)
            if overlap < self.partial_threshold:
                continue
            ref = EvidenceRef(document_id=doc, quote=sentence, start=start, end=end, chunk_sha256=sha)
            same_units = {u for _, u in claim_numbers} & {u for _, u in s_numbers}
            numbers_match = all(any(v == sv and u == su for sv, su in s_numbers) for v, u in claim_numbers)
            numbers_differ = bool(claim_numbers) and bool(same_units) and not numbers_match
            if overlap >= 0.7 and (s_negative != negative or numbers_differ) and _order_ok(terms, s_terms):
                opposing.append(ref)
            elif overlap >= self.support_threshold and numbers_match and s_negative == negative \
                    and _order_ok(terms, s_terms):
                supporting.append(ref)
        if features["modality"] == "hedged":
            status, reason = EpistemicStatus.UNVERIFIED_HYPOTHESIS, "hedged claims stay unverified"
        elif supporting and opposing:
            status, reason = EpistemicStatus.CONFLICTING_EVIDENCE, "sources both support and contradict"
        elif supporting:
            status, reason = EpistemicStatus.SUPPORTED, "an authorized source sentence entails it lexically"
        elif opposing:
            status, reason = EpistemicStatus.CONTRADICTED, "an aligned source differs in polarity or value"
        elif best >= self.partial_threshold:
            status, reason = EpistemicStatus.PARTIALLY_SUPPORTED, "only part of the claim is covered"
        else:
            status, reason = EpistemicStatus.INSUFFICIENT_EVIDENCE, "no authorized source covers it"
        evidence = tuple(supporting[:3]) if status is EpistemicStatus.SUPPORTED else tuple((supporting + opposing)[:4])
        return Verdict(Claim(status=status, evidence=evidence, **base), supporting[:3], opposing[:3], best, reason)

    def verify_text(self, text: str, *, provenance: Provenance, limit: int = MAX_CLAIMS) -> tuple[list[Verdict], bool]:
        extracted, truncated = extract_claims(text, limit=limit)
        return [self.verify(c.text, provenance=provenance, span=(c.start, c.end)) for c in extracted], truncated


def verify_many(verifier: ClaimVerifier, texts: Iterable[str], *, provenance: Provenance) -> list[Verdict]:
    return [verifier.verify(t, provenance=provenance) for t in texts if isinstance(t, str) and t.strip()]


def snapshot_for(app, ctx) -> Snapshot:
    """Freeze the caller's authorized snapshot (same reader as Frontier, Deepen and Invention)."""
    from cpu_llm.invention import _snapshot
    rows, _when = _snapshot(app, ctx.allowed_sources, ctx.as_of)
    return Snapshot([dict(document_id=r["document_id"], chunk_text=r["chunk_text"]) for r in rows])


def summarize(verdicts: Sequence[Verdict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for v in verdicts:
        counts[v.claim.status.value] = counts.get(v.claim.status.value, 0) + 1
    return dict(sorted(counts.items()))
