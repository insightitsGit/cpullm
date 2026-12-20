"""Replay only failed raw sentences; inspect STIR candidates separately from proof."""
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"src"))
from cpu_llm.sun_mrs_stir import classify_failure, spelling_candidates, project_segment
from cpu_llm.reasoning.registry import available, get
from cpu_llm.semantic_atoms import parse_clause, parse_goal
from spellchecker import SpellChecker

spec=importlib.util.spec_from_file_location("baseline",Path(__file__).with_name("probe-sun-mrs.py"))
baseline=importlib.util.module_from_spec(spec)
spec.loader.exec_module(baseline)


def fields(receipt):
    for case in receipt["cases"]:
        for name,f in case["group_a"].items():
            yield case["id"],"A_"+name,f,None
        for e in case["group_b"]:
            yield case["id"],"B_source",e["field"],dict(document_url=e["document_url"],evidence_sha256=e["evidence_sha256"],source_indices=e["source_indices"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    base=json.loads(args.receipt.read_text())
    assert base["schema"]=="sun-mrs-feasibility-v1" and base["proof_admissions"]==0
    assert len(base["cases"])==24 and base["summary"]["evidence_passages"]==22
    command=base["command"]
    assert baseline.file_sha(command[0])==base["ace_sha256"] and baseline.file_sha(command[2])==base["grammar_sha256"]
    high=[x.replace("=512","=1536") if x.startswith(("--max-chart","--max-unpack")) else x for x in command]
    dictionary=SpellChecker(distance=1)
    summary=Counter()
    out=dict(schema="sun-mrs-stir-shadow-v1",baseline_summary=base["summary"],
             baseline_sha256=baseline.file_sha(args.receipt),registered_nodes=available(),
             retry_command=high,retry_timeout=30,fields=[],proof_admissions=0)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    def save():args.out.write_text(json.dumps(out,ensure_ascii=False,indent=2))
    def process(row,origin):
        status=classify_failure(row)
        record=dict(raw_status=status,raw=project_segment(row,origin),retry=None,lexical_variants=[])
        summary["raw_"+status]+=1
        effective=row
        if status=="resource_limit":
            retry=baseline.parse({k:row[k] for k in ("raw","start","end","text","offset_map")},high,30)
            outcome=classify_failure(retry)
            record["retry"]=dict(receipt=retry,projection=project_segment(retry,origin))
            summary["resource_retry_"+outcome]+=1
            if outcome=="parsed":effective=retry
        if classify_failure(effective)=="no_parse":
            for variant in spelling_candidates(row,dictionary):
                trial=baseline.parse(variant,high,30)
                outcome=classify_failure(trial)
                record["lexical_variants"].append(dict(receipt=trial,projection=project_segment(trial,origin)))
                summary["lexical_variant_"+outcome]+=1
        summary["exact_replay_parsed"]+=classify_failure(effective)=="parsed"
        summary["candidate_only_recovery"]+=classify_failure(effective)!="parsed" and any(
            x["receipt"]["status"]=="parsed" for x in record["lexical_variants"])
        record["exact_replay_parsed"]=classify_failure(effective)=="parsed"
        return record
    for cid,origin,f,provenance in fields(base):
        records=[process(s,origin) for s in f["segments"]]
        complete=bool(records) and all(r["exact_replay_parsed"] for r in records)
        summary[origin+"_fields"]+=1
        summary[origin+"_complete"]+=complete
        for r in records:
            if r["raw_status"]!="parsed":
                print("SUN_STIR_RETRY="+json.dumps(dict(id=cid,origin=origin,raw=r["raw_status"],
                    retry=classify_failure(r["retry"]["receipt"]) if r["retry"] else None,
                    lexical=[dict(edit=x["receipt"]["normalization"],status=classify_failure(x["receipt"])) for x in r["lexical_variants"]])),flush=True)
        out["fields"].append(dict(id=cid,origin=origin,provenance=provenance,source_sha256=f["sha256"],
                                  complete=complete,segments=records))
        save()
    # Existing engine control, independently compiled strictly by existing grammar.
    # This is NOT direct MRS proof; no benchmark facts are supplied.
    source="The impact causes deformation."
    question="Does the impact cause deformation?"
    atom=parse_clause(source)
    goal=parse_goal(question)
    assert atom and goal and atom["head"]==goal and not atom["premises"]
    node=get("deductive")
    result=node.decide(facts=[atom["head"]],rules=[],goal=goal).public()
    missing=node.decide(facts=[],rules=[],goal=goal).public()
    assert result["detail"]["proved"] and not missing["detail"]["proved"]
    assert result["promotion"]=="blocked" and not result["index_write"]
    out["existing_node_control"]=dict(source=source,question=question,exact_compiler="semantic_atoms",
          result=result,missing=missing,mrs_admission=False)
    out["summary"]=dict(summary,executable_raw_goals=0,proof_admissions=0,semantic_accuracy="not_adjudicated")
    save()
    print("SUN_STIR_SUMMARY="+json.dumps(out["summary"]),flush=True)
    print("SUN_STIR_NODE_CONTROL="+json.dumps(dict(node=result["node"],proved=result["detail"]["proved"],missing_proved=missing["detail"]["proved"],registered=len(available()))),flush=True)

if __name__=="__main__":
    main()
