"""Discovery #3 (stage G) — the repeatability threshold for collateral-sensitivity cycling.

Grounded tension (frontier_collateral_sensitivity_scan_cs2): collateral sensitivity (CS)
"affects cycling protocols" (#20,#23,#25,#27,#28) but "the increase in CS ... may be offset
by adaptive solutions" (#17,#18,#10). Web check: CS is real but its *repeatability* across
lineages is the crux (Nichol 2019), and cycling can help independently of CS with a modest
effect (Roemhild 2022). The literature states this qualitatively.

LLM-sharpened, falsifiable, simulable question:
  How reliable must CS be (probability p per resistant lineage) for CS-informed cycling to
  suppress the bacterial population better than random (fixed) cycling or monotherapy -- and
  how much does escape evolution (generalist resistance) raise that threshold p*?

Minimal stochastic evolutionary model (4 genotypes):
  S  : sensitive to both drugs A and B
  Ra : resistant to A; under drug B it is sensitive, and -- if CS is "realized" for this run
       (prob p) -- COLLATERALLY sensitive (killed extra hard)
  Rb : resistant to B; symmetric CS to A
  Rab: generalist, resistant to BOTH (the "adaptive solution" / escape), no CS
Per generation: logistic growth (carrying capacity K), resistance cost c per resistance,
drug killing of sensitive genotypes (+ CS extra kill when realized), mutation
S->Ra/Rb (rate mu_res) and Ra/Rb->Rab (rate mu_esc), then Poisson demographic noise
(enables stochastic extinction = cure).

Protocols (choose drug d each generation):
  mono   : always A
  fixed  : alternate A,B every TAU generations (CS-agnostic cycling)
  cs     : every TAU gens, switch to the drug the dominant single-resistant type is CS to
           (Ra dominant -> use B; Rb dominant -> use A)

Outcome = P(cure) (population hits 0 by horizon) and mean final load, over SEEDS runs.
Phase grid over p (CS repeatability) x mu_esc (escape). Writes CS.json incrementally.
"""
from __future__ import annotations
import json, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "output" / "open_problems" / "amr_collateral_sensitivity"
OUT.mkdir(parents=True, exist_ok=True)

K = 5_000_000         # carrying capacity
N0 = 1_000_000        # initial sensitive load
STAND = 10            # standing resistant variation (Ra, Rb each) at t=0
R0 = 1.0             # max per-gen log-growth
COST = 0.15          # growth cost per resistance allele
KILL = 2.5           # log-kill of a drug-sensitive genotype under that drug
CS_EXTRA = 1.5       # additional log-kill when collateral sensitivity is realized
MU_RES = 1e-5        # S -> Ra/Rb per gen
TAU = 15             # cycling period (generations)
T = 400              # horizon (generations)
SEEDS = 400

PS = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]          # CS repeatability
MU_ESC = [1e-7, 1e-6, 1e-5, 1e-4]            # escape (Rab) mutation rate

# genotype indices
S, RA, RB, RAB = 0, 1, 2, 3
NRES = np.array([0, 1, 1, 2])                 # resistance alleles (cost multiplier)


def killed(g, drug, csA, csB):
    """log-kill applied to genotype g under `drug` ('A' or 'B')."""
    if g == RAB:
        return 0.0
    if drug == "A":
        if g == RA:
            return 0.0                        # resistant to A
        k = KILL                              # S or Rb are sensitive to A
        if g == RB and csB:
            k += CS_EXTRA                     # Rb collaterally sensitive to A
        return k
    else:  # drug B
        if g == RB:
            return 0.0
        k = KILL
        if g == RA and csA:
            k += CS_EXTRA
        return k


def run(protocol, p, mu_esc, seed):
    rng = np.random.default_rng(seed)
    csA = rng.random() < p                    # is CS (Ra under B) realized this lineage?
    csB = rng.random() < p                    # is CS (Rb under A) realized this lineage?
    n = np.array([N0, STAND, STAND, 0], dtype=float)   # standing resistant variation
    drug = "A"
    for t in range(T):
        if t % TAU == 0:
            if protocol == "mono":
                drug = "A"
            elif protocol == "random":
                drug = "A" if rng.random() < 0.5 else "B"
            elif protocol == "cs":
                # exploit the dominant single-resistant type's collateral sensitivity
                if n[RA] >= n[RB] and n[RA] > n[S] * 0.01:
                    drug = "B"
                elif n[RB] > n[RA] and n[RB] > n[S] * 0.01:
                    drug = "A"
                else:
                    drug = "A"
        N = n.sum()
        if N < 1:
            n[:] = 0
            break
        dens = max(0.0, 1.0 - N / K)
        nxt = np.zeros(4)
        for g in range(4):
            if n[g] <= 0:
                continue
            lam = R0 * dens - COST * NRES[g] - killed(g, drug, csA, csB)
            nxt[g] = n[g] * np.exp(lam)
        # mutations
        res_out = nxt[S] * MU_RES
        nxt[RA] += res_out; nxt[RB] += res_out; nxt[S] -= 2 * res_out
        escA = nxt[RA] * mu_esc; escB = nxt[RB] * mu_esc
        nxt[RAB] += escA + escB; nxt[RA] -= escA; nxt[RB] -= escB
        # demographic noise / extinction
        nxt = np.clip(nxt, 0, None)
        n = rng.poisson(np.minimum(nxt, 1e9)).astype(float)
    return dict(cured=bool(n.sum() < 1), final=float(n.sum()),
                rab=float(n[RAB]), csA=bool(csA), csB=bool(csB))


def main():
    t0 = time.time()
    meta = dict(K=K, N0=N0, R0=R0, cost=COST, kill=KILL, cs_extra=CS_EXTRA,
                mu_res=MU_RES, tau=TAU, T=T, seeds=SEEDS, ps=PS, mu_esc=MU_ESC,
                protocols=["mono","random","cs"])
    results = []
    outp = OUT / "CS.json"
    total = len(PS) * len(MU_ESC)
    done = 0
    for p in PS:
        for mu in MU_ESC:
            cell = {}
            for proto in ("mono", "random", "cs"):
                runs = [run(proto, p, mu, 1000 + s) for s in range(SEEDS)]
                cell[proto] = dict(
                    cure_rate=float(np.mean([r["cured"] for r in runs])),
                    mean_final=float(np.mean([r["final"] for r in runs])),
                    median_final=float(np.median([r["final"] for r in runs])),
                    cured_seeds=[int(r["cured"]) for r in runs],
                )
            results.append(dict(p=p, mu_esc=mu, **cell))
            done += 1
            json.dump(dict(meta=meta, results=results), open(outp, "w"), indent=1)
            adv = cell["cs"]["cure_rate"] - max(cell["mono"]["cure_rate"], cell["random"]["cure_rate"])
            print(f"[{done}/{total}] p={p} mu_esc={mu:.0e}  cure: mono={cell['mono']['cure_rate']:.2f} "
                  f"random={cell['random']['cure_rate']:.2f} cs={cell['cs']['cure_rate']:.2f}  "
                  f"CS-adv={adv:+.2f} ({time.time()-t0:.0f}s)", flush=True)
    print(f"DONE {total} cells in {time.time()-t0:.0f}s -> {outp}", flush=True)


if __name__ == "__main__":
    main()
