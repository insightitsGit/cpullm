"""Collatz through the combined loop: the model proposes, the Math node computes, Derive proves.

Claude acted as the external model; ``Proposer`` is its policy, written before the run, and it sees only what
``derive_assist`` sends back (previous failures and the Math node's observations).

- Round 1, computations: every trajectory up to 2e5 reaches 1; for each class r mod 2**16 and 2**20, whether the
  parity steps shared by the whole class bring every n (above a small threshold) below itself.
- Round 2: turn the first descending classes the probe returned into lemmas Derive can check. For n = 2**j k + r
  each step is a statement ("the value is odd", "3v + 1 is divisible by 2**h"), and the last is the identity
  T(n) = (3**a n + c)/2**j. Plus a wrong parity step and the conjecture in words, both sent on purpose.
- Round 3: the next descending class, and the trajectories up to the largest threshold.

What it can show: every n in a class whose lemmas Derive derived drops below itself, so a smallest counterexample
cannot lie there. The classes left (2**k - 1 is always among them) never run out, so this is the "almost all n"
argument of Terras (1976), not the conjecture.

usage: python tools/research/collatz/combined_run.py OUT.json
"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'src'))

PROBLEM = 'Prove the Collatz conjecture: every positive integer reaches 1 under n -> n/2 or 3n + 1'


def class_lemmas(shown):
    """Derive statements for one descending class, from the steps the Math node returned."""
    import sympy as sp
    k = sp.Symbol('k')
    modulus = 2 ** shown['halvings']
    r = shown['residue'] % modulus
    start = f'{modulus}*k + {r}'
    value, text, out = modulus * k + r, f'({start})', []
    steps = shown['steps']
    i = 0
    while i < len(steps):
        if steps[i] == 'odd':
            if i:
                out.append(f'Show {text} is odd')
            value, text = 3 * value + 1, f'3*{text} + 1'
            i += 1
        else:
            h = 0
            while i < len(steps) and steps[i] == 'even':
                h, i = h + 1, i + 1
            out.append(f'Show {text} is divisible by {2 ** h}' if h > 1 else f'Show {text} is even')
            value, text = sp.expand(value / 2 ** h), f'({text})/{2 ** h}'
    a, c, j = shown['odd_steps'], shown['c'], shown['halvings']
    final = sp.expand((3 ** a * (modulus * k + r) + c) / 2 ** j)
    assert sp.expand(value - final) == 0
    out.append(f'Show {text} = {final}')
    return dict(residue=r, modulus=modulus, start=start, result=str(final), statements=out,
                drop=str(sp.expand(modulus * k + r - final)))


class Proposer:
    def __init__(self):
        self.log, self.classes = [], []

    def __call__(self, task):
        obs = [o for o in task['observations'] if o['probe'].get('probe') == 'collatz_descent']
        if task['round'] == 1:
            out = [dict(probe=dict(name='collatz', to=200_000), role='computation',
                        relation='direct check of small n'),
                   dict(probe=dict(name='collatz_descent', power=16, show=[1, 3, 11, 23, 7]),
                        role='computation', relation='classes mod 2**16 that descend'),
                   dict(probe=dict(name='collatz_descent', power=20), role='computation',
                        relation='how the remaining fraction shrinks')]
            note = 'measure first'
        else:
            shown = {s['residue']: s for o in obs for s in o['probe'].get('shown') or [] if 'form' in s}
            wanted = [1, 3] if task['round'] == 2 else [11]
            out = []
            for r in wanted:
                lemma = class_lemmas(shown[r])
                self.classes.append(lemma)
                out += [dict(statement=s, role='lemma', relation=f"class {lemma['start']}") for s in lemma['statements']]
            if task['round'] == 2:
                out += [dict(statement='Show (3*(16*k + 7) + 1)/2 is even', role='lemma',
                             relation='a wrong parity step, sent on purpose'),
                        dict(statement='Every positive integer reaches 1', role='reformulation',
                             relation='the conjecture in words, sent on purpose')]
            else:
                largest = max(o['probe'].get('largest_threshold') or 0 for o in obs)
                out.append(dict(probe=dict(name='collatz', to=max(largest, 2)), role='computation',
                                relation='the n below every class threshold'))
            note = f"classes {[c['start'] for c in self.classes]}"
        self.log.append(dict(round=task['round'], proposals=len(out), note=note,
                             failures_seen=[f['statement'] for f in task['previous_failures']]))
        return dict(proposals=out, missing_concepts=['stopping time', 'parity vector', 'strong induction'],
                    notes=note)


def main():
    from cpu_llm.derive_assist import assist, format_assist
    out = sys.argv[1]
    proposer = Proposer()
    started = time.time()
    receipt = assist(PROBLEM, proposer, seconds=900, proposal_seconds=30)
    print(format_assist(receipt))
    status = {p['statement']: p['status'] for p in receipt['proposals']}
    classes = [dict(c, derived=all(status.get(s) == 'derived' for s in c['statements'])) for c in proposer.classes]
    summary = dict(problem=PROBLEM, status=receipt['status'], open_problem=receipt['open_problem'],
                   rounds=receipt['rounds'], proposer=proposer.log,
                   proposals=[dict(round=p['round'], statement=p['statement'], status=p['status'],
                                   checked_by=p.get('checked_by'), reason=p.get('reason'),
                                   counterexample=p.get('counterexample'), rules=p.get('rules'))
                              for p in receipt['proposals']],
                   classes=classes, kb_coverage=receipt['kb_coverage'],
                   caught_by_math_node=receipt['caught_by_math_node'],
                   false_proposals_caught=receipt['false_proposals_caught'],
                   seconds=round(time.time() - started, 1))
    json.dump(summary, open(out, 'w'), indent=1, default=str)
    print(f"\nstatus={receipt['status']} classes={[(c['start'], c['derived']) for c in classes]} "
          f"caught by Math node={receipt['caught_by_math_node']} seconds={summary['seconds']}")


if __name__ == '__main__':
    main()
