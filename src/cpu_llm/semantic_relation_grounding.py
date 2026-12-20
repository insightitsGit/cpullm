"""Relation-first, role-local keyword fallback. Advisory only."""
import os,re
from hashlib import sha256
from cpu_llm.access import source_allowed

FLAG="CPU_LLM_RELATION_GROUNDING"
SCHEMA="sun-relation-grounding-v1"
_SAFE=re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _'-]{0,119}$")
_STOP={"the","a","an","my","our","your","his","her","their","its","this","that","these","those"}

def enabled():return os.getenv(FLAG)=="1"

def _span(text,part):
    a,b=part.get("start"),part.get("end")
    return type(a) is int and type(b) is int and 0<=a<b<=len(text) and text[a:b]==part.get("text")

def _norm(s):return " ".join(s.casefold().split())

def _roles(frame,text):
    if not _span(text,frame):return None
    p=frame.get("predicate")
    if not isinstance(p,str) or not _SAFE.fullmatch(p):return None
    if frame.get("representation")=="reviewed_atom":
        roles={k:frame[k] for k in ("subject","object") if isinstance(frame.get(k),str) and _SAFE.fullmatch(frame[k])}
        return (p,(),roles,frame.get("polarity"),frame.get("modality"))
    if frame.get("representation")!="dependency_candidate":return None
    roles={};particles=[]
    for r in frame.get("roles",[]):
        k,v=r.get("role"),r.get("text")
        if not isinstance(k,str) or not _span(text,r) or not frame["start"]<=r["start"]<r["end"]<=frame["end"]:return None
        if k=="prt":particles.append((r["start"],_norm(v)));continue
        if k not in {"nsubj","nsubjpass","dobj","obj","attr","acomp","dative"} and not k.startswith(("prep:","agent:")):continue
        if k in roles:return None
        if _SAFE.fullmatch(v):roles[k]=v
    return (p,tuple(v for _,v in sorted(particles)),roles,frame.get("polarity"),frame.get("modality"))

def _tokens(s):return set(re.findall(r"[a-z0-9'-]+",_norm(s)))-_STOP

def build(question,scenario,semantic,stored,rows,*,scope):
    current={};conflicts=set()
    for row in rows[:40]:
        doc,t=row.get("document_id"),row.get("chunk_text")
        if not isinstance(doc,str) or not isinstance(t,str) or not source_allowed(doc,scope):continue
        if doc in current and current[doc]!=t:conflicts.add(doc)
        current[doc]=t
    candidates=[];targets=[];seen=set()
    def order(c):
        return (c["status"]!="exact_role_candidate",-len(c["exact_roles"]),
                -sum(map(len,c["shared_role_keywords"].values())),c["document_id"],c["start"],c["query_span"])
    for a in (semantic or {}).get("frames",[])[:24]:
        if a.get("origin")!="query_goal":continue
        ar=_roles(a,question)
        if not ar or not ar[2]:continue
        for g in sorted(stored[:40],key=lambda g:str(g.get("document_id",""))):
            doc=g.get("document_id");txt=current.get(doc)
            if txt is None or doc in conflicts or g.get("source_sha256")!=sha256(txt.encode()).hexdigest():continue
            for b in g.get("frames",[])[:24]:
                br=_roles(b,txt)
                if not br or a.get("representation")!=b.get("representation") or ar[:2]!=br[:2]:continue
                if ar[3] not in (None,"unresolved") and br[3] not in (None,"unresolved",ar[3]):continue
                if ar[4] not in (None,"unresolved") and br[4] not in (None,"unresolved",ar[4]):continue
                shared={k:sorted(_tokens(v)&_tokens(br[2][k])) for k,v in ar[2].items() if k in br[2]}
                shared={k:v for k,v in shared.items() if v}
                if not shared:continue
                exact=sorted(k for k in shared if _norm(ar[2][k])==_norm(br[2][k]))
                complete=bool(ar[2]) and set(ar[2])==set(br[2])==set(exact)
                key=(a["start"],a["end"],doc,b["start"],b["end"],ar[0])
                if key in seen:continue
                seen.add(key)
                candidates.append(dict(document_id=doc,source_sha256=g["source_sha256"],
                    start=b["start"],end=b["end"],quote=b["text"],query_span=[a["start"],a["end"]],
                    predicate=ar[0],exact_roles=exact,shared_role_keywords=shared,
                    missing_or_different_roles=sorted(set(ar[2])-set(exact)),status="exact_role_candidate" if complete else "keyword_role_candidate",
                    reasoning_admission=False))
                if len(candidates)>=96:
                    candidates=sorted(candidates,key=order)[:24]
                if not complete:
                    # Use ONLY prompt-side values. B mismatch cannot choose identity.
                    query=" ".join([ar[0].replace("_"," "),*ar[1],*ar[2].values()])
                    if len(query)<=500 and query not in [t["query"] for t in targets]:
                        targets.append(dict(kind="relation_keyword_fallback",query=query,reasoning_admission=False))
    candidates.sort(key=order)
    # Strong exact candidates suppress keyword fallback for that cycle.
    if any(c["status"]=="exact_role_candidate" for c in candidates):targets=[]
    return dict(schema=SCHEMA,status="advisory_only",candidates=candidates[:24],search_targets=targets[:2],
                reasoning_admission=False,index_write=False,promotion="blocked")
