"""Gather sources on the elliptic curve discrete logarithm problem (ECDLP) and write them as SourceDocuments.

Sources:
- Wikipedia articles (CC BY-SA 4.0), plain-text extracts from the MediaWiki API, one chunk per paragraph:
  ``wikipedia:<title>``;
- arXiv abstracts (metadata, CC0) for the topic phrases below, one query every 3 seconds as arXiv asks:
  ``arxiv:<url>``.

Only the article titles and topic phrases below are sent. Nothing about the user or the project is sent.

usage: python tools/research/ecdlp/fetch_sources.py OUT_DIR
writes OUT_DIR/wikipedia.json, OUT_DIR/arxiv.json and OUT_DIR/corpus.json (SourceDocument list for ingestion)
"""
import json, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'src'))
from cpu_llm.literature_arxiv import API, parse_feed  # noqa: E402

# an arXiv abstract enters the corpus only if it names one of these (broad queries also match other fields)
RELEVANT = re.compile(r'elliptic|discrete.log|ECDLP|ECC|isogen|pairing|Pollard|kangaroo|baby.step|Pohlig|'
                      r'index calculus|Semaev|summation polynomial|Weil (?:descent|restriction)|Frobenius|Schoof|'
                      r'point counting|supersingular|anomalous|crypt|Shor|abelian variet|hyperelliptic|Jacobian|'
                      r'divisibility sequence|canonical lift|elliptic net|Gr(?:o|ö|oe)bner|'
                      r'quantum|qubit|Toffoli|fault.toleran|windowed arithmetic|modular (?:multiplication|exponentiation)|'
                      r'secp256|Eker|CSIDH|SIDH|SIKE|post.quantum|lattice surgery|magic state|Regev', re.I)
AGENT = {'User-Agent': 'cpu-llm-research/1.0'}
WIKI_API = 'https://en.wikipedia.org/w/api.php'

WIKIPEDIA = [
    # the problem and the groups it lives in
    'Elliptic curve', 'Elliptic-curve cryptography', 'Discrete logarithm', 'Discrete logarithm records',
    'Elliptic curve point multiplication', 'Finite field', 'Group (mathematics)', 'Cyclic group',
    'Diffie–Hellman problem', 'Computational Diffie–Hellman assumption', 'Decisional Diffie–Hellman assumption',
    'Generic group model', 'Elliptic-curve Diffie–Hellman', 'Elliptic Curve Digital Signature Algorithm',
    # generic algorithms
    'Baby-step giant-step', "Pollard's rho algorithm for logarithms", "Pollard's kangaroo algorithm",
    'Pohlig–Hellman algorithm', 'Index calculus algorithm', 'Cycle detection', 'Birthday problem',
    'Birthday attack', 'Function field sieve', 'General number field sieve',
    # structure of the group of points
    "Hasse's theorem on elliptic curves", "Schoof's algorithm", 'Counting points on elliptic curves',
    'Frobenius endomorphism', 'Complex multiplication', 'Mordell–Weil theorem', 'Rank of an elliptic curve',
    'Torsion conjecture', 'Isogeny', 'Supersingular elliptic curve', 'Supersingular isogeny graph',
    'Modular elliptic curve', 'Division polynomials', 'Weierstrass elliptic function', 'Jacobian variety',
    'Hyperelliptic curve cryptography', 'Abelian variety', 'Weil restriction', 'Elliptic curve primality',
    'Lenstra elliptic-curve factorization',
    # pairings and special-curve attacks
    'Weil pairing', 'Tate pairing', 'Pairing-based cryptography', 'Embedding degree', 'MOV attack',
    'Formal group law', 'P-adic number', "Hensel's lemma", 'Canonical lift',
    # curves in use
    'Curve25519', 'Curve448', 'Montgomery curve', 'Edwards curve', 'Twisted Edwards curve', 'Secp256k1',
    'NIST elliptic curves', 'Safe curves',
    # algebraic tools used in index-calculus attempts
    'Gröbner basis', 'Summation polynomial', 'Xedni calculus algorithm', 'Elliptic divisibility sequence',
    # quantum
    "Shor's algorithm", 'Post-quantum cryptography', 'Hidden subgroup problem',
]

ARXIV = [
    'elliptic curve discrete logarithm', 'ECDLP', 'discrete logarithm problem', 'summation polynomials',
    'Semaev', 'index calculus elliptic curve', 'Weil descent', 'GHS attack', 'MOV attack', 'anomalous elliptic curve',
    'embedding degree', 'pairing friendly curves', 'Pollard rho', 'kangaroo algorithm', 'baby-step giant-step',
    'Pohlig-Hellman', 'elliptic curve cryptography', 'pairing-based cryptography', 'xedni calculus',
    'elliptic curve point counting', 'isogeny elliptic curves', 'supersingular isogeny',
    'Shor algorithm elliptic curve', 'quantum discrete logarithm', 'quantum resource estimates elliptic curve',
    'Groebner basis discrete logarithm', 'generic group model', 'elliptic divisibility sequence',
    'elliptic curve lifting', 'canonical lift', 'hyperelliptic curve discrete logarithm', 'Frobenius endomorphism',
]

# second pass: raw arXiv queries for topics the phrase search above leaves thin
ARXIV_QUERIES = [
    'all:anomalous AND all:"elliptic curve"', 'all:"Smart attack"', 'all:xedni', 'all:"negation map"',
    'all:"parallel collision search"', 'all:"distinguished point"', 'all:Semaev AND all:elliptic',
    'all:"index calculus" AND all:elliptic', 'all:"index calculus" AND all:"discrete logarithm"',
    'all:Shor AND all:"elliptic curve"', 'all:quantum AND all:"elliptic curve" AND all:"discrete logarithm"',
    'all:"Weil restriction" AND all:elliptic', 'all:"point decomposition"', 'all:"trace zero"',
    'all:"elliptic curve" AND all:lifting AND all:"discrete logarithm"', 'all:"Frey-Ruck" OR all:"Frey-Rück"',
    'all:"Menezes-Okamoto-Vanstone"', 'all:"Pollard rho" AND all:"elliptic curve"',
    'all:"discrete logarithm" AND all:"machine learning"', 'all:"discrete logarithm" AND all:"neural network"',
    'all:"elliptic curve" AND all:"Groebner"', 'all:"elliptic curve" AND all:"SAT solver"',
    'cat:cs.CR AND all:"elliptic curve" AND all:attack', 'cat:math.NT AND all:"discrete logarithm"',
    # third pass: the topics the first coverage probe left empty or thin
    'all:"Weil descent"', 'all:"GHS attack"', 'all:"Gaudry" AND all:"Weil"',
    'all:"Weil descent" AND all:"discrete logarithm"', 'all:"cover attack" AND all:"elliptic curve"',
    'all:"Hess" AND all:"Weil descent"', 'all:"generalized GHS"',
    'all:"Silverman" AND all:xedni', 'all:"xedni calculus"', 'all:"lifting" AND all:"elliptic curve point"',
    'all:"elliptic curve discrete logarithm" AND all:record', 'all:"112-bit" AND all:"elliptic curve"',
    'all:"Certicom" AND all:challenge', 'all:"discrete logarithm" AND all:"world record"',
    'all:"prime field" AND all:"discrete logarithm" AND all:computation', 'all:"PlayStation" AND all:"elliptic curve"',
    'all:"negation map" AND all:"Pollard"', 'all:"fruitless cycles"', 'all:"additive walk" AND all:"Pollard rho"',
    'all:"anomalous" AND all:"Smart"', 'all:"Satoh-Araki"', 'all:"p-adic elliptic logarithm"',
    'all:"canonical lift" AND all:"discrete logarithm"', 'all:"SmartSSSA" OR all:"prime-field anomalous"',
    'all:"Frey" AND all:"Rueck" AND all:elliptic', 'all:"Tate pairing" AND all:"discrete logarithm"',
    # quantum pass: the Shor-on-ECDLP route, resource estimates, arithmetic subroutines, and PQC-adjacent families
    'all:Shor AND all:"discrete logarithm"', 'all:Shor AND all:"elliptic curve" AND all:resource',
    'all:quantum AND all:"elliptic curve discrete logarithm"', 'all:secp256k1', 'all:secp256k1 AND all:quantum',
    'all:secp256r1 AND all:quantum', 'all:"resource estimate" AND all:"elliptic curve"',
    'all:"resource estimates" AND all:Shor', 'all:Toffoli AND all:"elliptic curve"',
    'all:"windowed arithmetic"', 'all:"windowed quantum arithmetic"', 'all:"quantum arithmetic" AND all:modular',
    'all:"modular multiplication" AND all:quantum', 'all:"modular exponentiation" AND all:quantum',
    'all:"fault-tolerant" AND all:"elliptic curve"', 'all:"logical qubits" AND all:"elliptic curve"',
    'all:"Ekera" AND all:"discrete logarithm"', 'all:"short discrete logarithm"', 'all:"short discrete logarithms"',
    'all:"general discrete logarithms" AND all:quantum', 'all:Bitcoin AND all:quantum AND all:"elliptic curve"',
    'all:cryptocurrency AND all:quantum AND all:"elliptic curve"', 'all:isogeny AND all:quantum',
    'all:CSIDH', 'all:"SIDH" OR all:"SIKE"', 'all:quantum AND all:"point addition"',
    'cat:quant-ph AND all:"elliptic curve"', 'cat:quant-ph AND all:"discrete logarithm"',
    'all:Regev AND all:factoring', 'all:quantum AND all:"modular inverse"', 'all:"lattice surgery" AND all:Shor',
    'all:"magic state" AND all:"elliptic curve"', 'all:"T-count" AND all:"elliptic curve"',
    'all:"quantum circuit" AND all:"elliptic curve" AND all:"discrete logarithm"',
    'all:"Chevignard" AND all:factoring', 'all:"spacetime volume" AND all:Shor',
    'all:"post-quantum" AND all:"elliptic curve"', 'all:"harvest now decrypt later"',
]

# third pass also adds these articles, which do exist on Wikipedia (the first pass missed them under other titles)
WIKIPEDIA_EXTRA = [
    'Index calculus algorithm', 'Elliptic curve point multiplication', 'Weil pairing', 'Tate pairing',
    'Pollard\'s rho algorithm', 'Function field sieve', 'Schoof–Elkies–Atkin algorithm', 'Elliptic curve',
    'Trusted timestamping', 'Elliptic Curve Digital Signature Algorithm', 'Dual EC DRBG',
]


def _get(url, attempts=4):
    for attempt in range(attempts):                      # on 429, wait as asked (Retry-After) or a minute, then retry
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt == attempts - 1:
                raise
            wait = int(exc.headers.get('Retry-After') or 60 * (attempt + 1))
            print(f'rate limited, waiting {wait} s', flush=True)
            time.sleep(min(wait, 600))


def paragraphs(text, low=120, high=2000):
    for para in text.split('\n'):
        para = ' '.join(para.split())
        if para.startswith('=') or len(para) < low:      # section headings and fragments
            continue
        while len(para) > high:                          # long paragraphs split at a sentence end
            cut = para.rfind('. ', 0, high)
            cut = cut + 1 if cut > low else high
            yield para[:cut].strip()
            para = para[cut:].strip()
        if len(para) >= low:
            yield para


def wikipedia(title):
    query = urllib.parse.urlencode(dict(action='query', prop='extracts', explaintext=1, redirects=1, titles=title,
                                        format='json', formatversion=2))
    page = json.loads(_get(f'{WIKI_API}?{query}'))['query']['pages'][0]
    if page.get('missing'):
        return None
    text = re.split(r'\n==+ (?:See also|References|Notes|Further reading|External links|Bibliography) ==+',
                    page.get('extract') or '')[0]
    return dict(title=page['title'], requested=title, text=text)


def arxiv(topic, raw=False):
    query = urllib.parse.urlencode(dict(search_query=topic if raw else f'all:"{topic}"', start=0, max_results=100))
    return parse_feed(_get(f'{API}?{query}'))


def main():
    """Fetch what is not on disk yet: an existing wikipedia.json or arxiv.json is kept, and the raw queries
    (ARXIV_QUERIES) add to arxiv.json, so a rerun only fetches the missing pass."""
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    pages, missing = {}, []
    if (out / 'wikipedia.json').exists():
        pages = {p['title']: p for p in json.loads((out / 'wikipedia.json').read_text('utf-8'))}
    requested = {p.get('requested') for p in pages.values()} | set(pages)
    titles = WIKIPEDIA if not pages else []                # first run fetches the full list
    titles += [t for t in WIKIPEDIA_EXTRA if t not in requested]   # later runs add only the new extras
    for title in titles:
        try:
            page = wikipedia(title)
        except Exception as exc:                         # one failed page does not stop the rest
            print(title, 'failed:', exc, flush=True)
            missing.append(title)
            continue
        if page is None:
            missing.append(title)
        elif page['title'] not in pages:
            pages[page['title']] = page
        print(f'wikipedia {title}: {"missing" if page is None else len(page["text"])}', flush=True)
        time.sleep(0.5)
    (out / 'wikipedia.json').write_text(json.dumps(list(pages.values()), ensure_ascii=False, indent=0), 'utf-8')

    records, done = {}, set()
    if (out / 'arxiv.json').exists():
        records = {r['url']: r for r in json.loads((out / 'arxiv.json').read_text('utf-8'))}
        done = {t for r in records.values() for t in r['topics']}
    jobs = [(t, False) for t in ARXIV if t not in done and not (out / 'arxiv.json').exists()]
    jobs += [(q, True) for q in ARXIV_QUERIES if q not in done]
    for topic, raw in jobs:
        try:
            found = arxiv(topic, raw)
        except Exception as exc:
            print(topic, 'failed:', exc, flush=True)
            found = []
        for item in found:
            records.setdefault(item['url'], dict(item, topics=[]))['topics'].append(topic)
        print(f'arxiv {topic}: {len(found)} (total {len(records)})', flush=True)
        time.sleep(3.1)
    (out / 'arxiv.json').write_text(json.dumps(list(records.values()), ensure_ascii=False, indent=0), 'utf-8')

    docs = [dict(name=f"wikipedia:{p['title']}", paragraphs=list(paragraphs(p['text']))) for p in pages.values()]
    docs += [dict(name=f"arxiv:{r['url']}", paragraphs=[' '.join(f"{r['title']}. {r['excerpt']}".split())])
             for r in records.values() if RELEVANT.search(f"{r['title']} {r['excerpt']}")]
    docs = [d for d in docs if d['paragraphs']]
    (out / 'corpus.json').write_text(json.dumps(docs, ensure_ascii=False), 'utf-8')
    print(json.dumps(dict(wikipedia_pages=len(pages), missing=missing, arxiv_abstracts=len(records),
                          documents=len(docs), paragraphs=sum(len(d['paragraphs']) for d in docs))))

if __name__ == '__main__':
    main()
