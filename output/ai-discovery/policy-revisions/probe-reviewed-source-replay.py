"""Fresh indexed-corpus replay of the three surviving original reviewed inputs.

The other 21 remain missing original reviewed inputs; optional draft runs
are separate non-authoritative experiments.
This is not the historical 18/24 replay. No archived decisions enter inference.
"""
import argparse
import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def exact_rows(rows, expected, scope):
    from cpu_llm.access import source_allowed
    actual = {}
    for row in rows:
        key, text = row["document_id"], row["chunk_text"]
        if not source_allowed(key, scope) or key in actual or expected.get(key) != text:
            raise ValueError(f"source mismatch, duplicated row or out-of-scope chunk: {key}")
        actual[key] = text
    return actual


def refs(rows):
    return [dict(document_id=row["document_id"], sha256=sha(row["chunk_text"])) for row in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--draft-review", action="store_true", help="separate unapproved review experiment")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location("archive_fetch", ROOT / "probe-foundation-24.py")
    archive = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(archive)

    from cpu_llm.access import source_allowed
    from cpu_llm.documents import SourceDocument, chunks_for
    from cpu_llm.pipeline import Appliance
    from cpu_only_policy_replay import evaluate_reviewed, replay_sources
    from native_policy_probe import blocks
    from reviewed_rule_control import REVIEWED

    frozen = json.loads((ROOT / "policy-24-expanded-partial-rerun.json").read_text())
    ids = [row["id"] for row in frozen["cases"]]
    if len(ids) != 24 or len(set(ids)) != 24:
        raise ValueError("invalid frozen question selection")
    questions = {q["id"]: q for q in archive.fetch("dev.json", archive.FILES["dev.json"], out)}
    docs = {d["url"]: d["contents"] for d in archive.fetch("documents.json", archive.FILES["documents.json"], out)}
    urls = sorted({questions[cid]["url"] for cid in ids})
    if len(urls) != 17:
        raise ValueError("original policy corpus not recovered")
    names = {url: f"approved-policy-{i}" for i, url in enumerate(urls, 1)}
    sources = [SourceDocument(names[url], tuple(blocks(docs[url]))) for url in urls]
    expected = {key: text for doc in sources for key, text in chunks_for(doc)}
    # Archive receipts establish the historical layout, never generate a rule.
    original = json.loads((ROOT / "weighted-policy-links-results.json").read_text())
    original_ids = set()
    original_sha = {}
    for row in original["cases"]:
        full = row["methods"]["full_document"]
        original_ids.update(full["chunk_ids"])
        for entry in full.get("evidence", []):
            source = entry["source"]
            key, digest = source["document_id"], source["chunk_sha256"]
            if key in original_sha and original_sha[key] != digest:
                raise ValueError("conflicting archived source hashes")
            original_sha[key] = digest
    if set(expected) != original_ids or len(expected) != 187:
        raise ValueError("historical layout mismatch")
    if any(sha(expected[key]) != digest for key, digest in original_sha.items()):
        raise ValueError("archived source hash mismatch")

    # Do not supply the labels embedded in the old control tuple to the verifier.
    reviewed = {row[0]: (row[0], None, *row[2:]) for row in REVIEWED}
    expected_control = {row[0]: row[1] for row in REVIEWED}
    draft_inputs = {}
    draft_report = None
    if args.draft_review:
        from review_recovery import prepare, execute
        from run_conditionalqa import text_line
        fixture = json.loads((ROOT / "review-drafts-v1.json").read_text())
        prompt_only = {cid: {key: questions[cid][key] for key in ("question", "scenario", "url")}
                       for cid in ids}
        packets, draft_inputs = prepare(fixture, ids, reviewed, prompt_only, docs, archive.FILES, text_line)
        (out / "review-packets.json").write_text(json.dumps(packets, indent=2, ensure_ascii=False) + "\n")
        draft_report = dict(protocol="separate-unapproved-draft-experiment-v1",
                            original=False, authoritative=False, historical_acceptance=False,
                            fixture_digest=packets["draft_fixture_sha256"], cases=[])
    report = dict(protocol="fresh-index-original-three-reviewed-controls",
        git_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        public_blob_hashes=archive.FILES, documents=len(sources), chunks=len(expected),
        archived_verified_hashes=len(original_sha), full_historical_replay_executed=False,
        cases=[], summary=None)
    def save():
        (out / "receipt.json").write_text(json.dumps(report, indent=2, default=str) + "\n")

    with Appliance(namespace="reviewed-source-replay", state_dir=out / "state",
                   small_talk=False, resonance_tags=True) as app:
        ingestion = app.ingest(sources, consolidate="end")
        if set(ingestion["ids"]) != set(expected):
            raise ValueError("ingestion layout mismatch")
        # Freeze a single fresh timestamp for the entire corpus. Use the same
        # as_of on all queries, and exact original scoped retrieval APIs.
        scope_all = frozenset(name + "-p" for name in names.values())
        indexed, snapshot = app.index.strict_source_rows(scope_all)
        live = exact_rows(indexed, expected, scope_all)
        if live != expected:
            raise ValueError("missing ingested rows")
        manifest = dict(protocol="fresh-reingestion-manifest-not-original-snapshot",
            snapshot=snapshot, public_blob_hashes=archive.FILES,
            documents=[dict(url=url, source_prefix=names[url]+"-p",
                source_lines_sha256=sha(json.dumps(docs[url], ensure_ascii=False, separators=(",",":"))),
                chunks=[dict(document_id=key, sha256=sha(text), chars=len(text),
                             historically_hash_attested=key in original_sha)
                        for key,text in sorted(live.items()) if source_allowed(key,{names[url]+"-p"})])
                       for url in urls])
        manifest_bytes = json.dumps(manifest, indent=2, default=str) + "\n"
        (out/"fresh-ingestion-manifest.json").write_text(manifest_bytes, encoding="utf-8")
        report["manifest_sha256"] = sha(manifest_bytes)
        report["ingestion"] = dict(documents=17, chunks=187, exact_text_match=True)
        save()
        print("REVIEWED_SOURCE_INGEST="+json.dumps(report["ingestion"]),flush=True)
        for cid in ids:
            q = questions[cid]
            scope = frozenset({names[q["url"]] + "-p"})
            scoped, _ = app.index.strict_source_rows(scope, as_of=snapshot)
            full = exact_rows(scoped, expected, scope)
            if full != {k:v for k,v in live.items() if source_allowed(k,scope)}:
                raise ValueError("incomplete scoped snapshot")
            query = q["question"] + " " + q["scenario"]
            dense5 = app.index.search_allowed(query, scope, top_k=5, as_of=snapshot)
            dense10 = app.index.search_allowed(query, scope, top_k=10, as_of=snapshot)
            exact_rows(dense5, full, scope)
            exact_rows(dense10, full, scope)
            methods = {"top5": dense5, "top10": dense10, "full_document": scoped}
            record = dict(id=cid, input_available=cid in reviewed,
                          snapshot=snapshot, scope=sorted(scope), methods={})
            for name, rows in methods.items():
                item = dict(sources=refs(rows))
                if cid in reviewed:
                    decision = evaluate_reviewed(cid, q["question"], reviewed[cid],
                                                docs[q["url"]], rows, scope)
                    if decision["decision"] in {"yes","no","conditional"} and not replay_sources(decision.get("evidence", []), rows, scope):
                        raise ValueError("unreplayed decision")
                    item["decision"] = decision
                else:
                    item["decision"] = None
                    item["blocker"] = "original_reviewed_input_unavailable"
                record["methods"][name] = item
            if draft_report is not None and cid not in reviewed:
                draft_case = dict(id=cid, methods={})
                for name, rows in methods.items():
                    if cid in draft_inputs:
                        draft_case["methods"][name] = execute(cid, q["question"], draft_inputs[cid],
                            docs[q["url"]], rows, scope, evaluate_reviewed, replay_sources)
                    else:
                        draft_case["methods"][name] = dict(status="deferred", authoritative=False, result=None)
                if cid in draft_inputs:
                    negative = execute(cid, q["question"], draft_inputs[cid], docs[q["url"]], scoped,
                                       frozenset({"unrelated-policy-p"}), evaluate_reviewed, replay_sources)
                    assert negative["result"]["decision"] == "insufficient"
                    draft_case["scope_negative_control"] = "passed"
                # Evaluation only; no gold is passed into draft preparation or execution.
                draft_case["benchmark_label"] = archive.label(q)
                for m in draft_case["methods"].values():
                    m["exploratory_match"] = (m["result"]["decision"] == draft_case["benchmark_label"]
                                              if m["result"] is not None else None)
                draft_report["cases"].append(draft_case)
                print("DRAFT_REVIEW_CASE="+json.dumps(dict(id=cid, methods={
                    name:(m["result"] or {}).get("decision") for name,m in draft_case["methods"].items()
                })),flush=True)
            # Verify fail-closed source/tenant boundary independently, no writes.
            if cid in reviewed:
                control = evaluate_reviewed(cid, q["question"], reviewed[cid], docs[q["url"]], scoped, frozenset({"unrelated-policy-p"}))
                assert control["decision"] == "insufficient"
                record["scope_negative_control"] = "passed"
            # Gold evaluation starts only after all retrieval and execution.
            gold = list(dict.fromkeys(filter(None,map(archive.clean,q["evidences"]))))
            for name, rows in methods.items():
                item = record["methods"][name]
                item["evidence_recall"] = archive.evidence_coverage([r["chunk_text"] for r in rows],gold)
                item["exact_reviewed_control"] = (item["decision"]["decision"] == expected_control[cid]
                                                    if cid in reviewed else None)
            report["cases"].append(record)
            save()
            print("REVIEWED_SOURCE_CASE="+json.dumps(dict(id=cid,available=record["input_available"],
                methods={name:dict(chunks=len(m["sources"]),recall=m["evidence_recall"],
                    decision=(m["decision"] or {}).get("decision"),exact=m["exact_reviewed_control"])
                    for name,m in record["methods"].items()})),flush=True)
        after, _ = app.index.strict_source_rows(scope_all)
        if exact_rows(after, expected, scope_all) != live:
            raise ValueError("indexed sources mutated during replay")
    report["summary"] = dict(cases=24, reviewed_inputs_available=len(reviewed),
        blocked_missing_reviewed_inputs=24-len(reviewed), full_historical_replay_executed=False,
        methods={name:dict(correct=sum(r["methods"][name]["exact_reviewed_control"] is True for r in report["cases"]),
            executed=sum(r["methods"][name]["decision"] is not None for r in report["cases"]),
            mean_evidence_recall=sum(r["methods"][name]["evidence_recall"] for r in report["cases"]
                if r["methods"][name]["evidence_recall"] is not None)/sum(r["methods"][name]["evidence_recall"] is not None for r in report["cases"]))
            for name in ("top5","top10","full_document")})
    save()
    print("REVIEWED_SOURCE_SUMMARY="+json.dumps(report["summary"]),flush=True)
    assert report["summary"]["methods"]["full_document"]["correct"] == 3
    if draft_report is not None:
        draft_report["summary"] = dict(missing_originals=24-len(reviewed),
            executable_drafts=len(draft_inputs), deferred=24-len(reviewed)-len(draft_inputs),
            methods={name:dict(decisions=sum((r["methods"][name]["result"] or {}).get("decision")
                in {"yes","no","conditional"} for r in draft_report["cases"]),
                exploratory_matches=sum(r["methods"][name]["exploratory_match"] is True
                                        for r in draft_report["cases"]))
                for name in ("top5","top10","full_document")},
            historical_score=None)
        (out/"draft-review-receipt.json").write_text(json.dumps(draft_report, indent=2, default=str)+"\n")
        print("DRAFT_REVIEW_SUMMARY="+json.dumps(draft_report["summary"]),flush=True)


if __name__ == "__main__":
    main()
