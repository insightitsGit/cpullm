"""Derive knowledge base: definitions and relations extracted from OpenStax first editions (CC BY 4.0).

Entries (docs/derive-node-design.md, section 3):
- ``identity``: a relation checked true for all values (exactly, or numerically at random points), e.g.
  sin(x)^2 + cos(x)^2 = 1;
- ``definition_formula``: a formula that defines a symbol, e.g. the unit-circle definition x = cos(t), or the
  general term of an arithmetic sequence; true by definition, so it is not checked;
- ``instance``: a true numeric example from the exposition, e.g. 3*8 = 24;
- ``concept``: a glossary definition in words, e.g. "sine function: the y-value of the point on a unit circle...".

Every entry keeps the book, edition, module, section, the exact source sentence and the licence. ``build`` turns
the candidates produced by ``tools/openstax_rules.py`` into entries; ``load_kb`` reads the shipped file.

``load_kb`` also attaches ``curated`` representations that are not in those books. They are maintainer-written,
checked when used, and never presented as textbook quotations. The OpenStax first-edition modules extracted for
this knowledge base (including ``m51289`` and ``m51290``) do not state the exponential forms of sine and cosine.
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

KB_PATH = Path(__file__).with_name('data') / 'derive_kb_openstax_1e.json'
LICENCE = 'CC BY 4.0'
ATTRIBUTION = ('Contains material from OpenStax first editions (Algebra and Trigonometry, Precalculus, Prealgebra), '
               'Rice University, licensed under CC BY 4.0. Access for free at openstax.org. Formulas were converted '
               'from MathML to linear text and checked; no other changes to quoted sentences.')
BOOKS = {
    'algebra-and-trigonometry-1e': 'OpenStax, Algebra and Trigonometry (first edition)',
    'precalculus-1e': 'OpenStax, Precalculus (first edition)',
    'prealgebra-1e': 'OpenStax, Prealgebra (first edition)',
}
# Prose sentences quoted verbatim as concept entries (the glossary misses them).
PROSE = (
    ('prealgebra-1e', 'm52998', 'multiplication', r'Multiplication is a way to represent repeated addition\.'),
)
_TRIG = 'sin|cos|tan|cot|sec|csc'
_PLACEHOLDERS = [c for c in 'ABCDFGHJKLMNOPQRSTUVWXYZ']


def _clean(formula):
    text = formula.strip().rstrip('.,;: ')
    if ':' in text:
        text = text.split(':')[-1]
    text = re.sub(rf'\b({_TRIG})\^\(([^()]+)\)\s*(\([^()]*\)|[A-Za-z0-9]+)', r'\1(\3)^(\2)', text)
    text = text.replace('π', 'pi').replace('{', '(').replace('}', ')')
    return ' '.join(text.split())


def _subscripts(text):
    """Map subscripted names (a_n, a_1, S_n) to free single letters; return the text and the mapping."""
    mapping = {}
    letters = iter(_PLACEHOLDERS)

    def swap(match):
        name = match[0].replace(' ', '')
        if name not in mapping:
            mapping[name] = next(letters)
        return mapping[name]
    return re.sub(r'\b[A-Za-z]_\s*[A-Za-z0-9]+', swap, text), {v: k for k, v in mapping.items()}


def parse_side(text):
    """A SymPy expression for one side, with summation notation SUM[k=a][b] body."""
    import sympy as sp
    from cpu_llm.math_node import parse
    match = re.match(r'^\s*SUM\[\s*([a-z])\s*=\s*([^\]]+)\]\[([^\]]+)\]\s*(.+)$', text)
    if match:
        index = sp.Symbol(match[1], integer=True)
        body = parse(match[4]).subs(sp.Symbol(match[1]), index)
        return sp.Sum(body, (index, parse(match[2]), parse(match[3])))
    return parse(text)


def classify(lhs, rhs):
    """('identity', strength, method) | ('definition_formula', None, reason) | ('instance', 'exact', ...) | None."""
    import sympy as sp
    free = (lhs.free_symbols | rhs.free_symbols)
    if not free:
        try:
            return ('instance', 'exact', 'both sides evaluated exactly') if sp.simplify(lhs - rhs) == 0 else None
        except Exception:
            return None
    try:
        difference = sp.simplify(sp.trigsimp((lhs - rhs).doit()))
        if difference == 0:
            return 'identity', 'exact', 'the difference of the two sides simplifies to 0'
    except Exception:                          # simplification can fail on unusual forms; fall back to sampling
        pass
    sums = {s for e in (lhs, rhs) for node in sp.preorder_traversal(e) if isinstance(node, sp.Sum)
            for s in node.free_symbols}
    rng, agree = random.Random(7), True
    for _ in range(6):
        point = {s: (sp.Integer(rng.randint(1, 9)) if s in sums or s.is_integer else
                     sp.Rational(rng.randint(2, 13), 10)) for s in free}
        try:
            a, b = sp.N(lhs.subs(point).doit(), 30), sp.N(rhs.subs(point).doit(), 30)
            if not (a.is_finite and b.is_finite) or abs(a - b) > 1e-20 * max(1, abs(a)):
                agree = False
                break
        except Exception:                      # any failure to evaluate means "not shown to be an identity"
            agree = False
            break
    if agree:
        return 'identity', 'numeric', 'the two sides agree to 20 digits at six random points'
    head = lhs if isinstance(lhs, sp.Symbol) or (isinstance(lhs, sp.Function) and lhs.args and
                                                   all(isinstance(a, sp.Symbol) for a in lhs.args)) else None
    general = len(rhs.free_symbols) >= 2 or any(isinstance(node, sp.Function) and node.free_symbols
                                                for node in sp.preorder_traversal(rhs))
    if head is not None and head not in rhs.free_symbols and general:
        return 'definition_formula', None, 'defines the left-hand symbol; true by definition, not checked'
    return None


def build(candidates):
    """Verified, de-duplicated entries from extractor candidates (exposition and glossary only)."""
    import sympy as sp
    entries, seen = [], set()
    for c in candidates:
        source = dict(book=BOOKS[c['book']], book_key=c['book'], module=c['module'], section=c['section'],
                      heading=c.get('heading'), quote=c.get('sentence', ''), licence=LICENCE)
        if c['role'] == 'definition':
            key = ('concept', c['term'].casefold())
            if key not in seen:
                seen.add(key)
                entries.append(dict(kind='concept', concept=c['term'], description=c['sentence'], source=source))
            continue
        if c['role'] != 'exposition':
            continue                                # worked problems and exercises are not rules
        text = _clean(c['formula'])
        if re.search(r'\b[fgh]\s*\(', text):
            continue                                # function notation f(x) cannot be read as a product
        if text.count('=') != 1 or '±' in text or '∓' in text or '...' in text or '<' in text or '>' in text:
            continue
        text, symbols = _subscripts(text)
        left, right = (side.strip() for side in text.split('='))
        try:
            with sp.evaluate(False):                # keep the written form: sin(-x), b*a, (a^m)^n
                lhs, rhs = parse_side(left), parse_side(right)
        except Exception:
            continue
        if sp.srepr(lhs) == sp.srepr(rhs):
            continue
        if not all(isinstance(e, sp.Expr) for e in (lhs, rhs)):
            continue
        verdict = classify(lhs, rhs)
        if verdict is None:
            continue
        kind, strength, method = verdict
        key = (kind, sp.srepr(lhs), sp.srepr(rhs))
        mirror = (kind, sp.srepr(rhs), sp.srepr(lhs))
        if key in seen or mirror in seen:
            continue
        seen.add(key)
        entries.append(dict(kind=kind, lhs=str(lhs), rhs=str(rhs), symbols=symbols, source_formula=c['formula'],
                            derivation_step=c.get('derivation_step', 0),
                            check=dict(strength=strength, method=method) if strength else dict(method=method),
                            concept=c.get('heading') or c['section'], source=source))
    for book, module, concept, pattern in PROSE:
        for c in candidates:
            if c['module'] == module and re.search(pattern, c.get('sentence', '')):
                quote = re.search(pattern, c['sentence'])[0]
                entries.append(dict(kind='concept', concept=concept, description=quote,
                                    source=dict(book=BOOKS[book], book_key=book, module=module,
                                                section=c['section'], heading=c.get('heading'), quote=quote,
                                                licence=LICENCE)))
                break
    for number, entry in enumerate(entries, 1):
        entry['id'] = f'openstax-1e-{number:04d}'
    return dict(schema='derive-kb-v1', attribution=ATTRIBUTION, licence=LICENCE, entries=entries)


# Maintainer-written representations. Not quotations: do not put them in ``entries`` or give them an OpenStax licence.
CURATED_REPRESENTATIONS = (
    {
        'kind': 'representation',
        'role': 'representation',
        'id': 'curated-euler-sin',
        'concept': 'Euler form of sine',
        'lhs': 'sin(x)',
        'rhs': '(exp(I*x) - exp(-I*x))/(2*I)',
        'representation': 'exponential',
        'origin': 'curated',
        'note': ('Maintainer-written. The extracted OpenStax first-edition modules, including m51289 and m51290, '
                 'do not state this identity.'),
        'source': {'book': None, 'book_key': None, 'module': None, 'section': 'Euler form', 'heading': None,
                   'quote': None, 'licence': None, 'origin': 'curated'},
    },
    {
        'kind': 'representation',
        'role': 'representation',
        'id': 'curated-euler-cos',
        'concept': 'Euler form of cosine',
        'lhs': 'cos(x)',
        'rhs': '(exp(I*x) + exp(-I*x))/2',
        'representation': 'exponential',
        'origin': 'curated',
        'note': ('Maintainer-written. The extracted OpenStax first-edition modules, including m51289 and m51290, '
                 'do not state this identity.'),
        'source': {'book': None, 'book_key': None, 'module': None, 'section': 'Euler form', 'heading': None,
                   'quote': None, 'licence': None, 'origin': 'curated'},
    },
    {
        'kind': 'representation',
        'role': 'representation',
        'id': 'curated-residues',
        'concept': 'residue classes',
        'lhs': None,
        'rhs': None,
        'representation': 'residues',
        'origin': 'curated',
        'note': ('Every integer equals m*k + r for exactly one residue r with 0 <= r < m and some integer k. '
                 'A universal claim is established only for the residues that are checked.'),
        'source': {'book': None, 'book_key': None, 'module': None, 'section': 'Residues', 'heading': None,
                   'quote': None, 'licence': None, 'origin': 'curated'},
    },
    {
        'kind': 'representation',
        'role': 'definition',
        'id': 'curated-even-integer',
        'concept': 'even integer',
        'lhs': None,
        'rhs': None,
        'representation': 'residues',
        'origin': 'curated',
        'note': ('Maintainer-written definition. An integer n is even when n = 2*k for some integer k.'),
        'source': {'book': None, 'book_key': None, 'module': None, 'section': 'Parity', 'heading': None,
                   'quote': None, 'licence': None, 'origin': 'curated'},
    },
    {
        'kind': 'representation',
        'role': 'definition',
        'id': 'curated-odd-integer',
        'concept': 'odd integer',
        'lhs': None,
        'rhs': None,
        'representation': 'residues',
        'origin': 'curated',
        'note': ('Maintainer-written definition. An integer n is odd when n = 2*k + 1 for some integer k.'),
        'source': {'book': None, 'book_key': None, 'module': None, 'section': 'Parity', 'heading': None,
                   'quote': None, 'licence': None, 'origin': 'curated'},
    },
    {
        'kind': 'representation',
        'role': 'definition',
        'id': 'curated-division-remainder',
        'concept': 'remainder',
        'lhs': None,
        'rhs': None,
        'representation': 'residues',
        'origin': 'curated',
        'note': ('Maintainer-written statement of the division algorithm. For integers n and m >= 1 there are unique integers q and r with n = m*q + r and 0 <= r < m; r is the remainder of n modulo m.'),
        'source': {'book': None, 'book_key': None, 'module': None, 'section': 'Division algorithm', 'heading': None,
                   'quote': None, 'licence': None, 'origin': 'curated'},
    },
    {
        'kind': 'representation',
        'role': 'definition',
        'id': 'curated-difference-of-powers',
        'concept': 'difference of powers',
        'lhs': 'a**n - b**n',
        'rhs': '(a - b)*Sum(a**j*b**(n - 1 - j), (j, 0, n - 1))',
        'representation': 'factoring',
        'origin': 'curated',
        'note': ('Maintainer-written identity. For every integer n >= 1, a**n - b**n = (a - b)*(a**(n-1) + a**(n-2)*b + ... + b**(n-1)); with integers a and b, a - b divides a**n - b**n.'),
        'source': {'book': None, 'book_key': None, 'module': None, 'section': 'Factoring', 'heading': None,
                   'quote': None, 'licence': None, 'origin': 'curated'},
    },
    {
        'kind': 'representation',
        'role': 'definition',
        'id': 'curated-induction',
        'concept': 'mathematical induction',
        'lhs': None,
        'rhs': None,
        'representation': 'induction',
        'origin': 'curated',
        'note': ('Maintainer-written principle. If P(n0) holds and P(k) implies P(k + 1) for every integer k >= n0, then P(n) holds for every integer n >= n0. Checking finitely many cases is not an induction proof.'),
        'source': {'book': None, 'book_key': None, 'module': None, 'section': 'Induction', 'heading': None,
                   'quote': None, 'licence': None, 'origin': 'curated'},
    },
    {
        'kind': 'representation',
        'role': 'definition',
        'id': 'curated-unit-fraction',
        'concept': 'unit fraction',
        'lhs': None,
        'rhs': None,
        'representation': 'fractions',
        'origin': 'curated',
        'note': ('Maintainer-written definition. A unit fraction is 1/n for an integer n >= 1.'),
        'source': {'book': None, 'book_key': None, 'module': None, 'section': 'Unit fractions', 'heading': None,
                   'quote': None, 'licence': None, 'origin': 'curated'},
    },
    {
        'kind': 'representation',
        'role': 'definition',
        'id': 'curated-egyptian-fraction',
        'concept': 'egyptian fraction',
        'lhs': None,
        'rhs': None,
        'representation': 'fractions',
        'origin': 'curated',
        'note': ('Maintainer-written definition. An Egyptian fraction representation writes a positive rational number as a sum of unit fractions. The Erdős–Straus statement 4/n = 1/x + 1/y + 1/z allows equal denominators.'),
        'source': {'book': None, 'book_key': None, 'module': None, 'section': 'Unit fractions', 'heading': None,
                   'quote': None, 'licence': None, 'origin': 'curated'},
    },
    {
        'kind': 'representation',
        'role': 'definition',
        'id': 'curated-quadratic-residue',
        'concept': 'quadratic residue',
        'lhs': None,
        'rhs': None,
        'representation': 'residues',
        'origin': 'curated',
        'note': ('Maintainer-written definition. An integer r is a quadratic residue modulo m when x**2 = r (mod m) for some integer x; otherwise it is a quadratic non-residue modulo m.'),
        'source': {'book': None, 'book_key': None, 'module': None, 'section': 'Quadratic residues', 'heading': None,
                   'quote': None, 'licence': None, 'origin': 'curated'},
    },
    {
        'kind': 'representation',
        'role': 'lemma',
        'id': 'curated-egyptian-multiples',
        'concept': 'multiples of an Egyptian fraction',
        'lhs': None,
        'rhs': None,
        'representation': 'fractions',
        'origin': 'curated',
        'note': ('Maintainer-written lemma. If 4/n = 1/x + 1/y + 1/z, then 4/(m*n) = 1/(m*x) + 1/(m*y) + 1/(m*z) for every integer m >= 1 (divide both sides by m). So 4/n has such a representation whenever 4/p does for some prime factor p of n.'),
        'source': {'book': None, 'book_key': None, 'module': None, 'section': 'Unit fractions', 'heading': None,
                   'quote': None, 'licence': None, 'origin': 'curated'},
    },
    {
        'kind': 'representation',
        'role': 'cited_theorem',
        'id': 'curated-mordell-obstruction',
        'concept': 'mordell obstruction',
        'lhs': None,
        'rhs': None,
        'representation': 'residues',
        'origin': 'curated',
        'note': ('Cited result, not re-proved here (L. J. Mordell, Diophantine Equations, 1969; K. Yamamoto, 1965). A polynomial identity 4/n = 1/x(k) + 1/y(k) + 1/z(k) valid for every n = M*k + r cannot exist when r is a quadratic residue modulo M. The six classes mod 840 left by such identities, 1, 121, 169, 289, 361 and 529, are the squares of the units mod 840.'),
        'source': {'book': None, 'book_key': None, 'module': None, 'section': 'Erdős–Straus', 'heading': None,
                   'quote': None, 'licence': None, 'origin': 'curated'},
    },
)


# Corrections found by ``audit_kb`` (2026-12-03). Applied on load so a rebuild of the JSON cannot lose them; the
# extracted value is kept beside each correction (``concept_raw``).
# - 0153 and 0154 hold only under conditions: ((-1)**2)**(1/2) = 1, not -1. They were sampled at positive points
#   only. A conditional rule is not used for rewriting, because Derive's symbols carry no sign assumptions.
# - Nine concept names were table descriptions ("Table labeled ...", "... with three cells. First: ...").
# - 0006 repeats 0005 (two steps of one worked example).
KB_CORRECTIONS = {
    'openstax-1e-0153': dict(conditions='a > 0, or m and n integers'),
    'openstax-1e-0154': dict(conditions='a > 0 and b > 0, or m an integer'),
    'openstax-1e-0006': dict(duplicate_of='openstax-1e-0005'),
}
CONCEPT_NAMES = (
    ('"Even-Odd Identities" with three cells', 'Even-odd identities'),
    ('"Pythagorean Identities" with three cells', 'Pythagorean identities'),
    ('Table labeled "Quotient Identities."', 'Quotient identities'),
    ('Table labeled "Reciprocal Identities."', 'Reciprocal identities'),
    ('Three rows, two columns/ The table has ordered pairs of these row values: (sin(theta) = cos(pi/2 - theta)',
     'Cofunction identities'),
    ('Two rows, two columns. The table has ordered pairs of these row values: (Sum formula for cosine',
     'Sum and difference formulas for cosine'),
    ('Objective 1: Determine if a sequence is arithmetic', 'Arithmetic sequence'),
    ('Objective 1: Determine if a sequence is geometric', 'Geometric sequence'),
    ('The table has nine rows and three columns.', None),   # resolved below from the entry's section heading
)


def _correct(entry):
    entry.update(KB_CORRECTIONS.get(entry.get('id'), {}))
    name = str(entry.get('concept') or '')
    for prefix, clean in CONCEPT_NAMES:
        if name.startswith(prefix):
            entry['concept_raw'] = name
            entry['concept'] = clean or entry['source'].get('section')
            break
    source = entry.get('source') or {}
    if not source.get('quote') and entry.get('source_formula'):
        # Shown in a table or display equation with no surrounding sentence; the formula itself is the citation.
        entry['quote_status'] = 'formula_only'
    return entry


def load_kb(path=KB_PATH):
    kb = json.loads(Path(path).read_text(encoding='utf-8'))
    kb['entries'] = [_correct(entry) for entry in kb['entries']]
    kb['curated'] = [{**item, 'source': dict(item['source'])} for item in CURATED_REPRESENTATIONS]
    return kb


def definition_sentence(term, description):
    """'The sine function is the y-value of ...' from a glossary pair, so ordinary definition questions bind."""
    description = description.strip().rstrip('.')
    lowered = description.casefold()
    if lowered.startswith(term.casefold()) or re.match(r'^(?:a|an|the|if)\b', lowered) and term.casefold() in lowered[:80]:
        return description + '.'
    article = 'An' if term[:1].casefold() in 'aeiou' else 'A'
    if term[:1].isupper() or term.casefold().endswith(('identity', 'identities', 'formulas', 'notation', 'function')):
        article = 'The'
    plural = term.casefold().endswith(('identities', 'formulas'))
    verb = 'are' if plural else 'is'
    body = description[:1].lower() + description[1:]
    if plural and re.match(r'^(?:set|pair) of\b', body):
        body = 'a ' + body
    return f'{article} {term} {verb} {body}.'


def kb_documents(kb=None):
    """One SourceDocument per module, for ingestion: each paragraph is one entry with its words and its rule."""
    from cpu_llm.documents import SourceDocument
    kb = kb or load_kb()
    by_module = {}
    for entry in kb['entries']:
        source = entry['source']
        if entry['kind'] == 'concept':
            text = definition_sentence(entry['concept'], entry['description']) + \
                f' (Source: {source["book"]}, {source["section"]}.)'
        else:
            mapping = ', '.join(f'{k} = {v}' for k, v in entry.get('symbols', {}).items())
            text = (f'{entry["concept"]}: {entry["lhs"]} = {entry["rhs"]}' + (f' (where {mapping})' if mapping else '')
                    + f'. Context: {source["quote"][:300]} (Source: {source["book"]}, {source["section"]}.)')
        by_module.setdefault(f'derive-{source["book_key"]}-{source["module"]}', []).append(text)
    return [SourceDocument(name, tuple(paragraphs)) for name, paragraphs in by_module.items()]


def audit_kb(kb=None):
    """Re-check every entry instead of trusting its stored ``check``. Returns a report; changes nothing.

    - identities and instances are re-proved: an exact proof, or 20-digit agreement at 24 points (four times the
      build-time sampling);
    - definition formulas must still have the shape of a definition;
    - concepts need a description, a source sentence and a clean name (no table captions or quoted cells);
    - every OpenStax entry needs its book, module, section, quote and licence;
    - curated entries must say they are curated, carry no quote or licence, and any formula they state must check;
    - duplicates (same two sides) are reported.
    """
    import sympy as sp
    kb = kb or load_kb()
    problems, numeric_only, seen = [], [], {}
    counts = dict(entries=len(kb['entries']), curated=len(kb.get('curated', [])), rechecked=0)

    def flag(entry, issue):
        problems.append(dict(id=entry.get('id'), kind=entry.get('kind'), concept=entry.get('concept'), issue=issue))

    for entry in kb['entries']:
        source = entry.get('source') or {}
        for field in ('book', 'book_key', 'module', 'section'):
            if not source.get(field):
                flag(entry, f'source.{field} missing')
        if not source.get('quote'):
            if entry.get('quote_status') == 'formula_only':
                counts['formula_only'] = counts.get('formula_only', 0) + 1
            else:
                flag(entry, 'no source sentence and no source formula')
        if entry.get('licence', source.get('licence')) not in (None, LICENCE) or source.get('licence') != LICENCE:
            flag(entry, 'licence is not ' + LICENCE)
        name = str(entry.get('concept') or '')
        if not name or len(name) > 60 or '"' in name or re.search(r'\bcells?\b|\bfirst:|\bsecond:', name, re.I):
            flag(entry, 'concept name is not a clean term')
        if entry['kind'] == 'concept':
            if not str(entry.get('description') or '').strip():
                flag(entry, 'concept without a description')
            continue
        key = (entry.get('lhs'), entry.get('rhs'))
        if key in seen and entry.get('duplicate_of') != seen[key]:
            flag(entry, f'duplicate of {seen[key]}')
        seen.setdefault(key, entry.get('id'))
        try:
            lhs, rhs = parse_side(_clean(entry['lhs'])), parse_side(_clean(entry['rhs']))
        except Exception as exc:                 # a stored side that no longer parses is a defect
            flag(entry, f'does not parse: {type(exc).__name__}')
            continue
        counts['rechecked'] += 1
        if entry['kind'] == 'definition_formula':
            if classify(lhs, rhs) is None:
                flag(entry, 'no longer has the shape of a definition')
            continue
        verdict = _recheck(lhs, rhs)
        stored = (entry.get('check') or {}).get('strength')
        if verdict == 'numeric' and _recheck(lhs, rhs, signed=True) is None and not entry.get('conditions'):
            flag(entry, 'holds only under conditions (fails at negative values) but states none')
        if verdict is None:
            flag(entry, f'stored as {stored}, but the two sides differ')
        elif verdict == 'numeric':
            numeric_only.append(entry.get('id'))
            if stored == 'exact':
                flag(entry, 'stored as exact, but only numeric agreement was re-established')
    for item in kb.get('curated', []):
        source = item.get('source') or {}
        if item.get('origin') != 'curated' or source.get('origin') != 'curated':
            flag(item, 'curated entry is not labelled curated')
        if source.get('quote') or source.get('licence'):
            flag(item, 'curated entry carries a quotation or a licence')
        if not str(item.get('note') or '').strip():
            flag(item, 'curated entry without a note')
        if item.get('lhs') and item.get('rhs'):
            try:
                lhs, rhs = _sympify_curated(item['lhs']), _sympify_curated(item['rhs'])
            except Exception as exc:
                flag(item, f'does not parse: {type(exc).__name__}')
                continue
            if _recheck_curated(lhs, rhs) is None:
                flag(item, 'stated formula does not check')
    return dict(schema='derive-kb-audit-v1', counts=counts, problems=problems, numeric_only=numeric_only,
                ok=not problems)


def _recheck(lhs, rhs, signed=False):
    """'exact', 'numeric' or None (the sides differ). ``signed`` samples negative values too, numerically only."""
    import sympy as sp
    free = lhs.free_symbols | rhs.free_symbols
    try:
        difference = (lhs - rhs).doit()
        for simplify in (sp.simplify, lambda e: sp.simplify(sp.expand_trig(e)), lambda e: sp.trigsimp(sp.expand(e)),
                         lambda e: sp.simplify(sp.expand_trig(e).rewrite(sp.cos))):
            if not signed and simplify(difference) == 0:
                return 'exact'
    except Exception:
        pass
    if not free:
        try:
            return 'numeric' if abs(sp.N(lhs - rhs, 40)) < sp.Float('1e-30') else None
        except Exception:
            return None
    sums = {s for e in (lhs, rhs) for node in sp.preorder_traversal(e) if isinstance(node, sp.Sum)
            for s in node.free_symbols}
    rng = random.Random(11)
    for _ in range(24):
        sign = rng.choice((-1, 1)) if signed else 1
        point = {s: (sp.Integer(rng.randint(1, 12)) if s in sums or s.is_integer else
                     sp.Rational(sign * rng.randint(2, 29), 10)) for s in free}
        try:
            a, b = sp.N(lhs.subs(point).doit(), 30), sp.N(rhs.subs(point).doit(), 30)
        except Exception:
            return None
        if not (a.is_finite and b.is_finite) or abs(a - b) > 1e-20 * max(1, abs(a)):
            return None
    return 'numeric'


def _sympify_curated(text):
    from cpu_llm.derive_node import _sympify
    return _sympify(text)


def _recheck_curated(lhs, rhs):
    """Curated formulas may hold only for integer n >= 1 (difference of powers): check those exactly."""
    import sympy as sp
    verdict = _recheck(lhs, rhs)
    if verdict is not None:
        return verdict
    n = next((s for s in (lhs.free_symbols | rhs.free_symbols) if s.name == 'n'), None)
    if n is None:
        return None
    rng = random.Random(5)
    for value in range(1, 13):
        point = {s: sp.Integer(rng.randint(-9, 9)) for s in (lhs.free_symbols | rhs.free_symbols) if s != n}
        point[n] = sp.Integer(value)
        if sp.simplify(lhs.subs(point).doit() - rhs.subs(point).doit()) != 0:
            return None
    return 'exact_for_integer_n'
