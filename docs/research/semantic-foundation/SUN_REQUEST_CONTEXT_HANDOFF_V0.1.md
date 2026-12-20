# Explicit context handoff and retrieval observation contract

## Findings and scope

Historical 18/24 was a reviewed-policy replay, not a raw language API score.
The original source layout is independently reconstructed: 17 documents,
187 chunks, archived IDs and archived evidence hashes checked. A fresh raw
API run with that layout retrieved relevant evidence at 98.55% mean
top-10 recall, but returned 24 unlabeled decisions (not 24 incorrect decisions).
The missing original reviewed fixtures and index snapshot remain a failing
readiness gate; never manufacture the reviewed inputs from answer labels.

The generic planner identifies explicit Context / Questions sections but
labels even one question plus background as multi; it then calls the native
engine with the question alone. Its aggregate also deliberately exposes child
results rather than a top-level passage list. An empty parent passage list
therefore does not prove a failed retrieval. Actual multi-task plans and
existing verified answers must remain protected.

## Transport contract (disabled by default)

Set CPU_LLM_CONTEXT_HANDOFF=1 to opt in on the public deterministic normal
ask path. After caller and raw prompt guard checks, existing planner
cardinality, length, formatting and the existing scenario parser decide
eligibility. A bounded explicit polar question with one task and no
presentation gets exactly one call to the existing _ask_single with the
original question and original scenario concatenated, question first.
The tokenizer window is checked where available; too-long, malformed,
multi-task or protected options retain the prior route. Existing legacy
scenario interception retains precedence. No new engine, model, semantic
rules, source or index writes are introduced. Strict, recovery, specialist,
stateful, historical-time and external-fallback paths are excluded.

Group A remains untrusted query context, not Group B proof. Authorization,
PrismGuard, native retrieval, reference-resolution, verification, audit,
and answer formatting stay owned by the original engine. The SUN adapter
still runs only behind existing admission gates after native finalization,
with promotion blocked. A prior genuine clarification or verified answer is
not eligible for shadow promotion. The handoff receipt logs SHA-256 of exact
question, scenario and native query; raw text is not copied to the receipt.

For true compound requests the optional per-task candidate receipt records
authorized passage/related IDs, role, task and content SHA-256 (80 unique
observations maximum). It never copies source text or changes passage,
answer evidence, judgment or reply. Candidate observations are not proof.

## Acceptance and unresolved research

* Flag-off uses the original path. Unit controls cover exact preservation,
  specialist options, malformed/multi/presentation, scope and receipt cap.
* Existing native controls and paired SUN regression remain mandatory.
* Five isolated original-layout benchmark arms: structured native, original
  historical native prompt, legacy scenario, context handoff, and context
  handoff plus SUN shadow. Each re-ingests the same documents, checks exact
  chunk text, measures top/child/related evidence separately and reports
  decisions and handoff/receipt counts. Handoff/SUN primary contract parity
  and no promotion are gates. No label-derived evidence or rule injection.
* More retrieved evidence is not proof of correct natural-language logical
  compilation. Review remaining unbound conditions and missing original
  reviewed artifacts separately; do not claim 18/24 restoration until the
  exact reviewed inputs and parity are verified.
