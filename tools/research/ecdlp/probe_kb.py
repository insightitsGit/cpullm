"""Ask coverage questions against the ECDLP namespace and record status, cited sources and the reply.

usage: python tools/research/ecdlp/probe_kb.py STATE_DIR OUT.json [NAMESPACE]
"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'src'))
from cpu_llm.pipeline import Appliance  # noqa: E402

# Plain "What is X?" asks refuse unless a passage defines X by that exact name, so coverage is measured with the
# report route, which quotes cited passages per topic. Each topic lists words a relevant passage should contain.
TOPICS = [
    ('the elliptic curve discrete logarithm problem', ['discrete log']),
    ('Pollard rho for the elliptic curve discrete logarithm', ['rho']),
    ('the Pohlig-Hellman algorithm', ['pohlig']),
    ('the baby-step giant-step algorithm', ['baby']),
    ('the MOV attack and pairings on elliptic curves', ['mov', 'pairing', 'menezes']),
    ('anomalous elliptic curves and the Smart attack', ['anomalous']),
    ('Semaev summation polynomials', ['summation polynomial', 'semaev']),
    ('the embedding degree of elliptic curves', ['embedding degree']),
    ('index calculus for elliptic curves', ['index calculus']),
    ('Shor algorithm for elliptic curve discrete logarithms', ['shor', 'quantum']),
    ('Hasse theorem on the number of points of an elliptic curve', ['hasse']),
    ('the negation map and parallel collision search in Pollard rho', ['negation', 'collision', 'distinguished']),
    ('Weil descent attacks on elliptic curves', ['weil descent', 'weil restriction', 'ghs']),
    ('elliptic curve discrete logarithm records', ['record', 'solved', 'challenge']),
    ('the curve secp256k1', ['secp256k1']),
    ('xedni calculus', ['xedni']),
]


def sources(reply):
    seen = []
    for item in reply.get('answer_evidence') or []:
        name = item.get('source') or item.get('document') or item.get('source_name') if isinstance(item, dict) else str(item)
        if name and name not in seen:
            seen.append(name)
    return seen[:4]


def main():
    state, out = Path(sys.argv[1]), Path(sys.argv[2])
    namespace = sys.argv[3] if len(sys.argv) > 3 else 'ecdlp'
    results = []
    with Appliance(namespace=namespace, state_dir=state) as app:
        for topic, words in TOPICS:
            question, options = f'Write a detailed report about {topic}', {}
            started = time.perf_counter()
            try:
                reply = app.ask(question, **options)
            except Exception as exc:                     # record and continue
                results.append(dict(question=question, error=repr(exc)))
                continue
            texts = [str(e.get('span') or e.get('chunk_text') or e.get('text') or '') if isinstance(e, dict) else str(e)
                     for e in reply.get('answer_evidence') or []]
            on_topic = sum(1 for t in texts if any(w in t.casefold() for w in words))
            results.append(dict(question=question, options=options, status=reply.get('answer_status'),
                                evidence=len(texts), on_topic=on_topic,
                                seconds=round(time.perf_counter() - started, 1), sources=sources(reply),
                                text=(reply.get('reply') or {}).get('text') or reply.get('text')))
            row = results[-1]
            print(f"{row['status']:>22}  evidence {row['evidence']:2d}  on-topic {row['on_topic']:2d}  {topic}", flush=True)
    out.write_text(json.dumps(results, indent=1, ensure_ascii=False, default=str), 'utf-8')


if __name__ == '__main__':
    main()
