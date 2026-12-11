# Directional spatial reasoning prototype
Separate experimental mechanism; do not modify existing eight inference rules. Interpret left/right as strict ordering of x coordinates, above/below as strict ordering of y coordinates, in one explicitly named coordinate frame. No inference across frames or axes. No metric distance, rotation, object extent or geometric containment assumptions.
Normalize inverse relations to directed strict order. Reuse verified bigger_than goal proofs via deterministic synthetic labels; retain original fact mapping and verify by replay. Contradictions follow existing engine policy; reverse-only is insufficient support, not explicit negation. Reject ambiguous or unsupported inputs. This is a structured adapter, not natural-language extraction or production authorization.
Test inverse directions, transitivity, frame and axis isolation, cycles, deterministic order and proof replay. Later extend to exact rational difference constraints and coordinate transforms only with explicit semantics.
Prior gate: run 48731568889, 120/120 differential verdict matches, archive b08b94f; physical run 48731289446 archive ce9acb5. Synthetic evidence only.

## Metric axis prototype
Each fact states coordinate(subject)-coordinate(object)=delta, exact rational, explicit axis x/y/z, frame and unit. Bidirectional weighted graph propagates potentials from query reference, checks all reachable constraints for inconsistent cycles, returns exact signed displacement and source IDs. No implicit unit conversion, frame transformation, Euclidean distance or absolute coordinates. Replay verifies deterministic receipt, not a separate proof checker. Component-wide conflict policy differs from selected-proof ordering policy. 10000 fact cap; path copies and rational growth need stronger resource bounds. Directional CI run 48731954143 was pending when checked. Metric tests pending.

## Verified regressions
Directional run 48731954143: 36 passed, archive 642422f. Metric run 48732158349: 37 passed, archive bf55a53.
## Cartesian composition
Explicit orthogonal Cartesian frame, common unit, dimension 2 or 3. Compose independent axis receipts; missing axis is insufficient support, never silently zero. Any axis conflict blocks distance. Squared Euclidean distance exact rational; perfect rational square returns exact fraction, otherwise symbolic sqrt. Relative coordinates only, no absolute origin or rotation. Replay verification only; independent arithmetic checker and stronger resource bounds pending. Geometry CI pending.

## Rigid frame transformations
Explicit rational rotation R and translation t map p_target=R p_source+t. Validate orthogonality and determinant +1; reject reflections and scale. Compose R2 R1 and R2 t1+t2; inverse uses transpose and negative transformed translation. Traverse frame graph and check full transform consistency on cycles, not merely one point. Unit isolation; 256 fact cap. Exact rational rotations only, no arbitrary angle approximation, no inferred frame alignment, no independent checker yet. Geometry run 48734250969 pending when checked; transform CI pending.

Geometry run 48734250969: 39 passed, archive ce41eff. Transform run 48734476666: 41 passed, archive accef17.
## Geometric predicates
Exact rational 2D infinite-line parallelism, perpendicularity and intersection via cross/dot products. Coincident and parallel-disjoint distinguished. Closed axis-aligned 2D/3D boxes support containment and intersection (touching counts). Box overlap is not mesh collision. Explicit common frame and unit supplied by caller, no automatic transforms. Reject degenerate lines and inverted bounds. Receipt replay only. This evaluates supplied primitives, not a general unknown-constraint solver. CI pending. Next independent verification, persistent storage, then held-out natural language research.

Predicate run 48738136559: 43 passed, archive a442c7c.
## Independent metric certificates and persistence
Verifier checks source digest, signed path sum and connected-component consistency via repeated constraint relaxation rather than BFS replay. Only entailed metric receipts supported; other verdicts and geometry/transform independent verification remain open. SQLite spatial facts indexed by tenant/frame/axis/unit, revisioned atomic mutations, scope filtering, reopen support. Separate experimental store, not unified production memory or authorization boundary. Query scans selected axis partition, no connected-component SQL traversal or caching. Tests pending. Relaxation worst-case quadratic and rational growth need stronger caps.

## Checkpoint
Run 48738531707 (#53) completed successfully: 45 tests passed, archive b8131af. Independent entailed metric certificate tamper rejection and SQLite persistence/isolation/update tests passed. Freeze experimental spatial extension here; remaining independent checks, resource bounds and unified production integration deferred. Return to original objective using docs/research/long-context-return-plan.md.
