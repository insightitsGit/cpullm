#!/usr/bin/env python3
"""Run one V2 Frontier pass only against the reviewed multi-bucket cache.

The wrapper refuses to fall back to a one-query fetch. It requires the corpus
and manifest produced by prepare_corpus.py, checks their record counts, then
delegates ingestion and the existing coverage gate to frontier_discovery.py.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TOPIC = "AI energy bottlenecks"
TAG = "ai-energy-v2"
OUT = ROOT / "output" / "open_problems" / f"frontier_{TOPIC.replace(' ', '_')[:40]}_{TAG}"
CORPUS = OUT / "corpus.json"
MANIFEST = OUT / "manifest.json"


def main() -> int:
    if not CORPUS.is_file() or not MANIFEST.is_file():
        print("Missing V2 corpus cache or manifest. Run prepare_corpus.py first.", file=sys.stderr)
        return 2
    try:
        corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"Cannot read V2 corpus/manifest: {error}", file=sys.stderr)
        return 2
    if not isinstance(corpus, list) or not 80 <= len(corpus) <= 120:
        print(f"V2 corpus must contain 80–120 reviewed records; found {len(corpus) if isinstance(corpus, list) else 'invalid data'}.", file=sys.stderr)
        return 2
    if manifest.get("unique_documents") != len(corpus) or len(manifest.get("sources", [])) != len(corpus):
        print("Corpus/manifest counts differ. Update the manifest after every manual exclusion.", file=sys.stderr)
        return 2
    if manifest.get("content_mode") != "title_and_abstract_only":
        print("Unexpected source content mode; refusing to run.", file=sys.stderr)
        return 2

    sys.path.insert(0, str(ROOT / "tools" / "research" / "open_problems"))
    import frontier_discovery

    # A cache hit is mandatory. The query is intentionally inert when the
    # prepared corpus exists; n is set to the reviewed corpus count.
    sys.argv = [
        str(ROOT / "tools" / "research" / "open_problems" / "frontier_discovery.py"),
        TOPIC,
        "all:AI AND all:energy",
        str(len(corpus)),
        "--arxiv",
        f"--tag={TAG}",
    ]
    frontier_discovery.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
