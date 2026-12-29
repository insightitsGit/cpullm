# Method bug: the pipeline has no valid SOURCE of open problems

**Found by the user (2026-12-29).** After the novelty gate returned KNOWN/CONVERGENT across ~9 hot-AI
topics, 3 AI interaction-pairs, the plasticity×grokking discriminator, a biomedical cross-join
(NFAT5), and a quiet AI field (reservoir computing), the user observed that it is *illogical* for AI
to have "no unresolved problem" — so the fault must be in our system, "maybe there is no true source
to tell us what is unresolved." This is correct.

## Diagnosis
- **Web search finds what EXISTS; it is blind to what is ABSENT.** It is the right tool for the
  *novelty-check* step ("is this hypothesis already published?") and the wrong tool for the
  *problem-finding* step ("what is genuinely unsolved?"). You cannot search for the paper nobody wrote.
- So sourcing problems from hot topics / search only ever surfaces things that exist → already-answered
  (hot = saturated) or re-derivations. Hence the gate keeps saying KNOWN. The field is not solved; our
  INPUT to problem-finding is invalid.
- The component designed to do problem-finding — the **cpu-llm engine Frontier / CrossDomain node**
  over an ingested corpus — is **down in this container** (needs PostgreSQL + pgvector, not
  provisioned). We substituted web search, which cannot do that job.

## The tell
The only lead to pass Gate A (the Tsetlin label-noise factorial) surfaced because a paper **explicitly
said "remains future work"** — an author-certified open problem. Every convergent dud came from
reverse-engineering hot topics. Author-stated unsolved-ness is the right source signal.

## Fix: harvest STATED open problems instead of guessing them
Flip the pipeline: *harvest problems authors explicitly declare unsolved → verify still open → solve*.
True sources of "what is unresolved":
1. "future work" / "we leave to future work" / "remains open" sentences in papers.
2. "Open problems in ___" surveys/position papers; workshop open-problem tracks.
3. Unsolved benchmark tasks (large leaderboard headroom); challenge/prize problems.
4. The engine's Frontier node over a real ingested corpus (the designed source), if revived.

### Action items
- [ ] Build an **open-problem harvester** that mines explicit future-work/open-problem statements and
  emits pre-validated candidate leads; make it the REQUIRED source for the problem-finding step in
  DISCOVERY-PROTOCOL.md.
- [ ] (Optional, heavier) Stand up cpu-llm (Postgres+pgvector+encoder) so Frontier can run here.
- [ ] Keep the Tsetlin lead (already a correctly-harvested open problem) as the live prototype.
