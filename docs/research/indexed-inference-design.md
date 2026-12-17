# Indexed deterministic inference design

## Objective
Remove redundant rule matching without weakening proof replay, scope, contradiction detection or fail-closed behavior. Actual scaling run 48723209573: graph selection retained 20/10000 documents but inference exhausted its budget. Diagnostic instrumentation is pending.

## Architecture
Keep exhaustive closure as reference. First introduce experimental indexed incremental closure with identical source facts, rule registry, round ordering, depth limits and canonical proof selection. Index positive predicates by subject and object. Enumerate only pairs that can satisfy existing rule joins; unary rules remain unchanged. Deduplicate previously evaluated pairs only when doing so preserves canonical proof choice. Count actual rule applications, retain state and depth caps, and report operation semantics explicitly.

Second introduce goal-directed search for transitive relations, using directed reachability and balanced proof construction. Do not return early merely because a target is found: check negative and reverse conclusions and selected proof premises against the authorized evidence. If completeness cannot be established, abstain or fall back to indexed closure. Mixed rules require separate completeness analysis.

## Contracts
No production default changes until differential tests pass. Preserve source hashes, proof DAG, independent verifier, deterministic ordering, authorization, snapshot isolation and resource-cap precedence. A subset receipt is not a full snapshot completeness claim. Strategy-specific receipts must be replayable; do not silently change existing receipt semantics.

## Evaluation
Compare exhaustive, indexed and later goal-directed methods on identical facts. Record actual operations, states, proof depth, verdict, verification, time and memory. Test missing links, contradictions, reverse paths, mixed rules, shuffled inputs and resource caps. Distinguish changed budget accounting from logical equivalence. Synthetic tests do not establish real-world retrieval superiority.
