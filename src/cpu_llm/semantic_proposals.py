"""Proposals: relations nobody stated, suggested by structure shared across fields.

Two sources of proposals, both computed from the relation table, with no model involved:

- **Analogy (structure mapping).** A phrase around the problem (a frame, or a phrase in its deduction
  neighbourhood) shares rare words with a statement from elsewhere in the table, often another field
  ("spacings between zeros ... follow the GUE distribution" and "energy levels of heavy nuclei follow the GUE
  distribution"). What that field states about its phrase is proposed for the problem's phrase.
- **Association gap.** An outside-field word co-occurs strongly with the problem's words in the corpus (NPMI)
  but has no stated path to the problem. The field's own statements about that word are proposed as links.

Every proposal has status ``proposed``. It cites the rows on both sides and the shared words, and it is
checked like a frame where it has a computable form. Proposals are never written back to the table: a
proposal becomes a stated relation only when a person or a source states it (no automatic promotion).
"""
from __future__ import annotations

import math
import re
from collections import Counter

STOPWORDS = frozenset('''
the a an of in on at to for from by with without and or not no is are was were be been being as that this these
those which who whose where when then than there their its it they them such some any all each every other
another more most less least many much few very also only into onto over under between among about above
below up down out off same different known called given used using based can could may might must will would
should first second new one two three four five six seven eight nine ten has have had do does did how what
why if whether both either neither so thus hence therefore however while although because since per via
like near specifically particularly generally namely version original standard conventional last exist exists
existence main result prove proved proof statement following example strong weak notion concept case kind type
form sort field theory theorem conjecture problem hypothesis question claim lemma certain particular famous
''' .split())
# names say which problem or person, not what structure: an analogy must share concepts, not names
NAMES = frozenset('''
collatz goldbach erdos straus erdos-straus riemann gauss euler fermat chen helfgott hardy littlewood tao elsholtz
lagarias terras mordell sierpinski schinzel syracuse hilbert lindelof dirichlet hurwitz dedekind weil li legendre
landau mertens robin schoenfeld montgomery odlyzko polya hilbert-polya keiper-li nyman-beurling ramare vaughan
'''.split())
_TOKEN = re.compile(r"[a-z][a-z0-9\-]{2,}")
HUB_DF = 3000          # a word in more phrases than this carries no signal for matching
RARE_DF = 300          # shared evidence must include words this rare
MIN_SHARED = 2
MAX_ANALOG_WORDS = 8
_CLAUSE = re.compile(r'\b(?:is|are|was|were|if|when|because|cannot|can|does|has|have|said|called|according)\b')


def words(phrase: str) -> set[str]:
    from cpu_llm.term_relations import fold
    out = set()
    for token in _TOKEN.findall(fold(phrase)):
        if token in STOPWORDS:
            continue
        out.add(token[:-1] if token.endswith('s') and len(token) > 4 and not token.endswith('ss') else token)
    return out


_INDEX: dict[int, dict] = {}


def _index(table) -> dict:
    """Word document frequency over the table's math phrases, and an inverted index of rows by rare subject word."""
    cached = _INDEX.get(id(table))
    if cached and cached['rows'] == len(table.rows):
        return cached
    df: Counter = Counter()
    phrases: dict[str, set[str]] = {}
    for row in table.rows:
        if row.kind != 'math' or row.relation in ('uses', 'in_category', 'cooccurs'):
            continue
        for phrase in (row.subject, row.object):
            if phrase not in phrases:
                phrases[phrase] = words(phrase)
                df.update(phrases[phrase])
    by_word: dict[str, list] = {}
    for row in table.rows:
        if row.kind != 'math' or row.relation in ('uses', 'in_category', 'cooccurs'):
            continue
        for word in phrases[row.subject] | phrases[row.object]:
            if df[word] <= RARE_DF:
                by_word.setdefault(word, []).append(row)
    total = max(1, len(phrases))
    idf = {w: math.log(total / (1 + n)) for w, n in df.items()}
    _INDEX[id(table)] = cached = dict(rows=len(table.rows), idf=idf, phrases=phrases, by_word=by_word, df=df)
    return cached


OUTSIDE_FIELDS = frozenset({'wikipedia', 'arxiv_cross'})


def field_of(source: str) -> str:
    return source.split(':', 1)[0]


def analogies(table, anchors: list[dict], *, exclude: set[str], name_word: str, limit: int = 15,
              per_anchor: int = 3) -> list[dict]:
    """Rows elsewhere in the table whose subject shares rare words with an anchor phrase."""
    from cpu_llm.semantic_reframe import key
    index = _index(table)
    idf, by_word, df = index['idf'], index['by_word'], index['df']
    found = []
    for anchor in anchors:
        a_words = words(anchor['phrase'])
        weight = sum(idf.get(w, 0.0) for w in a_words)
        if len(a_words) < 3 or weight <= 0:             # "entire function" matches everything about functions
            continue
        candidates: dict[int, object] = {}
        for word in a_words:
            for row in by_word.get(word, ()):
                candidates[id(row)] = row
        scored = []
        for row in candidates.values():
            s_key, o_key = key(row.subject), key(row.object)
            if s_key in exclude or o_key in exclude or name_word in s_key or name_word in o_key:
                continue
            if len(row.subject.split()) > MAX_ANALOG_WORDS or _CLAUSE.search(row.subject):
                continue
            s_words = words(row.subject)
            shared = a_words & s_words
            shared = shared - NAMES
            rare = [w for w in shared if df.get(w, 0) <= RARE_DF]
            if len(shared) < MIN_SHARED or not rare or not (s_words - a_words) or s_key == key(anchor['phrase']):
                continue
            s_weight = sum(idf.get(w, 0.0) for w in s_words)
            score = sum(idf.get(w, 0.0) for w in shared) / math.sqrt(weight * s_weight)
            if field_of(row.source) in OUTSIDE_FIELDS:
                score *= 1.25                           # the point is to look outside the problem's own field
            scored.append((score, row, shared))
        scored.sort(key=lambda item: -item[0])
        seen = set()
        for score, row, shared in scored:
            if (row.subject, row.relation) in seen or len(seen) >= per_anchor:
                continue
            seen.add((row.subject, row.relation))
            found.append(dict(kind='analogy', anchor=anchor['phrase'], anchor_kind=anchor['kind'],
                              analog=row.subject, field_relation=f'{row.relation}({row.subject}, {row.object})',
                              proposal=f'{row.relation}({anchor["phrase"]}, {row.object})',
                              transferred=row.object, relation=row.relation,
                              shared=sorted(shared, key=lambda w: -idf.get(w, 0.0)), score=round(score, 3),
                              field=field_of(row.source), sources=anchor['sources'] + [row.source],
                              evidence=row.span[:300], status='proposed'))
    found.sort(key=lambda p: -p['score'])
    best, seen_analogs = [], set()
    for item in found:                                  # each analog once, with the anchor it fits best
        if item['analog'] not in seen_analogs:
            seen_analogs.add(item['analog'])
            best.append(item)
    return best[:limit]


def association_gaps(table, term: str, strongest: list, *, exclude: set[str], limit: int = 8) -> list[dict]:
    """Outside-field words strongly associated with the problem, and what the table states about them."""
    from cpu_llm.semantic_reframe import key
    from cpu_llm.term_relations import MATH_TERMS, SCIENCE_TERMS
    index = _index(table)
    out = []
    for word, npmi in strongest:
        if word not in SCIENCE_TERMS or word in MATH_TERMS:
            continue
        rows = [r for r in index['by_word'].get(word, ()) if word in words(r.subject)
                and key(r.subject) not in exclude and r.relation in ('is_a', 'implies', 'equivalent', 'predicts',
                                                                     'special_case_of', 'conjugate')]
        rows.sort(key=lambda r: len(words(r.subject)))
        for row in rows[:2]:
            out.append(dict(kind='association_gap', word=word, npmi=npmi, analog=row.subject,
                            field_relation=f'{row.relation}({row.subject}, {row.object})',
                            proposal=f'{term} may relate to {row.subject}', transferred=row.object,
                            relation=row.relation, field=field_of(row.source), sources=[row.source],
                            evidence=row.span[:300], status='proposed'))
        if len(out) >= limit:
            break
    return out


def propose(table, receipt: dict, closure: dict, *, check: bool = True, limit: int = 15) -> list[dict]:
    """Proposals for a reframing receipt: analogies for its frames and neighbourhood, then association gaps."""
    from cpu_llm.semantic_reframe import check_frame, key
    term = receipt['term']
    exclude = {key(s['subject']) for s in closure['steps'].values()} | {key(s['object'])
                                                                         for s in closure['steps'].values()}
    anchors = [dict(phrase=f['frame'], kind=f['kind'], sources=list(f['sources'])) for f in receipt['frames']]
    seen = {a['phrase'] for a in anchors}
    for step in closure['steps'].values():
        for phrase in (step['subject'], step['object']):
            if (phrase not in seen and step['depth'] <= 1 and len(phrase.split()) <= 10
                    and not _CLAUSE.search(phrase)):          # fragments of sentences make poor anchors
                seen.add(phrase)
                anchors.append(dict(phrase=phrase, kind='neighbourhood', sources=list(step['sources'])))
    name_word = key(term).split()[0]
    hints = {name_word} | {w for w, _ in (receipt.get('strongest') or [])[:3]}
    for row in table.rows:                       # what the table predicts about the problem's objects
        if row.relation == 'predicts' and row.kind == 'math' and hints & words(row.object) and row.object not in seen:
            seen.add(row.object)
            anchors.append(dict(phrase=row.object, kind='prediction', sources=[row.source]))
    for item in receipt.get('abduction') or []:
        if item['explains'] not in seen:
            seen.add(item['explains'])
            anchors.append(dict(phrase=item['explains'], kind='abduction', sources=list(item['sources'])))
    found = analogies(table, anchors, exclude=exclude, name_word=name_word, limit=limit)
    found += association_gaps(table, term, receipt.get('strongest') or [], exclude=exclude)
    if check:
        for item in found:
            item['check'] = check_frame(item['transferred'], derive=False)['status']
        attach_tests(found, receipt)
    return found


def attach_tests(found: list[dict], receipt: dict) -> None:
    """Run the computable test of each proposal that has one (cpu_llm.analogy_tests), once per test."""
    from cpu_llm.analogy_tests import TESTS, symmetry_class
    from cpu_llm.semantic_reframe import key
    term = key(receipt['term'])
    done: dict[str, dict] = {}
    zeta = next((a['test']['observed'] for a in receipt.get('abduction') or []
                 if a.get('test') and a['hypothesis'] == 'random matrix theory'), None)
    for item in found:
        text = ' '.join(str(item.get(k, '')) for k in ('anchor', 'analog', 'field_relation', 'word')).lower()
        for pattern, problem_word, run in TESTS:
            if problem_word not in term or not re.search(pattern, text):
                continue
            if run is None:
                if zeta is None:
                    continue
                run = lambda zeta=zeta: symmetry_class(zeta)        # noqa: E731
                name = 'symmetry_class'
            else:
                name = run.__name__
            if name not in done:
                result = run()
                done[name] = {k: v for k, v in result.items() if k != 'rows'}
            item['test'] = dict(name=name, **done[name])
            break
