"""The special call: run the hypothesis pipeline across every knowledge base and merge into one ranked list.

For each KB (namespace + state dir) it runs app.hypothesize(topic) -- screened Frontier + conceptual_frontier,
the eighteen-node panel on each candidate, and the math checker -- then merges identical claims across KBs
(a claim corroborated by more than one KB is ranked higher) and writes one ranked receipt. Advisory: every
claim is UNVERIFIED; nothing is promoted or indexed.

usage: python tools/research/hypothesize.py "TOPIC" OUTDIR [ns1=state_dir1 ns2=state_dir2 ...]
       (default KBs: ecdsafacts=output/ecdsafacts/state, ecdlp=output/ecdlp/state)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from cpu_llm.hypothesize import _key  # noqa: E402
from cpu_llm.pipeline import Appliance  # noqa: E402

DEFAULT_KBS = {"ecdsafacts": "output/ecdsafacts/state", "ecdlp": "output/ecdlp/state"}


def merge_across(per_kb):
    merged = {}
    for namespace, receipt in per_kb.items():
        for claim in receipt.get("claims") or []:
            key = _key(claim["subject"], claim["relation"], claim["object"])
            if key in merged:
                keep = merged[key]
                keep["namespaces"] = sorted(set(keep["namespaces"]) | {namespace})
                keep["routes"] = sorted(set(keep.get("routes") or []) | set(claim.get("routes") or []))
                if (claim.get("score") or 0) > (keep.get("score") or 0):
                    keep["score"] = claim["score"]
            else:
                entry = dict(claim)
                entry["namespaces"] = [namespace]
                merged[key] = entry
    out = list(merged.values())
    # cross-KB corroboration bonus: a claim seen in more than one KB is stronger.
    for entry in out:
        entry["score_cross"] = round((entry.get("score") or 0) + 1.0 * (len(entry["namespaces"]) - 1), 4)
    out.sort(key=lambda entry: entry["score_cross"], reverse=True)
    return out


def main():
    topic, outdir = sys.argv[1], Path(sys.argv[2])
    kbs = DEFAULT_KBS if len(sys.argv) < 4 else dict(pair.split("=", 1) for pair in sys.argv[3:])
    outdir.mkdir(parents=True, exist_ok=True)
    per_kb = {}
    for namespace, state in kbs.items():
        if not Path(state).exists():
            print(f"SKIP {namespace}: no state dir {state}", flush=True)
            continue
        with Appliance(namespace=namespace, state_dir=Path(state)) as app:
            receipt = app.hypothesize(topic)
        per_kb[namespace] = receipt
        gens = receipt["generators"]
        print(f"KB {namespace}: {receipt['total_claims']} claims "
              f"(conceptual={gens['conceptual_frontier'].get('returned')}, "
              f"frontier={gens['frontier'].get('returned')})", flush=True)
        (outdir / f"hypothesize-{namespace}.json").write_text(json.dumps(receipt, indent=1, default=str), "utf-8")
    ranked = merge_across(per_kb)
    summary = dict(schema="hypothesize-run-v1", topic=topic, kbs=list(per_kb),
                   claim_status="UNVERIFIED_HYPOTHESIS", promotion="blocked", index_write=False, ranked=ranked)
    (outdir / "hypothesize-run.json").write_text(json.dumps(summary, indent=1, default=str), "utf-8")
    print(f"\nTop hypotheses for {topic!r} (UNVERIFIED):", flush=True)
    for entry in ranked[:6]:
        ev = entry.get("evaluation") or {}
        print(f"  [{entry['score_cross']}] {entry['subject']} --{entry['relation']}--> {entry['object']}", flush=True)
        print(f"      kbs={entry['namespaces']} routes={entry.get('routes')} premises={len(entry.get('premises') or [])} "
              f"consensus={ev.get('consensus')} conflict={ev.get('conflict')} "
              f"lead={entry.get('lead_status')} math={(entry.get('math') or {}).get('status')}", flush=True)
    print("\nWROTE", outdir / "hypothesize-run.json", flush=True)


if __name__ == "__main__":
    main()
