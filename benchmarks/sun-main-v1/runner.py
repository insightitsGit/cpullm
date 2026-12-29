"""Frozen paired Main-vs-SUN benchmark. Gold labels are evaluator-only."""
from __future__ import annotations
import json, os, sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

FLAGS = {
 "CPU_LLM_SEMANTIC_QUERY_GRAPH":"1", "CPU_LLM_CONDITION_BINDING":"1",
 "CPU_LLM_LOGICAL_COMPILER":"1", "CPU_LLM_SUN_RELATION_COMPILER":"1",
 "CPU_LLM_COMPOSITIONAL_COMPILER":"1", "CPU_LLM_CONTEXTUAL_LOGIC_BINDING":"1",
 "CPU_LLM_SUN_MODAL_BINDING":"1",
}
os.environ.update(FLAGS)
from cpu_llm.condition_binding import bind_conditions
from cpu_llm.logical_binding import bind_compiled
from cpu_llm.logical_compiler import source_compilation
from cpu_llm.semantic_foundation import interpret, relation_context
from cpu_llm.qualified_relations import extract_qualified
from cpu_llm.foundation_store import bundled_foundation
from cpu_llm.semantic_atoms import parse_goal, parse_clause, scenario_atoms, negate

FORMS = [
 ("causes","cause"),("enables","enable"),("prevents","prevent"),("requires","require"),
 ("depends on","depend on"),("reduces","reduce"),("increases","increase"),("constrains","constrain"),
 ("permits","permit"),("prohibits","prohibit"),("precedes","precede"),("follows","follow"),
 ("supports","support"),("contradicts","contradict"),("excludes","exclude"),("is a","is_a"),
 ("is part of","part_of"),("is inside","located_in"),("is greater than","greater_than"),("may cause","modal_may"),
]
DOMAINS=[("hydraulic pump","fluid stream","valve","sensor","relay"),("backup controller","data stream","switch","terminal","gateway")]
SENTINEL="The enclosure is intact."

def surfaces(form,domain):
 verb,base=form; subject,obj,*_=domain; noun="the "+subject
 if verb.startswith("is "): return f"{noun} {verb} {obj}",f"{noun} is not {verb[3:]} {obj}",f"Is {noun} {verb[3:]} {obj}?"
 if verb=="may cause": return f"{noun} may cause {obj}",f"{noun} may not cause {obj}",f"May {noun} cause {obj}?"
 return f"{noun} {verb} {obj}",f"{noun} does not {base} {obj}",f"Does {noun} {base} {obj}?"

def build_cases():
 cases=[]
 for form in FORMS:
  for domain in DOMAINS:
   pos,neg,q=surfaces(form,domain); _,_,ant,second,bridge=domain
   fact=f"the {ant} is ready"; negfact=f"the {ant} is not ready"
   secondfact=f"the {second} is active"; bridgefact=f"the {bridge} is stable"
   patterns=[
    ("direct",pos+".",SENTINEL,"yes"),
    ("negative",neg+".",SENTINEL,"no"),
    ("if_satisfied",f"{pos} if {fact}.",fact+". "+SENTINEL,"yes"),
    ("if_contradicted",f"{pos} if {fact}.",negfact+". "+SENTINEL,None),
    ("if_unknown",f"{pos} if {fact}.",SENTINEL,"conditional"),
    ("negative_conditional",f"{neg} if {fact}.",fact+". "+SENTINEL,"no"),
    ("leading_if",f"If {fact}, {pos}.",fact+". "+SENTINEL,"yes"),
    ("only_if_not_converse",f"{pos} only if {fact}.",fact+". "+SENTINEL,None),
    ("unless_explicit_opposite",f"{pos} unless {fact}.",negfact+". "+SENTINEL,"yes"),
    ("unless_defeated",f"{pos} unless {fact}.",fact+". "+SENTINEL,None),
    ("unless_unknown",f"{pos} unless {fact}.",SENTINEL,None),
    ("and_satisfied",f"{pos} if {fact} and {secondfact}.",fact+". "+secondfact+".","yes"),
    ("and_missing",f"{pos} if {fact} and {secondfact}.",fact+". "+SENTINEL,"conditional"),
    ("two_rule_chain",f"{pos} if {fact}. {fact} if {bridgefact}.",bridgefact+". "+SENTINEL,"yes"),
    ("contradiction",pos+". "+neg+".",SENTINEL,None),
   ]
   for pattern,source,scenario,expected in patterns:
    if form[1]=="modal_may": expected=None
    cases.append(dict(id=f"{form[1]}-{domain[0].replace(' ','-')}-{pattern}",family=form[1],
      domain=domain[0],pattern=pattern,question=q,source=source,scenario=scenario,expected=expected))
 return cases

def get_decision(r):
 d=r.get("decision")
 return d if d in {"yes","no","conditional"} else None

def build_language_cases():
 rule="If an applicant supports the project, that applicant is permitted to enable the transfer."
 question="Am I permitted to enable the transfer?"
 scenario="I am an applicant. I support the project."
 cases=[
  ("conditional_permission",rule,question,scenario,"yes"),
  ("missing_antecedent",rule,question,"I am an applicant. The casing is intact.","conditional"),
  ("negative_permission",rule.replace("is permitted","is not permitted"),question,scenario,"no"),
  ("ability_not_permission",rule,"Can I enable the transfer?",scenario,None),
  ("contradictory_source",rule+" "+rule.replace("is permitted","is not permitted"),question,scenario,None),
  ("contradictory_assumptions",rule,question,scenario+" I do not support the project.",None),
  ("unresolved_exception",rule+" This might not apply to everyone.",question,scenario,None),
  ("relative_clause_quantifier","Every applicant who supports the project is permitted to enable the transfer.",question,scenario,"yes"),
  ("named_identity","Every applicant who is registered is eligible.","Is my friend Annita eligible.","My friend Annita is an applicant. My friend Annita is registered.","yes"),
  ("named_identity_near_miss","Every applicant who is registered is eligible.","Is my friend Annita eligible.","My friend Anita is an applicant. My friend Anita is registered.",None),
  ("passive_role","The antenna was repaired by the technician.","Did the technician repair the antenna?","The casing is intact. The relay is active.","yes"),
  ("reversed_roles","The antenna was repaired by the technician.","Did the antenna repair the technician?","The casing is intact. The relay is active.",None),
  ("temporal_modifier","The technician repaired the antenna yesterday.","Did the technician repair the antenna?","The casing is intact. The relay is active.",None),
  ("permit_appeal","If an applicant holds the permit, that applicant is permitted to appeal the decision.","Am I permitted to appeal the decision?","I am an applicant. I hold the permit.","yes"),
 ]
 return [dict(id="nl-"+name,family="natural_language",pattern=name,question=q,source=s,scenario=sc,expected=e)
         for name,s,q,sc,e in cases]

def check_evidence(r,source):
 def check(e):
  if not isinstance(e,dict): return False
  group=e.get("structural_group") or {}
  spans=group.get("spans") or []
  if spans: return all(check(x) for x in spans)
  a,b=e.get("start"),e.get("end")
  digest=e.get("source_sha256",e.get("chunk_sha256"))
  return (type(a) is int and type(b) is int and 0<=a<b<=len(source)
          and source[a:b]==e.get("quote") and digest==sha256(source.encode()).hexdigest())
 return all(check(e) for e in (r.get("evidence") or []))

def run_b0(c):
 goal=parse_goal(c["question"])
 if goal is None: return dict(status="unsupported_goal",decision=None,proof_verified=False)
 for sentence in c["source"].split("."):
  atom=parse_clause(sentence.strip())
  if atom==goal: return dict(status="direct_match",decision="yes",proof_verified=True)
  if atom==negate(goal): return dict(status="direct_match",decision="no",proof_verified=True)
 return dict(status="no_direct_match",decision=None,proof_verified=False)

def run_main(store,c,doc):
 text=c["source"]; rows=[dict(document_id=doc,chunk_text=text,qualified_evidence=extract_qualified(doc,text,store))]
 profile=interpret(c["question"]+" "+c["scenario"],store)
 return bind_conditions(rows,relation_context(rows,profile),c["question"],c["scenario"])

def run_sun(store,c,doc,nlp):
 text=c["source"]; rows=[dict(document_id=doc,chunk_text=text)]
 graph=[dict(document_id=doc,source_sha256=sha256(text.encode()).hexdigest(),logical_compilation=source_compilation(text,nlp))]
 return bind_compiled(rows,graph,c["question"],c["scenario"],release=store.release,nlp=nlp)

def summarize(name,outs,cases,repeats):
 n=len(cases); exact=sum(o["decision"]==c["expected"] for o,c in zip(outs,cases))
 decidable=[(o,c) for o,c in zip(outs,cases) if c["expected"] is not None]
 abstain=[(o,c) for o,c in zip(outs,cases) if c["expected"] is None]
 proofs=[(o,c) for o,c in zip(outs,cases) if o["proof_verified"]]
 goodproof=sum(o["decision"]==c["expected"] and c["expected"] is not None for o,c in proofs)
 return dict(system=name,cases=n,exact_decision_accuracy=exact/n,
  coverage_on_decidable=sum(o["decision"] is not None for o,c in decidable)/len(decidable),
  proof_count=len(proofs),proof_soundness=goodproof/len(proofs) if proofs else None,
  proof_completeness=goodproof/len(decidable),false_positive_proofs=len(proofs)-goodproof,
  correct_abstentions=sum(o["decision"] is None for o,c in abstain),gold_abstentions=len(abstain),
  deterministic_repeats=n-repeats[name],repeat_mismatches=repeats[name])

def main():
 outdir=Path(sys.argv[1] if len(sys.argv)>1 else "artifacts/sun-main-v1"); outdir.mkdir(parents=True,exist_ok=True)
 cases=build_cases(); language_cases=build_language_cases()
 heldout_cases=json.loads(Path("benchmarks/sun-main-v1/heldout_nl_cases.json").read_text())["cases"]
 store=bundled_foundation(); nlp=None
 model=os.getenv("RESEARCH_SPACY_MODEL")
 if model:
  import spacy
  nlp=spacy.load(model)
 outputs={k:[] for k in ("B0","M","S")}; repeats=Counter(); critical=[]
 for i,c in enumerate(cases):
  doc=f"lab-p{i+1:04d}"
  for name,fn in (("B0",lambda:run_b0(c)),("M",lambda:run_main(store,c,doc)),("S",lambda:run_sun(store,c,doc,nlp))):
   try:
    r=dict(fn()); d=get_decision(r); proof=bool(r.get("proof_verified"))
    integrity=check_evidence(r,c["source"])
    repeated=dict(fn())
    current=(d,r.get("status"),proof,r.get("evidence") or [])
    replay=(get_decision(repeated),repeated.get("status"),bool(repeated.get("proof_verified")),repeated.get("evidence") or [])
    deterministic=current==replay
    if not deterministic: repeats[name]+=1
    if not integrity: critical.append(dict(case=c["id"],system=name,failure="evidence_integrity"))
    if proof and d!=c["expected"]: critical.append(dict(case=c["id"],system=name,failure="false_or_wrong_proof",expected=c["expected"],actual=d))
    outputs[name].append(dict(case_id=c["id"],decision=d,status=r.get("status"),proof_verified=proof,
      evidence=r.get("evidence") or [],evidence_integrity=integrity,repeat_deterministic=deterministic))
   except Exception as e:
    outputs[name].append(dict(case_id=c["id"],decision=None,status="runner_error",proof_verified=False,
      evidence_integrity=False,repeat_deterministic=False,error_kind=type(e).__name__))
    critical.append(dict(case=c["id"],system=name,failure="runner_error",error_kind=type(e).__name__))
 language_outputs={k:[] for k in ("B0","M","S")}; language_repeats=Counter()
 for i,c in enumerate(language_cases):
  doc=f"nl-p{i+1:04d}"
  for name,fn in (("B0",lambda:run_b0(c)),("M",lambda:run_main(store,c,doc)),("S",lambda:run_sun(store,c,doc,nlp))):
   try:
    r=dict(fn()); d=get_decision(r); proof=bool(r.get("proof_verified")); integrity=check_evidence(r,c["source"])
    repeated=dict(fn()); current=(d,r.get("status"),proof,r.get("evidence") or [])
    replay=(get_decision(repeated),repeated.get("status"),bool(repeated.get("proof_verified")),repeated.get("evidence") or [])
    deterministic=current==replay
    if not deterministic: language_repeats[name]+=1
    if not integrity: critical.append(dict(case=c["id"],system=name,failure="evidence_integrity"))
    if proof and d!=c["expected"]: critical.append(dict(case=c["id"],system=name,failure="false_or_wrong_proof",expected=c["expected"],actual=d))
    language_outputs[name].append(dict(case_id=c["id"],decision=d,status=r.get("status"),proof_verified=proof,
      evidence=r.get("evidence") or [],evidence_integrity=integrity,repeat_deterministic=deterministic))
   except Exception as e:
    language_outputs[name].append(dict(case_id=c["id"],decision=None,status="runner_error",proof_verified=False,
      evidence_integrity=False,repeat_deterministic=False,error_kind=type(e).__name__))
    critical.append(dict(case=c["id"],system=name,failure="runner_error",error_kind=type(e).__name__))
 heldout_outputs={k:[] for k in ("B0","M","S")}; heldout_repeats=Counter()
 for i,c in enumerate(heldout_cases):
  doc=f"held-p{i+1:04d}"
  for name,fn in (("B0",lambda:run_b0(c)),("M",lambda:run_main(store,c,doc)),("S",lambda:run_sun(store,c,doc,nlp))):
   try:
    r=dict(fn()); d=get_decision(r); proof=bool(r.get("proof_verified")); integrity=check_evidence(r,c["source"])
    repeated=dict(fn()); current=(d,r.get("status"),proof,r.get("evidence") or [])
    replay=(get_decision(repeated),repeated.get("status"),bool(repeated.get("proof_verified")),repeated.get("evidence") or [])
    deterministic=current==replay
    if not deterministic: heldout_repeats[name]+=1
    if not integrity: critical.append(dict(case=c["id"],system=name,failure="evidence_integrity"))
    if proof and d!=c["expected"]: critical.append(dict(case=c["id"],system=name,failure="false_or_wrong_proof",expected=c["expected"],actual=d))
    heldout_outputs[name].append(dict(case_id=c["id"],decision=d,status=r.get("status"),proof_verified=proof,
      evidence=r.get("evidence") or [],evidence_integrity=integrity,repeat_deterministic=deterministic))
   except Exception as e:
    heldout_outputs[name].append(dict(case_id=c["id"],decision=None,status="runner_error",proof_verified=False,
      evidence_integrity=False,repeat_deterministic=False,error_kind=type(e).__name__))
    critical.append(dict(case=c["id"],system=name,failure="runner_error",error_kind=type(e).__name__))
 heldout_summaries=[summarize(k,heldout_outputs[k],heldout_cases,heldout_repeats) for k in ("B0","M","S")]
 language_summaries=[summarize(k,language_outputs[k],language_cases,language_repeats) for k in ("B0","M","S")]
 summaries=[summarize(k,outputs[k],cases,repeats) for k in ("B0","M","S")]
 report=dict(schema="sun-main-competition-v1",benchmark="synthetic-ground-logic-600-plus-diagnostic-14-plus-frozen-challenge-40",case_count=len(cases)+len(language_cases)+len(heldout_cases),
  cohort_counts={"controlled_ground_logic":len(cases),"natural_language_diagnostic":len(language_cases),"frozen_natural_language_challenge":len(heldout_cases)},
  flags=FLAGS,summary=summaries,natural_language_summary=language_summaries,heldout_natural_language_summary=heldout_summaries,critical_failures=critical,
  limitations=["Controlled synthetic ground-rule cohort, not unrestricted natural-language understanding.",
   "M is Main's existing condition_binding path; S is SUN's logical compiler plus scoped proof replay.",
   "M and S share lower-level proof infrastructure; this measures incremental capability, not fully disjoint codebases.",
   "Frontier is excluded."],
  cases=[{**c,"results":{k:outputs[k][i] for k in ("B0","M","S")}} for i,c in enumerate(cases)],
  natural_language_cases=[{**c,"results":{k:language_outputs[k][i] for k in ("B0","M","S")}} for i,c in enumerate(language_cases)],
  heldout_natural_language_cases=[{**c,"results":{k:heldout_outputs[k][i] for k in ("B0","M","S")}} for i,c in enumerate(heldout_cases)])
 (outdir/"results.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
 lines=["# Main vs SUN competition results","",f"- Cases: **{len(cases)+len(language_cases)+len(heldout_cases)}**","- Primary comparison: Main (M) vs SUN (S)","- Frontier: excluded","","| System | Exact accuracy | Decidable coverage | Proof soundness | Proof completeness | False proofs | Repeat mismatches |","|---|---:|---:|---:|---:|---:|---:|"]
 for s in summaries:
  pct=lambda x:"n/a" if x is None else f"{100*x:.1f}%"
  lines.append(f"| {s['system']} | {pct(s['exact_decision_accuracy'])} | {pct(s['coverage_on_decidable'])} | {pct(s['proof_soundness'])} | {pct(s['proof_completeness'])} | {s['false_positive_proofs']} | {s['repeat_mismatches']} |")
 lines += ["","## Natural-language diagnostic cohort (14 cases)","",
  "| System | Exact accuracy | Decidable coverage | Proof soundness | Proof completeness | False proofs | Repeat mismatches |",
  "|---|---:|---:|---:|---:|---:|---:|"]
 for s in language_summaries:
  pct=lambda x:"n/a" if x is None else f"{100*x:.1f}%"
  lines.append(f"| {s['system']} | {pct(s['exact_decision_accuracy'])} | {pct(s['coverage_on_decidable'])} | {pct(s['proof_soundness'])} | {pct(s['proof_completeness'])} | {s['false_positive_proofs']} | {s['repeat_mismatches']} |")
 lines += ["","## Frozen natural-language challenge cohort (40 cases)","",
  "| System | Exact accuracy | Decidable coverage | Proof soundness | Proof completeness | False proofs | Repeat mismatches |",
  "|---|---:|---:|---:|---:|---:|---:|"]
 for s in heldout_summaries:
  pct=lambda x:"n/a" if x is None else f"{100*x:.1f}%"
  lines.append(f"| {s['system']} | {pct(s['exact_decision_accuracy'])} | {pct(s['coverage_on_decidable'])} | {pct(s['proof_soundness'])} | {pct(s['proof_completeness'])} | {s['false_positive_proofs']} | {s['repeat_mismatches']} |")
 lines += ["",f"Critical failures: **{len(critical)}**","",
  "The 600-case cohort is controlled synthetic logic. The 14-case cohort is diagnostic. The 40-case natural-language challenge is frozen and separately reported, but is still small and manually authored rather than a representative population benchmark. See results.json for per-case receipts."]
 (outdir/"summary.md").write_text("\n".join(lines)+"\n")
 print("\n".join(lines))
 if critical: print(json.dumps(critical[:25],indent=2)); return 2
 return 0
if __name__=="__main__": raise SystemExit(main())
