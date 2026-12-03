"""Ingest large math sources into a term-relation table (stated relations with their chunk, plus aggregate counts).

Sources (downloaded separately; see docs/research/derive-node/SEMANTIC-REFRAME-RUN.md):
- Wikipedia mathematics articles, 573,011 passages (BitZone910/wiki_math, CC BY-SA 4.0): wiki_math:<id>;
- ProofWiki theorems with the definitions and results each proof cites (avewright/proofwiki-math,
  CC BY-SA 3.0): proofwiki:<id>;
- arXiv abstracts (metadata, CC0) from tools/research/semantic/fetch_arxiv.py: arxiv:<id>.

Math rows keep one row per source chunk with the sentence. Word cooccurrence is stored in aggregate per corpus.

usage: python tools/build_math_corpus_relations.py OUT.json --wiki W.jsonl --proofwiki P.parquet --arxiv A.json
"""
import argparse, json, sys, time
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from cpu_llm.term_relations import (RelationTable, corpus_word_rows, extract_relations, proofwiki_rows,  # noqa: E402
                                    save_table, sentences, terms_in)


def _passage(item):
    source, text = item
    math_rows = [r for r in extract_relations(source, text) if r.kind == 'math']
    pairs, terms, count = Counter(), Counter(), 0
    for sentence in sentences(text):
        found = sorted(set(terms_in(sentence)))
        if not found:
            continue
        count += 1
        terms.update(found)
        pairs.update((a, b) for i, a in enumerate(found) for b in found[i + 1:])
    return math_rows, pairs, terms, count


def _wiki(path):
    with open(path, encoding='utf-8') as handle:
        for line in handle:
            record = json.loads(line)
            title, _, body = record['contents'].partition('\n')
            yield f"wiki_math:{record['id']}:{title.strip(chr(34))[:80]}", body


def ingest(name, items, table, workers=4):
    started = time.time()
    pairs, terms, total, n = Counter(), Counter(), 0, 0
    with Pool(workers) as pool:
        for math_rows, p, t, c in pool.imap_unordered(_passage, items, chunksize=200):
            table.extend(math_rows)
            pairs.update(p)
            terms.update(t)
            total += c
            n += 1
    table.extend(corpus_word_rows(name, pairs, terms, total, min_count=3))
    print(f'{name}: {n} chunks, {total} sentences with math terms, {time.time() - started:.0f} s', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('out')
    parser.add_argument('--wiki')
    parser.add_argument('--proofwiki')
    parser.add_argument('--arxiv')
    args = parser.parse_args()
    table = RelationTable()
    if args.proofwiki:
        import pyarrow.parquet as pq
        records = pq.read_table(args.proofwiki).to_pylist()
        for record in records:
            table.extend(proofwiki_rows(record))
        print(f'proofwiki: {len(records)} theorems', flush=True)
    if args.arxiv:
        records = json.load(open(args.arxiv))
        ingest('arxiv', [(f"arxiv:{r['url'].rsplit('/', 1)[-1]}", r['title'] + '. ' + r['excerpt']) for r in records],
               table)
    if args.wiki:
        ingest('wiki_math', _wiki(args.wiki), table)
    save_table(Path(args.out), table)
    kinds = Counter((r.relation, r.source.split(':')[0]) for r in table.rows if r.kind == 'math')
    print(len(table.rows), 'rows;', dict(kinds.most_common(30)))


if __name__ == '__main__':
    main()
