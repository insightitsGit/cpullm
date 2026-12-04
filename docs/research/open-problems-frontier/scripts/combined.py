"""Frontier and Discovery Synthesis started from the semantic reframing results instead of the bare problem name.

For each problem, the reframing receipt (docs/research/derive-node/semantic-reframe-corpus-run.json) gives checked
frames (equivalent forms, necessary conditions, generalizations), abduction results and cross-field proposals.

1. Frontier, research mode (Frontier -> Deepen -> bridge -> Discovery Synthesis), on each checked frame and each
   tested cross-field analogue, as the topic.
2. Discovery Synthesis seeded directly with the frames and proposals as candidates; each premise is the relation-table
   row it came from, with its source sentence.

Every output stays UNVERIFIED_HYPOTHESIS; nothing is promoted or indexed.

usage: combined.py REFRAME.json OUTDIR NAMESPACE [TABLE.json ...] [--only NAME[,NAME]]
"""
import json, pathlib, re, resource, sys, time

from cpu_llm.compound.discovery.candidates import Candidate, Premise
from cpu_llm.compound.discovery.synthesis import run_synthesis
from cpu_llm.compound.schemas import EvidenceRef
from cpu_llm.pipeline import Appliance
from cpu_llm.semantic_reframe import key
from cpu_llm.term_relations import RelationTable, base_table, load_table

ORCH = dict(mode='research', deepen_top=2, synthesis='auto', max_seconds=300)
CHECKED = {'agrees_on_range', 'no_witness_on_range', 'not_checkable_on_a_finite_range'}
MAX_FRAMES, MAX_ANALOGS, MAX_WORDS = 6, 3, 12
_REL = re.compile(r'^(\w+)\((.*)\)$')
# Which way a frame's relation runs, as a logical support: (subject, object) of the seed.
DIRECTION = dict(reformulation='frame->term', necessary_condition='term->frame', generalization='frame->term',
                 refutation_route='frame-|term', special_case='term->frame', sufficient_condition='frame->term')
# Frame kinds that state no logical direction (a related object, not a consequence or a sufficient condition).
NO_DIRECTION = {'related_map'}


def slug(text):
    return ''.join(ch if ch.isalnum() else '-' for ch in text.casefold()).strip('-')[:60]


def table_index(paths):
    table = base_table()
    for path in paths:
        table.extend(load_table(path).rows)
    index = {}
    for row in table.rows:
        index.setdefault((row.relation, key(row.subject), key(row.object)), row)
    return index


def premise_for(statement, index):
    match = _REL.match(statement or '')
    if not match:
        return None
    relation, inner = match[1], match[2]
    for cut in [m.start() for m in re.finditer(', ', inner)]:
        row = index.get((relation, key(inner[:cut]), key(inner[cut + 2:])))
        if row is not None:
            return Premise(subject=row.subject, predicate=row.relation, object=row.object,
                           evidence=EvidenceRef(document_id=row.source, quote=row.span or statement,
                                                source_class='relation_table'))
    return None


def seeds_for(receipt, index):
    term, seeds = receipt['term'], []
    for frame in receipt['frames']:
        if len(frame['frame'].split()) > MAX_WORDS or frame['kind'] in NO_DIRECTION:
            continue
        premises = tuple(p for p in (premise_for(step['statement'], index) for step in frame.get('proof') or ()) if p)
        if not premises:
            continue
        way = DIRECTION.get(frame['kind'])
        if way is None:
            continue
        subject, obj = (frame['frame'], term) if way.startswith('frame') else (term, frame['frame'])
        predicate = 'undermines' if '-|' in way else 'supports'
        status = (frame.get('check') or {}).get('status', 'unchecked')
        seeds.append(Candidate(subjects=(subject,), predicate=predicate, object=obj, pattern='direct',
                               text=f'{subject} may {predicate[:-1]} {obj} ({frame["kind"]}; check: {status}).',
                               producer='semantic_reframe', premises=premises,
                               assumptions=(f'frame kind {frame["kind"]}, computational check {status}',),
                               origin_id=frame.get('step')))
    for item in receipt.get('proposals') or []:
        if item.get('kind') != 'analogy' or len(str(item.get('analog', '')).split()) > MAX_WORDS:
            continue
        premise = premise_for(item.get('field_relation'), index)
        if premise is None:
            continue
        test = item.get('test') or {}
        seeds.append(Candidate(subjects=(item['anchor'],), predicate='supports' if item['relation'] in (
                                   'implies', 'predicts', 'equivalent') else 'affects',
                               object=item['transferred'], pattern='direct',
                               text=f"{item['anchor']} may be analogous to {item['transferred']} (analogy via {item['analog']}; "
                                    f"test: {test.get('name', 'none')} {test.get('verdict', '')}).".replace(' )', ')'),
                               producer='semantic_proposal', premises=(premise,),
                               assumptions=(f"shared words {', '.join(item.get('shared') or [])}",)))
    return seeds


def topics_for(receipt):
    frames = [f['frame'] for f in receipt['frames']
              if (f.get('check') or {}).get('status') in CHECKED and len(f['frame'].split()) <= MAX_WORDS]
    analogs = [p['analog'] for p in receipt.get('proposals') or []
               if p.get('test') and len(str(p.get('analog', '')).split()) <= MAX_WORDS]
    analogs += [p['analog'] for p in receipt.get('proposals') or []
                if p.get('field') in ('arxiv_cross', 'wikipedia') and len(str(p.get('analog', '')).split()) <= 6]
    return list(dict.fromkeys(frames))[:MAX_FRAMES] + list(dict.fromkeys(analogs))[:MAX_ANALOGS]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    reframe_path, out, namespace, tables = pathlib.Path(args[0]), pathlib.Path(args[1]), args[2], args[3:]
    only = next((a.split('=', 1)[1].split(',') for a in sys.argv if a.startswith('--only=')), None)
    (out / 'receipts').mkdir(parents=True, exist_ok=True)
    reframes = json.loads(reframe_path.read_text())
    index = table_index(tables)
    log_path = out / 'runs.json'
    log = json.loads(log_path.read_text()) if '--seeded-only' in sys.argv and log_path.exists() else dict(runs=[])
    log['namespace'] = namespace
    log['runs'] = [r for r in log['runs'] if r['kind'] != 'seeded_synthesis']
    with Appliance(namespace=namespace) as app:
        rows, _ = app.index.strict_source_rows(None)
        log['chunks'] = len(rows)
        for name, receipt in reframes.items():
            if name == 'table' or (only and name not in only):
                continue
            for topic in ([] if '--seeded-only' in sys.argv else topics_for(receipt)):
                t0 = time.perf_counter()
                result = app.ask(f'Frontier: {topic}.', orchestration=ORCH)
                seconds = round(time.perf_counter() - t0, 1)
                (out / 'receipts' / f'frontier-{name}-{slug(topic)}.json').write_text(json.dumps(dict(
                    prompt=f'Frontier: {topic}.', seconds=seconds,
                    result={k: v for k, v in result.items() if k != 'reply'}, reply=result['reply']['text']),
                    indent=1, ensure_ascii=False, default=str))
                tasks = [(t['capability'].split('.')[-1], t['status']) for t in result.get('task_results') or []]
                log['runs'].append(dict(problem=name, kind='frontier', topic=topic, seconds=seconds,
                                        answer_status=result['answer_status'], tasks=tasks))
                print('frontier', name, '|', topic, '|', result['answer_status'], tasks, seconds, flush=True)
            seeds = seeds_for(receipt, index)
            t0 = time.perf_counter()
            synthesis = run_synthesis(receipt['term'], rows, seeds=seeds, app=app, run_id=f'seeded-{name}')
            seconds = round(time.perf_counter() - t0, 1)
            (out / 'receipts' / f'seeded-{name}.json').write_text(json.dumps(dict(
                prompt=f'seeded synthesis: {receipt["term"]}', seconds=seconds,
                result=dict(discovery_synthesis=synthesis, task_results=[], answer_status=synthesis['status'],
                            orchestration=dict(hypotheses_promoted=0, index_writes=0)),
                reply=synthesis['report'], seeds=[s.public() for s in seeds]), indent=1, ensure_ascii=False,
                default=str))
            log['runs'].append(dict(problem=name, kind='seeded_synthesis', topic=receipt['term'], seeds=len(seeds),
                                    seconds=seconds, status=synthesis['status'],
                                    returned=len(synthesis['hypotheses']),
                                    by_operator=dict(synthesis.get('operator_contributions') or {})))
            print('seeded', name, len(seeds), 'seeds ->', synthesis['status'], len(synthesis['hypotheses']),
                  dict(synthesis.get('operator_contributions') or {}), seconds, flush=True)
    log['max_rss_mb'] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
    log_path.write_text(json.dumps(log, indent=1, ensure_ascii=False, default=str))


if __name__ == '__main__':
    main()
