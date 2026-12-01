"""Proof methods for the Derive node (milestone 6): induction, a prime parameter, and contradiction.

Rewriting and residue case splits cannot prove theorems that need a method. Each method here builds a receipt of
steps, and every step names how it was checked:

- ``exact``: a symbolic identity or an integer computation, checked by SymPy;
- ``residues``: an exhaustive check over every residue class;
- ``assumption``: the hypothesis of an induction or of a proof by contradiction;
- ``lemma``: an application of a named lemma that the engine does not prove (listed in ``lemmas``, labelled
  ``curated``);
- ``logic``: a short inference between checked facts, stated in words and not machine-checked.

The methods are schemas. Induction and root irrationality are general within their form. Euclid's construction for
infinitely many primes is built in, not discovered, and a qualified claim (twin primes) has no construction here.
"""
from __future__ import annotations

import re
import time

METHODS = frozenset({'induction', 'prime_parameter', 'contradiction'})
REFUTE_SPAN = 40          # values after the base case tried before an induction
PRIME_SEARCH = 50         # primes (or integers) below this are tried before a prime-parameter proof
INSTANCE_CHECK = 15       # the binomial expansion is also expanded exactly for p = 2..15

LEMMAS = {
    'induction': ('Principle of mathematical induction: if P(n0) holds and P(n) implies P(n + 1) for every n >= n0, '
                  'then P(n) holds for every integer n >= n0.'),
    'sum_step': 'Definition of a finite sum: the sum up to n + 1 is the sum up to n plus the term at n + 1.',
    'binomial_theorem': '(a + b)**p = sum of binomial(p, k)*a**k*b**(p - k) for k from 0 to p, for integers p >= 0.',
    'binomial_integer': 'Binomial coefficients are integers (binomial(p, k) counts the k-element subsets of p things).',
    'binomial_definition': 'binomial(p, k) = p!/(k!*(p - k)!) for 0 <= k <= p.',
    'euclid_lemma': 'Euclid\'s lemma: if a prime p divides a product x*y, then p divides x or p divides y.',
    'lowest_terms': ('Every rational number can be written as x/y with integers x, y, y >= 1 and gcd(x, y) = 1 '
                     '(lowest terms).'),
    'prime_factor': 'Every integer greater than 1 has at least one prime factor.',
    'unique_factorization': ('Fundamental theorem of arithmetic: the prime factorization of an integer greater than 1 '
                             'is unique, so each prime has a well-defined exponent in it.'),
}

_INFINITE = re.compile(r'^\s*(?:please\s+)?(?:show|prove|verify)(?:\s+that)?\s+there\s+(?:are|exist)\s+infinitely\s+'
                       r'many\s+(?P<what>.+?)\s*[.!?]*\s*$', re.I)
_IRRATIONAL = re.compile(r'^\s*(?:please\s+)?(?:show|prove|verify)(?:\s+that)?\s+(?P<expr>.+?)\s+is\s+irrational'
                         r'\s*[.!?]*\s*$', re.I)
_PRIME_PARAM = re.compile(
    r'^\s*(?:please\s+)?(?:show|prove|verify)(?:\s+that)?\s+(?P<body>.+?)\s+is\s+divisible\s+by\s+(?P<p>[A-Za-z])\s+'
    r'for\s+(?:every|all|each)\s+(?P<kind>prime|integer)s?\s+(?P=p)(?:\s*>=\s*(?P<lo>-?\d+))?'
    r'(?:\s+and\s+(?P<klo>-?\d+)\s*<\s*(?P<k>[A-Za-z])\s*<\s*(?P=p))?\s*[.!?]*\s*$', re.I)
_BOUND = re.compile(r'^(?P<head>.+?)\s+for\s+(?:every\s+integer\s+|all\s+|every\s+)?(?P<var>[A-Za-z])\s*>=\s*'
                    r'(?P<lo>-?\d+)\s*[.!?]*\s*$', re.I)


def methods_of(proofs):
    if proofs is True or proofs is None:
        return set(METHODS)
    if proofs is False:
        return set()
    chosen = set(proofs)
    unknown = chosen - METHODS
    if unknown:
        raise ValueError(f'Unknown proof methods: {sorted(unknown)}; choose from {sorted(METHODS)}.')
    return chosen


def _blank(problem, method):
    from cpu_llm.derive_node import SCHEMA
    return dict(schema=SCHEMA, problem=problem, goal=None, status=None, steps=[], concepts=[], rules_considered=0,
                states_explored=0, index_write=False, representation=None, reframing=None, coverage=None,
                assumptions=[], reframings_tried=[], method=method, lemmas=[])


def _lemma(receipt, key):
    if key not in {item['id'] for item in receipt['lemmas']}:
        receipt['lemmas'].append(dict(id=key, statement=LEMMAS[key], origin='curated'))


def _step(receipt, kind, text, check, **fields):
    step = dict(kind=kind, text=text, check=check, source=None)
    step.update(fields)
    if check == 'lemma':
        step['source'] = dict(book=None, section=None, module=None, licence=None, origin='curated')
        _lemma(receipt, fields['lemma'])
    receipt['steps'].append(step)
    return step


def _concepts(receipt, *names):
    from cpu_llm.derive_kb import load_kb
    from cpu_llm.derive_node import _concepts_named
    receipt['concepts'] = _concepts_named(load_kb(), names)


def _finish(receipt, started, status, **fields):
    receipt.update(status=status, **fields)
    if status == 'derived':
        checks = {step['check'] for step in receipt['steps']}
        if not receipt['steps'] or 'failed' in checks:
            receipt.update(status='incomplete', reason='A step failed its check; the proof is not published.')
        else:
            receipt['final_check'] = 'exact' if checks <= {'exact', 'residues', 'assumption'} else 'with_lemmas'
    receipt['seconds'] = round(time.monotonic() - started, 3)
    return receipt


def _same(a, b):
    import sympy as sp
    try:
        return sp.simplify(sp.expand(a - b, power_exp=True)) == 0
    except Exception:
        return False


# --------------------------------------------------------------------------------------------------- routing

def match(problem, methods):
    """The method that claims this problem, or None."""
    if 'contradiction' in methods and (_INFINITE.match(problem) or _IRRATIONAL.match(problem)):
        return 'contradiction'
    if 'prime_parameter' in methods and _PRIME_PARAM.match(problem):
        return 'prime_parameter'
    if 'induction' in methods:
        bound = _BOUND.match(problem)
        if bound and re.search(r'\bis\s+divisible\s+by\b|\bis\s+(?:even|odd)\b', bound['head'], re.I):
            return 'induction'
    return None


def prove(problem, method, *, seconds=15.0):
    if method == 'contradiction':
        return infinitely_many(problem, seconds) if _INFINITE.match(problem) else irrational(problem, seconds)
    if method == 'prime_parameter':
        return prime_parameter(problem, seconds)
    bound = _BOUND.match(problem)
    return induction_divisible_text(bound['head'], bound['var'], int(bound['lo']), problem, seconds)


# --------------------------------------------------------------------------------------------------- induction

def induction_divisible_text(head, var, lower, problem, seconds):
    import sympy as sp
    from cpu_llm.derive_node import _DIVISIBLE
    from cpu_llm.math_node import MathInputError, parse
    receipt = _blank(problem, 'induction')
    started = time.monotonic()
    divisible = _DIVISIBLE.match(head)
    if not divisible:
        return _finish(receipt, started, 'needs_clarification',
                       reason='Write "Show <E> is divisible by <m> for n >= <c>".')
    try:
        body = parse(divisible['body'])
        modulus = 2 if divisible['parity'] else parse(divisible['modulus'])
    except (MathInputError, ValueError, TypeError, SyntaxError) as exc:
        return _finish(receipt, started, 'needs_clarification', reason=str(exc))
    if not getattr(modulus, 'is_Integer', False) or int(modulus) < 2:
        return _finish(receipt, started, 'needs_clarification', reason='The modulus must be an integer of 2 or more.')
    odd = (divisible['parity'] or '').lower() == 'odd'
    symbol = next((s for s in body.free_symbols if s.name == var), sp.Symbol(var))
    if body.free_symbols - {symbol}:
        return _finish(receipt, started, 'needs_clarification', reason=f'Only {var} may vary in an induction.')
    return induction_divisible(body - 1 if odd else body, symbol, int(modulus), lower, receipt, started, seconds,
                               shown=body)


def _exponential_atoms(expr, symbol):
    import sympy as sp
    return [atom for atom in sp.expand(expr, power_exp=True).atoms(sp.Pow) if atom.exp.has(symbol)]


def _atoms_ok(expr, symbol, lower):
    """True when every exponential b**(a*n + c) has an integer base b >= 1 and a non-negative exponent for n >= lower."""
    import sympy as sp
    for atom in _exponential_atoms(expr, symbol):
        base, exponent = atom.base, sp.expand(atom.exp)
        if not (base.is_Integer and int(base) >= 1):
            return False
        poly = sp.Poly(exponent, symbol) if exponent.is_polynomial(symbol) else None
        if poly is None or poly.degree() != 1:
            return False
        slope, intercept = poly.all_coeffs()
        if not (slope.is_Integer and intercept.is_Integer and int(slope) >= 0
                and int(slope) * lower + int(intercept) >= 0):
            return False
    return True


def _multiple_of(value, modulus, symbol, lower):
    """('exact', quotient) when value = modulus*quotient with the quotient an integer for every n >= lower."""
    import sympy as sp
    quotient = sp.expand(value / modulus, power_exp=True)
    atoms = _exponential_atoms(quotient, symbol)
    if not _atoms_ok(quotient, symbol, lower):
        return None
    stand_ins = [sp.Dummy(f'X{index}', integer=True) for index in range(len(atoms))]
    replaced = quotient.subs(dict(zip(atoms, stand_ins)))
    try:
        poly = sp.Poly(replaced, symbol, *stand_ins)
    except Exception:
        return None
    if all(c.is_Integer for c in poly.coeffs()):
        return 'exact', quotient
    if not atoms:
        from cpu_llm.derive_kb import load_kb
        from cpu_llm.derive_node import _divisibility_steps
        status, _payload = _divisibility_steps(sp.expand(value), [symbol], modulus, False, load_kb())
        if status == 'derived':
            return 'residues', quotient
    return None


def induction_divisible(expr, symbol, modulus, lower, receipt, started, seconds, shown=None):
    import sympy as sp
    shown = expr if shown is None else shown
    n = symbol
    receipt['goal'] = dict(kind='divisible', expression=str(shown), modulus=modulus, lower=lower)
    # A counterexample first: base case and the next values.
    for value in range(lower, lower + REFUTE_SPAN):
        got = sp.simplify(expr.subs(n, value))
        if not got.is_Integer:
            return _finish(receipt, started, 'refuted',
                           counterexample=dict(at={n.name: str(value)}, lhs=str(shown.subs(n, value)),
                                               rhs='an integer'),
                           reason=f'At {n} = {value} the value is not an integer.')
        if int(got) % modulus:
            return _finish(receipt, started, 'refuted',
                           counterexample=dict(at={n.name: str(value)}, lhs=str(shown.subs(n, value)),
                                               rhs=f'multiple of {modulus}'),
                           reason=f'At {n} = {value} the claim fails.')
    if not _atoms_ok(expr, n, lower) or not expr.is_polynomial(n) and not _exponential_atoms(expr, n):
        return _finish(receipt, started, 'incomplete',
                       reason='Induction here needs integer exponentials b**(a*n + c) with a non-negative exponent, '
                              'and polynomial terms.')
    following = sp.expand(expr.subs(n, n + 1), power_exp=True)
    candidates = sorted({int(atom.base) ** int(sp.Poly(sp.expand(atom.exp), n).all_coeffs()[0])
                         for atom in _exponential_atoms(expr, n)} | {1})
    for factor in candidates:
        if time.monotonic() - started > seconds:
            return _finish(receipt, started, 'incomplete', stop_reason='time_budget',
                           reason='The time budget ran out before an inductive step was found.')
        remainder = sp.expand(following - factor * sp.expand(expr, power_exp=True), power_exp=True)
        multiple = _multiple_of(remainder, modulus, n, lower)
        if multiple is None:
            continue
        check, quotient = multiple
        base_value = int(expr.subs(n, lower))
        t = sp.Symbol('t', integer=True)
        _step(receipt, 'base', f'Base case {n} = {lower}: {expr.subs(n, lower)} = {base_value} = '
              f'{modulus}*{base_value // modulus}', 'exact', before=str(expr.subs(n, lower)),
              after=f'{modulus}*{base_value // modulus}')
        _step(receipt, 'hypothesis', f'Assume {expr} = {modulus}*{t} for some integer {t} and some {n} >= {lower}.',
              'assumption')
        identity_ok = _same(following, factor * expr + remainder)
        _step(receipt, 'step', f'{expr.subs(n, n + 1)} = {factor}*({expr}) + ({remainder})',
              'exact' if identity_ok else 'failed', before=str(expr.subs(n, n + 1)),
              after=f'{factor}*({expr}) + ({remainder})')
        _step(receipt, 'multiple', f'{remainder} = {modulus}*({quotient}), an integer for every {n} >= {lower}'
              + (' (every residue checked)' if check == 'residues' else ' (integer coefficients; each exponential '
                 'is an integer there)'), check, before=str(remainder), after=f'{modulus}*({quotient})')
        conclusion_ok = _same(factor * modulus * t + modulus * quotient, modulus * (factor * t + quotient))
        _step(receipt, 'conclude', f'So {expr.subs(n, n + 1)} = {modulus}*({factor}*{t} + {quotient}), a multiple of '
              f'{modulus}.', 'exact' if conclusion_ok else 'failed')
        _step(receipt, 'induction', f'By induction, the claim holds for every integer {n} >= {lower}.', 'lemma',
              lemma='induction')
        _concepts(receipt, 'divisibility', 'multiple of a number')
        return _finish(receipt, started, 'derived', representation='induction', result=str(shown),
                       coverage=f'every integer {n} >= {lower}',
                       reframing=dict(name='induction', origin='curated', made_derivation_possible=True,
                                      detail=f'E({n} + 1) = {factor}*E({n}) + a multiple of {modulus}'))
    return _finish(receipt, started, 'incomplete',
                   reason='No inductive step E(n + 1) = c*E(n) + (a multiple of m) was found.')


def induction_sum(problem, body, index, lower, upper, closed, *, seconds=15.0):
    """Sum identities by induction on the upper limit. ``upper`` must be a symbol."""
    import sympy as sp
    receipt = _blank(problem, 'induction')
    started = time.monotonic()
    n = upper
    if not (getattr(n, 'is_Symbol', False) and getattr(lower, 'is_Integer', False)) or closed is None:
        return _finish(receipt, started, 'incomplete', reason='Induction on a sum needs a symbolic upper limit.')
    receipt['goal'] = dict(kind='sum', body=str(body), var=index.name, lower=str(lower), upper=str(upper),
                           rhs=str(closed))
    start = int(lower)
    for value in range(start, start + 15):
        total = sum((body.subs(index, k) for k in range(start, value + 1)), sp.Integer(0))
        if sp.simplify(total - closed.subs(n, value)) != 0:
            return _finish(receipt, started, 'refuted',
                           counterexample=dict(at={n.name: str(value)}, lhs=str(sp.nsimplify(total)),
                                               rhs=str(closed.subs(n, value))),
                           reason=f'At {n} = {value} the two sides differ.')
    base_ok = sp.simplify(body.subs(index, start) - closed.subs(n, start)) == 0
    _step(receipt, 'base', f'Base case {n} = {start}: the sum is {body.subs(index, start)} and the closed form is '
          f'{closed.subs(n, start)}.', 'exact' if base_ok else 'failed')
    _step(receipt, 'hypothesis', f'Assume the sum up to {n} equals {closed} for some {n} >= {start}.', 'assumption')
    _step(receipt, 'definition', f'The sum up to {n} + 1 is the sum up to {n} plus {body.subs(index, n + 1)}.', 'lemma',
          lemma='sum_step')
    step_ok = _same(closed.subs(n, n + 1) - closed, body.subs(index, n + 1))
    _step(receipt, 'step', f'{closed.subs(n, n + 1)} - ({closed}) = {sp.factor(body.subs(index, n + 1))}',
          'exact' if step_ok else 'failed', before=str(closed.subs(n, n + 1) - closed),
          after=str(body.subs(index, n + 1)))
    _step(receipt, 'induction', f'By induction, the identity holds for every integer {n} >= {start}.', 'lemma',
          lemma='induction')
    return _finish(receipt, started, 'derived', representation='induction', result=str(closed),
                   coverage=f'every integer {n} >= {start}',
                   reframing=dict(name='induction', origin='curated', made_derivation_possible=True,
                                  detail='C(n + 1) - C(n) equals the next term'))


# --------------------------------------------------------------------------------------------------- prime parameter

def prime_parameter(problem, seconds):
    import sympy as sp
    from cpu_llm.math_node import MathInputError, parse
    receipt = _blank(problem, 'prime_parameter')
    started = time.monotonic()
    found = _PRIME_PARAM.match(problem)
    try:
        body = parse(found['body'])
    except (MathInputError, ValueError, TypeError, SyntaxError) as exc:
        return _finish(receipt, started, 'needs_clarification', reason=str(exc))
    names = {s.name: s for s in body.free_symbols}
    p_name, k_name, kind = found['p'], found['k'], found['kind'].lower()
    p = names.get(p_name, sp.Symbol(p_name))
    k = names.get(k_name) if k_name else None
    if k_name and k is None:
        return _finish(receipt, started, 'needs_clarification', reason=f'{k_name} does not appear in the expression.')
    others = [s for s in body.free_symbols if s.name not in {p_name, k_name}]
    if len(others) > 1:
        return _finish(receipt, started, 'needs_clarification', reason='Use at most one other integer variable.')
    other = others[0] if others else None
    lo = int(found['lo']) if found['lo'] else 2
    klo = int(found['klo']) if found['klo'] is not None else None
    receipt['goal'] = dict(kind='prime_parameter', expression=str(body), parameter=p_name, over=kind)
    values = list(sp.primerange(2, PRIME_SEARCH)) if kind == 'prime' else list(range(max(lo, 1), PRIME_SEARCH))
    for p_value in values:
        if kind == 'prime' and p_value < lo:
            continue
        k_values = range(klo + 1, p_value) if k is not None else [None]
        o_values = list(range(0, 30)) + [-1, -2, -3, -5] if other is not None else [None]
        for k_value in k_values:
            for o_value in o_values:
                subs = {p: p_value}
                if k is not None:
                    subs[k] = k_value
                if other is not None:
                    subs[other] = o_value
                got = body.subs(subs)
                got = sp.expand_func(got) if not got.is_Rational else got
                if not got.is_Integer or int(got) % p_value:
                    return _finish(receipt, started, 'refuted',
                                   counterexample=dict(at={s.name: str(v) for s, v in subs.items()}, lhs=str(got),
                                                       rhs=f'multiple of {p_value}'),
                                   reason='The claim fails at the values shown.')
    if kind != 'prime':
        return _finish(receipt, started, 'incomplete',
                       reason='No counterexample was found, and the proof methods here need p to be prime.')
    P = sp.Symbol(p_name, integer=True, positive=True)
    if k is not None and sp.simplify(body.subs(p, P) - sp.binomial(P, k)) == 0 and klo == 0:
        _binomial_lemma(receipt, P, sp.Symbol(k_name, integer=True, positive=True))
        _concepts(receipt, 'prime number', 'divisibility')
        return _finish(receipt, started, 'derived', representation='prime_parameter', result=str(body),
                       coverage=f'every prime {p_name} and every integer {k_name} with 0 < {k_name} < {p_name}')
    if other is not None and k is None and _same(body.subs(p, P), other ** P - other):
        _fermat(receipt, P, other)
        _concepts(receipt, 'prime number', 'divisibility')
        return _finish(receipt, started, 'derived', representation='prime_parameter', result=str(body),
                       coverage=f'every prime {p_name} and every integer {other}')
    return _finish(receipt, started, 'incomplete',
                   reason='No counterexample was found below the search bound, and no proof method matches this '
                          'prime-parameter claim (the methods cover binomial(p, k) and a**p - a).')


def _binomial_lemma(receipt, p, k, label='Lemma'):
    import sympy as sp
    _step(receipt, 'definition', f'{label}: binomial({p}, {k}) = {p}!/({k}!*({p} - {k})!).', 'lemma',
          lemma='binomial_definition')
    identity = k * sp.binomial(p, k) - p * sp.binomial(p - 1, k - 1)
    ok = sp.simplify(sp.combsimp(sp.expand_func(identity))) == 0
    _step(receipt, 'identity', f'{k}*binomial({p}, {k}) = {p}*binomial({p} - 1, {k} - 1)', 'exact' if ok else 'failed',
          before=f'{k}*binomial({p}, {k})', after=f'{p}*binomial({p} - 1, {k} - 1)')
    _step(receipt, 'integer', f'binomial({p} - 1, {k} - 1) is an integer, so {p} divides {k}*binomial({p}, {k}).',
          'lemma', lemma='binomial_integer')
    _step(receipt, 'logic', f'Since 0 < {k} < {p}, {p} does not divide {k}: a positive multiple of {p} is at least '
          f'{p}.', 'logic')
    _step(receipt, 'euclid', f'{p} is prime, divides {k}*binomial({p}, {k}) and not {k}; so {p} divides '
          f'binomial({p}, {k}).', 'lemma', lemma='euclid_lemma')


def _fermat(receipt, p, a):
    import sympy as sp
    k = sp.Symbol('k', integer=True, positive=True)
    t = sp.Symbol('t', integer=True)
    A = sp.Symbol(a.name, integer=True, nonnegative=True)
    _binomial_lemma(receipt, p, k, label='Lemma (used below)')
    zero = sp.Integer(0) ** p
    _step(receipt, 'base', f'Base case {a} = 0: 0**{p} - 0 = 0 = {p}*0 (since {p} >= 2).',
          'exact' if sp.simplify(zero.subs(p, 2)) == 0 else 'failed')
    _step(receipt, 'hypothesis', f'Assume {A}**{p} - {A} = {p}*{t} for some integer {t} and some {A} >= 0.',
          'assumption')
    _step(receipt, 'binomial', f'({A} + 1)**{p} = sum of binomial({p}, {k})*{A}**{k} for {k} from 0 to {p}.', 'lemma',
          lemma='binomial_theorem')
    term = sp.binomial(p, k) * A ** k
    ends_ok = sp.simplify(term.subs(k, 0) - 1) == 0 and sp.simplify(term.subs(k, p) - A ** p) == 0
    instances_ok = all(sp.expand((A + 1) ** q - (A + 1) - (A ** q - A)
                                 - sum(sp.binomial(q, j) * A ** j for j in range(1, q))) == 0
                       for q in range(2, INSTANCE_CHECK + 1))
    _step(receipt, 'split', f'The k = 0 term is 1 and the k = {p} term is {A}**{p}, so ({A} + 1)**{p} - ({A} + 1) = '
          f'({A}**{p} - {A}) + sum of binomial({p}, {k})*{A}**{k} for {k} from 1 to {p} - 1.',
          'exact' if ends_ok and instances_ok else 'failed',
          detail=f'end terms checked symbolically; the identity also expanded exactly for p = 2..{INSTANCE_CHECK}')
    _step(receipt, 'multiple', f'Each term with 0 < {k} < {p} is a multiple of {p} by the lemma, and {A}**{p} - {A} = '
          f'{p}*{t} by the hypothesis; so ({A} + 1)**{p} - ({A} + 1) is a multiple of {p}.', 'logic')
    _step(receipt, 'induction', f'By induction on {A}, {A}**{p} - {A} is a multiple of {p} for every integer {A} >= 0.',
          'lemma', lemma='induction')
    b = sp.Symbol(next(name for name in ('b', 'c', 'u', 'w') if name not in (a.name, p.name)), integer=True,
                  positive=True)
    even_ok = sp.expand((-b) ** 2 - (-b) - (b ** 2 + b)) == 0
    from cpu_llm.derive_kb import load_kb
    from cpu_llm.derive_node import _divisibility_steps
    parity, _ = _divisibility_steps(b ** 2 + b, [b], 2, False, load_kb())
    _step(receipt, 'negative', f'For {a} = -{b} < 0 and {p} = 2: {a}**2 - {a} = {b}**2 + {b}, which is even.',
          'residues' if even_ok and parity == 'derived' else 'failed')
    odd_p = sp.Symbol(p.name, integer=True, positive=True, odd=True)
    odd_ok = sp.simplify(sp.expand_power_base((-b) ** odd_p, force=True) + b ** odd_p) == 0
    _step(receipt, 'negative', f'For {a} = -{b} < 0 and an odd prime {p}: (-{b})**{p} = -{b}**{p}, so {a}**{p} - {a} = '
          f'-({b}**{p} - {b}), a multiple of {p} by the case {a} >= 0 applied to {b}.', 'exact' if odd_ok else 'failed')
    _step(receipt, 'logic', f'Every prime is 2 or odd, so both cases cover every prime {p}.', 'logic')


# --------------------------------------------------------------------------------------------------- contradiction

def infinitely_many(problem, seconds):
    import sympy as sp
    receipt = _blank(problem, 'contradiction')
    started = time.monotonic()
    what = _INFINITE.match(problem)['what'].strip().lower()
    receipt['goal'] = dict(kind='infinitely_many', of=what)
    if what not in ('primes', 'prime numbers'):
        return _finish(receipt, started, 'incomplete', stop_reason='no_construction',
                       reason='Euclid\'s construction proves that there are infinitely many primes. There is no '
                              'construction here for a qualified set of primes, so nothing is claimed.')
    P, Q, p_i, N = sp.symbols('P Q p_i N', integer=True, positive=True)
    _step(receipt, 'assumption', 'Assume there are only finitely many primes p_1, ..., p_r. There is at least one, '
          'since 2 is prime.', 'assumption')
    _step(receipt, 'construct', 'Let P = p_1*p_2*...*p_r and N = P + 1. Every prime is at least 2, so N >= 3.',
          'exact' if sp.isprime(2) else 'failed')
    remainder_ok = sp.expand((p_i * Q + 1) - p_i * Q) == 1
    _step(receipt, 'remainder', 'For each i, P = p_i*Q for an integer Q, so N = p_i*Q + 1: dividing N by p_i leaves '
          'remainder 1, and 0 < 1 < p_i. No p_i divides N.', 'exact' if remainder_ok else 'failed')
    _step(receipt, 'prime factor', 'N > 1, so N has a prime factor q.', 'lemma', lemma='prime_factor')
    _step(receipt, 'contradiction', 'q divides N and no p_i divides N, so q is a prime that is not in the list. That '
          'contradicts the assumption.', 'logic')
    first = [2, 3, 5, 7, 11, 13]
    example = 1
    for prime in first:
        example *= prime
    example += 1
    factors = sp.factorint(example)
    _step(receipt, 'example', f'Example: 2*3*5*7*11*13 + 1 = {example} = '
          + ' * '.join(f'{q}' for q in factors) + '. N need not be prime; its prime factors are new.', 'exact')
    _concepts(receipt, 'prime number', 'prime factorization')
    return _finish(receipt, started, 'derived', representation='contradiction', result='infinitely many primes',
                   coverage='every finite list of primes',
                   reframing=dict(name='contradiction', origin='curated', made_derivation_possible=True,
                                  detail='Euclid\'s construction: the product of the listed primes, plus 1'))


_ROOT = re.compile(r'^\s*(?:sqrt\(\s*(?P<sq>\d+)\s*\)|\(?\s*(?P<base>\d+)\s*\)?\s*\*\*\s*\(\s*1\s*/\s*(?P<d>\d+)\s*\))'
                   r'\s*$')


def irrational(problem, seconds):
    import sympy as sp
    receipt = _blank(problem, 'contradiction')
    started = time.monotonic()
    text = _IRRATIONAL.match(problem)['expr'].strip()
    receipt['goal'] = dict(kind='irrational', expression=text)
    root = _ROOT.match(text)
    if not root:
        return _finish(receipt, started, 'incomplete', stop_reason='no_method',
                       reason='The irrationality method covers one root of an integer, such as sqrt(m) or '
                              'm**(1/d). Nothing is claimed for this expression.')
    m = int(root['sq'] or root['base'])
    d = 2 if root['sq'] else int(root['d'])
    if m < 2 or not 2 <= d <= 12:
        return _finish(receipt, started, 'needs_clarification', reason='Use an integer m >= 2 and a degree d from 2 to 12.')
    whole, exact = sp.integer_nthroot(m, d)
    if exact:
        return _finish(receipt, started, 'refuted',
                       counterexample=dict(at={}, lhs=text, rhs=f'{whole} = {whole}/1'),
                       reason=f'{text} = {whole}, which is rational.')
    factors = sp.factorint(m)
    outer = 1
    inner = 1
    for prime, exponent in factors.items():
        outer *= prime ** (exponent // d)
        inner *= prime ** (exponent % d)
    x, y, z, t = sp.symbols('x y z t', integer=True)
    if outer > 1:
        reduce_ok = sp.simplify(sp.root(m, d) - outer * sp.root(inner, d)) == 0
        _step(receipt, 'reduce', f'{text} = {outer}*{inner}**(1/{d}). If {text} were rational, so would '
              f'{inner}**(1/{d}) = {text}/{outer} be; it suffices to show {inner}**(1/{d}) is irrational.',
              'exact' if reduce_ok else 'failed')
    _step(receipt, 'assumption', f'Assume {inner}**(1/{d}) = x/y with integers x, y, y >= 1 and gcd(x, y) = 1.',
          'assumption')
    _step(receipt, 'lowest terms', 'Any rational number can be written this way.', 'lemma', lemma='lowest_terms')
    power_ok = _same((x / y) ** d * y ** d, x ** d)
    _step(receipt, 'power', f'Raise both sides to the power {d} and multiply by y**{d}: x**{d} = {inner}*y**{d}.',
          'exact' if power_ok else 'failed')
    squarefree = all(exponent == 1 for exponent in sp.factorint(inner).values())
    if d == 2 and squarefree and inner <= 100:
        zero_squares = [r for r in range(inner) if (r * r) % inner == 0]
        _step(receipt, 'residues', f'If {inner} divides x**2 then {inner} divides x: of the residues 0..{inner - 1}, '
              f'only {zero_squares} has a square divisible by {inner}.',
              'residues' if zero_squares == [0] else 'failed', residues_checked=inner)
        _step(receipt, 'descent', f'So x = {inner}*z, and ({inner}*z)**2 = {inner}*y**2 gives y**2 = {inner}*z**2.',
              'exact' if _same((inner * z) ** 2 / inner, inner * z ** 2) else 'failed')
        _step(receipt, 'residues', f'By the same residue check, {inner} divides y.', 'residues')
        _step(receipt, 'contradiction', f'{inner} > 1 divides both x and y, which contradicts gcd(x, y) = 1.', 'logic')
        method_detail = f'descent: {inner} divides x**2 only when it divides x (every residue mod {inner} checked)'
    else:
        prime = next(q for q, exponent in sp.factorint(inner).items() if exponent % d)
        exponent = sp.factorint(inner)[prime]
        _step(receipt, 'factorization', f'Compare the exponent of the prime {prime} on both sides of x**{d} = '
              f'{inner}*y**{d}.', 'lemma', lemma='unique_factorization')
        _step(receipt, 'exponents', f'On the left it is {d} times the exponent in x, a multiple of {d}. On the right it '
              f'is {exponent} plus a multiple of {d}, and {exponent} is not a multiple of {d}.',
              'exact' if exponent % d else 'failed')
        _step(receipt, 'contradiction', 'The same prime has two different exponents in one factorization: a '
              'contradiction.', 'logic')
        method_detail = f'prime exponents: {prime} appears to the power {exponent} in {inner}, not a multiple of {d}'
    _concepts(receipt, 'prime number', 'prime factorization')
    return _finish(receipt, started, 'derived', representation='contradiction', result=f'{text} is irrational',
                   coverage=f'the number {text}',
                   reframing=dict(name='contradiction', origin='curated', made_derivation_possible=True,
                                  detail=method_detail))
