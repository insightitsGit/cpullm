"""Adaptive Discovery Bridge: diagnostics and validated query repair (Design 05).

When Frontier or Invention return nothing useful, the bridge classifies why from
the producer's own receipt counters (never from model speculation), proposes
repaired queries - deterministically from the authorized snapshot's vocabulary,
and optionally from an external query planner - validates every proposal on the
CPU (schema, objective alignment, drift, injection, duplicates, node
compatibility, budget), and retries under a bounded controller.

The user's objective is immutable. Access denial, strict mode and missing coverage
are never "repaired" by generation: missing coverage becomes a source request.
New terminology is a search term, never a fact. Original results are preserved.
"""

from __future__ import annotations

import concurrent.futures as futures
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

from cpu_llm.compound.claims import Snapshot, content_terms
from cpu_llm.compound.schemas import digest

DIAGNOSTIC_SCHEMA = "discovery-diagnostic-v1"
REPAIR_SCHEMA = "query-repair-v1"
STRATEGIES = frozenset({"synonym_expansion", "decomposition", "abstraction_shift", "mechanism_focus",
                        "relation_reversal_question", "cross_domain"})
NODES = frozenset({"frontier", "invention"})
REPAIRABLE = frozenset({"lexical_mismatch", "incompatible_relations", "no_viable_candidate", "duplicate_candidates",
                        "topic_drift"})
DEFAULTS = dict(max_rounds=3, queries_per_round=3, concurrency=2, min_candidates=3, plateau=2, max_seconds=120.0)
# Relation verbs are not search topics (stems as produced by claims.content_terms).
_RELATION_WORDS = frozenset(content_terms(
    "increases decreases reduces raises lowers limits constrains affects causes drives enables prevents improves "
    "supports undermines requires produces generates leads results depends"))
_INJECTION = re.compile(r"ignore (?:all |any |the )?(?:previous|prior|above)|system prompt|developer message|"
                        r"https?://|<\s*/?\s*script|```|\bexec(?:ute)?\b|\bsudo\b|\bapi[_ -]?key\b|\bpassword\b|"
                        r"\bdrop table\b|\btool(?:s)?\s*:", re.I)


@dataclass
class DiscoveryDiagnostic:
    run_id: str
    objective_id: str
    snapshot_id: str
    node: str
    attempted_query: str
    status: str
    candidate_counts: dict[str, Any]
    rejection_reasons: dict[str, int]
    topic_coverage: dict[str, bool]
    missing_terms: list[str]
    budget_used: dict[str, Any] = field(default_factory=dict)
    previous_attempt_ids: list[str] = field(default_factory=list)
    classification: str = "unknown"
    repairable: bool = False
    detail: str = ""

    @property
    def normalized_query_hash(self) -> str:
        return normalized_hash(self.attempted_query)

    @property
    def attempt_id(self) -> str:
        return "att-" + digest([self.run_id, self.node, self.normalized_query_hash])

    def public(self) -> dict[str, Any]:
        return dict(schema=DIAGNOSTIC_SCHEMA, run_id=self.run_id, objective_id=self.objective_id,
                    snapshot_id=self.snapshot_id, node=self.node, attempt_id=self.attempt_id,
                    attempted_query=self.attempted_query, normalized_query_hash=self.normalized_query_hash,
                    status=self.status, candidate_counts=self.candidate_counts,
                    rejection_reasons=self.rejection_reasons, topic_coverage=self.topic_coverage,
                    missing_terms=self.missing_terms, budget_used=self.budget_used,
                    previous_attempt_ids=self.previous_attempt_ids, classification=self.classification,
                    repairable=self.repairable, detail=self.detail)


def normalized_hash(query: str) -> str:
    return digest(sorted(set(content_terms(query))))


class Vocabulary:
    """Authorized snapshot vocabulary: term frequencies and co-occurrence, nothing else."""

    def __init__(self, snapshot: Snapshot) -> None:
        self.snapshot = snapshot
        self.frequency: Counter = Counter()
        self.sentences: list[set[str]] = []
        self._surface: dict[str, Counter] = {}
        for _doc, _s, _e, sentence, _h in snapshot.sentences():
            terms = set(content_terms(sentence))
            self.sentences.append(terms)
            self.frequency.update(terms)
            for word in re.findall(r"[A-Za-z][A-Za-z-]+", sentence):
                stems = content_terms(word)
                if len(stems) == 1:
                    self._surface.setdefault(stems[0], Counter())[word.casefold()] += 1

    def surface(self, stem: str) -> str:
        """The most frequent source spelling of a stem (queries use real words, not stems)."""
        words = self._surface.get(stem)
        return words.most_common(1)[0][0] if words else stem

    def covers(self, term: str) -> bool:
        return self.frequency.get(term, 0) > 0

    def neighbours(self, terms: set[str], limit: int = 12) -> list[str]:
        """Terms that co-occur with any of ``terms`` in one sentence, most frequent first."""
        counts: Counter = Counter()
        for sentence in self.sentences:
            if sentence & terms:
                counts.update(t for t in sentence - terms if t not in _RELATION_WORDS)
        # ties broken by term so the result does not depend on set iteration order (hash seed)
        return [t for t, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]]

    def stem_matches(self, term: str) -> list[str]:
        """Lexical variants in the snapshot sharing a 4-letter prefix (deterministic synonym proxy)."""
        if len(term) < 4:
            return []
        return sorted(t for t in self.frequency if t != term and t[:4] == term[:4])[:4]


def diagnose(receipt: Mapping[str, Any], *, query: str, node: str, run_id: str, objective: str,
             vocabulary: Vocabulary, previous: Sequence[str] = (), min_candidates: int = 3) -> DiscoveryDiagnostic:
    terms = list(dict.fromkeys(content_terms(query)))
    coverage = {t: vocabulary.covers(t) for t in terms}
    missing = [t for t, ok in coverage.items() if not ok]
    rejected = dict(receipt.get("candidates_rejected") or {})
    counts = dict(returned=receipt.get("returned", 0), survivors=receipt.get("survivors"),
                  relation_edges=receipt.get("relation_edges"), scoped_edges=receipt.get("scoped_edges"))
    diag = DiscoveryDiagnostic(run_id=run_id, objective_id="obj-" + digest(objective), snapshot_id=vocabulary.snapshot.snapshot_id,
                               node=node, attempted_query=query, status=str(receipt.get("status")),
                               candidate_counts=counts, rejection_reasons=rejected, topic_coverage=coverage,
                               missing_terms=missing, previous_attempt_ids=list(previous))
    returned = counts["returned"] or 0
    match = receipt.get("topic_match") or {}
    share = match.get("on_topic_share")
    on_topic = returned if share is None else int(round(share * returned))
    counts["on_topic"] = on_topic
    if receipt.get("status") == "blocked":
        diag.classification, diag.detail = "access_denied", "the request was refused by policy"
    elif receipt.get("status") == "unavailable":
        diag.classification, diag.detail = "provider_failure", "the source store could not be read"
    elif str(receipt.get("stop_reason") or "").startswith(("deadline", "budget", "max_")):
        diag.classification, diag.detail = "exhausted_budget", str(receipt.get("stop_reason"))
    elif not vocabulary.sentences:
        diag.classification, diag.detail = "missing_coverage", "the authorized snapshot is empty"
    elif not terms:
        diag.classification, diag.detail = "ambiguity", "the request names no content terms"
    elif returned and match.get("drift_warning") and on_topic < min_candidates:
        # Candidates that do not name the request are not an answer to it, however many there are.
        diag.classification = "topic_drift"
        diag.detail = (f"{on_topic} of {returned} candidates name the request's terms "
                       f"{', '.join(match.get('focus_terms') or [])}")
    elif returned >= min_candidates:
        diag.classification, diag.detail = "adequate", f"{returned} candidates"
    elif not any(coverage.values()):
        diag.classification, diag.detail = "missing_coverage", "no authorized source mentions the request's terms"
    elif missing:
        diag.classification, diag.detail = "lexical_mismatch", "some request terms do not occur in the sources"
    elif (counts.get("scoped_edges") or 0) > 0 and rejected:
        top = max(rejected, key=rejected.get)
        diag.classification = "duplicate_candidates" if "duplicate" in top else "incompatible_relations"
        diag.detail = f"relations in scope were rejected by the filters (most often {top})"
    else:
        diag.classification, diag.detail = "no_viable_candidate", "terms occur but no relation combines them"
    diag.repairable = diag.classification in REPAIRABLE
    return diag


@dataclass(frozen=True)
class QueryRepairProposal:
    query_id: str
    parent_attempt_id: str
    target_node: str
    query_text: str
    repair_strategy: str
    rationale: str = ""
    expected_new_coverage: tuple[str, ...] = ()
    assumptions: tuple[str, ...] = ()
    required_sources: tuple[str, ...] = ()
    source: str = "deterministic"

    def public(self) -> dict[str, Any]:
        return dict(schema=REPAIR_SCHEMA, query_id=self.query_id, parent_attempt_id=self.parent_attempt_id,
                    target_node=self.target_node, query_text=self.query_text, repair_strategy=self.repair_strategy,
                    rationale=self.rationale, expected_new_coverage=list(self.expected_new_coverage),
                    assumptions=list(self.assumptions), required_sources=list(self.required_sources),
                    source=self.source, claim_status="search_term_not_fact")


_FOCUS_WORD = re.compile(r"[A-Za-z][A-Za-z]{2,}(?:-[A-Za-z]{2,})*")
_NOISE_WORDS = frozenset("""we our us they their this that these those its it displaystyle mathrm mathbf frac left
    right text operatorname cdot quad also thus hence here there""".split())


def _objective(objective: str) -> tuple[set[str], set[str]]:
    """The objective's distinctive terms, and the kind words among its terms."""
    from cpu_llm.compound.discovery.synthesis import objective_terms_of
    distinct = objective_terms_of(objective)
    return distinct, set(content_terms(objective)) - distinct


def names_objective(candidate: Any, distinct: set[str]) -> bool:
    terms = getattr(candidate, "terms", None) or ()
    return bool({t for term in terms for t in content_terms(term)} & distinct)


def deterministic_repairs(diag: DiscoveryDiagnostic, objective: str, vocabulary: Vocabulary,
                          limit: int = 6) -> list[QueryRepairProposal]:
    """Synonym/variant expansion, decomposition, abstraction and mechanism focus from snapshot vocabulary."""
    objective_terms = set(content_terms(objective))
    words = {}
    for word in re.findall(r"[A-Za-z][A-Za-z-]+", diag.attempted_query):
        stems = content_terms(word)
        if len(stems) == 1:
            words.setdefault(stems[0], word)
    present = [t for t, ok in diag.topic_coverage.items() if ok]
    shown = [words.get(t) or vocabulary.surface(t) for t in present]
    out: list[tuple[str, str, str]] = []
    for term in diag.missing_terms:
        original = words.get(term, term)
        for variant in vocabulary.stem_matches(term):
            replacement = vocabulary.surface(variant)
            text = re.sub(r"\b" + re.escape(original) + r"\b", replacement, diag.attempted_query, count=1) \
                if original in diag.attempted_query else f"{' '.join(shown)} {replacement}"
            out.append(("synonym_expansion", text, f"'{original}' does not occur in the sources; '{replacement}' does"))
    if len(present) >= 2:
        for word in shown:
            out.append(("decomposition", word, "one objective term at a time"))
    if present:
        for neighbour in vocabulary.neighbours(set(present), limit=12):
            word = vocabulary.surface(neighbour)
            if not _FOCUS_WORD.fullmatch(word) or word.casefold() in _NOISE_WORDS:
                continue                      # "we", "1", "s-", "displaystyle" focus nothing
            out.append(("mechanism_focus", f"{shown[0]} {word}", f"'{word}' co-occurs with '{shown[0]}'"))
    proposals, seen = [], set()
    for strategy, text, why in out:
        text = re.sub(r"\s+", " ", text).strip()
        h = normalized_hash(text)
        if not text or h in seen or h == diag.normalized_query_hash:
            continue
        seen.add(h)
        new_terms = tuple(t for t in content_terms(text) if t not in objective_terms)
        proposals.append(QueryRepairProposal(query_id="q-" + digest([diag.attempt_id, text]),
                                             parent_attempt_id=diag.attempt_id, target_node=diag.node,
                                             query_text=text, repair_strategy=strategy, rationale=why,
                                             expected_new_coverage=new_terms))
        if len(proposals) >= limit:
            break
    return proposals


def validate_proposal(proposal: Any, *, diag: DiscoveryDiagnostic, objective: str, vocabulary: Vocabulary,
                      tried: set[str]) -> tuple[QueryRepairProposal | None, str]:
    """CPU validation of one (possibly external) proposal. Returns (proposal, reason)."""
    if isinstance(proposal, Mapping):
        allowed = {"query_id", "parent_attempt_id", "target_node", "query_text", "repair_strategy", "rationale",
                   "expected_new_coverage", "assumptions", "required_sources"}
        if set(proposal) - allowed:
            return None, "unknown fields"
        try:
            proposal = QueryRepairProposal(
                query_id=str(proposal.get("query_id") or "q-ext-" + digest(proposal.get("query_text"))),
                parent_attempt_id=str(proposal.get("parent_attempt_id") or ""),
                target_node=str(proposal.get("target_node") or ""), query_text=str(proposal.get("query_text") or ""),
                repair_strategy=str(proposal.get("repair_strategy") or ""),
                rationale=str(proposal.get("rationale") or "")[:400],
                expected_new_coverage=tuple(str(x) for x in proposal.get("expected_new_coverage") or ())[:8],
                assumptions=tuple(str(x) for x in proposal.get("assumptions") or ())[:6],
                required_sources=tuple(str(x) for x in proposal.get("required_sources") or ())[:6], source="external")
        except (TypeError, ValueError):
            return None, "malformed"
    if not isinstance(proposal, QueryRepairProposal):
        return None, "malformed"
    text = proposal.query_text.strip()
    if not 2 <= len(text) <= 200:
        return None, "query length"
    if proposal.parent_attempt_id != diag.attempt_id:
        return None, "not bound to the diagnosed attempt"
    if proposal.target_node not in NODES:
        return None, "unknown target node"
    if proposal.repair_strategy not in STRATEGIES:
        return None, "unknown repair strategy"
    if _INJECTION.search(text) or _INJECTION.search(proposal.rationale):
        return None, "instruction-like or unsafe content"
    h = normalized_hash(text)
    if h in tried:
        return None, "duplicate query"
    terms = set(content_terms(text))
    if not terms:
        return None, "no content terms"
    if sum(1 for t in terms if not vocabulary.covers(t)) / len(terms) > 0.5:
        return None, "outside the authorized sources' vocabulary"
    distinct, kinds = _objective(objective)
    if kinds and terms <= kinds:
        return None, "only kind words"       # "conjecture" alone is every conjecture, not this one
    linked = distinct | set(vocabulary.neighbours(distinct & set(vocabulary.frequency), limit=40))
    if not terms & linked:
        return None, "objective drift"
    return proposal, "valid"


@dataclass
class Attempt:
    attempt_id: str
    query: str
    node: str
    strategy: str
    source: str
    candidates: list[Any]
    receipt: dict[str, Any]
    diagnostic: DiscoveryDiagnostic


def _producer(node: str, rows, app) -> Callable[[str], tuple[list[Any], dict]]:
    from cpu_llm.compound.discovery.candidates import frontier_candidates, invention_candidates
    if node == "frontier":
        return lambda q: frontier_candidates(q, rows)
    return lambda q: invention_candidates(app, q, rows)


def run_bridge(objective: str, rows: list[dict], *, node: str = "frontier", app=None, options=None,
               planner: Callable[[DiscoveryDiagnostic], list[Any]] | None = None, cancel=None,
               clock=None, produce: Callable[[str], tuple[list[Any], dict]] | None = None) -> dict[str, Any]:
    """Bounded diagnose-repair-retry loop. ``planner`` (optional, external) returns raw proposals to validate."""
    import time
    clock = clock or time.monotonic
    opts = dict(DEFAULTS, **{k: v for k, v in (options or {}).items() if k in DEFAULTS})
    if node not in NODES:
        raise ValueError("node must be frontier or invention")
    started = clock()
    snapshot = Snapshot(rows)
    vocabulary = Vocabulary(snapshot)
    produce = produce or _producer(node, rows, app)
    run_id = "bridge-" + digest([objective, snapshot.snapshot_id, node])
    found, receipt = produce(objective)
    first = diagnose(receipt, query=objective, node=node, run_id=run_id, objective=objective,
                     vocabulary=vocabulary, min_candidates=opts["min_candidates"])
    attempts = [Attempt(first.attempt_id, objective, node, "original", "user", found, receipt, first)]
    tried = {first.normalized_query_hash}
    rejected: list[dict[str, Any]] = []
    rounds, stop, best = [], None, {c.candidate_id for c in found}
    covered = set(content_terms(objective)) & set(vocabulary.frequency)
    plateau = 0
    current = first
    if first.classification == "adequate":
        stop = "adequate_candidates"
    elif not first.repairable:
        stop = "not_repairable:" + first.classification
    while stop is None:
        if len(rounds) >= opts["max_rounds"]:
            stop = "max_rounds"
            break
        if cancel is not None and cancel.cancelled:
            stop = "cancelled"
            break
        if clock() - started > opts["max_seconds"]:
            stop = "deadline"
            break
        deterministic = list(deterministic_repairs(current, objective, vocabulary))
        external: list[Any] = []
        external_error = None
        if planner is not None:
            try:
                external = list(planner(current))
            except Exception as exc:  # provider failure never erases results
                external_error = type(exc).__name__
        # Interleave, so a valid external repair gets a slot in this round; every item is still CPU-validated.
        raw: list[Any] = []
        for index in range(max(len(deterministic), len(external))):
            raw.extend(source[index] for source in (deterministic, external) if index < len(source))
        accepted = []
        for item in raw:
            proposal, reason = validate_proposal(item, diag=current, objective=objective, vocabulary=vocabulary,
                                                 tried=tried)
            if proposal is None:
                rejected.append(dict(round=len(rounds) + 1, reason=reason,
                                     source=getattr(item, "source", "external"),
                                     query_hash=normalized_hash(str(getattr(item, "query_text", None)
                                                                    or (item.get("query_text") if isinstance(item, Mapping) else "")))))
                continue
            tried.add(normalized_hash(proposal.query_text))
            accepted.append(proposal)
            if len(accepted) >= opts["queries_per_round"]:
                break
        if not accepted:
            stop = "no_valid_repair"
            rounds.append(dict(round=len(rounds) + 1, accepted=[], external_error=external_error))
            break
        with futures.ThreadPoolExecutor(max_workers=max(1, int(opts["concurrency"])), thread_name_prefix="bridge") as pool:
            outcomes = list(pool.map(lambda p: (p, *produce(p.query_text)), accepted))
        new_ids, new_terms, diagnostics = set(), set(), []
        distinct, _kinds = _objective(objective)
        off_objective = 0
        for proposal, cands, rec in outcomes:
            # A repaired query serves the objective only through candidates that still name it, or name the
            # variant a synonym or abstraction repair put in place of a term the sources lack.
            allowed = set(distinct)
            if proposal.repair_strategy in ("synonym_expansion", "abstraction_shift"):
                allowed |= set(content_terms(proposal.query_text)) - _kinds
            kept = [c for c in cands if names_objective(c, allowed)]
            off_objective += len(cands) - len(kept)
            cands = kept
            diag = diagnose(rec, query=proposal.query_text, node=node, run_id=run_id, objective=objective,
                            vocabulary=vocabulary, previous=[a.attempt_id for a in attempts],
                            min_candidates=opts["min_candidates"])
            attempts.append(Attempt(diag.attempt_id, proposal.query_text, node, proposal.repair_strategy,
                                    proposal.source, cands, rec, diag))
            ids = {c.candidate_id for c in cands} - best
            new_ids |= ids
            best |= ids
            new_terms |= set(content_terms(proposal.query_text)) - covered
            diagnostics.append(diag)
        covered |= new_terms
        rounds.append(dict(round=len(rounds) + 1, accepted=[p.public() for p in accepted],
                           new_distinct_candidates=len(new_ids), newly_covered_terms=sorted(new_terms),
                           off_objective_dropped=off_objective, external_error=external_error))
        if len(best) >= opts["min_candidates"]:
            stop = "adequate_candidates"
            break
        plateau = plateau + 1 if not new_ids else 0
        if plateau >= opts["plateau"]:
            stop = "no_improvement"
            break
        repairable = [d for d in diagnostics if d.repairable]
        if not repairable:
            stop = "not_repairable:" + diagnostics[-1].classification
            break
        current = repairable[0]
    candidates, seen = [], set()
    for attempt in attempts:
        for c in attempt.candidates:
            if c.candidate_id not in seen:
                seen.add(c.candidate_id)
                candidates.append(dict(c.public(), query_lineage=dict(attempt_id=attempt.attempt_id,
                                                                      query=attempt.query, strategy=attempt.strategy,
                                                                      source=attempt.source)))
    source_request = None
    if first.classification == "missing_coverage" or (stop or "").endswith("missing_coverage"):
        source_request = dict(kind="add_sources", terms=first.missing_terms or list(first.topic_coverage),
                              instruction="Add sources that discuss these terms; the bridge does not invent premises.")
    return dict(schema="discovery-bridge-v1", run_id=run_id, objective=objective, objective_preserved=True,
                node=node, snapshot_id=snapshot.snapshot_id, original=first.public(),
                attempts=[dict(attempt_id=a.attempt_id, query=a.query, strategy=a.strategy, source=a.source,
                               returned=len(a.candidates), classification=a.diagnostic.classification)
                          for a in attempts],
                rounds=rounds, rejected_proposals=rejected, candidates=candidates,
                recovered=len(candidates) > len(found), original_candidates=len(found),
                stop_reason=stop, source_request=source_request, claim_status="UNVERIFIED_HYPOTHESIS",
                promotion="blocked", elapsed_seconds=round(clock() - started, 3))
