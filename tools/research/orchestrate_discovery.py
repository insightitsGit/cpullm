"""Consumption orchestrator: drive all nodes + tools for novel, verifiable leads.

Implements the 6-stage data flow in docs/consumption-dataflow-design.md, in the CONSUMPTION
layer only -- it composes existing engine routes (app.hypothesize, app.ask(frontier/compute),
app.reason_about) and adds, in the driver:
  * stage 4 -- novelty-aware re-rank (reward less-trodden + mechanism-specific, drop generic
    recombinations that the stock ranker leaves on top), and
  * stage 5 -- a verification loopback that routes each testable lead to a concrete verifier
    (math/derive, or an ECDSA HNP-harness pointer) and folds the outcome back into the rank.

No engine files are edited, so this composes with parallel engine-enhancement work.

usage: python tools/research/orchestrate_discovery.py STATE_DIR NAMESPACE OUT.json "topic a" "topic b" ...
env:   CPU_LLM_FOUNDATION_MODE=query  CPU_LLM_CONDITION_BINDING=1
"""
from __future__ import annotations
import json, os, re, sys
from pathlib import Path

os.environ.setdefault("CPU_LLM_FOUNDATION_MODE", "query")
os.environ.setdefault("CPU_LLM_CONDITION_BINDING", "1")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

# generic "X and Y may jointly drive Z"-style phrasings the stock ranker over-weights
_GENERIC = re.compile(r"jointly drive|may increase|may constrain|both follow from|move together|effects may compound", re.I)
_SPECIFIC_RELATIONS = {"requires", "reduces_to", "enables", "leaks", "applies_to_field", "solves"}

# stage-5 verifier registry: map a lead's concepts -> an existing deterministic verifier.
_ECDSA_VERIFIERS = {
    ("nonce_reuse", "private_key"): "tools/research/ecdsa/hnp_lattice.py (nonce reuse = direct linear solve)",
    ("biased_nonce", "private_key"): "tools/research/ecdsa/hnp_floor.py (HNP lattice, verified 4-bit floor)",
    ("partial_nonce_leakage", "hidden_number_problem"): "tools/research/ecdsa/hnp_lattice.py",
    ("hidden_number_problem", "lattice_reduction"): "tools/research/ecdsa/hnp_bootstrap.py",
    ("differential_fault_analysis", "private_key"): "tools/research/ecdsa/dfa.py (DFA, verified)",
}


def _specificity(claim):
    """1.0 if the claim names a specific typed relation/mechanism; lower for generic enablement."""
    rel = str(claim.get("relation") or "").lower()
    text = str(claim.get("text") or "")
    score = 0.0
    if rel in _SPECIFIC_RELATIONS:
        score += 0.6
    if not _GENERIC.search(text):
        score += 0.4
    return round(score, 3)


def _consumption_score(claim):
    """Stage-4 re-rank, verify-first. The stock base is DOWN-weighted (it over-weights generic
    consensus); novelty + mechanism-specificity + verifiability lead. A lead we can actually check
    with a deterministic verifier is the most actionable thing the pipeline can surface."""
    base = float(claim.get("score") or 0.0)
    nov = claim.get("novelty")
    nov = float(nov) if isinstance(nov, (int, float)) else 0.0
    spec = _specificity(claim)
    corroborated = 1.0 if len(claim.get("routes") or []) > 1 else 0.0
    vstatus = (claim.get("verification") or {}).get("status")
    verify = {"verified": 3.0, "computed": 3.0, "verifier_available": 2.0}.get(vstatus, 0.0)
    return round(0.3 * base + 1.2 * nov + 1.0 * spec + verify + 0.5 * corroborated, 4)


def _is_generic_recombination(claim):
    nov = claim.get("novelty")
    nov = float(nov) if isinstance(nov, (int, float)) else 0.0
    return bool(_GENERIC.search(str(claim.get("text") or ""))) and nov < 0.6 \
        and len(claim.get("routes") or []) < 2


def _typed_candidates(topics):
    """Stage 1-2 done in the driver: seed candidates from the foundation's TYPED multi-hop edges
    (structurally-related pairs, not just co-occurrence). These carry the correct concept ids, so
    they match the stage-5 verifier registry -- the verifiable leads the stock generators miss."""
    from cpu_llm.foundation_store import bundled_foundation
    from cpu_llm.semantic_foundation import concept_candidates
    st = bundled_foundation()
    seeds = set()
    for t in topics:
        for c in concept_candidates(t, st):
            seeds.add(c["id"])
    # anchor on the ECDSA key-recovery concepts even if a topic word missed them
    seeds |= {"private_key", "hidden_number_problem", "biased_nonce", "nonce_reuse"}
    out, seen, frontier = {}, set(), set(seeds)
    for _hop in range(2):  # bounded 2-hop walk
        nxt = set()
        for cid in frontier:
            for e in st.neighbors(cid):
                k = (e["subject"], e["predicate"], e["object"])
                if k in seen:
                    continue
                seen.add(k)
                cond = "; ".join(e.get("conditions") or [])
                out[k] = dict(subject=e["subject"], relation=e["predicate"], object=e["object"],
                              text=f'{e["subject"]} {e["predicate"]} {e["object"]}' + (f" ({cond})" if cond else ""),
                              routes=["typed_foundation"], premises=[], counterevidence=[],
                              lead_status="testable", novelty=None, score=0.0)
                nxt |= {e["subject"], e["object"]}
        frontier = nxt - seeds
    return list(out.values())


def _verify(app, claim):
    """Stage-5 loopback. Bounded: a cheap math/derive check, or a pointer to the HNP verifier."""
    subj = str(claim.get("subject") or "").lower().replace(" ", "_")
    obj = str(claim.get("object") or "").lower().replace(" ", "_")
    for (a, b), tool in _ECDSA_VERIFIERS.items():
        if a in (subj, obj) and b in (subj, obj):
            return dict(kind="deterministic_harness", status="verifier_available", tool=tool)
    # quantitative sub-claim -> run the engine's own math/derive checker (cheap, exact)
    from cpu_llm.math_node import math_seed
    try:
        if math_seed(claim.get("text") or "", forced=False):
            res = app.ask(claim["text"], compute=True)
            return dict(kind="math", status=res.get("answer_status") or res.get("status"),
                        answer=res.get("answer"))
    except Exception as e:
        return dict(kind="math", status="error", reason=type(e).__name__)
    return dict(kind="none", status="test_plan_available")


def view(c):
    return dict(text=c.get("text"), subject=c.get("subject"), relation=c.get("relation"),
               object=c.get("object"), routes=c.get("routes"), novelty=c.get("novelty"),
               lead_status=c.get("lead_status"), stock_score=c.get("score"),
               specificity=_specificity(c), consumption_score=c.get("consumption_score"),
               n_premises=len(c.get("premises") or []), verification=c.get("verification"))


def main():
    state, namespace, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    topics = sys.argv[4:] or ["private key recovery", "nonce leakage"]
    from cpu_llm.pipeline import Appliance
    report = dict(namespace=namespace, condition_binding=os.environ["CPU_LLM_CONDITION_BINDING"],
                  foundation_mode=os.environ["CPU_LLM_FOUNDATION_MODE"], topics=topics, leads=[])
    merged = {}
    with Appliance(namespace=namespace, state_dir=str(state)) as app:
        # stages 1-3: reuse the engine's own generator+panel+math composition per topic
        for topic in topics:
            res = app.hypothesize(topic)
            for c in res.get("claims") or []:
                key = (str(c.get("subject")).casefold(), str(c.get("relation")), str(c.get("object")).casefold())
                if key not in merged or (c.get("score") or 0) > (merged[key].get("score") or 0):
                    merged[key] = c
            print(f"[generate] {topic}: {len(res.get('claims') or [])} claims")
        # stage 1-2 (driver): add typed-edge seeds so verifiable structural leads enter the pool
        for c in _typed_candidates(topics):
            key = (str(c["subject"]).casefold(), str(c["relation"]), str(c["object"]).casefold())
            merged.setdefault(key, c)
        print(f"[typed seeds] pool now {len(merged)}")
        claims = [c for c in merged.values() if not _is_generic_recombination(c)]  # stage-4 floor
        dropped = len(merged) - len(claims)
        # stage 5: verify testable / specific / typed leads, then stage-4 re-rank with the outcome
        claims.sort(key=lambda c: c.get("score") or 0, reverse=True)
        for c in claims:
            if (c.get("lead_status") == "testable" or _specificity(c) >= 0.6
                    or "typed_foundation" in (c.get("routes") or [])):
                c["verification"] = _verify(app, c)
        for c in claims:
            c["consumption_score"] = _consumption_score(c)
        claims.sort(key=lambda c: c["consumption_score"], reverse=True)
        report["dropped_generic"] = dropped
        report["leads"] = [view(c) for c in claims[:12]]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, default=str))
    print(f"[done] kept {len(claims)} (dropped {dropped} generic); wrote {out}")


if __name__ == "__main__":
    main()
