# SUN shared semantic contract (shadow v0.1)

## Objective

Connect the existing dependency graph, query dictionary, foundation relations, stored
source graph, logical compiler, PrismResonance hops and PrismWisdom with one versioned,
request-local data contract. Preserve original engine and verifier authority. This is
the first executable integration of the STIR observations, not a replacement parser.

## Flow and authority

1. Ingestion retains the existing graph, lexical observations, vector/PrismResonance
   registration and scoped source hashes. With `CPU_LLM_STIR_CONTRACT=1`, dependency
   frames additionally retain parser-observed predicate attachment and POS. Old graphs
   without attachment metadata remain non-authoritative; re-ingest to acquire it.
2. Group A separates exact question frames (candidate goals), scenario frames (user
   assumptions), explicit possessive reference spans, action/particle dictionary
   senses and foundation root candidates. A single main predicate generates bounded
   context-bearing retrieval alternatives; an embedded event is not the main goal.
3. Group B contains only retrieved authorized, current-hash source graph frames, with
   source identity and spans. Source-backed observations are not automatically true
   premises: polarity, qualification, role attachment and scope still need replay.
   Audit existing qualified records against the dependency attachment and exact
   subject; for example, reject a false event “You pay a reduces rate of VAT”.
   This filters contract candidates; legacy qualified extraction is not modified.
4. The existing logical compiler consumes the contract and records observed goals,
   references and scenario frame counts beside its independently compiled goal and
   assumptions. It never asserts a candidate predicate, sense or referent as an atom.
   The original proof gate, registered reasoning nodes and independent source replay
   remain the only execution authority.
5. On insufficient evidence, verified obligations first, then up to two contract
   goal alternatives feed the existing bounded semantic hop cycle, guard, scoped
   retrieval, PrismResonance and dynamic nodes. Rebind the contract after new source
   chunks. Existing proof or conflict results are protected; no unlimited hopping.
6. The SUN candidate boundary checks spans, scope, hashes, deterministic contract
   digest and recomputed retrieval targets. PrismWisdom uses validated unresolved
   search targets for research suggestions, never for unsupported conclusions.
   No index writes, answer promotion or changes to the original response gate.

## Data contract

`sun-semantic-contract-v1`: question/scenario digests, foundation/root releases,
Group A question/scenario frames, matrix goal(s), references and candidate action
senses; Group B current authorized chunk IDs/hashes and exact frames plus qualified
attachment audit; registry IDs, blockers, metrics, retrieval targets, deterministic
SHA-256 digest. Every observation has non-admission; whole contract has
`promotion=blocked`, `index_write=false`. Limits: 24 frames per text, 40 source
chunks, 192 B frames, 3 search candidates (2 enter the hop queue). No new network
or parser invocation by the contract itself. Default flag off.

## VAT example and outstanding gates

“Can my mother claim back the VAT paid on the mobility vehicle?” identifies the
matrix action claim + back, VAT as object, paid as subordinate event, mobility
vehicle as context, and the explicit reference my mother. Existing dictionary
candidates request recovery / request refund can drive separate scoped searches.
The scenario mention does not establish a legal role or a refund entitlement.
A reduced rate does not entail refund eligibility. Where source proof is missing,
the correct status is unresolved. The contract does not establish which meaning
is correct or normalize arbitrary pronouns into proof identities.

Remaining: role-safe executable compilation of novel phrasal/modal queries,
identity/type binding with witnessed scenario relationships, source quantifier and
exception scope, robust Group B relation extraction beyond the attachment audit,
complete evidence retrieval and independently verified conditional chains. Existing
MRS feasibility/STIR parser receipts are research-only and are not introduced into
runtime in this change. Do not treat better retrieval or agreement among nodes as
proof. Expand the lexicon only via scoped, provenance-preserving ingestion;
dictionary senses remain alternatives until reviewed/replayed.

## Acceptance

Unit tests exercise matrix vs embedded event, source attachment, deterministic
digest, wrong scope/stale source, tampered search target and verified legacy rule
replay with/without contract. Native paired CI enables the contract, emits
SUN_CONTRACT_CASE per candidate and archives complete traces, runs the paired 24
cases and checks original response contracts remain unchanged. Legacy controlled
replays disable the flag. Measure retrieval coverage, source audit statuses,
compiler blockers, hop rebindings, wisdom tasks, wall time and preservation before
any proposal for admission. No new proof guarantee is claimed by this version.
