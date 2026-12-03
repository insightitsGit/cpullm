"""Select the chunks of the gathered sources that bear on the four open problems and the cross-field links the
semantic proposals found, and write them as SourceDocuments (one JSON list) for ingestion.

usage: build_corpus.py SOURCES_DIR PRIMER OUT.json
Full ingestion of the 570k+ passages with the CPU encoder is impractical; this keeps a few thousand.
"""
import gzip, json, pathlib, re, sys
import pandas as pd

TOPICS = {
    'collatz': r'collatz|3n ?\+ ?1|syracuse (?:map|problem|function)|hailstone',
    'goldbach': r'goldbach|sum of (?:two|three) primes|twin prime|hardy.littlewood',
    'erdos_straus': r'erd(?:o|ő|ö)s.straus|egyptian fraction|unit fractions|4/n',
    'riemann': r'riemann hypothesis|riemann zeta|zeros of the zeta|critical line|nontrivial zeros|robin.s inequality|li.s criterion',
    'ihara': r'ihara zeta|ramanujan graph|graph zeta',
    'rmt': r'random matrix|gaussian unitary ensemble|\bgue\b|pair correlation|montgomery.s (?:pair|conjecture)|level spacing|hilbert.p(?:o|ó)lya',
    'stopping': r'stopping time|martingale|first.passage|random walk',
    'automata': r'transducer|finite automat|cellular automat',
}
CAP = dict(collatz=600, goldbach=500, erdos_straus=400, riemann=900, ihara=250, rmt=500, stopping=300, automata=200)
PATTERNS = {k: re.compile(v, re.I) for k, v in TOPICS.items()}
MAX_CHARS = 1500


def tag(text):
    return [k for k, p in PATTERNS.items() if p.search(text)]


def paragraphs(text):
    for para in re.split(r'\n\s*\n|\n', text):
        para = ' '.join(para.split())
        if 120 <= len(para) <= MAX_CHARS:
            yield para


def main():
    src, primer, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
    counts = {k: 0 for k in TOPICS}
    docs = []

    def add(name, paras, need_core=False):
        keep = []
        for para in paras:
            tags = tag(para)
            if not tags:
                continue
            if need_core and not set(tags) & {'collatz', 'goldbach', 'erdos_straus', 'riemann', 'ihara', 'rmt'}:
                continue
            if all(counts[t] >= CAP[t] for t in tags):
                continue
            for t in tags:
                counts[t] += 1
            keep.append(para)
        if keep:
            docs.append(dict(name=name, paragraphs=keep))

    add('primer:math_relations', [p for p in paragraphs(primer.read_text())] , need_core=False)
    for item in json.load(open(src / 'arxiv_abstracts.json')):
        add(f"arxiv:{item['url']}", [f"{item['title']}. {item['excerpt']}"])
    for line in open(src / 'wiki_math.jsonl'):
        item = json.loads(line)
        text = item['contents']
        if PATTERNS['collatz'].search(text) or any(PATTERNS[k].search(text[:3000]) for k in TOPICS):
            add(f"wiki_math:{item['id']}", list(paragraphs(text))[:40])
    pw = pd.read_parquet(src / 'proofwiki.parquet', columns=['title', 'problem', 'solution'])
    for row in pw.itertuples():
        text = f"{row.title}. {row.problem or ''}\n{row.solution or ''}"
        if tag(text[:2000]):
            add(f'proofwiki:{row.title}', list(paragraphs(text))[:8])
    for item in json.load(open(src / 'arxiv_cross_field.json')):
        add(f"arxiv_cross:{item['url']}", [' '.join(item['excerpt'].split())[:MAX_CHARS]], need_core=False)
    for path in sorted((src / 'wikipedia').glob('*.parquet')):
        wp = pd.read_parquet(path, columns=['title', 'text'])
        for row in wp.itertuples():
            if tag(row.title + '. ' + row.text[:600]):
                add(f'wikipedia:{row.title}', list(paragraphs(row.text))[:20])
    out.write_text(json.dumps(docs, ensure_ascii=False))
    print(json.dumps(dict(documents=len(docs), paragraphs=sum(len(d['paragraphs']) for d in docs), per_topic=counts)))


if __name__ == '__main__':
    main()
