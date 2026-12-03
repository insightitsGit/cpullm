"""Build src/cpu_llm/data/term_relations_base.json: the term relations of the bundled sources, extracted at ingest.

Sources, each row keeping the chunk it came from:
- the Derive knowledge base (OpenStax identities and curated entries): derive-kb:<id>;
- the math relations primer (src/cpu_llm/data/math_relations_primer.md), one chunk per section: primer:<section>;
- WikiText-2 (validation and test splits), one chunk per paragraph: wikitext:<split>:<n>. Human text, used for how
  strongly people connect math terms, not as a source of mathematical truth.

usage: python tools/build_term_relations.py
"""
import re
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))


def primer_chunks(path):
    text = path.read_text(encoding='utf-8')
    out = []
    for block in re.split(r'\n(?=## )', text):
        title = block.splitlines()[0].lstrip('# ').strip()
        body = ' '.join(line.strip() for line in block.splitlines()[1:] if line.strip() and not line.startswith('#'))
        if body:
            out.append((f"primer:{title.lower().replace(' ', '-')}", body))
    return out


def wikitext_chunks():
    import pyarrow.parquet as pq
    out = []
    for split in ('validation', 'test'):
        rows = pq.read_table(ROOT / f'src/cpu_llm/data/wikitext-2-raw-v1/{split}.parquet').column('text').to_pylist()
        for n, text in enumerate(rows):
            if len(text.split()) >= 8 and not text.strip().startswith('='):
                out.append((f'wikitext:{split}:{n}', text))
    return out


def main():
    from cpu_llm.derive_kb import load_kb
    from cpu_llm.term_relations import BASE_TABLE, RelationTable, extract_relations, kb_relations, save_table
    table = RelationTable(kb_relations(load_kb()))
    for source, text in primer_chunks(ROOT / 'src/cpu_llm/data/math_relations_primer.md') + wikitext_chunks():
        table.extend(extract_relations(source, text))
    save_table(BASE_TABLE, table)
    from collections import Counter
    print(len(table.rows), 'rows', dict(Counter((r.kind, r.source.split(':')[0]) for r in table.rows)))
    print(dict(Counter(r.relation for r in table.rows if r.kind == 'math')))


if __name__ == '__main__':
    main()
