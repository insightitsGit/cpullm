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
)


def load_kb(path=KB_PATH):
    kb = json.loads(Path(path).read_text(encoding='utf-8'))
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
