#!/usr/bin/env python3
"""Real-scenario verification: a convolutional network on Fashion-MNIST (harder than MNIST), re-testing the
surviving claims of Discoveries #11, #12, #13 -- the generalization GPT's adversarial review asked for.

E1 (#11 BatchNorm): CNN with vs without BN -> is BN faster + higher max stable LR (conditioning) on a real conv net?
E2 (#12 Adam/SGD):  CNN SGD vs Adam vs Adam+L2 in an overfitting regime -> does Adam select a higher-norm, worse
                    solution, and does an explicit norm penalty close the gap (norm-matching)?
E3 (#13 Lottery):   one-shot magnitude prune the CNN -> mask / sign / magnitude decomposition on a real conv net.

Fashion-MNIST is read from a downloaded (untrusted) directory; this script lives elsewhere and is run with -I.
"""
import os, gzip, json, struct
import numpy as np
import torch, torch.nn as nn

torch.set_num_threads(4)
OUT = "/home/user/cpullm/output/open_problems/convnet_verify"
FM = "/tmp/claude-0/-home-user/571f2198-4303-535a-a906-d4b99198b31f/scratchpad/fmnist"


def load_idx_images(path):
    with gzip.open(path, "rb") as f:
        magic, n, r, c = struct.unpack(">IIII", f.read(16))
        return np.frombuffer(f.read(), dtype=np.uint8).reshape(n, r, c).astype("float32") / 255.0


def load_idx_labels(path):
    with gzip.open(path, "rb") as f:
        magic, n = struct.unpack(">II", f.read(8))
        return np.frombuffer(f.read(), dtype=np.uint8).astype("int64")


Xtr_all = load_idx_images(os.path.join(FM, "train-images-idx3-ubyte.gz"))
Ytr_all = load_idx_labels(os.path.join(FM, "train-labels-idx1-ubyte.gz"))
Xte_all = load_idx_images(os.path.join(FM, "t10k-images-idx3-ubyte.gz"))
Yte_all = load_idx_labels(os.path.join(FM, "t10k-labels-idx1-ubyte.gz"))

rng = np.random.default_rng(0)
tri = rng.permutation(len(Xtr_all))[:6000]
Xtr = torch.tensor(Xtr_all[tri]).unsqueeze(1); Ytr = torch.tensor(Ytr_all[tri])
Xte = torch.tensor(Xte_all[:5000]).unsqueeze(1); Yte = torch.tensor(Yte_all[:5000])
N_TR = len(Xtr)
print(f"Fashion-MNIST: train {tuple(Xtr.shape)}, test {tuple(Xte.shape)}")


class CNN(nn.Module):
    def __init__(self, bn, seed, gain=1.0):
        super().__init__(); torch.manual_seed(seed)
        self.bn = bn
        self.c1 = nn.Conv2d(1, 16, 3, padding=1); self.c2 = nn.Conv2d(16, 32, 3, padding=1)
        self.f1 = nn.Linear(32 * 7 * 7, 128); self.f2 = nn.Linear(128, 10)
        self.prunable = [self.c1, self.c2, self.f1, self.f2]
        self.n1 = nn.BatchNorm2d(16) if bn else nn.Identity()
        self.n2 = nn.BatchNorm2d(32) if bn else nn.Identity()
        if gain != 1.0:
            with torch.no_grad():
                for lay in self.prunable: lay.weight.mul_(gain)

    def forward(self, x, masks=None):
        w1 = self.c1.weight if masks is None else self.c1.weight * masks[0]
        x = torch.relu(self.n1(nn.functional.conv2d(x, w1, self.c1.bias, padding=1)))
        x = nn.functional.max_pool2d(x, 2)
        w2 = self.c2.weight if masks is None else self.c2.weight * masks[1]
        x = torch.relu(self.n2(nn.functional.conv2d(x, w2, self.c2.bias, padding=1)))
        x = nn.functional.max_pool2d(x, 2).flatten(1)
        w3 = self.f1.weight if masks is None else self.f1.weight * masks[2]
        x = torch.relu(nn.functional.linear(x, w3, self.f1.bias))
        w4 = self.f2.weight if masks is None else self.f2.weight * masks[3]
        return nn.functional.linear(x, w4, self.f2.bias)


def train(net, masks=None, opt=None, l2=0.0, epochs=8, bs=128, seed=0, noisy_labels=None):
    if opt is None:
        opt = torch.optim.SGD(net.parameters(), lr=0.1, momentum=0.9)
    gen = torch.Generator().manual_seed(seed)
    Y = noisy_labels if noisy_labels is not None else Ytr
    speed = epochs * (N_TR // bs); step = 0; hit = speed
    for _ in range(epochs):
        order = torch.randperm(N_TR, generator=gen)
        for s in range(0, N_TR, bs):
            bi = order[s:s + bs]; opt.zero_grad()
            loss = nn.functional.cross_entropy(net(Xtr[bi], masks), Y[bi])
            if l2: loss = loss + l2 * sum(p.pow(2).sum() for p in net.parameters())
            if not torch.isfinite(loss): return dict(speed=speed, hit=False)
            loss.backward()
            if masks is not None:
                with torch.no_grad():
                    for lay, mk in zip(net.prunable, masks): lay.weight.grad *= mk
            opt.step()
            with torch.no_grad():
                if step % 10 == 0 and hit == speed:
                    tl = nn.functional.cross_entropy(net(Xtr[bi], masks), Y[bi]).item()
                    if tl < 0.5: hit = step
            step += 1
    with torch.no_grad():
        tr = (net(Xtr, masks).argmax(1) == Ytr).float().mean().item()
        te = (net(Xte, masks).argmax(1) == Yte).float().mean().item()
        wn = float(sum(p.pow(2).sum() for p in net.parameters()).sqrt())
    return dict(speed=hit, train_acc=tr, test_acc=te, wnorm=wn)


def max_stable_lr(bn, seed):
    best = 0.0
    for lr in [0.01, 0.03, 0.1, 0.3, 1.0]:
        net = CNN(bn, seed); opt = torch.optim.SGD(net.parameters(), lr=lr, momentum=0.9)
        gen = torch.Generator().manual_seed(5 + seed); ok = True
        for _ in range(200):
            bi = torch.randint(0, N_TR, (128,), generator=gen)
            opt.zero_grad(); loss = nn.functional.cross_entropy(net(Xtr[bi]), Ytr[bi])
            if not torch.isfinite(loss): ok = False; break
            loss.backward(); opt.step()
        with torch.no_grad():
            fl = nn.functional.cross_entropy(net(Xte), Yte).item()
        if ok and np.isfinite(fl) and fl < 1.2: best = lr
    return best


# ------------------------------------------------- E1: BatchNorm (#11)
def e1_batchnorm():
    rows = []
    for bn in [False, True]:
        sp, ml = [], []
        for s in [0, 1]:
            r = train(CNN(bn, s), seed=s, epochs=6); sp.append(r["speed"]); ml.append(max_stable_lr(bn, s))
        rows.append(dict(norm="BN" if bn else "plain", speed=float(np.mean(sp)), max_lr=float(np.mean(ml))))
        print(f"  E1 {rows[-1]['norm']:5s}: speed={rows[-1]['speed']:.0f} maxLR={rows[-1]['max_lr']:.2f}")
    return dict(rows=rows, bn_faster=rows[1]["speed"] < rows[0]["speed"], bn_higher_lr=rows[1]["max_lr"] > rows[0]["max_lr"])


# ------------------------------------------------- E2: Adam vs SGD + norm-matching (#12)
def e2_adam_sgd():
    # overfitting regime: 20% label noise
    g = np.random.default_rng(3); Yn = Ytr.clone()
    flip = torch.tensor(g.random(N_TR) < 0.2); Yn[flip] = torch.tensor(g.integers(0, 10, int(flip.sum().item())))
    rows = []
    def run(kind, l2, s):
        net = CNN(False, s)
        if kind == "SGD": opt = torch.optim.SGD(net.parameters(), lr=0.05, momentum=0.9)
        else: opt = torch.optim.Adam(net.parameters(), lr=0.001)
        r = train(net, opt=opt, l2=l2, epochs=12, seed=s, noisy_labels=Yn); return r
    for kind, l2, tag in [("SGD", 0.0, "SGD"), ("Adam", 0.0, "Adam"), ("Adam", 1e-3, "Adam+L2")]:
        te, wn = [], []
        for s in [0, 1]:
            r = run(kind, l2, s); te.append(r["test_acc"]); wn.append(r["wnorm"])
        rows.append(dict(tag=tag, test_acc=float(np.mean(te)), wnorm=float(np.mean(wn))))
        print(f"  E2 {rows[-1]['tag']:8s}: test_acc={rows[-1]['test_acc']:.3f} ‖w‖={rows[-1]['wnorm']:.1f}")
    sgd, adam, adaml2 = rows
    return dict(rows=rows,
                adam_worse=adam["test_acc"] < sgd["test_acc"],
                adam_higher_norm=adam["wnorm"] > sgd["wnorm"],
                l2_closes_gap=adaml2["test_acc"] > adam["test_acc"] and adaml2["wnorm"] < adam["wnorm"])


# ------------------------------------------------- E3: lottery decomposition (#13)
def cnn_masks(net, sparsity):
    out = []
    for lay in net.prunable:
        w = lay.weight.detach().abs().flatten(); k = int(sparsity * w.numel())
        thr = torch.kthvalue(w, k).values if k > 0 else torch.tensor(-1.0)
        out.append((lay.weight.detach().abs() > thr).float())
    return out


def cnn_rand_masks(ref, seed):
    gen = torch.Generator().manual_seed(seed); out = []
    for m in ref:
        keep = int(m.sum().item()); flat = torch.zeros(m.numel())
        flat[torch.randperm(m.numel(), generator=gen)[:keep]] = 1.0; out.append(flat.view_as(m))
    return out


def e3_lottery(sparsity=0.9):
    rows = []
    for s in [0, 1]:
        init = CNN(False, s); init_state = {k: v.clone() for k, v in init.state_dict().items()}
        signs = [lay.weight.detach().sign().clone() for lay in init.prunable]
        dense = CNN(False, s); dense.load_state_dict(init_state); train(dense, epochs=8, seed=s)
        masks = cnn_masks(dense, sparsity)

        def load(reinit=None, keepsign=False):
            net = CNN(False, s)
            if reinit is None:
                net.load_state_dict(init_state)
            else:
                fresh = CNN(False, reinit)
                with torch.no_grad():
                    for i, lay in enumerate(net.prunable):
                        w = fresh.prunable[i].weight.data.clone()
                        if keepsign: w = w.abs() * signs[i]
                        lay.weight.data.copy_(w); lay.bias.data.copy_(fresh.prunable[i].bias.data)
            return net
        r = {}
        r["winning"] = train(load(), masks, epochs=8, seed=s)["test_acc"]
        r["reinit"] = train(load(reinit=s + 202), masks, epochs=8, seed=s)["test_acc"]
        r["same_sign"] = train(load(reinit=s + 303, keepsign=True), masks, epochs=8, seed=s)["test_acc"]
        r["rand_mask"] = train(load(), cnn_rand_masks(masks, s + 101), epochs=8, seed=s)["test_acc"]
        r["seed"] = s; rows.append(r)
        print(f"  E3 seed{s}: winning={r['winning']:.3f} reinit={r['reinit']:.3f} "
              f"same_sign={r['same_sign']:.3f} rand_mask={r['rand_mask']:.3f}")
    m = {k: float(np.mean([r[k] for r in rows])) for k in ("winning", "reinit", "same_sign", "rand_mask")}
    return dict(rows=rows, mean=m, sparsity=sparsity,
                mask_gain=m["winning"] - m["rand_mask"], sign_gain=m["same_sign"] - m["reinit"],
                magnitude_gain=m["winning"] - m["same_sign"])


def main():
    print("E1 BatchNorm ..."); E1 = e1_batchnorm()
    print("E2 Adam vs SGD ..."); E2 = e2_adam_sgd()
    print("E3 Lottery ..."); E3 = e3_lottery()
    out = dict(dataset="fashion-mnist", n_train=N_TR, E1=E1, E2=E2, E3=E3)
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "CONV.json"), "w"), indent=2, default=float)
    print("\n=== SUMMARY (CNN on Fashion-MNIST) ===")
    print(f"#11 BN faster: {E1['bn_faster']}, BN higher max-LR: {E1['bn_higher_lr']}")
    print(f"#12 Adam worse: {E2['adam_worse']}, Adam higher norm: {E2['adam_higher_norm']}, L2 closes gap: {E2['l2_closes_gap']}")
    print(f"#13 mask={E3['mask_gain']:+.3f} sign={E3['sign_gain']:+.3f} magnitude={E3['magnitude_gain']:+.3f}")
    print("wrote", os.path.join(OUT, "CONV.json"))


if __name__ == "__main__":
    main()
