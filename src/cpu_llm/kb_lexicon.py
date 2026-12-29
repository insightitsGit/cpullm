"""Domain vocabulary observations in existing source graph payloads.

New terms are observations, not synonyms, rules, or executable predicates.
Read only current authorized chunks; no process-global learned dictionary.
"""
import os,re
from hashlib import sha256
from cpu_llm.access import source_allowed

SCHEMA='kb-lexicon-observations-v1'
MAX_TERMS=128
MAX_ACTIONS=24
MAX_MATCHES=24
_TOKEN=re.compile(r"[A-Za-z][A-Za-z0-9'-]{1,63}")


def enabled():return os.getenv('CPU_LLM_KB_LEXICON')=='1'


def _span(text,r):
    a,b=r.get('start'),r.get('end')
    return type(a) is int and type(b) is int and 0<=a<b<=len(text) and text[a:b]==r.get('text')


def observe(text,frames):
    """Use existing frames and exact tokens. No parser invocation or mutation."""
    terms=[];seen=set();actions=[]
    for m in _TOKEN.finditer(text):
        key=m[0].casefold()
        if key in seen:continue
        seen.add(key);terms.append(dict(key=key,text=m[0],start=m.start(),end=m.end()))
        if len(terms)>=MAX_TERMS:break
    for f in frames:
        if f.get('representation')!='dependency_candidate' or not _span(text,f):continue
        a,b=f.get('predicate_start'),f.get('predicate_end');lemma=f.get('predicate')
        if type(a) is not int or type(b) is not int or not f['start']<=a<b<=f['end'] or not isinstance(lemma,str) or not _TOKEN.fullmatch(lemma):continue
        roles=[]
        for r in f.get('roles',[]):
            if _span(text,r) and f['start']<=r['start']<r['end']<=f['end'] and isinstance(r.get('role'),str):
                roles.append(dict(role=r['role'],text=r['text'],start=r['start'],end=r['end']))
            if len(roles)>=8:break
        particles=[r['text'].casefold() for r in sorted(roles,key=lambda r:r['start']) if r['role']=='prt']
        actions.append(dict(lemma=lemma.casefold(),predicate=dict(text=text[a:b],start=a,end=b),particles=particles,roles=roles,context_span=[f['start'],f['end']],status='observed_usage',reasoning_admission=False))
        if len(actions)>=MAX_ACTIONS:break
    return dict(schema=SCHEMA,source_sha256=sha256(text.encode()).hexdigest(),terms=terms,actions=actions,reasoning_admission=False)


def lookup(question,scenario,semantic,stored,rows,*,scope):
    """Cross-reference observed A terms/roles with current B usage only.

    Shared spelling is not shared sense or referent identity. No admission.
    Exact chunk checks and deterministic source order are mandatory.
    """
    frames=(semantic or {}).get('frames',[])
    q=observe(question,[f for f in frames if f.get('origin')=='query_goal'])
    s=observe(scenario,[f for f in frames if f.get('origin')=='user_assumption'])
    terms={r['key'] for p in (q,s) for r in p['terms']}
    actions={(a['lemma'],tuple(a['particles'])) for p in (q,s) for a in p['actions']}
    by_id={};conflicts=set()
    for row in rows[:40]:
        doc,text=row.get('document_id'),row.get('chunk_text')
        if not isinstance(doc,str) or not isinstance(text,str) or not source_allowed(doc,scope):continue
        if doc in by_id and by_id[doc]!=text:conflicts.add(doc)
        by_id[doc]=text
    matches=[];seen=set();source_count=0
    for g in sorted(stored[:40],key=lambda g:str(g.get('document_id',''))):
        doc=g.get('document_id');text=by_id.get(doc);obs=g.get('kb_lexicon')
        if doc in seen or doc in conflicts or not isinstance(text,str) or not isinstance(obs,dict):continue
        digest=sha256(text.encode()).hexdigest()
        if g.get('source_sha256')!=digest or obs!=observe(text,g.get('frames',[])):continue
        seen.add(doc);source_count+=1
        matched_actions=[a for a in obs['actions'] if (a['lemma'],tuple(a['particles'])) in actions]
        matched_terms=[r for r in obs['terms'] if r['key'] in terms]
        if matched_actions or matched_terms:
            matches.append(dict(document_id=doc,source_sha256=digest,actions=matched_actions[:4],terms=matched_terms[:12],status='observed_usage_only',reasoning_admission=False))
        if len(matches)>=MAX_MATCHES:break
    return dict(schema=SCHEMA,status='observed_usage_only',sources=matches,source_count=source_count,promotion='blocked',index_write=False,reasoning_admission=False)
