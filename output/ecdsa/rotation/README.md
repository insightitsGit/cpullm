# Bounded reasoning-rotation controller — ECDSA run (v2: + path_check + LLM fallback)

`tools/research/rotation.py` composes the engine's existing capabilities into a fallback/rotation loop
and adds an LLM contributor as the **last resort**:

1. **meta-classifier** plans the order;
2. **18-node reason panel** (`app.reason_about`, logic / uncertainty / structural, incl. deductive & abductive);
3. **path_check** — grounded forward-reachability in the KB relation graph (reuses `frontier.build_graph`);
4. **math node** (`ask(compute=True)`) and **derive node** (`derive`);
5. **llm_assist** — an LLM contributor that only fires when every deterministic node walls. It **reframes**
   the stuck sub-problem into a deterministically-checkable form; the reframing is then **re-verified** by
   re-running the deterministic plan. The LLM never produces the final verdict (contributor, not authority;
   deterministic controls are not overridden by model responses).

Rotation is **hard-bounded**: `max_steps=8` deterministic attempts and `max_llm_assists=1` LLM round
(fallback-of-the-fallback depth 1 — no unbounded recursion). **Every step is logged** to
`rotation-trace.json`. Advisory only: nothing is promoted or indexed; every verdict is UNVERIFIED_HYPOTHESIS.

## The run (7 sub-problems, KB = ecdsamath, 124 facts)

| problem | rotation | settled by | result |
|---|---|---|---|
| `2²⁵⁶ − 2³² − 977` | — | **math** | computed → secp256k1 prime ✅ |
| `Show (a+r·d) − (b+r·d) = a − b` | — | **derive** | derived → supported ✅ |
| `Show r·d = s·k − h` | — | **derive** | refuted → **against** ✅ |
| `nonce reuse → private key recovery` | panel wall → | **path_check** | supported: `nonce reuse → solvable linear system → private key recovery` ✅ |
| `deterministic nonces → private key recovery` (FALSE) | panel wall → | **path_check** | **against**: not reachable — correctly rejected ✅ |
| `the hidden number problem → private key recovery` | panel wall → | **path_check** | supported ✅ |
| `What single measure most improves ECDSA nonce safety?` | panel+math+derive wall → **LLM reframe** → | **llm→path_check** | supported: `deterministic nonces → ECDSA security` (LLM-assisted) ✅ |

## What this adds over v1

- **path_check closes the v1 gap.** In v1 the 18-node panel returned an identical, non-discriminative
  reading for true and false claims, so every claim ended UNSETTLED. path_check settles them from grounded
  KB mechanism paths — and, crucially, **rejects the false claim** (`deterministic nonces → recovery`)
  because no forward attack path exists from that subject. (The panel is kept first and still walls on
  conflict; path_check is the deterministic fallback.)
- **LLM as a safe last resort.** On the under-specified question, the three deterministic nodes all wall;
  the LLM contributor reframes it into the checkable claim *deterministic nonces → ECDSA security*, and
  **path_check verifies** that. The verdict is credited to `llm→path_check`, flagged `assisted_by_llm`, and
  the LLM's own text is never the decider. On the reframed defensive claim the panel even read low
  (consensus ≈ 0.27), showing it does discriminate a defensive relation — but path_check is what settles it.

## Safety properties (by construction)

- Bounded: `max_steps` + `max_llm_assists`; LLM recursion depth 1.
- LLM is advisory: only `reframe`/`counter_evidence`/`decompose` actions produce a new problem, which must
  pass a deterministic node to count; otherwise the result stays UNSETTLED.
- Provenance preserved: path_check returns the grounded chain; the assist request carries no credentials.
- No promotion: every verdict is UNVERIFIED_HYPOTHESIS, `index_write=False`.

## Honest ceiling
It settles *sub-problems* or refuses honestly, now with a stronger deterministic layer and a re-verified LLM
fallback. It still does **not** get closer to solving the ECDLP.
