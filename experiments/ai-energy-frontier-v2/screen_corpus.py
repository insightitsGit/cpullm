#!/usr/bin/env python3
"""Apply the first auditable title/abstract relevance screen to the V2 corpus.

The raw API retrieval is preserved as corpus_raw.json / manifest_raw.json.
The curated corpus replaces corpus.json / manifest.json and remains compatible
with frontier_discovery.py. Exclusions are explicit and version-controlled.
"""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TAG = "ai-energy-v2"
TOPIC = "AI energy bottlenecks"
OUT = ROOT / "output" / "open_problems" / f"frontier_{TOPIC.replace(' ', '_')}_{TAG}"

# These records were retrieved by broad query overlap but their abstracts do
# not investigate AI workload energy, power, compute/memory efficiency, thermal
# or facility limits, or grid constraints relevant to AI data-centre operation.
EXCLUSIONS = {
    "2501.07639": "Applies LLMs to power-grid graph optimization; does not study energy use or infrastructure limits caused by AI workloads.",
    "2505.18332": "Privacy attack on third-party inference; no AI energy or infrastructure-efficiency result.",
    "2507.05228": "Privacy-preserving inference protocol; communication/security focus without energy or power measurements.",
    "2603.28769": "Distributed LLM evaluation framework; scalability/statistical evaluation rather than energy or infrastructure bottlenecks.",
    "2308.16149": "General Arabic-centric model release; no energy, power, systems-efficiency, or infrastructure analysis.",
    "2407.15549": "Adversarial safety training; no energy or systems-efficiency analysis.",
    "2407.02659": "Training-data plagiarism/provenance analysis; no energy or infrastructure mechanism.",
    "2609.21432": "Post-training optimization method; abstract does not report energy, power, or systems-efficiency outcomes.",
    "2504.19599": "Post-training policy optimization method; abstract does not report energy, power, or systems-efficiency outcomes.",
    "2604.10387": "Uses LLMs to find GPU thread maps; does not study energy use or AI workload bottlenecks.",
    "2604.06642": "Optical interconnect receiver design; not an AI workload, data-centre power, cooling, or grid bottleneck study.",
    "1510.02181": "Generic data-centre network topology construction; no AI workload or energy/power mechanism.",
}


def main() -> None:
    if not (OUT / "corpus.json").is_file() or not (OUT / "manifest.json").is_file():
        raise SystemExit("Run prepare_corpus.py before screen_corpus.py")
    raw_corpus = json.loads((OUT / "corpus.json").read_text(encoding="utf-8"))
    raw_manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    sources = raw_manifest.get("sources", [])
    by_arxiv = {row["arxiv_id"]: row for row in sources}
    if len(by_arxiv) != len(sources):
        raise SystemExit("Duplicate arXiv IDs in raw manifest")
    found = set(by_arxiv)
    unknown = set(EXCLUSIONS) - found
    if unknown:
        raise SystemExit("Exclusion IDs missing from retrieval: " + ", ".join(sorted(unknown)))

    (OUT / "corpus_raw.json").write_text(json.dumps(raw_corpus, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "manifest_raw.json").write_text(json.dumps(raw_manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    retained = []
    curated_corpus = []
    exclusions = []
    reason_by_bucket = {
        "inference_energy_serving": "LLM inference energy, serving efficiency, workload performance, batching, or resource use.",
        "training_power_distributed": "GPU/LLM training power, power caps, distributed training, or compute efficiency.",
        "memory_data_movement": "LLM memory hierarchy, HBM/KV cache, storage offload, compression, or data movement.",
        "thermal_facility": "Data-centre cooling, thermal behavior, workload power profiles, or facility operations.",
        "grid_energy_supply": "Data-centre electricity supply, grid interconnection, flexible loads, or power-system stability.",
    }
    for item in raw_corpus:
        if not isinstance(item, list) or len(item) != 3:
            raise SystemExit("Unexpected corpus record shape")
        corpus_id, title, parts = item
        arxiv_id = corpus_id.replace("_", ".", 1)
        source = by_arxiv.get(arxiv_id)
        if source is None:
            raise SystemExit(f"Corpus ID absent from manifest: {corpus_id}")
        if arxiv_id in EXCLUSIONS:
            exclusions.append({
                "arxiv_id": arxiv_id,
                "title": title,
                "reason": EXCLUSIONS[arxiv_id],
            })
            continue
        buckets = source.get("buckets", [])
        reason = "; ".join(reason_by_bucket[b] for b in buckets if b in reason_by_bucket)
        source["screening_status"] = "included"
        source["screening_reason"] = reason or "Retained for direct or adjacent AI energy systems relevance."
        source["screening_method"] = "title_abstract_review"
        retained.append(source)
        curated_corpus.append(item)

    if not 80 <= len(curated_corpus) <= 120:
        raise SystemExit(f"Curated corpus outside target range: {len(curated_corpus)}")
    bucket_counts = Counter(b for row in retained for b in row.get("buckets", []))
    category_counts = Counter(c for row in retained for c in row.get("categories", []))
    manifest = dict(raw_manifest)
    manifest.update({
        "unique_documents": len(retained),
        "bucket_counts": dict(bucket_counts),
        "category_counts": dict(category_counts),
        "sources": retained,
        "screening": {
            "schema": "ai-energy-v2-screening-v1",
            "method": "title_abstract_review_with_explicit_exclusion_reasons",
            "raw_retrieved_documents": len(raw_corpus),
            "retained_documents": len(curated_corpus),
            "excluded_documents": len(exclusions),
            "exclusions": exclusions,
            "exclusion_rules_not_encountered": not_encountered,
            "note": "This is an initial relevance screen, not a full scientific quality or novelty review. Included sources still require evidence-class, workload, hardware, measurement-boundary, and abstract-content review.",
        },
    })
    (OUT / "corpus.json").write_text(json.dumps(curated_corpus, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({
        "raw_documents": len(raw_corpus),
        "retained_documents": len(curated_corpus),
        "excluded_documents": len(exclusions),
        "bucket_counts": dict(bucket_counts),
        "category_counts": dict(category_counts),
        "exclusions": exclusions,
        "exclusion_rules_not_encountered": not_encountered,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
