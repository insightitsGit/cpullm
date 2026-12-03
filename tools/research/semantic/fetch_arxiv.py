"""Fetch arXiv abstracts (metadata, CC0) for number-theory and dynamics topics, for the term-relation ingest.

Only the topic phrases below are sent to export.arxiv.org, one query every 3 seconds as arXiv asks.

usage: python tools/research/semantic/fetch_arxiv.py OUT.json
"""
import json, sys, time, urllib.parse, urllib.request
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


def main():
    out, records = sys.argv[1], {}
    for topic in TOPICS:
        query = urllib.parse.urlencode(dict(search_query=f'all:"{topic}"', start=0, max_results=100))
        request = urllib.request.Request(f'{API}?{query}', headers={'User-Agent': 'cpu-llm-research/1.0'})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                found = parse_feed(response.read())
        except Exception as exc:                        # one failed topic does not stop the rest
            print(topic, 'failed:', exc)
            found = []
        for item in found:
            records.setdefault(item['url'], dict(item, topics=[]))['topics'].append(topic)
        print(f'{topic}: {len(found)} (total {len(records)})', flush=True)
        time.sleep(3.1)
    json.dump(list(records.values()), open(out, 'w'), indent=0)


if __name__ == '__main__':
    main()
