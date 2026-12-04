"""Summarize the receipts: per run, what Frontier, Deepen and Discovery Synthesis returned, and how many of the
hypotheses name the topic's distinctive words (a topic-drift measure).

usage: summarize.py OUTDIR  -> writes OUTDIR/summary.json and prints a digest
"""
import json, pathlib, re, sys

DISTINCT = {'Collatz conjecture': ['collatz', '3n+1', 'syracuse'], 'Goldbach conjecture': ['goldbach'],
            'Erdős–Straus conjecture': ['erdős–straus', 'erdos-straus', 'egyptian', 'unit fraction'],
            'Riemann hypothesis': ['riemann', 'zeta'], 'zeros of the Riemann zeta function': ['zeta', 'riemann'],
            'Ihara zeta function': ['ihara', 'graph'], 'random matrix theory': ['random matrix', 'eigenvalue', 'gue'],
            'stopping time of the Collatz map': ['collatz', 'stopping'],
            'Riemann zeta zeros and random matrix theory': ['zeta', 'riemann', 'random matrix', 'eigenvalue'],
            'Ihara zeta function and the Riemann hypothesis': ['ihara', 'zeta', 'riemann'],
            'Collatz stopping time and random walk': ['collatz', 'stopping', 'random walk'],
            'Collatz map and finite automata': ['collatz', 'automat', 'transducer'],
            'Erdős–Straus conjecture and Egyptian fractions': ['erdős–straus', 'erdos', 'egyptian', 'unit fraction'],
            'Goldbach conjecture and the circle method': ['goldbach', 'circle method']}
LEAD = re.compile(r'^\d+\. \[UNVERIFIED_HYPOTHESIS\] (.*?) \((\w+), (\w+); score ([\d.]+)', re.M)


def on_topic(texts, words):
    hits = sum(any(w in t.casefold() for w in words) for t in texts)
    return f'{hits}/{len(texts)}'


def main():
    out = pathlib.Path(sys.argv[1])
    log = json.loads((out / 'runs.json').read_text())
    rows = []
    for run in log['runs']:
        kind, topic = run['kind'], run['topic']
        slug = ''.join(ch if ch.isalnum() else '-' for ch in topic.casefold()).strip('-')[:60]
        receipt = json.loads((out / 'receipts' / f'{kind}-{slug}.json').read_text())
        result, reply = receipt['result'], receipt['reply']
        row = dict(kind=kind, topic=topic, seconds=receipt['seconds'], answer_status=result.get('answer_status'),
                   promoted=result['orchestration'].get('hypotheses_promoted'),
                   index_writes=result['orchestration'].get('index_writes'),
                   tasks=[(t['capability'], t['status']) for t in result.get('task_results') or []])
        frontier = next((t['result']['frontier'] for t in result.get('task_results') or []
                         if t.get('result') and 'frontier' in t['result']), None)
        if frontier:
            texts = [h['text'] for h in frontier['hypotheses']]
            row['frontier'] = dict(status=frontier['status'], generated=frontier['candidates_generated'],
                                   passed=frontier['candidates_passed'], returned=len(texts),
                                   focus_terms=frontier['focus_terms'], shortage=frontier.get('shortage'),
                                   on_topic=on_topic(texts, DISTINCT[topic]), top=texts[:5])
        section = reply[reply.find('Discovery synthesis on'):] if 'Discovery synthesis on' in reply else ''
        leads = LEAD.findall(section)
        if leads:
            head = section.splitlines()[0]
            row['synthesis'] = dict(header=head, returned=len(leads),
                                    on_topic=on_topic([l[0] for l in leads], DISTINCT[topic]),
                                    by_operator={op: sum(1 for l in leads if l[1] == op) for op in {l[1] for l in leads}},
                                    top=[dict(text=l[0], operator=l[1], score=float(l[3])) for l in leads[:5]])
        rows.append(row)
        print(f"\n## {kind}: {topic}  [{row['answer_status']}, {row['seconds']}s, promoted={row['promoted']}]")
        if frontier:
            f = row['frontier']
            print(f"  Frontier: {f['returned']} returned of {f['generated']} generated; on-topic {f['on_topic']}; "
                  f"focus {f['focus_terms']}")
            for t in f['top'][:3]:
                print('   -', t)
        if 'synthesis' in row:
            s = row['synthesis']
            print(f"  Synthesis: {s['header'][:140]}; on-topic {s['on_topic']}; {s['by_operator']}")
            for t in s['top'][:3]:
                print(f"   - ({t['operator']}, {t['score']}) {t['text']}")
    (out / 'summary.json').write_text(json.dumps(dict(chunks=log.get('chunks'), ingest=log.get('ingest'),
                                                      runs=rows), indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main()
