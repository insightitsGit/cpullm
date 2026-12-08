"""Run the discovery workflow on the ECDLP knowledge base: screened Frontier, Deepen on the top entries, and the
abductive bridge (via the Research route) for each topic. One specialist request per call; follow-ups share a
session_id. Every hypothesis is UNVERIFIED by design; lead_status says which carry a ready experiment.

usage: python tools/research/ecdlp/run_frontier.py STATE_DIR OUTDIR [NAMESPACE]
"""
import json, sys, time
from pathlib import Path
from uuid import uuid4
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'src'))
from cpu_llm.pipeline import Appliance  # noqa: E402

TOPICS = [
    'the elliptic curve discrete logarithm problem',
    'index calculus and summation polynomials for the elliptic curve discrete logarithm',
    'Weil descent and cover attack on the elliptic curve discrete logarithm',
    'Pollard rho and parallel collision search for the elliptic curve discrete logarithm',
    'quantum attack on the elliptic curve discrete logarithm',
]
DEEPEN_TOP = 2
MAX_SECONDS = 240


def slug(text):
    return ''.join(c if c.isalnum() else '-' for c in text.casefold()).strip('-')[:60]


def frontier_brief(r):
    f = r.get('frontier') or {}
    hyps = f.get('hypotheses') or []
    return dict(status=f.get('status'), returned=len(hyps),
                generated=f.get('candidates_generated'), passed=f.get('candidates_passed'),
                shortage=f.get('shortage'),
                hypotheses=[dict(n=i + 1, text=h.get('text'),
                                 check=(h.get('check') or {}).get('verdict'),
                                 lead_status=(h.get('check') or {}).get('lead_status') or h.get('lead_status'),
                                 citations=len(h.get('citations') or []))
                            for i, h in enumerate(hyps)])


def deepen_brief(r):
    d = r.get('deepen') or {}
    links = d.get('links') or []
    return dict(status=r.get('answer_status'), lead_status=d.get('lead_status'),
                links=[dict(text=l.get('text'), status=l.get('status'),
                            support=len(l.get('support') or [])) for l in links],
                resolve_first=d.get('resolve_first'), test_plan=d.get('test_plan'))


def bridge_brief(r):
    b = r.get('abductive_bridge') or {}
    return dict(status=b.get('status'), promotion=b.get('promotion'),
                claim=b.get('claim') or b.get('text'), detail={k: b.get(k) for k in ('low', 'high', 'scaling') if k in b})


def main():
    state, out = Path(sys.argv[1]), Path(sys.argv[2])
    namespace = sys.argv[3] if len(sys.argv) > 3 else 'ecdlp'
    (out / 'receipts').mkdir(parents=True, exist_ok=True)
    log = dict(namespace=namespace, topics=[])
    with Appliance(namespace=namespace, state_dir=state) as app:
        for topic in TOPICS:
            s = uuid4().hex
            entry = dict(topic=topic, session=s)
            t0 = time.perf_counter()

            front = app.ask(f'Frontier: {topic}.', frontier={'screen': True}, session_id=s)
            entry['frontier'] = frontier_brief(front)
            (out / 'receipts' / f'frontier-{slug(topic)}.json').write_text(
                json.dumps({k: v for k, v in front.items() if k != 'reply'}, indent=1, default=str), 'utf-8')
            n = entry['frontier']['returned']
            print(f"FRONTIER {entry['frontier']['status']:>16}  {n:2d} hyps  {topic}", flush=True)

            entry['deepen'] = []
            for i in range(1, min(DEEPEN_TOP, n) + 1):
                dr = app.ask(f'Deepen idea {i}', session_id=s)
                entry['deepen'].append(dict(idea=i, **deepen_brief(dr)))
                (out / 'receipts' / f'deepen-{slug(topic)}-{i}.json').write_text(
                    json.dumps({k: v for k, v in dr.items() if k != 'reply'}, indent=1, default=str), 'utf-8')
                print(f"  DEEPEN idea {i}  {dr.get('answer_status')}  "
                      f"lead={entry['deepen'][-1]['lead_status']}", flush=True)

            bridge = app.ask(f'Research {topic}')
            entry['bridge'] = bridge_brief(bridge)
            entry['bridge']['research_status'] = bridge.get('answer_status')
            (out / 'receipts' / f'bridge-{slug(topic)}.json').write_text(
                json.dumps({k: v for k, v in bridge.items() if k != 'reply'}, indent=1, default=str), 'utf-8')
            print(f"  BRIDGE  {entry['bridge']['status']}  promotion={entry['bridge']['promotion']}", flush=True)

            entry['seconds'] = round(time.perf_counter() - t0, 1)
            log['topics'].append(entry)
    (out / 'frontier-run.json').write_text(json.dumps(log, indent=1, ensure_ascii=False, default=str), 'utf-8')
    print('\nWROTE', out / 'frontier-run.json', flush=True)


if __name__ == '__main__':
    main()
