"""Term relations written at ingest, and semantic reframing by deduction, abduction and induction."""
import math
from types import SimpleNamespace

from cpu_llm.term_relations import (RelationTable, base_table, extract_relations, load_table, merge_chunks,
                                    phrase)
from cpu_llm.semantic_reframe import (abduce, check_frame, collatz_drift, deduce, frames, induce, negate, proof,
                                      reframe, verify)


def test_relations_are_extracted_with_their_chunk():
    rows = extract_relations('doc:1', 'An even number is equivalent to a number divisible by 2. '
                                      'If a nontrivial cycle exists, then the Collatz conjecture is false. '
                                      'The Collatz map is conjugate to the binary shift map (Lagarias, 1985). '
                                      'The castle is a building with three towers.')
    math_rows = {(r.subject, r.relation, r.object) for r in rows if r.kind == 'math'}
    assert ('even number', 'equivalent', 'number divisible by 2') in math_rows
    assert ('nontrivial cycle exists', 'implies', 'collatz conjecture is false') in math_rows
    assert ('collatz map', 'conjugate', 'binary shift map') in math_rows          # citation stripped
    assert not any('castle' in s for s, _, _ in math_rows)                         # not mathematical
    assert all(r.source == 'doc:1' and r.span for r in rows)
    assert any(r.kind == 'word' and r.relation == 'cooccurs' for r in rows)
    assert phrase('The statement that every prime is odd.') == 'every prime is odd'


def test_the_ingest_hook_appends_once_per_chunk(tmp_path):
    from cpu_llm.pipeline import _term_relations
    appliance = SimpleNamespace(term_relations_path=tmp_path / 'term_relations.json')
    chunks = [('a', 'Halving is the inverse of doubling.'), ('b', 'Halving is the inverse of doubling.')]
    assert _term_relations(appliance, chunks) == 4      # inverse_of and cooccurs, once per source chunk
    assert _term_relations(appliance, chunks) == 0                  # idempotent
    table = load_table(appliance.term_relations_path)
    assert {r.source for r in table.rows} == {'a', 'b'}
    assert merge_chunks(tmp_path / 'other.json', []) == 0 and (tmp_path / 'other.json').exists()


def test_the_ingest_hook_keeps_the_table_open_and_defers_the_write(tmp_path, monkeypatch):
    import cpu_llm.term_relations as tr
    from cpu_llm.term_relations import flush_table
    path = tmp_path / 'term_relations.json'
    reads = []
    real = tr.load_table
    monkeypatch.setattr(tr, 'load_table', lambda p: reads.append(p) or real(p))
    for n in range(5):                                          # one read for many documents, not one per document
        merge_chunks(path, [(f'd{n}', 'Halving is the inverse of doubling.')])
    assert len(reads) == 1 and {r.source for r in real(path).rows} == {f'd{n}' for n in range(5)}
    assert merge_chunks(path, [('late', 'Halving is the inverse of doubling.')], save=False) > 0
    assert 'late' not in {r.source for r in real(path).rows}    # deferred
    flush_table(path)
    assert 'late' in {r.source for r in real(path).rows}
    tr.save_table(path, RelationTable())                        # changed by someone else: read again
    merge_chunks(path, [])
    assert len(reads) == 2 and real(path).rows == []


def test_the_base_table_holds_kb_identities_and_the_primer():
    table = base_table()
    assert any(r.relation == 'equals' and r.status == 'checked' and r.source.startswith('derive-kb:')
               for r in table.rows)
    assert any(r.source.startswith('primer:') and r.relation == 'equivalent' for r in table.rows)
    assert any(r.source.startswith('wikitext:') for r in table.rows)


def test_every_deduced_relation_replays_and_a_tampered_one_does_not():
    table = base_table()
    closure = deduce(table)
    assert closure['steps'] and all(verify(closure, sid, table) for sid in closure['steps'])
    derived = next(s for s in closure['steps'].values() if s['rule'] == 'equivalent.substitution.v1')
    tampered = dict(closure, steps=dict(closure['steps']))
    tampered['steps'][derived['id']] = dict(derived, object='every integer is prime')
    assert not verify(tampered, derived['id'], table)
    assert verify(closure, derived['id'], table)
    assert negate('nontrivial cycle exists') == 'no nontrivial cycle'
    assert negate('collatz conjecture is false') == 'collatz conjecture'


def test_goldbach_frames_are_deduced_and_checked():
    receipt = reframe('Prove the Goldbach conjecture')
    by_frame = {f['frame']: f for f in receipt['frames']}
    symmetric = by_frame['every integer greater than 1 is the symmetric prime pair around n']
    assert symmetric['status'] == 'deduced' and symmetric['kind'] == 'reformulation'
    assert [p['rule'] for p in symmetric['proof']][-1] == 'equivalent.substitution.v1'
    assert symmetric['check']['status'] == 'agrees_on_range'
    assert symmetric['check']['parts'][0]['bridge'] == dict(statement='Show (n - d) + (n + d) = 2*n',
                                                           status='derived')
    route = by_frame['weak goldbach conjecture is false']
    assert route['kind'] == 'refutation_route' and route['check']['status'] == 'no_witness_on_range'
    assert all(f['replayed'] for f in receipt['frames'])


def test_collatz_frames_and_the_finite_range_limit():
    receipt = reframe('Prove the Collatz conjecture')
    by_frame = {f['frame']: f for f in receipt['frames']}
    assert by_frame['every positive integer lies in the backward tree of 1']['check']['status'] == 'agrees_on_range'
    assert by_frame['no unbounded trajectory']['check']['status'] == 'not_checkable_on_a_finite_range'
    assert by_frame['no nontrivial cycle']['status'] == 'deduced'           # contrapositive of a stated route
    assert by_frame['binary shift map']['kind'] == 'related_map'
    assert receipt['word_hands'][1]


def test_abduction_tests_the_hypothesis_it_proposes():
    closure = deduce(base_table())
    drift = collatz_drift(20_000)
    [item] = abduce(closure, drift['observation'], dict(collatz_drift=drift['value']))
    assert item['hypothesis'] == 'random walk with negative drift' and item['status'] == 'hypothesis'
    assert item['test']['relative_error'] < 0.01
    assert abduce(closure, 'the moon is made of cheese', {}) == []


def test_induction_prefers_the_law_that_predicts_held_out_points():
    xs = [1000 * i for i in range(2, 30)]
    ys = [3.0 * x / math.log(x) ** 2 for x in xs]
    fits = induce(xs, ys, laws=('power', 'n_over_log2'))
    assert fits[0]['law'] == 'n_over_log2' and fits[0]['held_out_error'] < 1e-6
    assert all(f['status'] == 'generalization' for f in fits)


def test_the_model_sees_frames_only_for_open_problems_and_only_from_the_public_table():
    from cpu_llm.derive_assist import request_task
    from cpu_llm.derive_kb import load_kb
    kb = load_kb()
    task = request_task('Prove the Goldbach conjecture', dict(status='needs_clarification'), kb=kb,
                        round_number=1, failures=[])
    assert task['frames'] and all(set(f) == {'kind', 'frame', 'status', 'check'} for f in task['frames'])
    assert request_task('Show 3*k + 3 is divisible by 3', dict(status='incomplete'), kb=kb, round_number=1,
                        failures=[])['frames'] == []
    assert check_frame('the moon')['status'] == 'no_computable_form'
    assert RelationTable().cooccurrence()[2] == 1


def test_corpus_noise_regressions():
    from cpu_llm.semantic_reframe import check_frame
    from cpu_llm.term_relations import phrase
    # a relative clause is part of the term: "number whose last binary digit is 0" is not "number"
    [row] = [r for r in extract_relations('x', 'An even number is equivalent to a number whose last binary digit is 0.')
             if r.kind == 'math']
    assert row.object == 'number whose last binary digit is 0'
    # an alias inside a clause keeps only the named term
    [row] = [r for r in extract_relations('x', 'The present work focuses on the study of the renowned Collatz '
                                               'conjecture, also known as the 3x+1 problem.') if r.kind == 'math']
    assert (row.subject, row.object) == ('collatz conjecture', '3x+1 problem')
    assert phrase('(1 0) and (0 1) are the only parity cycles (1 and 2', head=True).endswith('parity cycles')
    # a frame that drops "even" is not the Goldbach statement, so the Goldbach check does not apply
    assert check_frame('every number greater than 2 is a sum of two primes')['status'] == 'no_computable_form'
    assert check_frame('every even number greater than 2 is a sum of two primes')['status'] == 'agrees_on_range'


def test_substitution_needs_a_whole_constituent():
    from cpu_llm.term_relations import RelationTable, TermRelation
    table = RelationTable([
        TermRelation('odd goldbach conjecture', 'equivalent', 'weak goldbach conjecture', 'math', 's1', '', 't'),
        TermRelation('goldbach conjecture', 'equivalent', 'every even number greater than 2 is a sum of two primes',
                     'math', 's2', '', 't')])
    closure = deduce(table)
    assert not any('odd every' in s['object'] for s in closure['steps'].values())


def test_riemann_hypothesis_equivalents_are_checked_on_a_range():
    from cpu_llm.semantic_reframe import check_lagarias, check_robin, check_schoenfeld, problem_term
    assert problem_term('Prove the Riemann hypothesis') == 'riemann hypothesis'
    robin = check_robin(20_000)
    assert robin['agree'] and robin['exceptions_at_or_below_5040'][-1] == 5040    # the known exceptions are found
    assert len(robin['exceptions_at_or_below_5040']) == 26
    assert check_lagarias(20_000)['agree'] and check_schoenfeld(50_000)['agree']
    receipt = reframe('Prove the Riemann hypothesis')
    by_frame = {f['frame']: f for f in receipt['frames']}
    robin_frame = by_frame['sum of divisors of n is less than exp(gamma) n log log n for every n greater than 5040']
    assert robin_frame['kind'] == 'reformulation' and robin_frame['check']['status'] == 'agrees_on_range'
    assert by_frame['n greater than 5040 with sum of divisors at least exp(gamma) n log log n exists'][
        'check']['status'] == 'no_witness_on_range'
    assert by_frame['hilbert-pólya conjecture']['kind'] == 'sufficient_condition'
    assert by_frame['generalized riemann hypothesis']['kind'] == 'generalization'


def test_zeta_zeros_and_their_spacings():
    import pytest
    from cpu_llm.semantic_reframe import KNOWN_ZEROS, check_critical_line, zero_spacings, zeta_zeros
    zeros = zeta_zeros(100)
    assert len(zeros) == 29 and all(abs(z - k) < 1e-2 for z, k in zip(zeros, KNOWN_ZEROS))
    spacing = zero_spacings(10_000.0, 11_000.0)
    assert 0.1 < spacing['value'] < 0.25                    # GUE-like (0.178), far from Poisson (1)
    pytest.importorskip('mpmath')
    assert check_critical_line(200.0)['agree']


def test_a_shared_name_does_not_make_a_related_map():
    from cpu_llm.term_relations import RelationTable, TermRelation
    rows = [TermRelation('riemann hypothesis', 'equivalent', 'every nontrivial zero lies on the critical line',
                         'math', 's', '', 't')]
    rows += [TermRelation(f'riemann surface {i}', 'is_a', 'complex manifold', 'math', f's{i}', '', 't')
             for i in range(50)]
    receipt = reframe('Prove the Riemann hypothesis', table=RelationTable(rows), check=False)
    assert not [f for f in receipt['frames'] if f['kind'] == 'related_map']


def test_erdos_straus_frames_checks_and_solution_counts():
    from cpu_llm.semantic_reframe import check_es_mod24, check_es_mod840, es_solution_count
    assert [es_solution_count(n) for n in range(2, 16)] == [1, 3, 3, 2, 8, 7, 10, 6, 12, 9, 21, 4, 17, 39]  # A192787
    assert check_es_mod24(20_000)['agree'] and check_es_mod840(50_000)['agree']
    receipt = reframe('Prove the Erdős–Straus conjecture')
    by_frame = {f['frame']: f for f in receipt['frames']}
    mordell = by_frame['4/p is a sum of three unit fractions for every prime p that is a square modulo 840']
    assert mordell['kind'] == 'reformulation' and mordell['check']['status'] == 'agrees_on_range'
    assert by_frame['prime p with no representation of 4/p as a sum of three unit fractions exists'][
        'check']['status'] == 'no_witness_on_range'


def test_collatz_and_goldbach_second_pass():
    from cpu_llm.semantic_reframe import _goldbach_all, check_ternary_goldbach, collatz_stopping_slope
    r, _ = _goldbach_all(10)
    assert list(r[2:8]) == [1, 1, 1, 2, 1, 2]                  # r(4) .. r(14)
    assert check_ternary_goldbach(5_000)['agree']
    slope = collatz_stopping_slope(200_000, windows=6)['slope']
    assert abs(slope - 2 / math.log(4 / 3)) / (2 / math.log(4 / 3)) < 0.1      # the random-walk prediction
    receipt = reframe('Prove the Goldbach conjecture')
    by_frame = {f['frame']: f for f in receipt['frames']}
    assert by_frame['every integer greater than 5 is a sum of three primes']['check']['status'] == 'agrees_on_range'


def test_abduction_keeps_the_closest_prediction_per_hypothesis():
    closure = deduce(base_table())
    found = abduce(closure, 'number of goldbach representations grows', dict(goldbach_ratio=0.97))
    assert len([a for a in found if a['hypothesis'] == 'hardy-littlewood estimate']) == 1


def _proposal_table():
    from cpu_llm.term_relations import RelationTable, TermRelation
    rows = [TermRelation('riemann hypothesis', 'equivalent', 'every nontrivial zero lies on the critical line',
                         'math', 'primer:rh', 'span', 't'),
            TermRelation('random matrix theory', 'predicts',
                         'spacings between zeros of the zeta function follow the gue distribution', 'math',
                         'primer:rh', 'span', 't'),
            TermRelation('gue distribution of level spacings', 'is_a', 'signature of quantum chaos', 'math',
                         'arxiv_cross:1', 'In quantum chaos the GUE distribution of level spacings is a signature.', 't'),
            TermRelation('goldbach riemann conjecture', 'is_a', 'famous problem', 'math', 'wiki_math:2', 'x', 't')]
    rows += [TermRelation(f'function number {i}', 'is_a', f'set {i}', 'math', f'wiki_math:{i}', '', 't')
             for i in range(30)]
    return RelationTable(rows)


def test_proposals_find_a_cross_field_analogy_and_never_promote_it():
    table = _proposal_table()
    before = len(table.rows)
    receipt = reframe('Prove the Riemann hypothesis', table=table, check=False,
                      observations={'spacings between zeros of the zeta function': {'zeta_spacing_variance': 0.17}})
    [found] = [p for p in receipt['proposals'] if p['analog'] == 'gue distribution of level spacings']
    assert found['status'] == 'proposed' and found['field'] == 'arxiv_cross' and found['anchor_kind'] == 'abduction'
    assert {'gue', 'distribution', 'spacing'} <= set(found['shared'])
    assert found['proposal'].startswith('is_a(spacings between zeros') and 'arxiv_cross:1' in found['sources']
    assert len(table.rows) == before                                   # no automatic promotion
    assert not any(p['analog'] == 'goldbach riemann conjecture' for p in receipt['proposals'])  # names only


def test_summary_marks_proposals_as_proposed():
    from cpu_llm.semantic_reframe import summary
    receipt = reframe('Prove the Riemann hypothesis', table=_proposal_table(), check=False,
                      observations={'spacings between zeros of the zeta function': {'zeta_spacing_variance': 0.17}})
    assert [s for s in summary(receipt) if s['status'] == 'proposed']


def test_analogy_tests_give_proposals_a_computable_form():
    from cpu_llm import analogy_tests as a
    assert a.ihara_poles(a.petersen())['ramanujan'] and a.ihara_poles(a.petersen())['graph_rh']
    off = a.ihara_poles(a.bottleneck())
    assert not off['ramanujan'] and not off['graph_rh'] and off['poles_off_line'] >= 1    # both directions
    graph = a.random_regular(60, 5, seed=3)
    assert set(graph.sum(axis=1)) == {5.0} and graph.trace() == 0 and (graph == graph.T).all()
    assert all(a.transducer_step(n) == (n // 2 if n % 2 == 0 else (3 * n + 1) // 2) for n in range(1, 3000))
    found = a.symmetry_class(0.167, n=200, samples=6)
    assert found['closer'] == 'GUE' and found['operators']['GOE']['variance'] > 0.24


def test_a_proposal_carries_its_test():
    from cpu_llm.semantic_proposals import attach_tests
    found = [dict(anchor='riemann zeta function', analog='ihara zeta function',
                  field_relation='is_a(ihara zeta function, zeta function associated with a finite graph)')]
    attach_tests(found, dict(term='riemann hypothesis', abduction=[]))
    assert found[0]['test']['name'] == 'ihara_graph_rh' and found[0]['test']['status'] == 'supported_on_range'
