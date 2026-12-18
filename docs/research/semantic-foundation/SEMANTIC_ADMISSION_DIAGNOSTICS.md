# Scoped semantic admission audit

Parent: b03638e (semantic logical compiler). Frozen dataset, model, retrieval,
six-channel tensors, trusted-source access and node verification stay fixed.

## Observed failure evidence
* Prior controlled binding: 26/26, 11 verified.
* New native compiler: 11/16 expected outcomes, two verified truths, five
  withheld expected answers; zero incorrect verified conclusions. Active and
  explicit agentive past passive worked. The five misses use an exact
  hold/permit antecedent whose subject/object never reach rule admission.
* Real-parser regression failed explicitly on `I hold the permit.`; stored
  source rule candidates = 0 for the corresponding quantified IF rule.
* Native frozen 24: all 24 entered the compiler, none admitted goals or
  scenario clauses, 61 blocked scenario clauses and one stored rule candidate.
  547 blocked source-clause observations across retrieved scoped graphs (not
  unique sentences). Recall unchanged (57.83%); seven full-evidence cases
  still cannot compile. These are admission and source coverage failures,
  not failures of deduction.
* Inspecting actual source code confirms `entity("the permit")` returns None
  because `permit` is registered as a verb. Other noun/verb collisions
  include support and cause. Real model POS/role trace will verify whether
  this is the complete cause of the controlled failures.

## Narrow change (v1.1)
Permit a reviewed verb spelling as a noun endpoint only after the existing
dependency parser identifies the token as NOUN/PROPN inside a fully
verified nominal role. Legacy string grammar, scope/determiner restrictions,
identity, provenance and proof semantics are not relaxed. No synonym
substitution or new model. Retain per-clause first rejection codes and
aggregate source histograms; count only authorized current source graphs.
Capture both primary and advisory-candidate rejection, since modal
ambiguity is different from a missing argument. Histograms are first gate
only, not complete linguistic diagnoses. Re-ingest for new receipt schema.

## Evaluation
Focused branch runs a lightweight configured-parser trace on representative
nominal/verb role collisions and all 24 original prompts (no retrieval
or answers), then the native compiler and previous ground-regression
cases and the frozen structured replay with per-stage telemetry.
The original/structured previous runs had identical metrics, so rerun
structured only. No new Hotpot/discovery jobs for this narrow fix.
Do not declare root cause fully solved unless real-model tests pass and
new traces confirm removal of the nominal collision. General policy QA
still requires an explicit treatment of unresolved possessives, quantifiers,
argument structure, modal ambiguity and scope; prioritize observed
diagnostic counts rather than speculative functionality.

## First real-parser trace (v1.1)
The existing parser explicitly tagged permit/support/cause NOUN/NN in
direct-object roles; all three corrected open event atoms compiled.
The quantified source rule still failed: `quantifier_binding:premise:subject:noun_phrase_unsupported_dependents`.
Its artificial "semantic bound individual" normalization, not source
meaning, was the second defect. Bind the verified subject of the actual
class phrase to the local variable after parsing; reject ambiguous
same-class object identity. No synthetic subject is sent to the parser.

Frozen parser-only trace (24 unchanged prompts, not proof outcomes):
first goal rejection = 6 unsupported noun-phrase dependents (3 subject,
3 object), 6 unresolved modal/aspect, 3 unresolved reference, 3 scope or
coordination, 3 uncovered dependency roles, 1 unbound generic/existential
object, 1 multiple sentences, 1 unsupported root. Advisory candidate
rejections shift six modal cases to uncovered roles (9 total). All 61
scenario clauses still fail at least one gate. The top scenario first
rejections are noun-phrase dependents (11), uncovered roles (11), unbound
generic/existential arguments (10), and unsupported root (10). First
rejections overlap across the goal/scenario/source stages and are not an
exhaustive semantic audit. Accordingly this fix targets the measured
controlled rule failure, not a claim to resolve arbitrary language.
