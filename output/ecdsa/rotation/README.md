# Bounded reasoning-rotation controller — ECDSA run

`tools/research/rotation.py` composes the engine's existing capabilities into a fallback/rotation loop:
the **meta-classifier** plans the order, then the **math node**, **derive node**, and the **18-node
reason panel** (logic / uncertainty / structural, incl. deductive & abductive) are tried in turn.
When one hits a **wall** (cannot settle), the controller **rotates** to the next. Rotation is
**hard-bounded** (`max_steps=8`, one optional reframe retry) so there is no unbounded recursion, and
**every step is logged** (`rotation-trace.json`). Advisory only: nothing is promoted or indexed.

## What the run showed (6 sub-problems, KB = ecdsamath, 124 facts)

| problem | settled by | result |
|---|---|---|
| `2²⁵⁶ − 2³² − 977` (field prime) | **math node** | computed → secp256k1 prime ✅ |
| `Show (a+r·d) − (b+r·d) = a − b` (reuse crux) | **derive node** | derived → supported ✅ |
| `Show r·d = s·k − h` (conditional) | **derive node** | refuted → **against** ✅ (a definite negative) |
| `nonce reuse → private key recovery` | — | panel conflict → rotate → **UNSETTLED** |
| `deterministic nonces → private key recovery` (FALSE) | — | panel conflict → rotate → **UNSETTLED** |
| `the hidden number problem → private key recovery` | — | panel conflict → rotate → **UNSETTLED** |

The math and derive nodes settle their sub-problems cleanly, and the rotation works: arithmetic → math,
identity → derive, with the panel as the fallback for relational claims.

## What we learned (the point of the logging)

The 18-node panel returned an **identical** reading for all three relational claims — the same list of
supporting nodes and the same consensus (~0.88, flagged `conflict` because it is "weak on
counterfactual"). That includes the **false** claim *deterministic nonces → private key recovery*
(deterministic nonces are a defense, RFC 6979).

So, with a single synthetic premise, the panel judges the **form** of "X enables Y" under each reasoning
mode, not the **domain truth** of the specific X and Y. It cannot by itself distinguish a true attack
claim from a false defense claim.

The controller handled this correctly: `conflict` is treated as a wall, so it **rotated instead of
settling, and refused to promote the false claim**. Deny-by-default held — exactly the safe behaviour.

### Lever for next time
To make the panel *discriminate* (so counterfactual / nonmonotonic nodes can fire against a false claim),
feed it claim-scoped **opposing** evidence from the KB — i.e. retrieve context rows tied to the specific
terms, or supply premises that include counter-evidence — rather than one affirming sentence. That is an
engine-level change to how `reason_about` is grounded and should be proposed, not made silently.

## Honest ceiling
This settles *sub-problems* with whichever node can, or refuses honestly. It does **not** get closer to
solving the ECDLP — composing bounded tools never lowers that problem's complexity class.
