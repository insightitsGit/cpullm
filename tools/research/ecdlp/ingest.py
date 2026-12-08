"""Ingest the ECDLP corpus (fetch_sources.py output) into one appliance namespace, then report its coverage.

usage: python tools/research/ecdlp/ingest.py CORPUS.json STATE_DIR [NAMESPACE]
"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'src'))
from cpu_llm.documents import SourceDocument  # noqa: E402
from cpu_llm.pipeline import Appliance  # noqa: E402


def main():
    corpus, state = Path(sys.argv[1]), Path(sys.argv[2])
    namespace = sys.argv[3] if len(sys.argv) > 3 else 'ecdlp'
    docs = [SourceDocument(d['name'], tuple(d['paragraphs'])) for d in json.loads(corpus.read_text('utf-8'))]
    with Appliance(namespace=namespace, state_dir=state) as app:
        started = time.perf_counter()
        report = app.ingest(docs, consolidate='end', validate='report')
        seconds = round(time.perf_counter() - started, 1)
        rows, _ = app.index.strict_source_rows(None)
        summary = dict(namespace=app.namespace if hasattr(app, 'namespace') else namespace, seconds=seconds,
                       documents=len(docs), chunks=len(rows),
                       report={k: v for k, v in report.items() if isinstance(v, (int, float, str))},
                       validation=report.get('validation'))
    (state / 'ingest-report.json').write_text(json.dumps(summary, indent=1, default=str), 'utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k != 'validation'}, default=str))


if __name__ == '__main__':
    main()
