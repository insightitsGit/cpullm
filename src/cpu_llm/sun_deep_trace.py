"""Bounded, opt-in request-local observations; never a source of proof.

No duplicate search or node execution. Raw word visibility is a separate
research switch; general input strings are digests, not raw payloads.
"""
from contextvars import ContextVar
from functools import wraps
from hashlib import sha256
from math import isfinite
from time import monotonic
import os
import re
from cpu_llm.access import source_allowed

_ACTIVE=ContextVar('sun_deep_trace',default=None)
MAX_EVENTS=1024
MAX_WORD_EVENTS=640
MAX_PARSE_EVENTS=128
MAX_WORDS=128
MAX_ROWS=40
_WORD=re.compile(r"[A-Za-z0-9][A-Za-z0-9'-]*")


def digest(s):
    return sha256(s.encode()).hexdigest()


def active():
    return _ACTIVE.get()


def summary(value,depth=0):
    if value is None or type(value) in (bool,int):return value
    if type(value) is float:return value if isfinite(value) else None
    if isinstance(value,str):return dict(sha256=digest(value),length=len(value))
    if hasattr(value,'shape'):return dict(shape=list(value.shape),type=type(value).__name__)
    if depth>=3:return dict(type=type(value).__name__)
    if isinstance(value,(list,tuple)):
        return dict(count=len(value),items=[summary(v,depth+1) for v in value[:8]])
    if isinstance(value,dict):
        # Keys can themselves contain user data: only identifier-like payload
        # schema fields are shown. Arbitrary string values are always digests.
        return dict(count=len(value),fields={str(i):dict(key_sha256=digest(str(k)),value=summary(v,depth+1)) for i,(k,v) in enumerate(list(value.items())[:12])})
    return dict(type=type(value).__name__)


class DeepTrace:
    def __init__(self,scope,raw_words=False):
        self.scope=scope;self.raw_words=raw_words;self.events=[];self.omitted=0;self.started=monotonic();self.calls=0;self.word_events=0;self.parse_events=0;self.omitted_by_stage={}
    def emit(self,stage,**fields):
        word_stage=stage in {"word_taxonomy","resonance_word_call"}
        if len(self.events)>=MAX_EVENTS-(stage!="response_gate") or (word_stage and self.word_events>=MAX_WORD_EVENTS) or (stage=="dependency_parse" and self.parse_events>=MAX_PARSE_EVENTS):
            self.omitted+=1;self.omitted_by_stage[stage]=self.omitted_by_stage.get(stage,0)+1;return
        if word_stage:self.word_events+=1
        if stage=="dependency_parse":self.parse_events+=1
        self.events.append(dict(sequence=len(self.events),stage=stage,elapsed_ms=round((monotonic()-self.started)*1000,3),**fields))
    def word(self,word):
        return dict(word_sha256=digest(word),**({'word':word} if self.raw_words else {}))
    def refs(self,rows):
        refs=[]
        for row in rows:
            doc,text=row.get('document_id'),row.get('chunk_text')
            if isinstance(doc,str) and isinstance(text,str) and source_allowed(doc,self.scope):
                refs.append(dict(document_sha256=digest(doc),source_sha256=digest(text),rank=len(refs)+1,
                    **({'score':float(row['final_score'])} if type(row.get('final_score')) in (int,float) and isfinite(row['final_score']) else {})))
            if len(refs)>=MAX_ROWS:break
        return refs
    def retrieval(self,stage,query,rows,**meta):
        refs=self.refs(rows)
        terms=list(_WORD.finditer(query));matches=[]
        authorized=[r for r in rows if isinstance(r.get('document_id'),str) and source_allowed(r['document_id'],self.scope)][:MAX_ROWS]
        bags=[set(m[0].casefold() for m in _WORD.finditer(str(r.get('chunk_text','')))) for r in authorized]
        for m in terms[:MAX_WORDS]:
            word=m[0].casefold()
            matches.append(dict(**self.word(word),span=list(m.span()),lexical_overlap_ranks=[i+1 for i,b in enumerate(bags) if word in b]))
        self.emit(stage,query_sha256=digest(query),words=matches,omitted_words=max(0,len(terms)-MAX_WORDS),sources=refs,
                  attribution='observed lexical overlap, not vector contribution',**meta)
    def public(self):
        return dict(schema='sun-deep-trace-v1',promotion='blocked',index_write=False,raw_words=self.raw_words,events=self.events,omitted_events=self.omitted,omitted_by_stage=self.omitted_by_stage)


def traced_scenario(fn):
    @wraps(fn)
    def run(app,original,plan,context,options):
        if os.getenv('CPU_LLM_SEMANTIC_NODE')!='1' or os.getenv('CPU_LLM_SUN_DEEP_TRACE')!='1':
            return fn(app,original,plan,context,options)
        trace=DeepTrace(None if context is None else context.allowed_sources,os.getenv('CPU_LLM_SUN_TRACE_WORDS')=='1')
        token=_ACTIVE.set(trace)
        try:
            result=fn(app,original,plan,context,options)
            trace.emit('response_gate',status=result.get('answer_status'),proof_verified=bool((result.get('condition_binding') or {}).get('proof_verified')))
            result.setdefault('semantic_diagnostics',dict(schema='sun-stage-trace-v1',promotion='blocked',index_write=False,events=[],omitted_events=0))['deep_trace']=trace.public()
            return result
        finally:_ACTIVE.reset(token)
    return run


def lookup(stage,query,rows,**meta):
    trace=active()
    if trace is not None:trace.retrieval(stage,query,rows,**meta)


def event(stage,**fields):
    trace=active()
    if trace is not None:trace.emit(stage,**fields)


def word_event(word,status,*,docs=(),**meta):
    trace=active()
    if trace is not None:
        trace.emit('word_taxonomy',**trace.word(word),status=status,documents=[digest(d) for d in docs if isinstance(d,str) and source_allowed(d,trace.scope)][:MAX_ROWS],**meta)


def wrap_node(node):
    if active() is None:return node
    for mode in ('decide','embed'):
        method=getattr(node,mode)
        def wrap(method,mode):
            @wraps(method)
            def call(*args,**kw):
                trace=active()
                if trace is None:return method(*args,**kw)
                trace.calls+=1;cid=trace.calls;start=monotonic()
                trace.emit('node_call',call_id=cid,node=node.name,mode=mode,inputs={k:summary(v) for k,v in kw.items()},positional=summary(args))
                try:
                    result=method(*args,**kw)
                except Exception as error:
                    trace.emit('node_result',call_id=cid,node=node.name,status='error',error_kind=type(error).__name__);raise
                output=summary(getattr(result,"detail",result))
                trace.emit('node_result',call_id=cid,node=node.name,status='returned',output=output,
                           value=summary(getattr(result,'value',None)),label=summary(getattr(result,'label',None)),duration_ms=round((monotonic()-start)*1000,3))
                return result
            return call
        setattr(node,mode,wrap(method,mode))
    return node
