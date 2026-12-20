# SUN: external semantic parser feasibility (offline only)

Status: approved isolated experiment, not a production dependency or proof admission.
Reference: native benchmark at e8db3f15fce9a22376a237ab763fb1680d1bff99, CI run 50613335181. All 24 normal response contracts unchanged; independent raw goal compilation and verified reasoning both 0/24. The historical reviewed-rule reference was 18/24, not a comparable raw-input result.

## Hypothesis

A grammar-driven, CPU-only parser can expose predicate arguments, quantification,
negation, modality and unresolved scope more reliably than the current hand-written
goal compiler. ERG 2025 and ACE 0.9.34 produce Minimal Recursion Semantics (MRS);
PyDelphin decodes those structures. MRS is underspecified linguistic meaning,
not executable logic, not source verification, and not a guaranteed correct parse.

## Experiment

- Standalone script `output/ai-discovery/policy-revisions/probe-sun-mrs.py` and
  independent Actions job. No CPU-LLM imports, databases, GPU, LLM or runtime path.
- Use the existing frozen manifest, article's ordered 24 IDs and corpus blob
  checks. Parse every question and scenario separately as Group A, without
  labels or B evidence. No scenario assumption is established as a fact.
- Use the 22 case-associated annotated evidence passages for six historical misses
  as Group B **only for offline parsing coverage**. Confirm source membership
  in each case's original document and record source URL, content index and hash.
  Exact normalized passage match preferred; substring explicitly marked. Do not
  treat corpus evidence annotations as an admission or measure of retrieval.
- spaCy blank English sentencizer, no statistical model; preserve original field
  and sentence character spans; only normalize whitespace before passing to ACE.
  B offsets are relative to the existing cleaned passage, not original HTML.
  Do not silently drop non-whitespace input. Sentence splitting and Unicode
  alignment require review; per-sentence parsing cannot establish discourse identity.
- Limit parser to three returned readings, 512 MB chart and unpack limits each,
  20s per sentence, fresh process per sentence. These are exploratory limits,
  not a production SLA; process initialization is included in elapsed time.
  The parser does not resolve anaphora across sentences or select a unique scope.
- Ten small synthetic controls (modal/negation scope, conditional direction,
  directional argument reversal, unless, parser smoke). Preserve full MRS
  and all decoded readings; no benchmark-specific semantic lookup.
- Report separate question and scenario complete-field coverage (all nonempty
  sentences decoded); complete paired A cases; matched B passages and complete
  B fields; sentence-level parsed/no_parse/timeout/process_error/decode_error/
  unexpected_output counts, reading counts, structural well-formedness, elapsed
  time, hashes and versions. Missing source is a failed cohort validation.
  Structural well-formedness and top-three reading coverage are not semantic accuracy.
- Save raw ACE stdout/stderr, EP predicates, labels and variable arguments,
  original spans when valid, variable properties, HCONS and ICONS; this retains
  unresolved scope and lets a reviewer see the original parser result.
- Pinned version URLs and SHA256 archive digests observed in the first CI download
  (run 50635448013). These detect subsequent byte changes; they are not independently
  authenticated publisher digests. Executable and decompressed grammar hashes are
  recorded in the receipt.

## Decision gate (provisional)

1. Establish successful installation and smoke run. If complete questions < 70%
   or complete matched B passages < 60%, investigate grammar, segmentation, resources
   and domain lexicon before proposing integration.
2. Independently annotate meaning of 24 questions and 22 passages: actor,
   predicate, arguments, modality, polarity, condition direction, quantification,
   alternative scope, missing assumptions, coreference and clause boundaries.
   Measure correct/partial/wrong semantics, ambiguity and abstention separately.
   Synthetic minimal pairs must preserve meaningful distinctions. Do not choose
   a reading because it happens to match a B conclusion or expected label.
3. Only after this review, design a loss-aware, typed semantic intermediate
   representation (STIR candidate), alongside the existing compiler. No direct
   MRS-to-proof conversion. Preserve source/assumption distinction, ambiguous
   scopes, unknown slots, provenance and discontinuous arguments.
4. A separate proposal must map certified executable fragments to existing
   logical nodes, existing relational datasets and PrismLexicon/KB ingestion.
   PrismResonance remains responsible for scoped retrieval and cross-chunk
   candidate discovery; it is not replaced by the parser. Wisdom receives
   incomplete supported branches as conditional, never fabricated certainty.
5. Existing shadow/admission/tenant controls stay closed. Compare same original
   engine paired outputs and performance before approving any runtime integration.
   No answer or executable-goal accuracy is asserted by this experiment.

Example: "You qualify unless your licence is suspended" does not independently
prove nonqualification when suspended. "The glass can break" represents
possibility, not a prediction that it will break; source-supported conditions
and missing parameters remain explicit.

## References

- ERG quickstart: https://delph-in.github.io/docs/erg/QuickStart/
- ACE distribution: https://sweaglesw.org/linguistics/ace/
- ACE usage and limits: https://delph-in.github.io/docs/tools/AceUse/
- MRS codec: https://pydelphin.readthedocs.io/en/latest/api/delphin.codecs.simplemrs.html
