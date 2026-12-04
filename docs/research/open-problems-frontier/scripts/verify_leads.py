"""Verify every lead in leads.json with explicit, rule-based tests, then list the survivors for reading.

Tests (each lead gets every result, the first failure is its verdict):
  premises   each cited quote names the premise's subject and object (direction is read by hand)
  alias      a "(read as Y)" join between two different terms is an equivocation: the chain is broken
  generic    an endpoint is a generic word ("proof", "data", "rule", ...) so the lead says nothing
  form       divergent "stand or fall / move together because both rest on C" infers A<->B from C->A, C->B:
             invalid. Convergent "jointly support C" adds nothing to A->C and B->C: restatement.
             Chain A->B->C with faithful premises and no alias is a valid deduction.
  relevance  the lead names an open-problem or cross-field word
  stated     the conclusion's two endpoints already occur together in one cited quote: already known

usage: verify_leads.py OUTDIR -> OUTDIR/verified.json and a digest on stdout
"""
import json, pathlib, re, sys
from collections import Counter

from cpu_llm.term_relations import fold

GENERIC = set('''proof proposition data rule rules theory functions function steps step past infinity rate gain
organisms evolution conjecture conjectures numerical evidence standard conjectures weaker assumption unsolved problems
general series stronger bound strong bounds quite sharp bounds bounds representability hasse differential non
long term growth rates of species'''.split('\n')[0].split()) | {
    'numerical evidence', 'standard conjectures', 'weaker assumption', 'unsolved problems', 'general series',
    'stronger bound', 'strong bounds', 'quite sharp bounds', 'differential non', 'specific defined rules',
    'proof', 'proposition', 'data', 'rule', 'theory', 'functions', 'steps', 'step', 'past', 'infinity', 'rate',
    'gain', 'organisms', 'evolution', 'representability', 'hasse', 'conjecture'}
PROBLEM = re.compile(r'collatz|3n|syracuse|goldbach|erdos|straus|egyptian|unit fraction|riemann|zeta|critical line|'
                     r'ihara|ramanujan graph|random matrix|eigenvalue|gue|montgomery|pair correlation|hilbert|'
                     r'stopping time|martingale|random walk|automat|transducer|prime', re.I)
DIVERGENT = re.compile(r'stand or fall together|move together|both rest on|both depend on')
CONVERGENT = re.compile(r'jointly (?:support|drive|constrain)|each covering|effects may compound|may interact')


def f(text):
    return ' '.join(re.sub(r'[^a-z0-9 ]', ' ', fold(text or '')).split())


def endpoints(lead):
    if lead.get('anchors'):
        return [a for a in lead['anchors']]
    ends = list(lead.get('subjects') or []) + ([lead['object']] if lead.get('object') else [])
    if ends:
        return ends
    m = re.match(r'(.*?) may \w+ (.*?)(?: through .*)?$', lead['text'].rstrip('.'))
    return [m[1], m[2]] if m else []


def is_generic(term):
    t = f(re.sub(r'\(read as .*?\)', '', term))
    return t in {f(g) for g in GENERIC} or len(t.split()) == 0


def premise_ok(p):
    q, s, o = f(p['quote']), f(p.get('subject')), f(p.get('object'))
    if not s or not o:
        return 'unparsed'
    head = lambda t: t.split()[-1] if t else ''                        # noqa: E731
    si = q.find(s) if s in q else q.find(head(s))
    oi = q.find(o) if o in q else q.find(head(o))
    if si < 0 or oi < 0:
        return 'term_missing'
    return 'ok'          # word order is no test of direction (passives, conditionals): read by hand


def same_concept(a, b):
    a, b = f(a), f(b)
    strip = lambda t: re.sub(r's\b', '', t)                             # noqa: E731
    return strip(a) == strip(b) or strip(a) in strip(b) or strip(b) in strip(a)


def verify(lead):
    tests = {}
    premises = lead.get('premises') or []
    if premises:
        results = Counter(premise_ok(p) for p in premises)
        tests['premises'] = 'pass' if set(results) <= {'ok'} else f'fail:{dict(results)}'
    else:
        tests['premises'] = 'ids_only'
    aliases = re.findall(r'([\w$\\{} \-\'’]+?) \(read as ([^)]*)\)', lead['text'])
    broken = [(a.strip().split(' through ')[-1], b) for a, b in aliases if not same_concept(a.split(' through ')[-1], b)]
    tests['alias'] = 'pass' if not broken else f'fail:{broken[0][0].strip()} != {broken[0][1]}'
    ends = endpoints(lead)
    generic = [e for e in ends if is_generic(e)]
    tests['generic'] = 'pass' if not generic else f'fail:{generic}'
    text = lead['text']
    if DIVERGENT.search(text):
        tests['form'] = 'fail:invalid (common consequence read as equivalence)'
    elif CONVERGENT.search(text):
        tests['form'] = 'fail:restatement (two separate sufficient conditions)'
    else:
        tests['form'] = 'pass'
    tests['relevance'] = 'pass' if PROBLEM.search(text) else 'fail:off-problem'
    if len(ends) >= 2 and premises:
        a, c = f(ends[0]), f(ends[-1])
        tests['stated'] = 'fail:already stated' if any(a in f(p['quote']) and c in f(p['quote'])
                                                       for p in premises) else 'pass'
    order = ['premises', 'alias', 'generic', 'form', 'relevance', 'stated']
    first = next((f'{k}: {tests[k]}' for k in order if str(tests.get(k, 'pass')).startswith('fail')), None)
    return tests, first


def main():
    out = pathlib.Path(sys.argv[1])
    leads = json.loads((out / 'leads.json').read_text())
    verdicts = Counter()
    for lead in leads:
        lead['tests'], first = verify(lead)
        lead['verdict'] = first or 'survivor'
        verdicts[(first or 'survivor').split(':')[0]] += 1
    (out / 'verified.json').write_text(json.dumps(leads, indent=1, ensure_ascii=False))
    print('first failure:', dict(verdicts))
    print('\nSURVIVORS')
    for lead in leads:
        if lead['verdict'] == 'survivor':
            print(f"- [{lead['node']}/{lead.get('pattern')} x{len(lead['origins'])}] {lead['text']}")


if __name__ == '__main__':
    main()
