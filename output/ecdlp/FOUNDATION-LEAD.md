# ECDLP foundation lead — what the semantic foundation surfaces

**Status: research seed. Nothing here breaks secp256k1, and nothing is promoted to fact.**
Every claim below carries `claim_status = UNVERIFIED_HYPOTHESIS` and `promotion = blocked`.

## What feeding the crypto data in actually changed

The bundled semantic foundation shipped a film/physics pilot seed with **zero** crypto
concepts, so on elliptic-curve terms the typed layer abstained. We fed in a cryptography
block (`build_crypto_foundation.py`): 18 concepts, 5 predicates, 14 typed edges, 5 draft
rules — the real ECDLP attack taxonomy.

Three things now work that did not before:

1. **Disambiguation (the junk-lead fix).** Every crypto term resolves to a typed concept
   (`ECDLP → ecdlp`, `index calculus → index_calculus`, …). The four hub tokens that
   produced the old junk leads — `protocols`, `security`, `curves`, `count` — now resolve
   to **nothing**. The typed layer abstains instead of colliding. That is the Tier-2
   hub-collision fix, applied to crypto.

2. **The foothold is now typed structure the engine can walk.** `neighbors(ecdlp)` and
   `neighbors(index_calculus)` return the attack graph with conditions attached
   (see `foundation-probe.json`).

3. **The positive foothold chain grounds with citations** (`foundation-probe-grounded.json`),
   after ingesting a small curated frontier-source corpus. `coverage = 1.0`, one
   `source_stated` quote each — still `UNVERIFIED_HYPOTHESIS`, promotion blocked:

   | typed claim | grounded? | cite |
   |---|---|---|
   | index calculus **requires** point decomposition | ✅ 1.0 | Semaev 2004 / Gaudry 2009 |
   | point decomposition **requires** Gröbner basis | ✅ 1.0 | Gaudry 2009 |
   | summation polynomial **requires** Gröbner basis | ✅ 1.0 | Semaev 2004 |
   | index calculus **applies to** extension field | ✅ 1.0 | Gaudry 2009 / Diem 2011 |
   | Pollard rho **solves** ECDLP | ✅ 1.0 | Pollard 1978 |
   | anomalous curve **solves** ECDLP | ✅ 1.0 | Smart 1999 |
   | MOV attack **requires** embedding degree | ✅ 1.0 | MOV 1993 |
   | ECDLP **resists** index calculus (prime field) | ⛔ 0.0 (abstains) | — |

   The last row is the honesty check: the engine will **not** assert the negated/hedged
   resistance claim, because no non-hedged source states it and the predicate is not
   templated. It abstains rather than invent. That boundary is the point.

## The lead (a point to push on, not a break)

The grounded chain lays the barrier bare:

```
ECDLP  --(index calculus)-->  point decomposition  --requires-->  Gröbner basis
         applies to: extension field  (subexponential there; NOT over a prime field)
```

- EC index calculus is the only classical family with sub-√n behaviour, and only over
  **extension** fields F_{q^n}, n>1 (Gaudry, Diem). secp256k1 is a **prime** field, so the
  method does not bite — this is *why* it is safe, stated as typed structure.
- The single cost that decides feasibility is the **Gröbner-basis degree of regularity of
  the Semaev summation system** (`rule ecdlp.point_decomposition_cost`). Everything upstream
  (relation collection, linear algebra) is downstream of that one wall.

**So the concrete research lever is:** reduce the Gröbner cost of *point decomposition over a
prime field* — new variable orderings / symmetry reductions of the Semaev system, or a
decomposition that sidesteps the symmetric-function blow-up. That is exactly where the
published frontier is stuck. The foundation did not invent this; it **surfaced and grounded
it as the load-bearing node**, and refused to overclaim around it. That is the honest
"different perspective" the engine can give: a typed, cited map that points at the one wall
worth attacking, with every speculative edge held at UNVERIFIED.

## Reproduce

```bash
export PGPORT=5433 VECTORPRISM_PG_DSN=postgresql://vectorprism:vectorprism@localhost:5433/vectorprism
python tools/research/ecdlp/build_crypto_foundation.py          # feed crypto into the foundation
CPU_LLM_FOUNDATION_MODE=both  python tools/research/ecdlp/ingest.py \
    output/ecdlp/frontier-sources.json output/ecdlp/state-frontier ecdlpfrontier
CPU_LLM_FOUNDATION_MODE=query python tools/research/ecdlp/foundation_probe.py \
    output/ecdlp/state-frontier output/ecdlp/foundation-probe-grounded.json ecdlpfrontier
```
