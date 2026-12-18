"""Focused parser-only diagnostic; no VectorPrism, model training, or labels.

Use the same frozen 24 question/scenario strings as the native replay.
This complements (does not replace) the native proof benchmark.
"""
import importlib.util
import json
import os
import re
from collections import Counter
from pathlib import Path

from cpu_llm.logical_compiler import compile_atom, compile_prompt, compile_rule

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("frozen_inputs",HERE/"probe-foundation-24.py")
frozen=importlib.util.module_from_spec(spec);spec.loader.exec_module(frozen)


def main():
    import spacy
    nlp=spacy.load(os.environ["RESEARCH_SPACY_MODEL"])
    out=Path("build/semantic-admission");out.mkdir(parents=True,exist_ok=True)
    records=[]
    examples=[
        ("I hold the permit.","event:hold:present","permit"),
        ("The engineer inspects the support.","event:inspect:present","support"),
        ("The analyst identifies the cause.","event:identify:present","cause"),
    ]
    for text,predicate,obj in examples:
        diagnostic={}
        atom=compile_atom(text,nlp,request=True,detail=diagnostic)
        tokens=[dict(text=t.text,pos=t.pos_,tag=t.tag_,dep=t.dep_,head=t.head.text) for t in nlp(text)]
        result=dict(text=text,tokens=tokens,atom=atom,diagnostic=diagnostic,
                    correct=bool(atom and atom[1]==predicate and atom[2]==obj and diagnostic.get("object_nominal_collision_recovered")))
        records.append(result)
        print("NOMINAL_ROLE_CASE="+json.dumps(result),flush=True)
    rule="If an applicant holds the permit, that applicant is permitted to appeal the decision."
    detail={};compiled=compile_rule(rule,nlp,detail=detail)
    print("NOMINAL_ROLE_RULE="+json.dumps(dict(rule=compiled,diagnostic=detail)),flush=True)
    (out/"nominal-role-receipt.json").write_text(json.dumps(dict(cases=records,rule=compiled,rule_diagnostic=detail),indent=2))
    ids=re.findall(r'^### A\d+\. (dev-\d+)$',frozen.ARTICLE.read_text(encoding="utf-8"),re.M)
    ref=json.loads(frozen.FROZEN.read_text(encoding="utf-8"))
    assert ids==[c["id"] for c in ref["cases"]] and len(ids)==24
    qs={q["id"]:q for q in frozen.fetch("dev.json",frozen.FILES["dev.json"],out)}
    cases=[];goals=Counter();candidates=Counter();clauses=Counter()
    for cid in ids:
        q=qs[cid]
        # Exactly the same question/scenario strings used by native replay.
        result=compile_prompt(q["question"],q["scenario"],nlp)
        row=dict(id=cid,goal_status=result["goal_status"],goal_diagnostic=result.get("goal_diagnostic"),
                 candidate_diagnostic=result.get("candidate_diagnostic"),admitted=len(result["assumptions"]),
                 blocked=len(result["blocked"]),scenario_rejections=result.get("scenario_rejection_counts"),
                 goal=result["goal"],candidate=result.get("goal_candidate"))
        cases.append(row);goals[row["goal_diagnostic"].get("reason","none")]+=1
        candidates[row["candidate_diagnostic"].get("reason","none")]+=1
        clauses.update(row["scenario_rejections"])
        print("PARSER_ADMISSION_CASE="+json.dumps(row),flush=True)
    summary=dict(questions=len(cases),ground_goals=sum(c["goal"] is not None for c in cases),
                 candidate_goals=sum(c["candidate"] is not None for c in cases),
                 admitted_assumptions=sum(c["admitted"] for c in cases),blocked_clauses=sum(c["blocked"] for c in cases),
                 goal_first_rejections=dict(goals),candidate_first_rejections=dict(candidates),scenario_first_rejections=dict(clauses))
    (out/"parser-receipt.json").write_text(json.dumps(dict(summary=summary,cases=cases),indent=2))
    print("PARSER_ADMISSION_SUMMARY="+json.dumps(summary),flush=True)
    assert all(r["correct"] for r in records) and compiled, "Nominal role collision not recovered"


if __name__=="__main__":
    main()
