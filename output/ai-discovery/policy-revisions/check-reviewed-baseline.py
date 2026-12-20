"""Frozen reviewed regression readiness and score gate; never a raw API metric."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ARCHIVE = "policy-24-expanded-partial-rerun.json"
INPUTS = ("reviewed-policy-fixtures.json", "policy-24-fresh-regression.json",
          "native-policy-probe-results.json", "conditionalqa-dev.json",
          "conditionalqa-documents.json")
MISSES = ("dev-4", "dev-28", "dev-119", "dev-33", "dev-216", "dev-86")
LABELS = {"yes", "no", "conditional", "insufficient"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def cases(record):
    rows = record["cases"]
    ids = [r["id"] for r in rows]
    if len(ids) != 24 or len(set(ids)) != 24:
        raise ValueError("expected 24 unique frozen IDs")
    if any(r["expected"] not in LABELS or r["full_decision"] not in LABELS for r in rows):
        raise ValueError("invalid decision label")
    return rows


def archived_audit(record):
    rows = cases(record)
    misses = tuple(r["id"] for r in rows if r["expected"] != r["full_decision"])
    if misses != MISSES or record["summary"]["full_label_matches"] != 18:
        raise ValueError("archived result does not match the documented baseline")
    return {"historical_exact": 18, "historical_cases": 24, "historical_misses": list(misses)}


def readiness(root, *, snapshot_manifest=None):
    archived = read(root / ARCHIVE)
    audit = archived_audit(archived)
    missing = [name for name in INPUTS if not (root / name).is_file()]
    # A manifest must be supplied by the operator who restored the original
    # snapshot. Presence is not proof of snapshot identity or live execution.
    if snapshot_manifest is None or not snapshot_manifest.is_file():
        missing.append("original_snapshot_manifest")
    return dict(protocol="reviewed-policy-regression", **audit,
                status="blocked_missing_inputs" if missing else "inputs_present_not_executed",
                missing_inputs=missing, live_exact=None, live_cases=None,
                acceptance_gate="blocked", engine_accuracy_reproduced=False)


def compare(archived, executed):
    """Score an execution receipt. Provenance must be checked outside scorer."""
    archived_audit(archived)
    old = cases(archived)
    new = cases(executed)
    if [(x["id"], x["expected"]) for x in old] != [(x["id"], x["expected"]) for x in new]:
        raise ValueError("frozen IDs, order or labels changed")
    if any(r.get("status") in {"unavailable", "blocked", "cancelled"} or not r.get("status")
           or not isinstance(r.get("reply"), str) or not r.get("trace") for r in new):
        raise ValueError("incomplete or unavailable execution receipt")
    recovered = [r["id"] for r in new if r["expected"] == r["full_decision"]]
    regressed = [r["id"] for r in old if r["expected"] == r["full_decision"] and r["id"] not in recovered]
    return dict(exact=len(recovered), cases=24, regressed=regressed,
                score_gate="pass" if len(recovered)>=18 and not regressed else "fail",
                execution_provenance_verified=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--snapshot-manifest", type=Path)
    p.add_argument("--score-receipt", type=Path, help="Score only; does not establish fresh execution.")
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    report = readiness(args.root, snapshot_manifest=args.snapshot_manifest)
    if args.score_receipt:
        if args.score_receipt.resolve() == (args.root / ARCHIVE).resolve():
            p.error("archived receipt is not a fresh run")
        report["receipt_score_only"] = compare(read(args.root / ARCHIVE), read(args.score_receipt))
        report["receipt_sha256"] = hashlib.sha256(args.score_receipt.read_bytes()).hexdigest()
    output = json.dumps(report, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output+"\n", encoding="utf-8")
    print("REVIEWED_BASELINE_READINESS="+json.dumps(report), flush=True)
    # A readiness/score-only check MUST NOT count as completed regression.
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
