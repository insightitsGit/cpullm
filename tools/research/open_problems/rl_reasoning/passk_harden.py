"""Hardening for Discovery #6 (RL reasoning: sharpening vs expansion). Three stress tests:

  H1  Finite-sample measurement. Real pass@k is ESTIMATED from n samples with the unbiased k-of-n
      estimator and is only defined for k <= n. We simulate the measurement (base: c~Binom(n,p);
      RL: r~Binom(D,s) correct slots then c~Binom(n,r/D)) and ask whether the sharpening crossover
      survives estimation noise -- and whether it is even observable within a feasible budget n.

  H2  Difficulty distribution & base reach. The closed-form boundary eps*(D,Q0)=Q0(1-m)/(m(1-Q0))
      is re-tested across difficulty laws (Beta, log-uniform, power-law) and base-reach Q0.

  H3  Diversity mechanism. Replace the hard effective-sample ceiling D with a completely different
      diversity model -- correlated attempts via Beta-Binomial overdispersion (concentration kappa) --
      and check the base-catches-up crossover is still there.

UNVERIFIED_HYPOTHESIS. Not a claim about any specific deployed model.
"""
from __future__ import annotations
import json, time
from pathlib import Path
import numpy as np
from scipy.special import gammaln, betaln

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "rl_reasoning"
N = 4000
Q0 = 0.5
BETA = 3.0
A, B = 0.5, 4.0


def sharpen(p):
    return p ** (1.0 / (1.0 + BETA))


def difficulty(kind, size, rng):
    if kind == "beta":
        return rng.beta(A, B, size)
    if kind == "loguniform":
        return 10.0 ** rng.uniform(-4, np.log10(0.5), size)         # hard, spanning 4 decades
    if kind == "powerlaw":
        # p = u^3 on (0, 0.6): heavy mass near 0 (very hard problems)
        return 0.6 * rng.uniform(0, 1, size) ** 3
    raise ValueError(kind)


# ---------- H1: finite-sample unbiased pass@k ----------
def unbiased_passk(c, n, k):
    """Vectorized unbiased pass@k estimator per problem: 1 - C(n-c,k)/C(n,k)."""
    c = np.asarray(c)
    out = np.ones(len(c))                     # if n-c < k -> estimator = 1
    ok = (n - c) >= k
    nc = (n - c)[ok]
    logterm = (gammaln(nc + 1) - gammaln(nc - k + 1)) - (gammaln(n + 1) - gammaln(n - k + 1))
    out[ok] = 1.0 - np.exp(logterm)
    return out


def h1():
    DIV = [4, 16, 64]
    NS = [64, 256, 1024]
    SEEDS = 20
    cells = {}
    for D in DIV:
        for n in NS:
            kgrid = np.unique(np.round(np.logspace(0, np.log10(n), 24)).astype(int))
            base_m, rl_m = [], []
            for s in range(SEEDS):
                rng = np.random.default_rng(1000 + s)
                p = np.zeros(N); nr = int(Q0 * N); p[:nr] = difficulty("beta", nr, rng)
                sr = p.copy(); sr[p > 0] = sharpen(p[p > 0])
                cb = rng.binomial(n, p)                                   # base: independent
                r = rng.binomial(D, np.clip(sr, 0, 1))                    # RL: correct slots of D
                crl = rng.binomial(n, r / D)                             # RL: capped-diversity draws
                base_m.append([unbiased_passk(cb, n, int(k)).mean() for k in kgrid])
                rl_m.append([unbiased_passk(crl, n, int(k)).mean() for k in kgrid])
            base_m = np.array(base_m); rl_m = np.array(rl_m)
            gap = rl_m.mean(0) - base_m.mean(0)
            # crossover within budget: first k where base measured >= RL measured
            cross_k = -1
            for j in range(1, len(kgrid)):
                if gap[j] < -1e-3:
                    cross_k = int(kgrid[j]); break
            cells[f"D={D}|n={n}"] = dict(
                kgrid=kgrid.tolist(), base=base_m.mean(0).tolist(), rl=rl_m.mean(0).tolist(),
                base_sd=base_m.std(0).tolist(), rl_sd=rl_m.std(0).tolist(),
                pass1_gap=float(gap[0]), passn_gap=float(gap[-1]),
                cross_within_budget=cross_k, n=n)
    return cells


# ---------- H2: closed-form boundary across difficulty laws & Q0 ----------
def h2():
    DIV = [4, 16, 64]
    KINDS = ["beta", "loguniform", "powerlaw"]
    Q0S = [0.3, 0.5, 0.7]
    EPS = np.linspace(0, 0.4, 41)
    rows = {}
    for kind in KINDS:
        for q0 in Q0S:
            for D in DIV:
                rng = np.random.default_rng(42)
                # reachable success (sharpened) and the per-problem ceiling m(D)
                p = difficulty(kind, 60000, rng)
                s = sharpen(p)
                mD = float(np.mean(1.0 - (1.0 - s) ** D))
                eps_cf = q0 * (1 - mD) / (mD * (1 - q0))
                # simulated boundary: asym gap = rl_asym - base_asym, base_asym=q0,
                # rl_asym = mD*(q0 + eps*(1-q0)); find eps where it crosses 0
                asym = np.array([mD * (q0 + e * (1 - q0)) - q0 for e in EPS])
                eps_sim = None
                for i in range(len(EPS) - 1):
                    if asym[i] <= 0 <= asym[i + 1]:
                        t = -asym[i] / (asym[i + 1] - asym[i]) if asym[i + 1] != asym[i] else 0
                        eps_sim = float(EPS[i] + t * (EPS[i + 1] - EPS[i])); break
                if eps_sim is None:
                    eps_sim = 0.0 if asym[0] > 0 else float("inf")
                rows[f"{kind}|Q0={q0}|D={D}"] = dict(
                    m_D=mD, eps_star_closed=float(eps_cf), eps_star_sim=eps_sim,
                    rel_err=(abs(eps_cf - eps_sim) / eps_cf if eps_cf > 0 else 0.0))
    return rows


# ---------- H3: correlated attempts (Beta-Binomial overdispersion) instead of a hard ceiling ----------
def betabinom_passk(s, kappa, kgrid):
    """pass@k under attempts with per-problem success theta ~ Beta(mean=s, concentration kappa):
    1 - E[(1-theta)^k] = 1 - B(a, b+k)/B(a,b),  a=s*kappa, b=(1-s)*kappa. kappa->inf = independent."""
    s = np.clip(s, 1e-6, 1 - 1e-6)
    a = s * kappa; b = (1 - s) * kappa
    out = np.empty((len(s), len(kgrid)))
    for j, k in enumerate(kgrid):
        out[:, j] = 1.0 - np.exp(betaln(a, b + k) - betaln(a, b))
    return out.mean(0)


def _cross(gap, kgrid):
    for j in range(1, len(kgrid)):
        if gap[j] < -1e-3:
            return int(kgrid[j])
    return -1


def h3():
    """Is the base-catches-up crossover a quirk of the hard ceiling? Two sub-tests on a reachable set.
    (a) pure overdispersion (Beta-Binomial, concentration kappa, no dead zone): correlation alone.
    (b) zero-inflation pi: a fraction pi of problems are in an RL 'dead zone' (never solved -- genuine
        mode collapse) while the rest follow Beta-Binomial. Isolates the atom of unreachable outputs."""
    kgrid = np.unique(np.round(np.logspace(0, 6, 48)).astype(int))
    rng = np.random.default_rng(7)
    preach = difficulty("beta", N, rng)                                  # treat all as reachable here
    base = np.array([np.mean(1 - (1 - preach) ** k) for k in kgrid])     # independent base -> 1 each
    s = sharpen(preach)
    out = {"overdispersion": {}, "zero_inflation": {}}
    # (a) pure overdispersion, no dead zone
    for kap in [4.0, 16.0, 64.0, 1e6]:                                   # 1e6 ~ independent
        rl = betabinom_passk(s, kap, kgrid)
        out["overdispersion"][f"kappa={kap:g}"] = dict(
            kgrid=kgrid.tolist(), base=base.tolist(), rl=rl.tolist(),
            pass1_gap=float(rl[0] - base[0]), cross_k=_cross(rl - base, kgrid))
    # (b) zero-inflation: fraction pi never solved by RL (atom at coverage 0), rest Beta-Binomial kappa=32
    a = s * 32.0; b = (1 - s) * 32.0
    bb_cov = np.array([1.0 - np.exp(betaln(a, b + k) - betaln(a, b)) for k in kgrid]).T  # (N,k)->per prob
    bb_mean = bb_cov.mean(0)
    for pi in [0.0, 0.1, 0.3]:
        rl = (1 - pi) * bb_mean                                          # dead-zone problems contribute 0
        out["zero_inflation"][f"pi={pi}"] = dict(
            kgrid=kgrid.tolist(), base=base.tolist(), rl=rl.tolist(),
            pass1_gap=float(rl[0] - base[0]), cross_k=_cross(rl - base, kgrid))
    return out


def main():
    t0 = time.time()
    res = {"meta": dict(N=N, Q0=Q0, BETA=BETA, A=A, B=B),
           "H1_finite_sample": h1(), "H2_difficulty_Q0": h2(), "H3_correlation": h3()}
    res["runtime_s"] = time.time() - t0
    (OUT / "PASSK_HARDEN.json").write_text(json.dumps(res))
    # quick report
    print("H1 finite-sample (eps=0, sharpening): crossover observable only when budget n >= k*")
    for k, c in res["H1_finite_sample"].items():
        print(f"  {k:<14} pass1 {c['pass1_gap']:+.3f}  pass@n {c['passn_gap']:+.3f}  "
              f"crossover@k={c['cross_within_budget']}")
    print("H2 closed-form eps*(D,Q0) vs simulation (max rel err):")
    maxerr = max(r["rel_err"] for r in res["H2_difficulty_Q0"].values() if np.isfinite(r["rel_err"]))
    print(f"  max relative error across {len(res['H2_difficulty_Q0'])} cells = {maxerr:.2e}")
    print("H3a pure overdispersion (no dead zone): base-overtakes@k")
    for k, c in res["H3_correlation"]["overdispersion"].items():
        print(f"  {k:<12} pass1 {c['pass1_gap']:+.3f}  base-overtakes@k={c['cross_k']}")
    print("H3b zero-inflation (dead-zone atom pi): base-overtakes@k")
    for k, c in res["H3_correlation"]["zero_inflation"].items():
        print(f"  {k:<12} pass1 {c['pass1_gap']:+.3f}  base-overtakes@k={c['cross_k']}")
    print(f"done in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
