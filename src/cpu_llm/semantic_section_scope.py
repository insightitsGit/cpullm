"""Bounded current-source sibling retrieval for unfinished list introducers.

Adjacency is a discovery hint, never a proof of list membership or direction.
"""
import re
import os
from hashlib import sha256
from cpu_llm.access import source_allowed
from cpu_llm.source_ids import prefix_of,is_paragraph_id

MAX_SIBLINGS=4


def hydrate_section_candidates(app,rows,*,allowed,as_of=None,limit=MAX_SIBLINGS,prior=()):
    report=dict(status="no_targets",sources=[],promotion="blocked",index_write=False)
    if as_of is not None:
        report["status"]="historical_query";return rows,report
    loader=getattr(getattr(app,"index",None),"current_chunks_by_ids",None)
    if not callable(loader):
        report["status"]="not_configured";return rows,report
    if limit<=0:
        report["status"]="row_budget";return rows,report
    seed={r["document_id"]:r for r in [*prior,*rows] if source_allowed(r.get("document_id",""),allowed)}
    wanted={};backward=set()
    from cpu_llm.sun_source_structure import enabled,previous,kind
    structural=enabled()
    for row in rows:
        doc,text=row.get("document_id",""),row.get("chunk_text","")
        # No guessing current correction versions. Only exact base IDs.
        if not source_allowed(doc,allowed) or not is_paragraph_id(doc) or not re.fullmatch(r".+-p[0-9]{4,}",doc) or not text.rstrip().endswith(":"):
            continue
        prefix=prefix_of(doc);digits=doc[len(prefix):];number=int(digits)
        count=2
        if os.getenv("CPU_LLM_SUN_BLUEPRINT_COMPOSITION")=="1":
            from cpu_llm.semantic_blueprint_composition import enabled as composition_enabled,count_header
            if composition_enabled():count=count_header(text) or 2
        for i in range(1,count+1):
            neighbor=prefix+str(number+i).zfill(len(digits))
            if neighbor not in seed and source_allowed(neighbor,allowed):
                wanted.setdefault(neighbor,doc)
            if len(wanted)>=min(limit,MAX_SIBLINGS):break
        if len(wanted)>=min(limit,MAX_SIBLINGS):break
    if structural:
        for row in rows:
            if len(wanted)>=min(limit,MAX_SIBLINGS):break
            doc,text=row.get("document_id",""),row.get("chunk_text","")
            if not source_allowed(doc,allowed) or kind(text) not in {"marked_item","unfinished_fragment"}:continue
            neighbor=previous(doc)
            if neighbor and neighbor not in seed and neighbor not in wanted and source_allowed(neighbor,allowed):
                wanted[neighbor]=doc;backward.add(neighbor)
    if not wanted:return rows,report
    try:
        by_id={}
        for row in loader(list(wanted)):
            doc=row.get("document_id")
            if doc in wanted and source_allowed(doc,allowed) and isinstance(row.get("chunk_text"),str):
                if doc in by_id and by_id[doc]["chunk_text"]!=row["chunk_text"]:
                    report["status"]="conflicting_source_version";return rows,report
                by_id[doc]=row
        added=[]
        for doc,anchor in wanted.items():
            if doc not in by_id:continue
            row=by_id[doc]
            if doc in backward and kind(row["chunk_text"])!="colon_introducer":continue
            added.append(dict(row,final_score=0.0,graph_evidence=[]))
            report["sources"].append(dict(document_id=doc,source_sha256=sha256(row["chunk_text"].encode()).hexdigest(),
                anchor_id=anchor,relation="preceding_introducer_candidate_not_asserted_list_membership" if doc in backward else "adjacent_candidate_not_asserted_list_membership"))
        report["status"]="hydrated" if added else "no_current_siblings"
        return [*rows,*added],report
    except Exception as error:
        report.update(status="unavailable",error_kind=type(error).__name__,sources=[])
        return rows,report
