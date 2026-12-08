"""Typed term relations, written at ingest into a table with the chunk each row came from.

Three kinds of row:

- ``word``: two math terms used in the same sentence (``cooccurs``). Counted, so the strength of a human
  connection between terms can be measured later.
- ``math``: a relation stated in a sentence by a fixed pattern: ``equivalent``, ``conjugate``, ``implies``,
  ``special_case_of``, ``inverse_of``, ``predicts``, ``is_a``; and ``equals`` for a Derive knowledge-base
  identity (lhs = rhs, with the KB's own check).
- ``logic``: never extracted; only the inference rules in ``cpu_llm.semantic_reframe`` produce them.

A row records what a source states, not that it is true: ``status`` is ``stated`` (a sentence says so) or
``checked`` (a KB identity whose two sides were checked). Rows are only appended; a relation stated by several
chunks keeps one row per source. The table is a JSON file per tenant cache, next to ``word_relations.json``.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

SCHEMA = 'term-relations-v1'
MAX_PHRASE_WORDS = 20
MAX_SPAN = 300

# Words that make a phrase mathematical. Cooccurrence rows are kept only between these terms.
MATH_TERMS = frozenset('''
integer integers number numbers prime primes even odd divisor divisors divisible multiple multiples remainder
residue residues modulo sum sums product difference quotient fraction fractions sequence sequences orbit orbits
cycle cycles trajectory trajectories iterate iterates map maps function functions binary digit digits parity
halving doubling halve double triple shift carry tree trees graph walk drift random probability density
conjecture theorem lemma identity equation inequality bound bounds limit infinite infinitely finite set sets
sumset partition partitions pair pairs midpoint symmetric additive basis sieve representation representations
logarithm log exponent power powers square squares root roots polynomial polynomials collatz goldbach
stopping time attractor convergence diverges divergent unbounded bounded markov chain automaton decidable
undecidable program shift-map 2-adic dynamical system estimate expectation average growth
hypothesis problem formula constant group groups ring rings field fields matrix vector space measure integral
series operator manifold curve curves algebra topology distribution zeta modular form forms lattice
zero zeros line complex real coefficient coefficients criterion eigenvalue eigenvalues spacing spacings
straus erdos-straus egyptian unit mordell sierpinski schinzel tao elsholtz syracuse lagarias terras
congruence diophantine elliptic fermat euler riemann gauss chen helfgott hardy littlewood erdős erdos ergodic
entropy recurrence recursion automata order totient factorization gcd lcm
'''.split())

# Physics, computation, biology and information terms: outside-field relations enter the table with these, so
# reframing can propose analogies across fields (random matrices and nuclear spectra, automata and Collatz).
SCIENCE_TERMS = frozenset('''
energy level levels spectrum spectra eigenstate quantum chaos chaotic classical hamiltonian operator nucleus nuclei
atom atoms particle particles spin spins lattice ising percolation criticality critical phase transition
transitions temperature entropy thermodynamic thermodynamics equilibrium boltzmann partition gas fluid
turbulence turbulent cascade diffusion brownian billiard billiards scattering resonance oscillator wave waves
quasicrystal quasicrystals tiling tilings crystal crystals renormalization universality universal glass sandpile
avalanche fractal fractals multifractal lyapunov bifurcation feigenbaum logistic ergodicity mixing
turing machine machines automata cellular algorithm algorithms computation computational computable
complexity halting undecidability kolmogorov compression information shannon channel noise signal code codes
cryptography cipher encryption factoring qubit qubits network networks node nodes expander percolating
gene genes genome dna protein proteins evolution evolutionary mutation selection species population populations
neuron neurons fitness folding landscape benford zipf power-law heavy-tailed self-similar scaling
'''.split())
TERMS = MATH_TERMS | SCIENCE_TERMS

_STRIP = re.compile(r'^(?:the statement that|that|the|a|an)\s+', re.I)
_PATTERNS = (
    ('equivalent', re.compile(r'^(?P<x>.+?)\s+if and only if\s+(?P<y>.+)$', re.I)),
    ('equivalent', re.compile(r'^(?P<x>.+?),?\s+(?:is\s+)?also (?:known as|called|referred to as)\s+(?P<y>.+)$', re.I)),
    ('equivalent', re.compile(r'^(?P<x>.+?)\s+can be (?:reformulated|restated|rephrased) as\s+(?P<y>.+)$', re.I)),
    ('generalizes', re.compile(r'^(?P<x>.+?)\s+is a generalization of\s+(?P<y>.+)$', re.I)),
    ('follows_from', re.compile(r'^(?P<x>.+?)\s+(?:follows from|is a consequence of)\s+(?P<y>.+)$', re.I)),
    ('implies', re.compile(r'^(?P<x>.+?)\s+is stronger than\s+(?P<y>.+)$', re.I)),
    ('equivalent', re.compile(r'^(?P<x>.+?)\s+is equivalent to\s+(?P<y>.+)$', re.I)),
    ('conjugate', re.compile(r'^(?P<x>.+?)\s+is conjugate to\s+(?P<y>.+)$', re.I)),
    ('special_case_of', re.compile(r'^(?P<x>.+?)\s+is a special case of\s+(?P<y>.+)$', re.I)),
    ('inverse_of', re.compile(r'^(?P<x>.+?)\s+is the inverse of\s+(?P<y>.+)$', re.I)),
    ('predicts', re.compile(r'^(?P<x>.+?)\s+predicts\s+(?:that\s+)?(?P<y>.+)$', re.I)),
    ('implies', re.compile(r'^if\s+(?P<x>.+?),?\s+then\s+(?P<y>.+)$', re.I)),
    ('implies', re.compile(r'^(?P<x>.+?)\s+implies\s+(?:that\s+)?(?P<y>.+)$', re.I)),
    ('is_a', re.compile(r'^(?P<x>.+?)\s+is (?:a|an)\s+(?P<y>.+)$', re.I)),
)
_VAGUE = re.compile(r'^(?:it|this|these|those|they|he|she|we|which|there|such|one|its|their|his|her|each|both|'
                    r'all of these|in particular|however|thus|hence|therefore)\b', re.I)
_CLAUSE = re.compile(r'\b(?:is|are|was|were|focuses|studies|study|concerns|considers|work|paper|likely)\b')
_VERB = re.compile(r'\b(?:concerns|states|asserts|says|describes|deals|focuses|studies|considers|claims|shows|proves)\b')
# a fragment, not a term: what is left when a formula was stripped from the sentence or a clause was cut
_FRAGMENT = re.compile(r'^(?:for|on|where|since|in|with|as|by|when|if|while|although|because|so|thus|then|here|related|'
                       r'equation|formula|inequality|expression|identity|estimate)\b'
                       r'|\b(?:meaning|notation|denotes|namely|i\.e|such|that|where|which|whose|is|are)$')
_GENERIC = re.compile(r'^(?:(?:an?|the)\s+)?(?:\w+\s+)?(?:conjecture|result|theorem|problem|statement|hypothesis|'
                      r'lemma|claim|question)$', re.I)   # "an elementary conjecture": names nothing
_REFS = re.compile(r'\s*\[\s*\d+(?:\s*,\s*\d+)*\s*\]')
_SENTENCE = re.compile(r'(?<=[.!?])\s+(?=[A-Z])')
_WORD = re.compile(r"[a-z0-9][a-z0-9'\-]*")


@dataclass(frozen=True)
class TermRelation:
    subject: str
    relation: str
    object: str
    kind: str              # word | math | logic
    source: str            # chunk or document id
    span: str              # the sentence, at most MAX_SPAN characters
    extractor: str
    status: str = 'stated'
    weight: float = 1.0

    @property
    def key(self) -> tuple:
        return (self.subject, self.relation, self.object, self.source)


_LATEX = re.compile(r'\\(?:textit|textbf|emph|mathrm|text)\{([^{}]*)\}')
_LEAD = re.compile(r'^(?:in|assuming|under|for|as|by|with|using|thus|moreover|furthermore|here|today|since|although|'
                   r'while|when|after|in particular|indeed|however|hence|therefore|consequently|notably)\b[^,]{0,80},\s*',
                   re.I)
_ABOUT = re.compile(r'^(?:assuming\s+)?(?:the\s+)?(?:validity|truth|study|proof|statement) of\s+', re.I)
_PLUS = re.compile(r'(\d)\s*([a-z])\s*\+\s*(\d)')


def phrase(text: str, *, head: bool = False) -> str:
    """A normalized term phrase: lower case, no LaTeX markup, leading clause, article or 'that', no trailing
    punctuation. ``head`` also cuts an apposition after the first comma (", named after him ...")."""
    out = _LATEX.sub(r'\1', text).replace('$', '')
    out = re.sub(r'\s*\([^()]*\b\d{4}\)', '', out).strip().strip('.;:,').strip().lower()
    previous = None
    while previous != out:
        previous = out
        out = _LEAD.sub('', out).strip()
        out = _ABOUT.sub('', out).strip()
        out = _STRIP.sub('', out).strip()
    if head:
        out = re.split(r',\s|\s+(?:which|who)\s', out, maxsplit=1)[0].strip()
    while out.count('(') > out.count(')'):       # a cut inside a parenthesis: "(1 and 2"
        out = out[:out.rindex('(')].strip()
    previous = None
    while previous != out:                     # dangling words left by a cut: "decision problem for"
        previous = out
        out = re.sub(r'\s+(?:for|in|of|which|that|with|by|to|on|at|from|whose|where|and|or|the|a|an)$', '', out)
    out = _PLUS.sub(r'\1\2+\3', out)
    return re.sub(r'\s+', ' ', out)


def fold(text: str) -> str:
    """Lower case without accents, with dashes as hyphens: 'Erdős–Straus' and 'Erdos-Straus' are one name."""
    import unicodedata
    text = unicodedata.normalize('NFKD', text.lower().replace('–', '-').replace('—', '-'))
    return ''.join(c for c in text if not unicodedata.combining(c))


def terms_in(text: str) -> list[str]:
    """The math terms a sentence uses, singular, in order of first use."""
    seen: dict[str, None] = {}
    for word in _WORD.findall(fold(text)):
        if word in TERMS:
            seen.setdefault(word[:-1] if word.endswith('s') and word[:-1] in TERMS else word, None)
    return list(seen)


_ADJECTIVES = re.compile(r'^(?:(?:renowned|famous|well-known|celebrated|notorious|so-called|classical|classic|'
                         r'unsolved|open|old|longstanding|long-standing|infamous)\s+)+')


def alias_head(text: str) -> str:
    """The last noun phrase of a clause that names something: the words after its last 'the', 'is', 'of'."""
    tail = re.split(r'\b(?:the|is|are|was|of|on|about|likely)\s+', text)[-1].strip()
    tail = _ADJECTIVES.sub('', tail).strip()
    return tail if tail and len(tail.split()) <= 8 else text


def _named(text: str) -> bool:
    """'goldbach conjecture', 'riemann hypothesis': a generic noun with a proper name in front."""
    first = re.sub(r'^(?:an?|the)\s+', '', text.lower()).split()[0]
    return first not in _COMMON_ADJECTIVES


_COMMON_ADJECTIVES = {'elementary', 'new', 'simple', 'stronger', 'weaker', 'general', 'famous', 'certain', 'main',
                      'following', 'previous', 'above', 'similar', 'related', 'open', 'classical', 'known', 'second',
                      'first', 'last', 'other', 'another', 'natural', 'standard', 'conjecture', 'result', 'theorem',
                      'problem', 'statement', 'hypothesis', 'lemma', 'claim', 'question', 'same', 'original', 'old',
                      'deep', 'important', 'surprising', 'striking', 'strong', 'weak', 'recent', 'our'}


def _mathematical(text: str) -> bool:
    return bool(terms_in(text))


def sentences(text: str) -> list[str]:
    text = _REFS.sub('', re.sub(r'\s+', ' ', text or ''))
    return [s.strip() for s in _SENTENCE.split(text) if s.strip()]


def extract_relations(source: str, text: str) -> list[TermRelation]:
    """Relations stated in one chunk."""
    rows: list[TermRelation] = []
    for sentence in sentences(text):
        span = sentence[:MAX_SPAN]
        found = terms_in(sentence)
        for i, left in enumerate(found):
            for right in found[i + 1:]:
                a, b = sorted((left, right))
                rows.append(TermRelation(a, 'cooccurs', b, 'word', source, span, 'sentence.cooccurrence.v1'))
        body = sentence.rstrip('.!?')
        for relation, pattern in _PATTERNS:
            match = pattern.match(body)
            if not match:
                continue
            x, y = phrase(match['x'], head=True), phrase(match['y'], head=True)
            if ('known' in match.re.pattern or 'reformulated' in match.re.pattern) and _CLAUSE.search(x):
                x = alias_head(x)                  # "the present work studies the renowned X" -> "X"
            if any(bad in x + y for bad in ('{', 'mw-', 'http')):
                break
            if relation == 'generalizes':              # x generalizes y: y is a special case of x
                relation, x, y = 'special_case_of', y, x
            elif relation == 'follows_from':           # x follows from y: y implies x
                relation, x, y = 'implies', y, x
            x, y = re.sub(r'\s+(?:also|then|thus|therefore|hence|too)$', '', x), y
            if (x and y and x != y and not _VAGUE.match(x) and not _VAGUE.match(y)
                    and not _FRAGMENT.search(x) and not _FRAGMENT.search(y)
                    and not _VERB.search(x) and not _VERB.search(y)        # a clause, not a term
                    and not (relation in ('implies', 'equivalent', 'special_case_of') and (_GENERIC.match(x) and not
                             _named(x) or _GENERIC.match(y) and not _named(y))) and len(x.split()) <= MAX_PHRASE_WORDS and len(y.split()) <= MAX_PHRASE_WORDS
                    and (_mathematical(x) and _mathematical(y)
                         or match.re.pattern.find('known|called') >= 0 and (_mathematical(x) or _mathematical(y)))):
                rows.append(TermRelation(x, relation, y, 'math', source, span, f'sentence.{relation}.v1'))
            break                                  # one pattern per sentence, in the order above
    return rows


def kb_relations(kb) -> list[TermRelation]:
    """Rows for the Derive knowledge base: its identities and the sentences of its entries."""
    rows: list[TermRelation] = []
    for index, entry in enumerate(kb.get('entries', [])):
        source = f"derive-kb:{entry.get('id') or index}"
        if entry.get('lhs') and entry.get('rhs') and (entry.get('check') or {}).get('strength') == 'exact':
            rows.append(TermRelation(str(entry['lhs']), 'equals', str(entry['rhs']), 'math', source,
                                     str(entry.get('source_formula') or '')[:MAX_SPAN], 'kb.identity.v1',
                                     status='checked'))
        text = ' '.join(str((entry.get('source') or {}).get(k) or '') for k in ('quote',))
        rows += extract_relations(source, text)
    for entry in kb.get('curated', []):
        source = f"derive-kb:{entry.get('id')}"
        if str(entry.get('lhs')) not in ('', 'None') and str(entry.get('rhs')) not in ('', 'None'):
            rows.append(TermRelation(str(entry['lhs']), 'equals', str(entry['rhs']), 'math', source,
                                     str(entry.get('concept') or '')[:MAX_SPAN], 'kb.curated_identity.v1',
                                     status='checked'))
        rows += extract_relations(source, str(entry.get('note') or ''))
    return rows


def corpus_word_rows(name: str, pair_counts: dict, term_counts: dict, sentences_counted: int,
                     examples: dict | None = None, *, min_count: int = 2) -> list[TermRelation]:
    """Word rows for a large corpus, stored in aggregate (one row per pair, one per term, one total)."""
    rows = [TermRelation(a, 'cooccurs', b, 'word', name, (examples or {}).get((a, b), '')[:MAX_SPAN],
                         'corpus.cooccurrence.v1', weight=float(c))
            for (a, b), c in pair_counts.items() if c >= min_count]
    rows += [TermRelation(t, 'occurs', '', 'word', name, '', 'corpus.cooccurrence.v1', weight=float(c))
             for t, c in term_counts.items()]
    rows.append(TermRelation('', 'sentences', '', 'word', name, '', 'corpus.cooccurrence.v1',
                             weight=float(sentences_counted)))
    return rows


def proofwiki_rows(record: dict) -> list[TermRelation]:
    """Structured rows of one ProofWiki theorem: what its proof cites, and its categories."""
    title = phrase(str(record.get('title') or ''))
    if not title:
        return []
    source = f"proofwiki:{record.get('id')}"
    span = str(record.get('theorem_url') or '')[:MAX_SPAN]
    rows = []
    for ref in list(record.get('proof_references') or [])[:40]:
        if str(ref).lower().startswith('category:'):
            continue
        name = phrase(re.sub(r'^(?:Definition|Axiom|Theorem):', '', str(ref)).replace('_', ' '))
        if name and name != title:
            rows.append(TermRelation(title, 'uses', name, 'math', source, span, 'proofwiki.proof_reference.v1'))
    for category in list(record.get('categories') or [])[:20]:
        name = phrase(str(category).replace('_', ' '))
        if name and not name.startswith(('proven results', 'proofs by', 'pages ', 'articles ')):
            rows.append(TermRelation(title, 'in_category', name, 'math', source, span, 'proofwiki.category.v1'))
    rows += [TermRelation(r.subject, r.relation, r.object, r.kind, source, span, 'proofwiki.title.' + r.relation + '.v1')
             for r in extract_relations(source, str(record.get('title') or '') + '.') if r.kind == 'math']
    m = re.match(r'^equivalence of definitions of (.+)$', title)
    if m:
        rows.append(TermRelation(m[1], 'has_equivalent_definitions', title, 'math', source, span,
                                 'proofwiki.equivalence.v1'))
    return rows


class RelationTable:
    """The stored rows of one tenant cache. Appending is idempotent per (subject, relation, object, source)."""

    def __init__(self, rows: Iterable[TermRelation] = ()):
        self.rows: list[TermRelation] = []
        self._keys: set[tuple] = set()
        self.extend(rows)

    def extend(self, rows: Iterable[TermRelation]) -> int:
        added = 0
        for row in rows:
            if row.key not in self._keys:
                self._keys.add(row.key)
                self.rows.append(row)
                added += 1
        return added

    def by_kind(self, kind: str) -> list[TermRelation]:
        return [r for r in self.rows if r.kind == kind]

    def cooccurrence(self) -> tuple[dict[tuple[str, str], int], dict[str, int], int]:
        """Pair counts, term counts (sentences using the term), and the number of sentences counted.

        Per-sentence rows count once each. A corpus stored in aggregate has ``cooccurs`` rows whose weight is the
        pair count, ``occurs`` rows (term, weight = sentences using it) and one ``sentences`` row (the total).
        """
        pairs: dict[tuple[str, str], int] = {}
        spans: dict[str, set[str]] = {}
        counts: dict[str, int] = {}
        total = 0
        for row in self.rows:
            if row.relation == 'cooccurs':
                weight = int(row.weight) if row.extractor == 'corpus.cooccurrence.v1' else 1
                pairs[(row.subject, row.object)] = pairs.get((row.subject, row.object), 0) + weight
                if weight == 1 and row.extractor != 'corpus.cooccurrence.v1':
                    for term in (row.subject, row.object):
                        spans.setdefault(term, set()).add(row.source + '|' + row.span)
            elif row.relation == 'occurs':
                counts[row.subject] = counts.get(row.subject, 0) + int(row.weight)
            elif row.relation == 'sentences':
                total += int(row.weight)
        for term, items in spans.items():
            counts[term] = counts.get(term, 0) + len(items)
        total += len({s for v in spans.values() for s in v})
        return pairs, counts, max(total, 1)

    def to_json(self) -> dict:
        return dict(schema=SCHEMA, rows=[asdict(r) for r in self.rows])

    @classmethod
    def from_json(cls, data: dict) -> 'RelationTable':
        if data.get('schema') != SCHEMA:
            raise ValueError(f'expected {SCHEMA}')
        return cls(TermRelation(**row) for row in data.get('rows', []))


def load_table(path: Path) -> RelationTable:
    path = Path(path)
    if not path.exists():
        return RelationTable()
    return RelationTable.from_json(json.loads(path.read_text(encoding='utf-8')))


def save_table(path: Path, table: RelationTable) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(table.to_json(), ensure_ascii=False), encoding='utf-8')
    tmp.replace(path)


_OPEN: dict[str, tuple[tuple[int, int] | None, RelationTable, bool]] = {}


def _stamp(path: Path) -> tuple[int, int] | None:
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    return stat.st_mtime_ns, stat.st_size


def merge_chunks(path: Path, chunks: list[tuple[str, str]], *, save: bool = True) -> int:
    """The ingest hook: extract every chunk's relations and append them to the table at ``path``.

    The table stays open in this process between calls, so a folder of documents is read once instead of once per
    document (that was quadratic). It is read again if the file changed on disk. ``save=False`` defers the write
    until :func:`flush_table`; the ingest uses it for ``consolidate="end"``.
    """
    path = Path(path)
    name = str(path.resolve())
    stamp, table, dirty = _OPEN.get(name, (None, None, False))
    if table is None or (not dirty and stamp != _stamp(path)):
        table, dirty = load_table(path), False
    added = table.extend(row for source, text in chunks for row in extract_relations(source, text))
    dirty = dirty or bool(added) or not path.exists()
    if dirty and save:
        save_table(path, table)
        dirty = False
    _OPEN[name] = (_stamp(path), table, dirty)
    return added


def flush_table(path: Path) -> None:
    """Write a table whose save :func:`merge_chunks` deferred."""
    path = Path(path)
    name = str(path.resolve())
    entry = _OPEN.get(name)
    if entry and entry[2]:
        save_table(path, entry[1])
        _OPEN[name] = (_stamp(path), entry[1], False)


BASE_TABLE = Path(__file__).parent / 'data' / 'term_relations_base.json'


def base_table() -> RelationTable:
    """The table built by tools/build_term_relations.py from the Derive KB, the primer and WikiText."""
    return load_table(BASE_TABLE)
