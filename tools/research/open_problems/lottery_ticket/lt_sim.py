#!/usr/bin/env python3
"""Discovery #13: decompose the lottery-ticket advantage into MASK structure vs init SIGN vs init MAGNITUDE.

LeNet-300-100 on MNIST, one-shot magnitude pruning. At each target sparsity we train from the same pruned mask
under variants that isolate each factor, and partition the winning-ticket gain:
    winning   : winning mask + original init            (the LTH ticket)
    reinit    : winning mask + fresh random init        (does exact init matter?)
    same_sign : winning mask + |fresh init| * sign(w0)  (keep sign, randomize magnitude)
    rand_mask : random mask (same per-layer sparsity) + original init  (does structure matter?)
"""
import os, json
import numpy as np
import torch
import torch.nn as nn

torch.set_num_threads(4)
OUT = "/home/user/cpullm/output/open_problems/lottery_ticket"
SCR = "/tmp/claude-0/-home-user/571f2198-4303-535a-a906-d4b99198b31f/scratchpad"

X = np.load(os.path.join(SCR, "mnist_X.npy")).astype(np.float32)
y = np.load(os.path.join(SCR, "mnist_y.npy")).astype(np.int64)
X = X.reshape(len(X), -1) / 255.0 if X.max() > 1.5 else X.reshape(len(X), -1)
g0 = np.random.default_rng(0)
perm = g0.permutation(len(X))
N_TR, N_TE = 5000, 5000
tr_idx, te_idx = perm[:N_TR], perm[N_TR:N_TR + N_TE]
Xtr = torch.tensor(X[tr_idx]); Ytr = torch.tensor(y[tr_idx])
Xte = torch.tensor(X[te_idx]); Yte = torch.tensor(y[te_idx])
DIMS = [784, 300, 100, 10]


class LeNet(nn.Module):
    def __init__(self, seed):
        super().__init__(); torch.manual_seed(seed)
        self.fc = nn.ModuleList([nn.Linear(DIMS[i], DIMS[i + 1]) for i in range(3)])

    def forward(self, x, masks=None):
        for i, lin in enumerate(self.fc):
            w = lin.weight if masks is None else lin.weight * masks[i]
            x = nn.functional.linear(x, w, lin.bias)
            if i < 2:
                x = torch.relu(x)
        return x


def train(net, masks, epochs=14, lr=0.1, bs=128, seed=0):
    opt = torch.optim.SGD(net.parameters(), lr=lr, momentum=0.9)
    gen = torch.Generator().manual_seed(seed)
    for _ in range(epochs):
        order = torch.randperm(N_TR, generator=gen)
        for s in range(0, N_TR, bs):
            bi = order[s:s + bs]
            opt.zero_grad()
            loss = nn.functional.cross_entropy(net(Xtr[bi], masks), Ytr[bi])
            loss.backward()
            if masks is not None:                 # keep pruned weights at zero gradient
                with torch.no_grad():
                    for i, lin in enumerate(net.fc):
                        lin.weight.grad *= masks[i]
            opt.step()
    with torch.no_grad():
        acc = (net(Xte, masks).argmax(1) == Yte).float().mean().item()
    return acc


def magnitude_masks(net, sparsity):
    """Per-layer magnitude prune to target fraction pruned."""
    masks = []
    for lin in net.fc:
        w = lin.weight.detach().abs().flatten()
        k = int(sparsity * w.numel())
        thr = torch.kthvalue(w, k).values if k > 0 else torch.tensor(-1.0)
        masks.append((lin.weight.detach().abs() > thr).float())
    return masks


def random_masks(ref_masks, seed):
    gen = torch.Generator().manual_seed(seed)
    out = []
    for m in ref_masks:
        keep = int(m.sum().item()); flat = torch.zeros(m.numel())
        idx = torch.randperm(m.numel(), generator=gen)[:keep]; flat[idx] = 1.0
        out.append(flat.view_as(m))
    return out


def set_weights(net, src_state=None, reinit_seed=None, keep_sign_of=None):
    """Load original (src_state), or reinit fresh (reinit_seed), optionally keeping sign of keep_sign_of."""
    if src_state is not None:
        net.load_state_dict(src_state)
    if reinit_seed is not None:
        fresh = LeNet(reinit_seed)
        with torch.no_grad():
            for i, lin in enumerate(net.fc):
                w = fresh.fc[i].weight.data.clone()
                if keep_sign_of is not None:
                    w = w.abs() * torch.sign(keep_sign_of[i])
                lin.weight.data.copy_(w); lin.bias.data.copy_(fresh.fc[i].bias.data)
    return net


def run_sparsity(sparsity, seed):
    # 1) dense train to get magnitude ranking; keep the ORIGINAL init to rewind to
    init = LeNet(seed); init_state = {k: v.clone() for k, v in init.state_dict().items()}
    init_signs = [init.fc[i].weight.detach().sign().clone() for i in range(3)]
    dense = LeNet(seed); dense.load_state_dict(init_state)
    dense_acc = train(dense, None, seed=seed)
    wmask = magnitude_masks(dense, sparsity)
    rmask = random_masks(wmask, seed + 101)

    res = {}
    # winning: winning mask + original init
    net = LeNet(seed); set_weights(net, src_state=init_state)
    res["winning"] = train(net, wmask, seed=seed)
    # reinit: winning mask + fresh random init
    net = LeNet(seed); set_weights(net, reinit_seed=seed + 202)
    res["reinit"] = train(net, wmask, seed=seed)
    # same_sign: winning mask + |fresh| * sign(original init)
    net = LeNet(seed); set_weights(net, reinit_seed=seed + 303, keep_sign_of=init_signs)
    res["same_sign"] = train(net, wmask, seed=seed)
    # rand_mask: random mask + original init
    net = LeNet(seed); set_weights(net, src_state=init_state)
    res["rand_mask"] = train(net, rmask, seed=seed)
    res["dense"] = dense_acc
    return res


def main():
    sparsities = [0.5, 0.8, 0.9, 0.95, 0.97]
    seeds = [0, 1]
    rows = []
    for sp in sparsities:
        for s in seeds:
            r = run_sparsity(sp, s); r["sparsity"] = sp; r["seed"] = s
            rows.append(r)
            print(f"sp={sp:<5} seed{s}: dense={r['dense']:.3f} winning={r['winning']:.3f} "
                  f"reinit={r['reinit']:.3f} same_sign={r['same_sign']:.3f} rand_mask={r['rand_mask']:.3f}")

    # aggregate + decomposition per sparsity
    summ = []
    for sp in sparsities:
        g = [r for r in rows if r["sparsity"] == sp]
        m = {k: float(np.mean([r[k] for r in g])) for k in ("dense", "winning", "reinit", "same_sign", "rand_mask")}
        # decomposition of the winning ticket's accuracy relative to the random-mask baseline
        mask_gain = m["winning"] - m["rand_mask"]          # value of the winning STRUCTURE (both orig init)
        init_total = m["winning"] - m["reinit"]            # value of keeping the original init (mask fixed)
        sign_gain = m["same_sign"] - m["reinit"]           # part of init value that is just the SIGN
        magnitude_gain = m["winning"] - m["same_sign"]     # part that needs exact magnitudes
        summ.append(dict(sparsity=sp, **m, mask_gain=mask_gain, init_total=init_total,
                         sign_gain=sign_gain, magnitude_gain=magnitude_gain))

    out = dict(rows=rows, summary=summ, dims=DIMS, n_train=N_TR)
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "LT.json"), "w"), indent=2, default=float)

    print("\n--- decomposition (mean over seeds) ---")
    print(f"{'sparsity':>8} {'winning':>8} {'reinit':>7} {'sameSgn':>8} {'randMask':>8} | "
          f"{'mask':>6} {'initTot':>7} {'sign':>6} {'magn':>6}")
    for s in summ:
        print(f"{s['sparsity']:>8} {s['winning']:>8.3f} {s['reinit']:>7.3f} {s['same_sign']:>8.3f} "
              f"{s['rand_mask']:>8.3f} | {s['mask_gain']:>6.3f} {s['init_total']:>7.3f} "
              f"{s['sign_gain']:>6.3f} {s['magnitude_gain']:>6.3f}")
    print("wrote", os.path.join(OUT, "LT.json"))


if __name__ == "__main__":
    main()
