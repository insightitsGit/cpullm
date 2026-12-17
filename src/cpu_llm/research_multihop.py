"""Experimental request-local evidence selection; not a production route."""
from collections import defaultdict, deque
from cpu_llm.inference import PreparedInference, _family


def _bounded_rows(rows, scope):
    from cpu_llm.access import source_allowed
    result = []
    chars = 0
    for row in rows:
        if not source_allowed(row['document_id'], scope):
            continue
        chars += len(row['chunk_text'])
        if len(result) >= 10000 or chars > 8_000_000:
            raise ValueError('Research snapshot exceeds resource limit')
        result.append(row)
    return result


def explore_inference(rows, request, *, scope=None, snapshot=None):
    """Select the entire endpoint-connected component of supported predicates.

    Preserve negative facts and original chunks. Do not equate lexical labels
    with resolved identities. Results are scoped to the selected subset.
    """
    prepared = PreparedInference(_bounded_rows(rows, scope), scope=scope, snapshot=snapshot)
    if len(prepared.facts) > 50000:
        raise ValueError('Research inference graph exceeds edge limit')
    family = _family(request.relation)
    adjacency = defaultdict(list)
    for fact in prepared.facts:
        if fact["relation"] in family:
            for endpoint in {fact["subject"], fact["object"]}:
                adjacency[endpoint].append(fact)
    queue = deque([request.subject, request.object])
    seen = set()
    ids = set()
    while queue:
        endpoint = queue.popleft()
        if endpoint in seen:
            continue
        seen.add(endpoint)
        for fact in adjacency[endpoint]:
            ids.add(fact["source"]["document_id"])
            for other in (fact["subject"], fact["object"]):
                if other not in seen:
                    queue.append(other)
    selected = [row for row in prepared.rows if row["document_id"] in ids]
    result = PreparedInference(selected, scope=scope, snapshot=snapshot).deduce(request)
    return dict(result=result, selected_ids=sorted(ids),
                snapshot_rows=len(prepared.rows), selected_rows=len(selected),
                evidence_scope="lexical_connected_subset",
                identity_resolution="exact_normalized_labels",
                learned_channels_used=False)


def explore_symbolic(rows, request, *, scope=None, snapshot=None,
                     encode_texts=None, enabled_channels=None, thresholds=None,
                     causal_matrix=None):
    """Use existing cycle graph edge construction for candidate discovery.

    Symbolic channels nominate original chunks only; inference independently
    extracts and verifies predicates. Optional calibrated vector scores nominate evidence; aliases are not merged.
    """
    from cpu_llm.knowledge_graph import extract_facts
    from cpu_llm.cycle_exploration import edge_record, key
    prepared = PreparedInference(_bounded_rows(rows, scope), scope=scope, snapshot=snapshot)
    from cpu_llm.connection_channels import evaluate_connection
    facts = [fact for row in prepared.rows for fact in
             extract_facts(row['document_id'], row['chunk_text'])]
    if len(facts) > 50000:
        raise ValueError('Research graph exceeds edge limit')
    endpoints = sorted({v for f in facts for v in (f.subject, f.object)})
    vectors = {}
    if encode_texts is not None:
        for start in range(0, len(endpoints), 64):
            batch = endpoints[start:start+64]
            encoded = list(encode_texts(batch))
            if len(encoded) != len(batch):
                raise ValueError('Endpoint encoder returned wrong vector count')
            vectors.update(zip(batch, encoded))
    evaluated = 0
    adjacency = defaultdict(list)
    for fact in facts:
        edge = edge_record(fact)
        if encode_texts is not None:
            edge['channels'] = evaluate_connection(fact, enabled_channels=enabled_channels,
                thresholds=thresholds, causal_matrix=causal_matrix,
                left_tensor=vectors[fact.subject], right_tensor=vectors[fact.object])
            evaluated += sum(c['vector_match'] is not None for c in edge['channels']['channels'].values())
        channels = edge["channels"]
        if not channels["epistemic"]["source_supported"]:
            continue
        if not any(c['symbolic_supported'] or c['vector_match'] is True for c in channels['channels'].values()):
            continue
        adjacency[edge["source"]].append(edge)
        adjacency[edge["target"]].append(edge)
    queue = deque([key(request.subject), key(request.object)])
    seen, candidates = set(), set()
    while queue:
        node = queue.popleft()
        if node in seen:
            continue
        seen.add(node)
        for edge in adjacency[node]:
            candidates.add(edge["document_id"])
            for endpoint in (edge["source"], edge["target"]):
                if endpoint not in seen:
                    queue.append(endpoint)
    # Never discard negative or other inference predicates simply because the
    # graph extractor cannot represent them. Union with the inference component.
    base = explore_inference(prepared.rows, request, scope=scope, snapshot=snapshot)
    ids = candidates.union(base["selected_ids"])
    selected = [row for row in prepared.rows if row["document_id"] in ids]
    receipt = PreparedInference(selected, scope=scope, snapshot=snapshot).deduce(request)
    return dict(result=receipt, selected_ids=sorted(ids),
                symbolic_candidate_ids=sorted(candidates),
                snapshot_rows=len(prepared.rows), selected_rows=len(selected),
                evidence_scope="lexical_connected_subset",
                identity_resolution="exact_normalized_labels",
                learned_channels_used=bool(evaluated), calibrated_channel_evaluations=evaluated)
