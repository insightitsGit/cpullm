"""Fresh native appliance replay of compiler mechanisms, not ConditionalQA labels."""
import json
import os
from pathlib import Path


def main():
    from cpu_llm.access import CallerContext, source_allowed
    from cpu_llm.documents import SourceDocument
    from cpu_llm.pipeline import Appliance
    rule="If an applicant holds the permit, that applicant is permitted to appeal the decision."
    scenario="I am an applicant. I hold the permit."
    question="Am I permitted to appeal the decision?"
    context="The casing is intact. The relay is active."
    cases=[
        ("typed-permission",rule,question,scenario,"yes"),
        ("typed-denial",rule.replace("is permitted","is not permitted"),question,scenario,"no"),
        ("typed-conditional",rule,question,"I am an applicant. The casing is intact.","conditional"),
        ("typed-contradiction",rule,question,"I am an applicant. I do not hold the permit.",None),
        ("relative-permission","Every applicant who holds the permit is allowed to appeal the decision.",question,scenario,"yes"),
        ("open-past","The technician repaired the antenna.","Did the technician repair the antenna?",context,"yes"),
        ("open-passive","The antenna was repaired by the technician.","Did the technician repair the antenna?",context,"yes"),
        ("open-tense","The antenna was repaired by the technician.","Does the technician repair the antenna?",context,None),
        ("open-direction","The antenna was repaired by the technician.","Did the antenna repair the technician?",context,None),
        ("open-adjunct","The technician repaired the antenna yesterday.","Did the technician repair the antenna?",context,None),
        ("modal-ambiguity",rule,"Can I appeal the decision?",scenario,None),
        ("unbound-source","If you hold the permit, you are permitted to appeal the decision.",question,scenario,None),
        ("hidden-source-qualification",rule+" This might not apply to everyone.",question,scenario,None),
        ("unresolved-scenario",rule,question,scenario+" It might expire.",None),
        ("conflict",rule+" "+rule.replace("is permitted","is not permitted"),question,scenario,None),
        ("unrelated-identity",rule,question,"I am an applicant. The technician holds the permit.","conditional"),
    ]
    assert os.getenv("CPU_LLM_LOGICAL_COMPILER")=="1"
    assert os.getenv("RESEARCH_SPACY_MODEL")
    out=Path("build/logical-compiler-native");out.mkdir(parents=True,exist_ok=True)
    records=[]
    with Appliance(namespace="logical-compiler-controlled",state_dir=out/"state",small_talk=False) as app:
        app.ingest([SourceDocument("compiler-"+cid,(text,)) for cid,text,*_ in cases],consolidate="end")
        for cid,_,q,ctx,expected in cases:
            scope=frozenset({"compiler-"+cid+"-p"})
            caller=CallerContext.make(app.tenant_id,"compiler-controlled",scope)
            response=app.ask(f"Context:\n{ctx}\nQuestions:\n{q}",caller=caller)
            assert all(source_allowed(r["document_id"],scope) for r in response.get("passages",[]))
            binding=response.get("condition_binding") or {}
            logical=response.get("logical_compilation") or {}
            decision=binding.get("decision") if binding.get("proof_verified") else None
            if decision:
                assert response["answer_status"]=="derived_inference" and response["answer_evidence"]
                assert all(source_allowed(r["document_id"],scope) for r in response["answer_evidence"])
                if decision=="conditional":
                    assert binding["conditional_implication_only"] and binding["branches"]
            case=dict(id=cid,expected=expected,decision=decision,status=binding.get("status"),compiler_status=logical.get("status"),
                      diagnostics=logical.get("logical_compiler"),correct=decision==expected,verified=binding.get("proof_verified",False))
            records.append(case)
            print("LOGICAL_NATIVE_CASE="+json.dumps(case,default=str),flush=True)
            (out/"receipt.json").write_text(json.dumps(records,indent=2,default=str))
    print("LOGICAL_NATIVE_SUMMARY="+json.dumps(dict(cases=len(records),correct=sum(r["correct"] for r in records),
        verified=sum(r["verified"] for r in records),wrong=sum(not r["correct"] for r in records))),flush=True)
    assert all(r["correct"] and r["compiler_status"] is not None for r in records),records


if __name__=="__main__":
    main()
