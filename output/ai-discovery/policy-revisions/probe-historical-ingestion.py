"""Rebuild historical ConditionalQA chunks and measure native raw API separately.

No old decisions or rules are injected into the engine. The archived receipt
is read only to verify the corpus after ingestion and score after asks.
"""
import importlib.util
import json
import os
import time
from collections import Counter
from hashlib import sha256
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def standalone_case(app, context, caller, current, top, q, archive):
    from cpu_llm.access import source_allowed
    scope=caller.allowed_sources
    assert all(r["document_id"] in current and source_allowed(r["document_id"],scope)
               and current[r["document_id"]]==r["chunk_text"] for r in top)
    started=time.monotonic()
    from unittest.mock import patch
    from cpu_llm.semantic_understanding_node import run_semantic_understanding
    # Explicit trusted specialist, not a retry of app.ask or a
    # bypass of its protected clarification/admission gate.
    with patch.object(app.resonance,"ingest",side_effect=AssertionError("standalone resonance write")) as write, \
         patch.object(app.resonance,"record_co_activation",side_effect=AssertionError("standalone coactivation write")) as link, \
         patch.object(app.resonance,"sleep",side_effect=AssertionError("standalone consolidation")) as sleep:
        shadow=run_semantic_understanding(app,context,context=caller)
        assert not (write.called or link.called or sleep.called)
    elapsed=round((time.monotonic()-started)*1000,3)
    # Scoring begins only after actual retrieval and proof replay.
    gold=list(dict.fromkeys(filter(None,map(archive.clean,q["evidences"]))))
    expected_label=archive.label(q)
    assert shadow["promotion"]=="blocked" and shadow["index_write"] is False
    ids=shadow.get("source_ids",[])
    assert all(doc in current and source_allowed(doc,scope) for doc in ids)
    trace=shadow.get("trace") or {}
    compile_result=(trace.get("logical_compilation") or {}).get("logical_compiler") or {}
    hops=trace.get("semantic_hops") or {}
    replayed=shadow.get("verifier_replayed_candidate") is True
    decision=shadow.get("candidate_decision")
    assert ((decision in {"yes","no","conditional"}) if replayed else decision is None)
    item=dict(id=q["id"],expected=expected_label,receipt_status=shadow["status"],
        candidate_decision=decision,candidate_verified=replayed,
        verified_candidate_exact=bool(replayed and decision==expected_label),
        top10_recall=archive.evidence_coverage([r["chunk_text"] for r in top],gold),
        provider_evidence_recall=archive.evidence_coverage([current[doc] for doc in ids],gold),
        source_ids=ids,goal_status=compile_result.get("goal_status"),
        goal_diagnostic=compile_result.get("goal_diagnostic"),
        scenario_rejections=compile_result.get("scenario_rejection_counts",{}),
        source_rules=compile_result.get("stored_rule_candidates"),
        modal_candidate=(compile_result.get("modal_candidate_handoff") or {}).get("status"),
        modal_sense_hops=sum(r["task"]["kind"]=="modal_sense_evidence" for r in hops.get("rounds",[])),
        wall_ms=elapsed)
    return item,shadow


def main():
    from cpu_llm.access import CallerContext, source_allowed
    from cpu_llm.documents import SourceDocument, chunks_for
    from cpu_llm.pipeline import Appliance
    from native_policy_probe import blocks
    spec=importlib.util.spec_from_file_location("frozen24",ROOT/"probe-foundation-24.py")
    archive=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(archive)
    mode=os.getenv("HISTORICAL_PROMPT_MODE","structured")
    assert mode in {"structured","historical","legacy_scenario","handoff","handoff_shadow","standalone_grouped","standalone_grouped_modal","original_sun_overlay"}
    standalone=mode.startswith("standalone_grouped")
    overlay=mode=="original_sun_overlay"
    out=Path("build/historical-ingestion" if mode=="structured" else "build/historical-ingestion-"+mode)
    out.mkdir(parents=True,exist_ok=True)
    shared=Path("build/semantic-understanding-node")
    shared.mkdir(parents=True,exist_ok=True)
    # Same pinned public snapshots as the current raw-language probe.
    frozen=json.loads(archive.FROZEN.read_text())
    ids=[x["id"] for x in frozen["cases"]]
    assert len(ids)==len(set(ids))==24
    questions={q["id"]:q for q in archive.fetch("dev.json",archive.FILES["dev.json"],shared)}
    docs={d["url"]:d for d in archive.fetch("documents.json",archive.FILES["documents.json"],shared)}
    qs=[questions[i] for i in ids]
    urls=sorted({q["url"] for q in qs})
    assert len(urls)==17
    names={url:f"approved-policy-{i}" for i,url in enumerate(urls,1)}
    sources=[SourceDocument(names[url],tuple(blocks(docs[url]["contents"]))) for url in urls]
    expected={k:t for s in sources for k,t in chunks_for(s)}
    # Inspect historical source receipts only to validate the independently
    # generated document IDs and hashes, never to seed searches or decisions.
    historic=json.loads((ROOT/"weighted-policy-links-results.json").read_text())
    assert [r["id"] for r in historic["cases"]]==ids
    old_ids=set(); old_hashes={}
    for r in historic["cases"]:
        method=r["methods"]["full_document"]
        old_ids.update(method["chunk_ids"])
        for e in method.get("evidence",[]):
            s=e["source"]
            key=s["document_id"]
            assert key not in old_hashes or old_hashes[key]==s["chunk_sha256"]
            old_hashes[key]=s["chunk_sha256"]
    layout=dict(documents=len(sources),generated_chunks=len(expected),
        archived_chunks=len(old_ids),archived_hashed_chunks=len(old_hashes),
        missing_ids=sorted(old_ids-expected.keys()),extra_ids=sorted(expected.keys()-old_ids),
        mismatched_hashes=sorted(k for k,h in old_hashes.items()
                                if k not in expected or sha256(expected[k].encode()).hexdigest()!=h))
    report=dict(protocol=("historical-block-layout-standalone-shadow-not-native-answer" if standalone
                         else "historical-block-layout-fresh-raw-api-not-reviewed-replay"),
                layout=layout,prompt_mode=mode,cases=[])
    def save():
        (out/"receipt.json").write_text(json.dumps(report,indent=2,default=str))
    print("HISTORICAL_INGEST_LAYOUT="+json.dumps(layout),flush=True)
    save()
    assert not (layout["missing_ids"] or layout["extra_ids"] or layout["mismatched_hashes"]), "historical chunk layout mismatch"
    # Compare native and shadow contracts without restoring reviewed predicates.
    # Each arm uses a fresh namespace and identical archived source bytes.
    assert os.getenv("CPU_LLM_SEMANTIC_NODE")==("1" if mode=="handoff_shadow" or standalone else "0")
    assert os.getenv("CPU_LLM_CONTEXT_HANDOFF","0")==("1" if mode.startswith("handoff") else "0")
    assert os.getenv("CPU_LLM_SCENARIO_EVIDENCE")==("1" if mode in {"legacy_scenario","original_sun_overlay"} else "0")
    assert os.getenv("CPU_LLM_SUN_MODAL_BINDING","0")==("1" if mode=="standalone_grouped_modal" else "0")
    if overlay:
        (out/"overlay-traces.jsonl").write_text("",encoding="utf-8")
    if standalone:
        (out/"standalone-traces.jsonl").write_text("",encoding="utf-8")
    with Appliance(namespace="historical-ingestion-layout-"+mode,state_dir=out/"state",
                   small_talk=False,resonance_tags=True) as app:
        ing=app.ingest(sources,consolidate="end")
        assert set(ing["ids"])==set(expected)
        current={}
        keys=sorted(expected)
        for i in range(0,len(keys),128):
            for row in app.index.current_chunks_by_ids(keys[i:i+128]):
                current[row["document_id"]]=row["chunk_text"]
        assert current==expected,"current indexed chunk text differs from regenerated original layout"
        report["ingested"]=dict(documents=ing["documents"],chunks=ing["chunks"],exact_text_match=True)
        print("HISTORICAL_INGEST_COMPLETE="+json.dumps(report["ingested"]),flush=True)
        save()
        for q in qs:
            scope=frozenset({names[q["url"]]+"-p"})
            caller=CallerContext.make(app.tenant_id,"historical-layout",scope)
            context=f'Context:\n{q["scenario"]}\nQuestions:\n{q["question"]}'
            if mode=="historical":
                question=q["question"].rstrip(" ?")
                context=f"{q['scenario'].rstrip('.!?')}; {question[0].lower()}{question[1:]}?"
            top=app.index.search_allowed(context,scope,top_k=10)
            start=time.monotonic()
            if standalone:
                item,shadow=standalone_case(app,context,caller,current,top,q,archive)
                report["cases"].append(item);save()
                with (out/"standalone-traces.jsonl").open("a",encoding="utf-8") as traces:
                    traces.write(json.dumps(dict(id=q["id"],receipt=shadow),default=str)+"\n")
                print("HISTORICAL_STANDALONE_CASE="+json.dumps(item,default=str),flush=True)
                continue
            if overlay:
                from cpu_llm.sun_original_overlay import snapshot, run_overlay
                original_snapshot=snapshot(app,caller)
            result=app.ask(context,caller=caller,**({"session_id":q["id"]} if mode=="historical" else {}))
            elapsed=round((time.monotonic()-start)*1000,3)
            passages=result.get("passages") or []
            children=[entry.get("result") or {} for entry in result.get("task_results") or []]
            related=[dict(document_id=r["document_id"],chunk_text=r.get("chunk_text") or r.get("text"))
                     for r in result.get("related") or [] if isinstance(r,dict)
                     and r.get("document_id") and isinstance(r.get("chunk_text") or r.get("text"),str)]
            child_passages=[r for child in children for r in child.get("passages") or []
                            if isinstance(r,dict) and "chunk_text" in r and "document_id" in r]
            child_related=[dict(document_id=r["document_id"],chunk_text=r.get("chunk_text") or r.get("text"))
                           for child in children for r in child.get("related") or [] if isinstance(r,dict)
                           and r.get("document_id") and isinstance(r.get("chunk_text") or r.get("text"),str)]
            assert all(source_allowed(r["document_id"],scope) for r in [*top,*passages,*related,*child_passages,*child_related])
            assert result.get("answer_status")!="unavailable"
            # Gold evidence and labels are offline measurements only.
            gold=list(dict.fromkeys(filter(None,map(archive.clean,q["evidences"]))))
            label=archive.native_label(result)
            expected_label=archive.label(q)
            shadow=result.get("semantic_understanding") or {}
            if shadow:
                assert shadow["promotion"]=="blocked" and shadow["index_write"] is False
                assert all(source_allowed(doc,scope) for doc in shadow.get("source_ids",[]))
            native_contract={k:result.get(k) for k in ("answer_status","status","answer","answer_evidence",
                "audit_passed","needs_clarification","condition_binding","logical_compilation")}
            native_contract["reply"]={k:(result.get("reply") or {}).get(k)
                                      for k in ("text","answer_status","answer_evidence")}
            item=dict(id=q["id"],expected=expected_label,label=label,status=result.get("answer_status"),
                exact=label==expected_label,top10_recall=archive.evidence_coverage([r["chunk_text"] for r in top],gold),
                passage_recall=archive.evidence_coverage([r["chunk_text"] for r in passages],gold),
                top10_ids=[r["document_id"] for r in top],passage_ids=[r["document_id"] for r in passages],
                child_passage_recall=archive.evidence_coverage([r["chunk_text"] for r in child_passages],gold),
                child_related_recall=archive.evidence_coverage([r["chunk_text"] for r in child_related],gold),
                all_visible_recall=archive.evidence_coverage([r["chunk_text"] for r in [*passages,*related,*child_passages,*child_related]],gold),
                request_plan_status=(result.get("request_plan") or {}).get("status"),
                task_count=len(children),child_statuses=[x.get("answer_status") for x in children],
                child_query_has_scenario=[q["scenario"] in str(x.get("query","")) for x in result.get("task_results") or []],
                scenario_route=bool(result.get("scenario_context")),
                context_handoff=result.get("request_context_handoff"),
                candidate_receipt=result.get("request_candidate_receipt"),
                sun_status=(result.get("semantic_understanding") or {}).get("status"),
                sun_promotion=(result.get("semantic_understanding") or {}).get("promotion"),
                native_contract_sha256=sha256(json.dumps(
                    native_contract,sort_keys=True,default=str).encode()).hexdigest(),
                wall_ms=elapsed)
            if overlay:
                from unittest.mock import patch
                # Independent candidate scoring only after original inference.
                with patch.object(app.resonance,"ingest",side_effect=AssertionError("overlay write")) as write, \
                     patch.object(app.resonance,"record_co_activation",side_effect=AssertionError("overlay link")) as link, \
                     patch.object(app.resonance,"sleep",side_effect=AssertionError("overlay consolidation")) as sleep:
                    overlay_start=time.monotonic()
                    repair=run_overlay(app,context,result,context=caller,original_snapshot=original_snapshot)
                    assert not (write.called or link.called or sleep.called)
                assert repair["promotion"]=="blocked" and repair["index_write"] is False
                decision=repair["candidate_decision"]
                verified=repair["verifier_replayed_candidate"]
                assert (decision in {"yes","no","conditional"}) if verified else decision is None
                ids=(repair.get("shadow") or {}).get("source_ids",[])
                assert all(doc in current and source_allowed(doc,scope) for doc in ids)
                item.update(overlay_status=repair["status"],overlay_verified=verified,
                    overlay_decision=decision,overlay_exact=bool(verified and decision==expected_label),
                    overlay_evidence_recall=archive.evidence_coverage([current[doc] for doc in ids],gold),
                    overlay_wall_ms=round((time.monotonic()-overlay_start)*1000,3))
                with (out/"overlay-traces.jsonl").open("a",encoding="utf-8") as traces:
                    traces.write(json.dumps(dict(id=q["id"],receipt=repair),default=str)+"\n")
            report["cases"].append(item);save()
            print("HISTORICAL_LAYOUT_CASE="+json.dumps(item),flush=True)
    rows=report["cases"]
    def mean(k):
        values=[r[k] for r in rows if r[k] is not None]
        return sum(values)/len(values) if values else None
    if standalone:
        report["summary"]=dict(cases=len(rows),native_answer_evaluated=False,
            receipt_statuses=dict(Counter(r["receipt_status"] for r in rows)),
            compiled_goals=sum(r["goal_status"]=="compiled" for r in rows),
            goal_statuses=dict(Counter(str(r["goal_status"]) for r in rows)),
            verified_candidates=sum(r["candidate_verified"] for r in rows),
            verified_candidate_exact=sum(r["verified_candidate_exact"] for r in rows),
            verified_candidate_wrong=sum(r["candidate_verified"] and not r["verified_candidate_exact"] for r in rows),
            top10_recall=mean("top10_recall"),provider_evidence_recall=mean("provider_evidence_recall"),
            modal_candidates=sum(bool(r["modal_candidate"]) for r in rows),
            modal_sense_hops=sum(r["modal_sense_hops"] for r in rows),
            historical_reviewed_accuracy_comparable=False)
        assert len(rows)==24
        if mode=="standalone_grouped_modal":
            baseline=json.loads((out.parent/"historical-ingestion-standalone_grouped"/"receipt.json").read_text())
            by_id={r["id"]:r for r in baseline["cases"]}
            assert set(by_id)=={r["id"] for r in rows}
            report["paired_goal_changes"]=[dict(id=r["id"],before=by_id[r["id"]]["goal_status"],after=r["goal_status"],
                before_verified=by_id[r["id"]]["candidate_verified"],after_verified=r["candidate_verified"])
                for r in rows]
        save()
        print("HISTORICAL_STANDALONE_SUMMARY="+json.dumps(report["summary"]),flush=True)
        return
    report["summary"]=dict(cases=len(rows),exact=sum(r["exact"] for r in rows),
        wrong=sum(r["label"] is not None and not r["exact"] for r in rows),
        abstained=sum(r["label"]=="insufficient" for r in rows),
        definitive_wrong=sum(r["label"] in {"yes","no","conditional"} and not r["exact"] for r in rows),
        unlabeled=sum(r["label"] is None for r in rows),statuses=dict(Counter(r["status"] for r in rows)),
        top10_recall=mean("top10_recall"),passage_recall=mean("passage_recall"),
        child_passage_recall=mean("child_passage_recall"),child_related_recall=mean("child_related_recall"),
        all_visible_recall=mean("all_visible_recall"),request_plans=dict(Counter(str(r["request_plan_status"]) for r in rows)),
        scenario_routes=sum(r["scenario_route"] for r in rows),
        context_handoffs=sum(bool(r["context_handoff"]) for r in rows),
        candidate_receipts=sum(bool(r["candidate_receipt"]) for r in rows),
        sun_statuses=dict(Counter(str(r["sun_status"]) for r in rows)),
        prompt_mode=mode,historical_reviewed_accuracy_comparable=False)
    save()
    if overlay:
        base=json.loads((out.parent/"historical-ingestion-legacy_scenario"/"receipt.json").read_text())
        by_id={r["id"]:r for r in base["cases"]}
        assert len(rows)==24 and set(by_id)=={r["id"] for r in rows}
        parity={r["id"]:r["native_contract_sha256"]==by_id[r["id"]]["native_contract_sha256"] for r in rows}
        report["shadow_parity"]=parity
        report["summary"].update(original_contract_preserved=sum(parity.values()),
            overlay_statuses=dict(Counter(r["overlay_status"] for r in rows)),
            overlay_verified=sum(r["overlay_verified"] for r in rows),
            overlay_exact=sum(r["overlay_exact"] for r in rows),
            overlay_wrong=sum(r["overlay_verified"] and not r["overlay_exact"] for r in rows),
            newly_resolved_shadow=sum(not r["exact"] and r["overlay_exact"] for r in rows),
            overlay_evidence_recall=mean("overlay_evidence_recall"))
        save()
        assert all(parity.values()), "original scenario contract changed"
        print("HISTORICAL_ORIGINAL_SUN_SUMMARY="+json.dumps(report["summary"]),flush=True)
    if mode=="handoff_shadow":
        baseline=json.loads((out.parent/"historical-ingestion-handoff"/"receipt.json").read_text())
        by_id={r["id"]:r for r in baseline["cases"]}
        report["shadow_parity"]={r["id"]:r["native_contract_sha256"]==by_id[r["id"]]["native_contract_sha256"] for r in rows}
        save()
        assert len(rows)==24 and all(report["shadow_parity"].values()), "shadow changed primary native contract"
        assert all(r["sun_promotion"] in (None,"blocked") for r in rows)
    print("HISTORICAL_LAYOUT_RAW_SUMMARY="+json.dumps(report["summary"]),flush=True)


if __name__=="__main__":
    main()
