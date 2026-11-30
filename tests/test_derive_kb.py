"""Derive knowledge base (milestone 1): licence, provenance, and that every stored identity is true."""
import re

import pytest
import sympy as sp

from cpu_llm.derive_kb import classify, kb_documents, load_kb


@pytest.fixture(scope='module')
def kb():
    return load_kb()


def test_every_entry_is_cc_by_and_cites_its_source(kb):
    assert kb['licence'] == 'CC BY 4.0' and 'openstax.org' in kb['attribution']
    assert kb['provenance']['branch'] == '1e'
    for entry in kb['entries']:
        source = entry['source']
        assert source['licence'] == 'CC BY 4.0'
        assert source['book'].startswith('OpenStax') and '(first edition)' in source['book']
        assert re.fullmatch(r'm\d{5}', source['module']) and source['section']
        assert entry['id'].startswith('openstax-1e-')


def _expr(text, symbols):
    names = {name: sp.Symbol(name) for name in re.findall(r'\b[A-Za-z]\b', text)}
    names.update({'pi': sp.pi, 'E': sp.E})
    for function in ('sin', 'cos', 'tan', 'cot', 'sec', 'csc', 'sqrt', 'Sum'):
        names[function] = getattr(sp, function)
    return sp.sympify(text, locals=names, evaluate=False)   # trusted: the shipped file, from our own builder


def test_every_identity_is_true(kb):
    identities = [e for e in kb['entries'] if e['kind'] == 'identity']
    assert len(identities) >= 40
    for entry in identities:
        verdict = classify(_expr(entry['lhs'], entry['symbols']), _expr(entry['rhs'], entry['symbols']))
        assert verdict and verdict[0] == 'identity', (entry['id'], entry['lhs'], entry['rhs'])


def test_every_instance_is_true(kb):
    for entry in (e for e in kb['entries'] if e['kind'] == 'instance'):
        assert sp.simplify(_expr(entry['lhs'], {}) - _expr(entry['rhs'], {})) == 0, entry['id']


def test_core_concepts_for_the_pilot_domains_are_present(kb):
    concepts = {e['concept'].casefold(): e for e in kb['entries'] if e['kind'] == 'concept'}
    assert 'multiplication is a way to represent repeated addition.' == concepts['multiplication']['description'].casefold()
    for name in ('sine function', 'cosine function', 'pythagorean identity', 'arithmetic series', 'prime number',
                 'divisibility', 'nth partial sum'):
        assert name in concepts, name
    rules = {(e['lhs'], e['rhs']) for e in kb['entries'] if e['kind'] == 'identity'}
    assert ('sin(x)**2 + cos(x)**2', '1') in rules
    assert ('a*(b + c)', 'a*b + a*c') in rules
    assert any(lhs == 'tan(a + b)' and rhs.startswith('(tan(a) + tan(b))') for lhs, rhs in rules)


def test_book_derivations_are_kept_as_numbered_steps(kb):
    steps = [e for e in kb['entries'] if e['kind'] == 'identity' and e.get('derivation_step')]
    assert any(e['lhs'] == 'tan(a + b)' and e['derivation_step'] >= 4 for e in steps)


def test_kb_becomes_ingestible_documents(kb):
    documents = kb_documents(kb)
    assert documents and all(d.name.startswith('derive-') for d in documents)
    text = ' '.join(p for d in documents for p in d.paragraphs)
    assert 'y-value of the point on a unit circle' in text and 'Source: OpenStax' in text
