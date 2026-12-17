"""Run a paired factorial pilot on five sequential handwritten-digit tasks."""
import argparse
import json
from pathlib import Path
import time

import numpy as np
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
import torch
from torch import nn
from torch.func import functional_call


BUFFER = 100
REPLAY = 16
POOL = 64
STEPS = 80
LR = 0.10
EWC = 100.0


def log_loss(model, x, y):
    return nn.functional.cross_entropy(model(x), y)


def select_replay(model, current_loss, x, y, ranked):
    if not ranked:
        return x[:REPLAY], y[:REPLAY]
    params = dict(model.named_parameters())
    grads = torch.autograd.grad(current_loss, tuple(params.values()), retain_graph=True)
    with torch.no_grad():
        next_params = {name: param - LR * grad for (name, param), grad in zip(params.items(), grads)}
        before = nn.functional.cross_entropy(model(x), y, reduction="none")
        after = nn.functional.cross_entropy(functional_call(model, next_params, (x,)), y, reduction="none")
        indices = (after - before).topk(min(REPLAY, len(y))).indices
    return x[indices], y[indices]


def consolidate(model, x, y, indices):
    params = tuple(model.parameters())
    fisher = [torch.zeros_like(param) for param in params]
    for index in indices:
        gradients = torch.autograd.grad(log_loss(model, x[index:index + 1], y[index:index + 1]), params)
        for diagonal, gradient in zip(fisher, gradients):
            diagonal.add_(gradient.detach().square() / len(indices))
    return [(param.detach().clone(), diagonal) for param, diagonal in zip(params, fisher)]


def run(seed, ranked, regularized, regularization, train_x, train_y, test_x, test_y):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    model = nn.Sequential(nn.Linear(64, 64), nn.ReLU(), nn.Linear(64, 10))
    optimizer = torch.optim.SGD(model.parameters(), lr=LR)
    memory, previous, accuracy, seen = [], [], [], 0
    started = time.perf_counter()
    for task in range(5):
        indices = np.flatnonzero(train_y.numpy() // 2 == task)
        for _ in range(STEPS):
            batch = rng.choice(indices, 32, replace=False)
            current = log_loss(model, train_x[batch], train_y[batch])
            loss = current
            if memory:
                candidates = rng.choice(memory, min(POOL, len(memory)), replace=False)
                x, y = select_replay(model, current, train_x[candidates], train_y[candidates], ranked)
                loss = loss + log_loss(model, x, y)
            for snapshot in previous:
                loss = loss + regularization / 2 * sum(
                    (importance * (param - anchor).square()).sum()
                    for param, (anchor, importance) in zip(model.parameters(), snapshot)
                )
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
        fisher_indices = rng.choice(indices, 48, replace=False)
        if regularized:
            previous.append(consolidate(model, train_x, train_y, fisher_indices))
        for index in rng.permutation(indices):
            seen += 1
            if len(memory) < BUFFER:
                memory.append(int(index))
            elif (slot := rng.integers(seen)) < BUFFER:
                memory[slot] = int(index)
        with torch.no_grad():
            correct = model(test_x).argmax(dim=1) == test_y
            accuracy.append([correct[test_y // 2 == t].float().mean().item() for t in range(task + 1)])
    forgetting = np.mean([max(row[t] for row in accuracy[t:]) - accuracy[-1][t] for t in range(4)])
    return dict(forgetting=float(forgetting), new_task=float(np.mean([row[-1] for row in accuracy])),
                final_accuracy=float(np.mean(accuracy[-1])), accuracy=accuracy,
                wall_seconds=time.perf_counter() - started)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--ewc-lambda", type=float, default=EWC)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("replay-regularization-pilot.json"))
    args = parser.parse_args()
    if args.seeds < 2:
        parser.error("--seeds must be at least 2")
    torch.set_num_threads(1)
    data = load_digits()
    x_train, x_test, y_train, y_test = train_test_split(
        data.data / 16, data.target, test_size=0.3, stratify=data.target, random_state=17
    )
    tensors = (torch.tensor(x_train, dtype=torch.float32), torch.tensor(y_train),
               torch.tensor(x_test, dtype=torch.float32), torch.tensor(y_test))
    conditions = {"random": (False, False), "ranked": (True, False),
                  "random_ewc": (False, True), "ranked_ewc": (True, True)}
    trials = [{name: run(seed, *options, args.ewc_lambda, *tensors) for name, options in conditions.items()}
              for seed in range(args.seeds)]
    # Positive means the combined forgetting reduction falls short of additivity.
    interactions = np.array([t["ranked_ewc"]["forgetting"] - t["ranked"]["forgetting"]
                             - t["random_ewc"]["forgetting"] + t["random"]["forgetting"] for t in trials])
    bootstrap = np.random.default_rng(71).choice(interactions, (10000, len(interactions))).mean(axis=1)
    summary = {name: {key: float(np.mean([trial[name][key] for trial in trials]))
                     for key in ("forgetting", "new_task", "final_accuracy", "wall_seconds")} for name in conditions}
    report = dict(settings=dict(dataset="sklearn digits", seeds=args.seeds, tasks=[[2*t, 2*t+1] for t in range(5)],
                                buffer=BUFFER, batch=REPLAY, pool=POOL, updates_per_task=STEPS,
                                learning_rate=LR, ewc_lambda=args.ewc_lambda, fisher_examples_per_task=48),
                  summary=summary, forgetting_interaction=float(interactions.mean()),
                  paired_bootstrap_95=np.quantile(bootstrap, [.025, .975]).tolist(),
                  per_seed_interaction=interactions.tolist(), trials=trials)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "trials"}, indent=2))


if __name__ == "__main__":
    main()
