# Recovering ECDSA private keys from a few leaked nonce bits — on a single CPU core

*A reproducible, self-verifying implementation of the Minerva / LadderLeak attack class, driven by a
reasoning engine that proposes its own attacks and refuses to call any of them "successful" until the
recovered key passes `d·G == Q`.*

**By Amin Parva** · December 2026

Branch `claude/cpullm-master-implementation-xlk0se`. Companion to
[`ecdsa-attack-methods-and-findings.md`](ecdsa-attack-methods-and-findings.md) and
[`ecdsa-reasoning-stack-spec.md`](ecdsa-reasoning-stack-spec.md).

---

## Read this first — what this is, and what it is **not**

- **This does NOT break Bitcoin, secp256k1, or the elliptic-curve discrete-log problem (ECDLP).**
- Every private key we recover on the real curve is recovered **only because the signer leaked information
  about its nonces** — a biased RNG, or a side channel that exposes a few bits. This is the exact class of
  real-world bugs behind **Minerva (2019)**, **LadderLeak (2020)**, and **TPM-FAIL (2020)**.
- A signature produced correctly — a fresh, uniform nonce, or RFC 6979 deterministic nonces — leaks nothing,
  and **every method here fails against it.** We verified that with a no-bias negative control.
- So the honest one-liner is: *we reproduce, on one CPU core, how a leaky signer loses its key — and we prove
  each recovery against the public key.* That is a statement about **broken implementations**, not about the
  security of the curve.

If you came for "crack Bitcoin," this isn't that, and nothing that honestly could be is. What follows is the
real, more useful story.

---

## Honesty & reproducibility statement

We would rather underclaim than overclaim. Concretely:

- **Every number in this article is a verified receipt, not a projection.** A recovery counts only when the
  recovered scalar satisfies `d·G == Q` against the public key. Anything we could not verify is written as a
  **negative result**, with the stage trail and wall-clock, not quietly dropped. The 3-bit and 2-bit rows
  below are exactly such honest misses.
- **All instances here are synthetic:** we generate a key, sign with deliberately biased nonces, and attack
  those signatures. We are measuring *how a leaky signer loses its key*, on hardware we control — not scanning
  the Bitcoin blockchain, and not attacking anyone's funds.
- **Single CPU core, bounded budgets.** No GPU, no cluster. Receipts live in `output/ecdsa/graph/`; the exact
  commands are in §6. Lattice reduction is randomized and timing varies by machine, so your wall-clock will
  differ — but the verification (`d·G == Q`) is deterministic and will reproduce.
- **No step "broke" cryptography.** Every real-curve recovery is conditional on a signer/implementation
  defect. secp256k1's discrete log is untouched.

---

## What CPU-LLM does — and does not — contribute here

Let's be blunt, because the distinction is the whole point of this write-up:

- **The cryptography here does not need CPU-LLM.** The HNP lattice, the recentering trick, the BKZ sweep,
  the blind-bound detection — these are standard, published techniques. Anyone with `fpylll` and the
  know-how can reproduce every recovery in this article *without* our engine. We are not claiming otherwise.
- **Knowing *which* attack to run is not the hard part either.** That biased nonces are attacked via the
  Hidden Number Problem is textbook. An engine "discovering" that from a curated knowledge base is a
  demonstration of grounded reasoning — not a cryptanalytic edge, and we don't dress it up as one.

So what is CPU-LLM actually for? **Discipline.** CPU-LLM is an evidence-gated research engine, not a
generative model, and in this project its job was to keep the process honest in the exact ways a confident
chatbot does not:

- It proposes attacks only as **cited, graph-connected hypotheses** — never free-associated — and grades
  them with a conflict-free gated logic.
- It **refuses to label anything "verified"** until a deterministic check (`d·G == Q`) passes; otherwise a
  claim stays an explicit `UNVERIFIED_HYPOTHESIS`.
- It **records the misses.** 3, 2 and 1 leaked bits did not recover, and the engine logged them as honest
  negatives instead of letting them quietly vanish.

That contrast is the value, not the lattice: ask a plain generative LLM "can you break ECDSA?" and it will
happily produce confident, wrong answers. This engine proposes, tests, and certifies **only** what survives
a check — and says "not verified" the rest of the time. ECDSA is simply a domain where that discipline is
easy to *audit*, because every claim has a one-line proof. The same propose-test-certify discipline is what
you would want where claims are far harder to check and a hallucinated "yes" would cost you.

---

## 1. The problem, in one picture

An ECDSA signature is `(r, s)` with `r = (k·G).x mod n` and `s = k⁻¹(h + r·d) mod n`, where `d` is the
secret key and `k` is a per-signature secret **nonce**. The nonce is the whole ballgame:

- If you ever learn `k` for one signature, `d = (s·k − h)·r⁻¹ mod n` falls out instantly.
- If a signer **reuses** `k`, two signatures give you `k`, then `d`. (This is the classic PS3 / Android-wallet
  break.)
- If a signer's nonces are merely **biased** — say the top few bits are always zero, or a cache/timing side
  channel leaks a few bits — then *no single signature gives you `k`*, but **many of them together pin down
  `d`** through a lattice. That is the Hidden Number Problem (HNP), and it is what this article is about.

The engineering question we chased: **how few leaked bits per nonce can we tolerate and still recover the key
on an ordinary CPU core?**

---

## 2. Every step we took

This is the actual chronology, including the dead ends — because the dead ends are where the real lessons
are.

### Step 1 — A reasoning engine that proposes attacks, grounded and conflict-free
We did not hand-wire the attacks. We built a knowledge base of ECDSA facts, turned it into a graph, and had
an 18-node reasoning panel judge the claim *"X → private-key recovery."* The panel used to return a
perpetual **"conflict"** and decide nothing, so we:
- **grounded** it in the real multi-hop chain to the goal (with cited premises and *opposing* evidence), and
- replaced the flat vote with a **gated dynamic logic**: GATE (deductive/evidential/abductive, AND) →
  DEFEAT (argumentation/nonmonotonic veto) → SUPPORT (weighted) → CONTEXT. It is **conflict-free by
  construction** and now discriminates true chains from false ones.

A **close-guess engine** then does reverse-BFS from the goal to generate *graph-connected* hypotheses (never
unrelated noise), grades each with the gated logic, and dispatches the testable ones to a verifier. 36
guesses → 17 **verified** (reuse + HNP under their KB labels). Crucially: nothing is ever promoted to "fact"
on reasoning alone — a guess becomes `VERIFIED` **only** when a deterministic check returns `d·G == Q`.

### Step 2 — The verifiers (exact, self-contained)
- **Nonce reuse:** one linear solve.
- **HNP / biased nonce:** the Boneh–Venkatesan lattice (below).
- **Differential fault analysis (DFA):** a correct + a fault-injected signature; solve, or search a bounded
  fault and verify each candidate.
- **Toy-curve attacks** (to show the reasoning finds them, and that secp256k1 resists them): **Pollard's
  rho**, **Pohlig–Hellman**, **invalid-curve/small-subgroup**. All three recover keys on toy curves and are
  **blocked on secp256k1** (256-bit prime order; point validation).

### Step 3 — The HNP lattice
For signatures with nonce `kᵢ`, `kᵢ = (uᵢ + tᵢ·d) mod n` with `tᵢ = sᵢ⁻¹rᵢ`, `uᵢ = sᵢ⁻¹hᵢ`. If the nonces
are biased small (top `ℓ` bits zero), the vector of nonces is an unusually short vector of a lattice, and
lattice reduction (LLL, then BKZ) finds it. Read a nonce off the reduced basis, solve for `d`, check
`d·G == Q`. We implemented exact-integer secp256k1 arithmetic and both a pure-Python exact-rational LLL and
an **fpylll** LLL/BKZ reducer. Generous leaks recovered immediately.

### Step 4 — "Consume the leaks, loop to get more"
We made the attack self-feeding (`hnp_bootstrap.py`), bounded by a signature cap and a wall-clock budget:
1. **Consume leaks until it cracks:** reduce on the signatures collected so far; if `d` doesn't drop out,
   pull in more and retry — stopping the instant `d·G == Q` verifies. This reports the *minimum* leaks the
   instance needed.
2. **Consume `d` to get more secret:** one recovered key reconstructs the **full 256-bit nonce** of every
   signature (`k = s⁻¹(h + r·d)`, checked by `(k·G).x ≡ r`). A few leaked bits per signature become the key
   *plus* every complete nonce — dozens of times more secret than ever leaked (we measured **22×** at 12-bit,
   **32.7×** at 8-bit).

### Step 5 — The honest wall at 1–2 bits
We then pushed straight for 1–2 leaked bits (the genuinely hard regime). **It did not recover within a
single-core budget**, and we recorded that as a negative result rather than dress it up:

| leak | sigs | dim | LLL alone | then BKZ-20 | outcome |
|---|---|---|---|---|---|
| 2 bit | 160 | 162 | 570 s | 736 s | not recovered (stronger BKZ skipped at deadline) |
| 1 bit | 330 | 332 | 1098 s | 1494 s | not recovered |

The lesson in the stage trail: the balanced lattice needs `n²`-scaled (512-bit) entries, so **plain LLL alone
eats the whole budget** at these dimensions, leaving no room for the strong BKZ the low-bit regime needs.

### Step 6 — The fix that mattered: recentering (≈ 1 free bit)
Raw time was not the lever — a **better lattice** was. Since `0 ≤ kᵢ < B`, we recenter: write
`kᵢ = B/2 + kᵢ'` with `|kᵢ'| ≤ B/2`, fold the shift into `uᵢ`, and halve the bound coordinate. The target
vector gets **~2× shorter**, worth roughly **one extra leaked bit at zero compute cost**. This single change
moved the verified floor from 8 bits to 6 — and then lower.

### Step 7 — The discipline, end to end: blind detection
This last piece is not a new attack — it is the propose-test-certify discipline (above) running start to
finish, with no human telling the engine the answer. We built a **blind detector** (`hnp_detect.py`):

1. **CPU-LLM selects the attack.** The engine reads its ingested ECDSA knowledge base and has the 18-node
   panel + gated dynamic logic grade candidate claims. It **grounds** `biased nonces → private key recovery`
   (cited path *biased nonces → hidden number problem → private key recovery*, verdict `contested`) and
   **rejects** the decoy defense `Deterministic nonces → recovery` (RFC 6979; verdict `against`, defeated by
   opposing evidence). The lattice runs **only** for the attack the engine grounds — the choice comes from
   evidence, not from us hard-wiring it.
2. **The detector is blind.** Each signer leaks an *undisclosed* number of top nonce bits; the probe sees
   only the public key and the signatures. It sweeps a **fixed** ladder of candidate leak sizes; the largest
   candidate that recovers a key passing `d·G == Q` is the measurement. A guess *tighter* than the truth
   makes the real nonces violate the bound, so it cannot verify.

Two blind signers, same fixed detector, each confirmed against the public key:

| signer's secret leak | detector measured | how it landed |
|---|---|---|
| 6 bits | **6** ✓ | rung ≤6 verified (≈203 s) |
| 4 bits | **4** ✓ | rungs ≤6 and ≤5 correctly **failed**, rung ≤4 verified (≈659 s) |

**2/2 correct, and not rigged:** on the 4-bit signer the over-tight 6- and 5-bit assumptions *failed* — the
real nonces violate those bounds — and only the correct 4-bit assumption verified. The detector was never
told the answer. The lattice did the measuring (as it would in any hands); CPU-LLM's contribution was the
wrapper that proposed the attack from cited evidence and **refused to report any leak it could not prove**
against the public key. That is the whole claim — not that the engine cracked anything, but that it would
not *say* it had without a check. (This step needs the CPU-LLM engine running; the lattice steps above
do not.)

---

## 3. Results — the verified floor (single CPU core, recentered)

Every row below was checked against the public key (`d·G == Q`). Receipts in `output/ecdsa/graph/`.

| leaked bits / nonce | signatures | reduction that cracked it | wall time | verified |
|---|---|---|---|---|
| 12 bit (bootstrap) | 32 | fpylll LLL | seconds | ✓ |
| 8 bit | 50 | LLL + BKZ-10 | ≈31 s | ✓ |
| 6 bit | 50 | LLL + BKZ-20 | 107 s | ✓ |
| 5 bit | 66 | LLL + BKZ-20 | 165 s | ✓ |
| 4 bit | 85 | LLL + BKZ-25 | 283 s | ✓ |
| 3 bit | 110 | LLL + BKZ-40 | stopped ~4.3 h | ✗ — honest miss |
| 2 bit | 140 | — | not reached | ✗ — not attempted |

**The verified floor on this single core is 4 leaked bits.** The striking pattern above it: once the lattice
is well-tuned, the expensive part is the **initial LLL**, and then a *single* BKZ tour at a modest block
(20–25) cracks it in **seconds**. The dimension (and LLL cost) climbs as the leak shrinks, which is why the
budgets grow.

**The 3-bit case is an honest miss, and worth being precise about.** At dim 112 its BKZ-40 tour did not
return: it ran ~4.3 hours — about **5.5× past its 2800 s budget** — and we stopped it. Our deadline is
checked only *between* reduction stages, so a single long BKZ call cannot be preempted mid-flight; that is a
limitation of our harness, not evidence that 3 bits is unreachable. The 2-bit case was queued behind it and
never started. We mark both ✗ rather than leave them open or imply they're coming. Separately, the earlier
direct 1-/2-bit attempt (`hnp_1_2_bits.py`) also did not recover in budget — consistent with the next section.

**Bootstrap amplification** (`hnp-bootstrap.json`): 12-bit → 22.0×, 8-bit → 32.7× (leaked bits in vs. key +
all full nonces out).

---

## 4. How low can a single core go — and where it genuinely stops

- **4 bits is squarely "serious practical attack" territory** and matches the real side-channel breaks — and
  it is where our verified floor sits.
- **3 bits did not land on one core in our budget.** The recentering that bought us the 8→4 drop is a lattice
  improvement, not a speedup, and at dim 112 the single BKZ-40 tour outran a 2800 s wall by 5.5× without
  returning. We neither claim it nor rule it out: a machine with more cores, a preemptible sieve, or simply a
  longer leash could plausibly reach it. We just didn't, so we don't say we did.
- **Below ~2 bits, the lattice is the wrong tool.** The research records at **1 bit and under** use
  **Bleichenbacher's FFT attack** (how LadderLeak reached <1 bit) — a large-memory, many-signature Fourier
  computation, not a lattice reduction — or lattice **sieving (G6K)** across many cores/GPUs. Neither is a
  "wait longer" away on one CPU core; they are different machines and, for Bleichenbacher, a different
  algorithm we have *not* built (a scaled-down demo is the honest next step, offered, not assumed).

So the ceiling of *this* result is set by algorithm and hardware, not by willpower, and we say so.

---

## 5. Why this is the opposite of scary for Bitcoin

Every mechanism here has a **standard, deployed mitigation**, and the KB encodes each one as a defense edge
(which is why every verified attack reads `contested` in the reasoning logic — "successful" and "resolved"
are two sides of the same finding):

| attack | precondition (the bug) | mitigation |
|---|---|---|
| nonce reuse | same nonce twice | unique nonce; **RFC 6979 deterministic nonces** |
| HNP / biased nonce | a few nonce bits leaked/biased | unbiased RNG + constant-time scalar mult; RFC 6979 |
| DFA | a fault-injected signature | verify before release; redundant/checked computation |
| Pollard rho | small group order | 256-bit curve (secp256k1 ✓) |
| Pohlig–Hellman | smooth order | prime-order curve (secp256k1 ✓) |
| invalid-curve | unvalidated input point | validate every point is on the curve |

Bitcoin Core and every serious wallet already do the right thing (RFC 6979). This work is a **test and
teaching instrument** for finding the implementations that *don't* — and for proving, end to end, exactly how
much a small leak costs.

---

## 6. Reproduce it yourself

```bash
cd tools/research/ecdsa
python hnp_lattice.py        # generous-leak HNP (self-contained, no deps)
python hnp_bootstrap.py      # consume-leaks loop + full-nonce recovery
python hnp_floor.py          # recentered feasibility sweep, 6 -> 2 bits
python dfa.py                # differential fault analysis
python run_weak_attacks.py   # Pollard rho / Pohlig-Hellman / invalid-curve (toy)
python report.py             # consolidate every receipt -> output/ecdsa/REPORT.md
python hnp_detect.py 6 4     # CPU-LLM selects the attack, then blind-measures a 6- and 4-bit leak
                             #   (needs the CPU-LLM engine + its database running)

cd ../../..
python -m pytest tests/test_ecdsa_recovery.py tests/test_dynamic_logic.py -q
```

Every run writes a receipt under `output/ecdsa/graph/`. Every recovery is checked against the public key.
Everything is bounded, logged, advisory, and conditional on a defect. **It does not break the ECDLP.**

---

*Methods and design detail: [`ecdsa-attack-methods-and-findings.md`](ecdsa-attack-methods-and-findings.md).
Reasoning-stack spec: [`ecdsa-reasoning-stack-spec.md`](ecdsa-reasoning-stack-spec.md). Consolidated run
report: [`../output/ecdsa/REPORT.md`](../output/ecdsa/REPORT.md).*
