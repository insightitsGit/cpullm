"""Derive node, milestone 2: unfold a problem into its cited definitions and connect it to the goal step by step.

``derive(problem)`` reads "Simplify E" or "Show L = R" (also "Prove", "Verify"), then:

1. unfold: finds the knowledge-base concepts and rules connected to the functions in the problem (premise
   selection by function symbol, plus one hop through rules that relate functions, e.g. tan to sin and cos);
2. connect: bounded best-first search over rewrites. A move applies one cited rule from the knowledge base (either
   direction, or rearranged for one of its terms) to one subexpression, or one basic algebra step (combine
   fractions, cancel, expand, factor), which is labelled as algebra with no textbook citation;
3. check: every step is checked (the two sides are equal exactly, or at random points to 25 digits), and the final
   result is checked against the original;
4. answer: a derivation whose steps cite their sources, or ``incomplete`` with the best partial path, or
   ``refuted`` with a counterexample when the statement to show is false.

Nothing here generates wording; steps are rendered from templates. See docs/derive-node-design.md.
"""
from __future__ import annotations

import heapq
import itertools
import random
import re
import time
from dataclasses import dataclass, field

SCHEMA = 'derive-v1'
MAX_STATES = 3000
MAX_DEPTH = 10
DEFAULT_SECONDS = 15.0
_FUNCTIONS = ('sin', 'cos', 'tan', 'cot', 'sec', 'csc')
_CONCEPT_OF = {'sin': 'sine function', 'cos': 'cosine function', 'tan': 'quotient identities',
               'cot': 'quotient identities', 'sec': 'reciprocal identities', 'csc': 'reciprocal identities'}


@dataclass(frozen=True)
class Rule:
    id: str
    name: str
    lhs: object            # SymPy pattern with Wild symbols
    rhs: object
    source: dict
    direction: str         # 'forward', 'backward' or 'rearranged'
    statement: str         # the rule as stored, e.g. "sin(x)**2 + cos(x)**2 = 1"


@dataclass(order=True)
class _State:
    cost: float
    order: int
    expr: object = field(compare=False)
    path: tuple = field(compare=False, default=())


def _heads(expr):
    import sympy as sp
    return {type(node).__name__ for node in sp.preorder_traversal(expr) if isinstance(node, sp.Function)}


def _sympify(text):
    """Read a stored rule side (written by our own builder) without automatic simplification of its form."""
    import sympy as sp
    names = {name: sp.Symbol(name) for name in set(re.findall(r'\b[A-Za-z]\b', text))}
    names.update({'pi': sp.pi, 'E': sp.E, 'I': sp.I})
    for function in _FUNCTIONS + ('sqrt', 'exp', 'log', 'Sum'):
        names[function] = getattr(sp, function)
    return sp.sympify(text, locals=names)


def load_rules(kb=None):
    """Rewrite rules from the knowledge base's identities: both directions, plus each term isolated."""
    import sympy as sp
    from cpu_llm.derive_kb import load_kb
    kb = kb or load_kb()
    rules, seen = [], set()
    for entry in kb['entries']:
        if entry['kind'] != 'identity' or entry.get('symbols'):
            continue                            # subscripted sequence notation is used from milestone 3
        try:
            lhs, rhs = _sympify(entry['lhs']), _sympify(entry['rhs'])
        except (sp.SympifyError, TypeError, SyntaxError):
            continue
        free = sorted(lhs.free_symbols | rhs.free_symbols, key=lambda s: s.name)
        wild = {s: sp.Wild(f'w_{s.name}') for s in free}
        L, R = lhs.xreplace(wild), rhs.xreplace(wild)
        statement = f'{entry["lhs"]} = {entry["rhs"]}'
        name = entry.get('concept') or entry['source']['section']
        candidates = [(L, R, 'forward'), (R, L, 'backward')]
        for side, other in ((L, R), (R, L)):
            if isinstance(side, sp.Add) and len(side.args) <= 3:
                for term in side.args:
                    rest = side - term
                    candidates.append((term, other - rest, 'rearranged'))
        for pattern, result, direction in candidates:
            if isinstance(pattern, sp.Wild) or pattern.is_Number or not (result.free_symbols <= pattern.free_symbols):
                continue                        # a bare variable matches everything; new variables are undefined
            if not _heads(pattern) and pattern.count_ops() < 1:
                continue
            key = (sp.srepr(pattern), sp.srepr(result))
            if key in seen:
                continue
            seen.add(key)
            rules.append(Rule(entry['id'], name, pattern, result, entry['source'], direction, statement))
    return rules


def select_rules(rules, expr):
    """Premise selection: rules whose functions appear in the problem, plus rules one hop away through a rule
    that relates a present function to another (tan -> sin, cos)."""
    present = _heads(expr)
    reachable = set(present)
    for rule in rules:
        heads = _heads(rule.lhs) | _heads(rule.rhs)
        if heads & present:
            reachable |= heads
    return [r for r in rules if _heads(r.lhs) <= reachable or not _heads(r.lhs)]


def _subexpressions(expr):
    """Every subtree, plus sub-sums of 2 or 3 terms of each Add (so 1 - cos^2 is found inside a longer sum)."""
    import sympy as sp
    for node in sp.preorder_traversal(expr):
        yield node
        if isinstance(node, (sp.Add, sp.Mul)) and len(node.args) > 2:
            for size in (2, 3):
                for part in itertools.combinations(node.args, size):
                    if size < len(node.args):
                        yield node.func(*part)


def _replace(expr, old, new):
    import sympy as sp
    if isinstance(old, (sp.Add, sp.Mul)) and old not in set(sp.preorder_traversal(expr)):
        # a sub-sum or sub-product: replace its terms inside the enclosing Add or Mul of the same kind
        kind = old.func

        def swap(node):
            rest = [a for a in node.args if a not in old.args]
            return kind(new, *rest)
        return expr.replace(lambda n: n.func == kind and set(old.args) <= set(n.args), swap)
    return expr.xreplace({old: new})


def moves(expr, rules):
    """(new_expression, step) for every single rule application and algebra step."""
    import sympy as sp
    out, seen = [], set()
    for sub in _subexpressions(expr):
        for rule in rules:
            match = sub.match(rule.lhs)
            if not match or any(v is None for v in match.values()):
                continue
            replacement = rule.rhs.xreplace(match)
            new = _replace(expr, sub, replacement)
            if new == expr:
                continue
            key = sp.srepr(new)
            if key not in seen:
                seen.add(key)
                out.append((new, dict(kind='rule', rule=rule, at=str(sub), replacement=str(replacement))))
    for label, function in (('combine fractions', sp.together), ('cancel common factors', sp.cancel),
                            ('expand', sp.expand), ('factor', sp.factor), ('collect like terms', lambda e: e)):
        try:
            new = function(expr)
        except Exception:
            continue
        key = sp.srepr(new)
        if new != expr and key not in seen:
            seen.add(key)
            out.append((new, dict(kind='algebra', name=label)))
    return out


def complexity(expr):
    import sympy as sp
    return float(sp.count_ops(expr)) + 0.02 * len(str(expr))


def check_equal(a, b):
    """('exact' | 'numeric' | None): are the two expressions equal for all values?"""
    import sympy as sp
    try:
        if sp.simplify(sp.expand(a - b)) == 0:
            return 'exact'
    except Exception:
        pass
    rng = random.Random(11)
    free = sorted((a - b).free_symbols, key=lambda s: s.name)
    try:
        for _ in range(6):
            point = {s: sp.Rational(rng.randint(3, 14), 10) for s in free}
            va, vb = sp.N(a.subs(point), 30), sp.N(b.subs(point), 30)
            if not (va.is_finite and vb.is_finite) or abs(va - vb) > 1e-25 * max(1, abs(va)):
                return None
        return 'numeric'
    except Exception:
        return None


def counterexample(a, b):
    import sympy as sp
    rng = random.Random(5)
    free = sorted((a - b).free_symbols, key=lambda s: s.name)
    for _ in range(12):
        point = {s: sp.Rational(rng.randint(1, 30), 10) for s in free}
        try:
            va, vb = sp.N(a.subs(point), 20), sp.N(b.subs(point), 20)
        except Exception:
            continue
        if va.is_finite and vb.is_finite and abs(va - vb) > 1e-6:
            return {str(k): str(v) for k, v in point.items()}, str(va), str(vb)
    return None


PATIENCE = 15          # a simplification stops after this many states without a simpler form


def search(start, rules, *, goal=None, max_states=MAX_STATES, max_depth=MAX_DEPTH, seconds=DEFAULT_SECONDS):
    """Best-first search. With ``goal`` it stops on reaching it (structurally, after expansion); otherwise it
    returns the least complex expression found. Returns (best_state, reached, explored, stop_reason)."""
    import sympy as sp
    counter = itertools.count()
    begin = _State(complexity(start), next(counter), start, ())
    frontier, seen, best, explored = [begin], {sp.srepr(start)}, begin, 0
    deadline = time.monotonic() + seconds
    goal_key = sp.srepr(sp.expand(goal)) if goal is not None else None
    since_improvement = 0
    while frontier:
        if goal is None and since_improvement >= PATIENCE:
            return best, True, explored, None
        if explored >= max_states:
            return best, False, explored, 'state_budget'
        if time.monotonic() > deadline:
            return best, False, explored, 'time_budget'
        state = heapq.heappop(frontier)
        explored += 1
        if goal is not None and (sp.srepr(sp.expand(state.expr)) == goal_key or state.expr == goal):
            return state, True, explored, None
        if state.cost < best.cost or (state.cost == best.cost and len(state.path) < len(best.path)):
            best, since_improvement = state, 0
        else:
            since_improvement += 1
        if len(state.path) >= max_depth:
            continue
        for new, step in moves(state.expr, rules):
            key = sp.srepr(new)
            if key in seen:
                continue
            seen.add(key)
            distance = 0.0 if goal is None else complexity(sp.expand(new - goal))
            heapq.heappush(frontier, _State(complexity(new) + distance + 0.3 * (len(state.path) + 1),
                                            next(counter), new, state.path + ((state.expr, new, step),)))
    return best, goal is None, explored, None


def _render(path):
    steps = []
    for before, after, step in path:
        strength = check_equal(before, after)
        item = dict(before=str(before), after=str(after), check=strength or 'failed')
        if step['kind'] == 'rule':
            rule = step['rule']
            item.update(kind='rule', rule_id=rule.id, rule=rule.statement, direction=rule.direction,
                        applied_to=step['at'], source=dict(book=rule.source['book'], section=rule.source['section'],
                                                           module=rule.source['module'], licence=rule.source['licence']))
        else:
            item.update(kind='algebra', rule=step['name'], source=None)
        steps.append(item)
    return steps


_SHOW = re.compile(r'^\s*(?:please\s+)?(?:show|prove|verify)(?: that)?\s+(?P<lhs>.+?)\s*=\s*(?P<rhs>.+?)\s*[.!?]?\s*$', re.I)
_SIMPLIFY = re.compile(r'^\s*(?:please\s+)?(?:simplify|reduce)\s+(?P<e>.+?)\s*[.!?]?\s*$', re.I)


def concepts_for(expr, kb):
    wanted = {_CONCEPT_OF[h.lower()] for h in _heads(expr) if h.lower() in _CONCEPT_OF}
    return [dict(concept=e['concept'], description=e['description'], source=e['source']['section'])
            for e in kb['entries'] if e['kind'] == 'concept' and e['concept'].casefold() in {w.casefold() for w in wanted}]


def derive(problem, *, kb=None, rules=None, seconds=DEFAULT_SECONDS, max_states=MAX_STATES):
    """The Derive receipt for one problem (pure; no database)."""
    import sympy as sp
    from cpu_llm.derive_kb import load_kb
    from cpu_llm.math_node import MathInputError, parse
    kb = kb or load_kb()
    rules = rules if rules is not None else load_rules(kb)
    started = time.monotonic()
    receipt = dict(schema=SCHEMA, problem=problem, goal=None, status=None, steps=[], concepts=[],
                   rules_considered=0, states_explored=0, index_write=False)
    show, simplify = _SHOW.match(problem), _SIMPLIFY.match(problem)
    try:
        if show:
            lhs, rhs = parse(show['lhs']), parse(show['rhs'])
            receipt['goal'] = dict(kind='show', lhs=str(lhs), rhs=str(rhs))
            start, target = lhs, rhs
        elif simplify:
            start, target = parse(simplify['e']), None
            receipt['goal'] = dict(kind='simplify', expression=str(start))
        else:
            receipt.update(status='needs_clarification', reason='Write "Simplify <expression>" or "Show <A> = <B>".')
            return receipt
    except MathInputError as exc:
        receipt.update(status='needs_clarification', reason=str(exc))
        return receipt
    if not all(isinstance(e, sp.Expr) for e in ((start, target) if target is not None else (start,))):
        receipt.update(status='needs_clarification', reason='Expected expressions.')
        return receipt
    receipt['concepts'] = concepts_for(start if target is None else start + target, kb)
    if target is not None and check_equal(start, target) is None:
        found = counterexample(start, target)
        receipt.update(status='refuted', counterexample=found and dict(at=found[0], lhs=found[1], rhs=found[2]),
                       reason='The two sides differ at the point shown, so the statement is not an identity.')
        return receipt
    chosen = select_rules(rules, start if target is None else start + target)
    receipt['rules_considered'] = len({r.id for r in chosen})
    state, reached, explored, stop = search(start, chosen, goal=target, seconds=seconds, max_states=max_states)
    if target is not None and not reached:
        # Also try from the right-hand side towards the left; a derivation can be read in either direction.
        back, reached_back, more, stop_back = search(target, chosen, goal=start, seconds=seconds,
                                                     max_states=max_states)
        explored += more
        if reached_back:
            state, reached, stop = back, True, None
            state.path = tuple((after, before, step) for before, after, step in reversed(back.path))
    receipt['states_explored'] = explored
    receipt['seconds'] = round(time.monotonic() - started, 3)
    steps = _render(state.path)
    receipt['steps'] = steps
    final = state.path[-1][1] if state.path else start
    receipt['result'] = str(final)
    if any(step['check'] == 'failed' for step in steps):
        receipt.update(status='incomplete', reason='A step failed its check; the derivation is not published.',
                       steps=[])
        return receipt
    if target is not None and not reached:
        receipt.update(status='incomplete', stop_reason=stop or 'no path',
                       reason='No chain of cited rules reached the goal within the budget; the best partial path is '
                              'shown.')
        return receipt
    if target is None and complexity(final) >= complexity(start):
        receipt.update(status='incomplete', stop_reason=stop or 'no simpler form',
                       reason='No simpler form was reached with the cited rules.')
        return receipt
    overall = check_equal(start, final if target is None else target)
    strengths = {step['check'] for step in steps} | {overall}
    receipt['final_check'] = overall
    receipt['status'] = 'derived' if strengths <= {'exact'} else 'derived_approximate'
    return receipt


def format_derivation(receipt):
    lines = [f'Derive: {receipt["problem"]}', f'Status: {receipt["status"]}.']
    for concept in receipt.get('concepts', [])[:3]:
        lines.append(f'Definition ({concept["concept"]}): {concept["description"]} [{concept["source"]}]')
    for number, step in enumerate(receipt.get('steps', []), 1):
        cite = (f' [{step["source"]["book"]}, {step["source"]["section"]}]' if step.get('source') else
                ' [algebra]')
        lines.append(f'{number}. {step["before"]}  =  {step["after"]}   by {step["rule"]}{cite}; check: {step["check"]}')
    if receipt.get('counterexample'):
        c = receipt['counterexample']
        lines.append(f'Counterexample at {c["at"]}: left side {c["lhs"]}, right side {c["rhs"]}.')
    if receipt.get('reason'):
        lines.append(receipt['reason'])
    return '\n'.join(lines)
