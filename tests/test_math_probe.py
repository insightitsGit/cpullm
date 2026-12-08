"""Math probes: bounded exact computations and the integer screen used by the combined Derive loop."""
import pytest

from cpu_llm.math_probe import MAX_INPUT, clean_spec, format_probe, probe, screen

HARD = [1, 121, 169, 289, 361, 529]


@pytest.mark.parametrize('spec, checked', [
    (dict(name='collatz', to=3000), 3000),
    (dict(name='goldbach', **{'from': 4, 'to': 2000}), 999),
    (dict(name='erdos_straus', **{'from': 2, 'to': 1000}), 999),
    (dict(name='prime_between_squares', to=300), 300),
])
def test_probes_that_hold_on_their_range_are_computed_evidence(spec, checked):
    result = probe(spec)
    assert result['status'] == 'computed' and result['complete']
    assert result['checked'] == result['holds'] == checked and result['counterexamples'] == []


def test_a_failing_integer_is_a_counterexample():
    result = probe(dict(name='prime', **{'from': 2, 'to': 10}))
    assert result['status'] == 'counterexample'
    assert [c['n'] for c in result['counterexamples']] == [4, 6, 8, 9, 10]


def test_erdos_straus_solutions_are_exact():
    from fractions import Fraction
    result = probe(dict(name='erdos_straus', to=200_000, modulus=840, residues=HARD, primes_only=True))
    assert result['status'] == 'computed' and result['checked'] > 0
    hard = result['hardest']
    assert Fraction(1, hard['x']) + Fraction(1, hard['y']) + Fraction(1, hard['z']) == Fraction(4, hard['n'])


def test_coverage_probes():
    classes = probe(dict(name='outside_classes', to=100_000, classes=[[4, 3], [8, 5]], report_moduli=[3]))
    assert classes['status'] == 'computed'
    assert classes['outside'] > 0 and all(c['n'] % 4 != 3 and c['n'] % 8 != 5 for c in classes['counterexamples'])
    assert '3' in classes['common_residues']
    forms = probe(dict(name='outside_es_forms', to=200_000, modulus=840, residues=HARD, forms=['emk']))
    assert forms['status'] == 'computed' and forms['outside'] == 2          # these need the second form
    assert [c['n'] for c in forms['counterexamples']] == [2521, 66529]
    both = probe(dict(name='outside_es_forms', to=200_000, modulus=840, residues=HARD, forms=['emk', 'uvwj']))
    assert both['outside'] == 0 and both['represented']['uvwj'] == 2
    assert 'within the search bound' in format_probe(both)


@pytest.mark.parametrize('spec', [
    dict(name='import os', to=5), dict(name='collatz'), dict(name='collatz', to=MAX_INPUT + 1),
    dict(name='collatz', **{'from': 5, 'to': 1}), dict(name='collatz', to=10 ** 9),
    dict(name='outside_classes', to=10), dict(name='outside_es_forms', to=10, forms=['other']),
    'collatz',
])
def test_probe_specs_are_allow_listed_and_bounded(spec):
    assert isinstance(clean_spec(spec), str)
    assert probe(spec)['status'] == 'rejected'


def test_a_deadline_never_reports_a_counterexample():
    result = probe(dict(name='erdos_straus', **{'from': 10 ** 11, 'to': 10 ** 11 + 50}), seconds=0.1)
    assert result['counterexamples'] == [] and result['status'] in ('computed_partial', 'computed')


def test_the_integer_screen():
    assert screen('Show 3*k + 1 is even')['status'] == 'refuted'
    assert screen('Show (a + b)**2 = a**2 + b**2')['point'] == {'a': 1, 'b': 1}
    assert screen('Show 4/(4*k + 3) = 1/(k + 1) + 1/((k + 1)*(4*k + 3))')['status'] == 'passed'
    assert screen('Show (2*k + 1)**2 - 1 is divisible by 8')['status'] == 'passed'
    assert screen('Show (3*(16*k + 3) + 1)/2 is odd')['status'] == 'passed'
    assert screen('Show (3*(16*k + 7) + 1)/2 is even')['reason'] == '35 is not divisible by 2'
    assert screen('Show 2*k + 2 is odd') == dict(status='refuted', point={'k': 1}, value='4', reason='4 is even',
                                                 tested=1)
    assert screen('Show sin(x)**2 + cos(x)**2 = 1')['status'] == 'not_screened'
    assert screen('Every prime is odd')['status'] == 'not_screened'


def test_collatz_descent_matches_the_known_counts():
    # OEIS A076227: classes mod 2**k that the parity steps do not bring below n.
    for power, remaining in ((4, 3), (10, 64), (16, 2114)):
        result = probe(dict(name='collatz_descent', power=power, show=[3, 7]))
        assert result['status'] == 'computed' and result['remaining'] == remaining
    three = next(s for s in result['shown'] if s['residue'] == 3)
    assert three['form'] == '(3**2*n + 5)/2**4' and three['above'] == 0
    assert probe(dict(name='collatz_descent', power=21))['status'] == 'rejected'
