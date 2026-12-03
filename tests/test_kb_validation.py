from cpu_llm.kb_validation import chunk_issues, citation_warnings, repair_text, validate_chunks, vocabulary

CLEAN = ('Replay of stored examples reduces catastrophic forgetting in sequential training. Regularization of '
         'important weights during fine-tuning also reduces catastrophic forgetting, and knowledge distillation '
         'preserves knowledge.')
BROKEN = ('The kno wledge of earlier tasks is lost under fine-tuni ng, and catas- trophic forgetting follows; a '
          'na¨ıve learner forgets. Prior knowledge helps; fine-tuning and catastrophic forgetting are linked.')
REFERENCES = ' '.join(f'[{i}] A. Author, B. Writer et al. Paper {i}. In Proceedings of the Conference on Learning, '
                      f'pp. {i}-{i + 9}, 20{10 + i}.' for i in range(1, 8))
TABLE = 'Method | 12.3 ± 0.4 | 45.6 ± 1.2 | 78.9 ± 0.3 | 10.1 ± 0.2 | 33.3 ± 0.9 | 41.0 ± 2.2 |'
OFF = 'Bellman optimality equations describe value functions for reinforcement learning agents over many states.'


def rows():
    return [dict(document_id='paper-a-p0001', chunk_text=CLEAN), dict(document_id='paper-a-p0002', chunk_text=CLEAN + ' Replay helps.'),
            dict(document_id='paper-b-p0001', chunk_text=BROKEN), dict(document_id='paper-b-p0002', chunk_text=REFERENCES),
            dict(document_id='paper-b-p0003', chunk_text=TABLE), dict(document_id='paper-c-p0001', chunk_text=OFF),
            dict(document_id='paper-d-p0001', chunk_text=CLEAN)]


def test_chunk_checks_find_extraction_damage_and_noise_but_not_clean_prose():
    vocab = vocabulary(r['chunk_text'] for r in rows())
    assert chunk_issues(CLEAN, vocab) == {}
    issues = chunk_issues(BROKEN, vocab)
    assert {'split_words', 'hyphen_breaks', 'spacing_diacritics'} <= set(issues)
    assert 'kno wledge' in issues['split_words'] and 'tuni ng' in issues['split_words']
    assert 'reference_list' in chunk_issues(REFERENCES, vocab)
    assert 'symbol_noise' in chunk_issues(TABLE, vocab)
    assert chunk_issues('A hat over a symbol: the estimate ˆx is unbiased, and the knowledge of earlier tasks holds '
                        'under replay.', vocab) == {}
    assert 'merged_words' in chunk_issues('SA-SFTconsistently mitigates forgetting.', vocab)


def test_repair_joins_only_breaks_the_corpus_attests():
    vocab = vocabulary(r['chunk_text'] for r in rows())
    text, count = repair_text(BROKEN, vocab)
    assert 'knowledge of earlier' in text and 'catastrophic forgetting follows' in text and 'naive' in text
    assert count >= 3
    untouched, none = repair_text('The ab cd effect is real.', vocab)
    assert untouched == 'The ab cd effect is real.' and none == 0


def test_report_grades_documents_and_never_writes():
    report = validate_chunks(rows(), topic='catastrophic forgetting')
    assert report['schema'] == 'kb-validation-v1' and report['writes'] is False
    by_doc = {d['document']: d for d in report['documents']}
    assert by_doc['paper-a']['verdict'] == 'ok' and by_doc['paper-a']['relations'] >= 1
    assert by_doc['paper-c']['verdict'] == 'exclude_suggested' and 'never mentions the topic' in by_doc['paper-c']['reasons']
    assert by_doc['paper-b']['verdict'] == 'exclude_suggested'          # references and a table: mostly noise
    assert by_doc['paper-d']['issues'].get('duplicate') == 1
    assert report['grade'] in 'ABCD' and report['advice']
    assert report['engine_readiness']['relations'] >= 1
    assert validate_chunks(rows(), extract=False)['engine_readiness']['relations'] is None


def test_citation_warnings_mark_hypotheses_built_on_damaged_chunks():
    hypotheses = [dict(citations=[dict(document_id='paper-b-p0003')]), dict(citations=[dict(document_id='paper-a-p0001')])]
    summary = citation_warnings(hypotheses, rows())
    assert hypotheses[0]['source_warnings'] == ['paper-b-p0003: symbol_noise'] and 'source_warnings' not in hypotheses[1]
    assert summary['flagged_hypotheses'] == 1 and summary['by_issue'] == {'symbol_noise': 1}


def test_appliance_ingest_repair_and_validate_kb(tmp_path):
    import os
    import uuid

    import pytest
    psycopg = pytest.importorskip('psycopg')
    dsn = os.environ.get('VECTORPRISM_PG_DSN', 'postgresql://vectorprism:vectorprism@localhost:5433/vectorprism')
    try:
        psycopg.connect(dsn, connect_timeout=2).close()
    except Exception:
        pytest.skip('PostgreSQL with pgvector is not reachable')
    os.environ.setdefault('VECTORPRISM_PG_DSN', dsn)
    from cpu_llm.pipeline import Appliance

    (tmp_path / 'clean.txt').write_text(CLEAN + '\n\n' + CLEAN.replace('Replay', 'Rehearsal'), encoding='utf-8')
    (tmp_path / 'broken.txt').write_text(BROKEN, encoding='utf-8')
    with Appliance(namespace='kbval_' + uuid.uuid4().hex[:8], state_dir=tmp_path / 'state') as app:
        with pytest.raises(ValueError, match='validate'):
            app.ingest(tmp_path / 'clean.txt', validate='always')
        assert 'validation' not in app.ingest(tmp_path / 'clean.txt')               # default: unchanged result
        stored = app.ingest(tmp_path / 'broken.txt', validate='report')
        assert stored['validation']['repairs_applied'] == 0 and stored['validation']['issues']
        report = app.validate_kb('catastrophic forgetting')
        assert report['documents_checked'] == 2 and report['writes'] is False and report['grade'] in 'ABCD'
        assert any(d['issues'].get('split_words') for d in report['documents'])
        # Repair needs the attesting text in the same call: re-ingest the folder.
        repaired = app.ingest(tmp_path, validate='repair')
        assert repaired['validation']['repairs_applied'] >= 3
        rows, _ = app.index.strict_source_rows(None)
        broken_text = ' '.join(r['chunk_text'] for r in rows if r['document_id'].startswith('broken'))
        assert 'knowledge of earlier' in broken_text and 'kno wledge' not in broken_text
        assert app.validate_kb(source='clean')['documents_checked'] == 1
