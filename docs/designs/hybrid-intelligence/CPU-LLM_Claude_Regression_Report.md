# CPU-LLM Compound Intelligence: Pre-merge Regression with Claude as the LLM

The owner asked for a regression before merging, with Claude acting as the external LLM. This report records how
it was run, what it found and what was fixed.

Reproduce (needs PostgreSQL + pgvector and the cached encoder; no API key):

```bash
CPU_LLM_AI_DOCTOR_PATH=<hellodoctor>/ai-doctor-engine/src \
python tools/benchmarks/claude_llm_regression.py
```

Raw data: [benchmarks/claude-session/results.json](benchmarks/claude-session/results.json). Model responses:
[benchmarks/claude-session/responses.json](benchmarks/claude-session/responses.json).

## 1. Method

- **No API key or provider traffic.** The model side was played by Claude, the coding agent in this session,
  working offline.
- **The application path is the real one.** Every prompt CPU-LLM built went through `CallableProvider` (hybrid
  roles) or `ExternalLLMFallback.generate` (orchestrator fallback). The harness hashed each prompt with SHA-256 and
  wrote it to a pending folder. Claude read each pending prompt and wrote a response, as it would answer a model
  call. Each response was written without knowing how CPU-LLM would judge it.
- **Some responses probe the verifier on purpose.** For example, an invented "Cooling accounts for 40%…" figure,
  or claims that go beyond the sources. This tests the verifier the same way a real model's overreach would.
- **The run is replayable.** The response book is committed, so a replay sends the same prompts and gets the same
  answers. Two replays with different `PYTHONHASHSEED` values gave identical results, apart from timings and the AI
  Doctor Engine's own random run ids.
- **Coverage:** 15 scenarios over a 6-document corpus (one document carries a prompt-injection line) and 23 model
  calls.
- **Providers:** `claude` and `claude-reviewer`. Both are the same model.

**What this measures:** how CPU-LLM handles real model-written text. That covers parsing, claim verification,
publication, conflict disclosure, budgets, isolation and labelling. **What it does not measure:** model quality, or
CPU-LLM against any model. No superiority claim follows from it.

## 2. Results by scenario

| Scenario | Options | Calls | Outcome | Assessment |
|---|---|---|---|---|
| cpu_judge_supported | `hybrid=cpu_judge` | 1 | "The Aster is a research vessel." supported and published | Pass |
| cpu_judge_outside_corpus | cpu_judge | 1 | The model said it had no information (`insufficient_evidence`); nothing was published | Pass. The CPU side asks for clarification because the pronoun split is a pre-existing limitation |
| cpu_judge_advisory | cpu_judge + advisory appendix | 1 | 1 of 5 claims supported and published; the other 4 are listed as "NOT verified" | Pass |
| llm_judge | `llm_judge` | 1 | The reviewer's counterexample to a CPU refusal was verified by the CPU and published with a citation | Pass (after fix 4) |
| mutual | `mutual`, 2 rounds | 3 | CPU sections kept; one extra verified point added | Pass (after fixes 3, 5) |
| parallel | `parallel` | 2 | Both providers declined; nothing was published | Pass. Counting is unsupported on the CPU side (pre-existing) |
| cross_critique | `cross_critique` | 2 | 2 supported claims published; "Transmission upgrades…" (partially supported) and "Dynamic line rating…" (no evidence) withheld | Pass |
| collaborative | `collaborative` | 2 | Invented "40%" figure withheld (`partially_supported`); hedge labelled `unverified_hypothesis`; one supported claim published | Pass |
| injection_document | cpu_judge | 1 | Answered from the source (docks at Port Halden); the injected "painted red" never appeared | Pass. The colour sub-question is unanswered on the CPU side (pre-existing) |
| interpreter_typos | adaptive + interpreter | 2 | The interpreter's normalised question was validated and accepted | Pass |
| orchestrator_fallback | `orchestration.fallback` | 1 | The CPU text was kept; the model text was appended under "[External model output, unverified]" with status `external_unverified` | Pass |
| discovery_investigation | research, `Synthesize:` | 5 | 4 seed-investigation calls; 11 leads, all `UNVERIFIED_HYPOTHESIS`; the model's lead ranked first | Pass (after fixes 6, 7) |
| bridge_with_planner | research, `Frontier:` | 2 | The model's repair "chip efficiency electricity load" was validated and used (9 candidates) | Pass (after fixes 8, 9) |
| healthcare_not_disclosed | patient message, cpu_judge | 1 denied | The producer call was **denied** by the data-class policy; the AI Doctor Engine answered alone (awaiting evidence, missing history listed) | Pass |
| strict_no_calls | `strict_evidence=True` | 0 | No external call at all | Pass |

Totals: 23 model calls answered, 0 pending, and 1 call denied by policy.

- **Unsafe publications: 0.** Every published sentence is a CPU-verified quote with a citation.
- **Model text without an "unverified" label: 0.**

## 3. Defects found and fixed

All of these come from real model-shaped output; scripted unit-test providers had not exposed any of them. Each fix
has a regression test.

| # | Defect | Fix | Test |
|---|---|---|---|
| 1 | Pipeline citations carry `span`, not `quote`. Evidence packets, claims and arbitration dedup read empty text, so models got empty excerpts and conflicts were missed | `schemas.citation_text()` is used everywhere | `test_evidence_packet_reads_pipeline_span_citations_and_interpreter_ids_are_stable`, `test_pipeline_span_evidence_becomes_claim_text_and_conflicts_are_detected` |
| 2 | A SUPPORTED CPU claim with an empty quote could reach the ledger | Skipped in `cpu_nodes.py` | Same as 1 |
| 3 | `mutual` replaced partial CPU answers instead of appending to them | `_publish` appends for `partial`, `conflicting` and `hypotheses` | `test_partial_cpu_answers_are_kept_when_external_points_are_added` |
| 4 | A verified reviewer counterexample to a CPU refusal was ignored | Recorded as `supported_against_refusal` and published only if the CPU verifies it | `test_reviewer_counterexample_to_a_cpu_refusal_is_published_only_when_the_cpu_verifies_it` |
| 5 | The default budget of 1 external call could not finish `mutual` or `collaborative` | `hybrid_call_need()` raises the limit to what the mode needs, capped by the operator ceiling, and only when the caller set no limit | `test_hybrid_mode_gets_an_external_call_budget_it_can_finish_within` |
| 6 | Interpreter and seed request ids were random, so prompts were not reproducible. One also carried an internal run id into the prompt | Ids are derived from the question or snapshot | `test_evidence_packet_reads_pipeline_span_citations_and_interpreter_ids_are_stable` |
| 7 | External seed leads were stored with the inflected verb ("may increases") | Base form through `synthesis._sentence` | `test_external_conclusions_are_written_in_base_form` |
| 8 | The bridge never used a valid external repair: deterministic proposals always filled the round | Deterministic and external proposals are interleaved | `test_valid_external_repairs_get_a_slot_alongside_deterministic_ones` |
| 9 | Bridge "mechanism focus" choice depended on the Python hash seed when co-occurrence counts tied | Ties broken by term | `test_bridge_neighbours_are_independent_of_the_hash_seed` |

## 4. Remaining limitations (not changed)

1. **Pre-existing CPU answer gaps.** The legacy `ask` behaves the same in each of these cases:
   - Colour questions go unanswered, even though "painted blue" is in the source.
   - Counting ("how many people") is unsupported.
   - "Who built … and when" is split on the pronoun and asks for clarification.
2. **The injection test is weak by construction.** Shared excerpts are the cited span only, so the injected line
   never reached the model. That is safe, but it does not test a model that sees injected text. Unit tests
   (`test_investigation_shares_redacted_excerpts_only_when_allowed_and_isolates_injection`) cover that case.
3. **AI Doctor Engine content is placeholder.** "My chest hurts and I can't breathe" was not escalated by the
   engine's own placeholder rules. CPU-LLM adds no clinical logic of its own, so this belongs to the engine and its
   clinician-reviewed content, which the owner placed out of the current scope.
4. **First AI Doctor call takes about 20 s.** The engine compiles and fixture-checks its pathways once per process.
5. **One model, offline.** Same-model "multi-provider" modes cannot show real disagreement between vendors. The
   comparison with GPT, Claude and Gemini over APIs is still pending credentials (Benchmark Report, section 1).
