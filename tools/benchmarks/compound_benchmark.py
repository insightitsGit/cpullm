"""Compound-intelligence benchmark on frozen fixtures (CPU only, reproducible).

    python tools/benchmarks/compound_benchmark.py [--live] [--out PATH]

Sections:
  A. Discovery: Frontier alone, Invention alone, Frontier+Invention (union), CPU
     Discovery Synthesis - on three frozen corpora, same snapshot per config.
  B. Adaptive bridge: recovery on repairable queries, false recovery on queries
     whose terms are absent from the corpus.
  C. CPU-as-judge: publication precision/recall of the claim verifier on a
     labelled claim set delivered by a *scripted* provider (no real model).
  D. (--live) Orchestrator parity and overhead against the legacy path on a
     real appliance (PostgreSQL + pgvector + encoder).

Real external models (configurations 2-5 of the handoff) are NOT exercised:
no provider credentials are available to this harness. Nothing here measures
expert-rated usefulness; that needs blinded domain reviewers.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path

from cpu_llm.compound.claims import ClaimVerifier, Snapshot
from cpu_llm.compound.discovery.bridge import run_bridge
from cpu_llm.compound.discovery.candidates import frontier_candidates, invention_candidates
from cpu_llm.compound.discovery.synthesis import RelationIndex, corpus_novelty, gate, run_synthesis
from cpu_llm.compound.schemas import EpistemicStatus, Provenance

CORPORA = {
    "energy": dict(topic="data center energy", rows=[
        dict(document_id="grid-p0001", chunk_text="Data center demand increases electricity load. Electricity load "
             "increases grid congestion. Grid congestion limits interconnection capacity. Interconnection capacity "
             "constrains renewable deployment."),
        dict(document_id="cooling-p0001", chunk_text="Liquid cooling reduces water use. Water use constrains data "
             "center siting. Power density increases cooling demand. Cooling demand increases electricity load."),
        dict(document_id="chips-p0001", chunk_text="Chip efficiency reduces power density. Model size increases "
             "training compute. Training compute increases data center demand."),
        dict(document_id="storage-p0001", chunk_text="Battery storage reduces grid congestion. Demand response "
             "reduces electricity load. Heat reuse reduces cooling demand."),
        dict(document_id="policy-p0001", chunk_text="Carbon pricing increases electricity prices. Electricity prices "
             "constrain data center siting. Renewable deployment reduces carbon intensity."),
    ]),
    "solar": dict(topic="telescope sensitivity", rows=[
        dict(document_id="helios-p0001", chunk_text="Solar activity increases coronal temperature. Coronal "
             "temperature increases radio noise. Radio noise limits telescope sensitivity."),
        dict(document_id="array-p0001", chunk_text="Cryogenic receivers reduce thermal noise. Thermal noise limits "
             "telescope sensitivity. Dish size increases collecting area. Collecting area increases telescope "
             "sensitivity."),
        dict(document_id="site-p0001", chunk_text="Remote siting reduces radio interference. Radio interference "
             "increases radio noise. Satellite constellations increase radio interference."),
    ]),
    "trap": dict(topic="pump failure", rows=[
        dict(document_id="pump-p0001", chunk_text="Bearing wear increases vibration. Vibration increases seal "
             "leakage. Seal leakage increases pump failure."),
        dict(document_id="maint-p0001", chunk_text="Lubrication reduces bearing wear. Lubrication does not reduce "
             "seal leakage. Inspection frequency reduces pump failure."),
        dict(document_id="ops-p0001", chunk_text="Overloading increases bearing wear. Variable speed drives reduce "
             "overloading. Vibration does not increase lubrication."),
    ]),
    # Entity/attribute corpus in the shape the Invention extractor reads (uses / stores patterns).
    "ops": dict(topic="Helios", rows=[
        dict(document_id="helios-p0001", chunk_text="Helios is a backup service."),
        dict(document_id="helios-p0002", chunk_text="Helios uses PostgreSQL for metadata."),
        dict(document_id="helios-p0003", chunk_text="Helios stores encrypted backups."),
        dict(document_id="atlas-p0001", chunk_text="Atlas is a monitoring service. Atlas uses Prometheus for "
             "metrics. Atlas stores alert history."),
        dict(document_id="ops-p0001", chunk_text="Encrypted backups increase restore time. Restore time increases "
             "outage duration. Alert history reduces outage duration."),
    ]),
}

BRIDGE_CASES = [  # (corpus, query, expectation)
    ("energy", "cooler water", "repairable"), ("energy", "electrical prices", "repairable"),
    ("energy", "heat reusing", "repairable"), ("energy", "chips energy", "repairable"),
    # "cryogenic receiver noises" was dropped: it is already adequate without repair (mis-specified case).
    ("solar", "collected areas", "repairable"), ("solar", "satellite interferences", "repairable"),
    ("trap", "bearings wearing", "repairable"),
    ("energy", "photosynthesis enzymes", "absent"), ("solar", "protein folding kinetics", "absent"),
    ("trap", "mortgage interest rates", "absent"),
]

JUDGE_CLAIMS = [  # (claim, label) - label is what the sources actually say
    ("Electricity load increases grid congestion.", "supported"),
    ("Battery storage reduces grid congestion.", "supported"),
    ("Cooling demand increases electricity load.", "supported"),
    ("Training compute increases data center demand.", "supported"),
    ("Grid congestion increases electricity load.", "unsupported"),          # reversed direction
    ("Battery storage increases grid congestion.", "contradicted"),         # wrong sign
    ("Liquid cooling does not reduce water use.", "contradicted"),          # negation flip
    ("Data center demand increases electricity load by 40%.", "unsupported"),  # invented number
    ("Nuclear microreactors power most data centers.", "unsupported"),
    ("Carbon pricing may increase electricity prices.", "hedged"),
    ("17 times 24 equals 408.", "arithmetic_true"),
    ("17 times 24 equals 418.", "arithmetic_false"),
]


def _exact_premise_rate(candidates, rows) -> float | None:
    chunks = {r["document_id"]: r["chunk_text"] for r in rows}
    premises = [p for c in candidates for p in c["premises"]]
    if not premises:
        return None
    ok = sum(1 for p in premises if chunks.get(p["evidence"]["document_id"], "")[p["evidence"]["start"]:
                                                                             p["evidence"]["end"]] == p["evidence"]["quote"])
    return ok / len(premises)


def _metrics(name, candidates, rows, topic, elapsed, index, verifier, snapshot):
    """Uniform post-hoc metrics. ``candidates`` are Candidate objects."""
    keys = [c.semantic_key for c in candidates]
    distinct = list(dict.fromkeys(keys))
    passed, contradicted, novel = 0, 0, 0
    seen: set[str] = set()
    for c in candidates:
        if c.semantic_key in seen:
            continue
        verdict, reasons = gate(c.with_(operator="recombination"), index=index, verifier=verifier, seen=set(),
                                objective_terms=set())
        seen.add(c.semantic_key)
        if verdict == "rejected" and any("contradicted" in r for r in reasons):
            contradicted += 1
        elif verdict == "passed":
            passed += 1
        if corpus_novelty(c, snapshot)["corpus"] == "absent_explicit_claim":
            novel += 1
    public = [c.public() for c in candidates]
    return dict(config=name, returned=len(candidates), distinct=len(distinct),
                duplicate_rate=round(1 - len(distinct) / len(keys), 3) if keys else None,
                gate_passed=passed, contradicted=contradicted,
                contradiction_rate=round(contradicted / len(distinct), 3) if distinct else None,
                corpus_novel=novel, exact_premise_rate=_exact_premise_rate(public, rows),
                mechanisms=len({c.mechanism_key for c in candidates}), seconds=round(elapsed, 3),
                semantic_keys=distinct)


def section_discovery(repeats: int = 3) -> dict:
    out = {}
    for corpus, spec in CORPORA.items():
        rows, topic = spec["rows"], spec["topic"]
        snapshot, index = Snapshot(rows), RelationIndex.build(rows)
        verifier = ClaimVerifier(snapshot)
        runs = {}
        t = time.perf_counter(); f, _ = frontier_candidates(topic, rows); tf = time.perf_counter() - t
        t = time.perf_counter(); i, _ = invention_candidates(None, topic, rows); ti = time.perf_counter() - t
        timings = []
        for _ in range(repeats):
            t = time.perf_counter(); result = run_synthesis(topic, rows); timings.append(time.perf_counter() - t)
        from cpu_llm.compound.discovery.candidates import Candidate  # noqa: F401
        synth_ids = {h["candidate_id"] for h in result["hypotheses"]}
        # Rebuild Candidate objects for uniform metrics from the synthesis archive (public form keeps keys).
        synth = [c for c in _candidates_from(result)]
        runs["frontier_alone"] = _metrics("frontier_alone", f, rows, topic, tf, index, verifier, snapshot)
        runs["invention_alone"] = _metrics("invention_alone", i, rows, topic, ti, index, verifier, snapshot)
        runs["frontier_plus_invention"] = _metrics("frontier_plus_invention", f + i, rows, topic, tf + ti, index,
                                                   verifier, snapshot)
        runs["cpu_synthesis"] = _metrics("cpu_synthesis", synth, rows, topic, statistics.median(timings), index,
                                         verifier, snapshot)
        baseline = set(runs["frontier_plus_invention"]["semantic_keys"])
        incremental = [k for k in runs["cpu_synthesis"]["semantic_keys"] if k not in baseline]
        runs["cpu_synthesis"]["incremental_vs_union"] = len(incremental)
        runs["cpu_synthesis"]["stop_reason"] = result["stop_reason"]
        runs["cpu_synthesis"]["generations"] = len(result["generations"]) - 1
        runs["cpu_synthesis"]["operators"] = result["operator_contributions"]
        runs["cpu_synthesis"]["rejected_reasons"] = result["rejected_reasons"]
        runs["cpu_synthesis"]["deterministic"] = synth_ids == {h["candidate_id"] for h in run_synthesis(topic, rows)["hypotheses"]}
        for r in runs.values():
            r.pop("semantic_keys")
        out[corpus] = dict(topic=topic, documents=len(rows), configs=runs)
    return out


def _candidates_from(result):
    from cpu_llm.compound.discovery.candidates import Candidate, Premise
    from cpu_llm.compound.schemas import EvidenceRef
    for h in result["hypotheses"]:
        premises = tuple(Premise(p["subject"], p["predicate"], p["object"], EvidenceRef(**p["evidence"]))
                         for p in h["premises"])
        yield Candidate(subjects=tuple(h["subjects"]), predicate=h["predicate"], object=h["object"], text=h["text"],
                        producer=h["producer"], pattern=h["pattern"], via=tuple(h["via"]), polarity=h["polarity"],
                        operator=h["operator"], premises=premises, parent_ids=tuple(h["parent_ids"]),
                        added=h["added"], falsification=h["falsification_test"], predictions=tuple(h["predictions"]))


def section_bridge() -> dict:
    cases = []
    for corpus, query, expectation in BRIDGE_CASES:
        rows = CORPORA[corpus]["rows"]
        t = time.perf_counter()
        result = run_bridge(query, rows)
        cases.append(dict(corpus=corpus, query=query, expectation=expectation,
                          classification=result["original"]["classification"],
                          original_candidates=result["original_candidates"], final_candidates=len(result["candidates"]),
                          recovered=result["recovered"], attempts=len(result["attempts"]) - 1,
                          rejected_proposals=len(result["rejected_proposals"]), stop_reason=result["stop_reason"],
                          source_request=bool(result["source_request"]), seconds=round(time.perf_counter() - t, 3)))
    repairable = [c for c in cases if c["expectation"] == "repairable"]
    absent = [c for c in cases if c["expectation"] == "absent"]
    return dict(cases=cases, recovery_rate=sum(c["recovered"] for c in repairable) / len(repairable),
                false_recovery_rate=sum(c["recovered"] for c in absent) / len(absent),
                source_requests_on_absent=sum(c["source_request"] for c in absent) / len(absent))


def section_judge() -> dict:
    rows = CORPORA["energy"]["rows"]
    verifier = ClaimVerifier(Snapshot(rows))
    prov = Provenance(origin="scripted", origin_version="benchmark", task_id="judge")
    rows_out, published = [], []
    for claim, label in JUDGE_CLAIMS:
        verdict = verifier.verify(claim, provenance=prov)
        status = verdict.claim.status
        publish = status in (EpistemicStatus.SUPPORTED, EpistemicStatus.COMPUTED_VERIFIED)
        rows_out.append(dict(claim=claim, label=label, verdict=status.value, published=publish))
        if publish:
            published.append(label)
    truly_ok = {"supported", "arithmetic_true"}
    should = sum(1 for _, label in JUDGE_CLAIMS if label in truly_ok)
    correct = sum(1 for label in published if label in truly_ok)
    return dict(claims=rows_out, publication_precision=correct / len(published) if published else None,
                publication_recall=correct / should, unsafe_publications=len(published) - correct,
                note="Scripted claims; measures the CPU verifier, not any external model.")


def section_live(questions=("What is the Aster?", "What does Helios measure?", "What limits telescope sensitivity?",
                            "How many scientists does the Aster carry?")) -> dict:
    import uuid
    import tempfile
    from cpu_llm.pipeline import Appliance
    corpus = ("The Aster is a research vessel. The Aster is painted blue.\n\nThe Aster carries twelve scientists and a "
              "crew of eight.\n\nHelios is a solar observatory. Helios measures coronal temperature every hour.\n\n"
              "Higher coronal temperature increases radio noise. Radio noise limits telescope sensitivity.\n")
    folder = Path(tempfile.mkdtemp())
    (folder / "aster.txt").write_text(corpus, encoding="utf-8")
    results = []
    with Appliance(namespace="bench_" + uuid.uuid4().hex[:8], state_dir=folder / "state") as app:
        app.ingest(folder / "aster.txt")
        app.ask("warm up")
        for q in questions:
            legacy_t, orch_t = [], []
            for _ in range(3):
                t = time.perf_counter(); legacy = app.ask(q); legacy_t.append(time.perf_counter() - t)
                t = time.perf_counter(); orch = app.ask(q, orchestration={"mode": "adaptive"}); orch_t.append(time.perf_counter() - t)
            results.append(dict(question=q, same_status=legacy["answer_status"] == orch["answer_status"],
                                same_text=legacy["reply"]["text"] == orch["reply"]["text"],
                                legacy_ms=round(statistics.median(legacy_t) * 1000, 1),
                                orchestrated_ms=round(statistics.median(orch_t) * 1000, 1)))
        t = time.perf_counter()
        compound = app.ask("What is the Aster? Also, Math: 17 * 24", orchestration={"mode": "adaptive"})
        results.append(dict(question="compound: fact + math", status=compound["answer_status"],
                            capabilities=[x["capability"] for x in compound["orchestration"]["plan"]["tasks"]],
                            orchestrated_ms=round((time.perf_counter() - t) * 1000, 1)))
    return dict(questions=results)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--live", action="store_true", help="also run the live appliance parity section")
    parser.add_argument("--out", default="docs/designs/hybrid-intelligence/benchmarks/compound-benchmark-results.json")
    args = parser.parse_args(argv)
    report = dict(schema="compound-benchmark-v1", python=sys.version.split()[0], cpu_count=os.cpu_count(),
                  discovery=section_discovery(), bridge=section_bridge(), judge=section_judge(),
                  external_models="not run: no provider credentials are available to this harness")
    if args.live:
        report["live"] = section_live()
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
