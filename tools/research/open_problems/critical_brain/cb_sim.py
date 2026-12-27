#!/usr/bin/env python3
"""Discovery #14: do power-law avalanches prove criticality? A controlled test with non-critical CONTROLS.

Touboul & Destexhe: power-law exponents alone can't establish criticality (stochastic surrogates show them too),
and the stronger scaling relation gamma=(alpha-1)/(tau-1) was applied WITHOUT non-critical controls. We supply
the missing control: run the full battery (size/duration exponents + mean-size-vs-duration scaling relation +
avalanche-shape collapse) on three generators:
    A. critical branching process (mean offspring m=1)      -- genuine criticality
    B. subcritical branching process (m<1)                  -- non-critical dynamical control
    C. stochastic mimic (independent power laws, random shapes) -- non-critical power-law surrogate
and ask whether the battery DISCRIMINATES them.
"""
import os, json
import numpy as np

OUT = "/home/user/cpullm/output/open_problems/critical_brain"


# ---------------------------------------------------------------- generators
def branching_avalanches(m, n_av, rng, cap_T=5000, cap_S=200000):
    """Galton-Watson branching: active count n_{t+1} ~ Poisson(m * n_t). Returns sizes, durations, profiles."""
    S, T, profiles = [], [], []
    for _ in range(n_av):
        prof = [1]; n = 1
        while n > 0 and len(prof) < cap_T and sum(prof) < cap_S:
            n = rng.poisson(m * n)
            if n > 0:
                prof.append(int(n))
        s = int(sum(prof)); t = len(prof)
        S.append(s); T.append(t); profiles.append(np.array(prof, float))
    return np.array(S), np.array(T), profiles


def discrete_powerlaw(exp, n, xmin, xmax, rng):
    """Sample integers in [xmin, xmax] ~ x^-exp."""
    xs = np.arange(xmin, xmax + 1)
    p = xs.astype(float) ** (-exp); p /= p.sum()
    return rng.choice(xs, size=n, p=p)


def stochastic_mimic(n_av, rng, tau=1.5, alpha=2.0):
    """Independent-surrogate control: S and T drawn from INDEPENDENT power laws, random temporal profiles.
    Produces power-law marginals with NO dynamical size-duration coupling (Touboul-Destexhe style)."""
    T = discrete_powerlaw(alpha, n_av, 1, 2000, rng)
    S = discrete_powerlaw(tau, n_av, 1, 50000, rng)
    S = np.maximum(S, T)                      # a size >= its duration
    profiles = []
    for s, t in zip(S, T):
        if t == 1:
            profiles.append(np.array([float(s)])); continue
        cuts = np.sort(rng.integers(0, s, size=t - 1))
        seg = np.diff(np.concatenate([[0], cuts, [s]])).astype(float) + 1.0
        profiles.append(seg)
    return S.astype(float), T.astype(float), profiles


# ---------------------------------------------------------------- metrics
def mle_exponent(x, xmin):
    x = x[x >= xmin]
    if len(x) < 20:
        return np.nan
    return 1.0 + len(x) / np.sum(np.log(x / (xmin - 0.5)))


def size_duration_exponent(S, T, tmin=4, tmax=60):
    """gamma_measured: slope of log<S|T> vs log T over a clean range."""
    Ts, means = [], []
    for t in range(tmin, tmax + 1):
        sel = S[T == t]
        if len(sel) >= 10:
            Ts.append(t); means.append(sel.mean())
    if len(Ts) < 5:
        return np.nan, [], []
    lt, lm = np.log(Ts), np.log(means)
    g = np.polyfit(lt, lm, 1)[0]
    return float(g), Ts, means


def shape_collapse_residual(T, profiles, durations, n_t=20):
    """Collapse average profiles s(t,T) by s/T^(gamma-1) vs t/T; residual = spread across durations.
    We use the scaling s(t,T) ~ T^(gamma-1) F(t/T). Report normalized dispersion of rescaled curves."""
    curves = []
    for D in durations:
        idx = [i for i in range(len(T)) if T[i] == D]
        if len(idx) < 15:
            continue
        # resample each profile to n_t points, average
        grid = np.linspace(0, 1, n_t)
        acc = np.zeros(n_t)
        for i in idx:
            p = profiles[i]
            xp = np.linspace(0, 1, len(p))
            acc += np.interp(grid, xp, p)
        acc /= len(idx)
        curves.append((D, acc))
    if len(curves) < 2:
        return np.nan
    # scale each mean profile to unit area (shape only) and measure cross-duration dispersion
    normed = []
    for D, c in curves:
        a = c / (c.sum() + 1e-9)
        normed.append(a)
    normed = np.array(normed)
    mean_shape = normed.mean(0)
    resid = np.mean([(np.abs(n - mean_shape).sum()) for n in normed])  # L1 dispersion of shapes
    return float(resid)


def analyze(name, S, T, profiles):
    tau = mle_exponent(S, xmin=3)
    alpha = mle_exponent(T, xmin=3)
    gamma_meas, Ts, means = size_duration_exponent(S, T)
    gamma_pred = (alpha - 1) / (tau - 1) if (tau > 1 and np.isfinite(tau) and np.isfinite(alpha)) else np.nan
    dgamma = abs(gamma_meas - gamma_pred) / gamma_pred if (gamma_pred and np.isfinite(gamma_pred)) else np.nan
    durs = [d for d in [8, 12, 16, 24, 32] if (T == d).sum() >= 15]
    resid = shape_collapse_residual(T, profiles, durs)
    return dict(name=name, n_av=len(S), tau=tau, alpha=alpha,
                gamma_measured=gamma_meas, gamma_predicted=gamma_pred, dgamma=dgamma,
                shape_residual=resid, median_S=float(np.median(S)), max_S=float(np.max(S)))


def main():
    rng = np.random.default_rng(0)
    N = 200000
    res = {}
    print("generating A: critical branching (m=1.0) ...")
    Sa, Ta, Pa = branching_avalanches(1.0, N, rng)
    print("generating B: subcritical branching (m=0.90) ...")
    Sb, Tb, Pb = branching_avalanches(0.90, N, rng)
    print("generating C: stochastic mimic (independent power laws) ...")
    Sc, Tc, Pc = stochastic_mimic(N, rng)

    out = dict(conditions=[analyze("A_critical", Sa, Ta, Pa),
                           analyze("B_subcritical", Sb, Tb, Pb),
                           analyze("C_stochastic_mimic", Sc, Tc, Pc)])
    # size/duration distributions (log-binned) for plotting
    def logbin(x, nb=24):
        x = x[x >= 1]
        edges = np.unique(np.round(np.logspace(0, np.log10(x.max()), nb)).astype(int))
        h, e = np.histogram(x, bins=edges, density=True)
        ctr = np.sqrt(e[:-1] * e[1:])
        m = h > 0
        return ctr[m].tolist(), h[m].tolist()
    out["dists"] = {}
    for nm, S, T in [("A_critical", Sa, Ta), ("B_subcritical", Sb, Tb), ("C_stochastic_mimic", Sc, Tc)]:
        sx, sy = logbin(S); tx, ty = logbin(T)
        out["dists"][nm] = dict(size_x=sx, size_y=sy, dur_x=tx, dur_y=ty)
    # mean S vs T curves
    out["sd_curves"] = {}
    for nm, S, T in [("A_critical", Sa, Ta), ("B_subcritical", Sb, Tb), ("C_stochastic_mimic", Sc, Tc)]:
        g, Ts, means = size_duration_exponent(S, T)
        out["sd_curves"][nm] = dict(T=list(map(float, Ts)), meanS=list(map(float, means)))
    # average shapes for a few durations (for the collapse panel)
    out["shapes"] = {}
    for nm, T, P in [("A_critical", Ta, Pa), ("B_subcritical", Tb, Pb), ("C_stochastic_mimic", Tc, Pc)]:
        sh = {}
        for D in [8, 16, 24, 32]:
            idx = [i for i in range(len(T)) if T[i] == D]
            if len(idx) < 15:
                continue
            grid = np.linspace(0, 1, 20); acc = np.zeros(20)
            for i in idx:
                p = P[i]; acc += np.interp(grid, np.linspace(0, 1, len(p)), p)
            acc /= len(idx)
            sh[str(D)] = acc.tolist()
        out["shapes"][nm] = sh

    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "CB.json"), "w"), indent=2, default=float)

    print("\n%-20s %6s %6s %8s %8s %7s %8s" % ("condition", "tau", "alpha", "g_meas", "g_pred", "dgamma", "shapeRes"))
    for c in out["conditions"]:
        print("%-20s %6.2f %6.2f %8.2f %8.2f %7.2f %8.3f" %
              (c["name"], c["tau"], c["alpha"], c["gamma_measured"], c["gamma_predicted"],
               c["dgamma"], c["shape_residual"]))
    print("wrote", os.path.join(OUT, "CB.json"))


if __name__ == "__main__":
    main()
