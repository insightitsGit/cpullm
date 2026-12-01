"""Open problems, translated into Derive's forms: lemmas by residues, prime claims, and finite range checks.

Run from the repository root: python docs/research/derive-node/open_problems.py
None of this proves an open conjecture. See open-problems.md.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'src'))
from cpu_llm.derive_node import derive
CASES = [
  ('Known theorem', 'Show n**5 - n is divisible by 30'),
  ('Known theorem', 'Show n**7 - n is divisible by 42'),
  ('Twin primes', 'Show (6*k - 1)*(6*k + 1) + 1 is divisible by 36'),
  ('Primes > 3', 'Show (6*k + 1)**2 - 1 is divisible by 24'),
  ('Primes > 3', 'Show (6*k - 1)**2 - 1 is divisible by 24'),
  ('Goldbach lemma', 'Show (2*a + 1) + (2*b + 1) is even'),
  ('Twin primes', 'Show p*(p + 2) + 1 = (p + 1)**2'),
  ('Collatz', 'Show 3*(4*k + 1) + 1 is divisible by 4'),
  ('Odd perfect numbers', 'Show (2*k + 1)**2 - 1 is divisible by 8'),
  ('Fermat n=3', 'Show n**9 - n**3 is divisible by 9'),
  ('Euler polynomial', 'Show n**2 + n + 41 is divisible by 41'),
  ('Euler polynomial', 'Show n**2 + n + 41 is prime'),
  ('Fermat numbers', 'Show 2**(2**n) + 1 is prime'),
  ('Euler polynomial range', 'Check n**2 + n + 41 is prime for n from 0 to 39'),
  ('Goldbach', 'Check Goldbach for n from 4 to 1000000'),
  ('Collatz', 'Check Collatz for n from 1 to 1000000'),
  ('Riemann via Robin', 'Check Robin for n from 5041 to 1000000'),
  ('Too big', 'Show n**3 - n is divisible by 101'),
  ('Too many cases', 'Show a*b*c is divisible by 11'),
]
if __name__ == '__main__':
    for name, text in CASES:
        d = derive(text, seconds=60)
        extra = d.get('coverage') or ''
        if d.get('counterexample'): extra = f"counterexample {d['counterexample']}"
        if d['status'] in ('needs_clarification', 'incomplete'): extra = d.get('reason')
        if d.get('note'): extra += ' | ' + d['note']
        if d.get('examples'): extra += ' | ' + '; '.join(d['examples'])
        print(f"{name:22s} | {text:52s} | {d['status']:19s} | {d.get('seconds')}s | {extra[:260]}")
