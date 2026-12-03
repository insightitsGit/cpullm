"""The Derive knowledge base re-checks clean, and the defects the audit found stay fixed."""
from math import gcd

import pytest

from cpu_llm.derive_kb import audit_kb, load_kb
from cpu_llm.derive_node import derive, load_rules


@pytest.fixture(scope='module')
def kb():
    return load_kb()


def test_every_entry_rechecks_and_the_audit_is_clean(kb):
    report = audit_kb(kb)
    assert report['ok'], report['problems']
    assert report['counts']['rechecked'] >= 120
    # Formulas shown in tables or display equations cite the formula itself, labelled as such.
    assert report['counts']['formula_only'] == sum(e.get('quote_status') == 'formula_only' for e in kb['entries'])


def test_conditional_power_rules_are_not_used_and_false_statements_are_refuted(kb):
    entries = {e['id']: e for e in kb['entries']}
    assert entries['openstax-1e-0153']['conditions'] and entries['openstax-1e-0154']['conditions']
    assert not {r.id for r in load_rules(kb)} & {'openstax-1e-0153', 'openstax-1e-0154', 'openstax-1e-0006'}
    # Previously published as derived_approximate: false for negative a.
    for statement in ('Show sqrt(a**2) = a', 'Show (a*b)**(1/2) = a**(1/2)*b**(1/2)'):
        receipt = derive(statement, kb=kb, seconds=5)
        assert receipt['status'] == 'refuted', receipt
        assert any(value.startswith('-') for value in receipt['counterexample']['at'].values())
    assert derive('Show tan(a/2) = sin(a)/(cos(a) + 1)', kb=kb, seconds=10)['status'] in ('derived',
                                                                                          'derived_approximate')


def test_concept_names_are_terms_and_keep_the_extracted_text(kb):
    renamed = [e for e in kb['entries'] if e.get('concept_raw')]
    assert len(renamed) >= 20
    assert all(len(e['concept']) <= 60 and 'cells' not in e['concept'] for e in renamed)
    assert {'Pythagorean identities', 'Reciprocal identities', 'Even-odd identities'} <= {e['concept'] for e in renamed}


def test_quadratic_residues(kb):
    assert derive('Show 121 is a quadratic residue mod 840', kb=kb)['steps'][0]['before'] == '11**2'
    assert derive('Show 2 is a quadratic non-residue mod 5', kb=kb)['status'] == 'derived'
    assert derive('Show 2 is a quadratic residue mod 5', kb=kb)['status'] == 'refuted'
    assert derive('Show 1 is not a quadratic residue mod 840', kb=kb)['status'] == 'refuted'
    # The classes the Erdős–Straus families leave open are exactly the squares of the units mod 840.
    assert sorted({u * u % 840 for u in range(840) if gcd(u, 840) == 1}) == [1, 121, 169, 289, 361, 529]
    for r in (1, 121, 169, 289, 361, 529):
        assert derive(f'Show {r} is a quadratic residue mod 840', kb=kb)['status'] == 'derived'


def test_curated_number_theory_entries_are_labelled(kb):
    curated = {e['id']: e for e in kb['curated']}
    for entry_id in ('curated-unit-fraction', 'curated-egyptian-fraction', 'curated-quadratic-residue',
                     'curated-egyptian-multiples', 'curated-mordell-obstruction'):
        entry = curated[entry_id]
        assert entry['origin'] == 'curated' and entry['source']['quote'] is None and entry['source']['licence'] is None
    assert 'not re-proved' in curated['curated-mordell-obstruction']['note']
