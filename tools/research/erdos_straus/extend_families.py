"""Extend the family search beyond modulus 840 and measure what it adds on the hard classes.

The 8 families mod divisors of 840 leave the primes p = 1, 121, 169, 289, 361, 529 (mod 840): exactly the
squares mod 840 (Mordell). Families modulo 4q, 8q and 24q for primes q = 11..43 can cover a hard prime when p is
a quadratic non-residue mod q. This script finds such families with the same proposer search, then counts the
hard-class primes below a bound that no family covers.

usage: python tools/research/erdos_straus/extend_families.py OUT.json [BOUND]
"""
import json, math, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'src'))

HARD = (1, 121, 169, 289, 361, 529)
QS = tuple(q for q in range(11, 98) if all(q % d for d in range(2, int(q ** 0.5) + 1)))


def load_family_search():
    """search_families.py runs its search at import; read only its functions."""
    source = Path(__file__).with_name('search_families.py').read_text()
    head = source.split('\nfound = {}')[0]
    namespace = {}
    exec(compile(head, 'search_families.py', 'exec'), namespace)
    return namespace['family']


def main():
    family = load_family_search()
    out, bound = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10_000_000
    started, found = time.time(), []
    for q in QS:
        for M in (4 * q, 8 * q, 24 * q):
            step = math.gcd(M, 24)
            for r in range(M):
                if math.gcd(r, M) != 1 or r % step != 1 % step:
                    continue      # only classes that can contain a hard-class prime
                if any(r % f['M'] == f['r'] for f in found if M % f['M'] == 0):
                    continue      # already implied by a family found earlier
                got = family(M, r)
                if got:
                    found.append(got)
    # Only families that Derive itself derives count towards coverage.
    from cpu_llm.derive_kb import load_kb
    from cpu_llm.derive_node import derive, load_rules
    kb = load_kb(); rules = load_rules(kb)
    for f in found:
        statement = f"Show 4/({f['M']}*k + {f['r']}) = 1/({f['x']}) + 1/({f['y']}) + 1/({f['z']})"
        receipt = derive(statement, kb=kb, rules=rules, seconds=10)
        f.update(statement=statement, derive=receipt['status'], check=receipt.get('final_check'))
    derived = [f for f in found if f['derive'] == 'derived']
    from sympy import primerange
    hard = [p for p in primerange(2, bound) if p % 840 in HARD]
    left = [p for p in hard if not any(p % f['M'] == f['r'] for f in derived)]
    json.dump(dict(families=found, derived=len(derived), hard_primes=len(hard), uncovered=len(left), uncovered_sample=left[:50],
                   seconds=round(time.time() - started, 1)), open(out, 'w'), indent=1)
    print(f'families={len(found)} derived by Derive={len(derived)} hard primes<{bound}={len(hard)} still uncovered={len(left)} '
          f'first={left[:12]} seconds={time.time() - started:.0f}')


if __name__ == '__main__':
    main()
