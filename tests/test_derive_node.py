"""Derive node, milestone 2: cited derivations, step checks, refutation, and the knowledge base's contribution."""
import pytest

import sympy as sp

from cpu_llm.derive_kb import load_kb
from cpu_llm.derive_node import _sympify, check_equal, derive, derive_reframe, format_derivation, load_rules, select_rules


@pytest.fixture(scope='module')
def kb():
    return load_kb()


@pytest.fixture(scope='module')
def rules(kb):
    return load_rules(kb)


def test_rules_come_from_checked_identities_with_sources(rules):
    assert len(rules) > 60
    assert all(rule.source['licence'] == 'CC BY 4.0' and rule.id.startswith('openstax-1e-') for rule in rules)
    assert {'forward', 'backward', 'rearranged'} <= {rule.direction for rule in rules}


@pytest.mark.parametrize('problem', ['Show sin(2x) = 2 sin(x) cos(x)', 'Show tan(x)*cot(x) = 1',
                                     'Show cos(a + b) + cos(a - b) = 2 cos(a) cos(b)'])
def test_identities_are_derived_with_cited_checked_steps(problem, kb, rules):
    receipt = derive(problem, kb=kb, rules=rules, seconds=10)
    assert receipt['status'] == 'derived' and receipt['final_check'] == 'exact'
    assert receipt['steps'] and all(step['check'] == 'exact' for step in receipt['steps'])
    assert all(step['kind'] == 'algebra' or step['source']['book'].startswith('OpenStax') for step in receipt['steps'])
    assert 'OpenStax' in format_derivation(receipt)


def test_a_simplification_names_its_definitions(kb, rules):
    receipt = derive('Simplify sin(x)*cot(x)', kb=kb, rules=rules, seconds=10)
    assert receipt['status'] == 'derived' and receipt['result'] == 'cos(x)'
    assert any('quotient' in c['concept'].casefold() for c in receipt['concepts'])


@pytest.mark.parametrize('problem', ['Show sin(x) + cos(x) = 1', 'Show sin(2x) = 2 sin(x)'])
def test_false_statements_are_refuted_with_a_counterexample(problem, kb, rules):
    receipt = derive(problem, kb=kb, rules=rules)
    assert receipt['status'] == 'refuted' and receipt['counterexample']['at'] and not receipt['steps']


def test_unreadable_problems_ask_for_a_form(kb, rules):
    assert derive('Tell me about sine', kb=kb, rules=rules)['status'] == 'needs_clarification'
    assert derive('Simplify hello world', kb=kb, rules=rules)['status'] == 'needs_clarification'


def test_without_the_textbook_rules_the_connection_is_not_found(kb):
    receipt = derive('Show tan(x)*cot(x) = 1', kb=kb, rules=[], seconds=5)
    assert receipt['status'] == 'incomplete' and not receipt['steps']


def test_subscripted_series_formulas_load_without_becoming_trig_premises(rules):
    statements = [rule.statement for rule in rules if rule.role == 'definition']
    assert any('S_n' in statement and 'a_1' in statement and 'a_n' in statement for statement in statements)
    assert any('S_n' in statement and '(r)' in statement for statement in statements)
    assert all(rule.role != 'definition' for rule in select_rules(rules, sp.sin(sp.symbols('x'))))


def test_euler_forms_are_curated_checked_and_not_textbook_quotes(kb, rules):
    curated = {entry['id']: entry for entry in kb['curated']}
    assert {'curated-euler-sin', 'curated-euler-cos', 'curated-residues'} <= set(curated)
    assert all(entry['origin'] == 'curated' and entry['source']['licence'] is None for entry in curated.values())
    assert all(entry['id'].startswith('openstax-1e-') for entry in kb['entries'])
    for entry_id in ('curated-euler-sin', 'curated-euler-cos'):
        entry = curated[entry_id]
        assert check_equal(_sympify(entry['lhs']), _sympify(entry['rhs'])) == 'exact'
    receipt = derive('Show cos(x) + I*sin(x) = exp(I*x)', kb=kb, rules=rules, seconds=10)
    assert receipt['status'] == 'derived' and receipt['final_check'] == 'exact'
    assert receipt['representation'] == 'exponential' and receipt['reframing']['made_derivation_possible'] is True
    assert all(step['check'] == 'exact' for step in receipt['steps'])
    assert 'not a textbook quotation' in format_derivation(receipt)
    assert all((step.get('source') or {}).get('book') is None for step in receipt['steps']
               if (step.get('source') or {}).get('origin') == 'curated')


def test_the_textbook_double_angle_stays_written_until_those_rules_are_removed(kb, rules):
    written = derive('Show sin(2*x) = 2*sin(x)*cos(x)', kb=kb, rules=rules, seconds=10)
    assert written['status'] == 'derived' and written['representation'] == 'written'
    reframed = derive('Show sin(2*x) = 2*sin(x)*cos(x)', kb=kb, rules=[], seconds=10)
    assert reframed['status'] == 'derived' and reframed['representation'] == 'exponential'
    assert all(step['check'] == 'exact' for step in reframed['steps'])
    assert derive('Show sin(2*x) = 2*sin(x)*cos(x)', kb=kb, rules=[], reframe=False, seconds=5)['status'] == 'incomplete'


def test_residue_cases_cover_exactly_those_residues_and_a_false_claim_is_refuted(kb, rules):
    even = derive('Show n**2 - n is even', kb=kb, rules=rules)
    assert even['status'] == 'derived' and even['representation'] == 'residues'
    assert even['coverage'].startswith('exactly the residues 0 and 1 modulo 2')
    assert all(step['check'] == 'exact' for step in even['steps'])
    assert any(step['kind'] == 'case' and step['before'] != step['after'] for step in even['steps'])
    assert any((step.get('source') or {}).get('module') == 'm53009' for step in even['steps'])
    by_six = derive('Show n**3 - n is divisible by 6', kb=kb, rules=rules)
    assert by_six['status'] == 'derived' and 'modulo 6' in by_six['coverage']
    false = derive('Show n**2 - n is divisible by 3', kb=kb, rules=rules)
    assert false['status'] == 'refuted' and false['counterexample']['at'] and not false['steps']


def test_pairing_geometric_and_telescoping_sums(kb, rules):
    gauss = derive('Show sum of k for k from 1 to n = n*(n+1)/2', kb=kb, rules=rules)
    assert gauss['status'] == 'derived' and gauss['representation'] == 'pairing'
    assert any('S_n' in step['rule'] and str(step.get('rule_id', '')).startswith('openstax-1e-') for step in gauss['steps'])
    odds = derive('Show sum of 2*k - 1 for k from 1 to n = n**2', kb=kb, rules=rules)
    assert odds['status'] == 'derived' and odds['result'] == 'n**2'
    geometric = derive('Show sum of a*r**(k-1) for k from 1 to n = a*(1-r**n)/(1-r)', kb=kb, rules=rules)
    assert geometric['status'] == 'derived' and geometric['representation'] == 'geometric'
    assert any(item.replace(' ', '') == 'r!=1' for item in geometric['assumptions'])
    telescope = derive('Show sum of 1/(k*(k+1)) for k from 1 to n = n/(n+1)', kb=kb, rules=rules)
    assert telescope['status'] == 'derived' and telescope['representation'] == 'telescoping'
    assert any('1/k' in step['after'] for step in telescope['steps'])
    false = derive('Show sum of k for k from 1 to n = n**2', kb=kb, rules=rules)
    assert false['status'] == 'refuted' and not false['steps']


def test_repeated_addition_explains_a_small_product_and_does_not_unfold_a_large_one(kb, rules):
    small = derive('Explain 3*2 = 6', kb=kb, rules=rules)
    assert small['status'] == 'derived' and small['representation'] == 'repeated_addition'
    assert any('repeated addition' in step['rule'].lower() for step in small['steps'])
    assert any((step.get('source') or {}).get('module') == 'm52998' for step in small['steps'])
    assert '3 + 3' in format_derivation(small)
    large = derive('Explain 100*100 = 10000', kb=kb, rules=rules)
    assert large['status'] == 'incomplete' and not large['steps']
    assert '100 + 100' not in format_derivation(large)
    square = derive('Explain (a+b)**2 = a**2 + 2*a*b + b**2', kb=kb, rules=rules)
    assert square['status'] == 'derived' and square['representation'] == 'distributivity'
    assert any(step.get('rule_id') == 'openstax-1e-0150' for step in square['steps'])
    assert all(step['check'] == 'exact' for step in square['steps'])


def test_derive_reframe_lists_candidates_without_publishing_a_derivation(kb):
    assert derive_reframe('Show cos(x) + I*sin(x) = exp(I*x)', kb=kb)[0]['name'] == 'exponential'
    assert derive_reframe('Show n**2 - n is even', kb=kb)[0]['name'] == 'residues'
    assert derive_reframe('Show sum of k for k from 1 to n = n*(n+1)/2', kb=kb)[0]['name'] == 'series'


def test_pairing_is_labelled_mixed_because_the_pair_step_is_curated(kb, rules):
    receipt = derive('Show sum of k for k from 1 to n = n*(n+1)/2', kb=kb, rules=rules)
    assert receipt['status'] == 'derived' and receipt['reframing']['origin'] == 'mixed'
    origins = {(step.get('source') or {}).get('origin') for step in receipt['steps']}
    assert 'curated' in origins and 'openstax' in origins
    assert 'pairing (mixed)' in format_derivation(receipt)


def test_a_symbolic_product_is_not_called_too_long_to_unfold(kb, rules):
    receipt = derive('Explain a*(b + c) = a*b + a*c', kb=kb, rules=rules)
    assert receipt['status'] == 'incomplete'
    assert 'above' not in receipt['reason']


def test_an_exponential_is_not_proved_by_residues(kb, rules):
    receipt = derive('Show 7**n - 1 is divisible by 6', kb=kb, rules=rules, proofs=False)
    assert receipt['status'] == 'incomplete'
    assert receipt['steps'] == []
    # Milestone 6: induction proves it, for n >= 0 only, and says so.
    proved = derive('Show 7**n - 1 is divisible by 6', kb=kb, rules=rules)
    assert proved['status'] == 'derived' and proved['method'] == 'induction'
    assert proved['coverage'] == 'every integer n >= 0'


def test_a_reframe_set_keeps_only_the_named_families(kb, rules):
    problem = 'Show sum of k for k from 1 to n = n*(n+1)/2'
    assert derive(problem, kb=kb, rules=rules, reframe=True)['representation'] == 'pairing'
    assert derive(problem, kb=kb, rules=rules, reframe=False, proofs=False)['status'] == 'incomplete'
    assert derive(problem, kb=kb, rules=rules, reframe={'pairing'})['representation'] == 'pairing'
    assert derive(problem, kb=kb, rules=rules, reframe={'geometric', 'telescoping'},
                  proofs=False)['status'] == 'incomplete'
    assert derive('Show n**2 - n is even', kb=kb, rules=rules, reframe={'exponential'},
                  proofs=False)['status'] == 'incomplete'
    # Reframing switched off still leaves induction, which proves the sum.
    assert derive(problem, kb=kb, rules=rules, reframe=False)['method'] == 'induction'
    with pytest.raises(ValueError):
        derive(problem, kb=kb, rules=rules, reframe={'not-a-family'})


def test_larger_moduli_prove_known_theorems_and_refute_false_claims(kb, rules):
    for problem in ('Show n**5 - n is divisible by 30', 'Show n**7 - n is divisible by 42',
                    'Show (6*k + 1)**2 - 1 is divisible by 24'):
        receipt = derive(problem, kb=kb, rules=rules)
        assert receipt['status'] == 'derived', problem
        assert all(step['check'] == 'exact' for step in receipt['steps'])
    thirty = derive('Show n**5 - n is divisible by 30', kb=kb, rules=rules)
    assert len([s for s in thirty['steps'] if s['kind'] == 'case']) == 30
    assert 'modulo 30' in thirty['coverage']
    assert derive('Show n**2 + n + 41 is divisible by 41', kb=kb, rules=rules)['counterexample']['at'] == {'n': '1'}
    false = derive('Show n**5 - n is divisible by 60', kb=kb, rules=rules)
    assert false['status'] == 'refuted'
    assert derive('Show n**3 - n is divisible by 101', kb=kb, rules=rules)['status'] == 'needs_clarification'


def test_two_variable_residue_cases_and_the_case_limit(kb, rules):
    receipt = derive('Show (2*a + 1) + (2*b + 1) is even', kb=kb, rules=rules)
    assert receipt['status'] == 'derived'
    assert 'the 4 combinations' in receipt['coverage']
    assert derive('Show a**2 + b**2 is even', kb=kb, rules=rules)['status'] == 'refuted'
    assert derive('Show a*b*c is divisible by 11', kb=kb, rules=rules)['status'] == 'needs_clarification'
    assert derive('Show a*b*c*d is even', kb=kb, rules=rules)['status'] == 'needs_clarification'


def test_prime_claims_are_refuted_or_left_incomplete(kb, rules):
    euler = derive('Show n**2 + n + 41 is prime', kb=kb, rules=rules)
    assert euler['status'] == 'refuted' and euler['counterexample']['at'] == {'n': '40'}
    fermat = derive('Show 2**(2**n) + 1 is prime', kb=kb, rules=rules)
    assert fermat['status'] == 'refuted' and fermat['counterexample']['lhs'] == '4294967297'
    assert derive('Show 97 is prime', kb=kb, rules=rules)['status'] == 'checked'
    assert derive('Show 91 is prime', kb=kb, rules=rules)['status'] == 'refuted'
    open_ended = derive('Show 2*n + 3 is prime', kb=kb, rules=rules)
    assert open_ended['status'] == 'refuted'          # n = 3 gives 9


def test_finite_range_checks_say_exactly_what_they_cover(kb, rules):
    ok = derive('Check n**2 + n + 41 is prime for n from 0 to 39', kb=kb, rules=rules)
    assert ok['status'] == 'checked' and 'exactly the 40 integers' in ok['coverage']
    assert 'not a proof' in ok['coverage']
    bad = derive('Check n**2 + n + 41 is prime for n from 0 to 40', kb=kb, rules=rules)
    assert bad['status'] == 'refuted' and bad['counterexample']['at'] == {'n': '40'}
    assert derive('Check n*(n + 1) = n**2 + n for n from -5 to 5', kb=kb, rules=rules)['status'] == 'checked'
    assert derive('Check n**2 = n for n from 0 to 5', kb=kb, rules=rules)['status'] == 'refuted'
    goldbach = derive('Check Goldbach for n from 4 to 10000', kb=kb, rules=rules)
    assert goldbach['status'] == 'checked' and goldbach['examples'][0] == '4 = 2 + 2'
    collatz = derive('Check Collatz for n from 1 to 10000', kb=kb, rules=rules)
    assert collatz['status'] == 'checked'
    robin = derive('Check Robin for n from 5041 to 20000', kb=kb, rules=rules)
    assert robin['status'] == 'checked_approximate' and 'not a proof' in robin['coverage']
    assert derive('Check Robin for n from 1 to 5040', kb=kb, rules=rules)['status'] == 'needs_clarification'
    assert derive('Check Goldbach for n from 4 to 10**9', kb=kb, rules=rules)['status'] == 'needs_clarification'
    assert derive('Prove the Collatz conjecture', kb=kb, rules=rules)['status'] == 'needs_clarification'
