# The Novelty Gate

**Purpose.** A hard gate — not a soft check — that decides whether a lead is *new to the literature* before we
spend effort on it and before anything goes public. Added after an all-16-article audit found **15 of 16 leads
already published** (see `output/open_problems/NOVELTY_CHECK.md`). The method finds *true* things (a win); the gate
is how we tell *true* from *true-and-new*.

---

## The core insight: "hot" is a NEGATIVE novelty signal

We sourced topics from hot web debates (grokking, superposition, model collapse, RL reasoning, …) and then the engine
"resolved" them — but the resolutions matched published papers almost every time. Why the web discussion didn't cite
the solution:

1. **The debate and the solution live in different places.** The popular discussion (blogs, threads, news) frames a
   topic as open; the resolving paper sits in the specialized literature and simply hasn't propagated into that
   discussion yet.
2. **"Contested" usually means *several* answers exist, not zero** — multiple recent papers disagree (that is *why*
   it is debated). The engine lands on one of them.
3. **The engine reads the literature (arXiv abstracts), so it is almost built to re-derive the published answer** —
   the answer's components are already in its corpus.

**Therefore:** topic salience correlates with saturation. The more discussed a question is, the more likely it is
already resolved somewhere you haven't read. Novelty lives in **quiet cross-literature joins** (two separate
literatures, one shared mechanism), not in hot single-topic debates. The NFAT5 lead — the one genuine gap we found —
is exactly that shape.

---

## When the gate fires (TWO points, both mandatory)

- **Gate A — before prototyping** (right after a lead is generated/deepened; replaces the old soft "Step 5"). Kills
  saturated leads before any simulation or write-up effort. *Most leads should die here.*
- **Gate B — before posting** (before any PDF/artifact/LinkedIn post or preprint). Final confirmation of the label
  the work will carry in public. Nothing goes out claiming novelty it does not have.

## How to run the gate (two layers)

1. **Programmatic pre-screen** (cheap, repeatable):
   ```
   python tools/research/open_problems/novelty_gate.py "<one-line claim>" --terms "<key,terms>" --out verdict.json
   ```
   Queries arXiv + Crossref for the closest existing titles.
2. **Authoritative web search** (the real check): a broad agent web search on the *same specific claim* — not the
   topic, the claim. Look for a paper that makes the same mechanistic point, in any field.

The two layers together are the gate. The pre-screen catches the obvious; the web search is decisive.

## Red-flag questions (any "yes" → treat as near-certain prior art)
- Did this topic come from a **hot/trending web debate**? (salience ⇒ saturation)
- Is it a **single famous phenomenon** rather than a cross-literature join?
- Is the claim a **clean minimal-model result** in a crowded ML subfield (<~24 months old and heavily worked)?

## Verdict (assign one; record in `verdict.json` and the ledger)
- **NOVEL+TESTABLE** — no paper makes this specific claim **and** it is cheaply falsifiable → proceed to prototype.
- **CONVERGENT ✓** — a paper already makes this claim. Engine-validity win, **not** publishable as new. Do **not**
  post it as a discovery; may be kept as a replication/validation artifact if clearly labelled.
- **KNOWN/WEAK** — restates a well-known fact or non-mechanistic co-variation. Drop.
- **TENSION** — a live, unresolved debate in the cited papers. Not a single-experiment lead; needs resolution first.

## Decision rule
- **Gate A:** only **NOVEL+TESTABLE** proceeds to prototype. CONVERGENT/KNOWN/TENSION stop (CONVERGENT is logged as a
  win, not a failure).
- **Gate B:** publishing as a *discovery* requires **NOVEL+TESTABLE** confirmed against a fresh search at post time
  (the literature moves). Anything else is posted, if at all, only with an explicit "replication / already-known"
  label — never as new.

## Worked example
`output/open_problems/NOVELTY_CHECK.md` — all 16 leads with their matched article (15 CONVERGENT, NFAT5 the one
NOVEL candidate). That audit is the template for what a gate pass/fail looks like.
