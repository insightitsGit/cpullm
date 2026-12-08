"""Ingest the selected chunks, then run the research orchestration on each problem and cross-field topic:
Frontier, the bridge on a shortage, Deepen on the top entries, and the Discovery Synthesis node.
Then run Synthesis directly on cross-field pairs the semantic proposals found.

usage: run.py CORPUS.json OUTDIR NAMESPACE [--skip-ingest]
"""
import json, pathlib, resource, sys, time
from cpu_llm.documents import SourceDocument
from cpu_llm.pipeline import Appliance

FRONTIER = ['Collatz conjecture', 'Goldbach conjecture', 'Erdős–Straus conjecture', 'Riemann hypothesis',
            'zeros of the Riemann zeta function', 'Ihara zeta function', 'random matrix theory',
            'stopping time of the Collatz map']
SYNTHESIZE = ['Riemann zeta zeros and random matrix theory',
              'Ihara zeta function and the Riemann hypothesis',
              'Collatz stopping time and random walk',
              'Collatz map and finite automata',
              'Erdős–Straus conjecture and Egyptian fractions',
              'Goldbach conjecture and the circle method']
ORCH = dict(mode='research', deepen_top=2, synthesis='auto', max_seconds=300)


def slug(text):
    return ''.join(ch if ch.isalnum() else '-' for ch in text.casefold()).strip('-')[:60]


def brief(result):
    o = result.get('orchestration') or {}
    f = result.get('frontier') or {}
    s = result.get('discovery_synthesis') or {}
    hyps = s.get('hypotheses') or []
    return dict(answer_status=result.get('answer_status'),
                tasks=[t.get('capability') for t in (o.get('plan') or {}).get('tasks', [])],
                promoted=(o.get('ledger') or {}).get('hypotheses_promoted'),
                frontier_status=f.get('status'), frontier_returned=len(f.get('hypotheses') or []),
                generated=f.get('candidates_generated'), passed=f.get('candidates_passed'),
                synthesis_status=s.get('status'), synthesis_returned=len(hyps),
                synthesis_top=[dict(text=h.get('text'), score=h.get('score'), promotion=h.get('promotion'),
                                    novelty=(h.get('novelty') or {}).get('status'))
                               for h in hyps[:5]],
                frontier_top=[dict(text=h.get('text'), check=(h.get('check') or {}).get('verdict'))
                              for h in (f.get('hypotheses') or [])[:5]])


def main():
    corpus, out, namespace = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
    (out / 'receipts').mkdir(parents=True, exist_ok=True)
    log = dict(namespace=namespace, runs=[])
    with Appliance(namespace=namespace) as app:
        if '--skip-ingest' not in sys.argv:
            docs = [SourceDocument(d['name'], tuple(d['paragraphs'])) for d in json.loads(corpus.read_text())]
            t0 = time.perf_counter()
            report = app.ingest(docs, consolidate='end')
            log['ingest'] = dict(seconds=round(time.perf_counter() - t0, 1), documents=len(docs),
                                 report={k: v for k, v in report.items() if isinstance(v, (int, float, str))})
            print('ingest', log['ingest'], flush=True)
        rows, _ = app.index.strict_source_rows(None)
        log['chunks'] = len(rows)
        jobs = [('frontier', f'Frontier: {t}.', t) for t in FRONTIER] + \
               [('synthesis', f'Synthesize: {t}.', t) for t in SYNTHESIZE]
        for kind, prompt, topic in jobs:
            t0 = time.perf_counter()
            try:
                result = app.ask(prompt, orchestration=ORCH)
            except Exception as exc:          # record and continue: one failing topic must not lose the others
                log['runs'].append(dict(kind=kind, topic=topic, error=repr(exc)))
                print('ERROR', topic, repr(exc), flush=True)
                continue
            seconds = round(time.perf_counter() - t0, 1)
            (out / 'receipts' / f'{kind}-{slug(topic)}.json').write_text(json.dumps(dict(
                prompt=prompt, seconds=seconds, result={k: v for k, v in result.items() if k != 'reply'},
                reply=result['reply']['text']), indent=1, ensure_ascii=False, default=str))
            row = dict(kind=kind, topic=topic, seconds=seconds, **brief(result))
            log['runs'].append(row)
            print(json.dumps(row, ensure_ascii=False, default=str)[:1500], flush=True)
    log['max_rss_mb'] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
    (out / 'runs.json').write_text(json.dumps(log, indent=1, ensure_ascii=False, default=str))


if __name__ == '__main__':
    main()
