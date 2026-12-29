# Formal-premise kernel audit — 2026-12-29

## Finding

Main and SUN do not have separate deductive inference engines at the final proof stage.

- Main's `condition_binding.bind_conditions` builds scoped ground rules and calls `evaluate_bound_groups`.
- SUN's `logical_binding.bind_compiled` compiles richer language and also calls the same `evaluate_bound_groups`.
- `evaluate_bound_groups` invokes the registered `deductive` node for both the requested goal and its negation, then independently replays the proof.
- The reasoning registry resolves `deductive` to `cpu_llm.reasoning.deductive.DeductiveNode`.

Therefore, a formal-premise-only contest between Main and SUN would largely compare the same inference kernel against itself. It is still useful as a parity and regression control, but it is not a meaningful standalone differentiator between the two systems.

## Architectural implication

The measured SUN advantage should be attributed to the front end and proof-admission path: compiling richer source language, preserving roles and modality, binding variables and conditions, and admitting a verified proof candidate into the shared proof machinery.

Do not describe SUN as having a wholly separate or inherently stronger deductive core. The first paired benchmark supports the narrower claim that SUN's current compiler path admits and solves more of the evaluated cases than Main's current path.

## Follow-up control

A formal-premise parity test should pass identical pre-validated facts, Horn rules, and goals to the shared deductive node and assert stable proof output. It should be reported as a shared-kernel control, not as a Main-versus-SUN win/loss score.
