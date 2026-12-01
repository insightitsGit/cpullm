"""Milestone-6 proof methods. These use development examples, not the frozen benchmark cases."""
import pytest

from cpu_llm.derive_kb import load_kb
from cpu_llm.derive_node import derive, format_derivation, load_rules


@pytest.fixture(scope='module')
def kb():
    return load_kb()


@pytest.fixture(scope='module')
def rules(kb):
    return load_rules(kb)


def _checks(receipt):
    return {step['check'] for step in receipt['steps']}


def test_induction_proves_exponential_divisibility_with_its_domain(kb, rules):
    receipt = derive('Show 10**n - 1 is divisible by 9', kb=kb, rules=rules)
    assert receipt['status'] == 'derived' and receipt['method'] == 'induction'
    assert receipt['coverage'] == 'every integer n >= 0'
    assert receipt['assumptions'] and 'n >= 0' in receipt['assumptions'][0]
    assert 'failed' not in _checks(receipt)
    assert [lemma['id'] for lemma in receipt['lemmas']] == ['induction']
    mixed = derive('Show 4**n + 15*n - 1 is divisible by 9', kb=kb, rules=rules)
    assert mixed['status'] == 'derived'
    bounded = derive('Show 3**n is divisible by 9 for n >= 2', kb=kb, rules=rules)
    assert bounded['status'] == 'derived' and bounded['coverage'] == 'every integer n >= 2'


def test_induction_refutes_a_failing_base_case_or_value(kb, rules):
    assert derive('Show 3**n + 7 is divisible by 8', kb=kb, rules=rules)['status'] == 'refuted'
    base = derive('Show 3**n is divisible by 27 for n >= 2', kb=kb, rules=rules)
    assert base['status'] == 'refuted' and base['counterexample']['at'] == {'n': '2'}
    negative = derive('Show 10**n - 1 is divisible by 9 for n >= -2', kb=kb, rules=rules)
    assert negative['status'] == 'refuted' and negative['counterexample']['rhs'] == 'an integer'


def test_induction_proves_sum_identities_and_refutes_wrong_ones(kb, rules):
    receipt = derive('Show sum of k**4 for k from 1 to n = n*(n + 1)*(2*n + 1)*(3*n**2 + 3*n - 1)/30',
                     kb=kb, rules=rules)
    assert receipt['status'] == 'derived' and receipt['method'] == 'induction'
    assert derive('Show sum of k**4 for k from 1 to n = n**5/5', kb=kb, rules=rules)['status'] == 'refuted'
    off = derive('Show sum of k**4 for k from 1 to n = n*(n + 1)*(2*n + 1)*(3*n**2 + 3*n - 1)/30',
                 kb=kb, rules=rules, proofs=False)
    assert off['status'] != 'derived'


def test_prime_parameter_proves_fermat_and_its_lemma(kb, rules):
    fermat = derive('Show b**q - b is divisible by q for every prime q', kb=kb, rules=rules)
    assert fermat['status'] == 'derived' and fermat['final_check'] == 'with_lemmas'
    assert {'binomial_theorem', 'euclid_lemma', 'induction'} <= {lemma['id'] for lemma in fermat['lemmas']}
    assert all(lemma['origin'] == 'curated' for lemma in fermat['lemmas'])
    assert 'every integer b' in fermat['coverage']
    assert 'For b = -c' in format_derivation(fermat)
    lemma = derive('Show binomial(q, j) is divisible by q for every prime q and 0 < j < q', kb=kb, rules=rules)
    assert lemma['status'] == 'derived'


def test_prime_parameter_refutes_false_variants(kb, rules):
    composite = derive('Show b**q - b is divisible by q for every integer q >= 2', kb=kb, rules=rules)
    assert composite['status'] == 'refuted' and composite['counterexample']['at'] == {'q': '4', 'b': '2'}
    assert derive('Show b**3 - b is divisible by q for every prime q', kb=kb, rules=rules)['status'] == 'refuted'


def test_contradiction_proves_euclid_and_root_irrationality(kb, rules):
    euclid = derive('Prove that there exist infinitely many prime numbers', kb=kb, rules=rules)
    assert euclid['status'] == 'derived' and euclid['method'] == 'contradiction'
    assert 'prime_factor' in {lemma['id'] for lemma in euclid['lemmas']}
    twins = derive('Show there are infinitely many primes p with p + 6 prime', kb=kb, rules=rules)
    assert twins['status'] == 'incomplete'
    for problem in ('Show sqrt(5) is irrational', 'Show sqrt(18) is irrational', 'Show 3**(1/3) is irrational',
                    'Show sqrt(210) is irrational'):
        assert derive(problem, kb=kb, rules=rules)['status'] == 'derived', problem
    assert 'residues' in _checks(derive('Show sqrt(5) is irrational', kb=kb, rules=rules))
    assert derive('Show sqrt(49) is irrational', kb=kb, rules=rules)['status'] == 'refuted'
    assert derive('Show e is irrational', kb=kb, rules=rules)['status'] == 'incomplete'


def test_proof_switch(kb, rules):
    assert derive('Show sqrt(5) is irrational', kb=kb, rules=rules, proofs=False)['status'] != 'derived'
    assert derive('Show sqrt(5) is irrational', kb=kb, rules=rules, proofs={'induction'})['status'] != 'derived'
    with pytest.raises(ValueError):
        derive('Show sqrt(5) is irrational', kb=kb, rules=rules, proofs={'magic'})
