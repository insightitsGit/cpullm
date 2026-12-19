# SUN root semantic profile v0.1

## Evidence and scope

The completed 66e1e66 native CI run 50479255662 preserved all 24 paired
responses. Runtime gate reasons: 15 protected status, 9 existing compound
result/receipt. Independent controlled provider succeeded. All 24 frozen
independent provider calls returned candidates (436 source-row observations),
but all 24 complete logical goals were unresolved and no candidate proof
replayed. First-goal blockers: 6 modality/aspect, 6 nominal dependents, 3
reference, 3 scope/coordination, 3 uncovered roles, 1 unbound generic object,
1 multiple sentences, 1 unsupported root. The 61 scenario-clause blockers
are dominated by nominal dependents (11), uncovered roles (11), unsupported
root (10), unbound generic/existential (10), scope (7) and reference (5).

This increment builds a reusable representation instead of lowering the
compiler's admission requirements. It is not a new inference engine.

## Design

1. The existing semantic query and source graph parser identifies dependency
   frames. Reuse these frames, the same authorized retrieved chunks and
   same existing stored graph. No extra parser/model/vector query.
2. Versioned root schema pack v0.1 provides modal alternatives, grammatical
   role alternatives, scope candidates and lexical root mappings. All root
   predicate targets resolve through the original immutable FoundationStore.
   The original seed and its release hash remain unchanged.
3. Preserve exact request offsets, source document ID, source hash, role
   and predicate spans. Unresolved referents and possessives remain
   unresolved; grammar roles are not entity identity. Reject missing/stale
   source hashes, conflicting versions of the same ID and unauthorized
   chunks. Bounded query/source frames and candidate matches.
4. Reuse existing foundation concept lookup and directed edges (e.g. impact,
   impulse, momentum, force, motion). Keep them separate from extracted facts
   as hypotheses; a causal schema edge is not a real-world instance fact.
5. Produce role-compatible root relation alignment candidates even for
   different lexical forms, e.g. allow/permit. Distinguish opposite roots
   (permit/prohibit). Shared root and roles are not truth, identity or
   entailment. Scope, modality, polarity and causal direction must be
   independently validated before any future proof handoff.
6. Only the SUN-enabled scenario provider includes this projection in its
   existing shadow receipt. Do not feed it into condition binding, compiler,
   retrieval, reasoning nodes or answer selection yet. The legacy engine,
   stored schema, six vector channels and verification contracts remain
   unchanged. An optional projection failure is reported safely.

## Validation

Six held-out structural unit tests cover root alias alignment, unresolved
modal/reference candidates, foundation reuse for physical causality, exact
span/ACL/stale hash and conflict checks, opposite relation separation and
all root mappings resolving in the existing store. The native frozen replay
now reports case coverage of goal frames, root candidates, modal/reference/
scope proposals, source frames and root alignments, separately from complete
goal compilation and verified answers. The benchmark remains evaluation-only.

Promotion is still blocked. Root profile coverage is *not* accuracy. Next
stage requires independently authored role/sense/condition annotation
examples, compare against this profile, then implement narrow proof-safe
admission with the existing nodes. Section ancestry/list support and new
reviewed causal domain data remain separate workstreams.
