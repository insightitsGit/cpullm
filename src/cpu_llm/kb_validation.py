"""Knowledge-base validation: is the stored corpus fit for the reasoning engines?

Frontier, Deepen and Invention read only what was ingested, so a bad knowledge base gives bad hypotheses: words
broken by PDF extraction become terms ("fine-tuni ng"), bibliographies and tables become relations, off-topic papers
become hubs, and duplicated chunks look like independent support. This module measures those problems
deterministically, per chunk and per document, and grades the knowledge base.

It never deletes or rewrites stored chunks. ``repair_text`` fixes only text-extraction breaks that the corpus itself
attests (the joined word occurs elsewhere in it); the appliance applies it before storage only when asked
(``ingest(..., validate="repair")``). Excluding a document is the owner's decision.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter, defaultdict
from typing import Any, Iterable, Mapping

SCHEMA = "kb-validation-v1"

# Integrity issues: the text itself is damaged. Noise issues: the text is intact but not prose the engines can use.
INTEGRITY = ("replacement_characters", "control_characters", "split_words", "hyphen_breaks", "merged_words",
             "spacing_diacritics")
NOISE = ("symbol_noise", "reference_list", "too_short", "duplicate")

_REPLACEMENT = re.compile("�")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SPACING = "¨´ˆ˜¸˚˙ˇ˘˝"
_SPACING_RE = re.compile(f"[{_SPACING}]")
# A mark inside a word ("na¨ıve", "K¨opf") is damage; a hat or tilde over a math symbol ("ˆx") is notation.
_IN_WORD_MARK = re.compile(f"[A-Za-z][{_SPACING}] ?[A-Za-z\u0131]")
# "SFTconsistently": an acronym glued to a lower-case word. "EILearn" (a capitalized name part) is not flagged.
_GLUED = re.compile(r"\b[A-Z]{2,}[a-z]{6,}\b|\b\d[A-Z][a-z]{3,}\b|\b[A-Za-z]{26,}\b")
_HYPHEN_BREAK = re.compile(r"\b([A-Za-z]{2,})-\s+([a-z]{2,})\b")
# Lookahead, so overlapping pairs are all seen ("the kno wledge": both "the kno" and "kno wledge").
_PAIR = re.compile(r"(?<!\w)(?=([a-z]{1,12}) ([a-z]{1,12})(?![\w-]))")
_CITATION = re.compile(r"\bet al\.|\(\d{4}[a-z]?\)|,\s*(?:19|20)\d{2}[a-z]?\.|\barXiv:\s*\d|\bdoi\b|\bpp\.\s*\d|"
                       r"\bIn Proceedings\b|\bProc\.\s|\bvol\.\s*\d|\bConference on\b|\bJournal of\b", re.I)
_WORD = re.compile(r"[a-z]+")
_COMMON_SHORT = frozenset("""a an as at be by do go he if in is it me my no of on or so to up us we am ok
    the and for are was not but all any can had her his its may new now one our out see she two use way who why
    yes yet off own put set too few far per via""".split())

_ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")

MIN_CHUNK_CHARS = 80
SYMBOL_SHARE = 0.35          # more than this share of non-space characters are not letters: a table or equations
REFERENCE_HITS = 10          # this many citation marks per 1,000 characters: a bibliography chunk (an introduction
                             # dense with "et al." stays below it)
UNREPAIRABLE = ("replacement_characters", "control_characters", "merged_words")
REPAIRABLE = ("split_words", "hyphen_breaks", "spacing_diacritics")


def vocabulary(texts: Iterable[str]) -> Counter:
    """Lower-case word counts over ``texts``: the evidence ``repair_text`` and the split-word check rely on."""
    counts: Counter = Counter()
    for text in texts:
        folded = _fold(text).casefold()
        counts.update(_WORD.findall(folded))
        # Adjacent pairs with a short part, so a fragment's own broken occurrences can be discounted.
        counts.update(f"{m.group(1)} {m.group(2)}" for m in _PAIR.finditer(folded)
                      if min(len(m.group(1)), len(m.group(2))) <= 4)
    return counts


def _fold(text: str) -> str:
    """NFKC (ligatures such as "ﬁ" become letters) and spacing diacritics dropped (a dotless i becomes i)."""
    return unicodedata.normalize("NFKC", _SPACING_RE.sub("", text)).replace("ı", "i")


def _split_word(left: str, right: str, vocab: Counter) -> bool:
    """True when "left right" is one word broken by extraction: the joined word is attested and a part is not."""
    if len(left) + len(right) < 5 or (left in _COMMON_SHORT and right in _COMMON_SHORT):
        return False
    joined = vocab.get(left + right, 0)
    if joined < 2:
        return False
    if min(len(left), len(right)) > 4:
        return False
    broken = vocab.get(f"{left} {right}", 0)
    alone = [vocab.get(part, 0) - broken for part in (left, right)]      # uses outside this broken pair
    allowed = max(1, joined // 10)
    if left in _COMMON_SHORT or right in _COMMON_SHORT:
        # "a bout": the common word is real, so the other part must be no word at all.
        other = alone[1] if left in _COMMON_SHORT else alone[0]
        return other <= 0
    return min(alone) <= allowed


def _hyphen_break(left: str, right: str, vocab: Counter) -> bool:
    return vocab.get((left + right).casefold(), 0) >= 2 and vocab.get(f"{left}-{right}".casefold(), 0) == 0


def chunk_issues(text: str, vocab: Counter | None = None) -> dict[str, list[str]]:
    """Issues found in one chunk, each with up to three examples. Empty when the chunk looks clean.

    Without ``vocab`` the corpus-attested checks (split words, hyphen breaks) are skipped.
    """
    issues: dict[str, list[str]] = {}

    def add(name: str, examples: Iterable[str]) -> None:
        found = list(dict.fromkeys(examples))
        if found:
            issues[name] = found[:3]

    add("replacement_characters", ["�"] * bool(_REPLACEMENT.search(text)))
    add("control_characters", [repr(c) for c in _CONTROL.findall(text)])
    add("spacing_diacritics", [text[max(0, m.start() - 3):m.end() + 3] for m in _IN_WORD_MARK.finditer(text)])
    add("merged_words", _GLUED.findall(text))
    if vocab is not None:
        folded = _fold(text)
        add("split_words", [f"{m.group(1)} {m.group(2)}" for m in _PAIR.finditer(folded.casefold())
                            if _split_word(m.group(1), m.group(2), vocab)])
        add("hyphen_breaks", [m.group(0) for m in _HYPHEN_BREAK.finditer(folded)
                              if _hyphen_break(m.group(1), m.group(2), vocab)])
    visible = [c for c in text if not c.isspace()]
    if visible and sum(not c.isalpha() for c in visible) / len(visible) > SYMBOL_SHARE:
        add("symbol_noise", [text.strip()[:60]])
    if len(_CITATION.findall(text)) * 1000 / max(len(text), 1) >= REFERENCE_HITS and len(text) >= 200:
        add("reference_list", [text.strip()[:60]])
    if len(text.strip()) < MIN_CHUNK_CHARS:
        add("too_short", [text.strip()[:60]])
    return issues


def repair_text(text: str, vocab: Counter) -> tuple[str, int]:
    """Fix extraction breaks the corpus attests. Returns (text, number of repairs).

    Ligatures and spacing diacritics are normalized; "catas- trophic" and "fine-tuni ng" are joined only when the
    joined word occurs elsewhere in ``vocab``. Nothing else is changed.
    """
    repairs = 0
    folded = _fold(text)
    if folded != text:
        repairs += 1

    def hyphen(match: re.Match) -> str:
        nonlocal repairs
        if _hyphen_break(match.group(1), match.group(2), vocab):
            repairs += 1
            return match.group(1) + match.group(2)
        return match.group(0)

    joined = _HYPHEN_BREAK.sub(hyphen, folded)
    # Pairs are matched on the lower-cased text (same offsets); the space inside an accepted pair is removed.
    drop, last = [], -1
    for match in _PAIR.finditer(joined.translate(_ASCII_LOWER)):     # length-preserving, unlike casefold
        start, space = match.start(), match.start() + len(match.group(1))
        if start > last and _split_word(match.group(1), match.group(2), vocab):
            drop.append(space)
            last = space + 1 + len(match.group(2))
    for space in reversed(drop):
        joined = joined[:space] + joined[space + 1:]
    return joined, repairs + len(drop)


def _document(document_id: str) -> str:
    from cpu_llm.frontier import source_of
    return re.sub(r"-p$", "", source_of(document_id))


def _topic_stems(topic: str | None) -> set[str]:
    if not topic:
        return set()
    from cpu_llm.frontier import _content, _tokens
    return set(_content(_tokens(topic)))


def _relation_yield(rows: list[Mapping[str, Any]], max_seconds: float) -> tuple[dict, dict, bool]:
    """Per document: relations the engines can read, and how many of their terms are too weak to anchor."""
    from cpu_llm.cycle_exploration import Budget
    from cpu_llm.frontier import FrontierLimits, build_graph, weak_term_reason

    budget = Budget(FrontierLimits(max_seconds=max_seconds))
    budget.counters = dict(rounds=0, candidates=0, edges=0, bytes=0)
    graph = build_graph(list(rows), budget)
    relations: Counter = Counter()
    weak: Counter = Counter()
    reasons: Counter = Counter()
    for edge in graph.edges.values():
        bad = [weak_term_reason(term) for term in (edge.subject, edge.object)]
        for document in dict.fromkeys(_document(p["document_id"]) for p in edge.proofs):
            relations[document] += 1
            if any(bad):
                weak[document] += 1
        reasons.update(reason for reason in bad if reason)
    return dict(relations=relations, weak=weak), dict(reasons), graph.complete


def validate_chunks(rows: Iterable[Mapping[str, Any]], *, topic: str | None = None, extract: bool = True,
                    max_seconds: float = 120.0) -> dict[str, Any]:
    """Validate ``rows`` (``document_id`` and ``chunk_text``) and grade the knowledge base.

    ``topic`` adds coverage: chunks and documents that never mention its content words. ``extract`` runs the
    Frontier relation reader to measure how much each document gives the engines (relations, weak terms).
    Deterministic; reads only what it is given.
    """
    rows = [dict(document_id=str(r["document_id"]), chunk_text=str(r.get("chunk_text") or "")) for r in rows]
    vocab = vocabulary(r["chunk_text"] for r in rows)
    stems = _topic_stems(topic)
    from cpu_llm.frontier import _content, _tokens

    per_doc: dict[str, dict[str, Any]] = defaultdict(lambda: dict(chunks=0, characters=0, issues=Counter(),
                                                                  examples={}, topic_chunks=0))
    seen_hash: dict[str, str] = {}
    totals: Counter = Counter()
    flagged_chunks = 0
    for row in rows:
        text = row["chunk_text"]
        doc = per_doc[_document(row["document_id"])]
        doc["chunks"] += 1
        doc["characters"] += len(text)
        issues = chunk_issues(text, vocab)
        digest = hashlib.sha256(" ".join(text.split()).casefold().encode()).hexdigest()
        if digest in seen_hash and len(text.strip()) >= MIN_CHUNK_CHARS:
            issues["duplicate"] = [seen_hash[digest]]
        seen_hash.setdefault(digest, row["document_id"])
        if stems and stems & set(_content(_tokens(text))):
            doc["topic_chunks"] += 1
        if issues:
            flagged_chunks += 1
        for name, examples in issues.items():
            doc["issues"][name] += 1
            totals[name] += 1
            doc["examples"].setdefault(name, examples[:2])

    yields, weak_reasons, extraction_complete = ({}, {}, None)
    if extract and rows:
        yields, weak_reasons, extraction_complete = _relation_yield(rows, max_seconds)

    documents = []
    for name, doc in sorted(per_doc.items()):
        chunks = doc["chunks"]
        integrity = sum(doc["issues"][k] for k in INTEGRITY)
        damaged = sum(doc["issues"][k] for k in UNREPAIRABLE)
        repairable = sum(doc["issues"][k] for k in REPAIRABLE)
        noise = sum(doc["issues"][k] for k in NOISE)
        reasons, verdict = [], "ok"
        relations = yields.get("relations", Counter()).get(name, 0) if yields else None
        weak = yields.get("weak", Counter()).get(name, 0) if yields else None
        if damaged / chunks >= 0.3:
            reasons.append(f"unrepairable characters or merged words in {damaged} of {chunks} chunks")
        if noise / chunks >= 0.6:
            reasons.append(f"tables, references or fragments in {noise} of {chunks} chunks")
        if doc["issues"]["duplicate"] == chunks:
            reasons.append("every chunk duplicates another document")
        if stems and doc["topic_chunks"] == 0:
            reasons.append("never mentions the topic")
        if reasons:
            verdict = "exclude_suggested"
        else:
            if repairable / chunks >= 0.05:
                reasons.append(f"repairable extraction breaks in {repairable} of {chunks} chunks")
            if damaged / chunks >= 0.1:
                reasons.append(f"unrepairable characters or merged words in {damaged} of {chunks} chunks")
            if noise / chunks >= 0.25:
                reasons.append(f"tables, references or fragments in {noise} of {chunks} chunks")
            if relations == 0:
                reasons.append("no relation the engines can read")
            elif relations and weak / relations >= 0.5:
                reasons.append(f"{weak} of {relations} relations have a term too weak to anchor a hypothesis")
            if stems and doc["topic_chunks"] / chunks < 0.1:
                reasons.append(f"mentions the topic in only {doc['topic_chunks']} of {chunks} chunks")
            verdict = "review" if reasons else "ok"
        documents.append(dict(document=name, verdict=verdict, reasons=reasons, chunks=chunks,
                              characters=doc["characters"], issues=dict(doc["issues"]), examples=doc["examples"],
                              topic_chunks=doc["topic_chunks"] if stems else None,
                              relations=relations, weak_relations=weak))

    verdicts = Counter(d["verdict"] for d in documents)
    total_docs = max(len(documents), 1)
    total_relations = sum(d["relations"] or 0 for d in documents) if yields else None
    total_weak = sum(d["weak_relations"] or 0 for d in documents) if yields else None
    clean_share = 1 - flagged_chunks / max(len(rows), 1)
    excluded_share = verdicts["exclude_suggested"] / total_docs
    weak_share = (total_weak / total_relations) if total_relations else None
    topic_share = (sum(1 for d in documents if d["topic_chunks"]) / total_docs) if stems else None
    grade = _grade(clean_share, excluded_share, weak_share, topic_share, total_relations)
    repairable = totals["split_words"] + totals["hyphen_breaks"] + totals["spacing_diacritics"]
    return dict(
        schema=SCHEMA, topic=topic, grade=grade, documents_checked=len(documents), chunks_checked=len(rows),
        verdicts=dict(verdicts), clean_chunk_share=round(clean_share, 3), issues=dict(totals),
        repairable_chunks=repairable,
        engine_readiness=dict(relations=total_relations, weak_relation_share=None if weak_share is None
                              else round(weak_share, 3), weak_term_reasons=weak_reasons,
                              extraction_complete=extraction_complete,
                              topic_document_share=None if topic_share is None else round(topic_share, 3)),
        documents=sorted(documents, key=lambda d: ({"exclude_suggested": 0, "review": 1, "ok": 2}[d["verdict"]],
                                                   d["document"])),
        advice=_advice(verdicts, totals, repairable, weak_share, topic_share),
        writes=False)


def _grade(clean, excluded, weak, topic, relations) -> str:
    """A: ready. B: usable, review the listed documents. C: results will be noisy. D: fix the corpus first."""
    if relations == 0 or clean < 0.5 or excluded >= 0.3 or (topic is not None and topic < 0.5):
        return "D"
    if clean < 0.7 or excluded >= 0.15 or (weak is not None and weak >= 0.5) or (topic is not None and topic < 0.7):
        return "C"
    if clean < 0.9 or excluded > 0 or (weak is not None and weak >= 0.3) or (topic is not None and topic < 0.9):
        return "B"
    return "A"


def _advice(verdicts, totals, repairable, weak, topic) -> list[str]:
    advice = []
    if verdicts.get("exclude_suggested"):
        advice.append(f"Review the {verdicts['exclude_suggested']} documents marked exclude_suggested; delete the "
                      "ones you agree with (delete_source) and re-run the validation.")
    if repairable:
        advice.append(f"{repairable} chunks have extraction breaks the corpus can repair; re-ingest those files "
                      'with validate="repair".')
    if totals.get("reference_list") or totals.get("symbol_noise"):
        advice.append("Bibliography and table chunks add citation and symbol noise; strip references before "
                      "ingesting, or ingest the paper body only.")
    if totals.get("duplicate"):
        advice.append("Duplicate chunks look like independent support; remove the duplicate copies.")
    if weak is not None and weak >= 0.3:
        advice.append("Many extracted relations have weak terms (fragments, generic nouns); full-text PDFs with "
                      "clean extraction or curated abstracts give the engines better terms.")
    if topic is not None and topic < 0.9:
        advice.append("Some documents never mention the topic; they can only add off-topic hubs.")
    return advice


def citation_warnings(hypotheses: list[dict], rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Mark hypotheses whose cited chunks have integrity or noise issues (in place); return a summary.

    Uses only the per-chunk checks (no corpus vocabulary), so it is cheap enough for every Frontier response.
    """
    text = {str(r["document_id"]): str(r.get("chunk_text") or "") for r in rows}
    cache: dict[str, dict] = {}
    by_issue: Counter = Counter()
    flagged = 0
    for item in hypotheses:
        warnings = set()
        for citation in item.get("citations") or ():
            chunk_id = str(citation.get("document_id") or "")
            if chunk_id not in cache:
                cache[chunk_id] = chunk_issues(text.get(chunk_id, ""), None) if chunk_id in text else {}
                by_issue.update(cache[chunk_id].keys())
            warnings.update(f"{chunk_id}: {name}" for name in cache[chunk_id])
        if warnings:
            item["source_warnings"] = sorted(warnings)
            flagged += 1
    return dict(checked_chunks=len(cache), flagged_chunks=sum(1 for v in cache.values() if v),
                flagged_hypotheses=flagged, by_issue=dict(by_issue))
