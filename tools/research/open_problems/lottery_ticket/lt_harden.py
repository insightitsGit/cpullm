#!/usr/bin/env python3
"""Discovery #13 HARDENING: stress-test "a winning ticket is mostly MASK structure; the init helps only via SIGN".

H1 iterative magnitude pruning (IMP): the gold-standard LTH procedure (prune 20% / round, rewind to init). Does
   the mask/sign/magnitude decomposition survive IMP (vs the one-shot pruning in the discovery)?
H2 sign-shuffle control: keep the ORIGINAL init magnitudes but flip a fraction f of signs. If the SIGN PATTERN
   carries the init's benefit, accuracy should fall from winning toward reinit as f -> 0.5.
H3 convolutional network: repeat the decomposition on a small CNN (not an MLP) to test architecture generality.
"""
import os, sys, json
import numpy as np
import torch, torch.nn as nn

sys.path.insert(0, os.path.dirname(__file__))
from lt_sim import (LeNet, train, magnitude_masks, random_masks, set_weights,
                    Xtr, Ytr, Xte, Yte, N_TR, DIMS)

torch.set_num_threads(4)
OUT = "/home/user/cpullm/output/open_problems/lottery_ticket"


# ------------------------------------------------------------------ H1 iterative magnitude pruning
def prune_more(net, masks, frac):
    """Remove the smallest-|w| `frac` of the CURRENTLY KEPT weights, per layer (cumulative)."""
    new = []
    for lin, m in zip(net.fc, masks):
        w = (lin.weight.detach().abs() * m).flatten()
        kept = m.flatten() > 0
        vals = w[kept]
        k = int(frac * vals.numel())
        if k > 0:
            thr = torch.kthvalue(vals, k).values
            nm = ((lin.weight.detach().abs() > thr).float()) * m
        else:
            nm = m.clone()
        new.append(nm)
    return new


def imp_mask(seed, rounds=5, frac=0.2, epochs=12):
    init = LeNet(seed); init_state = {k: v.clone() for k, v in init.state_dict().items()}
    signs = [init.fc[i].weight.detach().sign().clone() for i in range(3)]
    masks = [torch.ones_like(init.fc[i].weight) for i in range(3)]
    for _ in range(rounds):
        net = LeNet(seed); net.load_state_dict(init_state)       # rewind to original init each round
        train(net, masks, epochs=epochs, seed=seed)
        masks = prune_more(net, masks, frac)
    sparsity = 1 - float(sum(m.sum() for m in masks) / sum(m.numel() for m in masks))
    return masks, init_state, signs, sparsity


def variants_at(masks, init_state, signs, seed, rmask_seed):
    out = {}
    net = LeNet(seed); set_weights(net, src_state=init_state); out["winning"] = train(net, masks, seed=seed)
    net = LeNet(seed); set_weights(net, reinit_seed=seed + 202); out["reinit"] = train(net, masks, seed=seed)
    net = LeNet(seed); set_weights(net, reinit_seed=seed + 303, keep_sign_of=signs); out["same_sign"] = train(net, masks, seed=seed)
    rmask = random_masks(masks, rmask_seed)
    net = LeNet(seed); set_weights(net, src_state=init_state); out["rand_mask"] = train(net, rmask, seed=seed)
    return out


def h1_imp():
    rows = []
    for s in [0, 1]:
        masks, init_state, signs, sp = imp_mask(s)
        r = variants_at(masks, init_state, signs, s, s + 101); r["seed"] = s; r["sparsity"] = sp
        rows.append(r)
        print(f"  IMP seed{s} sparsity={sp:.3f}: winning={r['winning']:.3f} reinit={r['reinit']:.3f} "
              f"same_sign={r['same_sign']:.3f} rand_mask={r['rand_mask']:.3f}")
    m = {k: float(np.mean([r[k] for r in rows])) for k in ("winning", "reinit", "same_sign", "rand_mask")}
    sp = float(np.mean([r["sparsity"] for r in rows]))
    return dict(rows=rows, mean=m, sparsity=sp,
                mask_gain=m["winning"] - m["rand_mask"], sign_gain=m["same_sign"] - m["reinit"],
                magnitude_gain=m["winning"] - m["same_sign"], init_total=m["winning"] - m["reinit"])


# ------------------------------------------------------------------ H2 sign-shuffle control
def h2_sign_shuffle(sparsity=0.9):
    rows = []
    for s in [0, 1]:
        init = LeNet(s); init_state = {k: v.clone() for k, v in init.state_dict().items()}
        dense = LeNet(s); dense.load_state_dict(init_state); train(dense, None, seed=s)
        masks = magnitude_masks(dense, sparsity)
        gen = torch.Generator().manual_seed(500 + s)
        for f in [0.0, 0.1, 0.25, 0.5]:
            net = LeNet(s); net.load_state_dict(init_state)
            with torch.no_grad():
                for i, lin in enumerate(net.fc):
                    flip = (torch.rand(lin.weight.shape, generator=gen) < f).float() * -2 + 1  # +1 keep, -1 flip
                    lin.weight.mul_(flip)
            acc = train(net, masks, seed=s)
            rows.append(dict(seed=s, flip_frac=f, test_acc=acc))
            print(f"  sign-shuffle seed{s} f={f}: acc={acc:.3f}")
    curve = [(f, float(np.mean([r["test_acc"] for r in rows if r["flip_frac"] == f]))) for f in [0.0, 0.1, 0.25, 0.5]]
    return dict(rows=rows, curve=curve)


# ------------------------------------------------------------------ H3 convolutional network
class SmallCNN(nn.Module):
    def __init__(self, seed):
        super().__init__(); torch.manual_seed(seed)
        self.conv = nn.Conv2d(1, 8, 3, padding=1)
        self.fc1 = nn.Linear(8 * 14 * 14, 64); self.fc2 = nn.Linear(64, 10)
        self.prunable = [self.conv, self.fc1, self.fc2]

    def forward(self, x, masks=None):
        x = x.view(-1, 1, 28, 28)
        w = self.conv.weight if masks is None else self.conv.weight * masks[0]
        x = torch.relu(nn.functional.conv2d(x, w, self.conv.bias, padding=1))
        x = nn.functional.max_pool2d(x, 2).flatten(1)
        w1 = self.fc1.weight if masks is None else self.fc1.weight * masks[1]
        x = torch.relu(nn.functional.linear(x, w1, self.fc1.bias))
        w2 = self.fc2.weight if masks is None else self.fc2.weight * masks[2]
        return nn.functional.linear(x, w2, self.fc2.bias)


def train_cnn(net, masks, epochs=8, lr=0.1, bs=128, seed=0):
    opt = torch.optim.SGD(net.parameters(), lr=lr, momentum=0.9)
    gen = torch.Generator().manual_seed(seed)
    for _ in range(epochs):
        order = torch.randperm(N_TR, generator=gen)
        for s in range(0, N_TR, bs):
            bi = order[s:s + bs]; opt.zero_grad()
            loss = nn.functional.cross_entropy(net(Xtr[bi], masks), Ytr[bi])
            loss.backward()
            if masks is not None:
                with torch.no_grad():
                    for lay, mk in zip(net.prunable, masks): lay.weight.grad *= mk
            opt.step()
    with torch.no_grad():
        return (net(Xte, masks).argmax(1) == Yte).float().mean().item()


def cnn_masks(net, sparsity):
    out = []
    for lay in net.prunable:
        w = lay.weight.detach().abs().flatten(); k = int(sparsity * w.numel())
        thr = torch.kthvalue(w, k).values if k > 0 else torch.tensor(-1.0)
        out.append((lay.weight.detach().abs() > thr).float())
    return out


def cnn_random_masks(ref, seed):
    gen = torch.Generator().manual_seed(seed); out = []
    for m in ref:
        keep = int(m.sum().item()); flat = torch.zeros(m.numel())
        flat[torch.randperm(m.numel(), generator=gen)[:keep]] = 1.0; out.append(flat.view_as(m))
    return out


def h3_cnn(sparsity=0.9):
    rows = []
    for s in [0, 1]:
        init = SmallCNN(s); init_state = {k: v.clone() for k, v in init.state_dict().items()}
        signs = [lay.weight.detach().sign().clone() for lay in init.prunable]
        dense = SmallCNN(s); dense.load_state_dict(init_state); train_cnn(dense, None, seed=s)
        masks = cnn_masks(dense, sparsity)

        def load(net, src=None, reinit=None, keepsign=None):
            if src is not None: net.load_state_dict(src)
            if reinit is not None:
                fresh = SmallCNN(reinit)
                with torch.no_grad():
                    for i, lay in enumerate(net.prunable):
                        w = fresh.prunable[i].weight.data.clone()
                        if keepsign is not None: w = w.abs() * signs[i]
                        lay.weight.data.copy_(w); lay.bias.data.copy_(fresh.prunable[i].bias.data)
            return net
        r = {}
        net = load(SmallCNN(s), src=init_state); r["winning"] = train_cnn(net, masks, seed=s)
        net = load(SmallCNN(s), reinit=s + 202); r["reinit"] = train_cnn(net, masks, seed=s)
        net = load(SmallCNN(s), reinit=s + 303, keepsign=True); r["same_sign"] = train_cnn(net, masks, seed=s)
        net = load(SmallCNN(s), src=init_state); r["rand_mask"] = train_cnn(net, cnn_random_masks(masks, s + 101), seed=s)
        r["seed"] = s; rows.append(r)
        print(f"  CNN seed{s}: winning={r['winning']:.3f} reinit={r['reinit']:.3f} "
              f"same_sign={r['same_sign']:.3f} rand_mask={r['rand_mask']:.3f}")
    m = {k: float(np.mean([r[k] for r in rows])) for k in ("winning", "reinit", "same_sign", "rand_mask")}
    return dict(rows=rows, mean=m, sparsity=sparsity,
                mask_gain=m["winning"] - m["rand_mask"], sign_gain=m["same_sign"] - m["reinit"],
                magnitude_gain=m["winning"] - m["same_sign"], init_total=m["winning"] - m["reinit"])


def main():
    print("H1 iterative magnitude pruning ..."); H1 = h1_imp()
    print("H2 sign-shuffle ..."); H2 = h2_sign_shuffle()
    print("H3 CNN ..."); H3 = h3_cnn()
    out = dict(H1=H1, H2=H2, H3=H3)
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "LT_HARDEN.json"), "w"), indent=2, default=float)
    print("\n=== H1 IMP (sparsity %.2f) ===" % H1["sparsity"])
    print(f"  mask={H1['mask_gain']:+.3f} sign={H1['sign_gain']:+.3f} magnitude={H1['magnitude_gain']:+.3f}")
    print("=== H2 sign-shuffle (acc vs flip fraction) ===")
    for f, a in H2["curve"]: print(f"  f={f}: acc={a:.3f}")
    print("=== H3 CNN (sparsity %.2f) ===" % H3["sparsity"])
    print(f"  mask={H3['mask_gain']:+.3f} sign={H3['sign_gain']:+.3f} magnitude={H3['magnitude_gain']:+.3f}")
    print("wrote", os.path.join(OUT, "LT_HARDEN.json"))


if __name__ == "__main__":
    main()
