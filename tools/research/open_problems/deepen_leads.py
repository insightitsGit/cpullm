"""Run the engine's Deepen node on the valuable testable leads to build publishable cases.

For a survey topic: re-ingest its committed corpus, re-run Frontier to recover the hypothesis objects,
then run the engine's own Deepen (ask(deepen=<hyp>, ...)) on each testable lead (optionally filtered by
keyword). Deepen returns evidence for/against each link, source predictions, existing setups, confounders,
and a test plan -- all from the ingested snapshot, with citations. No bridge. Everything stays
UNVERIFIED_HYPOTHESIS; not medical advice.

usage: python tools/research/open_problems/deepen_leads.py <slug> [keyword]
  e.g. python .../deepen_leads.py antiviral_targets PARP10
"""
from __future__ import annotations
import json, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("VECTORPRISM_PG_DSN", "postgresql://vectorprism:vectorprism@localhost:5433/vectorprism")


def main():
    # Two modes:
    #   survey50 slug:  python deepen_leads.py <slug> [keyword]
    #   direct dir:     python deepen_leads.py --dir <path> --anchor "<anchor>" [--kw <keyword>]
    args = sys.argv[1:]
    if "--dir" in args:
        d = Path(args[args.index("--dir") + 1])
        anchor = args[args.index("--anchor") + 1] if "--anchor" in args else d.name
        keyword = args[args.index("--kw") + 1].lower() if "--kw" in args else None
        slug = d.name
        arts = json.loads((d / "corpus.json").read_text())
    else:
        slug = args[0]
        keyword = args[1].lower() if len(args) > 1 else None
        d = ROOT / "output" / "open_problems" / "survey50" / slug
        arts = json.loads((d / "corpus.json").read_text())
        anchor = json.loads((d / "SUMMARY.json").read_text()).get("anchor", slug)

    from cpu_llm.pipeline import Appliance
    from cpu_llm.documents import SourceDocument
    ns = ("dpn" + slug.replace("_", ""))[:28]
    out = {"slug": slug, "anchor": anchor, "deepened": []}
    with Appliance(namespace=ns, state_dir=str(d / "deepen_state")) as app:
        for pid, title, parts in arts:
            app.ingest(SourceDocument(f"src{pid}", tuple([title, *parts]) if title else tuple(parts)))
        reply = app.ask(f"Frontier: {anchor}.",
                        frontier={"screen": True, "deepen_top": 0,
                                  "limits": {"max_seconds": 60, "max_results": 40, "min_results": 8}})
        data = reply if isinstance(reply, dict) else (reply.as_dict() if hasattr(reply, "as_dict") else {})
        H = (data.get("frontier") or {}).get("hypotheses") or []
        targets = [h for h in H if h.get("check", {}).get("lead_status") == "testable"
                   and (keyword is None or keyword in h.get("text", "").lower())]
        if not targets:  # fall back to any lead matching the keyword
            targets = [h for h in H if keyword and keyword in h.get("text", "").lower()][:3]
        print(f"{slug}: {len(H)} frontier hyps; deepening {len(targets)} target lead(s)")
        for h in targets:
            dr = app.ask(f"Deepen: {h.get('text')}", deepen=dict(h, novelty=True))
            drd = dr if isinstance(dr, dict) else (dr.as_dict() if hasattr(dr, "as_dict") else {})
            out["deepened"].append({"hypothesis": h.get("text"), "deepen": drd.get("deepen") or drd})
            print(f"  deepened: {h.get('text')[:90]}")

    (d / "DEEPEN.json").write_text(json.dumps(out, default=str, indent=1))
    print("wrote", d / "DEEPEN.json")


if __name__ == "__main__":
    main()
