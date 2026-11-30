"""Derive node, milestone 2: cited derivations, step checks, refutation, and the knowledge base's contribution."""
import pytest

from cpu_llm.derive_kb import load_kb
from cpu_llm.derive_node import derive, format_derivation, load_rules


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
