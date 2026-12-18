"""CPU-LLM policy for source grounded semantic foundation consumption.

The store is only data. Sense matching, exact source extraction, retrieval
hints and context assembly live here. Rules are templates, never premises.
"""
import os
import re
from hashlib import sha256
from cpu_llm.foundation_store import bundled_foundation

_UNSAFE = re.compile(r"\b(?:not|no|never|if|unless|may|might|could|would|should|allegedly|reportedly|claimed|denied|rumou?r)\b|n't|[\"“”]", re.I)
_PROPER = r"[A-Z][A-Za-z0-9'’.-]*(?: [A-Z][A-Za-z0-9'’.-]*){0,7}"
_TITLE = r"[A-Z][A-Za-z0-9'’:-]*(?: (?:[A-Z0-9][\w'’:-]*|of|the|and|in|a|to|for)){0,12}"
# Deliberately narrow direct assertions. Source context and orientation
# are explicit, not inferred from a possible role in the ontology.
_TEMPLATES = {
    "film_director": ("directed", re.compile(rf"(?P<work>{_TITLE}) is (?:a|an|the) (?:[\w-]+ ){{0,8}}(?:film|movie) directed by (?P<person>{_PROPER})")),
    "film_writer": ("authored", re.compile(rf"(?P<work>{_TITLE}) is (?:a|an|the) (?:[\w-]+ ){{0,8}}(?:film|movie) written by (?P<person>{_PROPER})")),
    "screenplay_credit": ("authored", re.compile(rf"(?:The )?[Ss]creenplay for (?P<work>{_TITLE}) was written by (?P<person>{_PROPER})")),
    "coordinated_credits": ("directed", re.compile(rf"(?P<work>{_TITLE}) is (?:a|an|the) (?:[\w-]+ ){{0,8}}(?:film|movie) directed by (?P<person>{_PROPER}) and written by (?P<writer>{_PROPER})")),
}
_REQUESTS = (
    ("directed", "object", re.compile(r"(?:who directed|who was the director of|who is the director of|who was the film director of|who was the movie director of) (?P<entity>.+)", re.I)),
    ("authored", "object", re.compile(r"(?:who wrote the screenplay for|who wrote|who was the writer of|who is the writer of|who was the screenwriter of) (?P<entity>.+)", re.I)),
)


def foundation_mode():
    mode = os.environ.get("CPU_LLM_FOUNDATION_MODE","off")
    if mode not in {"off","ingest","query","both"}:
        raise ValueError("Invalid CPU_LLM_FOUNDATION_MODE")
    return mode


def concept_candidates(text, store):
    words = re.findall(r"[\w'-]+", text.casefold())[:128]
    context = set(words)
    found = {}
    seen = set()
    for i in range(len(words)):
        for n in (3,2,1):
            alias = " ".join(words[i:i+n])
            if not alias or alias in seen:
                continue
            seen.add(alias)
            matches = store.senses(alias)
            compatible = [m for m in matches if not m.get("context") or context.intersection(m["context"])]
            for m in compatible:
                found[m["id"]] = dict(id=m["id"], alias=alias, status="candidate_sense" if len(compatible)>1 else "lexical_hint")
            if len(found) >= 32:
                return list(found.values())[:32]
    return list(found.values())


def source_claims(document_id, sentence, store):
    if _UNSAFE.search(sentence) or not sentence.rstrip().endswith("."):
        return []
    body = sentence.strip().rstrip(".")
    # Predicate records select known, reviewed-in-code source templates; data
    # cannot supply executable regex/code. No inference from mere cooccurrence.
    out = []
    for template, (relation, pattern) in _TEMPLATES.items():
        spec = store.predicate(relation)
        if not spec or template not in spec.get("extraction_templates",[]):
            continue
        match = pattern.fullmatch(body)
        if match:
            out.append(dict(subject=match["person"],relation=relation,object=match["work"],
                            document_id=document_id,sentence=sentence,template=template,status="source_stated"))
            if template == "coordinated_credits" and store.predicate("authored"):
                out.append(dict(subject=match["writer"],relation="authored",object=match["work"],
                                document_id=document_id,sentence=sentence,template=template,status="source_stated"))
    # Explicit physical impact, not an inference that the impact caused every
    # later state change. Keep agent, patient and separate state predicates.
    physical = re.fullmatch(r"(?P<agent>(?:(?:a|the) )?(?:(?:moving|stationary) )?(?:ball|box|block|object)) (?:hit|hits|struck|collided with) (?P<patient>(?:(?:a|the) )?(?:(?:moving|stationary) )?(?:ball|box|block|object))(?:, and (?P<changed>(?:the )?(?:ball|box|block|object)) began moving)?",body,re.I)
    if physical and store.predicate("impacts"):
        def entity(value):
            return re.sub(r"^(?:(?:a|the) )?(?:(?:moving|stationary) )?","",value,flags=re.I)
        agent,patient=entity(physical["agent"]),entity(physical["patient"])
        out.append(dict(subject=agent,relation="impacts",object=patient,document_id=document_id,
                        sentence=sentence,template="physical_impact",status="source_stated"))
        if physical["changed"] and entity(physical["changed"]).casefold()==patient.casefold() and store.predicate("changes_state"):
            out.append(dict(subject=patient,relation="changes_state",object="began moving",document_id=document_id,
                            sentence=sentence,template="explicit_motion_change",status="source_stated"))
    # Explicit positive structural dependency between two KNOWN entities, e.g.
    # "Index calculus requires point decomposition." Reviewed-in-code template:
    # both endpoints must resolve to a reviewed foundation concept, and the
    # predicate must authorize the template. Only affirmative forms match (the
    # _UNSAFE guard already dropped hedged/negated sentences); no orientation,
    # consequence, strength or proof is inferred -- it is binary source assertion.
    structural = re.fullmatch(
        r"(?P<subject>[A-Za-z][\w '’-]+?) (?P<verb>requires|needs|relies on|applies to|works over|reduces to|solves|recovers) (?:a |an |the )?(?P<object>[A-Za-z][\w '’-]+)",
        body, re.I)
    if structural:
        relation = {"requires":"requires","needs":"requires","relies on":"requires",
                    "applies to":"applies_to_field","works over":"applies_to_field",
                    "reduces to":"reduces_to","solves":"solves","recovers":"solves"}[structural["verb"].casefold()]
        spec = store.predicate(relation)
        subj, obj = structural["subject"].strip(), structural["object"].strip()
        if spec and "structural_dependency" in spec.get("extraction_templates", []) \
                and store.senses(subj.casefold()) and store.senses(obj.casefold()):
            out.append(dict(subject=subj, relation=relation, object=obj, document_id=document_id,
                            sentence=sentence, template="structural_dependency", status="source_stated"))
    return out


def interpret(text, store):
    result = dict(release=store.release, concepts=concept_candidates(text,store),
                  requested=None, variants=[], lookups=[], rule_candidates=[], status="hint_only")
    from cpu_llm.qualified_relations import query_profile
    result["qualified"] = query_profile(text,store)
    if _UNSAFE.search(text):
        result["status"]="guarded"
        return result
    for relation, direction, pattern in _REQUESTS:
        match=pattern.fullmatch(text.strip().rstrip("?.!"))
        if match and store.predicate(relation):
            entity=match["entity"].strip()
            if re.search(r"\b(?:it|they|them|and|or|that|this)\b",entity,re.I):
                return result
            result["requested"]=dict(relation=relation,direction=direction,entity=entity)
            spec=store.predicate(relation)
            result["variants"]=[text+" "+ " ".join(spec["aliases"][:3])]
            return result
    ids={c["id"] for c in result["concepts"] if c["status"]!="candidate_sense"}
    if "cause" in ids and ids.intersection({"physical_object","motion","impact","force","momentum","impulse"}):
        rules=store.rule_candidates(ids)
        result["rule_candidates"]=list(rules)
        if "motion" in ids or "impact" in ids:
            result["variants"]=[text+" impact contact force impulse momentum change"]
            # Exact physical participant lookups retrieve only source-backed
            # events. They are explanatory candidates, never a causes assertion.
            mentions=[c["alias"] for c in result["concepts"] if c["id"]=="physical_object" and c["alias"]!="object"]
            for entity in mentions[:2]:
                result["lookups"].extend([dict(relation="impacts",direction="object",entity=entity),
                                          dict(relation="changes_state",direction="subject",entity=entity)])
    return result


def claim_record(fact, text, store):
    """Sidecar source offsets are exact; absent span never becomes a premise."""
    start = text.find(fact.sentence)
    if start < 0:
        return None
    return dict(subject=fact.subject, predicate=fact.relation, object=fact.object,
                document_id=fact.document_id, quote=fact.sentence,
                start=start, end=start+len(fact.sentence),
                source_sha256=sha256(text.encode()).hexdigest(),
                foundation_release=store.release, status="source_stated")


def relation_context(hits, profile, allowed=None):
    """Authorized retrieved claims and optional unverified rule hints; no proof promotion."""
    from cpu_llm.access import source_allowed
    profile=profile or {}
    from cpu_llm.qualified_relations import valid_record
    statements=[]
    qualified=[]
    for row in hits:
        document_id=str(row.get("document_id",""))
        if not source_allowed(document_id,allowed):
            continue
        text=str(row.get("chunk_text",""))
        for record in row.get("qualified_evidence",[]):
            if valid_record(record,document_id,text,profile.get("release")):
                qualified.append(record)
        for fact in row.get("graph_evidence",[]):
            quote=fact.get("sentence","")
            start=text.find(quote) if quote else -1
            if start>=0 and fact.get("subject") and fact.get("relation") and fact.get("object"):
                statements.append(dict(subject=fact["subject"],predicate=fact["relation"],
                                       object=fact["object"],document_id=document_id,
                                       quote=quote,start=start,end=start+len(quote),status="source_stated"))
    return dict(schema="sfg-relation-context-v1",foundation_release=profile.get("release"),
                concepts=profile.get("concepts",[])[:32],rule_candidates=profile.get("rule_candidates",[])[:8],
                source_statements=statements[:24],qualified_statements=qualified[:24],candidate_hints=[],promotion="blocked")
