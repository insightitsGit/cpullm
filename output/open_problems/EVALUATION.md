# Consumption-layer evaluation across three problems

Same driver (`orchestrate_discovery.py`), same independent oracle (`independent_verify.py`,
**no engine import**). Only the per-domain seed edges and the independent checker differ. This
tests whether the consumption layer we built is domain-general and whether separate verification
actually works.

## Results

| problem | status | leads | generic dropped | top lead | independent check | outcome |
|---|---|---|---|---|---|---|
| ECDSA key recovery | solved (ground truth) | 31 | 5 | `nonce_reuse enables private_key` (+4 typed attacks) | `verify_ecdsa_nonce_reuse` (from-scratch EC, `d·G==Q`) | **verified**, 1 instance |
| Collatz 3n+1 | **open** | 3 | 0 | `positive integer reaches one` | `verify_collatz` (iterate each n→1) | **verified to 200,000** |
| Goldbach (strong) | **open** | 2 | 0 | `even number > 2 is sum of two primes` | `verify_goldbach` (sieve + two-prime) | **verified to 2,000,000** |
| — integrity probe — | false on purpose | — | — | `odd > 5 = sum of two primes` | `verify_false_claim_demo` | **refuted**, counterexample **11** |

## What this shows (honest reading)

**The consumption layer is domain-general.** The identical 6-stage driver ran on three unrelated
domains. The ECDSA-specific anchoring bug was removed: typed seeds now come from the *problem's own*
concepts plus a per-domain seed-edge file, so Collatz/Goldbach got **zero crypto pollution** (pool =
their own 3 and 2 seeds), while ECDSA still surfaced its 36-candidate pool and floated the five
specific, verifiable attacks to the top over 5 dropped generic recombinations.

**Independent verification is real, and separate.** The oracle imports no `cpu_llm` code and
re-derives every check from first principles. It confirmed the three true claims over explicit
bounds **and refuted a deliberately false one** (odd>5 as a sum of two primes fails at 11). A
verifier that can only say "yes" is worthless; this one says "no".

## What this does NOT show (the honest ceiling)

- **No open problem was solved.** "Goldbach verified to 2e6" / "Collatz to 2e5" are *instance*
  checks over a bound, **not** proofs of the conjectures.
- **No novelty here.** On the tiny open-problem corpora the engine's generators produced **0**
  claims; the leads came from the curated domain seed edges (known facts). This round evaluates the
  *pipeline and the verification discipline*, not discovery. Getting candidate novelty would need
  richer corpora + a domain foundation — and even then, the **independent oracle**, never the
  engine, stays the arbiter. That separation is exactly why a future novel lead could be trusted or
  caught.

## Takeaway
The consumption layer + independent-verification protocol works end to end and generalizes: it
surfaces specific/verifiable leads over generic ones, points each at an external checker, and the
external checker can both confirm (to a stated bound) and refute. Reproduce via the three
`orchestrated-run.json` + `*-verification.json` files and `--self-test`.

---

# Thesis verification: math vs a connection-domain (biomedicine)

Claim being tested: *this engine produces real value where a novel **connection** between known facts
is itself the contribution (empirical domains), but not where the deliverable is a **proof** (math).*

**Control (held-out rediscovery).** Built a biomedical KB with magnesium→mechanism (A–B) and
mechanism→migraine (B–C) facts, with the **direct magnesium–migraine link intentionally absent**.
Added a Swanson ABC bridge to the consumption layer (A,C sharing ≥2 intermediates, A–C not direct).

**Result.** The orchestrator ranked **"magnesium may affect migraine via 4 shared mechanisms"
#1** (cscore 4.8). The independent oracle (`verify_biomed_abc`, no engine import, re-read the KB
itself) returned `verified_structure`, `novel_vs_kb: true` (absent from KB = rediscovery, not
retrieval), 4 grounded intermediates, and **external_validation = CONFIRMED** (Swanson 1988 LBD;
later RCTs; magnesium is established migraine prophylaxis, AAN/AHS Level B).

**Reading.** In this connection-domain the engine produced a novel, grounded link that was
independently confirmed in the real world — the thing it structurally cannot do in math (where the
deliverable is a proof, not a connection). This confirms the user's observation that results are
stronger in non-math domains, and explains *why*: recombination + external validation is the right
shape for empirical discovery, wrong shape for theorem-proving.

**Boundary (honesty).** magnesium→migraine is used here as a *historical control* (already
established medicine), not a new claim. A **forward** ABC hypothesis gets `external_validation =
UNVALIDATED: requires preclinical/clinical validation. Not medical advice.` The engine generates
the hypothesis; the independent oracle confirms structure + novelty but never clinical truth —
that still needs the lab. Nothing here is medical advice.
