"""Collect every lead from the receipts into one deduplicated list with its premises (quotes) and origin.

usage: collect_leads.py OUTDIR -> OUTDIR/leads.json
"""
import json, pathlib, re, sys

READ_AS = re.compile(r'\(read as ([^)]*)\)')


def norm(text):
    return ' '.join(text.casefold().split()).rstrip('.')


def main():
    out = pathlib.Path(sys.argv[1])
    leads: dict[str, dict] = {}

    def add(text, origin, **fields):
        key = norm(text)
        lead = leads.setdefault(key, dict(text=text, origins=[], **fields))
        lead['origins'].append(origin)
        for k, v in fields.items():
            if v and not lead.get(k):
                lead[k] = v

    for path in sorted((out / 'receipts').glob('*.json')):
        receipt = json.loads(path.read_text())
        result, run = receipt['result'], path.stem
        for task in result.get('task_results') or []:
            frontier = (task.get('result') or {}).get('frontier')
            for h in (frontier or {}).get('hypotheses') or []:
                add(h['text'], f'{run}:frontier', node='frontier', pattern=h.get('pattern'),
                    relation=h.get('relation'), anchors=h.get('anchors'), via=h.get('via'),
                    premises=[dict(subject=c.get('subject'), relation=c.get('relation'), object=c.get('object'),
                                   document_id=c['document_id'], quote=c['quote']) for c in h.get('citations') or []],
                    check=(h.get('check') or {}).get('verdict'))
        for h in (result.get('discovery_synthesis') or {}).get('hypotheses') or []:
            add(h['text'], f'{run}:synthesis', node='synthesis', pattern=h.get('pattern'), operator=h.get('operator'),
                subjects=h.get('subjects'), predicate=h.get('predicate'), object=h.get('object'), via=h.get('via'),
                premises=[dict(subject=p['subject'], relation=p['predicate'], object=p['object'],
                               document_id=p['evidence']['document_id'], quote=p['evidence']['quote'])
                          for p in h.get('premises') or []], score=h.get('score'))
        reply = receipt['reply']
        if 'Discovery synthesis on' in reply and not result.get('discovery_synthesis'):
            section = reply[reply.find('Discovery synthesis on'):]
            for m in re.finditer(r'^\d+\. \[UNVERIFIED_HYPOTHESIS\] (.*?) \((\w+), [\w_]+; score ([\d.]+).*?\n'
                                 r'\s+Established premises: ([^\n]*)', section, re.M):
                add(m[1], f'{run}:synthesis', node='synthesis', operator=m[2], score=float(m[3]),
                    premise_ids=[d.strip().rstrip('.') for d in m[4].split(',')])
    for lead in leads.values():
        lead['read_as'] = READ_AS.findall(lead['text'])
    rows = sorted(leads.values(), key=lambda l: (-len(l['origins']), l['text']))
    (out / 'leads.json').write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    print(len(rows), 'distinct leads from', sum(len(l['origins']) for l in rows), 'outputs')


if __name__ == '__main__':
    main()
