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
'''.split())

_STRIP = re.compile(r'^(?:the statement that|that|the|a|an)\s+', re.I)
_PATTERNS = (
    ('equivalent', re.compile(r'^(?P<x>.+?)\s+if and only if\s+(?P<y>.+)$', re.I)),
    ('equivalent', re.compile(r'^(?P<x>.+?)\s+is equivalent to\s+(?P<y>.+)$', re.I)),
    ('conjugate', re.compile(r'^(?P<x>.+?)\s+is conjugate to\s+(?P<y>.+)$', re.I)),
    ('special_case_of', re.compile(r'^(?P<x>.+?)\s+is a special case of\s+(?P<y>.+)$', re.I)),
    ('inverse_of', re.compile(r'^(?P<x>.+?)\s+is the inverse of\s+(?P<y>.+)$', re.I)),
    ('predicts', re.compile(r'^(?P<x>.+?)\s+predicts\s+(?:that\s+)?(?P<y>.+)$', re.I)),
    ('implies', re.compile(r'^if\s+(?P<x>.+?),?\s+then\s+(?P<y>.+)$', re.I)),
    ('implies', re.compile(r'^(?P<x>.+?)\s+implies\s+(?:that\s+)?(?P<y>.+)$', re.I)),
    ('is_a', re.compile(r'^(?P<x>.+?)\s+is (?:a|an)\s+(?P<y>.+)$', re.I)),
)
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


def phrase(text: str) -> str:
    """A normalized term phrase: lower case, no leading article or 'that', no trailing punctuation."""
    out = re.sub(r'\s*\([^()]*\b\d{4}\)', '', text).strip().strip('.;:,').strip().lower()
    previous = None
    while previous != out:
        previous, out = out, _STRIP.sub('', out).strip()
    return re.sub(r'\s+', ' ', out)


def terms_in(text: str) -> list[str]:
    """The math terms a sentence uses, singular, in order of first use."""
    seen: dict[str, None] = {}
    for word in _WORD.findall(text.lower()):
        if word in MATH_TERMS:
            seen.setdefault(word[:-1] if word.endswith('s') and word[:-1] in MATH_TERMS else word, None)
    return list(seen)


def _mathematical(text: str) -> bool:
    return bool(terms_in(text))


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE.split(re.sub(r'\s+', ' ', text or '')) if s.strip()]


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
            x, y = phrase(match['x']), phrase(match['y'])
            if (x and y and x != y and len(x.split()) <= MAX_PHRASE_WORDS and len(y.split()) <= MAX_PHRASE_WORDS
                    and _mathematical(x) and _mathematical(y)):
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
        """Pair counts, term counts (sentences using the term), and the number of sentences with a pair."""
        pairs: dict[tuple[str, str], int] = {}
        spans: dict[str, set[str]] = {}
        for row in self.rows:
            if row.relation != 'cooccurs':
                continue
            pairs[(row.subject, row.object)] = pairs.get((row.subject, row.object), 0) + 1
            for term in (row.subject, row.object):
                spans.setdefault(term, set()).add(row.source + '|' + row.span)
        total = len({s for v in spans.values() for s in v})
        return pairs, {t: len(v) for t, v in spans.items()}, max(total, 1)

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


def merge_chunks(path: Path, chunks: list[tuple[str, str]]) -> int:
    """The ingest hook: extract every chunk's relations and append them to the table at ``path``."""
    table = load_table(path)
    added = table.extend(row for source, text in chunks for row in extract_relations(source, text))
    if added or not Path(path).exists():
        save_table(path, table)
    return added


BASE_TABLE = Path(__file__).parent / 'data' / 'term_relations_base.json'


def base_table() -> RelationTable:
    """The table built by tools/build_term_relations.py from the Derive KB, the primer and WikiText."""
    return load_table(BASE_TABLE)
