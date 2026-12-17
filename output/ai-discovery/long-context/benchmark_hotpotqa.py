"""Compare shuffled, lexical, and oracle passage ordering on HotpotQA."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import string

import numpy as np
import pyarrow.parquet as pq
import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer


ROOT = Path(__file__).resolve().parent
POLICIES = ("shuffled", "bm25", "oracle")


def terms(text):
    return re.findall(r"\w+", text.casefold())


def bm25(question, documents):
    rows = [Counter(terms(text)) for text in documents]
    lengths = [sum(row.values()) for row in rows]
    average = sum(lengths) / len(rows)
    score = [0.0] * len(rows)
    for term in set(terms(question)):
        df = sum(term in row for row in rows)
        idf = math.log1p((len(rows) - df + 0.5) / (df + 0.5))
        for i, row in enumerate(rows):
            count = row[term]
            score[i] += idf * 2.2 * count / (count + 1.2 * (0.25 + 0.75 * lengths[i] / average))
    return sorted(range(len(rows)), key=lambda i: (-score[i], i))


def normalize(text):
    text = text.casefold().translate(str.maketrans("", "", string.punctuation))
    return tuple(re.sub(r"\b(a|an|the)\b", " ", text).split())


def answer_scores(prediction, answer):
    left, right = normalize(prediction), normalize(answer)
    common = sum((Counter(left) & Counter(right)).values())
    f1 = 2 * common / (len(left) + len(right)) if left and right else float(left == right)
    if any(tokens in (("yes",), ("no",), ("noanswer",)) for tokens in (left, right)) and left != right:
        f1 = 0.0
    return float(left == right), f1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("build/long-context-benchmark/hotpotqa.parquet"))
    parser.add_argument("--model", default="build/local-models/flan-t5-small")
    parser.add_argument("--items", type=int, default=96)
    parser.add_argument("--sentence-selection", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "hotpotqa-reordering-results.json")
    args = parser.parse_args()
    torch.set_num_threads(4)
    tokenizer = AutoTokenizer.from_pretrained(args.model, local_files_only=True)
    model = AutoModelForSeq2SeqLM.from_pretrained(args.model, local_files_only=True).eval()
    data = pq.read_table(args.data).to_pylist()
    rng = np.random.default_rng(913)
    policies = ("shuffled", "bm25", "selected_shuffled", "selected_bm25") if args.sentence_selection else POLICIES
    indices = rng.choice(len(data), args.items, replace=False)
    header = tokenizer.encode("Answer the question using the passages. Give a short answer.\n", add_special_tokens=False)
    prompts, rows = [], []
    for index in indices:
        item = data[index]
        titles, sentences = item["context"]["title"], item["context"]["sentences"]
        support = set(item["supporting_facts"]["title"])
        assert support and support <= set(titles)
        texts = [f"{title}: {' '.join(lines)}" for title, lines in zip(titles, sentences)]
        # Cap each passage independently, then reuse the exact blocks in all orders.
        blocks = [tokenizer.encode(f"\nPassage: {text}", add_special_tokens=False)[:96] for text in texts]
        support_text = [sentences[titles.index(title)][j].strip()
                        for title, j in zip(item["supporting_facts"]["title"], item["supporting_facts"]["sent_id"])]
        tail = tokenizer.encode(f"\nQuestion: {item['question']}\nAnswer:", add_special_tokens=False)
        shuffle = rng.permutation(len(texts)).tolist()
        ranked = list(map(shuffle.__getitem__, bm25(item["question"], [texts[i] for i in shuffle])))
        oracle = sorted(shuffle, key=lambda i: titles[i] not in support)
        orders = (shuffle, ranked, shuffle, ranked) if args.sentence_selection else (shuffle, ranked, oracle)
        if args.sentence_selection:
            selected_blocks = [
                tokenizer.encode("\nPassage: " + title + ": " +
                    " ".join(lines[i] for i in bm25(item["question"], lines)),
                    add_special_tokens=False)[:len(block)] if lines and any(terms(line) for line in lines) else block
                for title, lines, block in zip(titles, sentences, blocks)
            ]
            # Different sentence boundaries can change tokenization by a few tokens.
            # Keep the original block if the selected version cannot fill its quota.
            selected_blocks = [new if len(new) == len(old) else old for old, new in zip(blocks, selected_blocks)]
        for policy, order in zip(policies, orders):
            chosen = selected_blocks if policy.startswith("selected") else blocks
            ids = header + [token for i in order for token in chosen[i]] + tail + [tokenizer.eos_token_id]
            prompts.append(ids)
            ranks = [rank for rank, i in enumerate(order, 1) if titles[i] in support]
            support_retained = all(" ".join(line.split()) in " ".join(
                tokenizer.decode(chosen[titles.index(title)]).split())
                for line, title in zip(support_text, item["supporting_facts"]["title"]))
            rows.append(dict(id=item["id"], policy=policy, answer=item["answer"], tokens=len(ids),
                             first_support_rank=min(ranks), all_support_top_two=max(ranks) <= 2,
                             support_sentences_retained=support_retained))
        assert len({row["tokens"] for row in rows[-len(policies):]}) == 1
    # Bucket lengths to reduce padding. Restore score rows to their paired order.
    bucketed = sorted(range(len(prompts)), key=lambda i: len(prompts[i]))
    with torch.inference_mode():
        for start in range(0, len(bucketed), 8):
            batch = bucketed[start:start + 8]
            inputs = tokenizer.pad({"input_ids": [prompts[i] for i in batch]}, return_tensors="pt")
            outputs = model.generate(**inputs, max_new_tokens=20, do_sample=False)
            for index, prediction in zip(batch, tokenizer.batch_decode(outputs, skip_special_tokens=True)):
                em, f1 = answer_scores(prediction, rows[index]["answer"])
                rows[index].update(prediction=prediction, exact_match=em, f1=f1)
            if start % 48 == 0:
                print(f"{min(start + 8, len(rows))}/{len(rows)} answers", flush=True)
    samples = rng.integers(args.items, size=(10000, args.items))
    summary = {}
    stride = len(policies)
    for offset, policy in enumerate(policies):
        group = rows[offset::stride]
        baseline = rows[::stride]
        summary[policy] = {
            key: float(np.mean([r[key] for r in group]))
            for key in ("exact_match", "f1", "all_support_top_two", "support_sentences_retained")
        }
        for metric in ("exact_match", "f1"):
            delta = np.array([r[metric] - b[metric] for r, b in zip(group, baseline)])
            summary[policy][metric + "_vs_shuffle"] = dict(
                delta=float(delta.mean()), interval_95=np.quantile(delta[samples].mean(axis=1), [.025, .975]).tolist()
            )
    item_rows = rows[::stride]
    bm25_rows = rows[1::stride]
    subgroups = {}
    for label, condition in {
        "bm25_both_support_top_two": lambda x: x["all_support_top_two"],
        "bm25_some_support_below_two": lambda x: not x["all_support_top_two"],
    }.items():
        pairs = [(r, base) for r, base in zip(bm25_rows, item_rows) if condition(r)]
        subgroups[label] = dict(count=len(pairs),
            f1_delta=float(np.mean([r["f1"] - base["f1"] for r, base in pairs])) if pairs else None)
    report = dict(model="google/flan-t5-small", dataset="HotpotQA distractor validation",
                  dataset_sha256=hashlib.file_digest(args.data.open("rb"), "sha256").hexdigest(),
                  questions=args.items, seed=913, passage_token_cap=96,
                  token_range=[min(r["tokens"] for r in item_rows), max(r["tokens"] for r in item_rows)],
                  retained_support_share=float(np.mean([r["support_sentences_retained"] for r in item_rows])),
                  summary=summary, subgroups=subgroups, rows=rows)
    if args.sentence_selection:
        a, b, c, d = (np.array([row["f1"] for row in rows[i::stride]]) for i in range(stride))
        effect = (d - c) - (b - a)
        report["selection_x_reordering"] = dict(delta=float(effect.mean()),
            interval_95=np.quantile(effect[samples].mean(axis=1), [.025, .975]).tolist())
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, indent=2))


if __name__ == "__main__":
    main()
