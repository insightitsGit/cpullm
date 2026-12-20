"""Read-only SUN bridge to PrismResonance sentence and vector-tag recall.

Never invoke the ordinary _resonate node: it ingests amplitudes. Reuse the
original scoped recall/hydration helper instead. Candidates are not proofs.
"""
from hashlib import sha256
from math import isfinite
from time import monotonic

from cpu_llm.access import source_allowed

MAX_INITIAL = 8
MAX_HOP = 4
MAX_LEDGER = 2
LEDGER_LOOKUP = 12


def recall_for_sun(app, query, hits, *, allowed, as_of=None, prior=(), limit=MAX_INITIAL,
                   recall=None, ledger_recall=None):
    """Preserve dense hits; add bounded, authorized, fresh resonance candidates.

    Prior rows suppress duplicate recalls across rounds, but are not returned
    again. Absence of the optional tag store is explicitly reported.
    """
    from cpu_llm.sun_deep_trace import lookup
    started = monotonic()
    report = dict(status="not_configured", query_sha256=sha256(query.encode()).hexdigest(),
                  sources=[], ledger_status="not_configured", ledger_overlap=0,
                  index_write=False, promotion="blocked")
    def finish(rows):
        report["recall_ms"] = round((monotonic()-started)*1000, 3)
        lookup("resonance_recall",query,rows,status=report["status"],ledger_status=report["ledger_status"])
        return rows, report

    hits = [r for r in hits if source_allowed(r.get("document_id", ""), allowed)]
    if as_of is not None:
        report["status"] = "historical_query"
        return finish(hits)
    if not getattr(app, "resonance_tags_enabled", False) or getattr(app, "resonance_tags", None) is None:
        return finish(hits)
    if limit <= 0:
        report["status"] = "row_budget"
        return finish(hits)
    seeds = {r["document_id"]: r for r in prior if source_allowed(r.get("document_id", ""), allowed)}
    seeds.update((r["document_id"], r) for r in hits)
    try:
        if recall is None:
            from cpu_llm.pipeline import _with_resonance_paragraphs
            recall = _with_resonance_paragraphs
        recalled = recall(app, query, list(seeds.values()), allowed=allowed)
        seen = set(seeds)
        added = []
        for r in recalled:
            doc, content = r.get("document_id"), r.get("chunk_text")
            tag = r.get("resonance_tag") or {}
            if (not isinstance(doc, str) or not isinstance(content, str) or not content
                    or doc in seen or not source_allowed(doc, allowed) or not tag):
                continue
            score = float(tag.get("score", 0))
            if not isfinite(score):
                continue
            seen.add(doc)
            added.append(r)
            report["sources"].append(dict(document_id=doc, source_sha256=sha256(content.encode()).hexdigest(),
                score=score, expanded=bool(tag.get("expanded")), shared_count=len(tag.get("shared") or []),
                kind="sentence_resonance"))
            if len(added) >= min(limit, MAX_INITIAL):
                break
        report["status"] = "recalled" if added else "no_new_candidates"
    except Exception as error:
        report.update(status="unavailable", error_kind=type(error).__name__, sources=[])
        added=[]
    # Consume the exact ingestion-time vector/word co-activation ledger as
    # a distinct read-only candidate lane. Keep sentence recall first; no
    # mutation of the ordinary resonance ranking state.
    if ledger_recall is None:
        ledger_recall=_ledger_candidates
    try:
        extra, status, overlap=ledger_recall(app,query,[*seeds.values(),*added],allowed=allowed)
        report.update(ledger_status=status,ledger_overlap=overlap)
        seen=set(seeds)|{r["document_id"] for r in added}
        for r in extra:
            doc,text=r.get("document_id"),r.get("chunk_text")
            if not isinstance(doc,str) or not isinstance(text,str) or not text or doc in seen or not source_allowed(doc,allowed):
                continue
            seen.add(doc)
            added.append(r)
            report["sources"].append(dict(document_id=doc,source_sha256=sha256(text.encode()).hexdigest(),
                kind="vector_word_coactivation"))
            if sum(ref["kind"]=="vector_word_coactivation" for ref in report["sources"])>=MAX_LEDGER:
                break
    except Exception as error:
        report.update(ledger_status="unavailable",ledger_error_kind=type(error).__name__)
    return finish([*hits,*added])


def _ledger_candidates(app,query,seeds,*,allowed):
    """Reuse the original word taxonomy lookup over registered vector tags.

    Article slugs come from already authorized seeds. Authorize exact IDs
    before loading current rows. Require a current query-word overlap so an
    old tag for a replaced chunk cannot alone nominate unrelated new text.
    """
    ledger=getattr(app,"resonance",None)
    word_tags=getattr(app,"word_tags",None)
    loader=getattr(getattr(app,"index",None),"current_chunks_by_ids",None)
    if ledger is None or not callable(getattr(ledger,"most_related",None)) or not isinstance(word_tags,dict) or not callable(loader):
        return [],"not_configured",0
    if not seeds:
        return [],"no_seed",0
    from cpu_llm.catalog import article_slug
    from cpu_llm.word_taxonomy import recall_document_ids
    from cpu_llm.channels import _content_words
    scoped=[r for r in seeds if source_allowed(r["document_id"],allowed)]
    slugs={article_slug(r["document_id"]) for r in scoped}
    if not slugs:
        return [],"no_seed",0
    found=recall_document_ids(ledger,word_tags,query,limit=LEDGER_LOOKUP,allowed_slugs=slugs,respect_title=False)
    have={r["document_id"] for r in scoped}
    ordered=list(dict.fromkeys(doc for doc in found if isinstance(doc,str) and source_allowed(doc,allowed)
                                and article_slug(doc) in slugs))
    overlap=sum(doc in have for doc in ordered)
    missing=[doc for doc in ordered if doc not in have]
    eligible=set(missing)
    rows={r["document_id"]:r for r in loader(missing) if r.get("document_id") in eligible
          and source_allowed(r["document_id"],allowed)} if missing else {}
    terms=set(_content_words(query))
    result=[]
    for doc in missing:
        row=rows.get(doc)
        if row is not None and "tensor_1024d" in row and terms.intersection(_content_words(row.get("chunk_text") or "")):
            result.append(dict(row,final_score=0.0))
        if len(result)>=MAX_LEDGER:
            break
    from cpu_llm.sun_deep_trace import lookup
    lookup("ledger_hydration",query,result,status="recalled" if result else "no_new_candidates",existing_overlap=overlap)
    return result,"recalled" if result else "no_new_candidates",overlap
