"""Derive assist: an external model proposes, the Derive node decides.

``assist(problem, propose)`` runs the CPU ``derive()`` first. When that does not settle the problem (an open
conjecture, a statement in words, or a claim outside the search), a caller-supplied ``propose`` function (an
external model behind the compound ``ExternalGateway``) suggests lemmas, special cases, necessary conditions or
formal restatements written in the Derive grammar. Every proposal is checked by ``derive()``; only a proposal
that derives is reported as derived, and only as itself:

- the model's label (lemma, reformulation, ...) and its claim that a statement is equivalent to the problem are
  recorded but never trusted; a derived lemma never makes the problem derived;
- a known open problem keeps the status ``open_problem`` whatever the proposals return;
- a proposal that is refuted is reported as a caught false proposal, not dropped silently;
- when a round produces nothing derived, the next round sends the failures and their reasons back so the model
  can rewrite its proposals (at most ``MAX_ROUNDS`` rounds and ``MAX_PROPOSALS`` proposals per round).

Math, Derive and the model together: a proposal may instead name a bounded computation (``probe``, from
``cpu_llm.math_probe.PROBES``), and every grammar statement is first screened by the Math node at small integers.
A statement that fails the screen is false as written and is not sent to Derive; a probe result is computed
evidence for its range only, never a proof, and is sent back to the model as an observation for the next round.

``kb_coverage`` compares the concepts the proposals needed with the Derive knowledge base, so missing
definitions are visible instead of silently weakening the result. Nothing here writes to the knowledge base.
"""
from __future__ import annotations

import re
import time
from typing import Any, Callable

SCHEMA = 'derive-assist-v2'
MAX_ROUNDS = 3
MAX_PROPOSALS = 8
MAX_STATEMENT = 300
PROPOSAL_SECONDS = 6.0
MAX_PROPOSAL_SECONDS = 120.0
ROLES = ('lemma', 'special_case', 'necessary_condition', 'reformulation', 'formalization', 'computation')
PROBE_SECONDS = 15.0
GRAMMAR = ('Simplify <expression>', 'Show <A> = <B>', 'Show <E> is divisible by <m>', 'Show <E> is even',
           'Show <E> is odd', 'Show sum of <E> for <k> from <a> to <b> = <R>', 'Explain <expression> = <value>',
           'Show <r> is a quadratic residue mod <m>', 'Show <r> is a quadratic non-residue mod <m>')
STRATEGIES = ('residues (case split n = m*k + r, modulus <= 30, all variables combined <= 64 cases)',
              'factoring (a**n - b**n has the factor a - b)', 'direct (already m times an integer polynomial)',
              'pairing, geometric and telescoping sums', 'trigonometric identities from the knowledge base')

# Problems that are open in the literature. A match keeps the problem unproven, whatever a proposal returns.
OPEN_PROBLEMS = {
    'collatz': re.compile(r'\bcollatz\b|\b3\s*n\s*\+\s*1\b|\b3x\s*\+\s*1\b|\bsyracuse (?:problem|conjecture)\b', re.I),
    'goldbach': re.compile(r'\bgoldbach\b|\bevery even (?:integer|number)\b.*\b(?:sum of two primes|two primes)\b', re.I),
    'twin_prime': re.compile(r'\btwin primes?\b(?:.*\binfinite|.*\binfinitely)|\btwin prime conjecture\b', re.I),
    'riemann': re.compile(r'\briemann hypothesis\b|\bnon-?trivial zeros?\b.*\bzeta\b', re.I),
    'p_vs_np': re.compile(r'\bp\s*(?:=|!=|vs\.?|versus)\s*np\b', re.I),
    'odd_perfect': re.compile(r'\bodd perfect numbers?\b', re.I),
    'legendre': re.compile(r"\blegendre'?s conjecture\b|\bprime between (?:n\^?2|consecutive squares)\b", re.I),
    'mersenne_infinite': re.compile(r'\binfinitely many mersenne primes\b', re.I),
    'erdos_straus': re.compile(r'\berd[oő]s[\s\-–]+straus\b|\b4\s*/\s*n\s*=\s*1\s*/\s*x\s*\+\s*1\s*/\s*y\s*\+\s*1\s*/\s*z\b', re.I),
}


def open_problem(text: str) -> str | None:
    """The name of a known open problem the text refers to, or None."""
    for name, pattern in OPEN_PROBLEMS.items():
        if pattern.search(text or ''):
            return name
    return None


def kb_concepts(kb) -> set[str]:
    names = {str(e.get('concept') or e.get('name') or '').strip().lower() for e in kb.get('entries', [])}
    names |= {str(e.get('concept') or '').strip().lower() for e in kb.get('curated', [])}
    return {n for n in names if n and len(n) <= 60}


def _known(concept: str, known: set[str]) -> bool:
    words = re.escape(concept)
    return concept in known or any(re.search(rf'\b{words}\b', name) or re.search(rf'\b{re.escape(name)}\b', concept)
                                   for name in known if len(name) >= 4)


def request_task(problem: str, direct: dict, *, kb, round_number: int, failures: list[dict],
                 observations: list[dict] | None = None) -> dict[str, Any]:
    """The structured task sent to the model. It holds the problem and Derive's own findings only."""
    return dict(problem=problem[:2000], round=round_number, direct_status=direct.get('status'),
                direct_reason=str(direct.get('reason') or '')[:400], open_problem=open_problem(problem),
                grammar=list(GRAMMAR), strategies=list(STRATEGIES), roles=list(ROLES),
                max_proposals=MAX_PROPOSALS, previous_failures=failures[:MAX_PROPOSALS],
                observations=(observations or [])[-MAX_PROPOSALS:], probes=_probe_names(),
                frames=_frames(problem),
                known_concepts=sorted(kb_concepts(kb))[:400])


_FRAMES: dict[str, list] = {}


def _frames(problem: str) -> list[dict]:
    """Reframings of a known open problem from the public base relation table (never a tenant's own table)."""
    if not open_problem(problem):
        return []
    if problem not in _FRAMES:
        from cpu_llm.semantic_reframe import reframe, summary
        try:
            _FRAMES[problem] = summary(reframe(problem, check=False))
        except (OSError, ValueError):
            _FRAMES[problem] = []
    return _FRAMES[problem]


def _probe_names() -> dict[str, str]:
    from cpu_llm.math_probe import PROBES
    return dict(PROBES)


SYSTEM = (
    "You assist CPU-LLM's Derive node, a checker that only accepts the grammar listed in the task. You propose; "
    "Derive decides. Never claim that an open problem is solved and never state a proposal as proven. Write each "
    "proposal as one statement in the grammar, using * for multiplication and ** for powers, integer variables "
    "named with single letters other than e and I (they are the constants E and the imaginary unit). Prefer small checkable facts that bear on the problem: lemmas, special cases, "
    "necessary conditions, and formal restatements of a worded problem. When previous_failures is non-empty, "
    "rewrite those proposals using the reasons given (other variables, a smaller modulus, a different "
    "strategy). List the definitions a proof would need in missing_concepts when they are not in "
    "known_concepts. To test a conjecture before proposing a proof, send {\"probe\": {\"name\", \"from\", \"to\", "
    "\"modulus\", \"residues\", \"primes_only\", \"classes\"}, \"role\": \"computation\"} with a name from probes; "
    "its result returns as an observation. A probe is evidence for its range only. frames lists restatements "
    "of the problem deduced from stated term relations; a proposal may work in any of them. "
    "Return JSON {\"proposals\": [{\"statement\", \"role\", \"relation\", \"strategy_hint\"} or {\"probe\", ...}], "
    "\"missing_concepts\": [string], \"notes\": string}.")


def _clean(item: Any) -> dict | None:
    if not isinstance(item, dict):
        return None
    if isinstance(item.get('probe'), dict) and not item.get('statement'):
        from cpu_llm.math_probe import clean_spec
        spec = clean_spec(item['probe'])
        if isinstance(spec, str):
            return None
        relation = item.get('relation') if isinstance(item.get('relation'), str) else ''
        text = f"probe {spec['name']} on [{spec['start']}, {spec['stop']}]"
        if spec.get('power'):
            text = f"probe {spec['name']} mod 2**{spec['power']}"
        elif spec['modulus'] and spec['residues']:
            text += f" mod {spec['modulus']} in {spec['residues'][:12]}"
        if spec.get('forms'):
            text += f" forms {spec['forms']}"
        if spec.get('classes'):
            text += f" outside {len(spec['classes'])} classes"
        return dict(statement=text, role='computation', relation=relation[:300], strategy_hint='',
                    probe=item['probe'])
    statement = item.get('statement')
    if not isinstance(statement, str) or not statement.strip() or len(statement) > MAX_STATEMENT:
        return None
    role = item.get('role') if item.get('role') in ROLES else 'lemma'
    relation = item.get('relation') if isinstance(item.get('relation'), str) else ''
    hint = item.get('strategy_hint') if isinstance(item.get('strategy_hint'), str) else ''
    return dict(statement=statement.strip(), role=role, relation=relation[:300], strategy_hint=hint[:200])


def _families(hint: str):
    from cpu_llm.derive_node import REFRAME_FAMILIES
    named = {name for name in REFRAME_FAMILIES if name in (hint or '').lower()}
    return named or True


def _probe(proposal: dict) -> dict:
    from cpu_llm.math_probe import format_probe, probe
    result = probe(proposal['probe'], seconds=PROBE_SECONDS)
    status = {'computed': 'computed', 'computed_partial': 'computed_partial',
              'counterexample': 'counterexample'}.get(result.get('status'), 'needs_clarification')
    return dict(status=status, reason=format_probe(result), probe=result, checked_by='math_node')


def _screened(proposal: dict) -> dict | None:
    """A refutation from the Math node's integer screen, or None when the statement passed or was not screened."""
    from cpu_llm.math_probe import screen
    result = screen(proposal['statement'])
    if result['status'] != 'refuted':
        return None
    point = ', '.join(f'{k} = {v}' for k, v in result['point'].items())
    detail = result.get('reason') or f"the two sides differ by {result.get('difference')}"
    return dict(status='refuted', reason=f'Math node counterexample at {point}: {detail}.',
                counterexample=dict(point=result['point'], detail=detail), checked_by='math_node')


def _check(proposal: dict, *, kb, rules, seconds: float = PROPOSAL_SECONDS) -> dict:
    """Probe, screen, then Derive. The strategy hint only narrows Derive's search; a miss retries with all families."""
    from cpu_llm.derive_node import derive
    if 'probe' in proposal:
        return _probe(proposal)
    refuted = _screened(proposal)
    if refuted:
        return refuted
    families = _families(proposal['strategy_hint'])
    receipt = derive(proposal['statement'], kb=kb, rules=rules, seconds=seconds, reframe=families)
    if families is not True and receipt['status'] not in ('derived', 'derived_approximate', 'refuted',
                                                            'needs_clarification'):
        receipt = derive(proposal['statement'], kb=kb, rules=rules, seconds=seconds)
    receipt['checked_by'] = 'derive'
    return receipt


def _summary(proposal: dict, receipt: dict, round_number: int) -> dict:
    status = receipt['status']
    out = dict(proposal, round=round_number, status=status, verified=status == 'derived',
               representation=receipt.get('representation'), assumptions=list(receipt.get('assumptions') or []),
               coverage=receipt.get('coverage'), reason=receipt.get('reason'),
               counterexample=receipt.get('counterexample'), checked_by=receipt.get('checked_by'),
               probe=receipt.get('probe'),
               steps=len(receipt.get('steps') or []),
               rules=sorted({s.get('rule_id') for s in receipt.get('steps') or [] if s.get('rule_id')}),
               origins=sorted({(s.get('source') or {}).get('origin') or 'openstax'
                               for s in receipt.get('steps') or [] if s.get('rule_id')}))
    out['label'] = {'derived': 'derived (checked by Derive)', 'derived_approximate': 'derived numerically, not exact',
                    'refuted': 'false: Derive found a counterexample', 'incomplete': 'not derived',
                    'needs_clarification': 'not in the Derive grammar',
                    'computed': 'computed on the whole range (evidence, not proof)',
                    'computed_partial': 'computed on part of the range (evidence, not proof)',
                    'counterexample': 'counterexample computed by the Math node'}.get(status, status)
    if status == 'refuted' and receipt.get('checked_by') == 'math_node':
        out['label'] = 'false: the Math node found a counterexample'
    return out


def assist(problem: str, propose: Callable[[dict], dict | None] | None = None, *, kb=None, rules=None,
           max_rounds: int = MAX_ROUNDS, seconds: float = 30.0,
           proposal_seconds: float = PROPOSAL_SECONDS) -> dict[str, Any]:
    """The assist receipt for ``problem``. ``propose(task) -> dict | None`` is the only external step.

    ``seconds`` bounds the rounds (checked before each round); ``proposal_seconds`` bounds Derive on one
    proposal, capped at ``MAX_PROPOSAL_SECONDS``."""
    from cpu_llm.derive_kb import load_kb
    from cpu_llm.derive_node import derive, load_rules
    started = time.monotonic()
    kb = kb or load_kb()
    rules = rules if rules is not None else load_rules(kb)
    named_open = open_problem(problem)
    direct = derive(problem, kb=kb, rules=rules, seconds=min(15.0, seconds))
    receipt: dict[str, Any] = dict(schema=SCHEMA, problem=problem, open_problem=named_open, direct=direct,
                                   rounds=[], proposals=[], missing_concepts=[], external='not_needed')
    settled = direct['status'] in ('derived', 'refuted') and not named_open
    if settled:
        receipt.update(status=direct['status'], reason='Derive settled the problem without external help.')
        return _finish(receipt, kb, started)
    if propose is None:
        receipt['external'] = 'unavailable'
        receipt.update(status='open_problem' if named_open else direct['status'],
                       reason=_reason(named_open, direct, []))
        return _finish(receipt, kb, started)
    receipt['external'] = 'used'
    failures: list[dict] = []
    observations: list[dict] = []
    seen: set[str] = set()
    for round_number in range(1, max(1, min(max_rounds, MAX_ROUNDS)) + 1):
        if time.monotonic() - started > seconds:
            receipt['stop_reason'] = 'deadline'
            break
        task = request_task(problem, direct, kb=kb, round_number=round_number, failures=failures,
                            observations=observations)
        answer = propose(task)
        record = dict(round=round_number, response='ok' if isinstance(answer, dict) else 'none', accepted=0,
                      rejected=0, derived=0)
        receipt['rounds'].append(record)
        if not isinstance(answer, dict):
            break
        for concept in answer.get('missing_concepts') or []:
            if isinstance(concept, str) and concept.strip() and len(concept) <= 80:
                name = concept.strip().lower()
                if name not in receipt['missing_concepts']:
                    receipt['missing_concepts'].append(name)
        raw = answer.get('proposals') if isinstance(answer.get('proposals'), list) else []
        failures = []
        probed = 0
        for item in raw[:MAX_PROPOSALS]:
            proposal = _clean(item)
            if proposal is None or proposal['statement'] in seen:
                record['rejected'] += 1
                continue
            seen.add(proposal['statement'])
            record['accepted'] += 1
            checked = _summary(proposal, _check(proposal, kb=kb, rules=rules,
                                                seconds=max(0.5, min(proposal_seconds, MAX_PROPOSAL_SECONDS))),
                               round_number)
            receipt['proposals'].append(checked)
            if checked['status'] == 'derived':
                record['derived'] += 1
            elif checked.get('probe') is not None:
                probed += 1
                observations.append(dict(round=round_number, probe=checked['probe'], status=checked['status'],
                                         result=str(checked.get('reason') or '')[:400]))
            else:
                failures.append(dict(statement=checked['statement'], status=checked['status'],
                                     reason=str(checked.get('reason') or '')[:300]))
        record['probed'] = probed
        if record['derived'] and not named_open:
            break
        if not failures and not probed:
            break
    derived = [p for p in receipt['proposals'] if p['status'] == 'derived']
    if named_open:
        status = 'open_problem'
    elif direct['status'] in ('derived', 'refuted'):
        status = direct['status']
    elif derived:
        status = 'lemmas_derived'
    elif not receipt['proposals']:
        status = direct['status']
    else:
        status = 'unresolved'
    receipt.update(status=status, reason=_reason(named_open, direct, derived))
    return _finish(receipt, kb, started)


def _reason(named_open, direct, derived) -> str:
    if named_open:
        text = (f'This is a known open problem ({named_open.replace("_", " ")}). It is not proved here, and no '
                'checked lemma below proves it.')
    elif direct['status'] == 'needs_clarification':
        text = 'The problem is not in the Derive grammar, so the problem itself is not derived.'
    else:
        text = 'Derive did not settle the problem itself.'
    if derived:
        text += f' {len(derived)} proposed statement(s) were derived and are reported only as themselves.'
    return text


def _finish(receipt: dict, kb, started: float) -> dict:
    known = kb_concepts(kb)
    used: set[str] = set()
    for item in receipt['proposals']:
        used.update(item.get('rules') or [])
    receipt['kb_coverage'] = dict(
        missing=[c for c in receipt['missing_concepts'] if not _known(c, known)],
        present=[c for c in receipt['missing_concepts'] if _known(c, known)],
        rules_used=sorted(used),
        curated_rules_used=sorted(r for r in used if r.startswith('curated-')))
    receipt['false_proposals_caught'] = sum(p['status'] == 'refuted' for p in receipt['proposals'])
    receipt['caught_by_math_node'] = sum(p['status'] == 'refuted' and p.get('checked_by') == 'math_node'
                                         for p in receipt['proposals'])
    receipt['computations'] = sum(p.get('probe') is not None for p in receipt['proposals'])
    receipt['counterexample_candidates'] = [p['statement'] for p in receipt['proposals']
                                            if p['status'] == 'counterexample']
    receipt['seconds'] = round(time.monotonic() - started, 3)
    return receipt


def format_assist(receipt: dict) -> str:
    lines = [f"Problem: {receipt['problem']}", f"Status: {receipt['status']}. {receipt.get('reason') or ''}".strip()]
    direct = receipt['direct']
    lines.append(f"Derive on the problem as written: {direct['status']}"
                 + (f" ({direct.get('reason')})" if direct.get('reason') else '') + '.')
    if receipt['proposals']:
        lines.append('Proposed by the external model, tested by the Math node and checked by Derive:')
        for item in receipt['proposals']:
            extra = f"; assumes {'; '.join(item['assumptions'])}" if item.get('assumptions') else ''
            lines.append(f"- [{item['label']}] {item['statement']} (role proposed: {item['role']}{extra})")
            if item['status'] in ('computed', 'computed_partial', 'counterexample') or item.get('checked_by') == 'math_node':
                lines.append(f"  {item.get('reason')}")
    missing = receipt['kb_coverage']['missing']
    if missing:
        lines.append('Knowledge-base gaps named for this problem: ' + ', '.join(missing) + '.')
    return '\n'.join(lines)
