# MRS retry and STIR shadow results

Run [50643698471](https://github.com/insightitsGit/cpullm/actions/runs/50643698471),
commit 2bfccf398b30a49dc191c04b94d9eb1a65f95b1b, job 156269404623 passed.
Exact 512 MB raw baseline reproduced. Only resource-limited sentences retried
at 1536 MB with 30 s timeout; source and question originals unchanged.

| Metric | Baseline | Exact-text retry |
| --- | ---: | ---: |
| Entire questions | 23/24 | 23/24 |
| Entire scenarios | 20/24 | 21/24 |
| Entire source passages | 14/22 | 20/22 |
| Sentences (A + B) | 100/113 | 107/113 |
| Resource-limited sentences remaining | 9 | 2 |
| No-reading sentences remaining | 4 | 4 |
| Proof admissions | 0 | 0 |

7/9 memory failures recovered, 6 in B and 1 scenario. The spelling dictionary
generated three alternatives for percel, including parcel; none parsed. No
normalization promoted. The remaining six failures are two long resource-limited
sentences (dev-4 scenario, dev-86 question), two malformed A scenario sentences
(dev-119, dev-216), and two B fragments/grammar failures (dev-28, dev-33).
Memory sensitivity is not a production performance recommendation. No online
latency measured, no new production dependency.

New typed candidate runner projects alternatives with existing foundation root
and query dictionary observations, provenance and constraints. The existing
18-node registry is used for candidate routing. Exact synthetic B fact and
A goal compiled using the original semantic_atoms grammar; existing deductive
node proved the goal with the fact, did not prove it without the fact, and
kept promotion blocked. This is a node-interface control, not a proof from MRS.

Independent semantic accuracy not adjudicated, executable raw goals 0, proof
admissions 0. First-reading audit and refined projector blocker counts in
SUN_MRS_FIRST_READING_AUDIT_2026-12-20.md. Further work: source list context using
existing section hydration, discourse/grammar candidate normalization (no
unconfirmed rewrite), open-word sense/role grounding based on scoped KB usage,
and independently reviewed semantic annotations before any execution adapter.
The 24 raw questions are not demonstrated answered correctly.

The baseline regression job 156269404435 passed. Native paired replay
156269404658 was still running when this record was prepared; the preceding
native replay 156243980867 passed all 24 original response contracts with zero
independent raw verified goals. No original runtime code changed.
