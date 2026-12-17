"""Held-out HotpotQA comparison of automatically selected passage layouts."""
import argparse
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

from benchmark_hotpotqa import answer_scores, bm25
from benchmark_support_grouping import POSITIONS


ROOT = Path(__file__).resolve().parent
EXCLUDE = (
    "hotpotqa-reordering-results.json", "hotpotqa-selection-results.json",
    "hotpotqa-support-grouping.json", "hotpotqa-support-grouping-holdout.json",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("build/long-context-benchmark/hotpotqa.parquet"))
    parser.add_argument("--model", default="build/local-models/flan-t5-small")
    parser.add_argument("--items", type=int, default=192)
    parser.add_argument("--exclude-results", type=Path, action="append", default=[])
    parser.add_argument("--output", type=Path, default=ROOT / "hotpotqa-automatic-grouping.json")
    args = parser.parse_args()
    torch.set_num_threads(4)
    tokenizer = AutoTokenizer.from_pretrained(args.model, local_files_only=True)
    model = AutoModelForSeq2SeqLM.from_pretrained(args.model, local_files_only=True).eval()
    previous_results = [*(ROOT / name for name in EXCLUDE), *args.exclude_results]
    excluded = {row["id"] for path in previous_results
                for row in json.loads(path.read_text(encoding="utf-8"))["rows"]}
    data = pq.read_table(args.data).to_pylist()
    eligible = [item for item in data if item["id"] not in excluded
                and len(item["context"]["title"]) >= 6 and len(set(item["supporting_facts"]["title"])) == 2]
    rng = np.random.default_rng(7019)
    indices = rng.choice(len(eligible), args.items, replace=False)
    prompts, rows = [], []

    def encode(text):
        return tokenizer.encode(text, add_special_tokens=False, verbose=False)

    header = encode("Read the passages. Answer the question with a short answer.\n")
    for index in indices:
        item = eligible[index]
        titles = item["context"]["title"]
        texts = [f"{t}: {' '.join(lines)}" for t, lines in zip(titles, item["context"]["sentences"])]
        head = bm25(item["question"], texts)
        # Choose two passages from the question alone. Keep candidate text fixed across layouts.
        pair, rest = head[:2], head[2:6]
        if rng.integers(2):
            pair.reverse()
        blocks = {i: encode("\nPassage: " + texts[i])[:80] for i in pair + rest}
        tail = encode(f"\nQuestion: {item['question']}\nAnswer:") + [tokenizer.eos_token_id]
        support = set(item["supporting_facts"]["title"])
        retained_sentences = all(
            (i := titles.index(title)) in blocks and
            " ".join(item["context"]["sentences"][i][j].split()) in
            " ".join(tokenizer.decode(blocks[i]).split())
            for title, j in zip(item["supporting_facts"]["title"], item["supporting_facts"]["sent_id"])
        )
        for layout, placements in POSITIONS.items():
            for a, b in placements:
                fillers = iter(rest)
                order = [pair[0] if slot == a else pair[1] if slot == b else next(fillers) for slot in range(6)]
                prompt = header + [token for i in order for token in blocks[i]] + tail
                prompts.append(prompt)
                rows.append(dict(id=item["id"], layout=layout, slots=[a,b], answer=item["answer"],
                                 selected_titles=[titles[i] for i in pair],
                                 both_support_selected=support <= {titles[i] for i in pair},
                                 all_support_in_context=support <= {titles[i] for i in blocks},
                                 all_support_sentences_retained=retained_sentences, tokens=len(prompt)))
        assert len({r["tokens"] for r in rows[-4:]}) == 1

    order = sorted(range(len(rows)), key=lambda i: len(prompts[i]))
    with torch.inference_mode():
        for start in range(0, len(order), 8):
            batch = order[start:start+8]
            inputs = tokenizer.pad({"input_ids": [prompts[i] for i in batch]}, return_tensors="pt")
            decoded = tokenizer.batch_decode(model.generate(**inputs, max_new_tokens=20, do_sample=False),
                                             skip_special_tokens=True)
            for i, result in zip(batch, decoded):
                em, f1 = answer_scores(result, rows[i]["answer"])
                rows[i].update(prediction=result, exact_match=em, f1=f1)
            if start % 96 == 0:
                print(f"{min(start + 8, len(rows))}/{len(rows)} answers", flush=True)
    items = [rows[i:i+4] for i in range(0, len(rows), 4)]

    def summarize(groups):
        if not groups:
            return {"questions": 0}
        samples = rng.integers(len(groups), size=(10000, len(groups)))
        metrics = {}
        for metric in ("f1", "exact_match"):
            a, b = [np.array([np.mean([row[metric] for row in group if row["layout"] == layout])
                              for group in groups]) for layout in POSITIONS]
            delta = a-b
            metrics[metric] = dict(grouped=float(a.mean()), spread=float(b.mean()), delta=float(delta.mean()),
                                  interval_95=np.quantile(delta[samples].mean(axis=1), [.025,.975]).tolist())
        return dict(questions=len(groups), metrics=metrics)

    report = dict(model="google/flan-t5-small", data="HotpotQA distractor validation", seed=7019,
                  excluded_prior_ids=len(excluded), summary=summarize(items),
                  both_support_selected=summarize([g for g in items if g[0]["both_support_selected"]]),
                  at_least_one_support_missed=summarize([g for g in items if not g[0]["both_support_selected"]]),
                  all_support_in_context=sum(g[0]["all_support_in_context"] for g in items),
                  all_support_sentences_retained=sum(g[0]["all_support_sentences_retained"] for g in items),
                  tokens=[min(map(len, prompts)), max(map(len, prompts))], rows=rows)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k,v in report.items() if k != "rows"},indent=2))


if __name__ == "__main__":
    main()
