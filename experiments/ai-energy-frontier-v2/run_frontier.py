#!/usr/bin/env python3
"""Run one immutable V2 Frontier pass against the reviewed multi-bucket cache.

Usage:
  python experiments/ai-energy-frontier-v2/run_frontier.py --run-id=r1
  python experiments/ai-energy-frontier-v2/run_frontier.py --run-id=r2
  python experiments/ai-energy-frontier-v2/run_frontier.py --run-id=r3
  python experiments/ai-energy-frontier-v2/run_frontier.py --run-id=r1 "Inference energy"

Each run gets its own copied corpus cache, output directory, namespace, and state.
The wrapper refuses to fall back to a one-query fetch or overwrite an earlier run.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE_TOPIC = "AI energy bottlenecks"
BASE_TAG = "ai-energy-v2"
BASE_OUT = ROOT / "output" / "open_problems" / f"frontier_{BASE_TOPIC.replace(' ', '_')[:40]}_{BASE_TAG}"
FIXTURE_OUT = ROOT / "experiments" / "ai-energy-frontier-v2" / "fixtures"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True, help="Unique immutable run suffix, e.g. r1")
    parser.add_argument("topic", nargs="?", default=BASE_TOPIC)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9-]{1,24}", args.run_id):
        parser.error("--run-id must contain only letters, digits, and hyphens (max 24 chars)")

    source_corpus = BASE_OUT / "corpus.json"
    source_manifest = BASE_OUT / "manifest.json"
    if not source_corpus.is_file() or not source_manifest.is_file():
        source_corpus = FIXTURE_OUT / "corpus.json"
        source_manifest = FIXTURE_OUT / "manifest.json"
    if not source_corpus.is_file() or not source_manifest.is_file():
        print("Missing V2 corpus cache or manifest. Run prepare_corpus.py first.", file=sys.stderr)
        return 2
    try:
        corpus = json.loads(source_corpus.read_text(encoding="utf-8"))
        manifest = json.loads(source_manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"Cannot read V2 corpus/manifest: {error}", file=sys.stderr)
        return 2
    if not isinstance(corpus, list) or not 80 <= len(corpus) <= 120:
        print(f"V2 corpus must contain 80–120 reviewed records; found {len(corpus) if isinstance(corpus, list) else 'invalid data'}.", file=sys.stderr)
        return 2
    if manifest.get("unique_documents") != len(corpus) or len(manifest.get("sources", [])) != len(corpus):
        print("Corpus/manifest counts differ. Update the manifest after every manual exclusion.", file=sys.stderr)
        return 2
    screening = manifest.get("screening") or {}
    if screening.get("retained_documents") != len(corpus):
        print("Corpus has not passed the auditable title/abstract screen. Run screen_corpus.py first.", file=sys.stderr)
        return 2
    if manifest.get("content_mode") != "title_and_abstract_only":
        print("Unexpected source content mode; refusing to run.", file=sys.stderr)
        return 2

    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
        capture_output=True, text=True
    ).stdout.strip()
    dirty = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, check=True,
        capture_output=True, text=True
    ).stdout.strip()
    if dirty:
        print("Working tree is not clean; commit or stash changes before a reproducible run.", file=sys.stderr)
        return 2

    tag = f"{BASE_TAG}-{args.run_id}"
    slug = args.topic.replace(" ", "_")[:40]
    out = ROOT / "output" / "open_problems" / f"frontier_{slug}_{tag}"
    if out.exists():
        print(f"Run directory already exists; refusing to overwrite: {out}", file=sys.stderr)
        return 2
    out.mkdir(parents=True)
    shutil.copy2(source_corpus, out / "corpus.json")
    shutil.copy2(source_manifest, out / "manifest.json")
    run_manifest = {
        "schema": "frontier-v2-run-manifest-v1",
        "run_id": tag,
        "topic": args.topic,
        "branch": "research/ai-energy-frontier-v2",
        "frontier_code_revision": revision,
        "sun_code_revision": revision,
        "corpus_records": len(corpus),
        "corpus_file_sha256": __import__("hashlib").sha256((out / "corpus.json").read_bytes()).hexdigest(),
        "source_manifest_sha256": __import__("hashlib").sha256((out / "manifest.json").read_bytes()).hexdigest(),
    }
    (out / "run_manifest.json").write_text(json.dumps(run_manifest, indent=2), encoding="utf-8")

    sys.path.insert(0, str(ROOT / "tools" / "research" / "open_problems"))
    import frontier_discovery

    # The runner must hit the copied cache. Query text is inert on a cache hit.
    sys.argv = [
        str(ROOT / "tools" / "research" / "open_problems" / "frontier_discovery.py"),
        args.topic,
        "all:AI AND all:energy",
        str(len(corpus)),
        "--arxiv",
        "--validation-topic=AI power GPU",
        f"--tag={tag}",
    ]
    frontier_discovery.main()
    gate_path = out / "gate.json"
    if not gate_path.is_file():
        print("Frontier runner did not produce a KB coverage gate.", file=sys.stderr)
        return 4
    gate = json.loads(gate_path.read_text(encoding="utf-8"))
    if not gate.get("pass"):
        print("KB coverage gate failed; Frontier was not executed. See " + str(gate_path), file=sys.stderr)
        return 3
    for required_output in ("frontier_raw.json", "source_chunks.json", "run_manifest.json", "manifest.json", "corpus.json"):
        if not (out / required_output).is_file():
            print(f"Frontier run is incomplete; missing {required_output}.", file=sys.stderr)
            return 4

    # Complete the research pipeline in one invocation: freeze the Frontier
    # receipt, then run the provenance-first SUN evaluator against the same
    # immutable run directory. The adapter is read-only and research-only.
    # Make the repository package import explicit when this file is run
    # directly by path (Python otherwise places only this script directory
    # at sys.path[0]).
    sys.path.insert(0, str(ROOT))
    from tools.research.open_problems import normalize_frontier_for_sun
    sys.argv = [
        "normalize_frontier_for_sun.py",
        "--run-dir",
        str(out),
    ]
    sun_status = normalize_frontier_for_sun.main()
    if sun_status != 0:
        print("Frontier completed, but SUN normalization failed. See the run artifacts above.", file=sys.stderr)
        return 5
    print("Frontier + SUN research evaluation completed. Review sun_evaluation_summary.json.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
