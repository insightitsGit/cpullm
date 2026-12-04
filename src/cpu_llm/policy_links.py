"""Bounded weighted traversal for policy evidence retrieval."""
from collections import defaultdict
import heapq
import math


LINK_RELATIONS = frozenset({"overrides", "requires", "references", "applies_to", "supersedes"})


def valid_weight(value):
    return type(value) in (int, float) and 0 < value <= 1 and math.isfinite(value)


def expand_links(seeds, links, *, allowed, budget, max_hops=2):
    """Keep seeds, then rank paths by the product of their retrieval weights.

    Callers supply the authorized node IDs. Links can guide retrieval only.
    """
    if type(budget) is not int or budget < 1 or type(max_hops) is not int or not 0 <= max_hops <= 8:
        raise ValueError("Invalid evidence traversal budget.")
    ordered = list(dict.fromkeys(node for node in seeds if node in allowed))[:budget]
    selected = set(ordered)
    edges = defaultdict(list)
    for link in links:
        source, target, weight = link["from"], link["to"], link["retrieval_weight"]
        if not valid_weight(weight):
            raise ValueError("Policy retrieval weights must be numbers in (0, 1].")
        if source in allowed and target in allowed:
            edges[source].append((target, weight, link["relation"]))

    queue = []
    for node in ordered:
        heapq.heappush(queue, (-1.0, 0, node, "", ""))
    visited = set()
    trace = []
    while queue and len(ordered) < budget:
        inverse_score, depth, node, parent, relation = heapq.heappop(queue)
        if (node, depth) in visited:
            continue
        visited.add((node, depth))
        if node not in selected:
            selected.add(node)
            ordered.append(node)
            trace.append({"from": parent, "to": node, "relation": relation,
                          "path_weight": -inverse_score, "hops": depth})
        if depth < max_hops:
            for target, weight, kind in edges[node]:
                if (target, depth + 1) not in visited:
                    heapq.heappush(queue, (inverse_score * weight, depth + 1, target, node, kind))
    return {"ids": ordered, "expansions": trace}
