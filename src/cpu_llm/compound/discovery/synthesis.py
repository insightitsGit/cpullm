"""Discovery Synthesis: bounded evolution of hypotheses over one snapshot (Design 03).

Run shape (section 4): freeze snapshot -> Frontier and Invention run independently
-> normalize and cluster -> isolated hypothesis graph -> generations of
recombination, alternative mechanisms and competing explanations (plus optional,
validated external proposals) -> hard gates -> optional Deepen checks -> corpus
novelty -> scored, diversity-preserving selection -> stop on budget,
cancellation, empty population or plateau.

Guarantees: every output is ``UNVERIFIED_HYPOTHESIS`` with ``promotion: blocked``;
parents are never cited as factual evidence (only source spans are premises);
missing evidence is never treated as contradiction; unknown score dimensions stay
unknown (``None``) and are excluded from the weighted score, with coverage
reported; strict mode refuses the run.
"""

from __future__ import annotations

import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import combinations
from typing import Any, Callable, Iterable, Mapping, Sequence

from cpu_llm.compound.claims import ClaimVerifier, Snapshot, content_terms
from cpu_llm.compound.discovery.candidates import (Candidate, Premise, compose_predicate, frontier_candidates,
                                                   invention_candidates, key, same_term, sign)
from cpu_llm.compound.schemas import EpistemicStatus, EvidenceRef, Provenance, digest

SYNTHESIS_SCHEMA = "discovery-synthesis-v1"
WEIGHTS = dict(evidence=0.25, coherence=0.20, novelty=0.20, specificity=0.15, falsifiability=0.15, diversity=0.05)
DEFAULTS = dict(max_generations=3, population=30, max_new=60, max_seconds=120.0, per_mechanism=3, deepen_top=3,
                plateau=2, external_calls=6, min_improvement=0.01, reasoning_top=5)
CEILINGS = dict(max_generations=6, population=60, max_new=120, max_seconds=600.0, per_mechanism=10, deepen_top=10,
                plateau=4, external_calls=12, reasoning_top=20)


def validate_options(option: Any) -> dict[str, Any]:
    if option in (None, True):
        option = {}
    if not isinstance(option, Mapping):
        raise ValueError("discovery synthesis options must be an object")
    unknown = set(option) - set(DEFAULTS) - {"topic", "external", "producers"}
    if unknown:
        raise ValueError("unknown discovery synthesis option: " + ", ".join(sorted(unknown)))
    out = dict(DEFAULTS)
    for name, top in CEILINGS.items():
        if name in option:
            value = option[name]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
                raise ValueError(f"{name} must be a non-negative number")
            out[name] = min(value, top)
    out["external"] = bool(option.get("external", False))
    producers = option.get("producers", ["frontier", "invention"])
    if not isinstance(producers, list) or not set(producers) <= {"frontier", "invention"} or not producers:
        raise ValueError("producers must name frontier and/or invention")
    out["producers"] = list(producers)
    if "topic" in option:
        out["topic"] = str(option["topic"])[:240]
    return out


# -- relation index over the snapshot ---------------------------------------------------------------
@dataclass
class RelationIndex:
    """Source edges by term key, from the same relation extractor Frontier uses."""

    edges: list[Any]
    out: dict[str, list[Any]] = field(default_factory=lambda: defaultdict(list))
    into: dict[str, list[Any]] = field(default_factory=lambda: defaultdict(list))
    graph: Any = None

    @staticmethod
    def build(rows: list[dict]) -> "RelationIndex":
        from cpu_llm.cycle_exploration import Budget
        from cpu_llm.frontier import FrontierLimits, build_graph
        budget = Budget(FrontierLimits())
        budget.counters = dict(rounds=0, candidates=0, edges=0, bytes=0)
        graph = build_graph(rows, budget)
        index = RelationIndex(edges=sorted(graph.edges.values(), key=lambda e: e.id), graph=graph)
        for edge in index.edges:
            index.out[edge.subject_key].append(edge)
            index.into[edge.object_key].append(edge)
        return index

    def premise(self, edge) -> Premise:
        proof = edge.proofs[0]
        return Premise(subject=edge.subject, predicate=edge.kind, object=edge.object,
                       evidence=EvidenceRef.from_citation(proof))

    def opposing(self, subject: str, predicate: str, obj: str) -> list[Any]:
        """Source edges between the same endpoints with the opposite known sign."""
        s = sign(predicate)
        if s == 0:
            return []
        return [e for e in self.out.get(key(subject), []) if e.object_key == key(obj) and sign(e.kind) == -s]


# -- operators --------------------------------------------------------------------------------------
def _sentence(subjects: Sequence[str], predicate: str, obj: str, via: Sequence[str]) -> str:
    words = predicate.split("_")
    last = words[-1]
    if last.endswith(("sses", "shes", "ches", "xes")):
        words[-1] = last[:-2]
    elif last.endswith("s") and not last.endswith("ss"):
        words[-1] = last[:-1]
    verb = " ".join(words)
    return (f"{' and '.join(subjects)} may {verb} {obj}" + (f" through {', '.join(via)}" if via else "") + ".")


def recombine(left: Candidate, right: Candidate, generation: int) -> Candidate | None:
    """Chain composition: left concludes ...->X, right starts at X. Adds an explicit new conclusion."""
    if left.candidate_id == right.candidate_id or left.pattern == "design" or right.pattern == "design":
        return None
    bridge = next((s for s in right.subjects if same_term(left.object, s)), None)
    if bridge is None or len(right.subjects) != 1:
        return None
    via = tuple(dict.fromkeys((*left.via, left.object, *right.via)))
    if any(same_term(right.object, s) for s in left.subjects) or any(same_term(v, right.object) for v in left.subjects):
        return None
    predicate = compose_predicate([left.predicate, right.predicate])
    exact = key(left.object) == key(bridge)
    return Candidate(subjects=left.subjects, predicate=predicate, object=right.object, via=via, pattern="chain",
                     text=_sentence(left.subjects, predicate, right.object, via), producer="cpu_synthesis",
                     operator="recombination", premises=tuple(dict.fromkeys((*left.premises, *right.premises))),
                     parent_ids=(left.candidate_id, right.candidate_id), inherited=(left.text, right.text),
                     added=f"New end-to-end conclusion from {' and '.join(left.subjects)} to {right.object} across "
                           f"{left.object}" + ("" if exact else " (head-noun bridge, unresolved)"),
                     assumptions=(f"Assumes {left.object} and {bridge} name the same quantity.",
                                  "Assumes both parent mechanisms operate in the same setting."),
                     predictions=(f"Changing {' and '.join(left.subjects)} shifts {right.object} in the "
                                  f"{'same' if predicate == 'increases' else 'opposite' if predicate == 'decreases' else 'some'} direction.",),
                     falsification=f"Vary {' and '.join(left.subjects)} with {', '.join(via)} measured; the hypothesis "
                                   f"fails if {right.object} does not respond, or responds while {left.object} is unchanged.",
                     generation=generation, mechanism=left.object)


def alternatives(candidate: Candidate, index: RelationIndex, generation: int, limit: int = 3) -> list[Candidate]:
    """Alternative mechanisms: other source-backed mediators between the same endpoints."""
    if candidate.pattern not in ("chain", "direct") or len(candidate.subjects) != 1:
        return []
    start, end = key(candidate.subjects[0]), key(candidate.object)
    current = {key(v) for v in candidate.via}
    found = []
    for first in index.out.get(start, []):
        mediator = first.object_key
        if mediator in current or mediator in (start, end):
            continue
        for second in index.out.get(mediator, []):
            if second.object_key != end:
                continue
            predicate = compose_predicate([first.kind, second.kind])
            found.append(Candidate(
                subjects=candidate.subjects, predicate=predicate, object=candidate.object, via=(first.object,),
                pattern="chain", text=_sentence(candidate.subjects, predicate, candidate.object, (first.object,)),
                producer="cpu_synthesis", operator="alternative_mechanism",
                premises=(index.premise(first), index.premise(second)), parent_ids=(candidate.candidate_id,),
                inherited=(candidate.text,), added=f"Alternative mediator {first.object}",
                assumptions=("Assumes the two cited relations hold in the same setting.",),
                predictions=(f"Blocking {first.object} removes part of the effect of {candidate.subjects[0]} on "
                             f"{candidate.object}.",),
                falsification=f"Hold {first.object} fixed; the alternative fails if the effect on {candidate.object} "
                              f"is unchanged.", generation=generation, mechanism=first.object))
            if len(found) >= limit:
                return found
    return found


def extend(candidate: Candidate, index: RelationIndex, generation: int, limit: int = 3) -> list[Candidate]:
    """Missing-link proposal with one source edge: forward from the outcome, or backward into a driver."""
    if candidate.pattern == "design":
        return []
    found = []
    used = {key(t) for t in candidate.terms}
    for edge in index.out.get(key(candidate.object), []):
        if edge.object_key in used or len(candidate.via) >= 2:
            continue
        via = (*candidate.via, candidate.object)
        predicate = compose_predicate([candidate.predicate, edge.kind]) if len(candidate.subjects) == 1 else (
            candidate.predicate if sign(edge.kind) >= 0 else "affects")
        pattern = "chain" if len(candidate.subjects) == 1 else candidate.pattern
        found.append(Candidate(
            subjects=candidate.subjects, predicate=predicate, object=edge.object, via=via, pattern=pattern,
            text=_sentence(candidate.subjects, predicate, edge.object, via), producer="cpu_synthesis",
            operator="downstream_extension", premises=tuple(dict.fromkeys((*candidate.premises, index.premise(edge)))),
            parent_ids=(candidate.candidate_id,), inherited=(candidate.text,),
            added=f"Downstream consequence on {edge.object} through {candidate.object}",
            assumptions=(*candidate.assumptions[:1], f"Assumes the effect on {candidate.object} is large enough to "
                                                     f"move {edge.object}."),
            predictions=(f"Settings with higher {' and '.join(candidate.subjects)} show a shifted {edge.object}.",),
            falsification=f"Hold {candidate.object} fixed; the extension fails if {edge.object} still responds, or if "
                          f"{edge.object} does not respond when {candidate.object} changes.",
            generation=generation, mechanism=candidate.object))
        if len(found) >= limit:
            break
    if len(candidate.subjects) == 1 and len(candidate.via) < 2:
        for edge in index.into.get(key(candidate.subjects[0]), [])[:limit]:
            if edge.subject_key in used:
                continue
            via = (candidate.subjects[0], *candidate.via)
            predicate = compose_predicate([edge.kind, candidate.predicate])
            found.append(Candidate(
                subjects=(edge.subject,), predicate=predicate, object=candidate.object, via=via, pattern="chain",
                text=_sentence((edge.subject,), predicate, candidate.object, via), producer="cpu_synthesis",
                operator="upstream_extension", premises=tuple(dict.fromkeys((index.premise(edge), *candidate.premises))),
                parent_ids=(candidate.candidate_id,), inherited=(candidate.text,),
                added=f"Upstream driver {edge.subject} acting through {candidate.subjects[0]}",
                assumptions=(f"Assumes {edge.subject} changes {candidate.subjects[0]} enough to matter.",),
                predictions=(f"Changing {edge.subject} shifts {candidate.object}.",),
                falsification=f"Vary {edge.subject} with {candidate.subjects[0]} held fixed; the extension fails if "
                              f"{candidate.object} still responds.",
                generation=generation, mechanism=candidate.subjects[0]))
    return found


def competing(candidate: Candidate, index: RelationIndex, generation: int, limit: int = 2) -> list[Candidate]:
    """Competing explanation: another source-backed driver of the same outcome."""
    subjects = {key(s) for s in candidate.subjects}
    found = []
    for edge in index.into.get(key(candidate.object), []):
        if edge.subject_key in subjects or any(edge.subject_key == key(v) for v in candidate.via):
            continue
        found.append(Candidate(
            subjects=(edge.subject,), predicate="affects", object=candidate.object, via=(),
            pattern="direct", polarity="positive",
            text=f"{edge.subject} may explain changes in {candidate.object} that are attributed to "
                 f"{' and '.join(candidate.subjects)}.",
            producer="cpu_synthesis", operator="competing_explanation", premises=(index.premise(edge),),
            parent_ids=(candidate.candidate_id,), inherited=(candidate.text,),
            added=f"Competing driver {edge.subject} of {candidate.object}",
            assumptions=(f"Assumes {edge.subject} varies across the settings where the parent effect was seen.",),
            predictions=(f"With {edge.subject} held fixed, the parent effect on {candidate.object} shrinks.",),
            falsification=f"Hold {edge.subject} fixed; the competing explanation fails if the parent effect is unchanged.",
            generation=generation, mechanism=edge.subject))
        if len(found) >= limit:
            break
    return found


# -- gates, novelty and scoring ---------------------------------------------------------------------
@dataclass
class Evaluation:
    candidate: Candidate
    gate: str = "passed"                # passed | rejected | quarantined
    reasons: list[str] = field(default_factory=list)
    novelty: dict[str, Any] = field(default_factory=dict)
    scores: dict[str, float | None] = field(default_factory=dict)
    score: float = 0.0
    coverage: float = 0.0
    deepen: dict[str, Any] | None = None
    reasoning: dict[str, Any] | None = None
    evaluator: str = SYNTHESIS_SCHEMA

    def public(self) -> dict[str, Any]:
        return dict(self.candidate.public(), gate=self.gate, gate_reasons=list(self.reasons), novelty=self.novelty,
                    scores=dict(self.scores), score=round(self.score, 4), score_coverage=round(self.coverage, 3),
                    score_note="Provisional weighted ranking, not a probability of truth; unknown dimensions excluded.",
                    deepen=self.deepen, reasoning=self.reasoning, evaluator=self.evaluator)


MAX_TERM_WORDS = 12


def objective_terms_of(topic: str) -> set[str]:
    """The topic's distinctive terms: kind words ("conjecture", "function") only when nothing else names it."""
    from cpu_llm.frontier import KIND_TEXT
    terms = set(content_terms(topic))
    named = terms - set(content_terms(KIND_TEXT))
    return named or terms


def gate(candidate: Candidate, *, index: RelationIndex, verifier: ClaimVerifier, seen: set[str],
         objective_terms: set[str]) -> tuple[str, list[str]]:
    reasons = []
    if not candidate.object or not all(candidate.subjects) or not candidate.text:
        return "rejected", ["malformed"]
    from cpu_llm.frontier import weak_term_reason
    if any(len(t.split()) > MAX_TERM_WORDS or ";" in t for t in (*candidate.subjects, candidate.object)):
        return "rejected", ["a term is a sentence fragment, not a term"]
    weak = next(((t, weak_term_reason(t)) for t in (*candidate.subjects, candidate.object) if weak_term_reason(t)), None)
    if weak and candidate.operator != "seed":
        return "rejected", [f"weak term {weak[0]!r} ({weak[1]})"]
    if any(same_term(s, candidate.object) for s in candidate.subjects) and candidate.pattern != "design":
        return "rejected", ["circular"]
    if candidate.semantic_key in seen:
        return "rejected", ["duplicate"]
    opposing = index.opposing(candidate.subjects[0], candidate.predicate, candidate.object) \
        if len(candidate.subjects) == 1 and not candidate.via else []
    if opposing:
        return "rejected", [f"contradicted by source {opposing[0].proofs[0]['document_id']}"]
    claim = f"{' and '.join(candidate.subjects)} {candidate.predicate.replace('_', ' ')} {candidate.object}."
    verdict = verifier.verify(claim, provenance=Provenance(origin="synthesis.gate", origin_version="1",
                                                           task_id="gate"))
    if verdict.claim.status is EpistemicStatus.CONTRADICTED and candidate.operator != "seed":
        return "rejected", ["contradicted by an aligned source sentence"]
    if verdict.claim.status is EpistemicStatus.CONFLICTING_EVIDENCE:
        reasons.append("sources conflict on the direct claim")
    terms = {t for term in candidate.terms for t in content_terms(term)}
    if objective_terms and not (terms & objective_terms):
        # Seeds too: a Frontier that drifted off the topic must not set the population (they are kept, quarantined).
        return "quarantined", ["outside the objective's terms"]
    if "unresolved" in candidate.added:
        return "quarantined", ["unresolved head-noun bridge"]
    return ("quarantined" if reasons else "passed"), reasons


def corpus_novelty(candidate: Candidate, snapshot: Snapshot) -> dict[str, Any]:
    """Level 1: is the explicit claim absent from the inspected corpus? Lexical co-mention is the proxy."""
    subj = [set(content_terms(s)) for s in candidate.subjects]
    obj = set(content_terms(candidate.object))
    for doc, _s, _e, sentence, _h in snapshot.sentences():
        terms = set(content_terms(sentence))
        if obj and obj <= terms and any(s and s <= terms for s in subj):
            return dict(corpus="endpoints_co_mentioned", value=0.3, document_id=doc,
                        scope="inspected corpus; lexical co-mention, may be stated in other words")
    return dict(corpus="absent_explicit_claim", value=1.0,
                scope="inspected corpus; lexical check; paraphrases are not detected")


def _link_coverage(candidate: Candidate) -> float | None:
    if candidate.pattern == "design":
        return 1.0 if len(candidate.premises) >= 2 else 0.5 if candidate.premises else 0.0
    path = (*candidate.via, candidate.object)
    links = [(s, path[0]) for s in candidate.subjects] + list(zip(path, path[1:]))
    if not links:
        return None
    covered = sum(1 for a, b in links if any(same_term(p.subject, a) and same_term(p.object, b)
                                              for p in candidate.premises))
    return covered / len(links)


def score(evaluation: Evaluation, cluster_sizes: Counter) -> None:
    c = evaluation.candidate
    from cpu_llm.frontier import usable_term
    dims: dict[str, float | None] = dict(
        evidence=_link_coverage(c),
        coherence=None if evaluation.gate == "quarantined" else (1.0 if sign(c.predicate) else 0.6),
        novelty=evaluation.novelty.get("value"),
        specificity=sum(1 for t in c.terms if usable_term(t) and len(t.split()) >= 2) / max(1, len(c.terms)),
        falsifiability=1.0 if c.falsification and c.predictions else 0.7 if c.falsification else 0.3,
        diversity=1.0 / max(1, cluster_sizes[c.mechanism_key]))
    deepen = evaluation.deepen or {}
    if deepen.get("lead_status") in ("contested_tension", "needs_semantic_resolution"):
        dims["coherence"] = 0.3 if dims["coherence"] is not None else None
    elif deepen.get("lead_status") == "coverage_gap":
        dims["evidence"] = min(dims["evidence"] or 0.0, 0.3)
    known = {k: v for k, v in dims.items() if v is not None}
    weight = sum(WEIGHTS[k] for k in known)
    evaluation.scores = {k: (None if v is None else round(v, 4)) for k, v in dims.items()}
    evaluation.coverage = weight
    evaluation.score = sum(WEIGHTS[k] * v for k, v in known.items()) / weight if weight else 0.0


def select(evaluations: Sequence[Evaluation], *, population: int, per_mechanism: int) -> list[Evaluation]:
    """Rank by score with a per-mechanism cap first (diversity), then fill with the rest."""
    ranked = sorted(evaluations, key=lambda e: (-e.score, e.candidate.candidate_id))
    per, first, rest = Counter(), [], []
    for e in ranked:
        if per[e.candidate.mechanism_key] < per_mechanism:
            first.append(e)
            per[e.candidate.mechanism_key] += 1
        else:
            rest.append(e)
    return (first + rest)[: int(population)]


def default_deepen(rows: list[dict], index: RelationIndex) -> Callable[[Candidate], dict[str, Any] | None]:
    def run(candidate: Candidate) -> dict[str, Any] | None:
        from cpu_llm.deepen import run_deepen
        if candidate.pattern == "chain" and len(candidate.subjects) == 1 and 1 <= len(candidate.via) <= 2:
            hypothesis = dict(pattern="chain", anchors=[candidate.subjects[0], candidate.object],
                              via=list(candidate.via), relation=candidate.predicate if sign(candidate.predicate) else "affects",
                              text=candidate.text)
        elif candidate.pattern in ("convergent", "divergent") and len(candidate.subjects) == 2:
            hypothesis = dict(pattern=candidate.pattern, anchors=[*candidate.subjects, candidate.object], via=[],
                              relation=candidate.predicate, text=candidate.text)
        else:
            return None
        try:
            receipt = run_deepen(hypothesis, rows, graph=index.graph)
        except (ValueError, KeyError, TypeError):
            return dict(lead_status="unknown", reason="Deepen could not read this hypothesis form")
        return dict(lead_status=receipt.get("lead_status"), verdict=receipt.get("verdict"),
                    research_actions=[a.get("id") for a in receipt.get("research_actions") or []][:4],
                    incomplete=receipt.get("incomplete"))
    return run


# -- coordinator ------------------------------------------------------------------------------------
def run_synthesis(topic: str, rows: list[dict], *, options: Mapping[str, Any] | None = None, app=None,
                  seeds: Sequence[Candidate] | None = None, external: Callable[..., list[Candidate]] | None = None,
                  deepen: Callable[[Candidate], dict | None] | None = None, cancel=None,
                  clock: Callable[[], float] = time.monotonic, run_id: str | None = None) -> dict[str, Any]:
    """Pure coordinator over an authorized snapshot (rows). ``external`` is an optional proposal callback."""
    opts = validate_options(options or {})
    started = clock()
    snapshot = Snapshot(rows)
    run_id = run_id or "syn-" + digest([topic, snapshot.snapshot_id, opts])
    verifier = ClaimVerifier(snapshot)
    index = RelationIndex.build(rows)
    deepen = deepen if deepen is not None else default_deepen(rows, index)
    objective_terms = objective_terms_of(topic)
    producers: dict[str, dict[str, Any]] = {}
    pool: list[Candidate] = list(seeds or [])
    if seeds is None:
        if "frontier" in opts["producers"]:
            found, receipt = frontier_candidates(topic, rows)
            producers["frontier"] = receipt
            pool.extend(found)
        if "invention" in opts["producers"]:
            found, receipt = invention_candidates(app, topic, rows)
            producers["invention"] = receipt
            pool.extend(found)
    seen: set[str] = set()
    archive: dict[str, Evaluation] = {}
    rejected: list[dict[str, Any]] = []
    quarantined: list[Evaluation] = []
    generations: list[dict[str, Any]] = []
    contributions = Counter()
    stop_reason, best_history = None, []

    def evaluate(batch: Iterable[Candidate], generation: int) -> list[Evaluation]:
        out = []
        for candidate in batch:
            verdict, reasons = gate(candidate, index=index, verifier=verifier, seen=seen,
                                    objective_terms=objective_terms)
            if verdict == "rejected":
                rejected.append(dict(candidate_id=candidate.candidate_id, operator=candidate.operator,
                                     producer=candidate.producer, generation=generation, reasons=reasons))
                continue
            seen.add(candidate.semantic_key)
            ev = Evaluation(candidate, gate=verdict, reasons=reasons, novelty=corpus_novelty(candidate, snapshot))
            ev.novelty.update(run="distinct_from_prior_candidates", external="not_assessed")
            if verdict == "quarantined":
                quarantined.append(ev)
            out.append(ev)
        return out

    current = evaluate(pool, 0)
    for ev in current:
        archive[ev.candidate.candidate_id] = ev
    population = []
    exhausted = False
    for generation in range(0, int(opts["max_generations"]) + 1):
        eligible = [e for e in archive.values() if e.gate == "passed"]
        sizes = Counter(e.candidate.mechanism_key for e in eligible)
        for e in archive.values():
            score(e, sizes)
        population = select(eligible, population=opts["population"], per_mechanism=opts["per_mechanism"])
        best = population[0].score if population else 0.0
        diversity = len({e.candidate.mechanism_key for e in population})
        generations.append(dict(generation=generation, population=len(population), archive=len(archive),
                                best_score=round(best, 4), mechanisms=diversity,
                                new=sum(1 for e in archive.values() if e.candidate.generation == generation)))
        best_history.append((best, diversity))
        if not population:
            stop_reason = "empty_population"
            break
        if exhausted:
            stop_reason = "converged"
            break
        if generation >= int(opts["max_generations"]):
            stop_reason = "max_generations"
            break
        if cancel is not None and cancel.cancelled:
            stop_reason = "cancelled"
            break
        if clock() - started > opts["max_seconds"]:
            stop_reason = "deadline"
            break
        window = int(opts["plateau"])
        if len(best_history) > window:
            ref_best, ref_div = best_history[-window - 1]
            if all(b <= ref_best + opts["min_improvement"] and d <= ref_div for b, d in best_history[-window:]):
                stop_reason = "plateau"
                break
        nxt = generation + 1
        parents = [e.candidate for e in population]
        proposals: list[Candidate] = []
        for left, right in combinations(parents, 2):
            for a, b in ((left, right), (right, left)):
                child = recombine(a, b, nxt)
                if child is not None:
                    proposals.append(child)
        for parent in parents:
            proposals.extend(alternatives(parent, index, nxt))
            proposals.extend(competing(parent, index, nxt))
            proposals.extend(extend(parent, index, nxt))
        if external is not None:
            try:
                proposals.extend(external(parents, nxt))
            except Exception as exc:  # external failure keeps CPU synthesis
                generations[-1]["external_error"] = type(exc).__name__
        proposals = proposals[: int(opts["max_new"])]
        added = evaluate(proposals, nxt)
        for ev in added:
            archive.setdefault(ev.candidate.candidate_id, ev)
            contributions[ev.candidate.operator] += 1
        if not added:
            generations[-1]["exhausted"] = exhausted = True
    # Deepen the leading survivors (reserve time for verification: skip when past the deadline).
    checked = 0
    for ev in population[: int(opts["deepen_top"])]:
        if clock() - started > opts["max_seconds"] or (cancel is not None and cancel.cancelled):
            break
        ev.deepen = deepen(ev.candidate)
        checked += 1
    sizes = Counter(e.candidate.mechanism_key for e in population)
    for ev in population:
        score(ev, sizes)
    population = sorted(population, key=lambda e: (-e.score, e.candidate.candidate_id))
    # Advisory: run the eighteen conceptual-reasoning nodes over the leading survivors. This reads the chain with
    # every applicable mode; it never changes the score, gate, or novelty above, and writes nothing.
    reasoned = 0
    reasoning_top = int(opts.get("reasoning_top", 0))
    if reasoning_top:
        from cpu_llm.compound.discovery.reasoning_panel import reasoning_panel
        encode = None
        pipeline = getattr(getattr(app, "index", None), "pipeline", None)
        if pipeline is not None:
            from cpu_llm.reasoning_recovery import dense_encoder
            encode = dense_encoder(pipeline)
        peers = [e.candidate for e in population]
        for ev in population[:reasoning_top]:
            if cancel is not None and cancel.cancelled:
                break
            c = ev.candidate
            opposing = index.opposing(c.subjects[0], c.predicate, c.object) if len(c.subjects) == 1 and not c.via else []
            ev.reasoning = reasoning_panel(c, index, encode=encode, peers=peers, opposing=opposing)
            reasoned += 1
    by_producer = Counter(e.candidate.producer for e in population)
    seed_ids = {c.candidate_id for c in pool}
    new_ids = [e.candidate.candidate_id for e in population if e.candidate.candidate_id not in seed_ids]
    status = "hypotheses" if population else "insufficient_evidence"
    result = dict(schema=SYNTHESIS_SCHEMA, run_id=run_id, snapshot_id=snapshot.snapshot_id, topic=topic,
                  status=status, claim_status="UNVERIFIED_HYPOTHESIS", promotion="blocked", index_write=False,
                  hypotheses=[e.public() for e in population], generations=generations,
                  producers=producers, producer_contributions=dict(sorted(by_producer.items())),
                  diagnostics=dict(source_rows=len(rows), seed_candidates=len(pool),
                                   surviving_candidates=len(population), reasoning_requested=reasoning_top,
                                   reasoning_completed=reasoned),
                  operator_contributions=dict(sorted(contributions.items())),
                  synthesized_in_final=len(new_ids), rejected=len(rejected),
                  rejected_reasons=dict(Counter(r for item in rejected for r in item["reasons"]).most_common()),
                  quarantined=[dict(candidate_id=e.candidate.candidate_id, reasons=e.reasons, text=e.candidate.text)
                               for e in quarantined][:20],
                  deepened=checked, reasoned=reasoned, weights=WEIGHTS, options={k: v for k, v in opts.items()},
                  novelty_scope="inspected corpus only (lexical); not worldwide novelty; external prior art not assessed",
                  stop_reason=stop_reason, incomplete=stop_reason in ("deadline", "cancelled"),
                  elapsed_seconds=round(clock() - started, 3))
    remaining = opts["max_seconds"] - (clock() - started)
    if remaining > 0 and not (cancel is not None and cancel.cancelled):
        from cpu_llm.conceptual_frontier import snapshot_advisory
        pipeline = getattr(getattr(app, "index", None), "pipeline", None)
        result["conceptual_frontier"] = snapshot_advisory(topic, rows, pipeline, max_seconds=min(3, remaining))
        result["elapsed_seconds"] = round(clock() - started, 3)
    result["report"] = report(result)
    return result


def report(result: Mapping[str, Any], limit: int = 10) -> str:
    lines = [f"Discovery synthesis on '{result['topic']}': {len(result['hypotheses'])} UNVERIFIED_HYPOTHESIS "
             f"leads after {len(result['generations']) - 1} generation(s); stop reason: {result['stop_reason']}.",
             "None is established; each needs the listed test. Novelty is checked only against the inspected sources."]
    for rank, h in enumerate(result["hypotheses"][:limit], 1):
        cites = ", ".join(dict.fromkeys(p["evidence"]["document_id"] for p in h["premises"])) or "no direct source"
        lines.append(f"{rank}. [UNVERIFIED_HYPOTHESIS] {h['text']} ({h['operator']}, {h['producer']}; score "
                     f"{h['score']:.2f}, coverage {h['score_coverage']:.2f})")
        lines.append(f"   Established premises: {cites}.")
        if h["added"]:
            lines.append(f"   Speculative step: {h['added']}.")
        if h["falsification_test"]:
            lines.append(f"   Disproof test: {h['falsification_test']}")
        if h.get("deepen"):
            lines.append(f"   Deepen: {h['deepen'].get('lead_status')}.")
        if h.get("reasoning"):
            r = h["reasoning"]
            lines.append(f"   Reasoning nodes: consensus {r.get('consensus')} across {r.get('applied')} applicable "
                         f"modes ({r.get('not_applicable')} n/a); advisory, not a probability.")
    return "\n".join(lines)
