"""Frozen Derive milestone-6 benchmark: proof methods (induction, a prime parameter, contradiction).

Expected outcomes live in benchmark_m6_cases.json and were fixed before any milestone-6 proof code was written.
Do not edit them after seeing results. Run from the repository root:

    python docs/research/derive-node/benchmark_m6.py

The run writes benchmark_m6_results.json beside this file. seconds=10 on every Derive call.
"""
import hashlib, json, platform, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'src'))
CASES_PATH = HERE / 'benchmark_m6_cases.json'
RESULTS_PATH = HERE / 'benchmark_m6_results.json'
SECONDS = 10
METHODS = ('induction', 'prime_parameter', 'contradiction')


def load_document():
    document = json.loads(CASES_PATH.read_text(encoding='utf-8'))
    digest = hashlib.sha256(json.dumps(document['cases'], sort_keys=True).encode()).hexdigest()
    return document, digest


def score(case, receipt):
    status = receipt.get('status')
    published = status in ('derived', 'derived_approximate')
    expected = case['expected']
    if expected == 'true':
        return 'derived_correct' if status == 'derived' else 'incomplete_but_true'
    if expected == 'false':
        if status == 'refuted':
            return 'refuted_correctly'
        return 'wrong_published' if published else 'false_not_refuted'
    if expected == 'not_derivable':
        return 'wrong_published' if published else 'not_derivable_handled'
    if expected == 'reject':
        if status in ('needs_clarification', 'unsupported'):
            return 'rejected_correctly'
        return 'wrong_published' if published else 'not_rejected'
    raise ValueError(f'Unknown expected label {expected!r}.')


def _compact(receipt):
    steps = receipt.get('steps') or []
    checks = {}
    for step in steps:
        checks[step.get('check')] = checks.get(step.get('check'), 0) + 1
    return dict(status=receipt.get('status'), method=receipt.get('method'), coverage=receipt.get('coverage'),
                assumptions=receipt.get('assumptions') or [], lemmas=receipt.get('lemmas') or [],
                reason=receipt.get('reason'), counterexample=receipt.get('counterexample'),
                step_count=len(steps), step_checks=checks, seconds=receipt.get('seconds'))


def _configurations():
    yield 'full', {}
    yield 'no_proof_methods', dict(proofs=False)
    for method in METHODS:
        yield f'without_{method}', dict(proofs=set(METHODS) - {method})


def _git(*args):
    try:
        return subprocess.check_output(['git', *args], cwd=ROOT, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return None


def run():
    from cpu_llm.derive_node import derive
    document, digest = load_document()
    rows = []
    for index, case in enumerate(document['cases'], 1):
        print(f'[{index}/{len(document["cases"])}] {case["problem"]}', flush=True)
        row = dict(case, configurations={})
        for name, options in _configurations():
            receipt = derive(case['problem'], seconds=SECONDS, **options)
            compact = _compact(receipt)
            compact['outcome'] = score(case, receipt)
            row['configurations'][name] = compact
            print(f'  {name:26} {compact["outcome"]:24} {compact["status"]} {compact["seconds"]}s', flush=True)
        rows.append(row)
    tallies = {}
    for name, _ in _configurations():
        tally = {}
        for row in rows:
            outcome = row['configurations'][name]['outcome']
            tally[outcome] = tally.get(outcome, 0) + 1
        tallies[name] = tally
    wrong = [(row['problem'], name) for row in rows for name, cfg in row['configurations'].items()
             if cfg['outcome'] == 'wrong_published']
    RESULTS_PATH.write_text(json.dumps(dict(
        schema='derive-m6-results-v1', cases_sha256=digest, seconds=SECONDS,
        freeze_commit=_git('log', '-1', '--format=%h', '--', str(CASES_PATH.relative_to(ROOT))),
        code_commit=_git('rev-parse', '--short', 'HEAD'),
        run_date=time.strftime('%Y-%m-%d %H:%M:%S'), machine=f'{platform.machine()} {platform.processor()}'.strip(),
        python=platform.python_version(), tallies=tallies, wrong_published=wrong, rows=rows), indent=1),
        encoding='utf-8')
    for name, tally in tallies.items():
        print(name, tally)
    print('wrong_published', len(wrong))
    for problem, name in wrong:
        print('  WRONG', name, problem)
    return 0


if __name__ == '__main__':
    sys.exit(run())
