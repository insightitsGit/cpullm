"""Math probes: bounded, exact computations that test proposals before Derive tries to prove them.

Two checks, both CPU-only and deterministic:

- ``probe(spec)`` runs one allow-listed computation over an integer range (``PROBES``): primality, Collatz
  trajectories, Goldbach pairs, Erdos-Straus solutions, a prime between consecutive squares, and the primes left
  outside a list of residue classes. A result that holds on the whole range is evidence for that range only,
  never a proof. A counterexample is reported only when the search for that integer was exhaustive.
- ``screen(statement)`` evaluates a Derive-grammar statement (``Show A = B``, divisibility, parity) at small
  positive integer points in exact arithmetic. A failing point is a counterexample, so the statement is false as
  written and Derive is not asked to prove it. Passing the screen proves nothing.

Probes take no code from the caller: a spec names a probe and integer bounds, all clamped (``MAX_SPAN``,
``MAX_POINTS``, ``MAX_INPUT``, a deadline).
"""
from __future__ import annotations

import time
from fractions import Fraction
from math import gcd
from typing import Any

SCHEMA = 'math-probe-v1'
MAX_SPAN = 10_000_000          # to - from
MAX_POINTS = 200_000           # integers actually tested
MAX_INPUT = 10 ** 12           # largest integer a probe accepts
MAX_CLASSES = 400
DEFAULT_SECONDS = 8.0
COLLATZ_STEPS = 100_000
SCREEN_POINTS = 64


def _is_prime(n: int) -> bool:
    from cpu_llm.math_node import primality
    return primality(n)[0]


def _collatz(n: int):
    steps, value, peak = 0, n, n
    while value != 1:
        if steps >= COLLATZ_STEPS:
            return None, dict(steps=steps, peak=peak)        # not settled within the step bound
        value = value // 2 if value % 2 == 0 else 3 * value + 1
        peak = max(peak, value)
        steps += 1
    return True, dict(steps=steps, peak=peak)


def _goldbach(n: int):
    if n < 4 or n % 2:
        return 'skip', None
    for p in range(2, n // 2 + 1):
        if _is_prime(p) and _is_prime(n - p):
            return True, dict(p=p, q=n - p)
    return False, None                                         # exhaustive: no pair exists


def _divisors_of_square(b: int):
    from sympy import factorint
    divisors = [1]
    for p, e in factorint(b).items():
        divisors = [d * p ** i for d in divisors for i in range(2 * e + 1)]
    return divisors


def _erdos_straus(n: int, deadline: float):
    """(True, x, y, z) or (False, None) after every x was tried, or (None, ...) when the deadline stopped it.

    a/b = 1/y + 1/z has a solution iff some divisor d of b**2 has d = -b (mod a), with y = (b + d)/a. With
    x <= y <= z, x runs from n//4 + 1 to 3n/4, so the search is exhaustive when it finishes.
    """
    if n < 2:
        return 'skip', None
    for x in range(n // 4 + 1, 3 * n // 4 + 2):
        if time.monotonic() > deadline:
            return None, dict(stopped_at_x=x)
        a, b = 4 * x - n, n * x
        if a <= 0:
            continue
        g = gcd(a, b)
        a, b = a // g, b // g
        for d in _divisors_of_square(b):
            if (b + d) % a == 0:
                y = (b + d) // a
                rest = Fraction(a, b) - Fraction(1, y)
                if rest > 0 and rest.numerator == 1:
                    z = rest.denominator
                    if Fraction(1, x) + Fraction(1, y) + Fraction(1, z) == Fraction(4, n):
                        return True, dict(x=x, y=y, z=z)
    return False, None


def _prime_between_squares(n: int):
    if n < 1:
        return 'skip', None
    for m in range(n * n + 1, (n + 1) ** 2):
        if _is_prime(m):
            return True, dict(prime=m)
    return False, None


ES_FORMS = {
    'emk': 'n = 4*a*m*k - 4*a - m with a, m, k >= 1 and m*k > 1 (the form "emk")',
    'uvwj': 'n = (4*u*v*w - 1)*j - 4*v**2*w with u, v, w, j >= 1 and u*j > v',
}
FORM_BOUND = 400


def _form_emk(n: int, deadline: float):
    """(e, m, k) with n = 4emk - 4e - m: n + 4e = m(4ek - 1), so 4ek - 1 is a divisor of n + 4e."""
    from sympy import divisors
    for e in range(1, FORM_BOUND + 1):
        if time.monotonic() > deadline:
            return None
        for a in divisors(n + 4 * e):
            if a % (4 * e) == 4 * e - 1:
                k, m = (a + 1) // (4 * e), (n + 4 * e) // a
                if m * k > 1:
                    return dict(e=e, m=m, k=k)
    return False


def _form_uvwj(n: int, deadline: float):
    """(u, v, w, j) with n = (4uvw - 1)j - 4v**2 w, searched with u, v*w below FORM_BOUND."""
    for v in range(1, FORM_BOUND):
        if time.monotonic() > deadline:
            return None
        for w in range(1, FORM_BOUND // v + 1):
            c = 4 * v * v * w
            for u in range(1, FORM_BOUND):
                a = 4 * u * v * w - 1
                if a > n + c:
                    break
                if (n + c) % a == 0 and u * ((n + c) // a) > v:
                    return dict(u=u, v=v, w=w, j=(n + c) // a)
    return False


MAX_POWER = 20


def _collatz_descent(cleaned: dict, deadline: float) -> dict:
    """For each class n = r (mod 2**power), the parity steps that every n in the class shares.

    While fewer than ``power`` halvings have been taken, the parity of the current value is the same for every n in
    the class, so after j halvings and a odd steps every n in it has T(n) = (3**a * n + c) / 2**j. When
    3**a < 2**j, T(n) < n for every n > c / (2**j - 3**a) in the class: the class descends.
    """
    power = cleaned['power']
    modulus = 2 ** power
    show = set(cleaned.get('show') or [])
    remaining, shown, threshold = [], [], 0
    descending = depth_total = 0
    for r in range(modulus):
        if r % 4096 == 0 and time.monotonic() > deadline:
            return dict(status='computed_partial', stop_reason='deadline', classes_done=r)
        a = c = j = 0
        steps = []
        found = None
        while j < power:
            value = (3 ** a * r + c) >> j            # exact: 2**j divides 3**a * r + c
            if value % 2:
                c, a = 3 * c + 2 ** j, a + 1
                steps.append('odd')
            else:
                j += 1
                steps.append('even')
                if 3 ** a < 2 ** j:
                    found = (a, c, j)
                    break
        if found:
            descending += 1
            a, c, j = found
            n0 = c // (2 ** j - 3 ** a)
            threshold = max(threshold, n0)
            depth_total += len(steps)
            if r in show:
                shown.append(dict(residue=r, modulus=modulus, odd_steps=a, halvings=j, c=c, above=n0,
                                  steps=steps, form=f'(3**{a}*n + {c})/2**{j}'))
        else:
            remaining.append(r)
            if r in show:
                shown.append(dict(residue=r, modulus=modulus, descends=False, steps=steps))
    return dict(status='computed', stop_reason='complete', power=power, classes=modulus, descending=descending,
                remaining=len(remaining), remaining_fraction=len(remaining) / modulus,
                remaining_sample=remaining[:20], largest_threshold=threshold, shown=shown)


PROBES = {
    'prime': 'n is prime',
    'collatz_descent': 'for each class n = r (mod 2**power), power <= 20, whether the shared parity steps bring '
                       'every n above a threshold below itself; show: residues whose steps to return',
    'collatz': 'the Collatz trajectory of n reaches 1 (within 100000 steps)',
    'goldbach': 'the even number n >= 4 is a sum of two primes',
    'erdos_straus': '4/n = 1/x + 1/y + 1/z has a solution in positive integers',
    'prime_between_squares': 'a prime lies strictly between n**2 and (n + 1)**2',
    'outside_classes': 'n is a prime outside every listed residue class (classes: [[modulus, residue], ...]); '
                       'report_moduli: up to 20 moduli whose most common residues among those primes are counted',
    'outside_es_forms': 'n is a prime with no representation by the listed forms (forms: names from ES_FORMS); '
                        'the search per form is bounded, so "outside" means "not found within the bound"',
}


def _int(value, default=None):
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().lstrip('-').isdigit():
        return int(value.strip())
    return default


def clean_spec(spec: Any) -> dict | str:
    """A clamped probe spec, or the reason it was rejected."""
    if not isinstance(spec, dict) or spec.get('name') not in PROBES:
        return f'unknown probe; use one of {sorted(PROBES)}'
    if spec['name'] == 'collatz_descent':
        power = _int(spec.get('power'))
        if power is None or not 1 <= power <= MAX_POWER:
            return f'collatz_descent needs 1 <= power <= {MAX_POWER}'
        show = [_int(r) for r in spec.get('show') or []]
        return dict(name='collatz_descent', power=power, start=0, stop=2 ** power - 1, modulus=2 ** power,
                    residues=None, primes_only=False,
                    show=sorted({r % 2 ** power for r in show if r is not None})[:20])
    low, high = _int(spec.get('from'), 1), _int(spec.get('to'))
    if high is None or low is None or low < 0 or high < low:
        return 'a probe needs integer bounds 0 <= from <= to'
    if high > MAX_INPUT or high - low > MAX_SPAN:
        return f'probe bounds are limited to to <= {MAX_INPUT} and to - from <= {MAX_SPAN}'
    modulus = _int(spec.get('modulus'))
    residues = spec.get('residues')
    if modulus is not None:
        if not 2 <= modulus <= 1_000_000 or not isinstance(residues, list) or not residues:
            return 'a residue filter needs 2 <= modulus <= 1000000 and a list of residues'
        residues = sorted({_int(r) % modulus for r in residues if _int(r) is not None})[:MAX_CLASSES]
    else:
        residues = None
    out = dict(name=spec['name'], start=low, stop=high, modulus=modulus, residues=residues,
               primes_only=bool(spec.get('primes_only')) or spec['name'] in ('outside_classes', 'outside_es_forms'))
    if spec['name'] == 'outside_es_forms':
        forms = [f for f in spec.get('forms') or [] if f in ES_FORMS]
        if not forms:
            return f'outside_es_forms needs forms from {sorted(ES_FORMS)}'
        out.update(forms=sorted(set(forms)), primes_only=True)
    if spec['name'] == 'outside_classes':
        classes = []
        for item in spec.get('classes') or []:
            if isinstance(item, (list, tuple)) and len(item) == 2:
                m, r = _int(item[0]), _int(item[1])
                if m is not None and r is not None and 1 <= m <= 10 ** 9:
                    classes.append((m, r % m))
        if not classes:
            return 'outside_classes needs classes: [[modulus, residue], ...]'
        out['classes'] = classes[:MAX_CLASSES]
        moduli = [_int(m) for m in spec.get('report_moduli') or []]
        out['report_moduli'] = [m for m in moduli if m is not None and 2 <= m <= 100_000][:20]
    return out


def _numbers(spec: dict):
    modulus, residues = spec['modulus'], spec['residues']
    if spec['primes_only'] and spec['stop'] <= MAX_SPAN + spec['start']:
        from sympy import primerange
        source = primerange(max(2, spec['start']), spec['stop'] + 1)
    else:
        source = range(spec['start'], spec['stop'] + 1)
    for n in source:
        if residues is not None and n % modulus not in residues:
            continue
        yield n


def probe(spec: Any, *, seconds: float = DEFAULT_SECONDS) -> dict[str, Any]:
    """Run one probe. ``holds`` counts integers where the property was confirmed exactly."""
    started = time.monotonic()
    cleaned = clean_spec(spec)
    if isinstance(cleaned, str):
        return dict(schema=SCHEMA, status='rejected', reason=cleaned)
    deadline = started + max(0.1, min(seconds, 60.0))
    name = cleaned['name']
    if name == 'collatz_descent':
        result = dict(schema=SCHEMA, probe=name, property=PROBES[name], start=0, stop=cleaned['stop'],
                      modulus=cleaned['modulus'], residues=None, primes_only=False, checked=0, holds=None,
                      counterexamples=[], unsettled=[])
        result.update(_collatz_descent(cleaned, deadline))
        result.update(complete=result['stop_reason'] == 'complete', seconds=round(time.monotonic() - started, 3))
        return result
    checked = holds = 0
    counterexamples: list[dict] = []
    unsettled: list[dict] = []
    hardest = None
    stop = 'complete'
    tallies = {m: {} for m in cleaned.get('report_moduli') or []}
    outside = 0
    tally_forms: dict[str, int] = {}
    for n in _numbers(cleaned):
        if checked >= MAX_POINTS:
            stop = 'max_points'
            break
        if time.monotonic() > deadline:
            stop = 'deadline'
            break
        if name == 'prime':
            ok, data = _is_prime(n), None
        elif name == 'collatz':
            if n < 1:
                continue
            ok, data = _collatz(n)
            if ok and (hardest is None or data['steps'] > hardest['steps']):
                hardest = dict(n=n, **data)
        elif name == 'goldbach':
            ok, data = _goldbach(n)
            if ok is True and (hardest is None or data['p'] > hardest['p']):
                hardest = dict(n=n, **data)
        elif name == 'erdos_straus':
            ok, data = _erdos_straus(n, deadline)
            if ok is True and (hardest is None or data['x'] - n // 4 > hardest['offset']):
                hardest = dict(n=n, offset=data['x'] - n // 4, **data)
        elif name == 'prime_between_squares':
            ok, data = _prime_between_squares(n)
        elif name == 'outside_es_forms':
            found, unsure = None, False
            for form in cleaned['forms']:
                got = (_form_emk if form == 'emk' else _form_uvwj)(n, deadline)
                if got:
                    found = dict(form=form, **got)
                    break
                unsure = unsure or got is None
            if unsure and not found:
                stop = 'deadline'
                break
            checked += 1
            if found:
                tally_forms[found['form']] = tally_forms.get(found['form'], 0) + 1
            else:
                outside += 1
                if len(counterexamples) < 10:
                    counterexamples.append(dict(n=n))
            continue
        else:
            checked += 1
            if not any(n % m == r for m, r in cleaned['classes']):
                outside += 1
                if len(counterexamples) < 10:
                    counterexamples.append(dict(n=n))
                for m, tally in tallies.items():
                    tally[n % m] = tally.get(n % m, 0) + 1
            continue
        if ok == 'skip':
            continue
        checked += 1
        if ok is True:
            holds += 1
        elif ok is None:
            if len(unsettled) < 10:
                unsettled.append(dict(n=n, **(data or {})))
            if name == 'erdos_straus':
                stop = 'deadline'
                break
        elif len(counterexamples) < 10:
            counterexamples.append(dict(n=n))
    result = dict(schema=SCHEMA, probe=name, property=PROBES[name], start=cleaned['start'], stop=cleaned['stop'],
                  modulus=cleaned['modulus'], residues=cleaned['residues'], primes_only=cleaned['primes_only'],
                  checked=checked, holds=holds, counterexamples=counterexamples, unsettled=unsettled,
                  stop_reason=stop, complete=stop == 'complete', seconds=round(time.monotonic() - started, 3))
    if name == 'outside_es_forms':
        result.update(holds=None, outside=outside, forms=cleaned['forms'], represented=tally_forms,
                      status='computed' if stop == 'complete' else 'computed_partial')
        return result
    if name == 'outside_classes':
        result.update(holds=None, outside=outside, classes=len(cleaned['classes']),
                      common_residues={str(m): sorted(t.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
                                       for m, t in tallies.items()},
                      status='computed' if stop == 'complete' else 'computed_partial')
        return result
    if hardest:
        result['hardest'] = hardest
    if counterexamples:
        result['status'] = 'counterexample'
    elif stop == 'complete' and not unsettled:
        result['status'] = 'computed'
    else:
        result['status'] = 'computed_partial'
    return result


def format_probe(result: dict) -> str:
    if result.get('status') == 'rejected':
        return f"probe rejected: {result['reason']}"
    if result['probe'] == 'collatz_descent':
        if result['status'] != 'computed':
            return f"collatz_descent mod 2**{result['modulus'].bit_length() - 1}: stopped at the deadline"
        text = (f"collatz_descent mod 2**{result['power']}: {result['descending']} of {result['classes']} classes "
                f"descend; {result['remaining']} remain ({result['remaining_fraction']:.4%}), first "
                f"{result['remaining_sample'][:10]}; every n above {result['largest_threshold']} in a descending "
                f"class drops below itself")
        for item in result['shown']:
            text += (f"; r = {item['residue']}: " + (f"T(n) = {item['form']} for n > {item['above']}"
                                                      if 'form' in item else 'does not descend'))
        return text
    where = f"n in [{result['start']}, {result['stop']}]"
    if result.get('modulus'):
        where += f" with n mod {result['modulus']} in {result['residues'][:12]}"
    if result.get('primes_only'):
        where += ', primes only'
    if result['probe'] == 'outside_es_forms':
        sample = [c['n'] for c in result['counterexamples']]
        return (f"{result['outside']} of {result['checked']} primes in {where} have no representation by "
                f"{result['forms']} within the search bound (represented: {result['represented']}); first {sample} "
                f"({result['stop_reason']})")
    if result['probe'] == 'outside_classes':
        sample = [c['n'] for c in result['counterexamples']]
        text = f"{result['outside']} primes in {where} lie outside the {result['classes']} classes; first {sample}"
        for m, common in (result.get('common_residues') or {}).items():
            text += f"; most common mod {m}: {common[:5]}"
        return text
    text = f"{result['probe']}: {result['holds']}/{result['checked']} hold for {where} ({result['stop_reason']})"
    if result['counterexamples']:
        text += f"; counterexamples {[c['n'] for c in result['counterexamples']]}"
    if result.get('hardest'):
        text += f"; hardest {result['hardest']}"
    return text


def screen(statement: str, *, seconds: float = 2.0) -> dict[str, Any]:
    """Evaluate a Derive statement at small positive integers. ``refuted`` carries the failing point."""
    import itertools

    import sympy as sp
    from cpu_llm.derive_node import _parse_problem
    parsed = _parse_problem(statement)
    if parsed.get('error') or parsed['kind'] not in ('show', 'divisible'):
        return dict(status='not_screened')
    if parsed['kind'] == 'show':
        expr = parsed['start'] - parsed['target']
    else:
        expr = parsed['start']
    symbols = sorted(expr.free_symbols, key=lambda s: s.name)
    if len(symbols) > 3 or any(isinstance(f, sp.Function) for f in expr.atoms(sp.Function)):
        return dict(status='not_screened')
    per = {0: 1, 1: SCREEN_POINTS, 2: 8, 3: 4}[len(symbols)]
    started, tested = time.monotonic(), 0
    for values in itertools.product(range(1, per + 1), repeat=len(symbols)):
        if time.monotonic() - started > seconds:
            break
        point = dict(zip(symbols, values))
        try:
            value = expr.subs(point)
            if parsed['kind'] == 'show' and value.is_zero is None:
                value = sp.simplify(value)
        except (ZeroDivisionError, ValueError, TypeError):
            continue
        if value.has(sp.zoo, sp.nan, sp.oo, -sp.oo) or not value.is_number:
            continue
        tested += 1
        names = {s.name: v for s, v in point.items()}
        if parsed['kind'] == 'show':
            if value.is_zero is False and value.is_comparable:
                return dict(status='refuted', point=names, difference=str(value), tested=tested)
        else:
            if not value.is_Integer:
                return dict(status='refuted', point=names, value=str(value), reason='not an integer', tested=tested)
            if parsed.get('parity') == 'odd':
                if int(value) % 2 == 0:
                    return dict(status='refuted', point=names, value=str(value), reason=f'{value} is even',
                                tested=tested)
            elif int(value) % parsed['modulus']:
                return dict(status='refuted', point=names, value=str(value),
                            reason=f"{value} is not divisible by {parsed['modulus']}", tested=tested)
    return dict(status='passed', tested=tested)
