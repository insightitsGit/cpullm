"""Finite checks and the prime predicate for the Derive node.

A residue proof covers every integer, but only for claims that depend on a finite residue pattern. Claims about
primes, and the named open problems, do not reduce that way. This module answers what can honestly be answered
about them:

- ``Show <E> is prime``: refuted by an integer where the value is not prime. A claim that holds at every value
  tried is ``incomplete``: primality of every value cannot be shown by residues.
- ``Check <claim> for <n> from <a> to <b>``: every integer in the range is checked, and the receipt says it covers
  exactly that range and is not a proof for all n. Claims: ``<E> is prime | even | odd | divisible by <m>``,
  ``<L> = <R>``, and the named checks ``Goldbach`` (every even number in the range is a sum of two primes),
  ``Collatz`` (every start value reaches 1) and ``Robin`` (Robin's inequality, which for every n > 5040 is
  equivalent to the Riemann hypothesis).

Statuses: ``checked`` (every value passed with an exact test), ``checked_approximate`` (a numerical comparison,
with its smallest margin reported), ``refuted`` (a counterexample), ``incomplete`` (a budget or step cap stopped
the work; nothing is claimed) and ``needs_clarification``.
"""
from __future__ import annotations

import math
import re
import time

MAX_RANGE = 1_000_000            # integers in one symbolic range check
MAX_NAMED_RANGE = 10_000_000     # Goldbach and Robin use a sieve; Collatz uses earlier results
COLLATZ_STEP_CAP = 100_000
PRIME_WITNESS_SEARCH = 1000
DETERMINISTIC_PRIME_BOUND = 2 ** 64   # sympy.isprime is a proof below this; above it is BPSW

_CHECK = re.compile(r'^\s*(?:please\s+)?check\s+(?P<claim>.+?)\s+for\s+(?:all\s+|every\s+)?(?P<var>[A-Za-z])'
                    r'\s+from\s+(?P<lower>[-+0-9_, ]+?)\s+to\s+(?P<upper>[-+0-9_,e^* ]+?)\s*[.!?]*\s*$', re.I)
_PRIME = re.compile(r'^\s*(?:please\s+)?(?:show|prove|verify)(?:\s+that)?\s+(?P<body>.+?)\s+is\s+(?:a\s+)?prime'
                    r'\s*[.!?]*\s*$', re.I)
_CLAIM = re.compile(r'^(?P<body>.+?)\s+is\s+(?:(?:a\s+)?(?P<prime>prime)|(?P<parity>even|odd)|'
                    r'divisible\s+by\s+(?P<modulus>.+?))$', re.I)
_NAMED = {'goldbach': 'goldbach', 'collatz': 'collatz', 'robin': 'robin'}


def matches(problem: str) -> bool:
    return bool(_CHECK.match(problem) or _PRIME.match(problem))


def _blank(problem):
    from cpu_llm.derive_node import SCHEMA
    return dict(schema=SCHEMA, problem=problem, goal=None, status=None, steps=[], concepts=[], rules_considered=0,
                states_explored=0, index_write=False, representation=None, reframing=None, coverage=None,
                assumptions=[], reframings_tried=[])


def _integer(text):
    cleaned = text.replace('_', '').replace(',', '').replace(' ', '')
    power = re.fullmatch(r'([-+]?\d+)(?:\*\*|\^)(\d+)', cleaned)
    if power:
        return int(power[1]) ** int(power[2])
    scientific = re.fullmatch(r'(\d+)e(\d+)', cleaned, re.I)
    if scientific:
        return int(scientific[1]) * 10 ** int(scientific[2])
    return int(cleaned)


def _is_prime(number):
    """(is_prime, proven). Composite answers are always proven; a prime above 2**64 is BPSW only."""
    from sympy import isprime
    if number < 2:
        return False, True
    prime = isprime(number)
    return prime, (not prime) or number < DETERMINISTIC_PRIME_BOUND


def _sieve(limit):
    flags = bytearray([1]) * (limit + 1)
    flags[0] = 0
    if limit >= 1:
        flags[1] = 0
    for p in range(2, math.isqrt(limit) + 1):
        if flags[p]:
            flags[p * p::p] = bytes(len(range(p * p, limit + 1, p)))
    return flags


def _range_coverage(var, lower, upper, step=1, what=''):
    count = len(range(lower, upper + 1, step))
    return (f'exactly the {count} integers {what}{var} = {lower} to {upper}; no other values were checked, '
            f'and this is not a proof for every {var}')


def _evaluator(expr, symbol):
    """A function int -> exact value. Integer polynomials use Horner's rule; anything else uses SymPy."""
    import sympy as sp
    try:
        poly = sp.Poly(expr, symbol)
        coefficients = [int(c) if c.is_Integer else None for c in poly.all_coeffs()]
        if None not in coefficients:
            def horner(n, coefficients=coefficients):
                total = 0
                for coefficient in coefficients:
                    total = total * n + coefficient
                return total
            return horner, True
    except Exception:
        pass
    return (lambda n: expr.subs(symbol, n)), False


def show_prime(problem, *, seconds=15.0):
    """``Show <E> is prime``: refuted by a value that is not prime, otherwise incomplete."""
    import sympy as sp
    from cpu_llm.math_node import MathInputError, parse
    receipt = _blank(problem)
    started = time.monotonic()
    match = _PRIME.match(problem)
    try:
        body = parse(match['body'])
    except (MathInputError, ValueError, TypeError, SyntaxError) as exc:
        receipt.update(status='needs_clarification', reason=str(exc))
        return receipt
    if not isinstance(body, sp.Expr):
        receipt.update(status='needs_clarification', reason='Expected an expression before "is prime".')
        return receipt
    symbols = sorted(body.free_symbols, key=lambda s: s.name)
    receipt['goal'] = dict(kind='prime', expression=str(body))
    if len(symbols) > 1:
        receipt.update(status='needs_clarification', reason='Name one integer variable in a primality claim.')
        return receipt
    if not symbols:
        if not body.is_Integer:
            receipt.update(status='needs_clarification', reason='Expected an integer.')
            return receipt
        prime, proven = _is_prime(int(body))
        if not prime:
            receipt.update(status='refuted', counterexample=dict(at={}, lhs=str(body), rhs='not prime'),
                           reason=f'{body} is not prime.')
        else:
            receipt.update(status='checked' if proven else 'checked_approximate',
                           coverage=f'the integer {body}',
                           method='deterministic Miller-Rabin' if proven else 'BPSW probable-prime test',
                           reason=f'{body} is prime.')
        receipt['seconds'] = round(time.monotonic() - started, 3)
        return receipt
    symbol = symbols[0]
    evaluate, _exact = _evaluator(body, symbol)
    tried = 0
    for value in list(range(0, PRIME_WITNESS_SEARCH)) + list(range(-1, -50, -1)):
        if time.monotonic() - started > seconds:
            break
        got = evaluate(value)
        if not getattr(got, 'is_Integer', isinstance(got, int)):
            continue
        tried += 1
        prime, _ = _is_prime(int(got))
        if not prime:
            receipt.update(status='refuted', counterexample=dict(at={symbol.name: str(value)}, lhs=str(int(got)),
                                                                 rhs='not prime'),
                           reason=f'At {symbol} = {value} the value {int(got)} is not prime'
                                  + (f' ({sp.factorint(int(got))} as prime powers).' if abs(int(got)) > 1 else '.'))
            receipt['seconds'] = round(time.monotonic() - started, 3)
            return receipt
    receipt.update(status='incomplete', stop_reason='no_residue_reduction',
                   reason=f'Every one of {tried} values tried is prime, but primality for every {symbol} cannot be '
                          f'shown by residues. Use "Check {body} is prime for {symbol} from <a> to <b>" for a '
                          'finite check.')
    receipt['seconds'] = round(time.monotonic() - started, 3)
    return receipt


def check(problem, *, seconds=15.0):
    """``Check <claim> for <n> from <a> to <b>``: every integer in the range, or a counterexample."""
    receipt = _blank(problem)
    started = time.monotonic()
    deadline = started + seconds
    match = _CHECK.match(problem)
    try:
        lower, upper = _integer(match['lower']), _integer(match['upper'])
    except ValueError:
        receipt.update(status='needs_clarification', reason='The range bounds must be integers.')
        return receipt
    var, claim = match['var'], match['claim'].strip()
    if upper < lower:
        receipt.update(status='needs_clarification', reason='The upper bound is below the lower bound.')
        return receipt
    named = _NAMED.get(re.sub(r'\b(?:the|conjecture|inequality|claim)\b', '', claim, flags=re.I).strip().casefold())
    if named:
        if upper > MAX_NAMED_RANGE:
            receipt.update(status='needs_clarification',
                           reason=f'Named checks are limited to an upper bound of {MAX_NAMED_RANGE:,}.')
            return receipt
        result = {'goldbach': _goldbach, 'collatz': _collatz, 'robin': _robin}[named](var, lower, upper, deadline)
    else:
        if upper - lower + 1 > MAX_RANGE:
            receipt.update(status='needs_clarification',
                           reason=f'Range checks are limited to {MAX_RANGE:,} integers.')
            return receipt
        result = _expression_check(claim, var, lower, upper, deadline)
    receipt.update(result)
    receipt['representation'] = 'finite_range'
    receipt['seconds'] = round(time.monotonic() - started, 3)
    return receipt


def _expression_check(claim, var, lower, upper, deadline):
    import sympy as sp
    from cpu_llm.math_node import MathInputError, parse
    try:
        equation = re.fullmatch(r'(?P<lhs>[^=]+?)\s*=\s*(?P<rhs>[^=]+)', claim)
        predicate = _CLAIM.match(claim)
        if predicate:
            body = parse(predicate['body'])
            kind = 'prime' if predicate['prime'] else (predicate['parity'].lower() if predicate['parity'] else
                                                        'divisible')
            modulus = int(parse(predicate['modulus'])) if kind == 'divisible' else None
        elif equation:
            body = parse(equation['lhs']) - parse(equation['rhs'])
            kind, modulus = 'equal', None
        else:
            return dict(status='needs_clarification',
                        reason='Write "Check <E> is prime|even|odd|divisible by <m> for <n> from <a> to <b>", '
                               '"Check <L> = <R> for ...", or a named check: Goldbach, Collatz, Robin.')
    except (MathInputError, ValueError, TypeError, SyntaxError) as exc:
        return dict(status='needs_clarification', reason=str(exc))
    if not isinstance(body, sp.Expr):
        return dict(status='needs_clarification', reason='Expected an expression.')
    others = {s for s in body.free_symbols if s.name != var}
    if others:
        return dict(status='needs_clarification',
                    reason=f'Only {var} may vary; also found {", ".join(sorted(s.name for s in others))}.')
    symbol = next(iter(body.free_symbols), sp.Symbol(var))
    evaluate, _exact = _evaluator(body, symbol)
    proven_everywhere = True
    for value in range(lower, upper + 1):
        if (value - lower) % 1024 == 0 and time.monotonic() > deadline:
            return dict(status='incomplete', stop_reason='time_budget',
                        reason=f'The time budget ran out at {var} = {value}; values {lower} to {value - 1} passed. '
                               'Nothing is claimed for the range.')
        got = evaluate(value)
        if not getattr(got, 'is_Integer', isinstance(got, int)) and kind != 'equal':
            return dict(status='refuted', counterexample=dict(at={var: str(value)}, lhs=str(got), rhs='an integer'),
                        reason=f'At {var} = {value} the value {got} is not an integer.')
        if kind == 'equal':
            ok = sp.simplify(got) == 0 if not isinstance(got, int) else got == 0
            failed, label = not ok, 'equal sides'
        elif kind == 'prime':
            prime, proven = _is_prime(int(got))
            proven_everywhere &= proven
            failed, label = not prime, 'prime'
        elif kind in ('even', 'odd'):
            failed, label = (int(got) % 2 == 0) != (kind == 'even'), kind
        else:
            failed, label = int(got) % modulus != 0, f'multiple of {modulus}'
        if failed:
            return dict(status='refuted', counterexample=dict(at={var: str(value)}, lhs=str(got), rhs=label),
                        reason=f'At {var} = {value} the claim fails.',
                        goal=dict(kind='check', claim=claim, var=var, lower=lower, upper=upper))
    return dict(status='checked' if proven_everywhere else 'checked_approximate',
                method=None if kind != 'prime' else ('deterministic Miller-Rabin' if proven_everywhere
                                                     else 'BPSW probable-prime test above 2**64'),
                coverage=_range_coverage(var, lower, upper),
                goal=dict(kind='check', claim=claim, var=var, lower=lower, upper=upper))


def _goldbach(var, lower, upper, deadline):
    goal = dict(kind='check', claim='Goldbach: every even number in the range is a sum of two primes', var=var,
                lower=lower, upper=upper)
    start = max(4, lower + (lower % 2))
    if start > upper:
        return dict(status='needs_clarification', goal=goal, reason='The range holds no even number of 4 or more.')
    primes = _sieve(upper)
    prime_list = [p for p in range(2, upper // 2 + 1) if primes[p]]
    hardest = (start, 2)
    examples = []
    for n in range(start, upper + 1, 2):
        if n % 4096 == 0 and time.monotonic() > deadline:
            return dict(status='incomplete', stop_reason='time_budget', goal=goal,
                        reason=f'The time budget ran out at {var} = {n}; even values {start} to {n - 2} passed. '
                               'Nothing is claimed for the range.')
        for p in prime_list:
            if p > n // 2:
                return dict(status='refuted', goal=goal, counterexample=dict(at={var: str(n)}, lhs=str(n),
                                                                             rhs='a sum of two primes'),
                            reason=f'{n} is not a sum of two primes.')
            if primes[n - p]:
                if p > hardest[1]:
                    hardest = (n, p)
                if len(examples) < 3 or n == upper - (upper % 2):
                    examples.append(f'{n} = {p} + {n - p}')
                break
    return dict(status='checked', goal=goal, method='sieve of Eratosthenes (exact)',
                coverage=_range_coverage(var, start, upper - (upper % 2), 2, 'even ') ,
                examples=examples[:3] + examples[-1:] if len(examples) > 3 else examples,
                note=f'The largest smallest prime needed was {hardest[1]}, at {var} = {hardest[0]}.')


def _collatz(var, lower, upper, deadline):
    goal = dict(kind='check', claim='Collatz: every start value in the range reaches 1', var=var,
                lower=lower, upper=upper)
    start = max(1, lower)
    longest = (start, 0)
    for n in range(start, upper + 1):
        if n % 4096 == 0 and time.monotonic() > deadline:
            return dict(status='incomplete', stop_reason='time_budget', goal=goal,
                        reason=f'The time budget ran out at {var} = {n}; start values {start} to {n - 1} reach 1. '
                               'Nothing is claimed for the range.')
        value, steps = n, 0
        # Below the start of a range that began at 1, every value is already known to reach 1.
        floor = n if start == 1 else 2
        while value >= floor and value != 1:
            value = value // 2 if value % 2 == 0 else 3 * value + 1
            steps += 1
            if steps > COLLATZ_STEP_CAP:
                return dict(status='incomplete', stop_reason='step_cap', goal=goal,
                            reason=f'{var} = {n} did not reach 1 (or a smaller start value) within '
                                   f'{COLLATZ_STEP_CAP:,} steps. That is not a counterexample.')
        if steps > longest[1]:
            longest = (n, steps)
    return dict(status='checked', goal=goal, method='direct iteration (exact integers)',
                coverage=_range_coverage(var, start, upper),
                note=(f'Each start value was followed until it fell below itself'
                      if start == 1 else 'Each start value was followed to 1') +
                     f'; the longest such run was {longest[1]} steps, at {var} = {longest[0]}.')


def _robin(var, lower, upper, deadline):
    """Robin (1984): the Riemann hypothesis holds if and only if sigma(n) < e**gamma * n * log(log(n)) for n > 5040."""
    goal = dict(kind='check', claim='Robin: sigma(n) < exp(gamma) * n * log(log(n))', var=var,
                lower=lower, upper=upper)
    start = max(5041, lower)
    if start > upper:
        return dict(status='needs_clarification', goal=goal,
                    reason='Robin\'s inequality is equivalent to the Riemann hypothesis only for n > 5040.')
    sigma = [0] * (upper + 1)
    for d in range(1, upper + 1):
        if d % 65536 == 0 and time.monotonic() > deadline:
            return dict(status='incomplete', stop_reason='time_budget', goal=goal,
                        reason='The time budget ran out while computing divisor sums. Nothing is claimed.')
        for multiple in range(d, upper + 1, d):
            sigma[multiple] += d
    e_gamma = math.exp(0.57721566490153286060651209)
    tightest = (start, float('inf'))
    for n in range(start, upper + 1):
        bound = e_gamma * n * math.log(math.log(n))
        margin = (bound - sigma[n]) / bound
        if margin < tightest[1]:
            tightest = (n, margin)
        if margin <= 1e-9:
            if margin < -1e-9:
                return dict(status='refuted', goal=goal,
                            counterexample=dict(at={var: str(n)}, lhs=f'sigma = {sigma[n]}',
                                                rhs=f'bound = {bound:.6f}'),
                            reason='Robin\'s inequality fails here (double precision); check at higher precision '
                                   'before believing it.')
            return dict(status='incomplete', stop_reason='precision', goal=goal,
                        reason=f'At {var} = {n} the margin is within double-precision error; nothing is claimed.')
    return dict(status='checked_approximate', goal=goal,
                method='exact divisor sums; the bound in double precision, with every margin above 1e-9',
                coverage=_range_coverage(var, start, upper),
                note=f'The tightest case was {var} = {tightest[0]} (relative margin {tightest[1]:.3e}). Robin\'s '
                     'theorem makes the inequality for every n > 5040 equivalent to the Riemann hypothesis; a '
                     'finite range is evidence, not a proof.')
