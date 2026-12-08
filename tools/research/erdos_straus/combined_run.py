"""Erdos-Straus through the combined loop: the model proposes, the Math node computes, Derive proves.

Claude acted as the external model. ``Proposer`` is its policy, written down before the run; it sees only the
task ``derive_assist`` sends (previous failures and the Math node's observations) and reacts to them:

- Round 1, two computations: explicit solutions for the hard-class primes up to 2e6, and the hard-class primes
  below BOUND that the 65 single-class families derived earlier leave uncovered (with the most common residues
  modulo primes q in 101..199, to see whether more single-class families would help).
- Round 2: the residues of the uncovered primes are spread evenly, so one more class family covers about 1/200
  of them. Propose instead a three-parameter identity (two denominators divisible by n), a deliberately wrong
  variant of it (the Math node must catch it), the same claim in words (outside the grammar), and a computation
  of how many hard-class primes the three-parameter form represents.
- Round 3: if the computation left primes out, propose a four-parameter identity in which only one denominator
  is divisible by n, and compute the coverage of both forms together.

Coverage counts only forms that Derive derived in the same run. Nothing here proves the conjecture: the forms
cover the primes that the bounded search represents, for primes below BOUND.

usage: python tools/research/erdos_straus/combined_run.py OUT.json [BOUND]
"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'src'))

HARD = [1, 121, 169, 289, 361, 529]
QS = [q for q in range(101, 200) if all(q % d for d in range(2, int(q ** 0.5) + 1))]
PROBLEM = 'Prove the Erdos-Straus conjecture: 4/n = 1/x + 1/y + 1/z has a solution for every n >= 2'
FAMILIES = Path(__file__).resolve().parents[3] / 'docs/research/derive-node/erdos_straus_families.json'
N1 = '(4*a*m*k - 4*a - m)'
N2 = '((4*u*v*w - 1)*j - 4*v**2*w)'
TYPE2 = f'Show 4/{N1} = 1/(a*(m*k - 1)) + 1/(a*k*{N1}) + 1/(a*k*(m*k - 1)*{N1})'
WRONG = f'Show 4/{N1} = 1/(a*(m*k + 1)) + 1/(a*k*{N1}) + 1/(a*k*(m*k + 1)*{N1})'
TYPE1 = f'Show 4/{N2} = 1/(v*w*(u*j - v)) + 1/(u*v*w*{N2}) + 1/(u*w*(u*j - v)*{N2})'


def known_classes():
    data = json.loads(FAMILIES.read_text())
    return [[f['M'], f['r']] for f in data['base_families_mod_840'] + data['extended_families']]


class Proposer:
    def __init__(self, bound):
        self.bound, self.log = bound, []

    def forms_probe(self, forms):
        return dict(probe=dict(name='outside_es_forms', to=self.bound, modulus=840, residues=HARD, forms=forms),
                    role='computation', relation=f'hard-class primes not represented by {forms}')

    def __call__(self, task):
        obs = {o['probe'].get('probe'): o for o in task['observations']}
        if task['round'] == 1:
            out = [dict(probe=dict(name='erdos_straus', to=2_000_000, modulus=840, residues=HARD, primes_only=True),
                        role='computation', relation='explicit solutions on the hard classes'),
                   dict(probe=dict(name='outside_classes', to=self.bound, modulus=840, residues=HARD,
                                   classes=known_classes(), report_moduli=QS[:20]),
                        role='computation', relation='hard-class primes the derived class families leave')]
            note = 'measure what the existing families leave'
        elif task['round'] == 2:
            out = [dict(statement=TYPE2, role='lemma', relation='n = 4amk - 4a - m has a solution (type II)'),
                   dict(statement=WRONG, role='lemma', relation='a sign error, sent on purpose'),
                   dict(statement='Every prime is of the form 4*a*m*k - 4*a - m', role='reformulation',
                        relation='an over-claim in words, sent on purpose'),
                   self.forms_probe(['emk'])]
            note = f"uncovered primes look evenly spread: {obs['outside_classes']['result'][:160]}"
        else:
            left = obs['outside_es_forms']['probe'].get('outside')
            out = [] if not left else [
                dict(statement=TYPE1, role='lemma', relation='n = (4uvw - 1)j - 4v^2 w has a solution (type I)'),
                self.forms_probe(['emk', 'uvwj'])]
            note = f'{left} hard primes left by the three-parameter form'
        self.log.append(dict(round=task['round'], proposals=len(out), note=note,
                             failures_seen=[f['statement'][:60] for f in task['previous_failures']]))
        return dict(proposals=out, missing_concepts=['egyptian fraction', 'quadratic residue', 'parametric family'],
                    notes=note)


def main():
    from cpu_llm.derive_assist import assist, format_assist
    out, bound = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10_000_000
    proposer = Proposer(bound)
    started = time.time()
    receipt = assist(PROBLEM, proposer, seconds=1800, proposal_seconds=90)
    print(format_assist(receipt))
    derived = {p['statement'] for p in receipt['proposals'] if p['status'] == 'derived'}
    final = [p for p in receipt['proposals'] if (p.get('probe') or {}).get('probe') == 'outside_es_forms']
    final = final[-1] if final else None
    forms_derived = {'emk': TYPE2 in derived, 'uvwj': TYPE1 in derived}
    summary = dict(problem=PROBLEM, status=receipt['status'], open_problem=receipt['open_problem'],
                   rounds=receipt['rounds'], proposer=proposer.log,
                   proposals=[dict(round=p['round'], statement=p['statement'], role=p['role'], status=p['status'],
                                   checked_by=p.get('checked_by'), reason=p.get('reason'),
                                   counterexample=p.get('counterexample'), rules=p.get('rules'))
                              for p in receipt['proposals']],
                   forms_derived=forms_derived,
                   coverage=None if final is None else dict(
                       forms=final['probe']['forms'], hard_primes=final['probe']['checked'],
                       outside=final['probe']['outside'], represented=final['probe']['represented'],
                       counts_only_derived_forms=all(forms_derived[f] for f in final['probe']['forms'])),
                   caught_by_math_node=receipt['caught_by_math_node'],
                   false_proposals_caught=receipt['false_proposals_caught'],
                   seconds=round(time.time() - started, 1))
    json.dump(summary, open(out, 'w'), indent=1, default=str)
    print(f"\nstatus={receipt['status']} forms derived={forms_derived} coverage={summary['coverage']} "
          f"seconds={summary['seconds']}")


if __name__ == '__main__':
    main()
