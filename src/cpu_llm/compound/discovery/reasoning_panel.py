"""Advisory reasoning-node panel over one Discovery Synthesis hypothesis.

A synthesis hypothesis is a relation chain: ``subjects -> via... -> object``, each link backed (or not) by a
source premise. This panel runs the eighteen conceptual-reasoning nodes against that chain and returns, for each,
either a graded reading or an honest ``not_applicable`` with the reason. It is advisory on the same terms as the
nodes themselves: it writes nothing, promotes nothing, never changes the deterministic synthesis score, and every
reading is ``UNVERIFIED_HYPOTHESIS``.

Design choices, kept honest:

* A node runs only where a *faithful* mapping to a relation chain exists; forcing a geometric or temporal node
  onto a chain with no such structure would manufacture a meaningless number, so those report ``not_applicable``.
* ``consensus`` is the mean of the applied graded readings. It is a display aid — a rough "how much do the modes
  that apply support this chain" — explicitly **not** a probability of truth, and it does not feed the score.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from cpu_llm.compound.discovery.candidates import Candidate, key, same_term, sign
from cpu_llm.reasoning import get

PANEL_SCHEMA = "synthesis-reasoning-panel-v1"
# nodes with no faithful mapping onto a single snapshot relation chain
_INAPPLICABLE = {
    "temporal": "no temporal intervals or trace in a relation chain",
    "spatial": "no spatial regions in a relation chain",
}


def reason_about(subject, relation, object, *, via=(), premises=(), rows=None, encode=None, peers=(),
                 combine="aggregate", contested=False):
    """Unified entry: reason about one claim with every applicable node, auto-building payloads.

    ``subject``/``relation``/``object`` (and optional ``via`` mediators) name the claim. ``premises`` are source
    citations (dicts with document_id, quote, subject, relation, object, start, end) that back its links; ``rows``
    are authorized snapshot rows used to find competing/opposing evidence. The caller picks no nodes and builds no
    per-node payload — the router selects the faithful modes, runs them, and returns the grouped, conflict-aware
    summary. Advisory: nothing is written or promoted.
    """
    from cpu_llm.compound.discovery.candidates import _premises as build_premises
    from cpu_llm.compound.discovery.synthesis import RelationIndex

    subjects = tuple(subject) if isinstance(subject, (list, tuple)) else (subject,)
    cand = Candidate(subjects=subjects, predicate=str(relation or "affects"), object=str(object),
                     via=tuple(via), pattern="chain" if len(subjects) == 1 else "convergent",
                     text=f"{' and '.join(subjects)} {relation} {object}", producer="reason_about",
                     premises=build_premises(premises or ()))
    index = RelationIndex.build(list(rows or []))
    opposing = index.opposing(cand.subjects[0], cand.predicate, cand.object) \
        if len(cand.subjects) == 1 and not cand.via else []
    result = reasoning_panel(cand, index, encode=encode, peers=peers, opposing=opposing)
    if combine == "dynamic":
        # opt-in: add a gated, conflict-free verdict alongside the flat aggregate (which is left untouched
        # for backward compatibility). Chain is "present" when some link had supporting evidence.
        from cpu_llm.reasoning.dynamic import combine_dynamic, readings_to_values
        node_values = readings_to_values(result.get("nodes", []))
        chain_present = (result.get("coverage") or 0.0) > 0.0
        result = dict(result)
        result["dynamic"] = combine_dynamic(node_values, chain_present=chain_present, contested=contested)
    return result


def _chain(candidate: Candidate):
    """Return the ordered links of the chain and, per link, a source strength (0 if unsupported)."""
    path = (*candidate.via, candidate.object)
    links = [(s, path[0]) for s in candidate.subjects] + list(zip(path, path[1:]))
    strengths, covered, docs = [], 0, set()
    for a, b in links:
        premise = next((p for p in candidate.premises if same_term(p.subject, a) and same_term(p.object, b)), None)
        if premise is None:
            strengths.append(0.0)
            continue
        covered += 1
        docs.add(premise.evidence.document_id)
        strengths.append(1.0 if sign(premise.predicate) else 0.6)
    coverage = covered / len(links) if links else 0.0
    return links, strengths, coverage, docs


def _reading(node: str, value, label: str, note: str = "", **detail) -> dict[str, Any]:
    out = dict(node=node, status="applied", value=None if value is None else round(float(value), 4), label=label)
    if note:
        out["note"] = note
    if detail:
        out["detail"] = detail
    return out


def _na(node: str, reason: str) -> dict[str, Any]:
    return dict(node=node, status="not_applicable", value=None, reason=reason)


def reasoning_panel(candidate: Candidate, index, *, encode=None, peers: Sequence[Candidate] = (),
                    opposing: Sequence[Any] = ()) -> dict[str, Any]:
    """Run the eighteen nodes against one hypothesis chain. Advisory; never raises on a single node."""
    from cpu_llm.semantic_foundation import foundation_mode
    if foundation_mode() in {"query","both"}:
        # Discovery's RelationIndex is built from authorized source rows.
        # Re-extract its exact cited spans, never treat a candidate or generic
        # edge as a deductive implication, probability or structural equation.
        from cpu_llm.foundation_store import bundled_foundation
        from cpu_llm.foundation_reasoning import packet_for_rows, evaluate_claim
        from cpu_llm.reasoning.aggregate import aggregate
        rows=[]
        seen=set()
        relevant={key(s) for s in (*candidate.subjects,*candidate.via,candidate.object)}
        for term in sorted(relevant):
            for edge in [*index.out.get(term,()),*index.into.get(term,())]:
                premise=index.premise(edge)
                ev=premise.evidence
                ident=(ev.document_id,ev.quote)
                if ev.source_class=="source_statement" and ev.quote and ident not in seen:
                    seen.add(ident)
                    rows.append(dict(document_id=ev.document_id,chunk_text=ev.quote))
                if len(rows)>=24:
                    break
            if len(rows)>=24:
                break
        packet=packet_for_rows(rows,bundled_foundation(),candidate.text)
        result=evaluate_claim(candidate.subjects,candidate.predicate,candidate.object,packet,encode=encode)
        summary=aggregate(result["nodes"])
        return dict(result,**summary,chain_strength=result["coverage"])
    links, strengths, coverage, docs = _chain(candidate)
    chain_strength = 1.0
    for s in strengths:
        chain_strength *= s
    subj_k = key(candidate.subjects[0]) if candidate.subjects else ""
    obj_k = key(candidate.object)
    single = len(candidate.subjects) == 1
    readings: dict[str, dict[str, Any]] = {}

    def run(node, fn):
        try:
            readings[node] = fn()
        except Exception as exc:  # advisory: one node must never break the panel
            readings[node] = dict(node=node, status="error", value=None, reason=type(exc).__name__)

    # --- logic / uncertainty nodes: faithful on any chain ---
    run("fuzzy", lambda: _reading("fuzzy", get("fuzzy").decide(degrees=strengths or [0.0]).value,
                                  "chain membership (fuzzy-AND)"))
    run("compositional", lambda: _reading(
        "compositional", get("compositional").decide(parts=strengths or [0.0], operator="chain").value,
        "composed chain truth"))
    run("possibilistic", lambda: _reading(
        "possibilistic", get("possibilistic").decide(
            distribution={"holds": chain_strength, "fails": 1.0 - chain_strength}, event=["holds"]).value,
        "necessity the chain holds"))
    run("probabilistic", lambda: _reading(
        "probabilistic", get("probabilistic").decide(
            prior=0.5, likelihood_if_true=max(coverage, 1e-6), likelihood_if_false=max(1.0 - coverage, 1e-6)).value,
        "posterior from link coverage"))
    run("inductive", lambda: _reading(
        "inductive", get("inductive").decide(supporting=len(docs), total=len(docs) + 1).value,
        "support from distinct sources", sources=len(docs)))
    run("evidential", lambda: _reading(
        "evidential", get("evidential").decide(
            masses=[{("holds",): s, ("holds", "fails"): 1.0 - s} for s in strengths if s > 0] or
                   [{("holds",): 0.0, ("holds", "fails"): 1.0}], query=["holds"]).value,
        "Dempster-Shafer belief over links"))
    run("causal", lambda: _reading(
        "causal", get("causal").decide(
            edges=[(key(a), key(b), s) for (a, b), s in zip(links, strengths) if s > 0] or [(subj_k, obj_k, 0.0)],
            cause=subj_k, effect=obj_k).value, "strongest directed-path strength"))

    # deductive: can the conclusion be chained from the premises by modus ponens?
    run("deductive", lambda: _reading(
        "deductive", get("deductive").decide(
            facts=[key(s) for s in candidate.subjects],
            rules=[([key(p.subject)], key(p.object)) for p in candidate.premises],
            goal=obj_k).value, "modus-ponens derivability of the conclusion"))

    # abductive: this chain against other source-backed drivers of the same outcome
    def _abductive():
        drivers = [e.subject for e in index.into.get(obj_k, [])
                   if e.subject_key != subj_k and not any(e.subject_key == key(s) for s in candidate.subjects)]
        drivers = list(dict.fromkeys(drivers))[:5]
        hyps = [dict(name="this", prior=0.5, coverage=max(coverage, 1e-6))]
        hyps += [dict(name=f"alt:{d}", prior=0.5, coverage=1.0 / (len(drivers) + 1)) for d in drivers]
        r = get("abductive").decide(hypotheses=hyps)
        return _reading("abductive", r.value, "share vs competing drivers", competing=len(drivers))
    run("abductive", _abductive)

    # argumentation: competing/opposing edges attack the hypothesis
    def _argue():
        attackers = [f"opp{i}" for i, _ in enumerate(opposing)]
        r = get("argumentation").decide(arguments=["H", *attackers],
                                        attacks=[(a, "H") for a in attackers], query="H")
        return _reading("argumentation", 1.0 if r.detail.get("query_accepted") else 0.0,
                        "accepted in grounded extension", attackers=len(attackers))
    run("argumentation", _argue)

    # nonmonotonic: the chain holds by default unless a source contradicts its direct claim
    def _nonmono():
        defeated = bool(opposing)
        facts = [subj_k] + (["__defeater__"] if defeated else [])
        r = get("nonmonotonic").decide(prerequisite=subj_k, conclusion=obj_k, facts=facts,
                                       defeaters=["__defeater__"])
        return _reading("nonmonotonic", r.value, "holds unless a source defeater is known", defeated=defeated)
    run("nonmonotonic", _nonmono)

    # modal: source documents are the possible worlds; necessity = fraction supporting the full chain
    def _modal():
        worlds = {d: True for d in docs}
        worlds["__unsupported__"] = coverage >= 1.0  # a world with no supporting span
        r = get("modal").decide(worlds_truth=worlds)
        return _reading("modal", r.value, "necessity across source worlds", worlds=len(worlds))
    run("modal", _modal)

    # counterfactual: twin-network response of the outcome to intervening on the single driver
    def _counterfactual():
        if not single:
            return _na("counterfactual", "needs a single driver to intervene on")
        r = get("counterfactual").decide(structural={obj_k: [(subj_k, chain_strength)]},
                                         exogenous={subj_k: 1.0, obj_k: 0.0}, intervention={subj_k: 2.0},
                                         outcome=obj_k)
        return _reading("counterfactual", r.value, "normalised twin-network response")
    run("counterfactual", _counterfactual)

    # --- vector nodes: faithful only with an encoder (and peers for the comparison) ---
    run("analogical", lambda: _analogical(candidate, peers, encode))
    run("case_based", lambda: _case_based(candidate, peers, encode))
    run("rough_set", lambda: _rough_set(candidate, encode))

    for node, reason in _INAPPLICABLE.items():
        readings[node] = _na(node, reason)

    from cpu_llm.reasoning.aggregate import aggregate
    node_list = [readings[n] for n in sorted(readings)]
    summary = aggregate(node_list)
    return dict(schema=PANEL_SCHEMA, claim_status="UNVERIFIED_HYPOTHESIS", promotion="blocked", index_write=False,
                coverage=round(coverage, 3), chain_strength=round(chain_strength, 4),
                not_applicable=sum(1 for r in readings.values() if r["status"] == "not_applicable"),
                nodes=node_list, **summary)


def _vectors(encode, terms):
    import numpy as np
    vecs = encode(list(terms))
    return {t: np.asarray(v, dtype=float) for t, v in zip(terms, np.asarray(vecs, dtype=float))}


def _analogical(candidate, peers, encode):
    if encode is None:
        return _na("analogical", "encoder not supplied")
    pool = [p for p in peers if len(p.subjects) == 1 and p.candidate_id != candidate.candidate_id and p.subjects[0]]
    if not single_subject(candidate) or not pool:
        return _na("analogical", "no parallel single-link chain to map against")
    terms = {candidate.subjects[0], candidate.object}
    for p in pool:
        terms.update({p.subjects[0], p.object})
    vecs = _vectors(encode, [t for t in terms if t])
    a, b = vecs.get(candidate.subjects[0]), vecs.get(candidate.object)
    if a is None or b is None:
        return _na("analogical", "endpoints did not encode")
    best, who = 0.0, None
    for p in pool:
        c, d = vecs.get(p.subjects[0]), vecs.get(p.object)
        if c is None or d is None:
            continue
        r = get("analogical").decide(a=a, b=b, c=c, d=d)
        if r.value >= best:
            best, who = r.value, p.text
    return _reading("analogical", best, "best relation-parallel chain in the population", like=who)


def single_subject(candidate) -> bool:
    return len(candidate.subjects) == 1


def _case_based(candidate, peers, encode):
    if encode is None:
        return _na("case_based", "encoder not supplied")
    pool = [p for p in peers if p.candidate_id != candidate.candidate_id and p.object]
    if not pool:
        return _na("case_based", "no prior candidates to compare")
    import numpy as np
    terms = [candidate.object] + [p.object for p in pool]
    vecs = _vectors(encode, list(dict.fromkeys(t for t in terms if t)))
    q = vecs.get(candidate.object)
    cases = [(vecs[p.object], p.text) for p in pool if p.object in vecs]
    if q is None or not cases:
        return _na("case_based", "endpoints did not encode")
    nearest = get("case_based").embed(query=q, cases=cases, k=1)
    idx, sim = nearest[0]
    return _reading("case_based", (sim + 1.0) / 2.0, "nearest prior candidate by outcome", like=cases[idx][1])


def _rough_set(candidate, encode):
    if encode is None:
        return _na("rough_set", "encoder not supplied")
    import numpy as np
    terms = list(dict.fromkeys(t for t in candidate.terms if t))
    if len(terms) < 2:
        return _na("rough_set", "too few terms to granulate")
    vecs = _vectors(encode, terms)
    items = [vecs[t] for t in terms]
    granules = get("rough_set").embed(items=items, threshold=0.6)
    # tighter concept (fewer granules over the same terms) => higher reading
    value = 1.0 / len(granules) if granules else 0.0
    return _reading("rough_set", value, "conceptual tightness of the chain's terms", granules=len(granules))

