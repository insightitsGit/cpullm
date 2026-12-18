# ECDSA hypothesis run — honest triage (upgraded engine + ECDSA foundation)

Source: `foundation-run.json` (hypothesize over 4 topics + screened Frontier),
`CPU_LLM_FOUNDATION_MODE=query`, namespace `ecdsafacts`. All claims
`UNVERIFIED_HYPOTHESIS`, promotion blocked.

## What improved vs the pre-foundation baseline
- **Typing is clean.** Claims now compose the *correct typed concepts* — biased nonce, partial
  nonce leakage, HNP, nonce reuse, deterministic nonce, lattice reduction — instead of hub-token
  mush. The engine consistently routes biased/partial-leak/side-channel/cache-timing/LadderLeak
  **through the hidden number problem**, which is the correct unifying view.
- **The defense relation appears**: "Deterministic nonces may reduce … through nonce reuse"
  (RFC 6979 removing the reuse/bias flaw) — the `deterministic_nonce resists biased_nonce` edge
  showing up in generation.

## Honest verdict: no novel hypothesis
Every ranked claim is a **recombination of known ECDSA facts**:
- "invalid-curve + fault jointly drive key recovery", "biased + partial-leak jointly drive HNP",
  "weak RNG increases nonce reuse", "Shor settles key recovery & post-quantum" — all textbook.
- **novelty ≈ 0.5–0.7 is lexical** (phrasing absent from corpus), *not* conceptual novelty.
- **cites = 0** on every hypothesize claim: ungrounded (the `ecdsafacts` KB was not ingested with
  the foundation, so no typed source statements back them). Frontier-screen items show cites=2 but
  return `answer_status = shortage`.
- The `"Could the relation X connect A to B?"` entries are open questions, not hypotheses.

The engine essentially **re-derived our own already-verified attacks** (nonce reuse linear solve,
HNP lattice). That is a useful *sanity check* — the typed map is correct — but it is not discovery.

## What this tells us (the real lead for Object A)
Novelty will **not** come from recombining the known-attack KB. Two honest options to actually
push on:
1. **Ground, don't just type** — re-ingest a focused ECDSA source corpus *with* the foundation so
   claims carry citations and Frontier stops returning `shortage`; then the screened shortlist is
   at least *defensible*, even if still known.
2. **Point generation at the open sub-problem**, not the solved attacks — e.g. the measured
   recentering bit-gain, or the 3-bit floor we did NOT close — where a "less-trodden but testable"
   angle could exist and we can verify it with the HNP harness.

Nothing here is promoted; the discipline (typed + labelled + screened + promotion-blocked) held.
