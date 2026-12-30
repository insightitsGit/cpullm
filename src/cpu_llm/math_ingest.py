"""Idempotently ingest the approved mathematical and ECDSA knowledge into a dedicated pgvector namespace.

Run from the repository root:
    python -m cpu_llm.math_ingest --namespace mathematical-knowledge

The namespace is isolated from the default appliance corpus. Re-running replaces the
same stable source documents instead of appending duplicate copies.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from cpu_llm.derive_kb import load_kb
from cpu_llm.documents import SourceDocument
from cpu_llm.pipeline import Appliance

ROOT = Path(__file__).resolve().parents[2]
ECDSA_FACT_FILES = (
    ROOT / "tools/research/ecdsa/facts.json",
    ROOT / "tools/research/ecdsa/facts_math.json",
)
ECDSA_REFERENCE_DOCS = (
    ROOT / "output/ecdsa/methods_math/CONCEPTS_AND_VERIFICATION.md",
    ROOT / "output/ecdsa/REPORT.md",
)
MATH_RELATIONS = ROOT / "src/cpu_llm/data/math_relations_primer.md"


def _read_fact_file(path: Path) -> list[SourceDocument]:
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError(f"{path}: expected a JSON list")
    docs: list[SourceDocument] = []
    seen: set[str] = set()
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise ValueError(f"{path}: record {index} is not an object")
        name = record.get("name")
        paragraphs = record.get("paragraphs")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{path}: record {index} has no stable name")
        if name in seen:
            raise ValueError(f"{path}: duplicate record name {name}")
        if not isinstance(paragraphs, list) or not paragraphs or not all(
            isinstance(p, str) and p.strip() for p in paragraphs
        ):
            raise ValueError(f"{path}: {name} has no valid paragraphs")
        seen.add(name)
        stable_name = f"mathkb-{path.stem}-{name.replace(':', '-').replace('#', '-')}"
        body = tuple(f"Knowledge record {name}. {paragraph.strip()}" for paragraph in paragraphs)
        docs.append(SourceDocument(stable_name, body))
    return docs


def _structured_math_docs() -> list[SourceDocument]:
    kb = load_kb()
    docs: list[SourceDocument] = []
    for entry in kb.get("entries", []):
        source = entry.get("source") or {}
        record_id = str(entry.get("id") or "")
        if not record_id:
            raise ValueError("a structured mathematical entry has no stable id")
        lhs, rhs = entry.get("lhs"), entry.get("rhs")
        statement = f"Formal statement: {lhs} = {rhs}." if lhs is not None and rhs is not None else ""
        fields = [
            f"Mathematical knowledge record {record_id}.",
            f"Type: {entry.get('kind', 'unspecified')}.",
            f"Concept: {entry.get('concept', 'unspecified')}.",
            statement,
            f"Symbols: {json.dumps(entry.get('symbols', {}), sort_keys=True)}.",
            f"Conditions: {json.dumps(entry.get('conditions', []), ensure_ascii=False, sort_keys=True)}.",
            f"Verification record: {json.dumps(entry.get('check', {}), ensure_ascii=False, sort_keys=True)}.",
            f"Source: {source.get('book', 'unspecified')}; section: {source.get('section', 'unspecified')}; "
            f"module: {source.get('module', 'unspecified')}; licence: {source.get('licence', entry.get('licence', 'unspecified'))}.",
            f"Source context: {source.get('quote', '')}",
        ]
        docs.append(SourceDocument(f"mathkb-openstax-{record_id}", (" ".join(x for x in fields if x),)))
    for item in kb.get("curated", []):
        concept = str(item.get("concept") or item.get("name") or "Curated mathematical representation")
        lhs, rhs = item.get("lhs"), item.get("rhs")
        formula = f" Formula: {lhs} = {rhs}." if lhs is not None and rhs is not None else ""
        note = str(item.get("note") or "")
        source = item.get("source") or {}
        docs.append(SourceDocument(
            f"mathkb-curated-{item.get('id') or len(docs)}",
            (f"Curated mathematical knowledge: {concept}.{formula} {note} "
             f"Provenance: maintainer-curated, not an OpenStax quotation.",),
        ))
    return docs


def build_documents() -> tuple[list[SourceDocument], dict[str, int]]:
    docs = _structured_math_docs()
    counts = {"derive_kb_documents": len(docs)}
    for path in ECDSA_FACT_FILES:
        loaded = _read_fact_file(path)
        counts[path.name] = len(loaded)
        docs.extend(loaded)
    for path in ECDSA_REFERENCE_DOCS:
        if path.is_file():
            docs.append(SourceDocument(
                f"mathkb-reference-{path.stem}",
                tuple(p.strip() for p in path.read_text(encoding="utf-8").split("\n\n") if p.strip()),
            ))
    if MATH_RELATIONS.is_file():
        docs.append(SourceDocument(
            "mathkb-math-relations-primer",
            tuple(p.strip() for p in MATH_RELATIONS.read_text(encoding="utf-8").split("\n\n") if p.strip()),
        ))
    names = [doc.name for doc in docs]
    if len(names) != len(set(names)):
        raise ValueError("duplicate SourceDocument names; refusing to ingest")
    counts["total_source_documents"] = len(docs)
    return docs, counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--namespace", default="mathematical-knowledge")
    parser.add_argument("--dsn", default=None, help="PostgreSQL DSN; prefer VECTORPRISM_PG_DSN")
    parser.add_argument("--state-dir", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    docs, counts = build_documents()
    summary: dict[str, Any] = {
        "namespace": args.namespace,
        "source_counts": counts,
        "paragraphs": sum(len(doc.paragraphs) for doc in docs),
        "dry_run": args.dry_run,
    }
    if args.dry_run:
        print(json.dumps(summary, indent=2))
        return

    dsn = args.dsn or os.environ.get("VECTORPRISM_PG_DSN")
    if not dsn:
        raise SystemExit("Set VECTORPRISM_PG_DSN or pass --dsn; no database was modified.")
    with Appliance(namespace=args.namespace, dsn=dsn, state_dir=args.state_dir) as app:
        report = app.ingest(docs, consolidate="end", validate="report")
        stored, _ = app.index.chunk_inventory(prefix="mathkb-", limit=1)
        summary["ingestion_report"] = {
            key: value for key, value in report.items()
            if isinstance(value, (int, float, str, bool))
        }
        summary["stored_mathkb_chunks"] = stored
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
