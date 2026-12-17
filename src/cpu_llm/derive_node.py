"""Derive node: unfold a problem into its cited definitions, reframe it, and connect it to the goal.

``derive(problem)`` reads "Simplify E" or "Show L = R" (also "Prove", "Verify"), and the milestone-3 forms
"Show E is divisible by m" / "is even" / "is odd", "Show sum of E for k from a to b = R", and "Explain E".
Milestone 2 searches one representation. Milestone 3 (``derive_reframe``) generates other representations,
searches each, and records which reframing made the derivation possible:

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

SCHEMA = 'derive-v2'
MAX_STATES = 3000
MAX_DEPTH = 10
DEFAULT_SECONDS = 15.0
MAX_UNFOLD = 12          # copies in an explanation; a longer product is never expanded into a sum
MAX_MODULUS = 30         # residues checked in one divisibility argument
MAX_CASES = 64           # residue combinations checked across all variables of one claim
REFRAME_FAMILIES = frozenset({
    'exponential', 'residues', 'pairing', 'telescoping', 'geometric', 'repeated_addition', 'distributivity',
    'factoring',
})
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
    role: str = 'identity' # 'definition' rules are series formulas; premise selection does not rewrite with them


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


def _as_indexed(token):
    """``a_n`` to ``a(n)`` and ``a_1`` to ``a(1)``. Anything else (``a_n1``, ``d_PQ``) is not a clean subscript."""
    import sympy as sp
    match = re.fullmatch(r'([A-Za-z])_([A-Za-z]|\d+)', token or '')
    if not match:
        return None
    index = match.group(2)
    arg = sp.Integer(int(index)) if index.isdigit() else sp.Symbol(index)
    return sp.Function(match.group(1))(arg)


def _restore(entry):
    """Put subscripted names back, so ``A = n/2*(B + C)`` with ``A = S_n`` becomes ``S(n) = n/2*(a(1) + a(n))``."""
    import sympy as sp
    lhs, rhs = _sympify(entry['lhs']), _sympify(entry['rhs'])
    mapping = entry.get('symbols') or {}
    if not mapping:
        return lhs, rhs
    repl = {}
    for letter, token in mapping.items():
        indexed = _as_indexed(token)
        if indexed is None:
            return None
        repl[sp.Symbol(letter)] = indexed
    return lhs.xreplace(repl), rhs.xreplace(repl)


def load_rules(kb=None):
    """Rewrite rules from the knowledge base.

    Identities are loaded in both directions, plus each term isolated. Definition formulas that carry a subscript
    map (the arithmetic and geometric series formulas) are loaded too, forward only, and marked ``definition`` so
    premise selection does not rewrite an unrelated expression with them. The series reframing applies those
    formulas to a sum it has recognized, then checks the instance.
    """
    import sympy as sp
    from cpu_llm.derive_kb import load_kb
    kb = kb or load_kb()
    rules, seen = [], set()
    for entry in kb['entries']:
        if entry.get('conditions') or entry.get('duplicate_of'):
            continue                        # holds only under conditions Derive's symbols do not carry
        if entry['kind'] == 'identity':
            role = 'identity'
        elif entry['kind'] == 'definition_formula' and entry.get('symbols'):
            role = 'definition'
        else:
            continue
        try:
            restored = _restore(entry)
        except (sp.SympifyError, TypeError, SyntaxError, ValueError):
            continue
        if restored is None:
            continue
        lhs, rhs = restored
        if role == 'definition' and not isinstance(lhs, sp.Function):
            continue                        # y = cos(x) defines a letter, it is not a rewrite of every y
        free = sorted((lhs.free_symbols | rhs.free_symbols), key=lambda s: s.name)
        wild = {s: sp.Wild(f'w_{s.name}') for s in free}
        L, R = lhs.xreplace(wild), rhs.xreplace(wild)
        statement = entry.get('source_formula') if role == 'definition' else f'{entry["lhs"]} = {entry["rhs"]}'
        name = entry.get('concept') or entry['source']['section']
        candidates = [(L, R, 'forward')]
        if role == 'identity':
            candidates.append((R, L, 'backward'))
            for side, other in ((L, R), (R, L)):
                if isinstance(side, sp.Add) and len(side.args) <= 3:
                    for term in side.args:
                        rest = side - term
                        candidates.append((term, other - rest, 'rearranged'))
        for pattern, result, direction in candidates:
            if isinstance(pattern, sp.Wild) or pattern.is_Number:
                continue                    # a bare variable matches everything
            if role == 'identity' and not (result.free_symbols <= pattern.free_symbols):
                continue                    # a new variable would be undefined
            if not _heads(pattern) and pattern.count_ops() < 1:
                continue
            key = (sp.srepr(pattern), sp.srepr(result))
            if key in seen:
                continue
            seen.add(key)
            rules.append(Rule(entry['id'], name, pattern, result, entry['source'], direction, statement, role))
    return rules


def select_rules(rules, expr):
    """Premise selection: rules whose functions appear in the problem, plus rules one hop away through a rule
    that relates a present function to another (tan -> sin, cos). Definition formulas are excluded."""
    present = _heads(expr)
    reachable = set(present)
    for rule in rules:
        if rule.role == 'definition':
            continue
        heads = _heads(rule.lhs) | _heads(rule.rhs)
        if heads & present:
            reachable |= heads
    return [r for r in rules if r.role != 'definition' and (_heads(r.lhs) <= reachable or not _heads(r.lhs))]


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
        difference = sp.expand(a - b)
        if sp.simplify(difference) == 0:
            return 'exact'
        # Euler steps are exact identities that ordinary simplification leaves in exponential form.
        if difference.has(sp.exp) and sp.simplify(sp.expand(difference.rewrite(sp.exp))) == 0:
            return 'exact'
    except Exception:
        pass
    rng = random.Random(11)
    free = sorted((a - b).free_symbols, key=lambda s: s.name)
    try:
        # Both signs and values above 1: sampling only (0.3, 1.4) passed sqrt(a**2) = a. Complex values are
        # compared as complex numbers (principal branch), so a branch mismatch is a difference.
        for index in range(8):
            sign = (-1, 1)[index % 2] if len(free) == 1 else rng.choice((-1, 1))
            point = {s: sp.Rational(sign * rng.randint(3, 29), 10) for s in free}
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
    for _ in range(24):
        point = {s: sp.Rational(rng.choice((-1, 1)) * rng.randint(1, 30), 10) for s in free}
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


_SHOW = re.compile(r'^\s*(?:please\s+)?(?:show|prove|verify)(?:\s+that)?\s+(?P<lhs>.+?)\s*=\s*(?P<rhs>.+?)\s*[.!?]*\s*$', re.I)
_SIMPLIFY = re.compile(r'^\s*(?:please\s+)?(?:simplify|reduce)\s+(?P<e>.+?)\s*[.!?]*\s*$', re.I)
_DIVISIBLE = re.compile(r'^\s*(?:please\s+)?(?:show|prove|verify)(?:\s+that)?\s+(?P<body>.+?)\s+is\s+'
                        r'(?:(?P<parity>even|odd)|divisible\s+by\s+(?P<modulus>.+?))\s*[.!?]*\s*$', re.I)
_SUM = re.compile(r'^\s*(?:please\s+)?(?:show|prove|verify|simplify|reduce)(?:\s+that)?\s+(?:the\s+)?sum(?:\s+of)?\s+'
                  r'(?P<body>.+?)\s+for\s+(?P<var>[A-Za-z])\s+from\s+(?P<lower>.+?)\s+to\s+(?P<upper>.+?)'
                  r'(?:\s*=\s*(?P<rhs>.+?))?\s*[.!?]*\s*$', re.I)
_RESIDUE = re.compile(r'^\s*(?:please\s+)?(?:show|prove|verify)(?:\s+that)?\s+(?P<r>-?\d+)\s+is\s+(?P<neg>not\s+)?'
                      r'a\s+quadratic\s+(?P<kind>residue|non-?residue)\s+(?:mod|modulo)\s+(?P<m>\d+)\s*[.!?]*\s*$', re.I)
MAX_RESIDUE_MODULUS = 100_000
_EXPLAIN = re.compile(r'^\s*(?:please\s+)?explain(?:\s+why)?\s+(?P<body>.+?)(?:\s*=\s*(?P<rhs>.+?))?\s*[.!?]*\s*$', re.I)
_CLARIFY = ('Write "Simplify <expression>", "Show <A> = <B>", "Show <E> is divisible by <m>", '
            '"Show sum of <E> for <k> from <a> to <b> = <R>", "Show <r> is a quadratic residue mod <m>", '
            'or "Explain <E>".')


def concepts_for(expr, kb):
    wanted = {_CONCEPT_OF[h.lower()] for h in _heads(expr) if h.lower() in _CONCEPT_OF}
    return _concepts_named(kb, wanted)


def _concepts_named(kb, names):
    wanted = {name.casefold() for name in names}
    return [dict(concept=e['concept'], description=e['description'], source=e['source']['section'])
            for e in kb['entries'] if e['kind'] == 'concept' and e['concept'].casefold() in wanted]


def _blank(problem):
    return dict(schema=SCHEMA, problem=problem, goal=None, status=None, steps=[], concepts=[], rules_considered=0,
                states_explored=0, index_write=False, representation=None, reframing=None, coverage=None,
                assumptions=[], reframings_tried=[])


def _source_view(source):
    if not source or source.get('origin') == 'curated' or not source.get('book'):
        return dict(book=None, section=(source or {}).get('section'), module=(source or {}).get('module'),
                    licence=None, origin='curated')
    return dict(book=source['book'], section=source['section'], module=source['module'],
                licence=source.get('licence'), origin=source.get('origin', 'openstax'))


def _entry_lhs(kb, lhs, rhs):
    for entry in kb['entries']:
        if entry.get('lhs') == lhs and entry.get('rhs') == rhs:
            return entry
    return None


def _concept(kb, name):
    for entry in kb['entries']:
        if entry['kind'] == 'concept' and entry['concept'].casefold() == name.casefold():
            return entry
    return None


def _curated(kb, entry_id):
    for entry in kb.get('curated', []):
        if entry['id'] == entry_id:
            return entry
    return None


def _eq_step(before, after, **fields):
    strength = check_equal(before, after)
    if strength != 'exact':
        return None
    step = dict(before=str(before), after=str(after), check=strength, source=fields.get('source'))
    step.update(fields)
    return step


def _parse_problem(problem):
    """A dict describing the problem, or {'error': reason}."""
    import sympy as sp
    from cpu_llm.math_node import MathInputError, parse
    text = problem.strip()
    residue = _RESIDUE.match(text)
    if residue:
        modulus = int(residue['m'])
        if not 2 <= modulus <= MAX_RESIDUE_MODULUS:
            return dict(error=f'The modulus must be from 2 to {MAX_RESIDUE_MODULUS}.')
        wanted = (residue['kind'].lower() == 'residue') != bool(residue['neg'])
        return dict(kind='quadratic_residue', start=None, value=int(residue['r']), modulus=modulus, residue=wanted,
                    goal=dict(kind='quadratic_residue', value=int(residue['r']), modulus=modulus, residue=wanted))
    try:
        divisible, summation, explain = _DIVISIBLE.match(text), _SUM.match(text), _EXPLAIN.match(text)
        if divisible:
            body = parse(divisible['body'])
            if not isinstance(body, sp.Expr):
                return dict(error='Expected an expression before "is divisible".')
            if divisible['parity']:
                return dict(kind='divisible', start=body, parity=divisible['parity'].lower(), modulus=2,
                            goal=dict(kind='divisible', expression=str(body), parity=divisible['parity'].lower()))
            modulus = parse(divisible['modulus'])
            if not getattr(modulus, 'is_Integer', False) or int(modulus) < 2:
                return dict(error='The modulus must be an integer of 2 or more.')
            if int(modulus) > MAX_MODULUS:
                return dict(error=f'Case splits are limited to a modulus of {MAX_MODULUS} or less.')
            return dict(kind='divisible', start=body, parity=None, modulus=int(modulus),
                        goal=dict(kind='divisible', expression=str(body), modulus=int(modulus)))
        if summation:
            body, lower, upper = parse(summation['body']), parse(summation['lower']), parse(summation['upper'])
            rhs = parse(summation['rhs']) if summation['rhs'] else None
            if not all(isinstance(e, sp.Expr) for e in (body, lower, upper) if e is not None):
                return dict(error='Expected expressions in the sum.')
            if rhs is not None and not isinstance(rhs, sp.Expr):
                return dict(error='Expected an expression on the right-hand side of the sum.')
            index = next((s for s in body.free_symbols | lower.free_symbols | upper.free_symbols
                          if s.name == summation['var']), sp.Symbol(summation['var']))
            return dict(kind='sum', start=body, index=index, lower=lower, upper=upper, target=rhs,
                        goal=dict(kind='sum', body=str(body), var=index.name, lower=str(lower), upper=str(upper),
                                  rhs=None if rhs is None else str(rhs)))
        if explain:
            return dict(kind='explain', text=explain['body'].strip(), rhs_text=explain['rhs'],
                        goal=dict(kind='explain', expression=explain['body'].strip()))
        show, simplify = _SHOW.match(text), _SIMPLIFY.match(text)
        if show:
            lhs, rhs = parse(show['lhs']), parse(show['rhs'])
            if not all(isinstance(e, sp.Expr) for e in (lhs, rhs)):
                return dict(error='Expected expressions.')
            return dict(kind='show', start=lhs, target=rhs, goal=dict(kind='show', lhs=str(lhs), rhs=str(rhs)))
        if simplify:
            start = parse(simplify['e'])
            if not isinstance(start, sp.Expr):
                return dict(error='Expected an expression.')
            return dict(kind='simplify', start=start, target=None, goal=dict(kind='simplify', expression=str(start)))
    except MathInputError as exc:
        return dict(error=str(exc))
    return dict(error=_CLARIFY)


def derive_reframe(problem, *, kb=None):
    """Alternative representations of ``problem``. Each item is a candidate; nothing here is a derivation."""
    from cpu_llm.derive_kb import load_kb
    kb = kb or load_kb()
    parsed = _parse_problem(problem)
    if parsed.get('error'):
        return []
    return _candidates(parsed)


def _candidates(parsed):
    import sympy as sp
    kind = parsed['kind']
    if kind in ('show', 'simplify'):
        expr = parsed['start'] if parsed.get('target') is None else parsed['start'] + parsed['target']
        if expr.has(sp.sin) or expr.has(sp.cos):
            return [dict(name='exponential', origin='curated',
                         detail='sine and cosine written as exp(I*x)')]
    elif kind == 'quadratic_residue':
        return [dict(name='residues', origin='curated', detail='squares modulo m')]
    elif kind == 'divisible':
        return [dict(name='residues', origin='curated', detail='case split over residues'),
                dict(name='factoring', origin='curated', detail='a**n - b**n has the factor a - b')]
    elif kind == 'sum':
        return [dict(name='series', origin='openstax',
                     detail='pairing, a geometric formula, or telescoping by partial fractions')]
    elif kind == 'explain':
        return [dict(name='arithmetic_meaning', origin='openstax',
                     detail='multiplication as repeated addition, or a square from distributivity')]
    return []


def _euler_table(kb):
    """(sympy head -> (entry, argument symbol, rhs)), only when the curated identity checks exactly."""
    import sympy as sp
    table = {}
    for entry_id, head in (('curated-euler-sin', sp.sin), ('curated-euler-cos', sp.cos)):
        entry = _curated(kb, entry_id)
        if entry is None:
            continue
        lhs, rhs = _sympify(entry['lhs']), _sympify(entry['rhs'])
        if check_equal(lhs, rhs) != 'exact':
            continue
        table[head] = (entry, next(iter(lhs.free_symbols)), rhs)
    return table


def _euler_forward(expr, table):
    """Replace each sine and cosine by its exponential form. Returns (expr, steps, versions) or None."""
    import sympy as sp
    current, steps, versions = expr, [], [expr]
    for _ in range(24):
        node = next((n for n in sp.preorder_traversal(current) if type(n) in table), None)
        if node is None:
            return current, steps, versions
        entry, symbol, rhs = table[type(node)]
        new = current.xreplace({node: rhs.xreplace({symbol: node.args[0]})})
        step = _eq_step(current, new, kind='rule', rule=f'{entry["lhs"]} = {entry["rhs"]}', rule_id=entry['id'],
                        direction='forward', source=_source_view(entry['source']), applied_to=str(node))
        if step is None:
            return None
        steps.append(step)
        versions.append(new)
        current = new
    return None


def _bridge(current, target, steps):
    """Append checked algebra from ``current`` to ``target``. Returns the new current expression, or None."""
    import sympy as sp
    if current == target:
        return current
    if check_equal(current, target) != 'exact':
        expanded = sp.expand(current)
        if expanded == current or check_equal(current, expanded) != 'exact':
            return None
        step = _eq_step(current, expanded, kind='algebra', rule='expand', source=None)
        if step is None:
            return None
        steps.append(step)
        current = expanded
    if current != target:
        if check_equal(current, target) != 'exact':
            return None
        step = _eq_step(current, target, kind='algebra', rule='expanded forms are identical', source=None)
        if step is None:
            return None
        steps.append(step)
    return target


def _exponential_steps(start, goal, kb):
    table = _euler_table(kb)
    if len(table) < 2:
        return None
    forwarded = _euler_forward(start, table)
    if forwarded is None:
        return None
    current, steps, _versions = forwarded
    if goal is None:
        import sympy as sp
        if not steps:
            return None
        expanded = sp.expand(current)
        if expanded != current:
            step = _eq_step(current, expanded, kind='algebra', rule='expand', source=None)
            if step is None:
                return None
            steps.append(step)
            current = expanded
        if not steps or complexity(current) >= complexity(start):
            return None
        return steps, current
    # A goal that still contains sine or cosine has to be rewritten and then restored.
    # Otherwise a single identity check would skip the exponential form of the goal.
    import sympy as sp
    if steps and not goal.has(sp.sin) and not goal.has(sp.cos) and check_equal(current, goal) == 'exact':
        if _bridge(current, goal, steps) is None:
            return None
        return steps, goal
    forwarded_goal = _euler_forward(goal, table)
    if forwarded_goal is None:
        return None
    goal_exp, goal_steps, goal_versions = forwarded_goal
    if not steps and not goal_steps:
        return None
    if _bridge(current, goal_exp, steps) is None:
        return None
    for index in range(len(goal_steps) - 1, -1, -1):
        step = dict(goal_steps[index])
        before, after = goal_versions[index + 1], goal_versions[index]
        if check_equal(before, after) != 'exact':
            return None
        step.update(before=str(before), after=str(after), direction='backward', check='exact')
        steps.append(step)
    if check_equal(goal_versions[0], goal) != 'exact':
        return None
    return steps, goal


def _fresh_symbol(preferred, used):
    import sympy as sp
    names = {s.name for s in used}
    for name in (preferred, 't', 'm', 'j'):
        if name not in names:
            return sp.Symbol(name, integer=True)
    return sp.Symbol('k_case', integer=True)


def _integer_quotient(expr, modulus, symbols):
    """The quotient of an exact division, when it is a polynomial with integer coefficients.

    An exponential such as ``7**(6*k)`` is not a polynomial in the case variable. That is incomplete,
    not a derivation.
    """
    import sympy as sp
    from sympy.polys.polyerrors import PolynomialError
    symbols = [symbols] if isinstance(symbols, sp.Symbol) else list(symbols)
    try:
        quotient, remainder = sp.div(sp.expand(expr), modulus, domain='QQ')
        if sp.expand(remainder) != 0:
            return None
        quotient = sp.expand(quotient)
        if symbols:
            coefficients = sp.Poly(sp.together(quotient), *symbols).coeffs()
        else:
            coefficients = [quotient]
    except (PolynomialError, TypeError, ValueError, sp.GeneratorsNeeded):
        return None
    if any(not coefficient.is_integer for coefficient in coefficients):
        return None
    return quotient


def _integer_witness(expr, symbols, modulus, odd):
    """A point where the claim fails, as ({name: value}, number), or None. Exponents stay non-negative."""
    import sympy as sp
    symbols = [symbols] if isinstance(symbols, sp.Symbol) else list(symbols)
    if not symbols:
        return None
    values = list(range(0, 36)) + [-1, -2, -3, -4]
    if len(symbols) > 1:
        values = list(range(0, 8)) + [-1, -2]
    exponent = any(isinstance(node, sp.Pow) and node.exp.free_symbols for node in sp.preorder_traversal(expr))
    for point in itertools.product(values, repeat=len(symbols)):
        if exponent and any(value < 0 for value in point):
            continue
        got = expr.subs(dict(zip(symbols, point)))
        if not getattr(got, 'is_Integer', False):
            continue
        number = int(got)
        if (number % 2 == 0) if odd else (number % modulus != 0):
            return {symbol.name: str(value) for symbol, value in zip(symbols, point)}, number
    return None


def _residue_coverage(modulus, variables=1):
    if modulus == 2:
        listed = '0 and 1'
    else:
        parts = [str(residue) for residue in range(modulus)]
        listed = ', '.join(parts[:-1]) + ' and ' + parts[-1]
    if variables > 1:
        return (f'every combination of the residues {listed} modulo {modulus} for each of the {variables} '
                f'variables ({modulus ** variables} cases); every choice of integers falls in one of these cases')
    return (f'exactly the residues {listed} modulo {modulus}; every integer falls in one of these cases '
            'and no other cases were checked')


def _parity_entry(kb, odd, modulus):
    if modulus != 2:
        return None
    return _curated(kb, 'curated-odd-integer' if odd else 'curated-even-integer')


def _direct_steps(expr, symbols, modulus, odd, kb):
    """One step when expr (minus 1 for odd) is already m times an integer polynomial: no case split."""
    import sympy as sp
    divided = expr - 1 if odd else expr
    quotient = _integer_quotient(divided, modulus, symbols)
    if quotient is None:
        return None
    factor = sp.Mul(modulus, quotient, evaluate=False)
    shown = sp.Add(factor, 1, evaluate=False) if odd else factor
    entry = _parity_entry(kb, odd, modulus) or _concept(kb, 'divisibility')
    if entry is None:
        return None
    if entry.get('origin') == 'curated':
        step = _eq_step(expr, shown, kind='direct', rule=entry['note'], rule_id=entry['id'], direction='forward',
                        source=_source_view(entry['source']), residue=None)
    else:
        step = _eq_step(expr, shown, kind='direct', rule=entry['description'], rule_id=entry['id'],
                        direction='forward', source=_source_view(entry['source']), residue=None)
    return None if step is None else [step]


def _power_difference(expr):
    """(a, b, n) when expr is a**n - b**n with integers a != b and a symbolic exponent n, else None."""
    import sympy as sp
    terms = sp.Add.make_args(sp.expand(expr, power_base=False, power_exp=False, mul=True, multinomial=False))
    if len(terms) != 2:
        return None
    powers, rest = [], []
    for term in terms:
        coefficient, core = term.as_coeff_Mul()
        if isinstance(core, sp.Pow) and core.base.is_Integer and core.exp.free_symbols and coefficient in (1, -1):
            powers.append((coefficient, core.base, core.exp))
        elif term.is_Integer and term in (1, -1):
            rest.append(term)
        else:
            return None
    if len(powers) == 2 and powers[0][2] == powers[1][2] and powers[0][0] == -powers[1][0]:
        plus = powers[0] if powers[0][0] == 1 else powers[1]
        minus = powers[1] if plus is powers[0] else powers[0]
        return plus[1], minus[1], plus[2]
    if len(powers) == 1 and rest == [-1] and powers[0][0] == 1:
        return powers[0][1], sp.Integer(1), powers[0][2]
    return None


def _power_difference_steps(expr, modulus, odd, kb):
    """a**n - b**n = (a - b)*(...) with m | (a - b): divisible for every integer n >= 1 (n = 0 gives 0)."""
    import sympy as sp
    if odd:
        return None
    found = _power_difference(expr)
    entry = _curated(kb, 'curated-difference-of-powers')
    if found is None or entry is None:
        return None
    a, b, n = found
    if (a - b) % modulus != 0 or a == b:
        return None
    j = _fresh_symbol('j', expr.free_symbols | n.free_symbols)
    total = sp.Sum(a ** j * b ** (n - 1 - j), (j, 0, n - 1))
    shown = sp.Mul(a - b, total, evaluate=False)
    if len(n.free_symbols) != 1:
        return None
    try:   # the factoring is checked symbolically (closed form of the finite geometric sum), not only at points
        if sp.simplify((a - b) * total.doit() - expr) != 0:
            return None
    except Exception:
        return None
    for value in range(1, 25):   # and, independently, at exponents 1..24 in exact integers
        exponent = n.subs({s: value for s in n.free_symbols})
        if not exponent.is_Integer or exponent < 1:
            continue
        left = expr.subs({s: value for s in n.free_symbols})
        right = (a - b) * sum(a ** i * b ** (int(exponent) - 1 - i) for i in range(int(exponent)))
        if sp.Integer(left) != sp.Integer(right):
            return None
    (symbol,) = n.free_symbols
    quotient_note = f'{a - b} = {modulus}*{(a - b) // modulus}'
    steps = [dict(kind='factor', before=str(expr), after=str(shown), check='exact', rule=entry['note'],
                  rule_id=entry['id'], direction='forward', source=_source_view(entry['source']), residue=None,
                  checked_exponents='symbolic, and exactly at 1 to 24'),
             dict(kind='divides', before=str(a - b), after=quotient_note, check='exact',
                  rule='a - b is a multiple of the modulus, so the product is a multiple of the modulus.',
                  rule_id=entry['id'], direction='forward', source=_source_view(entry['source']), residue=None)]
    assumption = f'{n} >= 1 and {symbol} is an integer (at {n} = 0 the expression is 0, also a multiple)'
    return steps, [assumption]


def _divisibility_steps(expr, symbols, modulus, odd, kb, families=REFRAME_FAMILIES):
    """('derived'|'refuted'|'incomplete', payload). A published split has one checked case per residue."""
    import sympy as sp
    if isinstance(symbols, sp.Symbol):
        symbols = [symbols]
    symbols = list(symbols or [])
    witness = _integer_witness(expr, symbols, modulus, odd) if symbols else None
    if not symbols and getattr(expr, 'is_Integer', False):
        number = int(expr)
        if (number % 2 == 0) if odd else (number % modulus != 0):
            witness = ({}, number)
    if witness is not None:
        return 'refuted', witness
    entry = _concept(kb, 'divisibility')
    curated = _curated(kb, 'curated-residues')
    if entry is None or curated is None:
        return 'incomplete', None
    if not symbols:
        if not getattr(expr, 'is_Integer', False):
            return 'incomplete', None
        number = int(expr)
        quotient = (number - 1) // modulus if odd else number // modulus
        shown = modulus * quotient + (1 if odd else 0)
        step = _eq_step(expr, sp.Integer(shown), kind='case', rule=entry['description'], rule_id=entry['id'],
                        direction='forward', source=_source_view(entry['source']), residue=None)
        if step is None:
            return 'incomplete', None
        return 'derived', dict(steps=[step], representation='integer', coverage=f'the integer {expr}')
    direct = _direct_steps(expr, symbols, modulus, odd, kb) if 'residues' in families else None
    if direct:
        return 'derived', dict(steps=direct, representation='direct',
                               coverage='every integer value of ' + ', '.join(s.name for s in symbols),
                               detail='the expression is already the modulus times an integer polynomial')
    factored = _power_difference_steps(expr, modulus, odd, kb) if 'factoring' in families else None
    if factored:
        steps, assumptions = factored
        return 'derived', dict(steps=steps, representation='factoring', assumptions=assumptions,
                               coverage='every exponent covered by the assumption; the factoring identity is the '
                                        'curated rule, also checked for exponents 1 to 24',
                               detail='a**n - b**n = (a - b)*(...), and the modulus divides a - b')
    if 'residues' not in families:
        return 'incomplete', None
    if modulus ** len(symbols) > MAX_CASES:
        return 'incomplete', dict(reason=f'{modulus ** len(symbols)} residue cases exceed the limit of {MAX_CASES}.')
    used = set(expr.free_symbols)
    case_symbols = []
    for symbol in symbols:
        fresh = _fresh_symbol('k' if not case_symbols else 't', used)
        used.add(fresh)
        case_symbols.append(fresh)
    after = ', '.join(f'{s} = {modulus}*{c} + r{i + 1 if len(symbols) > 1 else ""}'
                      for i, (s, c) in enumerate(zip(symbols, case_symbols)))
    steps = [dict(kind='representation', before=str(expr), after=after,
                  check='exact', rule=curated['note'], rule_id=curated['id'], direction='reframe',
                  source=_source_view(curated['source']), residue=None)]
    for residues in itertools.product(range(modulus), repeat=len(symbols)):
        substitution = {s: modulus * c + r for s, c, r in zip(symbols, case_symbols, residues)}
        substituted = sp.expand(expr.subs(substitution))
        divided = substituted - 1 if odd else substituted
        quotient = _integer_quotient(divided, modulus, case_symbols)
        if quotient is None:
            return 'incomplete', None
        factor = sp.Mul(modulus, quotient, evaluate=False)
        shown = sp.Add(factor, 1, evaluate=False) if odd else factor
        step = _eq_step(substituted, shown, kind='case', rule=entry['description'], rule_id=entry['id'],
                        direction='forward', source=_source_view(entry['source']),
                        residue=residues[0] if len(symbols) == 1 else list(residues))
        if step is None:
            return 'incomplete', None
        steps.append(step)
    return 'derived', dict(steps=steps, representation='residues', coverage=_residue_coverage(modulus, len(symbols)),
                           detail='n = m*k + r, with each residue checked by polynomial division')


def _assumption_text(condition):
    import sympy as sp
    if isinstance(condition, sp.Equality):
        return f'{condition.lhs} != {condition.rhs}'
    return f'not ({condition})'


def _sum_identity(body, index, lower, upper, closed):
    """('exact', assumptions) when the sum equals ``closed``, or None. Singular branches become assumptions."""
    import sympy as sp
    try:
        difference = sp.simplify(sp.Sum(body, (index, lower, upper)).doit() - closed)
    except Exception:
        return None
    if difference == 0:
        return 'exact', []
    if not isinstance(difference, sp.Piecewise):
        return None
    assumptions = []
    for expr, condition in difference.args:
        if expr == 0:
            continue
        if condition == True:
            return None
        assumptions.append(_assumption_text(condition))
    return ('exact', assumptions) if assumptions else None


def _series_entry(kb, which):
    for entry in kb['entries']:
        if entry.get('kind') != 'definition_formula':
            continue
        values = set((entry.get('symbols') or {}).values())
        if which == 'arithmetic' and {'S_n', 'a_1', 'a_n'} <= values:
            return entry
        if which == 'geometric' and {'S_n', 'a_1'} <= values and 'r**n' in entry.get('rhs', ''):
            return entry
    return None


def _arithmetic_closed(body, index, lower, upper):
    import sympy as sp
    difference = sp.simplify(body.subs(index, index + 1) - body)
    if difference.has(index):
        return None
    first, last = sp.simplify(body.subs(index, lower)), sp.simplify(body.subs(index, upper))
    count = sp.simplify(upper - lower + 1)
    reverse = sp.simplify(body + body.subs(index, lower + upper - index) - (first + last))
    if reverse != 0:
        return None
    return dict(first=first, last=last, count=count, closed=sp.simplify(count * (first + last) / 2),
                pair=sp.simplify(first + last), reverse_body=body.subs(index, lower + upper - index))


def _geometric_closed(body, index, lower, upper):
    import sympy as sp
    try:
        ratio = sp.simplify(sp.together(body.subs(index, index + 1) / body))
    except Exception:
        return None
    if ratio.has(index) or ratio == 1 or ratio.has(sp.zoo, sp.nan, sp.oo):
        return None
    first = sp.simplify(body.subs(index, lower))
    count = sp.simplify(upper - lower + 1)
    closed = sp.simplify(first * (1 - ratio ** count) / (1 - ratio))
    return dict(ratio=ratio, first=first, count=count, closed=closed)


def _pole_coefficients(body, index):
    import sympy as sp
    try:
        parts = sp.apart(sp.together(body), index)
    except Exception:
        return None
    coefficients = {}
    for term in sp.Add.make_args(parts):
        numerator, denominator = sp.fraction(sp.together(term))
        numerator, denominator = sp.expand(numerator), sp.expand(denominator)
        if sp.degree(denominator, index) != 1 or sp.degree(numerator, index) not in (0, -sp.oo):
            return None
        polynomial = sp.Poly(denominator, index)
        leading = polynomial.LC()
        shift, weight = sp.simplify(polynomial.nth(0) / leading), sp.simplify(numerator / leading)
        key = next((have for have in coefficients if sp.simplify(have - shift) == 0), None)
        if key is None:
            coefficients[shift] = weight
        else:
            coefficients[key] = sp.simplify(coefficients[key] + weight)
    return {shift: weight for shift, weight in coefficients.items() if sp.simplify(weight) != 0}


def _as_telescope(poles, index):
    import sympy as sp
    shifts = list(poles)
    if sp.simplify(sum(poles.values(), sp.Integer(0))) != 0:
        return None

    def partner(shift, distance):
        target = sp.simplify(shift + distance)
        return next((other for other in shifts if sp.simplify(other - target) == 0), None)

    for distance in range(1, 7):
        used, terms, ok = [], [], True
        for shift in sorted(shifts, key=sp.default_sort_key):
            if any(sp.simplify(shift - seen) == 0 for seen in used):
                continue
            other = partner(shift, distance)
            if other is None or sp.simplify(poles[other] + poles[shift]) != 0:
                ok = False
                break
            terms.append((shift, poles[shift]))
            used.extend((shift, other))
        if ok and terms and len(used) == len(shifts):
            return distance, terms
    return None


def _sum_value(body, index, lower, upper, point):
    import sympy as sp
    lo, hi = lower.subs(point), upper.subs(point)
    if not (getattr(lo, 'is_Integer', False) and getattr(hi, 'is_Integer', False)):
        return None
    lo, hi = int(lo), int(hi)
    if hi < lo or hi - lo > 40:
        return None
    total, substituted = sp.Integer(0), body.subs(point)
    for value in range(lo, hi + 1):
        term = substituted.subs(index, value)
        if not getattr(term, 'is_number', False) or term.has(sp.zoo, sp.nan, sp.oo):
            return None
        total += term
    return sp.simplify(total)


def _sum_witness(body, index, lower, upper, rhs):
    import sympy as sp
    symbols = sorted((body.free_symbols | rhs.free_symbols | lower.free_symbols | upper.free_symbols) - {index},
                     key=lambda symbol: symbol.name)
    bounds = lower.free_symbols | upper.free_symbols
    for length in range(1, 8):
        for extra in (2, 3, 4):
            point = {symbol: (length if symbol in bounds else extra) for symbol in symbols}
            try:
                left, right = _sum_value(body, index, lower, upper, point), rhs.subs(point)
            except Exception:
                continue
            if left is None or not getattr(right, 'is_number', False) or right.has(sp.zoo, sp.nan, sp.oo):
                continue
            if sp.simplify(left - right) != 0:
                return {str(symbol): str(value) for symbol, value in point.items()}, str(left), str(right)
    return None


def _top_level_product(text):
    """Split ``left * right`` on a * that is not inside brackets and not part of **."""
    normalized = text.replace('×', '*').replace('·', '*').replace('^', '**')
    depth = 0
    for index, character in enumerate(normalized):
        if character == '(':
            depth += 1
        elif character == ')':
            depth -= 1
        elif character == '*' and depth == 0 and normalized[index:index + 2] != '**' and (index == 0 or normalized[index - 1] != '*'):
            return normalized[:index].strip(), normalized[index + 1:].strip()
    return None


def _as_count(expr):
    if getattr(expr, 'is_Integer', False) and 2 <= int(expr) <= MAX_UNFOLD:
        return int(expr)
    return None


def _explain_product(text, rhs, kb):
    """Repeated addition for a product whose repetition count is an integer from 2 to 12."""
    import sympy as sp
    from cpu_llm.math_node import MathInputError, parse
    parts = _top_level_product(text)
    if parts is None:
        return None
    try:
        left, right = parse(parts[0]), parse(parts[1])
    except MathInputError:
        return None
    if not all(isinstance(e, sp.Expr) for e in (left, right)):
        return None
    count, addend, number = _as_count(right), left, right
    if count is None:
        count, addend, number = _as_count(left), right, left
    if count is None:
        too_big = any(getattr(side, 'is_Integer', False) and int(side) > MAX_UNFOLD for side in (left, right))
        reason = (f'Multiplication is not unfolded when the number of copies is above {MAX_UNFOLD}. '
                  'A large product is not expanded into a sum.') if too_big else (
                  'Multiplication is unfolded only when one factor is an integer from 2 to 12.')
        return dict(status='incomplete', steps=[], result=None, reason=reason)
    concept = _concept(kb, 'multiplication')
    if concept is None:
        return None
    copies = sp.Add(*[addend] * count, evaluate=False)
    product = sp.Mul(addend, number, evaluate=False)
    step = _eq_step(product, copies, kind='explanation', rule=concept['description'], rule_id=concept['id'],
                    direction='forward', source=_source_view(concept['source']))
    if step is None:
        return None
    steps = [step]
    result = copies
    if getattr(addend, 'is_Integer', False):
        total = sp.Integer(int(addend) * count)
        added = _eq_step(copies, total, kind='algebra', rule='add the copies', source=None)
        if added is None:
            return None
        steps.append(added)
        result = total
    if rhs is not None and check_equal(result, rhs) != 'exact':
        return dict(status='refuted', steps=[], result=None,
                    counterexample=dict(at={}, lhs=str(result), rhs=str(rhs)),
                    reason='The two sides are not equal, so there is nothing to explain.')
    return dict(status='derived', steps=steps, result=result, concepts=['multiplication'],
                representation='repeated_addition',
                reframing=dict(name='repeated_addition', origin='openstax', made_derivation_possible=True,
                               detail='multiplication unfolded into addition', rule_id=concept['id']))


def _explain_square(expr, rhs, kb):
    """(a + b)**2 from the product property and the distributive property, then collecting like terms."""
    import sympy as sp
    if not (isinstance(expr, sp.Pow) and expr.exp == 2 and isinstance(expr.base, sp.Add) and len(expr.base.args) == 2):
        return None
    product = _entry_lhs(kb, 'a**m*a**n', 'a**(m + n)')
    distributive = _entry_lhs(kb, 'a*(b + c)', 'a*b + a*c')
    if product is None or distributive is None:
        return None
    left, right = expr.base.args
    with sp.evaluate(False):
        multiplied = expr.base * expr.base
        distributed = left * (left + right) + right * (left + right)
        expanded = left * left + left * right + right * left + right * right
    target = sp.expand(expr)
    statement = lambda entry: f'{entry["lhs"]} = {entry["rhs"]}'
    steps = [
        _eq_step(expr, multiplied, kind='rule', rule=statement(product), rule_id=product['id'], direction='backward',
                 source=_source_view(product['source'])),
        _eq_step(multiplied, distributed, kind='rule', rule=statement(distributive), rule_id=distributive['id'],
                 direction='forward', source=_source_view(distributive['source'])),
        _eq_step(distributed, expanded, kind='rule', rule=statement(distributive), rule_id=distributive['id'],
                 direction='forward', source=_source_view(distributive['source'])),
        _eq_step(expanded, target, kind='algebra', rule='collect like terms', source=None),
    ]
    if any(step is None for step in steps):
        return None
    if rhs is not None and check_equal(target, rhs) != 'exact':
        return dict(status='refuted', steps=[], result=None,
                    counterexample=dict(at={}, lhs=str(target), rhs=str(rhs)),
                    reason='The two sides are not equal, so there is nothing to explain.')
    return dict(status='derived', steps=steps, result=target, concepts=[],
                representation='distributivity',
                reframing=dict(name='distributivity', origin='openstax', made_derivation_possible=True,
                               detail='the square expanded from the distributive property',
                               rule_id=distributive['id']))


def _solve_explain(parsed, kb, families):
    from cpu_llm.math_node import MathInputError, parse
    import sympy as sp
    rhs = None
    if parsed.get('rhs_text'):
        try:
            rhs = parse(parsed['rhs_text'])
        except MathInputError as exc:
            return dict(status='needs_clarification', reason=str(exc), steps=[])
        if not isinstance(rhs, sp.Expr):
            return dict(status='needs_clarification', reason='Expected an expression.', steps=[])
    product = _explain_product(parsed['text'], rhs, kb) if 'repeated_addition' in families else None
    if product is not None:
        return product
    try:
        expr = parse(parsed['text'])
    except MathInputError as exc:
        return dict(status='needs_clarification', reason=str(exc), steps=[])
    square = _explain_square(expr, rhs, kb) if 'distributivity' in families and isinstance(expr, sp.Expr) else None
    if square is not None:
        return square
    return dict(status='incomplete', steps=[], result=None,
                reason='Explanation steps cover a small product, as repeated addition, and (a + b)**2, '
                       'from the distributive property.')


def _solve_divisible(parsed, kb, families=REFRAME_FAMILIES):
    expr, modulus, odd = parsed['start'], parsed['modulus'], parsed.get('parity') == 'odd'
    symbols = sorted(expr.free_symbols, key=lambda symbol: symbol.name)
    status, payload = _divisibility_steps(expr, symbols, modulus, odd, kb, families)
    if status == 'refuted':
        where, number = payload
        return dict(status='refuted', steps=[],
                    counterexample=dict(at=where, lhs=str(number), rhs=('odd' if odd else f'multiple of {modulus}')),
                    reason='The expression fails the claim at the integer shown.')
    if status != 'derived':
        return dict(status='incomplete', steps=[],
                    reason=(payload or {}).get('reason') or
                    'No direct factor, factoring rule or residue split gave exact integer multiples, and no '
                    'counterexample was found.')
    names = ['divisibility', 'multiple of a number']
    if parsed.get('parity'):
        names.append('even integer' if not odd else 'odd integer')
    representation = payload['representation']
    origin = 'openstax' if representation in ('integer',) else 'curated'
    return dict(status='derived', steps=payload['steps'], result=str(expr), concepts=names,
                representation=representation, coverage=payload['coverage'],
                assumptions=payload.get('assumptions') or [],
                reframing=dict(name=representation, origin=origin,
                               made_derivation_possible=representation not in ('integer', 'direct'),
                               detail=payload.get('detail') or ''))


def _solve_sum(parsed, kb, families):
    import sympy as sp
    body, index, lower, upper = parsed['start'], parsed['index'], parsed['lower'], parsed['upper']
    rhs = parsed.get('target')
    total = sp.Sum(body, (index, lower, upper))
    arithmetic = _arithmetic_closed(body, index, lower, upper)
    found = None
    if arithmetic is not None and 'pairing' in families:
        identity = _sum_identity(body, index, lower, upper, arithmetic['closed'])
        entry = _series_entry(kb, 'arithmetic')
        if identity is not None and entry is not None:
            pair = _eq_step(sp.Add(body, arithmetic['reverse_body'], evaluate=False), arithmetic['pair'],
                            kind='representation',
                            rule='Pair each term with the term the same distance from the other end.',
                            rule_id='curated-pairing', direction='reframe', shows_equality=True,
                            source=_source_view({'origin': 'curated', 'section': 'Pairing'}))
            formula = dict(kind='rule', before=str(total), after=str(arithmetic['closed']), check=identity[0],
                           rule=entry.get('source_formula') or f'{entry["lhs"]} = {entry["rhs"]}',
                           rule_id=entry['id'], direction='forward', source=_source_view(entry['source']))
            if pair is not None and identity[0] == 'exact':
                found = ('pairing', [pair, formula], arithmetic['closed'], identity[1], entry)
    if found is None and 'geometric' in families:
        geometric = _geometric_closed(body, index, lower, upper)
        if geometric is not None:
            identity = _sum_identity(body, index, lower, upper, geometric['closed'])
            entry = _series_entry(kb, 'geometric')
            if identity is not None and identity[0] == 'exact' and entry is not None:
                formula = dict(kind='rule', before=str(total), after=str(geometric['closed']), check='exact',
                               rule=entry.get('source_formula') or f'{entry["lhs"]} = {entry["rhs"]}',
                               rule_id=entry['id'], direction='forward', source=_source_view(entry['source']))
                found = ('geometric', [formula], geometric['closed'], identity[1], entry)
    if found is None and 'telescoping' in families:
        poles = _pole_coefficients(body, index)
        telescope = _as_telescope(poles, index) if poles else None
        if telescope is not None:
            distance, terms = telescope
            term = sum(weight / (index + shift) for shift, weight in terms)
            difference = sp.simplify(body - (term - term.subs(index, index + distance)))
            if difference == 0:
                closed = sp.simplify(sum((term.subs(index, lower + offset) - term.subs(index, upper + 1 + offset)
                                          for offset in range(distance)), sp.Integer(0)))
                identity = _sum_identity(body, index, lower, upper, closed)
                if identity is not None and identity[0] == 'exact':
                    decomposition = _eq_step(body, sp.Add(term, -term.subs(index, index + distance), evaluate=False),
                                         kind='algebra', rule='partial fractions', source=None)
                    summed = dict(kind='representation', before=str(total), after=str(closed), check='exact',
                              shows_equality=True,
                              rule='A sum of f(k) - f(k + d) cancels, leaving the unpaired ends.',
                              rule_id='curated-telescoping', direction='reframe',
                              source=_source_view({'origin': 'curated', 'section': 'Telescoping'}))
                    if decomposition is not None:
                        found = ('telescoping', [decomposition, summed], closed, identity[1], None)
    if found is None:
        if rhs is not None:
            witness = _sum_witness(body, index, lower, upper, rhs)
            if witness is not None:
                return dict(status='refuted', steps=[], counterexample=dict(at=witness[0], lhs=witness[1], rhs=witness[2]),
                            reason='The sum and the claimed value differ at the point shown.')
        return dict(status='incomplete', steps=[],
                    reason='The sum is not an arithmetic series, a geometric series, or a partial-fraction telescope '
                           'within the checked forms.')
    name, steps, closed, assumptions, entry = found
    if rhs is not None and check_equal(closed, rhs) != 'exact':
        witness = _sum_witness(body, index, lower, upper, rhs)
        if witness is not None:
            return dict(status='refuted', steps=[], counterexample=dict(at=witness[0], lhs=witness[1], rhs=witness[2]),
                        reason='The sum and the claimed value differ at the point shown.')
        return dict(status='incomplete', steps=[],
                    reason='A closed form was found, but it does not match the claimed right-hand side exactly.')
    if rhs is not None and closed != rhs:
        bridge = _eq_step(closed, rhs, kind='algebra', rule='simplify', source=None)
        if bridge is None:
            return dict(status='incomplete', steps=[], reason='The closed form did not simplify to the claimed value.')
        steps = steps + [bridge]
        closed = rhs
    origin = 'curated' if name == 'telescoping' else 'openstax'
    detail = {'pairing': 'terms paired from the outside, then the arithmetic-series formula',
              'geometric': 'the geometric-series formula',
              'telescoping': 'partial fractions, then cancellation of a telescoping sum'}[name]
    concepts = ['arithmetic series', 'nth partial sum'] if name == 'pairing' else (
        ['geometric series', 'nth partial sum'] if name == 'geometric' else ['nth partial sum', 'series'])
    return dict(status='derived', steps=steps, result=str(closed), assumptions=assumptions, concepts=concepts,
                representation=name, coverage=None,
                reframing=dict(name=name, origin=origin, made_derivation_possible=True, detail=detail,
                               rule_id=None if entry is None else entry['id']))


def _solve_exponential(parsed, kb):
    goal = parsed.get('target')
    solved = _exponential_steps(parsed['start'], goal, kb)
    if solved is None:
        return None
    steps, result = solved
    if any(step.get('check') != 'exact' for step in steps):
        return None
    return dict(status='derived', steps=steps, result=str(result), assumptions=[],
                representation='exponential', concepts=[],
                reframing=dict(name='exponential', origin='curated', made_derivation_possible=True,
                               detail='sine and cosine replaced by their exponential forms',
                               rule_id='curated-euler-sin'))


def _solve_quadratic_residue(parsed, kb):
    """A witness x with x**2 = r (mod m), or every residue x = 0..m-1 checked when there is none."""
    value, modulus, wanted = parsed['value'], parsed['modulus'], parsed['residue']
    entry = _curated(kb, 'curated-quadratic-residue')
    if entry is None:
        return dict(status='incomplete', steps=[], reason='The knowledge base has no definition of a quadratic residue.')
    target = value % modulus
    witness = next((x for x in range(modulus) if x * x % modulus == target), None)
    source = _source_view(entry['source'])
    if witness is not None:
        quotient = (witness * witness - value) // modulus
        step = dict(kind='witness', before=f'{witness}**2', after=f'{value} + {modulus}*{quotient}', check='exact',
                    rule=entry['note'], rule_id=entry['id'], direction='forward', source=source, residue=None)
        if witness * witness != value + modulus * quotient:
            return dict(status='incomplete', steps=[], reason='The witness failed its check.')
        if not wanted:
            return dict(status='refuted', steps=[], counterexample=dict(at={'x': str(witness)}, lhs=f'{witness}**2',
                        rhs=f'{value} (mod {modulus})'), reason='A square is congruent to the value, so it is a residue.')
        return dict(status='derived', steps=[step], result=str(value), concepts=['quadratic residue'],
                    representation='residues', coverage=f'one witness, x = {witness}',
                    reframing=dict(name='residues', origin='curated', made_derivation_possible=True,
                                   detail='a square congruent to the value'))
    if wanted:
        return dict(status='refuted', steps=[], counterexample=dict(at={'x': f'0..{modulus - 1}'}, lhs='x**2',
                    rhs=f'never {target} (mod {modulus})'), reason='No square is congruent to the value.')
    squares = sorted({x * x % modulus for x in range(modulus)})
    step = dict(kind='exhaustive', before=f'x**2 (mod {modulus}) for x = 0..{modulus - 1}',
                after=f'{len(squares)} distinct squares; {target} is not among them', check='exact',
                rule=entry['note'], rule_id=entry['id'], direction='forward', source=source, residue=None)
    return dict(status='derived', steps=[step], result=str(value), concepts=['quadratic residue'],
                representation='residues', coverage=_residue_coverage(modulus),
                reframing=dict(name='residues', origin='curated', made_derivation_possible=True,
                               detail='every residue checked'))


def _solve_parsed(parsed, kb, families):
    kind = parsed['kind']
    if kind in ('show', 'simplify'):
        return _solve_exponential(parsed, kb) if 'exponential' in families else None
    if kind == 'quadratic_residue':
        return _solve_quadratic_residue(parsed, kb) if 'residues' in families else None
    if kind == 'divisible':
        if not families & {'residues', 'factoring'}:
            return None
        return _solve_divisible(parsed, kb, families)
    if kind == 'sum':
        return _solve_sum(parsed, kb, families)
    if kind == 'explain':
        return _solve_explain(parsed, kb, families)
    return None


def _origins_label(steps):
    """'openstax', 'curated', or 'mixed' from the steps that were actually published."""
    found = set()
    for step in steps:
        source = step.get('source') or {}
        if source.get('origin') == 'curated':
            found.add('curated')
        elif source.get('book') or source.get('origin') == 'openstax':
            found.add('openstax')
    if found == {'curated', 'openstax'}:
        return 'mixed'
    if len(found) == 1:
        return next(iter(found))
    return None


def _families_of(reframe):
    """Every family, none, or the named subset. ``True`` and ``False`` keep their existing meaning."""
    if reframe is True:
        return REFRAME_FAMILIES
    if reframe is False or reframe is None or reframe == set() or reframe == frozenset():
        return frozenset()
    if isinstance(reframe, (set, frozenset)):
        unknown = set(reframe) - REFRAME_FAMILIES
        if unknown:
            raise ValueError(f'Unknown reframing family: {", ".join(sorted(unknown))}.')
        return frozenset(reframe)
    raise TypeError('reframe must be True, False, or a set of family names.')


def _attach(receipt, solved, kb):
    receipt['steps'] = solved.get('steps', [])
    receipt['status'] = solved['status']
    receipt['result'] = None if solved.get('result') is None else str(solved['result'])
    receipt['assumptions'] = list(solved.get('assumptions') or [])
    receipt['coverage'] = solved.get('coverage')
    receipt['representation'] = solved.get('representation')
    receipt['reframing'] = solved.get('reframing')
    if receipt.get('reframing') and receipt['steps']:
        label = _origins_label(receipt['steps'])
        if label:
            receipt['reframing'] = dict(receipt['reframing'], origin=label)
    receipt['concepts'] = _concepts_named(kb, solved.get('concepts') or [])
    if solved.get('counterexample'):
        receipt['counterexample'] = solved['counterexample']
    if solved.get('reason'):
        receipt['reason'] = solved['reason']
    if solved.get('goal'):
        receipt['goal'] = solved['goal']
    if receipt['status'] in ('derived', 'derived_approximate'):
        if not receipt['steps'] or any(step.get('check') == 'failed' for step in receipt['steps']):
            receipt.update(status='incomplete', steps=[], final_check=None,
                           reason='A step failed its check; the derivation is not published.')
        else:
            receipt['final_check'] = 'exact' if all(step.get('check') == 'exact' for step in receipt['steps']) else 'numeric'
    return receipt


def _derive_written(parsed, kb, rules, seconds, max_states):
    """Milestone 2: search in the form the problem was written in."""
    receipt = _blank(parsed['problem'] if 'problem' in parsed else '')
    start, target = parsed['start'], parsed.get('target')
    receipt['goal'] = parsed.get('goal')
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
        back, reached_back, more, stop_back = search(target, chosen, goal=start, seconds=seconds, max_states=max_states)
        explored += more
        if reached_back:
            state, reached, stop = back, True, None
            state.path = tuple((after, before, step) for before, after, step in reversed(back.path))
    receipt['states_explored'] = explored
    steps = _render(state.path)
    final = state.path[-1][1] if state.path else start
    receipt['result'] = str(final)
    receipt['steps'] = steps
    if any(step['check'] == 'failed' for step in steps):
        receipt.update(status='incomplete', steps=[],
                       reason='A step failed its check; the derivation is not published.')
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
    receipt['representation'] = 'written'
    return receipt


def derive(problem, *, kb=None, rules=None, seconds=DEFAULT_SECONDS, max_states=MAX_STATES, reframe=True):
    """The Derive receipt for one problem (pure; no database).

    The written form is searched first. When that is incomplete and reframing is on, ``derive_reframe``
    supplies the other representations and each is searched. A published derivation names the representation
    that made it possible, and ``reframing.origin`` is ``openstax``, ``curated``, or ``mixed`` according to
    the steps that were published. ``reframe=False`` measures the written form alone. A set of family names
    keeps only those families: exponential, residues, pairing, telescoping, geometric, repeated_addition,
    distributivity.
    """
    from cpu_llm.derive_kb import load_kb
    families = _families_of(reframe)
    kb = kb or load_kb()
    rules = rules if rules is not None else load_rules(kb)
    started = time.monotonic()
    parsed = _parse_problem(problem)
    if parsed.get('error'):
        receipt = _blank(problem)
        receipt.update(status='needs_clarification', reason=parsed['error'],
                       seconds=round(time.monotonic() - started, 3))
        return receipt
    parsed['problem'] = problem
    written = None
    if parsed['kind'] in ('show', 'simplify'):
        written = _derive_written(parsed, kb, rules, seconds, max_states)
        written['problem'] = problem
        written['seconds'] = round(time.monotonic() - started, 3)
        if written['status'] in ('derived', 'derived_approximate', 'refuted') or not families:
            return written
    elif not families:
        receipt = _blank(problem)
        receipt.update(goal=parsed.get('goal'), status='incomplete', stop_reason='reframing_disabled',
                       seconds=round(time.monotonic() - started, 3),
                       reason='This problem needs a change of representation, and reframing is switched off.')
        return receipt
    solved = _solve_parsed(parsed, kb, families) if families else None
    if solved is not None and solved.get('status') in ('derived', 'derived_approximate', 'refuted', 'needs_clarification'):
        receipt = _blank(problem)
        receipt['goal'] = parsed.get('goal')
        _attach(receipt, solved, kb)
        receipt['reframings_tried'] = [item['name'] for item in _candidates(parsed)]
        receipt['seconds'] = round(time.monotonic() - started, 3)
        return receipt
    if written is not None:
        written['reframings_tried'] = [item['name'] for item in _candidates(parsed)]
        written['seconds'] = round(time.monotonic() - started, 3)
        return written
    receipt = _blank(problem)
    receipt['goal'] = parsed.get('goal')
    if solved is not None:
        _attach(receipt, solved, kb)
    else:
        receipt.update(status='incomplete', reason='No reframing produced a checked derivation.')
    receipt['reframings_tried'] = [item['name'] for item in _candidates(parsed)]
    receipt['seconds'] = round(time.monotonic() - started, 3)
    return receipt


def format_derivation(receipt):
    lines = [f'Derive: {receipt["problem"]}', f'Status: {receipt["status"]}.']
    reframing = receipt.get('reframing')
    if reframing and reframing.get('made_derivation_possible'):
        lines.append(f'Reframing: {reframing["name"]} ({reframing["origin"]}) made the derivation possible. '
                     f'{reframing.get("detail", "")}')
    if receipt.get('coverage'):
        lines.append(f'Coverage: {receipt["coverage"]}.')
    if receipt.get('assumptions'):
        lines.append('Assumptions: ' + '; '.join(receipt['assumptions']) + '.')
    for concept in receipt.get('concepts', [])[:3]:
        lines.append(f'Definition ({concept["concept"]}): {concept["description"]} [{concept["source"]}]')
    for number, step in enumerate(receipt.get('steps', []), 1):
        lines.append(_format_step(number, step))
    if receipt.get('counterexample'):
        c = receipt['counterexample']
        lines.append(f'Counterexample at {c["at"]}: left side {c["lhs"]}, right side {c["rhs"]}.')
    if receipt.get('reason'):
        lines.append(receipt['reason'])
    return '\n'.join(lines)


def _format_step(number, step):
    source = step.get('source')
    if source and source.get('origin') == 'curated':
        cite = ' [curated representation; not a textbook quotation]'
    elif source and source.get('book'):
        cite = f' [{source["book"]}, {source["section"]}]'
    else:
        cite = ' [algebra]'
    if step.get('kind') == 'representation' and not step.get('shows_equality'):
        return f'{number}. Reframe: {step["rule"]}{cite}; check: {step["check"]}'
    if step.get('kind') == 'case':
        return (f'{number}. Case residue {step.get("residue")}: {step["before"]}  =  {step["after"]}   '
                f'by {step["rule"]}{cite}; check: {step["check"]}')
    return f'{number}. {step["before"]}  =  {step["after"]}   by {step["rule"]}{cite}; check: {step["check"]}'


# ----------------------------------------------------------------------------
# ask() wiring: seed detection, option validation, and the response envelope.
# Mirrors cpu_llm.math_node (validate_compute_option / math_seed / execute_math)
# so the Derive node is reachable through the flag-routing contract.
# ----------------------------------------------------------------------------

MAX_DERIVE_SECONDS = 120.0
DERIVE_STAGES = ['derive_unfold', 'derive_connect', 'derive_check']

# Only the "Derive:" prefix is a strippable forced marker. "Show"/"Prove"/
# "Verify" are part of the Derive grammar itself, so they are recognised by
# _parse_problem rather than stripped here.
_DERIVE_PREFIX = re.compile(r'^\s*derive\s*[:\-]\s+(?P<problem>.+)$', re.I | re.S)

# Grammar kinds that Derive claims from a bare message. "simplify" is left to
# the Math node (overlapping surface form) and "explain" is avoided (free-text
# body that could hijack ordinary questions).
_DERIVE_NATURAL = frozenset({'show', 'divisible', 'quadratic_residue', 'sum'})

# A derive() receipt status mapped to a published answer_status.
_DERIVE_STATUS = {
    'derived': 'computed',
    'derived_approximate': 'computed_approximate',
    'refuted': 'unsupported',
    'incomplete': 'partial',
    'needs_clarification': 'needs_clarification',
}


def validate_derive_option(option):
    """Normalise the ``derive`` ask() option to None or a settings dict."""
    if option is None or option is False:
        return None
    if option is True:
        return dict(problem=None, max_seconds=DEFAULT_SECONDS, reframe=True)
    if not isinstance(option, dict) or set(option) - {'problem', 'max_seconds', 'reframe'}:
        raise ValueError('derive must be a boolean or an object with optional problem, max_seconds and reframe')
    problem = option.get('problem')
    if problem is not None and (not isinstance(problem, str) or not problem.strip()):
        raise ValueError('derive.problem must be a nonempty string')
    seconds = option.get('max_seconds', DEFAULT_SECONDS)
    if type(seconds) not in (int, float) or not 0 < seconds <= MAX_DERIVE_SECONDS:
        raise ValueError(f'derive.max_seconds must be in (0, {MAX_DERIVE_SECONDS:g}]')
    reframe = option.get('reframe', True)
    if not isinstance(reframe, bool):
        raise ValueError('derive.reframe must be a boolean')
    return dict(problem=problem, max_seconds=float(seconds), reframe=reframe)


def derive_seed(message, *, forced=False):
    """(problem_text, natural) for a Derive request, or None for another route."""
    text = (message or '').strip()
    match = _DERIVE_PREFIX.match(text)
    if match:
        return match['problem'].strip(), False
    if forced:
        return text, False
    try:
        parsed = _parse_problem(text)
    except Exception:                               # a seed probe never raises
        return None
    if parsed.get('error') or parsed.get('kind') not in _DERIVE_NATURAL:
        return None
    return text, True


def execute_derive(app, message, problem, *, options=None, strict=False):
    """Run the Derive node and wrap its receipt in the standard response envelope."""
    options = options or dict(problem=None, max_seconds=DEFAULT_SECONDS, reframe=True)
    started = time.monotonic()

    def result(status, text, receipt=None, answer=None):
        response = dict(message=message, tenant_id=app.tenant_id, status=status, answer_status=status, answer=answer,
                        audit_passed=False, answer_evidence=[], reply=dict(text=text, body=text),
                        needs_clarification=status == 'needs_clarification',
                        judgment=dict(outcome=status, complete=status in {'computed', 'computed_approximate'}),
                        routing=dict(schema='flag-routing-contract-v1', executed_nodes=[], post_stages=list(DERIVE_STAGES)))
        if receipt is not None:
            response['derive'] = receipt
        return response

    if app.guard.check(message).decision != 'allow':
        return result('blocked', 'Request blocked.')
    problem = options.get('problem') or problem
    try:
        receipt = derive(problem, seconds=options['max_seconds'], reframe=options.get('reframe', True))
    except Exception as exc:                         # never let a solver failure escape as an answer
        blank = _blank(problem)
        blank.update(status='incomplete', reason=f'{type(exc).__name__}: {exc}'[:300],
                     seconds=round(time.monotonic() - started, 3))
        return result('partial', 'The derivation could not be completed; no result is published.', blank)
    receipt['seconds'] = round(time.monotonic() - started, 3)
    published = _DERIVE_STATUS.get(receipt.get('status'), 'unsupported')
    if strict and published == 'computed_approximate':
        return result('unsupported', 'Strict evidence mode publishes only exactly checked derivations; this one '
                      'has only an approximate check.', receipt)
    answer = receipt.get('result') if published in ('computed', 'computed_approximate') else None
    return result(published, format_derivation(receipt), receipt, answer=answer)
