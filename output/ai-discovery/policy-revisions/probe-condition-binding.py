"""Fresh native appliance replay of controlled, unseen ground-rule scenarios.

This is synthetic end-to-end integration, not the frozen natural QA dataset.
"""
import json
import os
from pathlib import Path


def main():
    from cpu_llm.access import CallerContext, source_allowed
    from cpu_llm.documents import SourceDocument
    from cpu_llm.pipeline import Appliance
    cases=[
        ("surge","The regulator enables discharge if the latch is secure.","Does the regulator enable discharge?","The latch is secure. The casing is intact.","yes"),
        ("denial","The monitor does not support transfer if the sensor is active.","Does the monitor support transfer?","The sensor is active. The casing is intact.","no"),
        ("necessity","The actuator causes rotation only if the coupling is stable.","Does the actuator cause rotation?","The coupling is stable. The casing is intact.",None),
        ("defeater","The pump enables flow unless the seal is damaged.","Does the pump enable flow?","The seal is not damaged. The casing is intact.","yes"),
        ("unknown","The pump permits flow unless the seal is damaged.","Does the pump permit flow?","The casing is intact. The enclosure is dry.",None),
        ("conjunction","The controller enables transfer if the link is ready and the terminal is active.","Does the controller enable transfer?","The link is ready. The terminal is active.","yes"),
        ("missing","The controller causes transfer if the link is ready and the terminal is active.","Does the controller cause transfer?","The link is ready. The casing is intact.",None),
        ("chain","The turbine causes rotation if the valve is open. The valve is open if the relay is active.","Does the turbine cause rotation?","The relay is active. The casing is intact.","yes"),
        ("direction","The seal prevents leakage.","Does leakage prevent the seal?","The casing is intact. The enclosure is dry.",None),
        ("modal","The clamp may cause vibration.","Does the clamp cause vibration?","The casing is intact. The enclosure is dry.",None),
        ("possible","The clamp may cause vibration.","May the clamp cause vibration?","The casing is intact. The enclosure is dry.","yes"),
        ("conflict","The fan causes cooling. The fan does not cause cooling.","Does the fan cause cooling?","The casing is intact. The enclosure is dry.",None),
        ("modifier","The high pressure causes vibration.","Does pressure cause vibration?","The casing is intact. The enclosure is dry.",None),
        ("taxonomy","The alloy is a metal if the sample is pure.","Is the alloy a metal?","The sample is pure. The casing is intact.","yes"),
        ("spatial","The cartridge is inside the chamber if the latch is secure.","Is the cartridge inside the chamber?","The latch is secure. The casing is intact.","yes"),
        ("contradicted","The bridge supports traffic if the deck is stable.","Does the bridge support traffic?","The deck is not stable. The enclosure is dry.",None),
    ]
    assert os.environ["CPU_LLM_FOUNDATION_MODE"]=="both"
    assert os.environ["CPU_LLM_CONDITION_BINDING"]=="1"
    out=Path("build/condition-binding-native")
    out.mkdir(parents=True,exist_ok=True)
    records=[]
    with Appliance(namespace="condition-binding-controlled",state_dir=out/"state",small_talk=False) as app:
        app.ingest([SourceDocument("binding-"+cid,(text,)) for cid,text,*_ in cases],consolidate="end")
        for cid,_,question,scenario,expected in cases:
            scope=frozenset({"binding-"+cid+"-p"})
            caller=CallerContext.make(app.tenant_id,"binding-controlled",scope)
            response=app.ask(f"Context:\n{scenario}\nQuestions:\n{question}",caller=caller)
            assert all(source_allowed(r["document_id"],scope) for r in response.get("passages",[]))
            binding=response.get("condition_binding") or {}
            decision=binding.get("decision") if binding.get("proof_verified") else None
            if decision:
                assert response["answer_status"]=="derived_inference" and response["answer_evidence"]
                assert all(source_allowed(r["document_id"],scope) for r in response["answer_evidence"])
            case=dict(id=cid,expected=expected,decision=decision,status=binding.get("status"),route=bool(response.get("scenario_context")),
                      correct=decision==expected,proof_verified=binding.get("proof_verified",False))
            records.append(case)
            print("BINDING_NATIVE_CASE="+json.dumps(case),flush=True)
            (out/"receipt.json").write_text(json.dumps(records,indent=2))
    print("BINDING_NATIVE_SUMMARY="+json.dumps(dict(cases=len(records),correct=sum(r["correct"] for r in records),
          verified=sum(r["proof_verified"] for r in records),wrong=sum(not r["correct"] for r in records))),flush=True)
    assert all(r["route"] and r["correct"] for r in records),records


if __name__=="__main__":
    main()
