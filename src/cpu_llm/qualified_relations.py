"""Conservative source-relation candidates, never executable premises.

Keep the complete original predicate/argument surfaces and qualifications.
A syntactic candidate is not a validated entailment or a normative rule.
"""
import re
import os
from hashlib import sha256
from cpu_llm.semantic_atoms import GRAMMAR
from cpu_llm.semantic_query_graph import source_clause

# Explicit relation surfaces only; not a benchmark-specific vocabulary.
_SURFACES = {
    "requires": r"require(?:s|d)?|need(?:s|ed)?",
    "depends_on": r"depend(?:s|ed)? on",
    "prevents": r"prevent(?:s|ed)?",
    "reduces": r"reduce(?:s|d)?",
    "increases": r"increase(?:s|d)?",
    "enables": r"enable(?:s|d)?|allow(?:s|ed)?",
    "constrains": r"constrain(?:s|ed)?|limit(?:s|ed)?",
    "permits": r"permit(?:s|ted)?|authorize(?:s|d)?",
    "prohibits": r"prohibit(?:s|ed)?|forbid(?:s)?",
    "overrides": r"override(?:s)?",
    "excludes": r"exclude(?:s|d)?",
    "applies_to": r"appl(?:y|ies|ied) to",
    "precedes": r"precede(?:s|d)?",
    "follows": r"follow(?:s|ed)?",
    "supports": r"support(?:s|ed)?",
    "contradicts": r"contradict(?:s|ed)?",
    "part_of": r"(?:is|are|was|were) part of",
    "causes": r"cause(?:s|d)?",
}
_VERBS = "|".join(f"(?P<{key}>{value})" for key,value in _SURFACES.items())
_RELATION = re.compile(r"^(?P<subject>.+?)\s+(?:(?P<modal>must|shall|should|may|might|can|could|would|will|cannot|can't|does|do|did)\s+)?(?:(?P<neg>not|never)\s+)?(?P<verb>"+_VERBS+r")\s+(?P<object>.+)$",re.I)
_NORMATIVE = re.compile(r"^(?P<subject>.+?)\s+(?P<verb>must not|shall not|should not|must|shall|should|may not|may|cannot|can not|can't|can|could|is not allowed to|are not allowed to|is allowed to|are allowed to|does not have to|do not have to|has to|have to)\s+(?P<object>.+)$",re.I)
_QUALIFIER = re.compile(r"\b(only if|if|unless|except(?: when| where| if)?)\b",re.I)
_STOP = set("a an and are as at be been being but by can could did do does for from had has have how i in into is it its may me might must my not of on or our shall should that the their them these they this those to was we were what when where which who why will with would you your only if unless except".split())
_CUE = re.compile(r"\b(?:can|cannot|could|should|must|may|might|shall|will|would|eligible|eligibility|allowed|required|require|permission|condition|exception|unless|depends?|constraint|constraints|bottleneck|bottlenecks|limitation|limitations|effect|effects|cause|causes|why|prevent|increase|reduce|improve|support|contradict|before|after)\b",re.I)


def endpoint_terms(text):
    return sorted(set(re.findall(r"[a-z0-9][a-z0-9'-]{1,}", str(text).casefold())) - _STOP)


def query_profile(text, store):
    explicit = {p for p,pattern in _SURFACES.items() if re.search(r"\b(?:"+pattern+r")\b",text,re.I) or re.search(r"\b"+p+r"\b",text,re.I)}
    if not (explicit or _CUE.search(text) or re.search(r"\b(?:is|are|do|does|did|have|has)\b.*\?",text,re.I)):
        return {}
    terms=[t for t in endpoint_terms(text) if not any(re.fullmatch(pattern,t,re.I) for pattern in _SURFACES.values())]
    return {"terms":terms[:96],
            "predicates":[p for p in (*_SURFACES,"obligation","permission","capability","has_state","is_a","located_in","greater_than") if store.predicate(p)],
            "explicit_predicates":sorted(explicit)}


def extract_qualified(document_id, text, store, model_version=None):
    records=[]
    digest=sha256(text.encode()).hexdigest()
    # Exact spans; do not strip/normalize source text before provenance.
    for span in re.finditer(r"[^\n.!?]+(?:[.!?]+|$|(?=\n))",text):
        quote=span.group().strip()
        if not quote or len(quote)>1000 or quote.endswith("?") or re.search(r'["“”]|\b(?:claimed|allegedly|reportedly|rumou?r)\b',quote,re.I):
            continue
        start=span.start()+len(span.group())-len(span.group().lstrip())
        compiled=source_clause(quote,enhanced=os.getenv("CPU_LLM_SEMANTIC_QUERY_GRAPH")=="1")
        if compiled and store.predicate(compiled["root"]["predicate"]):
            root=compiled["root"]
            # Store the reviewed typed representation alongside the original
            # source; qualified relation itself stays a candidate.
            root_meta={k:v for k,v in root.items() if k!="atom"}
            qualification_text=[]
            if compiled["marker"]:
                qualifier=re.search(r"\b(only if|if|unless|except when)\b",quote,re.I)
                qualification_text=[dict(marker=compiled["marker"],text=quote[qualifier.start():].rstrip("."))]
            records.append(dict(document_id=document_id,**root_meta,qualifications=qualification_text,
                quote=quote,start=start,end=start+len(quote),source_sha256=digest,foundation_release=store.release,
                model_version=model_version,status="qualified_relation_candidate",reasoning_admission=False,
                binding=dict(grammar=GRAMMAR,head=list(compiled["head"]),premises=[list(a) for a in compiled["premises"]],
                    exceptions=[list(a) for a in compiled["exceptions"]])))
            if len(records)>=64:
                break
            continue
        body=quote.rstrip(".!").strip()
        qualifications=[]
        leading=_QUALIFIER.match(body)
        if leading:
            if "," not in body:
                continue
            clause,body=body.split(",",1)
            qualifications.append(dict(marker=leading[0].casefold(),text=clause.strip()))
            body=body.strip()
        trailing=_QUALIFIER.search(body)
        if trailing:
            # Preserve the entire remaining qualifier, including compound or
            # nested conditions. No attempted logical normalization.
            qualifications.append(dict(marker=trailing[0].casefold(),text=body[trailing.start():].strip()))
            body=body[:trailing.start()].rstrip(" ,;")
        from cpu_llm.compositional_semantics import enabled,parse_modal_surface
        modal_ir=parse_modal_surface(body) if enabled() else None
        match=_RELATION.fullmatch(body)
        if modal_ir and "necessity" in modal_ir["operators"]:
            subject,obj=modal_ir["subject"],modal_ir["action"]
            if store.predicate("obligation") and endpoint_terms(subject+" "+obj):
                ops=modal_ir["operators"]
                polarity="negative" if ops[0]=="not" else "unresolved" if "not" in ops else "positive"
                records.append(dict(document_id=document_id,subject=subject,predicate="obligation",object=obj,
                    predicate_surface=modal_ir["surface"],polarity=polarity,modality=":".join(ops),modal_operators=ops,
                    qualifications=qualifications,quote=quote,start=start,end=start+len(quote),source_sha256=digest,
                    foundation_release=store.release,model_version=model_version,status="qualified_relation_candidate",reasoning_admission=False))
            if len(records)>=64:break
            continue
        if match:
            predicate=next(p for p in _SURFACES if match[p])
            surface=match["verb"]
            modal=(match["modal"] or "").casefold()
            neg=bool(match["neg"]) or modal in {"cannot","can't"}
            modality=modal or "asserted"
            # Auxiliary 'does/do/did' is not a modal.
            if modality in {"does","do","did"}:
                modality="asserted"
        else:
            match=_NORMATIVE.fullmatch(body)
            if not match:
                continue
            surface=match["verb"]
            modality=surface.casefold()
            predicate=("obligation" if modality in {"must","must not","shall","shall not","should","should not","has to","have to","does not have to","do not have to"}
                       else "permission" if "allowed" in modality or modality in {"may","may not"} else "capability")
            neg="not" in modality or modality=="can't" or modality=="cannot"
        subject,obj=match["subject"].strip(),match["object"].strip()
        if not store.predicate(predicate) or not endpoint_terms(subject+" "+obj):
            continue
        if not subject or not obj or len(subject)>200 or len(obj)>400:
            continue
        records.append(dict(document_id=document_id,subject=subject,predicate=predicate,object=obj,
            predicate_surface=surface,polarity="negative" if neg else "positive",modality=modality,
            qualifications=qualifications,quote=quote,start=start,end=start+len(quote),source_sha256=digest,
            foundation_release=store.release,model_version=model_version,status="qualified_relation_candidate",
            reasoning_admission=False))
        if len(records)>=64:
            break
    return records


def valid_record(record, document_id, text, release=None):
    start,end=record.get("start"),record.get("end")
    return (record.get("document_id")==document_id and record.get("status")=="qualified_relation_candidate"
            and record.get("reasoning_admission") is False and (release is None or record.get("foundation_release")==release)
            and type(start) is int and type(end) is int and 0<=start<end<=len(text)
            and text[start:end]==record.get("quote") and sha256(text.encode()).hexdigest()==record.get("source_sha256"))


def relevance(record, profile):
    if record.get("predicate") not in profile.get("predicates", ()):
        return 0
    return len(set(profile.get("terms",())).intersection(endpoint_terms(record["subject"]+" "+record["object"])))

