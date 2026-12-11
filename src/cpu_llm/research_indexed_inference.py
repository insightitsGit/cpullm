"""Experimental indexed closure; not wired into production receipts."""
from cpu_llm.inference import _triple, _new_step, _applications, _BINARY_RULES

def indexed_closure(request, facts):
    steps = {}
    by_predicate = {}
    capped = False
    operations = 0

    def add(step):
        nonlocal capped
        key = _triple(step)
        if key in by_predicate:
            return False
        if len(steps) >= request.max_states:
            capped = True
            return False
        steps[step["id"]] = step
        by_predicate[key] = step
        return True

    for fact in facts:
        add(_new_step(
            (fact["subject"], fact["relation"], fact["object"], fact["negative"]),
            "SOURCE", [], fact["source"], 0,
        ))
    for _ in range(request.max_hops):
        additions = []
        values = sorted(by_predicate.values(), key=lambda item: (item["depth"], item["id"]))
        index = {}
        for right in values:
            subject, relation, _, negative = _triple(right)
            if not negative:
                index.setdefault(subject, []).append(right)
        for left in values:
            applications = [(rule, conclusion, [left]) for rule, conclusion in _applications(left)]
            _, relation, obj, negative = _triple(left)
            compatible = {o for r, o, out in _BINARY_RULES.values() if r == relation}
            for right in (() if negative else index.get(obj, ())):
                if _triple(right)[1] not in compatible:
                    continue
                operations += 1
                if operations > request.max_operations:
                    return steps, by_predicate, True
                applications.extend((rule, conclusion, [left, right])
                                    for rule, conclusion in _applications(left, right))
            for rule, conclusion, parents in applications:
                depth = max(parent['depth'] for parent in parents) + 1
                if depth <= request.max_hops:
                    additions.append(_new_step(conclusion, rule, [p['id'] for p in parents], None, depth))
        changed = False
        for step in sorted(additions, key=lambda item: (item["depth"], item["id"])):
            changed = add(step) or changed
        if capped or not changed:
            break
    return steps, by_predicate, capped



def incremental_closure(request, facts):
    steps = {}
    by_predicate = {}
    capped = False
    operations = 0
    seen_pairs = set()
    seen_unary = set()

    def add(step):
        nonlocal capped
        key = _triple(step)
        if key in by_predicate:
            return False
        if len(steps) >= request.max_states:
            capped = True
            return False
        steps[step["id"]] = step
        by_predicate[key] = step
        return True

    for fact in facts:
        add(_new_step(
            (fact["subject"], fact["relation"], fact["object"], fact["negative"]),
            "SOURCE", [], fact["source"], 0,
        ))
    for _ in range(request.max_hops):
        additions = []
        values = sorted(by_predicate.values(), key=lambda item: (item["depth"], item["id"]))
        index = {}
        for right in values:
            subject, relation, _, negative = _triple(right)
            if not negative:
                index.setdefault(subject, []).append(right)
        for left in values:
            applications = []
            if left['id'] not in seen_unary:
                seen_unary.add(left['id'])
                applications = [(rule, conclusion, [left]) for rule, conclusion in _applications(left)]
            _, relation, obj, negative = _triple(left)
            compatible = {o for r, o, out in _BINARY_RULES.values() if r == relation}
            for right in (() if negative else index.get(obj, ())):
                if _triple(right)[1] not in compatible:
                    continue
                pair = (left['id'], right['id'])
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                operations += 1
                if operations > request.max_operations:
                    return steps, by_predicate, True
                applications.extend((rule, conclusion, [left, right])
                                    for rule, conclusion in _applications(left, right))
            for rule, conclusion, parents in applications:
                depth = max(parent['depth'] for parent in parents) + 1
                if depth <= request.max_hops:
                    additions.append(_new_step(conclusion, rule, [p['id'] for p in parents], None, depth))
        changed = False
        for step in sorted(additions, key=lambda item: (item["depth"], item["id"])):
            changed = add(step) or changed
        if capped or not changed:
            break
    return steps, by_predicate, capped

