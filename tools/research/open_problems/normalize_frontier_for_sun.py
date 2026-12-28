#!/usr/bin/env python3
"""Normalize a frozen Frontier run and evaluate it with the narrow SUN v0 gate.

This script does not generate hypotheses or run the engine. It verifies that
raw Frontier citations resolve to the exact chunk bundle exported at ingestion,
then invokes the provenance-first adapter on every hypothesis.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
from tools.research.open_problems.frontier_sun_adapter import evaluate_candidate, snapshot_digest


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _scope_from_source(source: dict) -> dict:
    aliases = {
        "workload": ("workload", "workload_class"),
        "hardware": ("hardware_generation", "hardware"),
        "measurement_boundary": ("measurement_boundary", "power_boundary"),
        "evidence_class": ("evidence_class",),
        "time_window": ("time_window",),
    }
    scope = {}
    for target, keys in aliases.items():
        for key in keys:
            value = source.get(key)
            if value not in (None, ""):
                scope[target] = value
                break
    return scope


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True, type=Path)
    args = parser.parse_args()
    run_dir = args.run_dir.resolve()
    required = {
        "raw": run_dir / "frontier_raw.json",
        "chunks": run_dir / "source_chunks.json",
        "run": run_dir / "run_manifest.json",
        "sources": run_dir / "manifest.json",
    }
    missing = [str(path) for path in required.values() if not path.is_file()]
    if missing:
        print("Missing required frozen run artifacts: " + ", ".join(missing), file=sys.stderr)
        return 2

    raw = _read(required["raw"])
    bundle = _read(required["chunks"])
    run_manifest = _read(required["run"])
    source_manifest = _read(required["sources"])
    import hashlib
    if hashlib.sha256(required["sources"].read_bytes()).hexdigest() != run_manifest.get("source_manifest_sha256"):
        print("Source manifest hash does not match the immutable run manifest.", file=sys.stderr)
        return 2
    if hashlib.sha256((run_dir / "corpus.json").read_bytes()).hexdigest() != run_manifest.get("corpus_file_sha256"):
        print("Corpus cache hash does not match the immutable run manifest.", file=sys.stderr)
        return 2
    if bundle.get("schema") != "frontier-source-chunk-bundle-v1":
        print("Unexpected source chunk bundle schema.", file=sys.stderr)
        return 2
    chunks = bundle.get("chunks")
    if not isinstance(chunks, dict) or not chunks:
        print("Source chunk bundle is empty or malformed.", file=sys.stderr)
        return 2

    corpus = {}
    for chunk_id, row in chunks.items():
        if not isinstance(row, dict) or not isinstance(row.get("text"), str):
            print(f"Malformed chunk record: {chunk_id}", file=sys.stderr)
            return 2
        corpus[chunk_id] = row["text"]
        actual = hashlib.sha256(row["text"].encode("utf-8")).hexdigest()
        if row.get("chunk_sha256") != actual:
            print(f"Chunk bundle hash mismatch: {chunk_id}", file=sys.stderr)
            return 2

    snapshot = snapshot_digest(corpus)
    frontier = raw.get("frontier") or {}
    if not isinstance(frontier, dict) or frontier.get("index_write") is not False:
        print("Frontier receipt missing its no-index-write guarantee.", file=sys.stderr)
        return 2
    hypotheses = frontier.get("hypotheses") or []
    if not isinstance(hypotheses, list) or not hypotheses:
        print("No Frontier hypotheses found in the frozen receipt.", file=sys.stderr)
        return 2

    source_by_id = {}
    for source in source_manifest.get("sources", []):
        arxiv_id = source.get("arxiv_id")
        if arxiv_id:
            source_by_id[f"pmid{arxiv_id.replace('.', '_')}"] = source

    results = []
    for hypothesis in hypotheses:
        citations = hypothesis.get("citations") or []
        evidence = []
        for citation in citations:
            doc_id = citation.get("document_id")
            chunk = chunks.get(doc_id)
            if chunk is None:
                evidence.append(dict(citation))
                continue
            source_meta = source_by_id.get(chunk.get("source_id"), {})
            evidence.append({
                "document_id": doc_id,
                "quote": citation.get("quote"),
                "start": citation.get("start"),
                "end": citation.get("end"),
                "chunk_sha256": citation.get("chunk_sha256"),
                "scope": _scope_from_source(source_meta),
            })

        candidate = {
            "run_id": run_manifest.get("run_id"),
            "frontier_code_revision": run_manifest.get("frontier_code_revision"),
            "sun_code_revision": run_manifest.get("sun_code_revision"),
            "corpus_snapshot_sha256": snapshot,
            "source_manifest_sha256": run_manifest.get("source_manifest_sha256"),
            "hypothesis_id": hypothesis.get("id"),
            "claim_status": hypothesis.get("claim_status"),
            "promotion": hypothesis.get("promotion", frontier.get("promotion")),
            "index_write": frontier.get("index_write"),
            "proposed_clause": hypothesis.get("text") or hypothesis.get("statement"),
            "source_ids": hypothesis.get("source_ids"),
            "evidence": evidence,
            # Frontier's free-text assumptions are recorded, never promoted
            # into formal SUN assumptions without an independently reviewed
            # ground-clause conversion.
            "frontier_assumptions_text": hypothesis.get("assumptions"),
            "assumptions": [],
            "scope": hypothesis.get("scope") if isinstance(hypothesis.get("scope"), dict) else {},
        }
        results.append(evaluate_candidate(candidate, corpus, expected_snapshot_sha256=snapshot))

    counts = Counter(item["status"] for item in results)
    summary = {
        "schema": "frontier-sun-eval-summary-v1",
        "run_id": run_manifest.get("run_id"),
        "corpus_snapshot_sha256": snapshot,
        "frontier_hypotheses": len(hypotheses),
        "evaluated_hypotheses": len(results),
        "status_counts": dict(sorted(counts.items())),
        "promotion": "blocked",
        "index_write": False,
        "authority": "research_only",
        "note": "This v0 adapter only performs provenance validation and narrow ground-clause matching. It does not replay arbitrary proofs or establish scientific truth.",
    }
    (run_dir / "sun_evaluation.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    (run_dir / "sun_evaluation_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
