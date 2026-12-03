"""Fetch arXiv abstracts (metadata, CC0) for the term-relation ingest.

Only the topic phrases below are sent to export.arxiv.org, one query every 3 seconds as arXiv asks.
TOPICS are number theory and dynamics; CROSS_FIELD are physics, computation, biology and information
topics whose structures have met number theory before (random matrices, chaos, automata, statistical
mechanics), so the relation table can propose analogies across fields.

usage: python tools/research/semantic/fetch_arxiv.py OUT.json [--cross-field]
"""
import json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'src'))
from cpu_llm.literature_arxiv import API, parse_feed  # noqa: E402

TOPICS = ['Collatz', '3x+1 problem', 'Syracuse problem', 'generalized Collatz', 'stopping time Collatz',
          'Goldbach conjecture', 'binary Goldbach', 'ternary Goldbach', 'Goldbach representations',
          'Erdos-Straus', 'Egyptian fractions', 'unit fractions', 'twin primes', 'prime gaps',
          'additive basis primes', 'sieve methods primes', 'Chen theorem primes', 'Hardy-Littlewood conjecture',
          'circle method', 'prime number theorem', 'Riemann hypothesis equivalent', 'Legendre conjecture',
          '2-adic dynamics', 'arithmetic dynamics integers', 'random walk heuristic primes',
          'Mordell Diophantine', 'sumset primes', 'Schnirelmann density', 'Lagarias Collatz', 'Tao Collatz']

CROSS_FIELD = [
    'random matrix theory nuclear spectra', 'quantum chaos', 'energy level statistics', 'Berry-Keating',
    'Hilbert-Polya operator', 'Riemann zeros quantum', 'primon gas', 'statistical mechanics number theory',
    'Ising model', 'percolation threshold', 'self-organized criticality', 'sandpile model', 'spin glass',
    'renormalization group', 'phase transition universality', 'Brownian motion first passage',
    'random walk recurrence', 'branching process extinction', 'diffusion limited aggregation',
    'quasicrystal diffraction', 'Penrose tiling', 'billiards ergodicity', 'Lyapunov exponent', 'logistic map',
    'period doubling Feigenbaum', 'symbolic dynamics', 'shift map chaos', 'Markov chain mixing time',
    'cellular automata universality', 'Turing machine halting problem', 'tag system', 'busy beaver',
    'Kolmogorov complexity', 'undecidability physics', 'computational irreducibility', 'Benford law',
    'Zipf law', 'power law distribution', 'fractal dimension', 'multifractal', 'turbulence cascade',
    'Shannon entropy', 'channel capacity', 'error correcting codes', 'lattice cryptography', 'Shor algorithm',
    'quantum computing number theory', 'spectral graph theory', 'expander graphs', 'game theory equilibrium',
    'evolutionary dynamics', 'population dynamics chaos', 'genetic code', 'DNA sequence statistics',
    'protein folding energy landscape', 'neural network dynamics', 'queueing theory', 'signal processing primes',
    'Fourier analysis arithmetic', 'additive combinatorics physics']


def main():
    out, records = sys.argv[1], {}
    topics = CROSS_FIELD if '--cross-field' in sys.argv[2:] else TOPICS
    for topic in topics:
        query = urllib.parse.urlencode(dict(search_query=f'all:"{topic}"', start=0, max_results=100))
        request = urllib.request.Request(f'{API}?{query}', headers={'User-Agent': 'cpu-llm-research/1.0'})
        found = []
        for attempt in range(4):                        # on 429, wait as asked (Retry-After) or a minute, then retry
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    found = parse_feed(response.read())
                break
            except urllib.error.HTTPError as exc:
                if exc.code != 429 or attempt == 3:
                    print(topic, 'failed:', exc)
                    break
                wait = int(exc.headers.get('Retry-After') or 60 * (attempt + 1))
                print(topic, f'rate limited, waiting {wait} s', flush=True)
                time.sleep(min(wait, 600))
            except Exception as exc:                    # one failed topic does not stop the rest
                print(topic, 'failed:', exc)
                break
        for item in found:
            records.setdefault(item['url'], dict(item, topics=[]))['topics'].append(topic)
        print(f'{topic}: {len(found)} (total {len(records)})', flush=True)
        time.sleep(3.1)
    json.dump(list(records.values()), open(out, 'w'), indent=0)


if __name__ == '__main__':
    main()
