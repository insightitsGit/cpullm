# Research handoff for web access

Start with the [frozen 24-case replay spec](../conditionalqa-frozen-24-replay-spec.md) and the [local KB inventory](local-knowledge-bases.md).

## Frozen 24-case policy benchmark

- The case study has all 24 questions, scenarios, expected labels, and recorded replies. The recorded first-turn result is 18/24. Appendix B covers the six misses and marks which follow-ups were executed. [Case study](../articles/how-can-ai-apply-policy-without-guessing.md) · [PDF](../articles/how-can-an-llm-apply-the-right-policy-after-the-rules-change.pdf)
- The audit in the replay spec works with a Git checkout and Python. The live replay requires archived inputs and the original PostgreSQL index. The archived policy-document file is `conditionalqa-documents.json` with SHA-256 `1c977c1b14738b9ce1e53336c5abf3b3de34b72ee24985e7de6d8fae30856c59`. The five required input names and the local runner command are in the spec. The database connection attempt timed out during this audit. [Archived expanded recovery receipt](../../output/ai-discovery/policy-revisions/policy-24-expanded-partial-rerun.json) · [Recorded full discovery and follow-up replay](../../output/ai-discovery/policy-revisions/policy-24-reasoning-panel.json)
- Full-document model comparison records Gemini at 15/24, GPT-6.2 Sol at 12/24, and Claude at 10/23 returned cases. Claude omitted `dev-17`. [Model replies](../articles/policy-workflow-model-evaluations.json)

## Later experiments

- **Policy ingestion.** Four-case screening flagged six of eight defective drafts with source-selected witnesses and seven of eight with either draft-based or random selection. The later boundary calculation used known reference decisions and motivates a source-only test. Human review time is still unmeasured. [Pilot report](../../output/ai-discovery/policy-ingestion-discovery/pilot-screening-report.md) · [Boundary experiment](../../output/ai-discovery/policy-ingestion-discovery/boundary-screen-proof.md)
- **Long context.** Automatic BM25 passage grouping on 96 fresh questions gained 1.62 F1 points with a 95% interval from −0.43 to +3.91. [Per-question results](../../output/ai-discovery/long-context/hotpotqa-automatic-grouping.json)
- **Fresh 32-case QA replay.** This separate test used 20 birth-order and 12 free-text clarification questions. All 32 returned `insufficient_evidence` with staged recovery. The answer-status fix eliminated nine missing statuses from the original plain replay. [Staged trace](../../output/ai-discovery/policy-ingestion-discovery/fresh-verifier-cpu-replay-staged.json) · [Normal answer diagnostics](../../output/ai-discovery/policy-ingestion-discovery/fresh-verifier-cpu-replay-debug.json)
- **Continual learning.** The equal-budget digits pilot compared fixed, increasing, and decreasing replay schedules. The increasing schedule improved final accuracy by 6.10 points over fixed replay on that split and task order. [Study and results](../../output/ai-discovery/continual-learning-article.md)

The branch captures the local Derive routing edits and selected research scripts, reports, and receipts. The original database index, archived dataset files, model weights, dependency directories, temporary logs, and appliance state remain machine-local. GitHub is sufficient for reading and auditing the saved results.
