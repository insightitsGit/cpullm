"""Select cross-field abstracts from the bulk arXiv metadata (gfissore/arxiv-abstracts-2021, CC0).

The bulk file replaces the arXiv API when it rate-limits: no request goes to arXiv. An abstract is kept when
its categories are physics, nonlinear dynamics, theoretical computer science, information theory or
quantitative biology, and its title or abstract contains every word of one CROSS_FIELD topic
(fetch_arxiv.py). At most PER_TOPIC abstracts per topic.

usage: python tools/research/semantic/select_arxiv_cross.py arxiv-abstracts.jsonl.gz OUT.json
"""
import gzip, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_arxiv import CROSS_FIELD  # noqa: E402

FIELDS = re.compile(r'^(?:quant-ph|cond-mat|nlin|math-ph|physics|hep-th|gr-qc|cs\.(?:CC|IT|FL|DM|CR|NE|LO|GT)|'
                    r'q-bio|stat\.ME)')
PER_TOPIC = 800
GENERIC = {'theory', 'model', 'law', 'number', 'distribution', 'statistics', 'physics', 'problem'}


def main():
    source, out = sys.argv[1], sys.argv[2]
    needs = {t: [w for w in t.lower().replace('-', ' ').split() if w not in GENERIC] or t.lower().split()
             for t in CROSS_FIELD}
    kept, per_topic = {}, {t: 0 for t in CROSS_FIELD}
    with gzip.open(source, 'rt', encoding='utf-8') as handle:
        for line in handle:
            record = json.loads(line)
            categories = (record.get('categories') or [''])
            categories = categories if isinstance(categories, list) else categories.split()
            if not any(FIELDS.match(c) for c in ' '.join(categories).split()):
                continue
            text = re.sub(r'\s+', ' ', f"{record['title']}. {record['abstract']}").strip()
            lowered = text.lower().replace('-', ' ')
            for topic, words in needs.items():
                if per_topic[topic] < PER_TOPIC and all(re.search(rf'\b{re.escape(w)}', lowered) for w in words):
                    per_topic[topic] += 1
                    item = kept.setdefault(record['id'], dict(url=f"https://arxiv.org/abs/{record['id']}",
                                                              title=record['title'].strip(), excerpt=text,
                                                              topics=[]))
                    item['topics'].append(topic)
    json.dump(list(kept.values()), open(out, 'w'))
    print(len(kept), 'abstracts;', sorted(per_topic.items(), key=lambda kv: kv[1])[:10])


if __name__ == '__main__':
    main()
