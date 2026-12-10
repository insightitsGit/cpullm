"""Ingest one or more ECDSA fact files into a single fresh appliance namespace, then report coverage.

usage: python tools/research/ecdsa/ingest.py STATE_DIR NAMESPACE FACTS1.json [FACTS2.json ...]

Each fact file is a list of {"name": "ref:Source#NN", "paragraphs": ["<one clean sentence>"]}.
Fact names must be unique across all files (colliding names drop documents on ingest). Use a FRESH
namespace/state dir each run; re-ingesting into an existing namespace ADDS duplicates.
"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from cpu_llm.documents import SourceDocument  # noqa: E402
from cpu_llm.pipeline import Appliance  # noqa: E402


def main():
    state = Path(sys.argv[1])
    namespace = sys.argv[2]
    fact_files = sys.argv[3:]
    docs, names = [], set()
    for f in fact_files:
        for d in json.loads(Path(f).read_text("utf-8")):
            if d["name"] in names:
                raise SystemExit(f"duplicate fact name across files: {d['name']}")
            names.add(d["name"])
            docs.append(SourceDocument(d["name"], tuple(d["paragraphs"])))
    with Appliance(namespace=namespace, state_dir=state) as app:
        started = time.perf_counter()
        report = app.ingest(docs, consolidate="end", validate="report")
        seconds = round(time.perf_counter() - started, 1)
        rows, _ = app.index.strict_source_rows(None)
    summary = dict(namespace=namespace, seconds=seconds, documents=len(docs), chunks=len(rows),
                   files=fact_files, report={k: v for k, v in report.items() if isinstance(v, (int, float, str))})
    (state).mkdir(parents=True, exist_ok=True)
    (state / "ingest-report.json").write_text(json.dumps(summary, indent=1, default=str), "utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "report"}, default=str))


if __name__ == "__main__":
    main()
