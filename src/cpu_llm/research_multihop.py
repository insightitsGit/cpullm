"""Experimental request-local evidence selection; not a production route."""
from collections import defaultdict, deque
from cpu_llm.inference import PreparedInference, _family

def explore_inference(rows, request, *, scope=None, snapshot=None):
    """Select the entire endpoint-connected component of supported predicates.

    Preserve negative facts and original chunks. Do not equate lexical labels
    with resolved identities. Results are scoped to the selected subset.
    """
    prepared = PreparedInference(rows, scope=scope, snapshot=snapshot)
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
