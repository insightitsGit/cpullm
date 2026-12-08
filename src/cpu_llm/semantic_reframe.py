"""Semantic reframing: restate a problem through term relations, then infer and check.

Input is only the term-relation table written at ingest (``cpu_llm.term_relations``). Nothing here searches a
corpus at question time.

1. **Deduction.** Application-owned composition rules (``RULES``) close the stated math relations: equivalence,
   conjugacy, implication, special cases, is-a, and the contrapositive (the only rule that writes ``logic``
   rows). Every derived relation keeps a replayable proof: rule id, parent step ids, and the source chunks.
2. **Frames.** From the closure, the problem's frames are its reformulations (equivalent), necessary conditions
   (it implies them), sufficient conditions (they imply it), refutation routes (they imply it is false),
   generalizations (it is a special case of them), and related maps (conjugate or is-a frames of terms that
   share the problem's name).
3. **Word layer.** How strongly people connect a frame's terms with the problem's terms, as normalized PMI over
   the table's sentence cooccurrences; ``relations.relation_hands`` lists the terms one to three hands away.
   A frame that is valid by stated relations but weakly connected in text is the less-trodden kind.
4. **Checks.** Each frame with a known computable form is compared with the problem, integer by integer, on a
   bounded range by the Math node. Agreement is evidence for the range, never a proof.
5. **Abduction.** A Math-node observation is matched to the objects of ``predicts`` rows; the subject becomes a
   hypothesis, and its quantitative prediction, where one is known, is tested.
6. **Induction.** A computed series is fitted by a few law families on its first part and judged on the held-out
   rest.

No result is labelled proved. Statuses: ``stated`` (a source sentence says it), ``deduced`` (composed from stated
relations by the rules), ``agrees_on_range`` / ``disagrees`` (computed), ``hypothesis`` (abductive),
``generalization`` (inductive, held-out).
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import time
from typing import Any

SCHEMA = 'semantic-reframe-v1'
MAX_DEPTH = 3
MAX_STEPS = 5000

RULES = {
    'equivalent.symmetric.v1': 'equivalent(x,y) -> equivalent(y,x)',
    'conjugate.symmetric.v1': 'conjugate(x,y) -> conjugate(y,x)',
    'inverse.symmetric.v1': 'inverse_of(x,y) -> inverse_of(y,x)',
    'equivalent.transitive.v1': 'equivalent(x,y) & equivalent(y,z) -> equivalent(x,z)',
    'conjugate.transitive.v1': 'conjugate(x,y) & conjugate(y,z) -> conjugate(x,z)',
    'implies.transitive.v1': 'implies(x,y) & implies(y,z) -> implies(x,z)',
    'equivalent.implies.v1': 'equivalent(x,y) & implies(y,z) -> implies(x,z)',
    'implies.equivalent.v1': 'implies(x,y) & equivalent(y,z) -> implies(x,z)',
    'special_case.transitive.v1': 'special_case_of(x,y) & special_case_of(y,z) -> special_case_of(x,z)',
    'equivalent.special_case.v1': 'equivalent(x,y) & special_case_of(y,z) -> special_case_of(x,z)',
    'is_a.transitive.v1': 'is_a(x,y) & is_a(y,z) -> is_a(x,z)',
    'logic.contrapositive.v1': 'implies(x,y) -> implies(not y, not x)',
    'equivalent.substitution.v1': 'equivalent(x,y) & equivalent(u,v) & u occurs in y -> equivalent(x, y[u := v])',
}
_SYMMETRIC = {'equivalent': 'equivalent.symmetric.v1', 'conjugate': 'conjugate.symmetric.v1',
              'inverse_of': 'inverse.symmetric.v1'}
_COMPOSE = {('equivalent', 'equivalent'): ('equivalent', 'equivalent.transitive.v1'),
            ('conjugate', 'conjugate'): ('conjugate', 'conjugate.transitive.v1'),
            ('implies', 'implies'): ('implies', 'implies.transitive.v1'),
            ('equivalent', 'implies'): ('implies', 'equivalent.implies.v1'),
            ('implies', 'equivalent'): ('implies', 'implies.equivalent.v1'),
            ('special_case_of', 'special_case_of'): ('special_case_of', 'special_case.transitive.v1'),
            ('equivalent', 'special_case_of'): ('special_case_of', 'equivalent.special_case.v1'),
            ('is_a', 'is_a'): ('is_a', 'is_a.transitive.v1')}
PROBLEM_TERMS = {'collatz': 'collatz conjecture', 'goldbach': 'goldbach conjecture',
                 'erdos_straus': 'erdős–straus conjecture', 'riemann': 'riemann hypothesis',
                 'twin_prime': 'twin prime conjecture', 'legendre': "legendre's conjecture",
                 'odd_perfect': 'odd perfect number conjecture'}


def _digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()[:16]


def key(phrase: str) -> str:
    """The matching key of a phrase: 'an unbounded trajectory exists' and 'unbounded trajectory' meet."""
    from cpu_llm.term_relations import fold
    out = re.sub(r'\s+exists$', '', fold(phrase.strip()))
    out = re.sub(r"['’]s\b", '', out).replace('"', '').replace('“', '').replace('”', '')
    return re.sub(r'^(?:a|an|the|some)\s+', '', out).strip()


def negate(phrase: str) -> str:
    text = phrase.strip()
    if text.endswith(' is false'):
        return text[:-len(' is false')]
    if text.endswith(' exists'):
        return 'no ' + re.sub(r'^(?:a|an|some)\s+', '', text[:-len(' exists')])
    if text.startswith('no '):
        return text[3:] + ' exists'
    if text.startswith('not '):
        return text[4:]
    return text + ' is false'


# ----------------------------------------------------------------------------------------------------------
# 1. Deduction


CLOSED = frozenset({'equivalent', 'conjugate', 'implies', 'special_case_of', 'inverse_of', 'is_a', 'predicts'})
MAX_FACTS = 20_000


AMBIGUOUS_NAME = 40          # a name shared by more phrases than this names many things (Riemann surface, ...)


def _named_phrases(phrases, target: str) -> set[str]:
    """Phrases that name the problem: those with its name word ('collatz map on 2-adic integers'), or, when that
    word names many different things, those with the whole term ('generalized riemann hypothesis')."""
    name_word = target.split()[0] if target else ''
    if len(name_word) <= 3:
        return set()
    named = {p for p in phrases if name_word in p.split() and p != target}
    if len(named) > AMBIGUOUS_NAME:
        named = {p for p in named if target in p}
    return named


def _node(phrase: str) -> str:
    """A phrase and its negation are one node: 'collatz conjecture is false' meets 'collatz conjecture'."""
    out = re.sub(r'\s+is false$', '', key(phrase))
    return re.sub(r'^no\s+', '', out)


def neighborhood(table, focus: str, *, radius: int = 3, max_facts: int = MAX_FACTS) -> list:
    """The math rows within ``radius`` phrase hops of ``focus`` (either direction), at most ``max_facts``."""
    by_phrase: dict[str, list] = {}
    for row in table.rows:
        if row.kind == 'math' and row.relation in CLOSED:
            by_phrase.setdefault(_node(row.subject), []).append(row)
            by_phrase.setdefault(_node(row.object), []).append(row)
    inner = {key(r.subject): None for r in table.rows if r.kind == 'math' and r.relation == 'equivalent'
             and len(key(r.subject).split()) >= 2}
    patterns = {u: _constituent(u) for u in inner}
    seen_rows: dict[int, Any] = {}
    named = _named_phrases(by_phrase, _node(focus))
    frontier = {_node(focus)} | set(sorted(named)[:200])   # phrases that name the problem start the walk too
    seen = set(frontier)
    for _ in range(radius):
        nxt = set()
        for item in list(frontier):             # a named term inside a reached statement is reached too
            for u, pattern in patterns.items():
                if u != item and u not in seen and u in item and pattern.search(item):
                    seen.add(u)
                    frontier.add(u)
        for item in frontier:
            for row in by_phrase.get(item, []):
                if len(seen_rows) >= max_facts:
                    return list(seen_rows.values())
                seen_rows[id(row)] = row
                for other in (_node(row.subject), _node(row.object)):
                    if other not in seen:
                        seen.add(other)
                        nxt.add(other)
        frontier = nxt
    return list(seen_rows.values())


_DETERMINERS = r'(?:every|each|a|an|the|of|in|is|are|to|by|no|any|all|some|than|as|that)'


def _constituent(term: str):
    """``term`` as a whole noun phrase: at the start, or after a determiner or preposition, never as a modifier
    inside a longer noun ('odd goldbach conjecture' does not contain the proposition 'goldbach conjecture')."""
    return re.compile(rf'(^|\b{_DETERMINERS}\s){re.escape(term)}\b')


def deduce(table, *, max_depth: int = MAX_DEPTH, max_steps: int = MAX_STEPS, focus: str | None = None) -> dict:
    """The bounded closure of the table's math relations (only those near ``focus`` when given).
    Returns {steps, by_fact, capped}."""
    steps: dict[str, dict] = {}
    by_fact: dict[tuple, dict] = {}
    capped = False

    def add(subject, relation, obj, rule, parents, sources, depth, span=None):
        nonlocal capped
        fact = (key(subject), relation, key(obj))
        if fact in by_fact or fact[0] == fact[2]:
            return None
        if len(steps) >= max_steps:
            capped = True
            return None
        payload = dict(subject=subject, relation=relation, object=obj, rule=rule, parents=parents,
                       sources=sorted(set(sources)), depth=depth)
        step = dict(id=_digest(payload), **payload)
        if span:
            step['span'] = span
        steps[step['id']] = step
        by_fact[fact] = step
        return step

    rows = neighborhood(table, focus) if focus else [r for r in table.rows if r.kind == 'math' and r.relation in CLOSED]
    for row in rows:
        add(row.subject, row.relation, row.object, 'STATED', [], [row.source], 0, row.span)
    for depth in range(1, max_depth + 1):
        current = sorted(by_fact.values(), key=lambda s: (s['depth'], s['id']))
        by_subject: dict[str, list[dict]] = {}
        for step in current:
            by_subject.setdefault(key(step['subject']), []).append(step)
        new = []
        for step in current:
            if step['relation'] in _SYMMETRIC:
                new.append((step['object'], step['relation'], step['subject'], _SYMMETRIC[step['relation']],
                            [step['id']], step['sources']))
            if step['relation'] == 'implies' and step['rule'] != 'logic.contrapositive.v1':
                new.append((negate(step['object']), 'implies', negate(step['subject']), 'logic.contrapositive.v1',
                            [step['id']], step['sources']))
            if step['relation'] == 'equivalent':
                for inner in current:
                    u = key(inner['subject'])
                    if (inner['relation'] == 'equivalent' and inner['rule'] == 'STATED' and len(u.split()) >= 2
                            and u != key(step['object']) and _constituent(u).search(key(step['object']))):
                        replaced = _constituent(u).sub(lambda m: m.group(1) + key(inner['object']),
                                                       key(step['object']), count=1)
                        new.append((step['subject'], 'equivalent', replaced, 'equivalent.substitution.v1',
                                    [step['id'], inner['id']], step['sources'] + inner['sources']))
            for right in by_subject.get(key(step['object']), []):
                composed = _COMPOSE.get((step['relation'], right['relation']))
                if composed:
                    new.append((step['subject'], composed[0], right['object'], composed[1],
                                [step['id'], right['id']], step['sources'] + right['sources']))
        changed = False
        for subject, relation, obj, rule, parents, sources in new:
            if add(subject, relation, obj, rule, parents, sources, depth):
                changed = True
        if capped or not changed:
            break
    return dict(steps=steps, by_fact=by_fact, capped=capped)


def proof(closure: dict, step_id: str) -> list[dict]:
    """The steps a derived relation rests on, leaves first."""
    out, seen = [], set()

    def walk(sid):
        if sid in seen:
            return
        seen.add(sid)
        step = closure['steps'][sid]
        for parent in step['parents']:
            walk(parent)
        out.append(dict(id=sid, statement=f"{step['relation']}({step['subject']}, {step['object']})",
                        rule=step['rule'], sources=step['sources']))
    walk(step_id)
    return out


def verify(closure: dict, step_id: str, table) -> bool:
    """Replay a proof: every leaf is a stated row in ``table``, every inner step follows from its parents."""
    stated = {(key(r.subject), r.relation, key(r.object), r.source) for r in table.rows if r.kind == 'math'}
    for item in proof(closure, step_id):
        step = closure['steps'][item['id']]
        if step['rule'] == 'STATED':
            if not any((key(step['subject']), step['relation'], key(step['object']), s) in stated
                       for s in step['sources']):
                return False
            continue
        parents = [closure['steps'][p] for p in step['parents']]
        if step['rule'] == 'equivalent.substitution.v1':
            outer, inner = parents if len(parents) == 2 else (None, None)
            ok = (outer is not None and inner['relation'] == 'equivalent' and outer['relation'] == 'equivalent'
                  and key(step['object']) == _constituent(key(inner['subject'])).sub(
                      lambda m: m.group(1) + key(inner['object']), key(outer['object']), count=1))
        elif step['rule'] in _SYMMETRIC.values():
            ok = len(parents) == 1 and key(parents[0]['subject']) == key(step['object'])
        elif step['rule'] == 'logic.contrapositive.v1':
            ok = (len(parents) == 1 and key(negate(parents[0]['object'])) == key(step['subject'])
                  and key(negate(parents[0]['subject'])) == key(step['object']))
        else:
            ok = (len(parents) == 2 and key(parents[0]['object']) == key(parents[1]['subject'])
                  and _COMPOSE.get((parents[0]['relation'], parents[1]['relation']), (None, None))[1] == step['rule'])
        if not ok:
            return False
    return True


# ----------------------------------------------------------------------------------------------------------
# 2. Frames and 3. the word layer


def problem_term(problem: str) -> str:
    from cpu_llm.derive_assist import open_problem
    name = open_problem(problem)
    if name in PROBLEM_TERMS:
        return PROBLEM_TERMS[name]
    from cpu_llm.term_relations import phrase
    return phrase(re.sub(r'^\s*(?:please\s+)?(?:prove|disprove|solve|show|settle|resolve|explain)\s+(?:that\s+)?', '',
                         problem, flags=re.I))


def frames(closure: dict, term: str) -> list[dict]:
    target = key(term)
    named = _named_phrases({s for s, _, _ in closure['by_fact']}, target)
    out = []
    for (subject, relation, obj), step in closure['by_fact'].items():
        kind = None
        if subject == target and relation == 'equivalent':
            kind = 'reformulation'
        elif subject == target and relation == 'implies':
            kind = 'necessary_condition'
        elif obj == target and relation == 'implies':
            kind = 'sufficient_condition'
        elif obj == key(negate(term)) and relation == 'implies':
            kind = 'refutation_route'
        elif subject == target and relation == 'special_case_of':
            kind = 'generalization'
        elif (subject in named and relation in ('conjugate', 'is_a',
                                                                                   'special_case_of')):
            kind = 'related_map'
        if kind:
            if kind == 'related_map' and relation == 'is_a' and len(obj.split()) > 8:
                continue
            other = step['subject'] if obj == target or kind in ('sufficient_condition', 'refutation_route') \
                else step['object']
            out.append(dict(kind=kind, frame=other, relation=f"{step['relation']}({step['subject']}, "
                            f"{step['object']})", step=step['id'], depth=step['depth'],
                            status='stated' if step['rule'] == 'STATED' else 'deduced',
                            sources=step['sources']))
    return sorted(out, key=lambda f: (f['kind'], f['depth'], f['frame']))


def related_results(table, term: str, limit: int = 40) -> list[dict]:
    """ProofWiki results filed under the problem's category, and definitions with proved equivalents."""
    target = key(term)
    out = []
    for row in table.rows:
        if row.relation == 'in_category' and key(row.object) == target:
            out.append(dict(kind='related_result', frame=row.subject, relation=f'in_category({row.subject}, '
                            f'{row.object})', status='stated', sources=[row.source]))
    return sorted(out, key=lambda r: r['frame'])[:limit]


def strongest(table, text: str, limit: int = 12) -> list[tuple[str, float]]:
    """Terms most strongly associated (NPMI over sentence cooccurrence) with the terms of ``text``."""
    from cpu_llm.term_relations import terms_in
    pairs, counts, total = _cooccurrence(table)
    seeds = [t for t in terms_in(text) if t not in HUBS]
    scores: dict[str, float] = {}
    for (a, b), joint in pairs.items():
        for seed, other in ((a, b), (b, a)):
            if seed in seeds and other not in seeds and joint >= 3 and counts.get(seed) and counts.get(other):
                p_ab, p_a, p_b = joint / total, counts[seed] / total, counts[other] / total
                value = math.log(p_ab / (p_a * p_b)) / -math.log(p_ab)
                scores[other] = max(scores.get(other, -1.0), value)
    return [(t, round(v, 3)) for t, v in sorted(scores.items(), key=lambda kv: -kv[1])[:limit]]


def association(table, left: str, right: str) -> float | None:
    """Mean normalized PMI between the math terms of two phrases over the table's sentence cooccurrences."""
    from cpu_llm.term_relations import terms_in
    pairs, counts, total = _cooccurrence(table)
    a_terms, b_terms = terms_in(left), terms_in(right)
    scores = []
    for a in a_terms:
        for b in b_terms:
            if a == b:
                continue
            joint = pairs.get(tuple(sorted((a, b))), 0)
            if not counts.get(a) or not counts.get(b):
                continue
            if joint == 0:
                scores.append(-1.0)
                continue
            p_ab, p_a, p_b = joint / total, counts[a] / total, counts[b] / total
            scores.append(math.log(p_ab / (p_a * p_b)) / -math.log(p_ab) if p_ab < 1 else 1.0)
    return round(sum(scores) / len(scores), 3) if scores else None


_COOC: dict[int, tuple] = {}


def _cooccurrence(table):
    if id(table) not in _COOC:
        _COOC.clear()
        _COOC[id(table)] = table.cooccurrence()
    return _COOC[id(table)]


def word_hands(table, text: str) -> dict[int, list[str]]:
    from cpu_llm.relations import relation_hands
    from cpu_llm.term_relations import terms_in
    from prismrag_patch.store.types import GraphEdge
    edges = [GraphEdge(r.subject, r.object, 'cooccurs', 1.0) for r in table.rows if r.relation == 'cooccurs']
    seeds = [t for t in terms_in(text) if t not in HUBS]
    return relation_hands(edges, seeds, limit=12)


HUBS = frozenset({'conjecture', 'number', 'integer', 'theorem', 'set', 'function', 'map'})


# ----------------------------------------------------------------------------------------------------------
# 4. Checks: a frame against the problem, integer by integer


def _sieve(limit: int) -> bytearray:
    flags = bytearray([1]) * (limit + 1)
    flags[0:2] = b'\x00\x00'
    for p in range(2, int(limit ** 0.5) + 1):
        if flags[p]:
            flags[p * p::p] = bytearray(len(flags[p * p::p]))
    return flags


def _goldbach_set(limit_n: int) -> set[int]:
    """n in [2, limit_n] with 2n a sum of two primes."""
    prime = _sieve(2 * limit_n)
    primes = [p for p in range(2, 2 * limit_n + 1) if prime[p]]
    out = set()
    for n in range(2, limit_n + 1):
        for p in primes:
            if p > n:
                break
            if prime[2 * n - p]:
                out.add(n)
                break
    return out


def check_midpoint(limit_n: int = 20_000) -> dict:
    prime = _sieve(2 * limit_n)
    midpoint = {n for n in range(2, limit_n + 1) if any(prime[n - d] and prime[n + d] for d in range(0, n - 1))}
    goldbach = _goldbach_set(limit_n)
    diff = sorted(midpoint ^ goldbach)
    return dict(range=[2, limit_n], agree=not diff, both=len(midpoint & goldbach), differ=diff[:10],
                detail='n is the midpoint of two primes  vs  2n is a sum of two primes')


def check_sumset(limit_n: int = 20_000) -> dict:
    prime = _sieve(2 * limit_n)
    primes = [p for p in range(2, 2 * limit_n + 1) if prime[p]]
    sums = set()
    for i, p in enumerate(primes):
        for q in primes[i:]:
            if p + q > 2 * limit_n:
                break
            sums.add(p + q)
    sumset = {n for n in range(2, limit_n + 1) if 2 * n in sums}
    goldbach = _goldbach_set(limit_n)
    diff = sorted(sumset ^ goldbach)
    return dict(range=[2, limit_n], agree=not diff, both=len(sumset & goldbach), differ=diff[:10],
                detail='2n in the sumset P + P  vs  2n is a sum of two primes')


def check_backward_tree(limit_n: int = 10_000, cap: int = 2_000_000) -> dict:
    """n in the backward tree of 1 with every value <= cap  vs  the trajectory of n reaches 1 below cap."""
    tree, frontier = {1}, [1]
    while frontier:
        nxt = []
        for m in frontier:
            for child in ([2 * m] + ([(m - 1) // 3] if m % 6 == 4 and m > 4 else [])):
                if child <= cap and child not in tree:
                    tree.add(child)
                    nxt.append(child)
        frontier = nxt
    forward = set()
    for n in range(1, limit_n + 1):
        value, ok = n, True
        while value != 1:
            value = value // 2 if value % 2 == 0 else 3 * value + 1
            if value > cap:
                ok = False
                break
        if ok:
            forward.add(n)
    backward = {n for n in range(1, limit_n + 1) if n in tree}
    diff = sorted(backward ^ forward)
    return dict(range=[1, limit_n], cap=cap, agree=not diff, both=len(backward & forward), differ=diff[:10],
                detail=f'n in the backward tree of 1 (values <= {cap})  vs  the trajectory of n reaches 1 '
                       f'(values <= {cap}); {limit_n - len(forward)} n exceed the cap on the way')


def check_weak_goldbach(limit_n: int = 20_000) -> dict:
    """Necessary condition: where Goldbach holds up to 2N, every odd m in [7, 2N + 3] is a sum of three primes."""
    prime = _sieve(2 * limit_n + 3)
    goldbach = _goldbach_set(limit_n)
    odd = [m for m in range(7, 2 * limit_n + 4, 2)]
    implied = [m for m in odd if (m - 3) // 2 in goldbach]
    return dict(range=[7, 2 * limit_n + 3], agree=len(implied) == len(odd), both=len(implied), differ=[],
                detail='each odd m >= 7 is 3 + (m - 3), and m - 3 is a Goldbach sum on this range')


def check_parity_binary(limit_n: int = 100_000) -> dict:
    bad = [n for n in range(limit_n + 1) if (n % 2 == 0) != (n & 1 == 0) or (n % 2 == 0 and n // 2 != n >> 1)]
    return dict(range=[0, limit_n], agree=not bad, both=limit_n + 1 - len(bad), differ=bad[:10],
                detail='n even  vs  last binary digit 0; n/2  vs  n >> 1')


def check_cycles(limit_n: int = 100_000) -> dict:
    """Every trajectory from n <= limit reaches 1, so none of them enters a cycle other than 1 -> 4 -> 2 -> 1."""
    from cpu_llm.math_probe import probe
    result = probe(dict(name='collatz', to=limit_n), seconds=30)
    return dict(range=[1, limit_n], agree=result['status'] == 'computed', both=result['holds'],
                differ=[c['n'] for c in result['counterexamples']],
                detail='no trajectory from this range enters a nontrivial cycle (each reaches 1)')


def check_stopping_time(limit_n: int = 100_000) -> dict:
    """Every n in [2, limit] has a finite stopping time: its trajectory drops below n."""
    bad = []
    for n in range(2, limit_n + 1):
        value, steps = n, 0
        while value >= n and steps < 10_000:
            value = value // 2 if value % 2 == 0 else 3 * value + 1
            steps += 1
        if value >= n:
            bad.append(n)
    return dict(range=[2, limit_n], agree=not bad, both=limit_n - 1 - len(bad), differ=bad[:10],
                detail='each n drops below itself')


def check_goldbach(limit_n: int = 20_000) -> dict:
    got = _goldbach_set(limit_n)
    missing = [n for n in range(2, limit_n + 1) if n not in got]
    return dict(range=[4, 2 * limit_n], agree=not missing, both=len(got), differ=missing[:10],
                detail='every even 2n in range is a sum of two primes (the problem itself, computed)')



# Riemann hypothesis: finite checks of its arithmetic equivalents and of the zeros up to a height


EULER_GAMMA = 0.5772156649015329
LI_2 = 1.0451637801174927                     # li(2)
KNOWN_ZEROS = (14.134725141734693, 21.022039638771555, 25.010857580145688)   # first three zeros (Odlyzko's tables)


def _divisor_sums(limit: int):
    import numpy as np
    sigma = np.zeros(limit + 1, dtype=np.float64)
    for d in range(1, limit + 1):
        sigma[d::d] += d
    return sigma


def check_robin(limit_n: int = 1_000_000) -> dict:
    """sigma(n) < e^gamma n log log n for 5040 < n <= limit (Robin's criterion). The numbers <= 5040 that fail
    it are listed too: the inequality is known to fail there, so finding them checks the computation."""
    import numpy as np
    sigma = _divisor_sums(limit_n)
    n = np.arange(3, limit_n + 1, dtype=np.float64)
    bound = math.exp(EULER_GAMMA) * n * np.log(np.log(n))
    fails = (n[sigma[3:] >= bound]).astype(int)
    above = [int(x) for x in fails if x > 5040]
    ratio = sigma[5041:] / bound[5041 - 3:]
    worst = int(np.argmax(ratio)) + 5041
    return dict(range=[5041, limit_n], agree=not above, both=limit_n - 5040 - len(above), differ=above[:10],
                exceptions_at_or_below_5040=[int(x) for x in fails if x <= 5040],
                closest=dict(n=worst, ratio=round(float(ratio.max()), 6)),
                detail='sigma(n) < exp(gamma) n log log n (Robin 1984: for all n > 5040 iff RH)')


def check_lagarias(limit_n: int = 1_000_000) -> dict:
    """sigma(n) <= H_n + exp(H_n) log H_n for 1 <= n <= limit (Lagarias's criterion)."""
    import numpy as np
    sigma = _divisor_sums(limit_n)[1:]
    harmonic = np.cumsum(1.0 / np.arange(1, limit_n + 1))
    bound = harmonic + np.exp(harmonic) * np.log(harmonic)
    bad = (np.nonzero(sigma > bound * (1 + 1e-12))[0] + 1).tolist()
    ratio = sigma / bound
    worst = int(np.argmax(ratio[1:])) + 2                      # n = 1 is equality
    return dict(range=[1, limit_n], agree=not bad, both=limit_n - len(bad), differ=bad[:10],
                closest=dict(n=worst, ratio=round(float(ratio[worst - 1]), 6)),
                detail='sigma(n) <= H_n + exp(H_n) log H_n (Lagarias 2002: for all n iff RH)')


def _pi_minus_li(limit: int):
    """pi(k) - li(k) and pi(k) - li(k + 1) for k = 0..limit: li by Simpson's rule on each unit interval."""
    import numpy as np
    prime = np.frombuffer(bytes(_sieve(limit + 1)), dtype=np.uint8).astype(np.int64)
    pi = np.cumsum(prime)[:limit + 1]
    k = np.arange(2, limit + 1, dtype=np.float64)
    pieces = (1 / np.log(k) + 4 / np.log(k + 0.5) + 1 / np.log(k + 1)) / 6
    li = np.empty(limit + 2)
    li[:2] = np.nan
    li[2] = LI_2
    li[3:] = LI_2 + np.cumsum(pieces)
    return pi, li


def check_schoenfeld(limit_x: int = 2_000_000) -> dict:
    """|pi(x) - li(x)| < sqrt(x) log x / (8 pi) for 2657 <= x <= limit (Schoenfeld 1976: for all x iff RH).
    pi is constant on [k, k + 1) and li increases, so both ends of each unit interval are checked."""
    import numpy as np
    pi, li = _pi_minus_li(limit_x)
    k = np.arange(2657, limit_x + 1)
    gap = np.maximum(np.abs(pi[k] - li[k]), np.abs(li[k + 1] - pi[k]))
    bound = np.sqrt(k) * np.log(k) / (8 * math.pi)
    bad = k[gap >= bound].tolist()
    ratio = gap / bound
    return dict(range=[2657, limit_x], agree=not bad, both=len(k) - len(bad), differ=bad[:10],
                closest=dict(x=int(k[int(np.argmax(ratio))]), ratio=round(float(ratio.max()), 6)),
                detail='|pi(x) - li(x)| < sqrt(x) log x / (8 pi) (Schoenfeld 1976)')


def _theta(t):
    import numpy as np
    return t / 2 * np.log(t / (2 * np.pi)) - t / 2 - np.pi / 8 + 1 / (48 * t) + 7 / (5760 * t ** 3)


def riemann_siegel_z(t):
    """Hardy's Z(t), real on the critical line with |Z(t)| = |zeta(1/2 + it)|: the Riemann-Siegel main sum
    plus its first correction term (error about t^(-5/4)); for t >= 10."""
    import numpy as np
    t = np.atleast_1d(np.asarray(t, dtype=np.float64))
    a = np.sqrt(t / (2 * np.pi))
    count = np.floor(a).astype(int)
    theta = _theta(t)
    total = np.zeros_like(t)
    for n in range(1, int(count.max()) + 1):
        total += np.where(n <= count, np.cos(theta - t * np.log(n)) / np.sqrt(n), 0.0)
    p = a - count
    denominator = np.cos(2 * np.pi * p)
    denominator = np.where(np.abs(denominator) < 1e-9, 1e-9, denominator)
    c0 = np.cos(2 * np.pi * (p * p - p - 1 / 16)) / denominator
    return 2 * total + (-1.0) ** (count - 1) * a ** -0.5 * c0


def zeta_zeros(height: float, *, start: float = 10.0, step: float = 0.01) -> list[float]:
    """The zeros of zeta on the critical line with 10 < t <= height: sign changes of Z on a grid, then
    bisection. Two zeros closer than the grid step would be missed, so a count below N(T) is a miss, not
    evidence against RH."""
    import numpy as np
    t = np.arange(start, height + step, step)
    z = riemann_siegel_z(t)
    idx = np.nonzero(np.sign(z[:-1]) * np.sign(z[1:]) < 0)[0]
    lo, hi = t[idx], t[idx + 1]
    zlo = riemann_siegel_z(lo)
    for _ in range(40):
        mid = (lo + hi) / 2
        zm = riemann_siegel_z(mid)
        left = np.sign(zm) == np.sign(zlo)
        lo, zlo = np.where(left, mid, lo), np.where(left, zm, zlo)
        hi = np.where(left, hi, mid)
    return ((lo + hi) / 2).tolist()


def check_critical_line(height: float = 1000.0) -> dict:
    """Zeros found on the critical line up to ``height`` against N(T), the number of zeros in the whole
    critical strip (mpmath's count, independent of the grid). Equal counts mean every zero up to the height
    lies on the line."""
    zeros = zeta_zeros(height)
    first = [round(z, 6) for z in zeros[:3]]
    matches = all(abs(z - k) < 1e-2 for z, k in zip(zeros, KNOWN_ZEROS))   # the approximation is weakest near t = 14
    try:
        import mpmath
        strip = int(mpmath.nzeros(height))
    except ImportError:
        return dict(range=[0, height], agree=False, both=len(zeros), differ=[], unavailable='mpmath not installed',
                    detail='zeros on the line found; N(T) needs mpmath')
    agree = len(zeros) == strip and matches
    return dict(range=[0, height], agree=agree, both=len(zeros), differ=[] if agree else [len(zeros), strip],
                first_zeros=first, strip_count=strip,
                detail=f'{len(zeros)} sign changes of Z(t) on the line vs N(T) = {strip} zeros in the strip')


def zero_spacings(start: float = 1_000_000.0, height: float = 1_001_000.0) -> dict:
    """Nearest-neighbour spacings of the zeros with start < t <= height, unfolded to mean 1 by the smooth zero count
    theta(t)/pi + 1. GUE (random matrix) predicts variance 0.178 (Wigner surmise); independent points
    (Poisson) predict 1."""
    import numpy as np
    zeros = np.array(zeta_zeros(height, start=start, step=0.005))
    unfolded = _theta(zeros) / np.pi + 1
    spacings = np.diff(unfolded)
    spacings = spacings / spacings.mean()
    return dict(observation='spacings between zeros of the zeta function', zeros=len(zeros), window=[start, height],
                value=round(float(spacings.var()), 4), below_half=round(float((spacings < 0.5).mean()), 4),
                gue_below_half=0.1110, poisson_below_half=round(1 - math.exp(-0.5), 4))


def prime_count_error(limit_x: int = 10_000_000, points: int = 40) -> dict:
    """max |pi(y) - li(y)| for y <= x, at ``points`` values of x: the series induction is asked to fit."""
    import numpy as np
    pi, li = _pi_minus_li(limit_x)
    gap = np.abs(pi[2:limit_x + 1] - li[2:limit_x + 1])
    running = np.maximum.accumulate(gap)
    xs = [int(x) for x in np.geomspace(10_000, limit_x, points)]
    return dict(x=xs, y=[float(running[x - 2]) for x in xs])



# Erdős–Straus: 4/n = 1/x + 1/y + 1/z, checked on ranges and counted for the Elsholtz-Tao estimate


def _es_has_solution(n: int) -> bool:
    from cpu_llm.math_probe import _erdos_straus
    return _erdos_straus(n, float('inf'))[0] is True


def _check_es(numbers, label: str) -> dict:
    numbers = list(numbers)
    missing = [n for n in numbers if not _es_has_solution(n)]
    return dict(range=[numbers[0], numbers[-1]] if numbers else [], agree=not missing, both=len(numbers) - len(missing),
                differ=missing[:10], detail=f'4/n = 1/x + 1/y + 1/z solved exhaustively by the Math node for {label}')


def _primes_upto(limit: int) -> list[int]:
    flags = _sieve(limit)
    return [p for p in range(2, limit + 1) if flags[p]]


SQUARES_MOD_840 = (1, 121, 169, 289, 361, 529)


def check_es_all(limit_n: int = 20_000) -> dict:
    return _check_es(range(2, limit_n + 1), f'every n with 2 <= n <= {limit_n}')


def check_es_primes(limit_n: int = 100_000) -> dict:
    return _check_es(_primes_upto(limit_n), f'every prime up to {limit_n}')


def check_es_mod24(limit_n: int = 1_000_000) -> dict:
    return _check_es([p for p in _primes_upto(limit_n) if p % 24 == 1], f'every prime p = 1 (mod 24) up to {limit_n}')


def check_es_mod840(limit_n: int = 2_000_000) -> dict:
    """The primes that Mordell's identities leave open. Also confirms that the other primes are covered by
    the identities' residue classes, i.e. that the restriction loses nothing on the range."""
    primes = [p for p in _primes_upto(limit_n) if p % 840 in SQUARES_MOD_840]
    return _check_es(primes, f'every prime p that is a square mod 840 up to {limit_n}')


def es_solution_count(n: int) -> int:
    """The number of solutions of 4/n = 1/x + 1/y + 1/z with x <= y <= z: every x, then 1/y + 1/z = a/b by the
    divisors d <= b of b**2 with d = -b (mod a) and b**2/d = -b (mod a)."""
    from cpu_llm.math_probe import _divisors_of_square
    count = 0
    for x in range(n // 4 + 1, 3 * n // 4 + 2):
        a, b = 4 * x - n, n * x
        if a <= 0:
            continue
        g = math.gcd(a, b)
        a, b = a // g, b // g
        for d in _divisors_of_square(b):
            if d > b or (b + d) % a or (b + b * b // d) % a:
                continue
            if (b + d) // a >= x:
                count += 1
    return count


def es_counts(primes_per_window: int = 6, windows: int = 12, start: int = 100, stop: int = 20_000) -> dict:
    """Average solution counts for primes in windows spaced on a log scale, and the exponent k in
    average ~ c (log p)^k fitted to them (Elsholtz-Tao 2013: k = 3 up to a log log factor)."""
    primes = _primes_upto(stop * 2)
    rows = []
    for w in range(windows):
        centre = start * (stop / start) ** (w / (windows - 1))
        chosen = [p for p in primes if p >= centre][:primes_per_window]
        counts = [es_solution_count(p) for p in chosen]
        rows.append(dict(p=chosen[0], primes=chosen, average=sum(counts) / len(counts)))
    xs = [math.log(math.log(r['p'])) for r in rows]
    ys = [math.log(r['average']) for r in rows]
    _, k = _fit(xs, ys)
    return dict(observation='average number of solutions of 4/p as a sum of three unit fractions', rows=rows,
                exponent=round(k, 3))



# Collatz and Goldbach, second pass: stopping-time slope, ternary Goldbach, the lower edge of the comet


def _syracuse_steps(limit_n: int):
    """Total stopping time of every n <= limit under T(n) = n/2 or (3n + 1)/2, reusing smaller n."""
    import numpy as np
    steps = np.zeros(limit_n + 1, dtype=np.int32)
    for n in range(2, limit_n + 1):
        m, k = n, 0
        while m >= n:
            m = m >> 1 if not m & 1 else (3 * m + 1) >> 1
            k += 1
        steps[n] = k + steps[m]
    return steps


def collatz_stopping_slope(limit_n: int = 2_000_000, windows: int = 12) -> dict:
    """Mean total stopping time over [N, 2N) at N on a log scale, and its slope against log N. The random
    walk model predicts 2 / log(4/3) = 6.952."""
    import numpy as np
    steps = _syracuse_steps(limit_n)
    rows = []
    for w in range(windows):
        n0 = int(1000 * (limit_n / 2 / 1000) ** (w / (windows - 1)))
        segment = np.arange(n0, 2 * n0)
        rows.append(dict(n=n0, mean_steps=round(float(steps[segment].mean()), 3),
                         mean_log=round(float(np.log(segment).mean()), 4),
                         max_steps=int(steps[segment].max())))
    _, slope = _fit([r['mean_log'] for r in rows], [r['mean_steps'] for r in rows])
    return dict(observation='total stopping time of n grows', rows=rows, slope=round(slope, 4))


def _goldbach_all(limit_n: int):
    """r(2n) = #{p <= q prime, p + q = 2n} for every n <= limit, by one FFT convolution."""
    import numpy as np
    prime = np.frombuffer(bytes(_sieve(2 * limit_n)), dtype=np.uint8).astype(np.float64)
    size = 1 << (4 * limit_n + 1).bit_length()
    f = np.fft.rfft(prime, size)
    ordered = np.rint(np.fft.irfft(f * f, size)[:2 * limit_n + 1]).astype(np.int64)
    evens = np.arange(0, 2 * limit_n + 1, 2)
    half_prime = prime[(evens // 2)].astype(np.int64)
    return (ordered[evens] + half_prime) // 2, prime


def check_ternary_goldbach(limit_n: int = 200_000) -> dict:
    """Every integer 6 <= m <= limit is a sum of three primes: m - 2 or m - 3 is then a sum of two."""
    r, prime = _goldbach_all(limit_n // 2 + 2)
    missing = []
    for m in range(6, limit_n + 1):
        third = 2 if m % 2 == 0 else 3
        if r[(m - third) // 2] == 0:
            missing.append(m)
    return dict(range=[6, limit_n], agree=not missing, both=limit_n - 5 - len(missing), differ=missing[:10],
                detail='m = third prime (2 or 3) + a Goldbach pair of m - third')


def goldbach_lower_edge(limit_n: int = 500_000, windows: int = 40) -> dict:
    """The smallest r(2n) for n in each window: the lower edge of the Goldbach comet."""
    import numpy as np
    r, _ = _goldbach_all(limit_n)
    edges = np.linspace(1000, limit_n, windows + 1).astype(int)
    rows = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        block = r[lo:hi]
        rows.append(dict(n=int(hi), smallest=int(block.min()), at=int(lo + int(block.argmin()))))
    return dict(observation='smallest number of goldbach representations near 2n', rows=rows)


# (pattern, check, what it tests, a Derive bridge identity)
CHECKS = (
    (re.compile(r'midpoint of two primes|symmetric prime pair'), check_midpoint,
     'equivalence: midpoint of two primes vs Goldbach', 'Show (n - d) + (n + d) = 2*n'),
    (re.compile(r'sumset of the primes.*\b(?:even number|divisible by 2|2n)\b'), check_sumset, 'equivalence: sumset P + P vs Goldbach', None),
    (re.compile(r'backward tree of 1'), check_backward_tree, 'equivalence: backward tree vs forward trajectory',
     'Show 3*((m - 1)/3) + 1 = m'),
    (re.compile(r'weak goldbach'), check_weak_goldbach, 'implication: Goldbach to weak Goldbach',
     'Show 3 + (m - 3) = m'),
    (re.compile(r'last binary digit|binary right shift|divisible by 2'), check_parity_binary,
     'equivalence: even vs divisible by 2 vs last binary digit 0', None),
    (re.compile(r'\b(?:even number|divisible by 2|2n)\b.*sum of two primes|goldbach representation'), check_goldbach, 'the statement on the range', None),
    (re.compile(r'nontrivial cycle|only cycle is the trivial cycle'), check_cycles, 'no other cycle on the range',
     None),
    (re.compile(r'sum of three primes'), check_ternary_goldbach, 'every integer > 5 a sum of three primes', None),
    (re.compile(r'syracuse map reaches 1'), check_stopping_time,
     'every orbit on the range reaches 1 (Syracuse steps are Collatz steps)', None),
    (re.compile(r'square modulo 840'), check_es_mod840, 'Erdős–Straus for the primes Mordell leaves open', None),
    (re.compile(r'4/p .*congruent to 1 modulo 24'), check_es_mod24, 'Erdős–Straus for primes = 1 mod 24', None),
    (re.compile(r'4/p .*for every prime p$|representation of 4/p'), check_es_primes, 'Erdős–Straus for every prime',
     None),
    (re.compile(r'4/n is a sum of three unit fractions'), check_es_all, 'Erdős–Straus for every n', None),
    (re.compile(r'critical line|real part 1/2'), check_critical_line,
     'zeros on the critical line vs all zeros in the strip, up to a height', None),
    (re.compile(r'exp\(gamma\) n log log n'), check_robin, "Robin's inequality on the range", None),
    (re.compile(r'h\(n\) \+ exp\(h\(n\)\)'), check_lagarias, "Lagarias's inequality on the range", None),
    (re.compile(r'li\(x\)\| is less than'), check_schoenfeld, "Schoenfeld's bound on the range", None),
    (re.compile(r'finite stopping time|infinite stopping time'), check_stopping_time, 'stopping times on the range',
     None),
)
NOT_FINITE = re.compile(r'diverge|unbounded|infinite|almost every|undecidable|dense orbits|every large|every epsilon|grows no faster|every keiper-li|density of a function space')


def check_frame(frame: str, *, derive=True, kind: str | None = None) -> dict:
    """Every check whose pattern the frame matches, each labelled with what it tests.

    A refutation route ("X exists", "Y is false") is checked as a search for a witness: the checks of the
    positive statement agreeing on the range means no witness was found there.
    """
    parts = []
    for pattern, run, what, bridge in CHECKS:
        if not pattern.search(frame):
            continue
        started = time.monotonic()
        result = dict(run(), tests=what)
        result['seconds'] = round(time.monotonic() - started, 2)
        if bridge and derive:
            from cpu_llm.derive_node import derive as run_derive
            result['bridge'] = dict(statement=bridge, status=run_derive(bridge, seconds=10)['status'])
        parts.append(result)
    if parts:
        agree = all(p['agree'] for p in parts)
        if kind == 'refutation_route':
            return dict(status='no_witness_on_range' if agree else 'witness_found', parts=parts)
        return dict(status='agrees_on_range' if agree else 'disagrees', parts=parts)
    if NOT_FINITE.search(frame):
        return dict(status='not_checkable_on_a_finite_range')
    return dict(status='no_computable_form')


# ----------------------------------------------------------------------------------------------------------
# 5. Abduction and 6. induction


def collatz_drift(limit_n: int = 200_000) -> dict:
    """Mean of log(next odd value / n) over odd n: the observed drift per odd step."""
    total, count = 0.0, 0
    for n in range(3, limit_n, 2):
        m = 3 * n + 1
        while m % 2 == 0:
            m //= 2
        total += math.log(m / n)
        count += 1
    mean = total / count
    return dict(observation='trajectories decrease on average' if mean < 0 else 'trajectories increase on average',
                value=round(mean, 5), n=count, detail='mean log(next odd / n) over odd n')


def _li2(x: float, steps: int = 4000) -> float:
    """The integral of dt / log(t)**2 from 2 to x (Simpson's rule in log t)."""
    a, b = math.log(2), math.log(x)
    h = (b - a) / steps
    f = lambda u: math.exp(u) / u ** 2
    return h / 3 * (f(a) + f(b) + sum((4 if i % 2 else 2) * f(a + i * h) for i in range(1, steps)))


def goldbach_counts(limit_n: int = 100_000, windows: int = 40) -> dict:
    """r(2n) = #{p <= q primes, p + q = 2n} at points up to limit, with the Hardy-Littlewood value
    2 C2 * prod_{p | n, p > 2} (p - 1)/(p - 2) * integral_2^{2n} dt / log(t)**2 (counting p <= q halves 2 C2)."""
    prime = _sieve(2 * limit_n)
    primes = [p for p in range(3, 2 * limit_n + 1) if prime[p]]
    c2 = 0.6601618158468696                     # twin prime constant
    points = sorted({int(limit_n * (i + 1) / windows) for i in range(windows)})
    rows = []
    for n in points:
        count = sum(1 for p in primes if p <= n and prime[2 * n - p])
        factor, m = 1.0, n
        for p in range(3, int(m ** 0.5) + 2, 2):
            if m % p == 0:
                factor *= (p - 1) / (p - 2)
                while m % p == 0:
                    m //= p
        if m > 2 and m % 2:
            factor *= (m - 1) / (m - 2)
        hl = c2 * factor * _li2(2 * n)
        rows.append(dict(n=n, count=count, singular_factor=round(factor, 6), hardy_littlewood=round(hl, 1),
                         ratio=round(count / hl, 3)))
    return dict(observation='number of goldbach representations grows', rows=rows)


PREDICTIONS = {
    'random walk model of stopping times': ('collatz_stopping_slope', 2 / math.log(4 / 3),
                                            'each T step multiplies n by 1/2 or 3/2 with probability 1/2, so log n '
                                            'falls by log(4/3)/2 per step: 2 log n / log(4/3) steps'),
    'elsholtz-tao estimate': ('es_log_exponent', 3.0,
                              'the average of f(p) over primes p <= N is of order log^3 N (Elsholtz and Tao 2013, up '
                              'to a log log N factor), so log(average) against log log p has slope 3'),
    'random matrix theory': ('zeta_spacing_variance', 3 * math.pi / 8 - 1,
                             'GUE nearest-neighbour spacing, Wigner surmise: variance 3 pi / 8 - 1 = 0.178 '
                             '(independent random points would give 1)'),
    'random walk with negative drift': ('collatz_drift', math.log(3 / 4),
                                        'v halvings with P(v = j) = 2^-j give E[log(3n/2^v / n)] = log(3/4)'),
    'hardy-littlewood estimate': ('goldbach_ratio', 1.0,
                                  'count / (C2 * singular factor * integral of dt/log^2 t) tends to 1'),
}


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r'[a-z0-9\-]+', text.lower()) if len(w) > 2}


def abduce(closure: dict, observation: str, measured: dict) -> list[dict]:
    out = []
    seen = _tokens(observation)
    for (subject, relation, obj), step in closure['by_fact'].items():
        if relation != 'predicts':
            continue
        overlap = len(seen & _tokens(obj)) / max(1, len(seen | _tokens(obj)))
        if overlap < 0.3:
            continue
        item = dict(hypothesis=step['subject'], explains=step['object'], observation=observation,
                    match=round(overlap, 2), status='hypothesis', sources=step['sources'])
        prediction = PREDICTIONS.get(key(step['subject']))
        if prediction:
            name, value, why = prediction
            got = measured.get(name)
            if got is not None:
                item['test'] = dict(predicted=round(value, 5), observed=got, why=why,
                                    relative_error=round(abs(got - value) / abs(value), 4))
        out.append(item)
    best: dict[str, dict] = {}                  # one entry per hypothesis: the prediction closest to the observation
    for item in out:
        if item['hypothesis'] not in best or item['match'] > best[item['hypothesis']]['match']:
            best[item['hypothesis']] = item
    return list(best.values())


LAWS = {
    'geometric': (lambda x: x, lambda y: math.log(y)),              # log y = a + b x
    'power': (lambda x: math.log(x), lambda y: math.log(y)),        # log y = a + b log x
    'n_over_log2': (lambda x: x / math.log(x) ** 2, lambda y: y),   # y = a + b x / log^2 x
    'sqrt_log': (lambda x: math.sqrt(x) * math.log(x), lambda y: y),     # y = a + b sqrt(x) log x
    'sqrt_over_log': (lambda x: math.sqrt(x) / math.log(x), lambda y: y),  # y = a + b sqrt(x) / log x
    'log2': (lambda x: math.log(x) ** 2, lambda y: y),                  # y = a + b log^2 x
    'log3': (lambda x: math.log(x) ** 3, lambda y: y),                  # y = a + b log^3 x
}


def _fit(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else 0.0
    return my - b * mx, b


def induce(xs: list[float], ys: list[float], *, holdout: float = 0.3, laws=tuple(LAWS)) -> list[dict]:
    """Fit each law on the first points and report its relative error on the held-out rest."""
    cut = max(2, int(len(xs) * (1 - holdout)))
    out = []
    for name in laws:
        fx, fy = LAWS[name]
        try:
            a, b = _fit([fx(x) for x in xs[:cut]], [fy(y) for y in ys[:cut]])
        except (ValueError, ZeroDivisionError):
            continue

        def predict(x, a=a, b=b, name=name, fx=fx):
            v = a + b * fx(x)
            return math.exp(v) if name in ('geometric', 'power') else v
        errors = [abs(predict(x) - y) / abs(y) for x, y in zip(xs[cut:], ys[cut:]) if y]
        out.append(dict(law=name, a=round(a, 6), b=round(b, 6), fitted_on=cut, held_out=len(xs) - cut,
                        held_out_error=round(max(errors), 4) if errors else None, status='generalization'))
    return sorted(out, key=lambda r: (r['held_out_error'] is None, r['held_out_error'] or 0))


# ----------------------------------------------------------------------------------------------------------


def reframe(problem: str, *, table=None, check=True, observations: dict | None = None,
            proposals: bool = True) -> dict[str, Any]:
    """The reframing receipt for ``problem``."""
    from cpu_llm.term_relations import base_table
    started = time.monotonic()
    table = table if table is not None else base_table()
    term = problem_term(problem)
    closure = deduce(table, focus=term)
    found = frames(closure, term)
    for item in found:
        item['association'] = association(table, term + ' ' + problem, item['frame'])
        item['proof'] = proof(closure, item['step'])
        item['replayed'] = verify(closure, item['step'], table)
        if check:
            item['check'] = check_frame(item['frame'], kind=item['kind'])
    receipt = dict(schema=SCHEMA, problem=problem, term=term, rules=RULES, frames=found,
                   word_hands=word_hands(table, term + ' ' + problem),
                   strongest=strongest(table, term + ' ' + problem),
                   related_results=related_results(table, term),
                   closure=dict(steps=len(closure['steps']), capped=closure['capped'],
                                stated=sum(s['rule'] == 'STATED' for s in closure['steps'].values())),
                   abduction=[], induction={}, proposals=[])
    focused = closure
    if observations:
        closure = deduce(table)          # abduction looks at every "predicts" row, not only the neighborhood
    for observation, measured in (observations or {}).items():
        receipt['abduction'] += abduce(closure, observation, measured)
    if proposals:
        from cpu_llm.semantic_proposals import propose
        receipt['proposals'] = propose(table, receipt, focused, check=check)
    receipt['seconds'] = round(time.monotonic() - started, 2)
    return receipt


def combined_table(*paths):
    """The base table plus any larger tables built by tools/build_math_corpus_relations.py."""
    from cpu_llm.term_relations import RelationTable, base_table, load_table
    table = RelationTable(base_table().rows)
    for path in paths:
        table.extend(load_table(path).rows)
    return table


def summary(receipt: dict, limit: int = 8) -> list[dict]:
    """The frames worth sending to a model: deduced or checked first, least associated first."""
    ranked = sorted(receipt['frames'], key=lambda f: (
        (f.get('check') or {}).get('status') != 'agrees_on_range', f['status'] != 'deduced',
        f['association'] if f['association'] is not None else 0.0))
    out = [dict(kind=f['kind'], frame=f['frame'], status=f['status'],
                check=(f.get('check') or {}).get('status')) for f in ranked[:limit]]
    for p in (receipt.get('proposals') or [])[:3]:      # proposed, never stated: the model sees them as such
        out.append(dict(kind=p['kind'], frame=p['proposal'], status='proposed', check=p.get('check')))
    return out
