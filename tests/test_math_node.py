"""Math node: safe parsing, classes, independent checks, statuses and routing."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from cpu_llm import math_node
from cpu_llm.math_node import (MathInputError, MathUnsupported, classify, execute_math, math_seed, parse,
                               solve_problem, validate_compute_option)
from cpu_llm.pipeline import Appliance


def app():
    return SimpleNamespace(tenant_id='t', guard=SimpleNamespace(check=lambda _: SimpleNamespace(decision='allow')))


def run(text):
    kind, fields = classify(text)
    return kind, solve_problem(kind, fields)


@pytest.mark.parametrize('text', ["__import__('os').system('x')", 'x.__class__', 'lambda: 1', '[x for x in y]',
                                  'open(f)', 'x; import os', 'exec(1)', 'a if b else c'])
def test_parser_accepts_only_allow_listed_syntax(text):
    with pytest.raises(MathInputError):
        parse(text)


def test_parser_reads_common_notation():
    import sympy as sp
    x = sp.Symbol('x')
    assert parse('5x^2 + 2(x+1)') == 5 * x**2 + 2 * (x + 1)
    assert parse('x^3 sin x') == x**3 * sp.sin(x)
    assert parse('e^(-x²)') == sp.exp(-x**2)
    assert parse('10!') == sp.factorial(10)


def test_out_of_scope_and_unreadable_requests():
    with pytest.raises(MathUnsupported):
        classify('Prove the Collatz conjecture')
    with pytest.raises(MathInputError):
        classify('hello world', natural=True)


@pytest.mark.parametrize('text, answer, strength', [
    ('Solve x^2 - 5x + 6 = 0', {'x = 2', 'x = 3'}, 'exact'),
    ('Solve 2x + y = 5 and x - y = 1', None, 'exact'),
    ('Differentiate x^3 sin x', None, 'exact'),
    ('Integrate x e^x', None, 'exact'),
    ('Factor x^2 - 5x + 6', None, 'exact'),
    ('Factor 1234567', None, 'exact'),
    ('What is the cube root of 1881676372353657772546716040589641726257477229602982100000027', None, 'exact'),
    ('gcd(48, 180)', None, 'exact'),
    ('What is 30!?', None, 'exact'),
    ('Inverse of 7 mod 101', None, 'exact'),
    ('Determinant of [[2, 1], [1, 2]]', None, 'exact'),
    ('Eigenvalues of [[2, 1], [1, 2]]', None, 'exact'),
    ('Simplify (x^2 - 1)/(x - 1)', None, 'exact'),
    ('Is 1000003 prime?', None, 'exact'),
    ('Is 2^127 - 1 prime?', None, 'probabilistic'),
    ('Integrate e^(-x^2) from -oo to oo', None, 'numeric'),
    ('What is the limit of sin(x)/x as x approaches 0?', None, 'numeric'),
    ('Solve x^2 < 4', None, 'numeric'),
])
def test_classes_are_solved_and_independently_checked(text, answer, strength):
    _, payload = run(text)
    assert payload['verification']['passed'] is True
    assert payload['verification']['strength'] == strength
    if answer:
        assert set(payload['answer'].split(' or ')) == answer


def test_specific_values():
    n = 1881676372353657772546716040589641726257477229602982100000027
    payload = run(f'What is the cube root of {n}')[1]
    assert int(payload['integer_part']) ** 3 <= n < (int(payload['integer_part']) + 1) ** 3
    assert run('Factor 1234567')[1]['answer'] == '127 x 9721'
    assert run('gcd(48, 180)')[1]['answer'] == '12'
    assert run('Inverse of 7 mod 101')[1]['answer'] == '29'
    assert run('Integrate e^(-x^2) from -oo to oo')[1]['answer'] == 'sqrt(pi)'
    root = run('What is the 7th root of 170141183460469231731687303715884105727 to 40 decimal places?')[1]
    low, high = root['interval']
    assert low.startswith('289430.44147250786144') and len(low.split('.')[1]) == 40 and low < high


def test_exact_cube_root_of_a_big_cube():
    n = 123456789012345678901234567 ** 3
    payload = run(f'What is the cube root of {n}?')[1]
    assert payload['answer'] == '123456789012345678901234567'


def test_quintic_without_radicals_is_complete_and_numerically_checked():
    payload = run('Solve x^5 - x - 1 = 0')[1]
    assert payload['completeness'].startswith('complete') and payload['verification']['strength'] == 'numeric'
    assert len(payload['solutions']) == 5


def test_statuses_follow_the_check():
    computed = execute_math(app(), 'Solve x^2 - 5x + 6 = 0', 'Solve x^2 - 5x + 6 = 0')
    assert computed['answer_status'] == 'computed' and 'Verified exactly' in computed['reply']['text']
    approx = execute_math(app(), 'Is 2^127 - 1 prime?', 'Is 2^127 - 1 prime?')
    assert approx['answer_status'] == 'computed_approximate'
    strict = execute_math(app(), 'Is 2^127 - 1 prime?', 'Is 2^127 - 1 prime?', strict=True)
    assert strict['answer_status'] == 'unsupported'
    assert execute_math(app(), 'Prove x', 'Prove the Riemann hypothesis')['answer_status'] == 'unsupported'
    assert execute_math(app(), 'Math: hello', 'hello world')['answer_status'] == 'needs_clarification'


def test_a_failed_check_is_never_published(monkeypatch):
    monkeypatch.setitem(math_node.IN_PROCESS, 'gcd', lambda fields: dict(
        answer='13', verification=dict(strength='exact', passed=False, method='g divides every number')))
    reply = execute_math(app(), 'gcd(48, 180)', 'gcd(48, 180)')
    assert reply['answer_status'] == 'unverified' and reply['answer'] is None
    assert '13' not in reply['reply']['text']


def test_budget_stop_reports_partial_factorization():
    semiprime = 1000000000000000003 * 1000000000000000009 * 2 * 3
    reply = execute_math(app(), 'x', f'Factor {semiprime}', options=dict(problem=None, max_seconds=0.05))
    if reply['answer_status'] == 'partial':
        assert reply['math']['partial']['small_factors'] == {'2': 1, '3': 1}
        assert reply['math']['incomplete'] is True
    else:                                          # a fast machine may finish inside the budget
        assert reply['answer_status'] == 'computed'


def test_option_validation():
    assert validate_compute_option(True)['max_seconds'] == 20
    assert validate_compute_option({'max_seconds': 5})['max_seconds'] == 5
    with pytest.raises(ValueError):
        validate_compute_option({'max_seconds': 500})
    with pytest.raises(ValueError):
        validate_compute_option({'unknown': 1})


def test_natural_routing_claims_only_readable_problems():
    assert math_seed('Solve x^2 - 5x + 6 = 0') == ('Solve x^2 - 5x + 6 = 0', True)
    assert math_seed('Math: 2^200 + 1/3') == ('2^200 + 1/3', False)
    for text in ('Solve the customer complaint', 'What is the capital of France?', 'What is 17 times 24?',
                 'What is the square root of 144?', 'Integrate the new team into the project'):
        assert math_seed(text) is None


def appliance():
    instance = object.__new__(Appliance)
    instance.tenant_id = 'test'
    instance.small_talk = False
    instance.guard = SimpleNamespace(check=lambda _: SimpleNamespace(decision='allow'))
    instance.index = SimpleNamespace(strict_source_rows=Mock(return_value=([], 1)))
    return instance


def test_ask_routes_math_and_refuses_combined_specialists():
    reply = appliance().ask('Solve x^2 - 5x + 6 = 0')
    assert reply['answer_status'] == 'computed' and reply['math']['kind'] == 'solve'
    assert appliance().ask('2^10 + 1', compute=True)['answer'] == '1025'
    with pytest.raises(ValueError):
        appliance().ask('Solve x^2 = 4', compute=True, frontier=True)


@pytest.mark.parametrize("prompt", ["Math: Solve x", "Solve x", "Math: Solve x + 1", "Math: Solve x = 2 and y"])
def test_solve_requires_an_explicit_relation(prompt):
    reply = appliance().ask(prompt)
    assert reply["answer_status"] == "needs_clarification"
    assert reply["answer"] is None
    assert "equation or inequality" in reply["reply"]["text"]
