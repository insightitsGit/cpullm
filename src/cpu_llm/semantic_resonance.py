"""Read-only SUN bridge to the existing PrismResonance sentence-tag recall.

Never invoke the ordinary _resonate node: it ingests amplitudes. Reuse the
original scoped recall/hydration helper instead. Candidates are not proofs.
"""
from hashlib import sha256
from math import isfinite
from time import monotonic

from cpu_llm.access import source_allowed

MAX_INITIAL = 8
MAX_HOP = 4


def recall_for_sun(app, query, hits, *, allowed, as_of=None, prior=(), limit=MAX_INITIAL,
                   recall=None):
    """Preserve dense hits; add bounded, authorized, fresh resonance candidates.

    Prior rows suppress duplicate recalls across rounds, but are not returned
    again. Absence of the optional tag store is explicitly reported.
    """
    started = monotonic()
    report = dict(status="not_configured", query_sha256=sha256(query.encode()).hexdigest(),
                  sources=[], index_write=False, promotion="blocked")
    def finish(rows):
        report["recall_ms"] = round((monotonic()-started)*1000, 3)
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
                score=score, expanded=bool(tag.get("expanded")), shared_count=len(tag.get("shared") or [])))
            if len(added) >= min(limit, MAX_INITIAL):
                break
        report["status"] = "recalled" if added else "no_new_candidates"
        return finish([*hits, *added])
    except Exception as error:
        report.update(status="unavailable", error_kind=type(error).__name__, sources=[])
        return finish(hits)
