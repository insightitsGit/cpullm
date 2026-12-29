#!/usr/bin/env python3
"""Open-problem harvester — the SOURCE the discovery pipeline was missing.

Web search finds what EXISTS; it is blind to what is ABSENT. This tool instead harvests problems that
authors *explicitly declare unsolved*, which is a real source of "what is unresolved":

  listing   : arXiv papers whose TITLE announces open problems ("Open Problems in ...", "Open
              Questions", "Open Challenges") — survey/position papers that enumerate gaps.
  scan      : scan the abstracts returned by a query for explicit open-problem / future-work phrases
              and emit the matching sentences as candidate leads.
  futurework: fetch one paper's arXiv HTML and extract sentences near "future work" / "remains open".

Author-stated unsolved-ness is the right source signal (the one Gate-A pass we found — the Tsetlin
label-noise factorial — surfaced from an explicit "remains future work"). Candidates still go through
Gate A (verify still open) and prototyping; this only SOURCES them.

No API key. Generic User-Agent (no user identity ever sent). Read-only HTTP to arXiv.
"""
from __future__ import annotations
import argparse, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
import xml.etree.ElementTree as ET

ARXIV_API = "http://export.arxiv.org/api/query"
UA = "cpullm-research/1.0"
ATOM = {"a": "http://www.w3.org/2005/Atom"}

OPEN_PHRASES = [
    r"open problems?", r"open questions?", r"open challenges?", r"remains? (?:an? )?open",
    r"left open", r"we leave\b", r"leave[^.]{0,40}future work", r"future work",
    r"unresolved", r"unexplored", r"has not (?:yet )?been", r"have not (?:yet )?been",
    r"not yet been", r"remains? unclear", r"remains? poorly understood", r"still (?:an )?unknown",
    r"yet to be\b", r"little is known", r"an? important open", r"we do not (?:yet )?(?:know|understand)",
]
OPEN_RE = re.compile("|".join(OPEN_PHRASES), re.I)
# phrases that make a "future work" mention a REAL deferred problem, not boilerplate
STRONG_RE = re.compile(
    r"open problem|open question|remains? (?:an? )?open|left open|unresolved|"
    r"we leave|leave[^.]{0,40}future work|important open|has not (?:yet )?been|little is known",
    re.I)


def fetch(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def arxiv_query(search_query: str, max_results: int = 20, sort: str = "submittedDate") -> list[dict]:
    qs = urllib.parse.urlencode(dict(search_query=search_query, start=0, max_results=max_results,
                                     sortBy=sort, sortOrder="descending"))
    root = ET.fromstring(fetch(f"{ARXIV_API}?{qs}"))
    out = []
    for e in root.findall("a:entry", ATOM):
        gid = e.findtext("a:id", "", ATOM)
        out.append(dict(
            id=gid.rsplit("/", 1)[-1],
            title=" ".join((e.findtext("a:title", "", ATOM) or "").split()),
            summary=" ".join((e.findtext("a:summary", "", ATOM) or "").split()),
            published=e.findtext("a:published", "", ATOM)[:10],
        ))
    return out


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def mode_listing(category: str, max_results: int) -> list[dict]:
    q = f'cat:{category} AND (ti:"open problems" OR ti:"open questions" OR ti:"open challenges")'
    papers = arxiv_query(q, max_results)
    for p in papers:
        p["why"] = "title announces an open-problem enumeration"
    return papers


def mode_scan(query: str, max_results: int) -> list[dict]:
    leads = []
    for p in arxiv_query(query, max_results):
        for s in sentences(p["summary"]):
            if STRONG_RE.search(s):
                leads.append(dict(statement=s, title=p["title"], id=p["id"], published=p["published"]))
    return leads


def mode_futurework(arxiv_id: str) -> list[dict]:
    try:
        html = fetch(f"https://arxiv.org/html/{arxiv_id}").decode("utf-8", "ignore")
    except Exception as ex:
        return [dict(error=f"could not fetch HTML for {arxiv_id}: {ex}")]
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)
    leads = []
    for s in sentences(text):
        # full-text conclusions: use the BROAD set (bare "future work" is a real deferral here)
        if 40 <= len(s) <= 400 and OPEN_RE.search(s):
            leads.append(dict(statement=s, id=arxiv_id))
    # dedupe, cap
    seen, uniq = set(), []
    for l in leads:
        k = l["statement"][:120]
        if k not in seen:
            seen.add(k); uniq.append(l)
    return uniq[:40]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["listing", "scan", "futurework"], required=True)
    ap.add_argument("--category", default="cs.LG")
    ap.add_argument("--query", default='cat:cs.LG AND abs:"open problem"')
    ap.add_argument("--id", default=None)
    ap.add_argument("--max", type=int, default=25)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    if a.mode == "listing":
        res = mode_listing(a.category, a.max)
    elif a.mode == "scan":
        res = mode_scan(a.query, a.max)
    else:
        if not a.id:
            sys.exit("futurework mode needs --id <arxiv_id>")
        res = mode_futurework(a.id)

    print(json.dumps(res, indent=1, ensure_ascii=False)[:6000])
    print(f"\n[{a.mode}] {len(res)} items")
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(dict(mode=a.mode, query=a.query, category=a.category,
                                               id=a.id, harvested=res), indent=1, ensure_ascii=False))
        print("wrote", a.out)


if __name__ == "__main__":
    main()
