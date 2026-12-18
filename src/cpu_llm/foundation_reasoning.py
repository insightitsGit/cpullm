"""Adapter for the existing advisory conceptual nodes.

Only actual source assertions or explicitly supplied, independently validated
node-specific input may be projected to a method. The initial semantic seed
contains no calibrated distributions, observed prior cases, SCMs or approved
executable rules. Missing inputs must therefore be reported, not invented.
"""
from cpu_llm.reasoning.registry import available

_REQUIREMENTS = {
    "fuzzy":"qualified membership degrees",
    "probabilistic":"calibrated prior and likelihoods",
    "analogical":"role-aligned observed pairs and compatible vectors",
    "causal":"explicit directed causal statements",
    "counterfactual":"validated structural equations and an intervention",
    "compositional":"independently supported, compatible conjunctive statements",
    "deductive":"approved executable rules and established premises",
    "inductive":"independent observed instances with denominators",
    "abductive":"competing mechanisms with justified prior/coverage",
    "rough_set":"observed feature granules and a target",
    "evidential":"independent justified evidence masses",
    "case_based":"actual cases with outcome and compatible feature vectors",
    "argumentation":"explicit supporting and attacking claims",
    "modal":"explicit alternative worlds and truth assignments",
    "temporal":"source-supported intervals or trace",
    "spatial":"explicit region geometry",
    "nonmonotonic":"a reviewed default and known defeaters",
    "possibilistic":"source-supported possibility distribution",
}


def _key(value):
    return " ".join(str(value).casefold().split())


def evaluate_claim(subject, predicate, object_, packet, *, node_get=None, encode=None):
    """Run eligible existing nodes; a relation is not automatically an implication.

    The causal reading is binary assertion connectivity, not a physical
    strength, probability or proof. No source-stated role edge is a cause.
    """
    if node_get is None:
        from cpu_llm.reasoning.registry import get
        node_get=get
    statements=packet.get("source_statements",[])
    subjects = tuple(subject) if isinstance(subject,(list,tuple)) else (subject,)
    sources={_key(s) for s in subjects}
    source, target = _key(subjects[0]), _key(object_)
    pred=str(predicate)
    admissible=[s for s in statements if s.get("status")=="source_stated"
                and s.get("quote") and s.get("document_id")]
    matching=[s for s in admissible if s.get("predicate")==pred
              and _key(s.get("subject")) in sources and _key(s.get("object"))==target]
    readings={n:dict(node=n,status="not_applicable",value=None,reason="requires "+why)
              for n,why in _REQUIREMENTS.items()}
    def run(name, payload, label):
        try:
            result=node_get(name).decide(**payload)
            readings[name]=dict(node=name,status="applied",value=result.value,label=label,
                                claim_status="UNVERIFIED_HYPOTHESIS")
        except Exception as error:
            readings[name]=dict(node=name,status="error",value=None,reason=type(error).__name__)
    # Source coverage is a measured binary indicator, not membership in the
    # real-world class or general truth. Use it as a deliberately labeled
    # fuzzy evidence-coverage diagnostic for this specific claim.
    if matching:
        supported={_key(s["subject"]) for s in matching}
        degrees=[float(a in supported) for a in sorted(sources)]
        run("fuzzy",{"degrees":degrees},"source assertion coverage (not truth)")
        if len(sources)>1 and supported==sources:
            run("compositional",{"parts":degrees,"operator":"and"},
                "conjunctive source assertion coverage (not inferred relation)")
        peers=[s for s in admissible if s["predicate"]==pred
               and _key(s["subject"]) not in sources and _key(s["object"])!=target]
        if encode is not None and len(subjects)==1 and peers:
            try:
                pair=peers[0]
                a,b,c,d=encode([subjects[0],object_,pair["subject"],pair["object"]])
                run("analogical",dict(a=a,b=b,c=c,d=d),"role-aligned observed pairs; analogy is not proof")
            except Exception:
                pass
    if pred=="causes" and len(subjects)==1:
        links=[(_key(s["subject"]),_key(s["object"]),1.0) for s in admissible
               if s.get("predicate")=="causes"]
        if links:
            run("causal",{"edges":links,"cause":source,"effect":target},
                "binary connectivity of explicitly stated causal edges; not effect size or causal proof")
    # Qualified statements are visible to nodes but cannot be projected as
    # unconditional premises, weights, defaults or alternative worlds.
    qualified=[r for r in packet.get("qualified_statements",[]) if r.get("predicate")==pred
               and _key(r.get("subject")) in sources and _key(r.get("object"))==target
               and r.get("reasoning_admission") is False]
    if qualified:
        dependent={"deductive"}
        if any(r.get("qualifications") for r in qualified):
            dependent.add("nonmonotonic")
        if any(r.get("modality")!="asserted" for r in qualified):
            dependent.add("modal")
        if pred=="causes":
            dependent.add("causal")
        if pred in {"supports","contradicts"}:
            dependent.add("argumentation")
        if pred in {"precedes","follows"}:
            dependent.add("temporal")
        for name in dependent:
            if readings[name]["status"]=="not_applicable":
                readings[name].update(status="needs_input",reason="qualified source candidate present; requires "+_REQUIREMENTS[name])
    # Other methods require additional validated, method-specific data.
    # No draft seed rules or scores are repurposed as their required inputs.
    return dict(schema="sfg-reasoning-panel-v1",foundation_release=packet.get("foundation_release"),
                claim_status="UNVERIFIED_HYPOTHESIS",promotion="blocked",index_write=False,
                source_statements=matching,qualified_candidates=qualified[:24],rule_candidates=packet.get("rule_candidates",[])[:8],
                coverage=float(bool(matching)),
                nodes=[readings[n] for n in available()],
                not_applicable=sum(r["status"]=="not_applicable" for r in readings.values()))


def packet_for_rows(rows, store, query):
    """Build fresh typed claims from authorized source rows, bounded to query
    endpoints. Never use a supplied hypothesis as evidence."""
    from cpu_llm.knowledge_graph import extract_facts
    from cpu_llm.semantic_foundation import interpret, relation_context
    profile=interpret(query,store)
    from cpu_llm.qualified_relations import extract_qualified, relevance
    hits=[]
    terms=set(_key(query).split())-{"a","an","the","of","is","are","and","or","to","in","why","what","who","did"}
    for row in rows or ():
        text=str(row.get("chunk_text",""))
        if not terms.intersection(_key(text).split()):
            continue
        facts=extract_facts(row["document_id"],text,foundation=store)
        qualified=[r for r in extract_qualified(row["document_id"],text,store) if relevance(r,profile.get("qualified",{}))]
        if facts or qualified:
            hits.append(dict(row,qualified_evidence=qualified,graph_evidence=[dict(subject=f.subject,relation=f.relation,
                                                object=f.object,sentence=f.sentence) for f in facts]))
        if len(hits)>=24:
            break
    return relation_context(hits,profile)
