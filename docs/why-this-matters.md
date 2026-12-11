# Why this matters — the value of the ECDSA reasoning & recovery stack

A short, honest case for what we built and who it helps. It is not a "we broke crypto" story — it is a
"we built a self-verifying instrument that finds and proves the bugs that break crypto" story, which is the
version that holds up.

---

## The one-sentence value

We turned a pile of ECDSA facts into an engine that **proposes attacks, tests them, and proves each one
against the public key** — and used it to measure, on a single CPU core, exactly how small a nonce leak has
to be before a private key falls out. Every claim is backed by `d·G == Q`; nothing is asserted on a hunch.

---

## Four things here are genuinely worth something

### 1. A reasoning engine that cannot lie to itself
Most "AI reasoning" over a knowledge base produces confident prose with no way to check it. Ours is built so
that a hypothesis is **only ever `VERIFIED` when a deterministic check passes** (`d·G == Q`, `(k·G).x ≡ r`).
Everything else stays an `UNVERIFIED_HYPOTHESIS`. Concretely it contributes:
- **Gated, conflict-free logic.** The 18-node panel used to return perpetual "conflict" and decide nothing.
  We replaced the flat vote with a fixed gate order (GATE → DEFEAT → SUPPORT → CONTEXT) that discriminates
  true chains from false ones and never deadlocks — and it now ships on the public API
  (`reason_about(combine="dynamic")`), opt-in and backward compatible.
- **Grounding with provenance.** Every verdict carries the real multi-hop chain, its cited premises, and the
  *opposing* evidence — so a judgment can be audited, not just trusted.
- **Close, not random, hypotheses.** The guess engine only proposes graph-connected candidates, then proves
  the testable ones. 36 guesses → 17 verified.

**Value:** this is a reusable pattern for *any* domain where you want a machine to reason toward a claim and
then be forced to prove it — security, compliance, math, diagnostics. The ECDSA work is the proof case.

### 2. A verified, defensive attack toolkit — not a slide deck
Six key-recovery mechanisms, each self-contained, exact-integer, and ending in a curve check: nonce reuse,
HNP/biased-nonce lattice, differential fault analysis, Pollard's rho, Pohlig–Hellman, invalid-curve. Three
work on **real secp256k1 when the signer is defective**; three need weak/toy parameters and are **demonstrably
blocked** on secp256k1. That contrast is itself the lesson: it shows *why* the curve is strong and *exactly*
which implementation mistakes bypass that strength.

**Value:** a ready-made test rig for the people who must not ship these bugs — wallet and HSM/TPM auditors,
exchange engineers, hardware-security teams. Point it at a signer; if a few nonce bits leak, it tells you,
and proves it.

### 3. A real engineering result, honestly bounded
We pushed the HNP lattice from "needs many leaked bits" down to a **verified 4 leaked bits per nonce on one
CPU core** — Minerva/LadderLeak territory — and the win came not from brute compute but from a **better
lattice**: recentering the nonce bound bought ~1 free bit and dropped the floor from 8 → 6 → 5 → 4, each step
cracked by a single modest BKZ tour in seconds after the initial LLL.

And we were equally clear about the ceiling: **3 bits did not land on one core** — its BKZ-40 tour ran ~5.5×
past budget without returning, so we stopped it and logged it as an honest miss — and **1–2 bits did not
recover either**. We recorded all of it as negative results instead of burying them. Below ~2 bits the
lattice is simply the wrong tool — that regime belongs to Bleichenbacher's FFT attack and multi-core sieving,
which we name rather than fake.

**Value:** a credible, reproducible benchmark of the single-core feasibility frontier, with the dead ends
documented. That honesty is what makes the numbers usable by someone else.

### 4. "Consume the leaks, loop to get more" — amplification, quantified
The bootstrap loop consumes leaked signatures until the key verifies (finding the *minimum* needed), then
consumes the key to reconstruct **every full nonce** from the few leaked bits. We measured the blast radius:
a handful of leaked bits per signature yields the key plus all nonces — **22× to 33×** more secret material
than ever leaked.

**Value:** it makes the cost of a "small" leak concrete for a risk conversation. "Six bits per signature"
sounds harmless until you can show it reconstructs the key and every nonce. Now you can show it.

---

## Who benefits, concretely

| audience | what they get |
|---|---|
| wallet / exchange / HSM-TPM security teams | a self-proving test rig that flags leaky-nonce and fault bugs before shipping |
| auditors & pentesters | reproducible, receipt-backed evidence (`d·G == Q`), not an opinion |
| educators & students | a runnable, honest walk from "nonce reuse" to "4-bit lattice recovery," with mitigations |
| researchers | a single-core feasibility baseline + a clean, extensible lattice/HNP implementation |
| the CPU-LLM project | proof that the reasoning stack can carry a hard, checkable domain end to end |

---

## What it is **not** (because the value depends on the honesty)

- It does **not** break Bitcoin, secp256k1, or the ECDLP. It exploits signer/implementation defects.
- It does **not** recover keys from correct RFC 6979 signatures — verified by a no-bias negative control.
- It does **not** claim anything it cannot prove against the public key, and it reports its failures.

That restraint is not a weakness of the result — it is the reason the result is worth anything. A tool that
cries "cracked!" is noise; a tool that says "here is the key, and here is the proof it is the key, and here
is the one bug that let me get it" is something a security team can act on.

---

*Details: [`article-recovering-ecdsa-keys-from-leaky-nonces.md`](article-recovering-ecdsa-keys-from-leaky-nonces.md)
· [`ecdsa-attack-methods-and-findings.md`](ecdsa-attack-methods-and-findings.md)
· [`ecdsa-reasoning-stack-spec.md`](ecdsa-reasoning-stack-spec.md)
· run report: [`../output/ecdsa/REPORT.md`](../output/ecdsa/REPORT.md).*
