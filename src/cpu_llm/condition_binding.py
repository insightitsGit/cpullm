"""Query-local bridge from stored source candidates to existing reasoning nodes.

Only the exact reviewed ground grammar is admitted. Nodes remain advisory;
a separate bounded replay validates the selected proof. No index writes.
"""
from collections import defaultdict
import os
from cpu_llm.semantic_query_graph import source_clause, prompt_graph
from cpu_llm.access import source_allowed
from cpu_llm.qualified_relations import valid_record
from cpu_llm.semantic_atoms import GRAMMAR, parse_clause, parse_goal, scenario_atoms, negate
from cpu_llm.source_ids import prefix_of, is_paragraph_id

MAX_RULES=64
MAX_DEPTH=8


def _receipt(status, **extra):
    return dict(schema="sfg-condition-binding-v1",status=status,proof_verified=False,decision=None,
                index_write=False,scope="retrieved_subset",**extra)


def _rule(record, rows, release, scope):
    doc=record.get("document_id")
    if doc not in rows or not source_allowed(doc,scope):
        return None
    if not valid_record(record,doc,rows[doc],release):
        return None
    before=rows[doc][:record["start"]].rstrip(" \t\r")
    if before and before[-1] not in ".!?\n":
        return None  # a cropped substring is not a complete source clause
    compiled=source_clause(record["quote"],enhanced=os.getenv("CPU_LLM_SEMANTIC_QUERY_GRAPH")=="1")
    stored=record.get("binding")
    if not compiled or not isinstance(stored,dict):
        return None
    root=compiled["root"]
    expected=dict(grammar=GRAMMAR,head=list(compiled["head"]),premises=[list(a) for a in compiled["premises"]],
                  exceptions=[list(a) for a in compiled["exceptions"]])
    if expected!=stored or any(record.get(k)!=root[k] for k in ("subject","predicate","object","polarity","modality","predicate_surface")):
        return None
    return dict(head=compiled["head"],premises=tuple(compiled["premises"]),exceptions=tuple(compiled["exceptions"]),
                source={k:record[k] for k in ("document_id","quote","start","end","source_sha256","foundation_release")})


def _relevant(rules, goal):
    # Backward dependency slice includes generators of opposite premises so
    # their contradictions cannot be ignored.
    targets={goal,negate(goal)}
    selected=[]
    for _ in range(len(rules)+1):
        fresh=[r for r in rules if r not in selected and r["head"] in targets]
        if not fresh:
            return selected
        selected.extend(fresh)
        for r in fresh:
            for a in r["premises"]:
                targets.update((a,negate(a)))
    return selected


def _closure(assumptions, rules):
    """Independent, bounded replay; never treat failure as negation."""
    known=set(assumptions)
    producers={}
    for _ in range(MAX_DEPTH):
        fresh={}
        for rule in rules:
            if rule["head"] not in known and all(a in known for a in rule["premises"]):
                fresh.setdefault(rule["head"],rule)
        if not fresh:
            return known,producers,False
        known.update(fresh)
        producers.update(fresh)
    incomplete=any(r["head"] not in known and all(a in known for a in r["premises"]) for r in rules)
    return known,producers,incomplete


def _verify_node_proof(detail, assumptions, rules, goal, expected):
    if detail.get("proved") is not expected or detail.get("goal")!=goal:
        return False
    if not expected:
        return True
    allowed={(r["premises"],r["head"]) for r in rules}
    facts=set(assumptions)
    for step in detail.get("proof",[]):
        premises=tuple(step["premises"])
        conclusion=step["conclusion"]
        if (premises,conclusion) not in allowed or not set(premises)<=facts:
            return False
        facts.add(conclusion)
    return goal in facts


def _proof(goal, producers, assumptions):
    selected=[]
    visiting=set()
    def visit(a):
        if a in assumptions:
            return True
        if a not in producers or a in visiting:
            return False
        visiting.add(a)
        r=producers[a]
        ok=all(visit(p) for p in r["premises"])
        visiting.remove(a)
        if ok and r not in selected:
            selected.append(r)
        return ok
    return selected if visit(goal) else []


def _condition_states(rule,known):
    return [dict(atom=a,status="conflicting" if a in known and negate(a) in known
            else "satisfied" if a in known else "contradicted" if negate(a) in known else "unknown")
            for a in rule["premises"]]


def bind_conditions(rows, packet, question, scenario, *, scope=None, node_get=None):
    """Use one authorized source's ground rules at a time. Never join distinct
    sources on shared surface labels without verified entity identity.
    """
    if os.getenv("CPU_LLM_SEMANTIC_QUERY_GRAPH")=="1":
        interpretation=prompt_graph(question,scenario)
        goal,assumed=interpretation["goal"],interpretation["assumptions"]
    else:
        goal=parse_goal(question)
        assumed=[] if scenario is None else scenario_atoms(scenario)
    if goal is None or assumed is None:
        return _receipt("unsupported_grammar",reason="goal or complete scenario is outside reviewed ground grammar")
    if goal[4]!="asserted":
        return _receipt("unsupported_modality",goal=goal,reason="modal negation scope and possible-world inputs require independent validation")
    if node_get is None:
        from cpu_llm.reasoning.registry import get
        node_get=get
    release=packet.get("foundation_release")
    if not release:
        return _receipt("no_foundation")
    assumptions={r["atom"] for r in assumed}
    if any(negate(a) in assumptions for a in assumptions):
        return _receipt("conflicting_assumptions",goal=goal,assumptions=assumed)
    # Duplicate active document IDs with differing text cannot be unified.
    by_id={}
    for row in rows:
        doc=row.get("document_id")
        if not doc or not source_allowed(doc,scope):
            continue
        chunk=str(row.get("chunk_text",""))
        if doc in by_id and by_id[doc]!=chunk:
            return _receipt("conflicting_source_versions",goal=goal)
        by_id[doc]=chunk
    records=packet.get("qualified_statements",[])
    if len(records)>MAX_RULES:
        return _receipt("budget_exhausted",goal=goal)
    groups=defaultdict(list)
    rejected=0
    for record in records:
        rule=_rule(record,by_id,release,scope)
        if rule is None:
            rejected+=1
            continue
        doc=rule["source"]["document_id"]
        key=prefix_of(doc) if is_paragraph_id(doc) else doc
        if rule not in groups[key]:
            groups[key].append(rule)
    common=dict(goal=goal,assumptions=assumed,candidate_count=len(records),
                admitted_candidate_count=sum(map(len,groups.values())),rejected_candidate_count=rejected)
    return evaluate_bound_groups(groups,goal,assumed,node_get,common)


def evaluate_bound_groups(groups,goal,assumed,node_get,common):
    """Existing node/independent replay engine shared by both compilers.
    Callers must independently validate and scope every input rule.
    """
    assumptions={r["atom"] for r in assumed}
    if any(negate(a) in assumptions for a in assumptions):
        return _receipt("conflicting_assumptions",**common)
    decisions=[]
    source_results=[]
    conflicts=False
    errors=False
    try:
        for key,rules in sorted(groups.items()):
            relevant=_relevant(rules,goal)
            if not relevant:
                continue
            known,producers,incomplete=_closure(assumptions,relevant)
            details=dict(source_scope=key,conditions=[dict(head=r["head"],source=r["source"],conditions=_condition_states(r,known)) for r in relevant])
            if incomplete:
                return _receipt("budget_exhausted",**common)
            if any(negate(a) in known for a in known):
                conflicts=True
                source_results.append(dict(details,status="conflicting"))
                continue
            node_rules=[(list(r["premises"]),r["head"]) for r in relevant]
            traces=[]
            for g in (goal,negate(goal)):
                result=node_get("deductive").decide(facts=sorted(assumptions),rules=node_rules,goal=g)
                if not _verify_node_proof(result.detail,assumptions,relevant,g,g in known):
                    errors=True
                    break
                traces.append(result.public())
            if errors:
                break
            verdict="yes" if goal in known else "no" if negate(goal) in known else None
            if verdict:
                proof=_proof(goal if verdict=="yes" else negate(goal),producers,assumptions)
                if not proof:
                    # An assumption alone is not indexed-source evidence.
                    source_results.append(dict(details,status="assumption_only",nodes=traces))
                    continue
                for rule in proof:
                    for ex in rule["exceptions"]:
                        if negate(ex) not in known or ex in known:
                            errors=True
                            break
                        # Explicit opposite evidence is mandatory, so the
                        # original default node cannot assume a missing defeater.
                        result=node_get("nonmonotonic").decide(prerequisite=negate(ex),
                            conclusion=rule["head"],facts=sorted(known),defeaters=[ex])
                        if result.detail.get("held") is not True:
                            errors=True
                            break
                        traces.append(result.public())
                if errors:
                    break
                decisions.append((verdict,proof))
                source_results.append(dict(details,status="verified",decision=verdict,nodes=traces))
            else:
                source_results.append(dict(details,status="unresolved",nodes=traces))
    except (ValueError,TypeError,KeyError,AttributeError,RuntimeError,ImportError):
        return _receipt("node_or_validation_error",**common)
    if errors:
        return _receipt("node_proof_mismatch",**common,source_results=source_results)
    if conflicts or len({d for d,_ in decisions})>1:
        return _receipt("conflicting",**common,source_results=source_results)
    if not decisions:
        return _receipt("unresolved",**common,source_results=source_results)
    verdict,proof=decisions[0]
    # Other existing nodes receive only applicable bound structures, not
    # similarity scores masquerading as physical weights or probabilities.
    advisory=[]
    try:
        causal=[r["head"] for r in proof if r["head"][1]=="causes" and not r["head"][3] and r["head"][4]=="asserted"]
        if causal:
            links=[(a[0],a[2],1.0) for a in causal]
            for a in causal:
                diagnostic=node_get("causal").decide(edges=links,cause=a[0],effect=a[2]).public()
                advisory.append(dict(diagnostic,basis="binary connectivity of bound source assertions, not causal identification or effect size"))
        for r in proof:
            if len(r["premises"])>1:
                diagnostic=node_get("compositional").decide(parts=[1.0]*len(r["premises"]),operator="and").public()
                advisory.append(dict(diagnostic,basis="conjunctive premise coverage, not truth probability"))
    except (ValueError,TypeError,KeyError,AttributeError,RuntimeError,ImportError):
        advisory.append(dict(status="unavailable",reason="optional node diagnostic failed"))
    evidence=[]
    for rule in proof:
        item=dict(rule["source"],span=rule["source"]["quote"])
        if item not in evidence:
            evidence.append(item)
    return dict(schema="sfg-condition-binding-v1",status="verified_under_assumptions",proof_verified=True,
                decision=verdict,conditional_on_user_scenario=bool(assumed),index_write=False,scope="retrieved_subset",
                **common,source_results=source_results,proof=proof,evidence=evidence,advisory_nodes=advisory)
