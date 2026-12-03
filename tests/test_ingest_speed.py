from types import SimpleNamespace

import numpy as np


def test_catalog_chunks_encode_in_length_order_and_return_in_source_order(monkeypatch):
    import cpu_llm.word_taxonomy as word_taxonomy
    from cpu_llm.retrieval import VectorPrismIndex

    batches, written = [], []

    def encode_texts(texts):
        batches.append([len(t) for t in texts])
        return np.array([[float(len(t)), 1.0] for t in texts])

    monkeypatch.setattr(word_taxonomy, 'write_stamped_tensor', lambda db, i, t, v: written.append((i, v[0])))
    index = object.__new__(VectorPrismIndex)
    index.db = SimpleNamespace()
    index.pipeline = SimpleNamespace(encode_texts=encode_texts)
    lengths = [500 if i % 7 == 0 else 20 + i for i in range(70)]
    chunks = [(f'd-p{i:04d}', 'x' * n) for i, n in enumerate(lengths)]
    for workers in (1, 2):
        batches.clear(); written.clear()
        vectors = index.save_catalog_chunks(chunks, encoder_workers=workers)
        assert [v[0] for v in vectors] == lengths                          # source order, own vector
        assert [i for i, _ in written] == [i for i, _ in chunks]
        assert all(b == sorted(b) for b in batches) and max(batches[0]) < 500   # long chunks batched together


def test_relation_hands_reuse_the_adjacency_for_one_edge_list():
    from cpu_llm import relations
    from cpu_llm.relations import relation_hands

    Edge = relations.GraphEdge
    edges = [Edge('a', 'b', 'rule', 1.0), Edge('b', 'c', 'rule', 1.0)]
    assert relation_hands(edges, ['a']) == {1: ['b'], 2: ['c'], 3: []}
    cached = relations._ADJACENCY
    assert relation_hands(edges, ['c'])[1] == ['b'] and relations._ADJACENCY is cached
    edges.append(Edge('c', 'd', 'rule', 1.0))                              # a length change rebuilds
    assert relation_hands(edges, ['a'])[3] == ['d']
    other = [Edge('x', 'y', 'rule', 1.0)]
    assert relation_hands(other, ['x'])[1] == ['y'] and relation_hands(edges, ['d'])[1] == ['c']
