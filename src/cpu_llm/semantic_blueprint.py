"""Typed, source-scoped semantic shapes. Discovery is never admission.

The same deterministic projection is used at ingest and request time. It
reuses observed frames, foundation senses and the original spans; no parser,
model, external lookup or prompt persistence is introduced.
"""
import json
import os
import re
from hashlib import sha256
from functools import lru_cache
from pathlib import Path

FLAG="CPU_LLM_SUN_BLUEPRINT"
SCHEMA="sun-semantic-blueprint-v1"
MAX_OCCURRENCES=24
MAX_BINDINGS=8
MAX_MATCHES=24
MAX_LOOKUP=4
_WORD=re.compile(r"^[a-z0-9][a-z0-9 _:-]{0,119}$")
_REF=re.compile(r"^(?:i|me|we|us|you|he|she|him|her|they|them|it|my|your|our|his|their|this|that)\b",re.I)
_SCOPE=re.compile(r"\b(?:all|every|any|some|each|no|only|if|unless|except|and|or|not|never|can|could|may|might|must|should|will|would|before|after|when|while|until|intend|intends|want|wants|plan|plans)\b",re.I)
_KIN=re.compile(r"^(?:my|your|our|his|her|their) (?:mother|father|parent|sister|brother|friend|son|daughter|wife|husband)(?: [a-z-]+){0,2}$")
_PERSON={"i","me","we","us","you","he","she","him","her","person","people","mother","father","parent","friend","child","applicant","customer","employee","worker","doctor","teacher","student","patient","claimant","sender","recipient","driver","resident"}


def enabled():
    return os.getenv(FLAG)=="1" and os.getenv("CPU_LLM_LOGICAL_COMPILER")=="1"


def digest(value):
    return sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()


def text_hash(text):
    return sha256(text.encode()).hexdigest()


def norm(text):
    return " ".join(text.casefold().split())


@lru_cache(maxsize=1)
def taxonomy():
    raw=(Path(__file__).parent/"data"/"semantic_blueprint_types.json").read_bytes()
    p=json.loads(raw)
    if p["schema"]!="sun-blueprint-types-v1":raise ValueError("blueprint taxonomy schema")
    return p,text_hash(raw.decode())


def _span(text,start,end):
    return type(start) is int and type(end) is int and 0<=start<end<=len(text)


def _type(surface,store):
    p,_=taxonomy()
    phrase=re.sub(r"^(?:a|an|the|every|any|some|each) ","",norm(surface))
    kinds={}
    if phrase in _PERSON or _KIN.fullmatch(phrase):kinds["person"]="reviewed_role_lexeme"
    for kind,aliases in p["candidate_aliases"].items():
        if phrase in aliases:kinds[kind]="reviewed_type_alias"
    for sense in store.senses(phrase):
        key=sense["id"]
        if key in p["foundation_types"]:kinds.setdefault(key,"foundation_sense_candidate")
    if "country" in kinds and "place" in kinds:kinds.pop("place")
    # No statistical or spelling-based name->person inference.
    return [dict(type=k,basis=v,status="candidate_only") for k,v in sorted(kinds.items())]


def _binding(text,r,origin,store):
    a,b=r.get("start"),r.get("end");name=r.get("role")
    if not isinstance(name,str) or not _WORD.fullmatch(name) or not _span(text,a,b) or text[a:b]!=r.get("text"):return None
    surface=text[a:b];phrase=norm(surface);types=_type(surface,store)
    # IDs identify mentions, not cross-document entities, and never escape
    # their containing occurrence. Same normalized name is not coreference.
    return dict(role=name,start=a,end=b,text=surface,types=types,
                mention_id=digest([origin,a,b,surface]),status="unresolved_reference" if _REF.match(surface) else "literal_mention",
                reasoning_admission=False)


def _reviewed_roles(text,frame):
    # Locate exact observed atom endpoints only when unambiguous. Do not
    # invent spans for synthetic variables or normalized multiword values.
    out=[]
    for key,role in (("subject","nsubj"),("object","dobj")):
        value=frame.get(key)
        if not isinstance(value,str) or not value or value.startswith("@"):return []
        hits=list(re.finditer(r"(?<!\w)"+re.escape(value)+r"(?!\w)",frame["text"],re.I))
        if len(hits)!=1:return []
        a=frame["start"]+hits[0].start();b=frame["start"]+hits[0].end()
        out.append(dict(role=role,start=a,end=b,text=text[a:b]))
    return out


def _predicate(frame,bindings,store):
    lemma=frame["predicate"];roles={r["role"] for r in bindings}
    # Reviewed geographic lexical equivalence for discovery only; the
    # executable constructor below independently checks the exact surface.
    if lemma in {"live","reside","dwell","lives_in"} and "prep:in" in roles:return "lives_in"
    return lemma if _WORD.fullmatch(lemma) else ""


def _slot(predicate,role):
    if predicate=="lives_in":return {"nsubj":"resident","prep:in":"location","dobj":"location"}.get(role,role)
    if predicate in {"send","ship","deliver"}:
        return {"nsubj":"sender","dobj":"item","obj":"item","dative":"recipient","prep:from":"origin","prep:to":"destination"}.get(role,role)
    return {"obj":"dobj"}.get(role,role)


def project(text,frames,origin,store):
    """Lossless exact-span observations and reusable role/type signatures."""
    p,version=taxonomy();records=[];seen=set()
    # Exact explicit class assertions in the same text supply observed type
    # hints to other literal mentions. Never unify identities or promote a
    # new alias into the public foundation.
    witnesses={}
    for f in frames[:MAX_OCCURRENCES]:
        a,b=f.get("start"),f.get("end")
        if (f.get("origin")!=origin or f.get("representation")!="reviewed_atom" or
            f.get("predicate")!="is_a" or f.get("polarity")!="positive" or f.get("modality")!="asserted" or
            f.get("premises") or f.get("exceptions") or not _span(text,a,b) or text[a:b]!=f.get("text")):continue
        roles=_reviewed_roles(text,f)
        if len(roles)!=2 or _REF.match(roles[0]["text"]):continue
        # Only exact, independently reviewed source-style assertions.
        from cpu_llm.semantic_atoms import parse_atom
        parsed=parse_atom(f["text"].removesuffix("."))
        if not parsed or tuple(parsed["atom"])!=(f["subject"],"is_a",f["object"],False,"asserted"):continue
        known=_type(roles[1]["text"],store)
        if len(known)!=1:continue
        key=re.sub(r"^the ","",norm(roles[0]["text"]))
        witnesses.setdefault(key,[]).append(dict(type=known[0]["type"],start=a,end=b,span_sha256=text_hash(text[a:b])))

    for f in frames[:MAX_OCCURRENCES]:
        if f.get("origin")!=origin or f.get("reasoning_admission") is not False:continue
        a,b=f.get("start"),f.get("end")
        if not _span(text,a,b) or text[a:b]!=f.get("text"):continue
        if f.get("representation")=="dependency_candidate":
            ps,pe=f.get("predicate_start"),f.get("predicate_end")
            if not _span(text,ps,pe) or not a<=ps<pe<=b or f.get("predicate_dependency") in {"amod","acl","relcl"}:continue
            roles=list(f.get("roles",[]))
            # Existing modal IR explicitly identifies the syntactic subject
            # and action. Join only an exact action-head offset, never a
            # guessed coreference from a nearby sentence.
            from cpu_llm.compositional_semantics import parse_modal_surface
            modal=parse_modal_surface(text[a:b],question=text[a:b].endswith("?"))
            if modal and a+modal["action_span"][0]==ps and not any(r["role"] in {"nsubj","nsubjpass"} for r in roles):
                x,y=modal["subject_span"]
                if text[a+x:a+y]==modal["subject"]:
                    roles.append(dict(role="nsubj",start=a+x,end=a+y,text=modal["subject"]))
        elif f.get("representation")=="reviewed_atom":
            ps=pe=None;modal=None;roles=_reviewed_roles(text,f)
        else:continue
        if not 2<=len(roles)<=MAX_BINDINGS:continue
        bindings=[_binding(text,r,origin,store) for r in roles]
        if any(r is None or not a<=r["start"]<r["end"]<=b for r in bindings):continue
        pred=_predicate(f,bindings,store)
        if not pred:continue
        for r in bindings:
            r["slot"]=_slot(pred,r["role"])
            if r["status"]=="literal_mention" and re.sub(r"^the ","",norm(r["text"])) in witnesses:
                claims=witnesses[re.sub(r"^the ","",norm(r["text"]))]
                r["type_witnesses"]=claims[:8]
                existing={t["type"]:t for t in r["types"]}
                for claim in claims:existing.setdefault(claim["type"],dict(type=claim["type"],basis="same_text_class_assertion_candidate",status="candidate_only"))
                r["types"]=[existing[k] for k in sorted(existing)]

        if len({r["slot"] for r in bindings})!=len(bindings):continue
        bindings.sort(key=lambda r:r["slot"])
        slots=[dict(role=r["slot"],types=[t["type"] for t in r["types"]]) for r in bindings]
        # Unknown slots stay unknown. Scope is separate from the discovery
        # signature; match never implies compatible modality or proof.
        markers=[dict(text=m[0],start=a+m.start(),end=a+m.end()) for m in _SCOPE.finditer(text[a:b])][:32]
        qualifiers=[dict(text=q["text"],start=q["start"],end=q["end"],dependency=q.get("dependency","unknown"))
                    for q in f.get("qualifiers",[])[:24] if _span(text,q.get("start"),q.get("end")) and a<=q["start"]<q["end"]<=b and text[q["start"]:q["end"]]==q.get("text")]
        shape=dict(predicate=pred,slots=slots,modality=f.get("modality","unresolved"),
                   polarity=f.get("polarity","unresolved"),modal_operators=modal["operators"] if modal and a+modal["action_span"][0]==ps else [],scope_markers=[norm(m["text"]) for m in markers],
                   qualifier_roles=[(q["dependency"],norm(q["text"])) for q in qualifiers],representation=f["representation"])
        # JSON roundtrips must be identical.
        shape["qualifier_roles"]=[list(x) for x in shape["qualifier_roles"]]
        signature=digest(dict(predicate=pred,slots=slots,taxonomy=version,foundation=store.release))
        blueprint_id=digest(dict(shape=shape,taxonomy=version,foundation=store.release))
        roots=sorted({r["id"] for r in store.predicate_types(f["predicate"])})
        record=dict(blueprint_id=blueprint_id,signature=signature,shape=shape,bindings=bindings,foundation_predicate_candidates=roots,
                    origin=origin,start=a,end=b,predicate_span=[ps,pe] if ps is not None else None,
                    scope_observations=markers,qualifiers=qualifiers,reasoning_admission=False,status="candidate_only")
        record["occurrence_id"]=digest([text_hash(text),record])
        if record["occurrence_id"] not in seen:records.append(record);seen.add(record["occurrence_id"])
    return dict(schema=SCHEMA,taxonomy_release=version,foundation_release=store.release,
                source_sha256=text_hash(text),occurrences=records,reasoning_admission=False,promotion="blocked")


def _terms(record):
    return sorted({norm(b["text"]) for b in record["bindings"] if b["status"]=="literal_mention" and len(b["text"])<=120})


def align(a_records,b_records):
    """Rank same shape candidates; exact literal agreement is not identity."""
    matches=[]
    for a in a_records:
        for doc,b in b_records:
            if a["signature"]!=b["signature"]:continue
            aa={r["slot"]:r for r in a["bindings"]};bb={r["slot"]:r for r in b["bindings"]}
            exact=sorted(k for k in aa if aa[k]["status"]==bb[k]["status"]=="literal_mention" and norm(aa[k]["text"])==norm(bb[k]["text"]))
            different=sorted(k for k in aa if aa[k]["status"]==bb[k]["status"]=="literal_mention" and norm(aa[k]["text"])!=norm(bb[k]["text"]))
            matches.append(dict(query_occurrence=a["occurrence_id"],source_occurrence=b["occurrence_id"],document_id=doc,
                exact_surface_slots=exact,different_surface_slots=different,scope_shape_equal=a["blueprint_id"]==b["blueprint_id"],
                identity_merged=False,reasoning_admission=False))
    return sorted(matches,key=lambda x:(-len(x["exact_surface_slots"]),len(x["different_surface_slots"]),x["document_id"],x["source_occurrence"],x["query_occurrence"]))[:MAX_MATCHES]


def lookup_targets(records):
    out=[]
    for r in records:
        # Avoid generic predicate-only or untyped shape fanout. Exact term
        # agreement is used to refine, never to decide an identity.
        if not all(s["types"] for s in r["shape"]["slots"]):continue
        terms=_terms(r)
        if not terms:continue
        target=dict(kind="semantic_blueprint_lookup",signature=r["signature"],terms=terms,
                   query=" ".join([r["shape"]["predicate"].replace("_"," "),*terms])[:500],reasoning_admission=False)
        if target not in out:out.append(target)
        if len(out)>=2:break
    return out


def residence_atom(text,*,question,request,variable,identity,detail=None):
    """Narrow reviewed lossless geographic residence relation, not a type proof.

    Canonicalizes the existing geographic residence lexical senses ONLY with
    a supported country literal and exact complete subject/role coverage.
    The original source/rule is replayed by the existing compiler.
    """
    p,_=taxonomy()
    if question:
        m=re.fullmatch(r"(?i:does|do) (?P<subject>.+?) (?i:live|reside|dwell) (?i:in) (?P<place>[^.!?;:,]+)\?",text)
        neg=False
    else:
        m=re.fullmatch(r"(?P<subject>.+?) (?P<verb>(?i:lives?|resides?|dwells?|does not live|do not live|does not reside|do not reside|does not dwell|do not dwell)) (?i:in) (?P<place>[^.!?;:,]+)",text)
        neg=bool(m and " not " in m["verb"].casefold())
    if not m:return None
    place=norm(m["place"])
    if place=="country" or place not in p["candidate_aliases"]["country"]:return None
    # Preserve exact place literal (no UK/Germany equivalence or
    # automatic alias identity). The type is a lexical eligibility gate.
    subject=identity(m["subject"],request=request,variable=variable)
    if subject is None:return None
    if detail is not None:detail.update(reason="compiled_blueprint_residence",binding_kind="exact_subject_and_location",type_is_not_fact=True)
    return (subject,"lives_in","@name:"+place,neg,"asserted")


def contract_projection(question,scenario,qframes,sframes,sources,current,store):
    q=project(question,qframes,"query_goal",store)
    a=project(scenario,sframes,"user_assumption",store)
    b=[dict(document_id=s["document_id"],projection=project(current[s["document_id"]],s["frames"],"source_candidate",store)) for s in sources]
    b_records=[(s["document_id"],r) for s in b for r in s["projection"]["occurrences"]]
    query=q["occurrences"]+a["occurrences"]
    targets=lookup_targets(q["occurrences"])
    targets+= [x for x in lookup_targets(a["occurrences"]) if x not in targets][:max(0,2-len(targets))]
    references={}
    if os.getenv("CPU_LLM_SUN_BLUEPRINT_REFERENCES")=="1":
        # Candidate observations only: compare A mention spans, never choose
        # a referent from B or let a projected type license an executable atom.
        kin=[r for f in a["occurrences"] for r in f["bindings"]
             if _KIN.fullmatch(norm(r["text"]))]
        observations={}
        for projection in (a,q):
            for f in projection["occurrences"]:
                for r in f["bindings"]:
                    if norm(r["text"]) not in {"he","she","her","him"}:continue
                    candidates=sorted({k["mention_id"] for k in kin
                        if projection is q or k["end"]<=r["start"]})
                    observations[r["mention_id"]]=dict(mention_id=r["mention_id"],origin=f["origin"],
                        span=[r["start"],r["end"]],role=r["slot"],antecedent_candidates=candidates[:16],
                        status="candidate_only",reasoning_admission=False)
        references["reference_observations"]=list(observations.values())[:16]
    return dict(schema=SCHEMA,question=q,scenario=a,sources=b,alignments=align(query,b_records),
                search_targets=targets,**references,
                reasoning_admission=False,promotion="blocked",index_write=False)
