# ECDLP extraction fix — Tier 2 and Tier 2.5 (hub disambiguation)

Follows `output/ecdlp/discovery-parsed/NOTE.md` (Tier 1: turn on the dependency parser). These two tiers edit
`src/cpu_llm/frontier.py` to attack the second half of the bottleneck — polysemous hub collisions — where the
composer chains two edges that share a surface token that means different things ("protocols" in cryptography vs
networking). All changes are env-reversible with `FRONTIER_HUB_GUARD=0`.

## Tier 2 (discovery-tier2/) — exact-match hub guard

A chain or convergent/divergent join on an *identical* bare polysemous key (`protocols`, `security`, `curves`,
`count`, ...) is rejected as `polysemous_hub` unless the two edges share a source document or >=2 shared content
words. Result vs Tier 1: 179 collisions rejected, the crypto/IoT "data streams" stitch left the top, and genuine
on-topic edges rose (abelian-group structure -> key exchange; Pollard rho -> collisions).

## Tier 2.5 (discovery-tier25/, this folder) — toxic edges + head-match + stronger context

1. Drop unusable edges at graph-build time: a non-quantity object (`interest`, `attention`, ... from
   "X is of interest" mis-extractions) or the off-topic `block creators` entity.
2. The hub guard now fires on the *head noun* (`term_head`), so near-matches are caught too
   (`protocols` ~ `isogeny based cryptographic protocols`), not only exact strings.
3. The context test ignores generic shared words (hub terms, `_GENERIC_HEAD`), so an incidental co-occurrence
   (two sentences both saying "security"/"depends") no longer counts as the same referent.

Result: hypotheses 129 -> 44; hub rejects 579. The four classical topics (ECDLP, Weil, index calculus, Pollard
rho) now return 3-4 clean, on-topic hypotheses each, with the egregious collisions gone.

## Honest ceiling (unchanged conclusion)

Still zero promotions, every bridge `NO_GAP`, nothing testable that matters. Survivors are correct-but-known
relations (abelian groups <-> key exchange; Pollard rho <-> collisions) or dense intra-quantum recombinations.
Cleaning the junk also removed the only chains that were carrying the real isolated edges (Pohlig-Hellman, nonce
reuse, Toffoli -> P-256): the engine emits only 2-edge compositions, so a true edge with no coherent partner in
the KB yields no hypothesis at all. Tiers 1-2.5 are a real extraction-quality win; they are not a path to new
ECDLP cryptanalysis.
