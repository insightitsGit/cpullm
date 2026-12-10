"""Counterbalanced HotpotQA pilot for supporting-evidence adjacency."""
import argparse
import itertools
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

from benchmark_hotpotqa import answer_scores, bm25


ROOT = Path(__file__).resolve().parent
POSITIONS = {"grouped": ((1, 2), (3, 4)), "spread": ((1, 3), (2, 4))}


def make_rows(dataset, tokenizer, rng, count, excluded_ids=frozenset()):
    def encode(text):
        return tokenizer.encode(text, add_special_tokens=False)

    header = encode("Read the passages. Answer the question with a short answer.\n")
    rows, prompts = [], []
    for index in rng.permutation(len(dataset)):
        item = dataset[index]
        if item["id"] in excluded_ids:
            continue
        titles = item["context"]["title"]
        texts = item["context"]["sentences"]
        facts = item["supporting_facts"]
        # Use exact labeled sentences, grouped by source. Labels construct the
        # oracle-evidence experiment and never appear in the reader's prompt.
        by_title = {}
        for title, sentence_id in zip(facts["title"], facts["sent_id"]):
            by_title.setdefault(title, []).append(texts[titles.index(title)][sentence_id].strip())
        if len(by_title) != 2:
            continue
        negatives = [f"{title}: {' '.join(lines)}" for title, lines in zip(titles, texts)
                     if title not in by_title and any(lines)]
        if len(negatives) < 8:
            continue
        ranked = bm25(item["question"], negatives)
        hard = [encode("\nPassage: " + negatives[i]) for i in ranked[:4]]
        easy = [encode("\nPassage: " + negatives[i]) for i in ranked[-4:]]
        evidence = [encode(f"\nPassage: {title}: {' '.join(lines)}") for title, lines in by_title.items()]
        if rng.integers(2):
            evidence.reverse()
        tail = encode(f"\nQuestion: {item['question']}\nAnswer:") + [tokenizer.eos_token_id]
        # Match each hard/easy distractor slot length without cutting support.
        widths = [min(80, len(a), len(b)) for a, b in zip(hard, easy)]
        if len(header) + sum(widths) + sum(map(len, evidence)) + len(tail) > 1024:
            continue
        for difficulty, negatives in (("easy", easy), ("hard", hard)):
            for layout, placements in POSITIONS.items():
                for variant, (a, b) in enumerate(placements):
                    fillers = iter([tokens[:width] for tokens, width in zip(negatives, widths)])
                    blocks = [evidence[0] if slot == a else evidence[1] if slot == b else next(fillers)
                              for slot in range(6)]
                    prompt = header + [token for block in blocks for token in block] + tail
                    prompts.append(prompt)
                    rows.append(dict(id=item["id"], question=item["question"], answer=item["answer"],
                                     difficulty=difficulty, layout=layout, placement=variant,
                                     support_slots=[a, b], tokens=len(prompt)))
        assert len({row["tokens"] for row in rows[-8:]}) == 1
        if len(rows) == count * 8:
            return prompts, rows
    raise ValueError(f"Only {len(rows) // 8} qualifying questions")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("build/long-context-benchmark/hotpotqa.parquet"))
    parser.add_argument("--model", default="build/local-models/flan-t5-small")
    parser.add_argument("--items", type=int, default=48)
    parser.add_argument("--exclude-results", type=Path, help="Exclude questions in an earlier result JSON")
    parser.add_argument("--output", type=Path, default=ROOT / "hotpotqa-support-grouping.json")
    args = parser.parse_args()
    if args.items < 2:
        parser.error("--items must be at least 2")
    torch.set_num_threads(4)
    tokenizer = AutoTokenizer.from_pretrained(args.model, local_files_only=True)
    model = AutoModelForSeq2SeqLM.from_pretrained(args.model, local_files_only=True).eval()
    rng = np.random.default_rng(1733)
    excluded_ids = set()
    if args.exclude_results:
        previous = json.loads(args.exclude_results.read_text(encoding="utf-8"))
        excluded_ids = {row["id"] for row in previous["rows"]}
    prompts, rows = make_rows(pq.read_table(args.data).to_pylist(), tokenizer, rng, args.items, excluded_ids)
    order = sorted(range(len(prompts)), key=lambda i: len(prompts[i]))
    with torch.inference_mode():
        for start in range(0, len(order), 8):
            batch = order[start:start+8]
            inputs = tokenizer.pad({"input_ids": [prompts[i] for i in batch]}, return_tensors="pt")
            prediction = model.generate(**inputs, max_new_tokens=20, do_sample=False)
            for idx, text in zip(batch, tokenizer.batch_decode(prediction, skip_special_tokens=True)):
                em, f1 = answer_scores(text, rows[idx]["answer"])
                rows[idx].update(prediction=text, exact_match=em, f1=f1)
            if start % 64 == 0:
                print(f"{min(start+8, len(rows))}/{len(rows)} answers", flush=True)
    items = [rows[i:i+8] for i in range(0, len(rows), 8)]
    samples = rng.integers(args.items, size=(10000, args.items))
    summary = {}
    for metric in ("f1", "exact_match"):
        scores = {
            (difficulty, layout): np.array([np.mean([r[metric] for r in item if
                r["difficulty"] == difficulty and r["layout"] == layout]) for item in items])
            for difficulty, layout in itertools.product(("easy", "hard"), POSITIONS)
        }
        easy = scores["easy", "grouped"] - scores["easy", "spread"]
        hard = scores["hard", "grouped"] - scores["hard", "spread"]
        deltas = {"easy_grouping": easy, "hard_grouping": hard, "pooled_grouping": (hard + easy) / 2,
                  "difficulty_x_grouping": hard - easy}
        summary[metric] = dict(means={f"{d}_{p}": float(v.mean()) for (d, p), v in scores.items()},
            paired={k: dict(delta=float(v.mean()),
                interval_95=np.quantile(v[samples].mean(axis=1), [.025, .975]).tolist())
                for k, v in deltas.items()})
    report = dict(model="google/flan-t5-small", dataset="HotpotQA distractor validation",
                  questions=args.items, seed=1733, token_range=[min(map(len, prompts)), max(map(len, prompts))],
                  excluded_questions=len(excluded_ids), summary=summary, rows=rows)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}, indent=2))


if __name__ == "__main__":
    main()
