"""Opt-in request-local SUN diagnostics. No logging of raw query text, credentials,
external sinks, global state, or unauthorized source identifiers. Existing shadow
receipt validation remains the final boundary. Timings are observational only.
"""
from hashlib import sha256
from time import monotonic
from cpu_llm.access import source_allowed

MAX_EVENTS=64
MAX_SOURCES=40


def row_refs(rows,scope):
    refs=[]
    for r in rows:
        doc,text=r.get('document_id'),r.get('chunk_text')
        if isinstance(doc,str) and isinstance(text,str) and source_allowed(doc,scope):
            refs.append(dict(document_id=doc,source_sha256=sha256(text.encode()).hexdigest()))
        if len(refs)>=MAX_SOURCES:
            break
    return refs


class SemanticDiagnostics:
    def __init__(self):
        self.started=monotonic()
        self.events=[]
        self.omitted=0

    def emit(self,stage,**fields):
        if len(self.events)>=MAX_EVENTS:
            self.omitted+=1
            return
        self.events.append(dict(sequence=len(self.events),stage=stage,
                                elapsed_ms=round((monotonic()-self.started)*1000,3),**fields))

    def public(self):
        return dict(schema='sun-stage-trace-v1',promotion='blocked',index_write=False,
                    omitted_events=self.omitted,events=list(self.events))
