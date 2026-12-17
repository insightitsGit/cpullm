"""Compare replay ratios and measure adaptation against fresh-start controls."""
import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
import torch
from torch import nn

from test_replay_regularization import BUFFER, LR, POOL, STEPS, log_loss


BATCH = 48
CHECKPOINTS = (0, 5, 10, 20, 40, 80)


def new_model(seed):
    torch.manual_seed(seed)
    return nn.Sequential(nn.Linear(64, 64), nn.ReLU(), nn.Linear(64, 10))


@torch.no_grad()
def accuracy(model, x, y):
    correct = model(x).argmax(dim=1) == y
    return [correct[y // 2 == task].float().mean().item() for task in range(5)]


def learn(model, batches, task, train_x, train_y, test_x, test_y):
    opt = torch.optim.SGD(model.parameters(), lr=LR)
    curve = [accuracy(model, test_x, test_y)[task]]
    for step, batch in enumerate(batches, 1):
        opt.zero_grad()
        log_loss(model, train_x[batch], train_y[batch]).backward()
        opt.step()
        if step in CHECKPOINTS:
            curve.append(accuracy(model, test_x, test_y)[task])
    return curve


def run(seed, schedule, train_x, train_y, test_x, test_y):
    model = new_model(seed)
    reservoir_rng = np.random.default_rng([seed, 1])
    memory, seen, curves, end_accuracy = [], 0, [], []
    for task in range(5):
        indices = np.flatnonzero(train_y.numpy() // 2 == task)
        current_rng = np.random.default_rng([seed, task, 2])
        replay_rng = np.random.default_rng([seed, task, 3])
        counts = schedule if memory else (0,) * STEPS
        current = [current_rng.choice(indices, BATCH, replace=False)[:BATCH - replay] for replay in counts]
        mixed = [
            np.concatenate([batch, replay_rng.choice(memory, min(POOL, len(memory)), replace=False)[:replay]])
            if replay else batch for batch, replay in zip(current, counts)
        ]
        continual = learn(model, mixed, task, train_x, train_y, test_x, test_y)
        fresh = learn(new_model(seed), current, task, train_x, train_y, test_x, test_y)
        curves.append(dict(continual=continual, fresh_matched_current=fresh))
        end_accuracy.append(accuracy(model, test_x, test_y))
        for index in reservoir_rng.permutation(indices):
            seen += 1
            if len(memory) < BUFFER:
                memory.append(int(index))
            elif (slot := reservoir_rng.integers(seen)) < BUFFER:
                memory[slot] = int(index)
    forgetting = np.mean([max(row[t] for row in end_accuracy[t:]) - end_accuracy[-1][t] for t in range(4)])
    continual = np.mean([row["continual"] for row in curves[1:]], axis=0)
    fresh = np.mean([row["fresh_matched_current"] for row in curves[1:]], axis=0)
    return dict(forgetting=float(forgetting), final_accuracy=float(np.mean(end_accuracy[-1])),
                learning_auc=float(np.trapezoid(continual, CHECKPOINTS) / STEPS),
                fresh_auc=float(np.trapezoid(fresh, CHECKPOINTS) / STEPS),
                learning_at_step_10=float(continual[2]), fresh_at_step_10=float(fresh[2]),
                curves=curves, end_accuracy=end_accuracy)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--timing", action="store_true", help="Compare schedules at the same total replay budget.")
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("replay-mix-pilot.json"))
    args = parser.parse_args()
    if args.seeds < 2:
        parser.error("--seeds must be at least 2")
    torch.set_num_threads(1)
    digits = load_digits()
    x_train, x_test, y_train, y_test = train_test_split(
        digits.data / 16, digits.target, test_size=0.3, stratify=digits.target, random_state=17
    )
    tensors = (torch.tensor(x_train, dtype=torch.float32), torch.tensor(y_train),
               torch.tensor(x_test, dtype=torch.float32), torch.tensor(y_test))
    schedules = {str(count): (count,) * STEPS for count in (0, 8, 16, 24)}
    if args.timing:
        half = STEPS // 2
        schedules = {"fixed_16": (16,) * STEPS, "8_to_24": (8,) * half + (24,) * half,
                     "24_to_8": (24,) * half + (8,) * half}
        assert {sum(schedule) for schedule in schedules.values()} == {16 * STEPS}
    results = {label: [run(seed, schedule, *tensors) for seed in range(args.seeds)]
               for label, schedule in schedules.items()}
    summary = {count: {key: float(np.mean([row[key] for row in rows]))
                       for key in rows[0] if key not in ("curves", "end_accuracy")}
               for count, rows in results.items()}
    report = dict(seeds=args.seeds, batch_size=BATCH, buffer_size=BUFFER, updates_per_task=STEPS,
                  checkpoints=CHECKPOINTS, schedules=schedules, summary=summary, trials=results)
    if args.timing:
        rng = np.random.default_rng(72)
        samples = rng.integers(args.seeds, size=(10000, args.seeds))
        paired = {}
        for label in ("8_to_24", "24_to_8"):
            paired[label] = {}
            for metric in ("learning_at_step_10", "learning_auc", "forgetting", "final_accuracy"):
                differences = np.array([a[metric] - b[metric] for a, b in
                                        zip(results[label], results["fixed_16"])])
                paired[label][metric] = dict(mean=float(differences.mean()),
                    bootstrap_95=np.quantile(differences[samples].mean(axis=1), [.025, .975]).tolist())
        report["paired_vs_fixed"] = paired
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
