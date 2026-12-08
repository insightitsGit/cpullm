"""Regressions for the Frontier and Discovery Synthesis defects that the open-problems verification found
(docs/research/open-problems-frontier/VERIFICATION.md)."""
from cpu_llm.compound.claims import content_terms
from cpu_llm.compound.discovery.bridge import Vocabulary, diagnose
from cpu_llm.compound.discovery.candidates import Candidate
from cpu_llm.compound.discovery.synthesis import gate, objective_terms_of
from cpu_llm.frontier import distinctive, empty_term, run_frontier, same_thing, strength_gap


def rows_of(*texts):
    return [dict(document_id=f'doc{i}-p0001', chunk_text=text) for i, text in enumerate(texts, 1)]


def texts(receipt):
    return [h['text'] for h in receipt['hypotheses']]


# 1. Kind words do not scope a topic that names its subject.
def test_kind_words_do_not_scope_a_named_topic():
    assert distinctive(['collatz', 'conjecture']) == ['collatz']
    assert distinctive(['conjecture']) == ['conjecture']
    rows = rows_of('The parity conjecture implies the Legendre conjecture.',
                   'The Legendre conjecture implies the Andrica conjecture.',
                   'Collatz sequences obey cascade rules.',
                   'Cascade rules constrain stopping times.')
    receipt = run_frontier('Collatz conjecture', rows)
    assert receipt['focus_terms'] == ['collatz']
    assert not any('Legendre' in t or 'Andrica' in t for t in texts(receipt))


# 2. Accented names are one word for the claim tokenizer that Synthesis and the bridge use.
def test_accented_names_stay_whole():
    assert content_terms('Erdős–Straus conjecture')[:2] == ['erdo', 'strau']
    assert objective_terms_of('Erdős–Straus conjecture') == {'erdo', 'strau'}


# 3. A Frontier seed off the objective does not set the Synthesis population.
def test_off_topic_seed_is_quarantined():
    from cpu_llm.compound.claims import ClaimVerifier
    from cpu_llm.compound.discovery.synthesis import RelationIndex, Snapshot
    rows = rows_of('Hasse supports the Weil conjectures.')
    seed = Candidate(subjects=('Hasse',), predicate='supports', object='Legendre conjecture',
                     text='Hasse may support Legendre conjecture.', producer='frontier', pattern='direct')
    verdict, reasons = gate(seed, index=RelationIndex.build(rows), verifier=ClaimVerifier(Snapshot(rows)), seen=set(),
                            objective_terms=objective_terms_of('Collatz conjecture'))
    assert verdict == 'quarantined' and reasons == ["outside the objective's terms"]


# 4. The bridge does not call off-topic candidates adequate.
def test_bridge_diagnoses_topic_drift():
    from cpu_llm.compound.discovery.synthesis import Snapshot
    rows = rows_of('Collatz sequences obey cascade rules.')
    receipt = dict(status='hypotheses', returned=6, topic_match=dict(
        on_topic_share=0.0, focus_terms=['collatz', 'stopping'], drift_warning=dict(most_frequent_terms=[])))
    diag = diagnose(receipt, query='stopping time of the Collatz map', node='frontier', run_id='r',
                    objective='stopping time of the Collatz map', vocabulary=Vocabulary(Snapshot(rows)))
    assert diag.classification == 'topic_drift' and diag.repairable
    receipt['topic_match'] = dict(on_topic_share=1.0, focus_terms=['collatz'], drift_warning=None)
    assert diagnose(receipt, query='q', node='frontier', run_id='r', objective='q',
                    vocabulary=Vocabulary(Snapshot(rows))).classification == 'adequate'


# 5. A shared head noun alone does not join a chain.
def test_shared_head_is_not_sameness():
    assert not same_thing('goldbach weak conjecture for number', 'parity conjecture')
    assert not same_thing('distribution of largest eigenvalue', 'distribution of path')
    assert same_thing('forgetting', 'catastrophic forgetting')
    assert same_thing('distribution of loop erased random walk', 'distribution of reversal of loop erased')
    rows = rows_of('The generalized Riemann hypothesis implies the weak Goldbach conjecture.',
                   'The parity conjecture implies the Andrica conjecture.')
    receipt = run_frontier('Andrica conjecture', rows)
    assert not any('Goldbach' in t and 'Andrica' in t for t in texts(receipt))


# 6. C implies A and C implies B is phrased as two consequences, not as equivalence.
def test_common_ground_is_not_equivalence():
    rows = rows_of('The Riemann hypothesis supports the density hypothesis.',
                   'The Riemann hypothesis supports the Lindelof hypothesis.')
    receipt = run_frontier('Riemann hypothesis', rows)
    divergent = [t for t in texts(receipt) if 'follow from' in t]
    assert divergent and all('neither settles the other' in t for t in divergent)
    assert not any('stand or fall together' in t for t in texts(receipt))


# 7. A implies C and B implies C is phrased as two routes, not as a joint mechanism.
def test_two_sufficient_conditions_are_two_routes():
    rows = rows_of('The generalized Riemann hypothesis supports the weak Goldbach conjecture.',
                   'The Vinogradov theorem supports the weak Goldbach conjecture.')
    receipt = run_frontier('weak Goldbach conjecture', rows)
    joint = [t for t in texts(receipt) if 'Goldbach' in t and ' and ' in t.split(' may ')[0]]
    assert joint and all('separate routes' in t for t in joint)
    assert not any('each covering what the other leaves open' in t for t in texts(receipt))


# 8. A chain may not use the plain statement where the next premise needs the stronger one.
def test_strength_order_in_chains():
    assert strength_gap('riemann hypothesis', 'generalized riemann hypothesis')
    assert strength_gap('generalized riemann hypothesis', 'riemann hypothesis') is None
    assert strength_gap('weak goldbach conjecture', 'goldbach conjecture')
    rows = rows_of('The trace formula analogue supports the Riemann hypothesis.',
                   'The generalized Riemann hypothesis supports the weak Goldbach conjecture.')
    receipt = run_frontier('Riemann hypothesis', rows)
    assert receipt['candidates_rejected'].get('abductive:strength_order', 0) >= 1
    assert not any('Goldbach' in t for t in texts(receipt))
    # The other direction is valid: the generalized hypothesis gives the plain one.
    rows = rows_of('The trace formula analogue supports the generalized Riemann hypothesis.',
                   'The Riemann hypothesis supports the Lindelof hypothesis.')
    assert any('Lindelof' in t for t in texts(run_frontier('Riemann hypothesis', rows)))


# 9. Generic mathematical endpoints are dropped before ranking.
def test_generic_endpoints_are_dropped():
    for term in ('proof', 'strong bounds', 'quite sharp bounds', 'numerical evidence', 'standard conjectures',
                 'a weaker assumption', 'unsolved problems', 'rate'):
        assert empty_term(term), term
    for term in ('proof of the Riemann hypothesis', 'Riemann hypothesis', 'learning rate', 'Collatz problem',
                 'explicit estimates for prime counting functions'):
        assert not empty_term(term), term


# 5b. A bare generic noun joins nothing, even when both papers use the same word.
def test_bare_generic_term_joins_nothing():
    assert not same_thing('estimate', 'bias corrected mean estimate')
    assert not same_thing('rule', 'specific defined rule')
    rows = rows_of('Explicit zero-free regions for the Riemann zeta function constrain our estimates.',
                   'Our estimates cause quantum ergodicity for expander graphs.')
    receipt = run_frontier('Riemann zeta function', rows)
    assert not any('ergodicity' in t for t in texts(receipt))


# 9b. A sentence fragment is not a term, even in a seed.
def test_sentence_fragment_is_not_a_term():
    from cpu_llm.compound.claims import ClaimVerifier
    from cpu_llm.compound.discovery.synthesis import RelationIndex, Snapshot
    rows = rows_of('The Riemann hypothesis has various weaker consequences.')
    fragment = ('various weaker consequences as well; one is the Lindelof hypothesis on the rate of growth of the zeta '
                'function on the critical line')
    seed = Candidate(subjects=('been verified to hold for the first ten trillion zeros',), predicate='relates_to',
                     object=fragment, text='Prototype a shared interface.', producer='invention', pattern='design')
    verdict, reasons = gate(seed, index=RelationIndex.build(rows), verifier=ClaimVerifier(Snapshot(rows)), seen=set(),
                            objective_terms={'riemann'})
    assert verdict == 'rejected'


# 7b. A logical premise and a causal premise on one conclusion are two routes, not a compounding mechanism.
def test_mixed_logical_and_causal_premises_are_two_routes():
    rows = rows_of('The generalized Riemann hypothesis supports the weak Goldbach conjecture.',
                   'The circle method estimate causes the weak Goldbach conjecture.')
    receipt = run_frontier('weak Goldbach conjecture', rows)
    assert not any('compound' in t for t in texts(receipt))
    assert empty_term('error') and not empty_term('error term in the prime number theorem')


# 4b. Bridge repairs keep the objective: no kind-word-only queries, no noise words, no off-objective candidates.
def test_bridge_repairs_keep_the_objective():
    from cpu_llm.compound.discovery.bridge import (DiscoveryDiagnostic, QueryRepairProposal, run_bridge,
                                                   validate_proposal)
    from cpu_llm.compound.discovery.synthesis import Snapshot
    rows = rows_of('Collatz sequences obey cascade rules.', 'The parity conjecture supports the Legendre conjecture.')
    vocabulary = Vocabulary(Snapshot(rows))
    diag = DiscoveryDiagnostic(run_id='r', objective_id='o', snapshot_id='s', node='frontier',
                               attempted_query='Collatz conjecture', status='shortage', candidate_counts={},
                               rejection_reasons={}, topic_coverage={}, missing_terms=[])
    make = lambda text: QueryRepairProposal(query_id='q', parent_attempt_id=diag.attempt_id,  # noqa: E731
                                            target_node='frontier', query_text=text,
                                            repair_strategy='decomposition', rationale='r')
    assert validate_proposal(make('conjecture'), diag=diag, objective='Collatz conjecture', vocabulary=vocabulary,
                             tried=set()) == (None, 'only kind words')
    assert validate_proposal(make('Collatz'), diag=diag, objective='Collatz conjecture', vocabulary=vocabulary,
                             tried=set())[1] == 'valid'
    off = Candidate(subjects=('parity conjecture',), predicate='supports', object='Legendre conjecture',
                    text='t', producer='frontier', pattern='direct')
    on = Candidate(subjects=('cascade rules',), predicate='constrains', object='Collatz sequences',
                   text='u', producer='frontier', pattern='direct')
    calls = []

    def produce(query):
        calls.append(query)
        if len(calls) == 1:
            return [], dict(status='shortage', returned=0, scoped_edges=1, candidates_rejected={'x': 1})
        return [off, on], dict(status='hypotheses', returned=2)
    result = run_bridge('Collatz conjecture', rows, produce=produce)
    assert 'conjecture' not in calls[1:]
    assert [c['object'] for c in result['candidates']] == ['Collatz sequences']
