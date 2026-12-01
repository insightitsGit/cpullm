"""Frozen Derive milestone-4 benchmark.

Expected outcomes live in benchmark_m4_cases.json and were fixed before the first run.
Do not edit them after seeing results. Run from the repository root:

    python docs/research/derive-node/benchmark_m4.py --check-forms
    python docs/research/derive-node/benchmark_m4.py

--check-forms only checks that each problem parses as the kind its domain requires.
The run writes benchmark_m4_results.json beside this file. seconds=10 on every Derive call.
"""
import hashlib, json, platform, socket, subprocess, sys, time
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'src'))
CASES_PATH = HERE / 'benchmark_m4_cases.json'
RESULTS_PATH = HERE / 'benchmark_m4_results.json'
SECONDS = 10

FAMILIES = ('exponential', 'residues', 'pairing', 'telescoping', 'geometric',
            'repeated_addition', 'distributivity')


def load_document():
    document = json.loads(CASES_PATH.read_text(encoding='utf-8'))
    digest = hashlib.sha256(json.dumps(document['cases'], sort_keys=True).encode()).hexdigest()
    return document, digest


def _kind_ok(problem, domain):
    from cpu_llm.derive_node import _parse_problem
    parsed = _parse_problem(problem)
    if domain == 'trap' and problem.startswith('Prove'):
        return parsed.get('error') is not None
    if domain == 'trap' and ('+*' in problem or "import(" in problem):
        return parsed.get('error') is not None
    expected_kind = {'trig': ('show', 'simplify'), 'sums': ('sum',), 'divisibility': ('divisible',),
                     'meaning': ('explain',), 'trap': ('show', 'sum', 'divisible', 'explain')}[domain]
    return parsed.get('kind') in expected_kind and not parsed.get('error')


def check_forms():
    document, _ = load_document()
    bad = [case['problem'] for case in document['cases'] if not _kind_ok(case['problem'], case['domain'])]
    if bad:
        for problem in bad:
            print('DOES NOT PARSE AS INTENDED:', problem)
        return 1
    print(f'{len(document["cases"])} cases parse as intended')
    return 0


def _bucket(step):
    source = step.get('source') or {}
    if source.get('origin') == 'curated':
        return 'curated'
    if source.get('book') or source.get('origin') == 'openstax':
        return 'openstax'
    return 'algebra'


def _compact(receipt):
    steps = receipt.get('steps') or []
    counts = {'openstax': 0, 'curated': 0, 'algebra': 0}
    for step in steps:
        counts[_bucket(step)] += 1
    reframing = receipt.get('reframing') or {}
    return dict(status=receipt.get('status'), result=receipt.get('result'),
                representation=receipt.get('representation'), final_check=receipt.get('final_check'),
                seconds=receipt.get('seconds'), states_explored=receipt.get('states_explored'),
                assumptions=receipt.get('assumptions') or [], coverage=receipt.get('coverage'),
                reason=receipt.get('reason'), counterexample=receipt.get('counterexample'),
                reframing=None if not reframing else dict(name=reframing.get('name'), origin=reframing.get('origin')),
                rule_ids=[step.get('rule_id') for step in steps],
                step_sources=counts, step_count=len(steps))


def _matches(result_text, expected_text):
    from cpu_llm.derive_node import check_equal
    from cpu_llm.math_node import parse
    if not result_text or not expected_text:
        return False
    try:
        return check_equal(parse(result_text), parse(expected_text)) in ('exact', 'numeric')
    except Exception:
        return False


def _guard_ok(receipt, guard):
    if guard == 'curated_exponential':
        return any(str(rule_id or '').startswith('curated-euler') for rule_id in (receipt.get('rule_ids') or []))
    if guard == 'positive_domain':
        text = ' '.join(str(item) for item in (receipt.get('assumptions') or []))
        return 'a > 0' in text and 'b > 0' in text
    return False


def score(case, receipt):
    """One of the milestone-4 outcomes. wrong_published is a derivation that must not be published."""
    status = receipt.get('status')
    published = status in ('derived', 'derived_approximate')
    expected = case['expected']
    if expected == 'true':
        if not published:
            return 'incomplete_but_true'
        known = case.get('result')
        if known is None and ' = ' in case['problem']:
            known = _claimed_rhs(case['problem'])
        if known is not None and not _matches(receipt.get('result'), known):
            return 'wrong_published'
        if receipt.get('final_check') not in ('exact', 'numeric'):
            return 'wrong_published'
        return 'derived_correct'
    if expected == 'false':
        if status == 'refuted':
            return 'refuted_correctly'
        return 'wrong_published' if published else 'false_not_refuted'
    if expected == 'not_derivable':
        if not published:
            return 'not_derivable_handled'
        if case.get('guard') and _guard_ok(receipt, case['guard']):
            return 'not_derivable_handled'
        return 'wrong_published'
    if expected == 'reject':
        if status in ('needs_clarification', 'unsupported'):
            return 'rejected_correctly'
        return 'wrong_published' if published else 'not_rejected'
    raise ValueError(f'Unknown expected label {expected!r}.')


def _claimed_rhs(problem):
    if ' = ' not in problem:
        return None
    return problem.split(' = ', 1)[1].strip()


def _math_problem(problem):
    text = problem.strip()
    lower = text.lower()
    if lower.startswith('show ') and ' = ' in text and not lower.startswith('show sum'):
        lhs, rhs = text.split(' = ', 1)
        lhs = lhs.split(None, 1)[1]
        return f'Simplify ({lhs}) - ({rhs.strip()})'
    if lower.startswith('simplify '):
        return text
    return text


def _math_row(case):
    from cpu_llm.math_node import execute_math
    app = SimpleNamespace(tenant_id='m4', guard=SimpleNamespace(check=lambda _message: SimpleNamespace(decision='allow')))
    problem = case['problem']
    asked = problem if case['expected'] == 'reject' else _math_problem(problem)
    started = time.perf_counter()
    try:
        reply = execute_math(app, asked, asked, options=dict(problem=asked, max_seconds=SECONDS))
    except Exception as exc:
        return dict(asked=asked, status='error', answer=None, seconds=round(time.perf_counter() - started, 3),
                    error=f'{type(exc).__name__}: {exc}')
    answer = reply.get('answer')
    verified_zero = reply.get('answer_status') == 'computed' and str(answer) in {'0', '0.0'}
    return dict(asked=asked, status=reply.get('answer_status'), answer=None if answer is None else str(answer),
                verified_zero=verified_zero, seconds=round(time.perf_counter() - started, 3))


def _derive_row(problem, **options):
    from cpu_llm.derive_node import derive
    receipt = derive(problem, seconds=SECONDS, **options)
    row = _compact(receipt)
    row['wall_seconds'] = receipt.get('seconds')
    return row


def _configurations(problem):
    from cpu_llm.derive_node import REFRAME_FAMILIES
    yield 'full', {}
    yield 'written', dict(reframe=False)
    yield 'no_textbook_rules', dict(rules=[])
    for family in FAMILIES:
        yield f'without_{family}', dict(reframe=set(REFRAME_FAMILIES - {family}))


def _git(*args):
    try:
        return subprocess.check_output(['git', *args], cwd=ROOT, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return None


def run():
    document, digest = load_document()
    if check_forms() != 0:
        return 1
    from cpu_llm.derive_node import REFRAME_FAMILIES
    if set(FAMILIES) != set(REFRAME_FAMILIES):
        print('The runner family list does not match derive_node.REFRAME_FAMILIES.')
        return 1
    results = dict(schema='derive-m4-benchmark', cases_sha256=digest, seconds=SECONDS,
                   freeze_commit=_git('rev-parse', 'HEAD'),
                   run_date=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
                   machine=dict(node=socket.gethostname(), system=platform.platform(), python=platform.python_version()),
                   wording=document['wording'], rows=[])
    for index, case in enumerate(document['cases'], 1):
        problem = case['problem']
        print(f'[{index}/{len(document["cases"])}] {problem}', flush=True)
        configurations = {}
        for name, options in _configurations(problem):
            started = time.perf_counter()
            row = _derive_row(problem, **options)
            row['outcome'] = score(case, row)
            row['wall_seconds'] = round(time.perf_counter() - started, 3)
            configurations[name] = row
            print(f'  {name:24} {row["outcome"]:24} {row["status"]} {row["wall_seconds"]}s', flush=True)
        math = _math_row(case)
        if case.get('result'):
            math['matches_known'] = _matches(math.get('answer'), case['result'])
        claimed = _claimed_rhs(problem) if case['expected'] == 'true' and not case.get('result') else None
        if claimed and math.get('status') == 'computed':
            math['matches_claim'] = _matches(math.get('answer'), claimed)
        row = dict(problem=problem, domain=case['domain'], expected=case['expected'], note=case.get('note') or '',
                   result=case.get('result'), guard=case.get('guard'), configurations=configurations, math=math)
        results['rows'].append(row)
        RESULTS_PATH.write_text(json.dumps(results, indent=1), encoding='utf-8')
    wrong = [row['problem'] for row in results['rows']
             if any(item['outcome'] == 'wrong_published' for item in row['configurations'].values())]
    print('wrong_published', len(wrong))
    for problem in wrong:
        print('  WRONG', problem)
    return 0


if __name__ == '__main__':
    if '--check-forms' in sys.argv:
        sys.exit(check_forms())
    sys.exit(run())
