#!/usr/bin/env python3
"""Fetch a balanced, deduplicated arXiv abstract corpus for AI-energy Frontier V2.

This prepares output/open_problems/frontier_AI_energy_bottlenecks_ai-energy-v2/corpus.json
in the exact tuple format consumed by tools/research/open_problems/frontier_discovery.py.
It does not ingest documents, run Frontier, or write to any database.
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOPIC = "AI energy bottlenecks"
TAG = "ai-energy-v2"
PER_BUCKET = 40
BUCKET_DOC_TARGET = 105
MAX_DOCS = 120
API = "https://export.arxiv.org/api/query"

# Curated empirical/measurement seeds recovered during the literature review.
# They supplement relevance-ranked bucket search rather than replacing it.
SEED_BUCKETS = {
    "2601.22076": "inference_energy_serving",
    "2608.28044": "inference_energy_serving",
    "2509.20241": "inference_energy_serving",
    "2607.26571": "inference_energy_serving",
    "2610.14389": "inference_energy_serving",
    "2605.30571": "inference_energy_serving",
    "2508.06978": "memory_data_movement",
    "2609.11542": "training_power_distributed",
    "2606.25098": "grid_energy_supply",
    "2601.08113": "thermal_facility",
    "2609.39131": "memory_data_movement",
    "2612.17137": "memory_data_movement",
    "2609.25782": "memory_data_movement",
    "2605.23389": "memory_data_movement",
    "2605.14714": "grid_energy_supply",
}
NS = {
    "a": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}

QUERIES = {
    "inference_energy_serving": """(all:"large language model" OR all:LLM) AND
(all:energy OR all:power OR all:efficiency OR all:inference OR all:throughput) AND
(cat:cs.AI OR cat:cs.LG OR cat:cs.DC OR cat:cs.PF)""",
    "training_power_distributed": """(all:"large language model" OR all:LLM OR all:GPU) AND
(all:"power capping" OR all:"power flexibility" OR all:energy OR all:throughput OR all:training) AND
(cat:cs.LG OR cat:cs.DC OR cat:cs.PF OR cat:eess.SY)""",
    "memory_data_movement": """(all:LLM OR all:"large language model") AND
(all:HBM OR all:"KV cache" OR all:"memory bandwidth" OR all:"high bandwidth flash" OR all:interconnect) AND
(cat:cs.AR OR cat:cs.DC OR cat:cs.PF OR cat:cs.LG)""",
    "thermal_facility": """(all:"AI datacenter" OR all:"data center" OR all:"GPU cluster") AND
(all:cooling OR all:thermal OR all:power OR all:workload OR all:utilization) AND
(cat:cs.DC OR cat:eess.SY OR cat:cs.PF)""",
    "grid_energy_supply": """(all:"data center" OR all:datacenter OR all:"AI cluster") AND
(all:grid OR all:interconnection OR all:electricity OR all:"flexible load" OR all:transformer) AND
(cat:eess.SY OR cat:eess.SP OR cat:cs.CY OR cat:cs.DC)""",
}


def canonical_id(raw: str) -> tuple[str, str]:
    raw = raw.rstrip("/").rsplit("/", 1)[-1]
    canonical = re.sub(r"v[0-9]+$", "", raw)
    return canonical, raw


def fetch(query: str, max_results: int) -> list[dict]:
    params = urllib.parse.urlencode({
        "search_query": query,
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
        "sortOrder": "descending",
    })
    url = f"{API}?{params}"
    last_error = None
    root = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "cpullm-ai-energy-research/1.0"})
            with urllib.request.urlopen(req, timeout=60) as response:
                root = ET.fromstring(response.read())
            break
        except Exception as error:
            last_error = error
            if attempt < 3:
                time.sleep(3 * (attempt + 1))
    if root is None:
        raise RuntimeError(f"arXiv query failed after retries: {last_error}")

    docs = []
    for entry in root.findall("a:entry", NS):
        raw_id = entry.findtext("a:id", default="", namespaces=NS)
        if not raw_id:
            continue
        aid, versioned = canonical_id(raw_id)
        title = " ".join((entry.findtext("a:title", default="", namespaces=NS) or "").split())
        abstract = " ".join((entry.findtext("a:summary", default="", namespaces=NS) or "").split())
        if not title or not abstract:
            continue
        authors = [
            " ".join((node.findtext("a:name", default="", namespaces=NS) or "").split())
            for node in entry.findall("a:author", NS)
        ]
        categories = sorted({node.get("term", "") for node in entry.findall("a:category", NS) if node.get("term")})
        primary = entry.find("arxiv:primary_category", NS)
        docs.append({
            "arxiv_id": aid,
            "versioned_id": versioned,
            "title": title,
            "abstract": abstract,
            "published": entry.findtext("a:published", default="", namespaces=NS),
            "updated": entry.findtext("a:updated", default="", namespaces=NS),
            "authors": authors,
            "categories": categories,
            "primary_category": primary.get("term", "") if primary is not None else "",
            "url": f"https://arxiv.org/abs/{aid}",
        })
    return docs


def fetch_seed_ids(seed_ids: list[str]) -> list[dict]:
    params = urllib.parse.urlencode({"id_list": ",".join(seed_ids), "max_results": len(seed_ids)})
    url = f"{API}?{params}"
    last_error = None
    root = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "cpullm-ai-energy-research/1.0"})
            with urllib.request.urlopen(req, timeout=60) as response:
                root = ET.fromstring(response.read())
            break
        except Exception as error:
            last_error = error
            if attempt < 3:
                time.sleep(3 * (attempt + 1))
    if root is None:
        raise RuntimeError(f"arXiv seed-ID query failed after retries: {last_error}")

    docs = []
    for entry in root.findall("a:entry", NS):
        raw_id = entry.findtext("a:id", default="", namespaces=NS)
        if not raw_id:
            continue
        aid, versioned = canonical_id(raw_id)
        title = " ".join((entry.findtext("a:title", default="", namespaces=NS) or "").split())
        abstract = " ".join((entry.findtext("a:summary", default="", namespaces=NS) or "").split())
        if not title or not abstract:
            continue
        authors = [
            " ".join((node.findtext("a:name", default="", namespaces=NS) or "").split())
            for node in entry.findall("a:author", NS)
        ]
        categories = sorted({node.get("term", "") for node in entry.findall("a:category", NS) if node.get("term")})
        primary = entry.find("arxiv:primary_category", NS)
        docs.append({
            "arxiv_id": aid,
            "versioned_id": versioned,
            "title": title,
            "abstract": abstract,
            "published": entry.findtext("a:published", default="", namespaces=NS),
            "updated": entry.findtext("a:updated", default="", namespaces=NS),
            "authors": authors,
            "categories": categories,
            "primary_category": primary.get("term", "") if primary is not None else "",
            "url": f"https://arxiv.org/abs/{aid}",
            "curated_seed": True,
        })
    return docs


def main() -> None:
    by_bucket: dict[str, list[dict]] = {}
    for index, (bucket, query) in enumerate(QUERIES.items()):
        print(f"[{index + 1}/{len(QUERIES)}] fetching {bucket} ...", flush=True)
        by_bucket[bucket] = fetch(query, PER_BUCKET)
        print(f"  received {len(by_bucket[bucket])} records", flush=True)
        if index + 1 < len(QUERIES):
            time.sleep(3)

    # Round-robin across buckets to cap the corpus without allowing one query to dominate.
    selected: dict[str, dict] = {}
    bucket_names = list(QUERIES)
    max_rank = max((len(rows) for rows in by_bucket.values()), default=0)
    for rank in range(max_rank):
        for bucket in bucket_names:
            rows = by_bucket[bucket]
            if rank >= len(rows):
                continue
            row = rows[rank]
            aid = row["arxiv_id"]
            if aid in selected:
                selected[aid]["buckets"].append(bucket)
                # Keep the latest metadata record if arXiv returned different versions.
                if row.get("updated", "") > selected[aid].get("updated", ""):
                    buckets = selected[aid]["buckets"]
                    selected[aid].update(row)
                    selected[aid]["buckets"] = buckets
            else:
                selected[aid] = {**row, "buckets": [bucket]}
            if len(selected) >= BUCKET_DOC_TARGET:
                break
        if len(selected) >= BUCKET_DOC_TARGET:
            break

    seed_docs = fetch_seed_ids(list(SEED_BUCKETS))
    found_seed_ids = {row["arxiv_id"] for row in seed_docs}
    missing_seed_ids = sorted(set(SEED_BUCKETS) - found_seed_ids)
    for row in seed_docs:
        aid = row["arxiv_id"]
        bucket = SEED_BUCKETS[aid]
        if aid in selected:
            selected[aid]["curated_seed"] = True
            if bucket not in selected[aid]["buckets"]:
                selected[aid]["buckets"].append(bucket)
        else:
            selected[aid] = {**row, "buckets": [bucket]}
        if len(selected) >= MAX_DOCS:
            break

    docs = list(selected.values())
    out = ROOT / "output" / "open_problems" / f"frontier_AI_energy_bottlenecks_{TAG}"
    out.mkdir(parents=True, exist_ok=True)

    # Exact cached-corpus shape expected by frontier_discovery.py.
    corpus = [
        [row["arxiv_id"].replace(".", "_"), row["title"], [row["abstract"]]]
        for row in docs
    ]
    (out / "corpus.json").write_text(json.dumps(corpus, ensure_ascii=False, indent=1), encoding="utf-8")

    category_counts = Counter(category for row in docs for category in row["categories"])
    bucket_counts = Counter(bucket for row in docs for bucket in row["buckets"])
    manifest = {
        "schema": "ai-energy-frontier-v2-source-manifest-v1",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "topic": TOPIC,
        "source": "arXiv Atom API",
        "content_mode": "title_and_abstract_only",
        "abstract_metadata_license": "CC0 1.0 per arXiv metadata terms; paper full-text licences are separate and not assumed",
        "unique_documents": len(docs),
        "bucket_counts": dict(bucket_counts),
        "category_counts": dict(category_counts),
        "query_results": {bucket: len(rows) for bucket, rows in by_bucket.items()},
        "curated_seed_ids": sorted(found_seed_ids),
        "missing_seed_ids": missing_seed_ids,
        "queries": QUERIES,
        "sources": docs,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nWrote {len(docs)} unique abstracts to {out}")
    print(f"Curated seeds found: {len(found_seed_ids)}/{len(SEED_BUCKETS)}; missing: {missing_seed_ids}")
    print(f"Bucket coverage: {dict(bucket_counts)}")
    print(f"arXiv category coverage: {dict(category_counts)}")
    if len(docs) < 80:
        print("WARNING: fewer than 80 unique records. Broaden a query carefully, then rerun.")
    elif len(docs) > 120:
        print("WARNING: corpus exceeds 120 records; inspect the cap logic before ingestion.")
    else:
        print("Corpus size is within the 80–120 target. Review the manifest before ingestion.")


if __name__ == "__main__":
    main()
