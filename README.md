# CPU-LLM: Evidence-Governed Reasoning Engine

**A CPU-first, neuro-symbolic reasoning engine. It answers from your documents with exact citations, checks rules and
calculations deterministically, and generates and tests cited research hypotheses. An orchestrator plans the work
across its nodes, and external LLMs can be added as contributors that never override its evidence and policy
checks.**

[![PyPI](https://img.shields.io/pypi/v/cpu-llm)](https://pypi.org/project/cpu-llm/)
[![Code license Apache 2.0](https://img.shields.io/badge/Code-Apache_2.0-green)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue)](pyproject.toml)

**Prepared release:** [1.17.0](docs/releases/1.17.0.md) adds targeted follow-up questions for reviewed policies and
advisory Conceptual Frontier reasoning. The [policy case study](docs/articles/how-can-ai-apply-policy-without-guessing.md)
includes the 24 frozen cases, model comparisons, and executed follow-up traces. See the
[PDF](docs/articles/how-can-an-llm-apply-the-right-policy-after-the-rules-change.pdf) and
[scored model replies](docs/articles/policy-workflow-model-evaluations.json).

**Earlier versions:** [1.16.0 source notes](docs/releases/1.16.0.md) describe Deepen's research review.
[1.15.0 on PyPI](https://pypi.org/project/cpu-llm/1.15.0/) added the
[Frontier](#frontier-ranked-hypotheses-across-a-knowledge-base) and
[Deepen](#deepen-examine-one-hypothesis) hypothesis nodes. See the [changelog](CHANGELOG.md).
Author **Amin Parva, Independent Engineer**. Code under Apache 2.0; free for individuals and teams.
[Enterprise enquiries](https://www.insightits.com/research-tools/cpu-llm).

**Highlights in the 1.17.0 source:**

- **[Compound intelligence](#compound-intelligence-opt-in) (opt-in):** a
  [Meta-Orchestrator](#the-meta-orchestrator) that plans and budgets multi-node work, optional
  [external LLMs under CPU judgment](#external-llms-under-cpu-judgment-experimental) (contributors, never the final
  authority), and a [Healthcare Assistant prototype](#healthcare-assistant-prototype) (clinically unvalidated).
- **[Knowledge-base validation](#knowledge-base-validation):** `app.validate_kb("topic")` grades the stored corpus
  for the reasoning engines (PDF extraction damage, bibliography and table noise, duplicates, topic coverage,
  usable relations), and `ingest(..., validate="repair")` fixes extraction breaks the corpus itself attests.
- **Faster and cleaner Frontier:** on 6,033 full-text chunks a screened run went from about 160 s with no
  leading checks finished to 64 s with all 15 (22 s when repeated); ingestion is about 2x faster on large
  knowledge bases; sign-flipping bridges and fragment terms found in a live test on two open AI problems are
  fixed.

**For scientific research:** [Frontier](#frontier-ranked-hypotheses-across-a-knowledge-base)
combines relationships across ingested papers into proposed explanations that
need not appear in any single passage. [Deepen](#deepen-examine-one-hypothesis)
develops a selected hypothesis into cited evidence checks, predictions,
confounders, and an experiment plan, and the
[Meta-Orchestrator](#the-meta-orchestrator) can chain these steps in research mode.
[Knowledge-base validation](#knowledge-base-validation) grades the corpus first,
because hypotheses are only as good as the ingested text. This supports literature
exploration and experiment design on CPUs; a generated combination is not
necessarily new to science, and its proposed experiment still needs to be run.

## What it is, and what it is not

- **It is** an embeddable Python library and a local HTTP service. You ingest your documents (stored in
  PostgreSQL/pgvector), ask questions or give commands, and get back a structured result: an answer bound to exact
  source spans, a deterministic calculation, a refusal, or a labelled hypothesis.
- **It is not a large language model.** Despite the name, no billion-parameter model is needed or writes its
  answers by default. It uses small trained models for meaning and grammar (the `all-mpnet-base-v2` sentence
  encoder, an optional spaCy parser, trained projection heads) and symbolic code for retrieval, rules, arithmetic
  and checks. "CPU-LLM" refers to its CPU-first language pipeline, and it runs fully offline.
- **It can work with external LLMs, but stays the judge.** Opt-in [hybrid modes](#external-llms-under-cpu-judgment-experimental)
  let an external model contribute drafts, critiques or hypotheses. Every contribution is checked against your
  sources and deterministic policy; it cannot override them, is never labelled verified without support, and
  disclosure of your data is deny-by-default. This is experimental.
- **It plans multi-step work.** The opt-in [Meta-Orchestrator](#the-meta-orchestrator) chooses which nodes to run,
  within budgets, tenant policy and audit, and records every decision.
- **Every output says what kind of claim it is.**
  - **Source-backed:** quoted spans with document IDs, offsets and chunk hashes.
  - **Derived:** a replayable rule proof or an exact calculation.
  - **Unverified:** hypotheses labelled `UNVERIFIED_HYPOTHESIS`, never promoted to facts or written back to the index.
  - **Refused:** `unsupported`, `insufficient_evidence`, or a clarification question.

## When to use it

| Use it for | Prefer something else for |
|---|---|
| Answers that must quote your sources exactly, or refuse (regulated, audited or on-premises work) | Fluent open-ended writing, chat or brainstorming without sources |
| Checking stated rules, intervals and arithmetic with an inspectable trace | Questions your documents do not cover |
| Cited reports and documents assembled from your sources | Creative prose (only bounded, source-checked wording is produced) |
| Literature synthesis: finding untested connections across many documents, then checking each one | Proving theorems or running experiments; hypotheses stay unverified |
| Checking that a document corpus is fit for reasoning before relying on it | Cleaning or converting PDFs (it reports damage and repairs only attested breaks) |
| Adding an external LLM's ideas while keeping evidence and policy decisions deterministic | Letting a model act on its own; financial and clinical actions need human approval |
| Running on ordinary CPUs, offline, with repeatable results | GPU-scale generation |

## Quickstart

Python 3.11 or later. About 3 GB of RAM for a running appliance.

**1. Install.**

```shell
python -m pip install cpu-llm
# Optional, recommended for Frontier and Deepen: a dependency parser.
python -m pip install "cpu-llm[prompt_nlp]"
python -m spacy download en_core_web_lg      # or en_core_web_sm
```

To use the newest code on GitHub before it reaches PyPI, install from the `main` branch:
`python -m pip install "git+https://github.com/insightitsGit/cpullm@main"`.

**2. Start PostgreSQL with pgvector 0.7 or later.** From a checkout, `docker compose up -d --wait postgres` starts
one on `127.0.0.1:5433` that matches the default connection string. Otherwise point `VECTORPRISM_PG_DSN` at your own
database. [Database setup](docs/development-database.md).

**3. Allow the encoder download once.** The first appliance downloads `sentence-transformers/all-mpnet-base-v2`
from Hugging Face. To run offline, prepare the cache first: [encoder caching](docs/offline-setup.md).

**Check the setup.** `cpu-llm-doctor` checks the database connection, the pgvector version, the encoder cache, the
local state directory and the parser, and prints the fix for anything missing. Local state (resonance, word tags,
relations) lives under `CPU_LLM_STATE_DIR` or `Appliance(state_dir=...)`; without either it uses `.chorusgraph` in
the current working directory, so set one to keep runs consistent.

**4. Ingest and ask.** Save as a script and keep the `__main__` guard on every platform: the appliance starts worker
processes that re-import your script.

```python
from cpu_llm.pipeline import Appliance
from cpu_llm.documents import SourceDocument

def main():
    with Appliance(namespace="quickstart") as app:
        app.ingest(SourceDocument("helios-manual", (
            "Helios is a backup service.",
            "The retention period of Helios is 30 days.",
            "Helios stores encrypted backups.",
        )))
        # Strict: an exact quote or a refusal.
        strict = app.ask("What is the retention period of Helios?", strict_evidence=True)
        print(strict["answer_status"])       # evidence_quote
        print(strict["answer_evidence"])     # [{'document_id': 'helios-manual-p0002', ...}]
        # Ordinary: a grounded answer with its citation.
        ordinary = app.ask("What does Helios store?")
        print(ordinary["answer_status"])     # answered
        print(ordinary["reply"]["text"])     # Helios stores encrypted backups.

if __name__ == "__main__":
    main()
```

Strict mode answers explicit named-attribute questions ("What is the *attribute* of *entity*?") and refuses
everything else with `unsupported`. Ordinary mode answers a wider range of questions and still cites its sources.

`app.ingest` also accepts a file or folder path (`.txt`, `.md`, `.html`, `.pdf`, `.docx`, `.csv`, `.xlsx`, `.xlsm`,
`.epub`) and splits it into paragraph chunks with IDs such as `helios-manual-p0001`.

**5. Read the result.** Branch on `answer_status`; see [Reading a result](#reading-a-result).
`cpu_llm.results` has small helpers: `require_complete(reply)` raises when storage was unavailable, the request was
blocked or a budget stopped the work; `hypotheses`, `shortlist`, `lead_status` and `citations` read Frontier and
Deepen replies.

**From the command line.** `cpu-llm-ask --namespace quickstart "What does Helios store?"`; add `--strict`,
`--screen` (Frontier with screening), `--deepen --novelty`, or `--json` for the whole result. The exit status is 2
when storage is unavailable or the request is blocked, and 3 when a budget stopped the work.

To serve the same API over HTTP, see [HTTP service](#http-service). For agents, see
[Using CPU-LLM from an AI agent](#using-cpu-llm-from-an-ai-agent).

## Capability map

For the complete node graph, call examples, and a workflow for generating, reviewing, and testing hypotheses, see the [node graph and research playbook](docs/node-graph-research-playbook.md).

Every capability goes through `app.ask(message, **options)`, or `POST /v1/ask` with the same options in the JSON
body. Most can be triggered by the prompt itself or by an explicit option.

| Task | Prompt form | Python / HTTP option | Read | Kind of claim |
|---|---|---|---|---|
| Answer only with exact quotes, or refuse | "What is the *attribute* of *entity*?" | `strict_evidence=True` | `reply.text`, `answer_evidence` | source-backed |
| Ordinary grounded answer | any question | (default) | `answer_status`, `judgment`, `answer_evidence` | source-backed |
| Cited article, report, email or memo | "Write a detailed report about X" | — | `document`, `research_plan` | source-backed composition |
| Wider search | "Search deeply for X" | `deep=True` | `reply.text` | source-backed |
| Rule proof (transitivity, membership, parts, requirements) | "Infer whether A is bigger than C" | `inference={...}` | `inference` (proof) | derived |
| Dated intervals, proportions, explanation comparison | "Temporal: sources: a-p0000, b-p0001" | `inference={"mode": ...}` | `inference` | derived / unverified |
| Arithmetic | "Calculate 17 times 24" | `math=True` | `math_result` | derived |
| Derivation from cited definitions (experimental, Python only) | `derive("Show n**3 - n is divisible by 6")` | — | Derive receipt | derived / refuted |
| Mathematics with a checked answer | "Solve x^2 - 5x + 6 = 0", "Integrate x e^x", "Is 2^127 - 1 prime?", "Math: ..." | `compute=True` | `math` | computed (checked) |
| Covenant and refund checks | "Decide this LedgerCovenant test …" | `finance=True` | `finance_result` | derived |
| Interval check across knowledge bases | "Constraint Check: X using KBs: a, b" | — | `invention` (`node: constraint_check`) | derived |
| Join premises across knowledge bases | "CrossDomain: X using KBs: a, b" | — | `invention` (`node: crossdomin`) | unverified |
| Research: invention, source hypotheses, comparison | "Research X", "Investigate X" | — | `research_options`, `research_workspace` | unverified |
| Concept invention | "Invention: X", "Create a new concept from X" | `invent=True` | `invention.proposals` | unverified |
| Passage comparison scan | "Nammade: X" | `nammade=True` | `nammade.evaluations` | diagnostic |
| Relationship loops | "Show relationship loops for X" | `cycle_search={"seed": "X"}` | `cycle_exploration` | source-backed paths |
| Ranked hypotheses across the whole knowledge base | "Frontier: X", "What unexplored connections exist around X?" | `frontier=True` or `{...}` | `frontier.hypotheses` | unverified, checked |
| Check one hypothesis link by link, with a test plan | "Deepen: …", "Check this hypothesis: …", "Deepen idea 3" | `deepen=<hypothesis>` | `deepen` | unverified, checked |
| Count, list or delete chunks | "List chunks for notes.pdf" | `app.chunk_inventory()`, `app.delete_chunk()` | `chunk_inventory` | — |
| Grade the knowledge base for the engines (Python only) | — | `app.validate_kb("topic")`, `ingest(..., validate="report" \| "repair")` | `grade`, `documents[].verdict`, `advice` | diagnostic |
| Simpler wording | "… Use simple English." | `target_level="A2"` with `Appliance(prismlexicon=True)` | `reply.text` | same as the answer |

Natural wording routes to the specialist nodes only when the prompt clearly asks for them. Ordinary questions keep
the normal answer path. The full trigger list is the [prompt-to-node map](docs/prompt-flag-map.md), and a
machine-readable copy is [prompt-flag-map.json](docs/prompt-flag-map.json).

## Compound intelligence (opt-in)

Designs 01-07 in [docs/designs/hybrid-intelligence/](docs/designs/hybrid-intelligence/) add an orchestration layer
over the existing nodes. **Without `orchestration` or `hybrid`, `ask` behaves exactly as before.** The new options
work in Python and in the `POST /v1/ask` body ([OpenAPI](docs/openapi.json)). Status, tests and traceability are in
the [Implementation Status](docs/designs/hybrid-intelligence/CPU-LLM_Implementation_Status.md).

### What is available

| Capability | Maturity | Default |
|---|---|---|
| Meta-Orchestrator (`orchestration=...`, adaptive or research) | Implemented | On; per-request opt-in |
| Orchestrator-scheduled Discovery Synthesis | Implemented; output is always `UNVERIFIED_HYPOTHESIS` | `synthesis="auto"` |
| Adaptive Discovery Bridge (query repair after a Frontier shortage) | Implemented; external planner experimental | Research mode |
| Orchestrator-controlled external fallback | Experimental | Off; per request |
| External LLMs under CPU judgment (`hybrid=...`) | **Experimental** | Off; deny-by-default disclosure |
| Input interpreter (an external model normalises the question) | Experimental | Off |
| Read-only Finance Assistant | Implemented | On; actions become approvals and are never executed |
| Healthcare Assistant (Hello Doctor AI physician) | **Prototype, clinically unvalidated** | On when the engine is installed; refused in production |
| Human approvals, hash-chained audit log, AES-256-GCM credential vault | Implemented | Internal |

### The Meta-Orchestrator

```python
reply = app.ask("What does Helios measure, and calculate 17 times 24", orchestration={"mode": "adaptive"})
reply["orchestration"]      # plan, receipts per node, decisions, budgets, external calls, follow-ups
```

The orchestrator plans across the existing nodes through a capability registry. It applies tenant policy, budgets
and cancellation, and quarantines contradicting claims. It also decides the follow-up work, such as:

- One deeper retrieval when the first answer is insufficient. This costs about 60 ms; the owner accepted the cost.
- Deepening the top Frontier entries (`deepen_top`).
- Repairing a Frontier shortage with the bridge (research mode).
- **Discovery Synthesis** after a Frontier result, in research work with at least two seeds.
  - `orchestration={"synthesis": "auto" | "always" | "never"}` overrides that decision.
  - The `"Synthesize: <topic>"` prefix still works.
- The **external fallback** for weak answers, only if you ask for it:
  `orchestration={"fallback": {"enabled": True, "on": ["insufficient_evidence", "unsupported"]}}`.
  - The CPU answer is kept, and the model's text is appended under "[External model output, unverified]" with
    `answer_status="external_unverified"`.
  - It never runs in strict mode, for healthcare or finance requests, or past the external-call budget.
  - Each decision, including the reason it did not run, is in `orchestration.fallback` and the audit log.

Budgets: `max_rounds`, `max_node_calls`, `max_seconds`, `max_external_calls`, `max_tokens_*` and
`max_cost_micro_usd`, all capped by operator ceilings. Strict evidence dominates every path.

### External LLMs under CPU judgment (experimental)

```python
reply = app.ask("Why does radio noise limit telescope sensitivity?",
                hybrid={"mode": "cpu_judge", "advisory_appendix": True})
reply["hybrid"]["verdicts"]  # each model claim with its CPU verdict: supported, partially_supported, ...
```

**Modes**

| Mode | What it does |
|---|---|
| `cpu_judge` | A model proposes; the CPU checks every claim |
| `llm_judge` | A model critiques the CPU answer; the CPU checks each critique |
| `mutual` | Rounds of proposal and review |
| `parallel` | Several providers answer independently |
| `cross_critique` | Providers review each other |
| `collaborative` | Produce, then review |

**Rules that always apply**

- **Publication:** only claims the CPU verifies against your sources are published, each with a citation.
  - Agreement between models is never counted as evidence.
  - Everything else appears only in an appendix labelled "NOT verified", and only when you ask for it.
- **Disclosure** is deny-by-default per tenant:
  - The operator enables the `external_intelligence` feature (`CPU_LLM_FEATURES=external_intelligence`).
  - The tenant policy must allow the provider and the data classes.
  - Document text is shared only with `share_document_text`, and only the cited span, redacted.
  - Health and finance requests are tagged with the `phi` and `confidential` data classes automatically. They are
    refused unless the tenant explicitly allows those classes, which no default does. The fallback never runs
    for them.
- **Credentials** live in the encrypted vault. They never reach prompts, logs or outputs.
- **Strict mode** makes no external calls.
- **Providers:** OpenAI, Anthropic, Gemini, an OpenAI-compatible local server, or your own `generate(prompt, token)`
  function:

```python
from cpu_llm.compound.policy import DataClass, DisclosurePolicy, Feature, TenantPolicy
from cpu_llm.compound.providers import CallableProvider, ProviderConfig, ProviderKind, ProviderRegistry
from cpu_llm.compound.services import services_for

services = services_for(app)
services.policies.flags = services.flags.with_overrides({Feature.EXTERNAL_INTELLIGENCE.value: True})
services.policies.put(TenantPolicy(tenant_id=app.tenant_id, disclosure=DisclosurePolicy(
    allow_external=True, allowed_providers=frozenset({"mymodel"}), share_document_text=True,
    allowed_data_classes=frozenset({DataClass.PUBLIC, DataClass.INTERNAL}))))
config = ProviderConfig(provider_id="mymodel", tenant_id=app.tenant_id, kind=ProviderKind.CALLABLE, model="my-model",
                        roles=frozenset({"producer", "reviewer"}))
services.providers = ProviderRegistry()
services.providers.add(config, adapter=CallableProvider(config, my_generate))
```

Hosted adapters and the credential vault are described in the
[External Intelligence design](docs/designs/hybrid-intelligence/CPU-LLM_External_Intelligence_Design.md).

**Validation so far:**
- Scripted providers.
- An offline pre-merge regression with Claude playing the model
  ([report](docs/designs/hybrid-intelligence/CPU-LLM_Claude_Regression_Report.md)). It covered 15 scenarios with
  23 model calls and produced 0 unsafe publications.

**No comparison against real LLMs over their APIs has been run yet**, so no superiority is claimed.

### Healthcare Assistant (prototype)

The assistant runs only the **AI Doctor Engine** (the AI physician) from Hello Doctor, in-process. To enable it:

1. Install the engine, or set `CPU_LLM_AI_DOCTOR_PATH=<hellodoctor>/ai-doctor-engine/src`.
2. Send the patient's message with orchestration (or `hybrid`).

```python
reply = app.ask("I have been dizzy since this morning when I stand up.", orchestration=True)
reply["healthcare_assistant"]   # engine status, findings, red flags, missing evidence, questions, review request
```

You can also send JSON in the message: `{"patient_message": ..., "records": {...}, "chart": ..., "audience": "patient"}`.

**What it guarantees**
- Findings, red flags, missing evidence and questions come only from the engine. CPU-LLM adds no clinical logic.
- Urgent red flags are shown first and are never held for approval.
- Every run creates a `healthcare.review` approval for a physician.
- Each tenant has its own engine tenant. Health data is not sent to an external model unless a tenant explicitly
  allows the `phi` class.

**What it is not**
- **Not for clinical use.** The engine runs on synthetic data, and its clinical content is placeholder and
  unsigned. It is not clinically validated; clinician validation is planned after the prototype.
- Not available in production: requests to it are refused there.
- Slow to start: the first call takes about 20 s while the engine starts.

### Roadmap

- Comparative benchmarks against real LLMs.
- OAuth/OIDC credentials.
- Clinician validation of the healthcare prototype.
- Write adapters for approved actions.

[Benchmark Report](docs/designs/hybrid-intelligence/CPU-LLM_Benchmark_Report.md) ·
[Claude Regression Report](docs/designs/hybrid-intelligence/CPU-LLM_Claude_Regression_Report.md) ·
[Security Validation](docs/designs/hybrid-intelligence/CPU-LLM_Security_Validation_Report.md) ·
[Architecture Decisions](docs/designs/hybrid-intelligence/CPU-LLM_Architecture_Decisions.md)

## Reading a result

`ask` returns a dictionary. These fields are present on almost every result:

| Field | Meaning |
|---|---|
| `answer_status` | What kind of result this is (table below). Branch on this first. |
| `reply.text` | The text to show. It carries the labels and notes the result needs. |
| `answer_evidence` | The source spans behind the reply: `document_id`, quote, offsets, `chunk_sha256` |
| `judgment` | The delivery judgment: `outcome`, verification scope, accepted and rejected spans |
| `routing` | `executed_nodes` (graph stages that ran) and `post_stages` (routes outside the graph) |
| `orchestration`, `hybrid`, `healthcare_assistant` | Only with the compound options: the orchestration trace, the per-claim CPU verdicts on model output, and the clinical receipt |
| node receipt | `frontier`, `deepen`, `inference`, `invention` (also CrossDomain and Constraint Check), `nammade`, `document`, `cycle_exploration`, `math_result`, `finance_result`: the full structured output of the node that answered |

| `answer_status` | What it means | What to do |
|---|---|---|
| `answered` | An ordinary answer whose claims passed the grounding checks | Use it; cite `answer_evidence` |
| `evidence_quote` | The reply is the exact supporting passage(s) | Use the quote as the answer |
| `derived_inference` | A rule proof over cited records | Use it; the proof is in `inference.proof` |
| `deepened` | Deepen finished its link-by-link check | Read `deepen.verdict` and `deepen.links` |
| `hypotheses` | Unverified hypotheses with citations and tests | Present them as candidates to examine, never as facts |
| `shortage` | Frontier found fewer than 10 hypotheses; the list is not padded | As above; expect fewer |
| `research_question` | Relevant sources but no testable proposal; a research question is returned | Present it as a question |
| `nammade` | A passage-comparison scan | Diagnostic only |
| `insufficient_evidence` | The available facts or sources do not settle the question | Check `policy_clarification` on a reviewed policy response |
| `unsupported` | Outside what the route can answer (for example strict mode on an open question) | Rephrase as an explicit question, or use another route |
| `conflicting`, `contradicted` | The sources disagree, or explicitly contradict the requested relation | Show both sides; do not pick one |
| `needs_clarification` | The request is ambiguous; `reply.text` is the question to ask | Ask the user, then repeat with the same `session_id` |
| `partial` | Some reviewed policy claims were verified, or a budget or snapshot limit stopped the work | Preserve verified claims and citations. Check `policy_clarification`, `incomplete`, and `stop_reason` when present |
| `unavailable` | The database could not be read; `error.kind` is `storage_unavailable` | Fix the database (run `cpu-llm-doctor`) and retry; never treat as an empty result |
| `blocked` | The guard or access policy refused the request | Do not retry the same request |
| `conversation` | A built-in social reply ("Who are you?") | No evidence involved |
| `external_unverified` | The optional external-LLM fallback answered (off by default; also orchestrator-controlled) | Treat as unverified; the CPU text above it is unchanged |

There is no single "verified" flag. For a production integration, read the layers in order: transport errors,
delivery holds, the producing node, then evidence. The [consumer guide](docs/library-consumer-guide.md#result-routing-for-an-agent)
gives a helper that collects them.

### Follow-up questions for reviewed policies

With reviewed claim plans, staged policy recovery returns the supported part of an answer with citations.
If the result is `partial` or `insufficient_evidence` and a missing case fact can change the policy outcome,
CPU-LLM adds one focused question to `reply.text` and returns its claim ID and fact key in
`policy_clarification`. If the case needs another approved rule, the receipt identifies a policy evidence gap.

```python
result = app.ask(question, recovery={"staged": True, "reviewed_plans": plans})
step = result.get("policy_clarification", {})
if step.get("status") == "ask_case_fact":
    print(result["reply"]["text"])
    # Once the user confirms the fact, pass their Boolean answer.
    answers = {step["claim_id"]: {step["fact"]: confirmed_value}}
    result = app.resume_policy_gap(question, plans, answers)
```

Here `plans` are the reviewed claim plans for the request, and `confirmed_value` is the user's
confirmed `True` or `False`. The caller carries forward prior confirmations and reuses the
original question, plans, caller scope, and snapshot on later turns. For example, the engine can
explain that direct handover of deputyship account management is prohibited, then ask whether
the court appointed a replacement. After an affirmative reply it can ask whether the replacement
applied to manage the account. Each step uses the approved rule and the facts the user confirmed.
[Verified partial policy recovery spec](docs/verified-partial-policy-recovery-spec.md)

## Using CPU-LLM from an AI agent

CPU-LLM works well as a tool behind an agent. The agent handles conversation and judgment; CPU-LLM supplies
evidence, checks and candidate hypotheses that the agent can cite.

**Rules for an agent**

1. **Use `strict_evidence=True` for named-attribute lookups** ("What is the dosage of X?"). You get an exact quote
   or a refusal, never paraphrase. For other questions use ordinary mode, which still cites its sources.
2. **Never state an `UNVERIFIED_HYPOTHESIS` as a fact.** Present `hypotheses`, `research_question`, invention and
   Frontier output as candidates, with their citations and falsification tests.
3. **Keep the citations.** Pass `answer_evidence` (or the node's citations) through to the user. They are the value.
4. **On `needs_clarification`, ask the user.** Send the answer back with the same `session_id`.
5. **Use `session_id` for follow-ups.** It powers "Deepen idea 3", "Explain proposal 1" and clarification turns.
6. **Respect refusals.** `insufficient_evidence`, `unsupported` and `blocked` are correct answers, not errors to
   work around.
7. **Submit one specialist request per call.** Combining, for example, `frontier` and `invent` raises an error.

**Recommended workflows**

- **Answer a question:** for a named attribute, `ask(question, strict_evidence=True)`. Otherwise, or when strict
  returns `unsupported`, call `ask(question)` and read `answer_status`, `answer_evidence` and `judgment`.
- **Write a cited document:** `ask("Write a detailed report about X")`, then read `document` and `research_plan`.
- **Explore an open question:**
  1. `ask("Frontier: X", session_id=s)` returns up to 50 ranked hypotheses; the first five are already checked.
  2. Skip entries flagged `contested`.
  3. `ask("Deepen idea 3", session_id=s)` gives that entry's evidence per link, confounders and a test plan.
- **Check a claim someone made:** `ask("Check this hypothesis: A may constrain C through B.")`.
- **Verify a rule-based conclusion:** `ask("Infer whether the Kestrel requires a radio.")`, then read
  `inference.proof`.

**Tool definitions.** [`docs/agent-tool-schema.json`](docs/agent-tool-schema.json) defines `cpu_llm_ask`,
`cpu_llm_ingest` and `cpu_llm_list_chunks` as function-calling tools, mapped to the Python API and the HTTP
routes. [`AGENTS.md`](AGENTS.md) is a one-page brief that agent frameworks can load directly. The HTTP contract is
[OpenAPI 3.1](docs/openapi.json).

## Feature guides

### Strict evidence: quote or abstain

`strict_evidence=True`, the `X-CPU-LLM-Evidence-Mode: strict` header, a `[strict-evidence]` prompt marker, or an
operator floor (`Appliance(strict_evidence=True)`, `cpu-llm-serve --strict-evidence`) turns on strict mode. Strict
answers are exact source spans, recognized exact calculations, or `unsupported`. Learned producers, tone rewriting,
invention, research, Frontier and Deepen are all off. Ingest one factual statement per record for the recognized
grammar.

```text
What is the strength of Fictional Luma?        -> evidence_quote: The strength of Fictional Luma is 0.75 mg.
Which antibiotic should Case Birch receive?    -> unsupported
```

These are fictional label fixtures, not a clinical system. [Recorded healthcare demo](examples/healthcare/sample-run/README.md)
· [Strict grammar and limits](docs/strict-evidence-spec.md).

### Ordinary answers and retrieval

The ordinary pipeline runs 27 graph stages. Retrieval combines six signals over PostgreSQL/pgvector: dense,
relational, disentangled, hyperbolic, identity and causal. Only the dense and identity projection heads are trained
and bundled; the others use their implemented signals or symbolic paths.

Before grounding, the request planner:
- splits compound questions;
- repairs conservative typos;
- separates presentation instructions ("as a table") from the facts requested;
- normalizes conversational wording ("Can you tell me what …").

A similarity score is never treated as proof. [Architecture](docs/current-design.md) ·
[Prompt ingestion](docs/prompt-ingestion.md) · [Answer contract](docs/library-consumer-guide.md#complete-ask-contract).

### Cited documents and tone

"Write a detailed article about Helios", "Draft a concise email to Alex about Helios" or "Write a report about
Helios in 60 items" build an inspectable `research_plan`. They then select evidence from one authorized snapshot and
compose sections whose sentences are checked against source predicates. Numbers, negation and qualifiers are
kept. Evidence shortage is reported, never padded. Appending "in a friendly tone" adds a verified tone stage. Strict
documents keep plain quotations.

```text
Helios stores encrypted backups and uses PostgreSQL for metadata.
```

[Document and tone manual](docs/document-generation-user-guide.md) · [Tone specification](docs/stylistic-generation-spec.md).

### Inference: proofs, calculations and structured analyses

- **Deduction.**
  - "Infer whether the elephant is bigger than the cat" (after ingesting "The elephant is bigger than the donkey"
    and "The donkey is bigger than the cat") returns `derived_inference` with a replayable proof.
  - The rule families cover ordering, taxonomy, physical parts and location, possession, and class requirements:
    `bigger_than`, `has`, `member_of`, `subclass_of`, `physical_part_of`, `physically_contains`, `located_in`,
    `requires`.
  - In the automatic research checks, other relationships record `no_applicable_rule`. Compound names and trailing
    clauses are rejected rather than turned into predicates.
- **Research checks.** Research, invention, Nammade and CrossDomain check the applicable rules automatically
  (`research_inference.receipts`). This never promotes their hypotheses.
- **Structured analyses** over explicitly selected JSON records:
  - `temporal` (date intervals);
  - `inductive` (a Bernoulli proportion with a 95% Wilson interval);
  - `abductive` (declared explanations compared by coverage).

  Call them with, for example, `ask("Compare the two intervals.", inference={"mode": "temporal", "source_ids": [...]})`.

Strict mode refuses derived answers. [Inference guide](inference-guide.md) · [Design](docs/inference-node-design.md).

### Math: exact computation with an independent check

Added in 1.17.0. The Math node solves well-defined problems and publishes an answer only after a check that does not
reuse the solver passes. It never proves theorems or attacks open problems; those get `unsupported`.

```python
reply = app.ask("Solve x^2 - 5x + 6 = 0")            # natural form, or "Math: ...", or compute=True
reply["answer_status"]      # computed (exact check), computed_approximate (numeric/probabilistic check),
                            # unverified (check failed: no answer), partial (budget), needs_clarification, unsupported
reply["answer"]             # "x = 3 or x = 2"
reply["math"]["verification"]   # {strength, passed, method}, e.g. "the product of (x - root) expands back..."
```

| Class | Examples | Check |
|---|---|---|
| Roots of numbers | "cube root of N", "7th root of N to 40 decimal places" | `r^k <= N < (r+1)^k`, or a certified interval (exact) |
| Primality, factorization | "Is 2^127 - 1 prime?", "Factor 1234567" | deterministic Miller–Rabin below 3.3e24 (exact), BPSW above (probabilistic); factors multiply back |
| Number theory | gcd, lcm, n!, "inverse of 7 mod 101" | definitional checks (exact) |
| Equations | "Solve x^2 - 5x + 6 = 0", systems, quintics (exact algebraic roots) | substitution; polynomial completeness |
| Inequalities | "Solve x^2 < 4" | exact evaluation at probe points (numeric) |
| Calculus | "Differentiate x^3 sin x", "Integrate x e^x", definite integrals, limits, sums | limit definition, differentiating back (exact); quadrature, series (numeric) |
| Algebra | "Factor x^2 - 5x + 6", "Simplify (x^2 - 1)/(x - 1)" | multiply or subtract back (exact) |
| Matrices | determinant, eigenvalues, inverse, rank of `[[...]]` | independent recomputation (exact) |

- **Safe input.** Problems are parsed from an allow-list (numbers, single-letter variables, `+ - * / ^ %`, comparisons,
  standard functions); nothing is passed to `eval`. Integers may have up to 100,000 digits.
- **Budgets.** Symbolic work runs in a worker process stopped at `compute={"max_seconds": n}` (default 20, at most
  120). A factorization that runs out of time returns the small factors and the unfactored remainder.
- **Strict mode** publishes only `computed` (exactly checked) results.
- **Limits.** Factoring products of two large primes is practical to about 40–50 digits; cryptographic sizes are
  infeasible for any classical computer. Completeness of solutions is established for single-variable polynomials,
  not for transcendental equations or systems. [Investigation and design](docs/research/math-node/README.md).

### Derive (experimental): solving by definition and change of perspective

The Derive node answers *why* a mathematical statement holds. It goes back to the definitions of the symbols and,
when the problem as written gets stuck, looks at it through another representation. Every step cites the definition
or relation it uses, and every step is checked.

Call it from Python, or through the [Meta-Orchestrator](#the-meta-orchestrator): with `orchestration=...`,
"Show …", "Prove …" about integers or primes, a named conjecture, or `derive: <statement>` is planned onto Derive.

```python
from cpu_llm.derive_node import derive, format_derivation

receipt = derive("Show n**3 - n is divisible by 6")
receipt["status"]           # derived, derived_approximate, incomplete, refuted, needs_clarification
receipt["representation"]   # e.g. "residues": the representation that made the derivation possible
print(format_derivation(receipt))
```

- **Sources.** Definitions and identities come from OpenStax first editions (*Algebra and Trigonometry*,
  *Precalculus* and *Prealgebra*, CC BY 4.0): 155 entries in `src/cpu_llm/data/derive_kb_openstax_1e.json`, each
  with its section and exact sentence. Statements the books do not state are labelled `curated` and are never cited
  as textbook quotations: Euler's formulas, residues, the definitions of even and odd integers, the division
  algorithm, mathematical induction, and the factoring a^n − b^n = (a − b)(a^(n−1) + … + b^(n−1)).
- **Reframing:**
  - exponential form for trigonometry;
  - residues mod m for divisibility and parity (a case split covering every integer; up to m = 30, and up to 64
    combined cases over several variables, so "Show (2*a + 1) + (2*b + 1) is even" works);
  - factoring for differences of powers ("Show 4**k - 1 is divisible by 3", with the assumption k ≥ 1 stated);
  - pairing, telescoping and the geometric formula for sums;
  - repeated addition and distributivity for the meaning of arithmetic. "Explain 3*2 = 6" gives 3 + 3, citing
    "Multiplication is a way to represent repeated addition."
- **Forms:**
  - `Simplify <expr>`;
  - `Show <lhs> = <rhs>`;
  - `Show sum of <term> for k from <a> to <b> = <closed form>`;
  - `Show <expr> is even`;
  - `Show <expr> is divisible by <m>`;
  - `Explain <a>*<b> = <c>`.
- **Frozen pilot** (49 cases, [report](docs/research/derive-node/M4-REPORT.md)):
  - **0 wrong derivations published**;
  - 33 derived;
  - 5 false statements refuted with counterexamples;
  - 7 correctly not derived or rejected;
  - 4 true statements left incomplete.

  24 of the derivations exist only through reframing.
- **Open:** sums of squares; symbolic products in explanations (a(b + c), (a + b)(a − b)); powers as repeated
  multiplication; induction proofs (the definition is in the knowledge base; the search does not build them yet).
  [Design](docs/derive-node-design.md).

#### LLM-assisted Derive (`symbolic.llm_derive`, experimental)

When Derive cannot settle a problem (a conjecture, or a statement in words), an external model can propose lemmas,
special cases, necessary conditions and formal restatements in the Derive grammar. **The model proposes; Derive
decides.**

- **Checked one by one.** Each proposal is run through `derive()`, and is labelled derived, false
  (counterexample), not derived, or not in the grammar.
- **The problem is never promoted.** A derived lemma is published only as itself. A known open problem (Collatz,
  Goldbach, twin primes, Riemann, …) keeps the status `open_problem`. A derived restatement of a worded problem
  gives `lemmas_derived`, not `derived`, because the translation is not checked.
- **Further rounds on failure.** If proposals fail, the next round sends the failures with Derive's reasons so the
  model can rewrite them. There are at most three rounds of at most eight proposals.
- **Math node in the loop.** The model may also propose bounded computations (Collatz, Goldbach, Erdős–Straus
  solutions, coverage of residue classes or forms). They return as observations and are published only as
  computed for their range. Every statement is first screened at small integers, and one that fails never
  reaches Derive.
- **Knowledge-base gaps.** `kb_coverage` lists the definitions the model said a proof needs that the knowledge base
  lacks.
- **Deny-by-default.** It needs `hybrid=...`, the operator's external-intelligence flag, tenant disclosure, and a
  provider with the `math_reformulator` role. Only the problem and Derive's own findings are sent: no knowledge-base
  text and no tenant documents.
- **CPU fallback.** In strict mode, or without permission, no call is made and the CPU engine `symbolic.derive`
  answers.

```python
reply = app.ask("Prove the Collatz conjecture", orchestration={"mode": "adaptive"},
                hybrid={"mode": "cpu_judge", "providers": ["my-llm"]})
reply["derive"]["status"]          # open_problem
reply["derive"]["proposals"]       # each with status, label, assumptions, rules used
reply["derive"]["kb_coverage"]     # e.g. {"missing": ["stopping time"], ...}
```

**Test** (Claude acting as the model, 16 proposals across two rounds; `tests/test_derive_assist.py`):

| | Collatz | Goldbach |
|---|---|---|
| Problem | `open_problem` | `open_problem` |
| Derived lemmas | 6 | 5 |
| False proposals caught | 2 | 2 |
| Not in the grammar | 1 | 0 |

Derived lemmas include 3(2k+1)+1 is even, 4^k − 1 is divisible by 3, (6k+5)² − 1 is divisible by 24, and the sum of
two odd integers is even. No false statement was labelled derived.

**Erdős–Straus** (4/n = 1/x + 1/y + 1/z, open since 1948). Derive derived 8 identity families proposed by Claude.
Together they cover every residue class mod 840 except Mordell's six (1, 121, 169, 289, 361, 529). A false guess
for the class 1 mod 840 was refuted, and the conjecture stays `open_problem`.
[Run report](docs/research/derive-node/ERDOS-STRAUS-RUN.md). Before the knowledge-base additions, 4^k − 1, the
two-variable parity and the modulus-24 lemmas were not derived. In the combined loop the Math node measured what the class families leave (2,456 hard-class
primes below 10^7), and Derive derived two known parametric identities (Type I and Type II) that the model
proposed. Together they leave 0 of 20,513. This is a finite check, not a proof, and the conjecture stays open.

**Collatz** in the same loop. The Math node computed which classes mod 2^20 descend: all but 27,328, matching OEIS
A076227. Derive derived the full step chains for n = 4k + 1, 16k + 3 and 32k + 11, which reach 3k + 1, 9k + 2 and
27k + 10. One false parity step was caught at k = 1. This is the "almost all n" stopping-time argument, not the
conjecture, which stays `open_problem`. [Run report](docs/research/derive-node/COLLATZ-RUN.md).

**Semantic reframing** (`cpu_llm.term_relations`, `cpu_llm.semantic_reframe`, experimental). Ingest writes typed
term relations (word, math, logic) into a per-tenant table, with the chunk each came from. Fixed rules deduce
restatements (equivalence, contrapositive, substitution of equivalent terms), and every step replays to its
sources. Abduction matches Math-node observations to "X predicts Y" relations and tests the prediction. Induction
fits laws to computed series and judges them on held-out points. For Goldbach, deduction found the
symmetric-prime-pair and binary-digit restatements, and the Math node and Derive checked them. Abduction turned
growing counts into the Hardy-Littlewood hypothesis (3% from the data), which then let induction fit n/log²n
within 1.7% on held-out points. Collatz frames and the random-walk drift (0.01%) were checked the same way. The
problems stay open: every restatement is as hard as the original. Open problems receive these frames in the
derive-assist task, built from the public base table only. A second round read 189,576 rows from Wikipedia
mathematics, ProofWiki and arXiv abstracts (`tools/build_math_corpus_relations.py`; the table is rebuilt locally,
not committed). It added aliases, a parity-cycle necessary condition and an undecidability route for Collatz,
and ProofWiki neighbours for Goldbach. Neither problem moved. On the Riemann hypothesis the frames are its
arithmetic equivalents (Robin, Lagarias, Schoenfeld), each checked on a range, and the zeros up to height 1000,
all on the critical line. Abduction matched the zero spacings to random-matrix (GUE) statistics within 6% at
height 10⁶; Poisson is six times off. RH stays open. The same treatment, problem by problem, for Erdős–Straus (Mordell's
mod-840 reduction checked to 2·10⁶; the Elsholtz–Tao log³ growth not yet visible below 3·10⁴, where log² fits),
Collatz (random-walk stopping-time slope within 2.3%) and Goldbach (ternary form checked; the comet's lower edge
follows n/log²n within 0.9%). None of the four moved. The knowledge base then took in all fields of Wikipedia (one shard, 156,000
articles) and 22,694 physics, computation and biology abstracts, and `cpu_llm.semantic_proposals` proposes
relations no source states, by cross-field analogy and association gaps, every one marked `proposed` and never
written back. Among them: Riemann zeta and the Ihara zeta of a graph, spectral zeta functions, reflection
positivity; Collatz and martingale stopping times and automata. These are known connections, found without being
told. `cpu_llm.analogy_tests` then tests the strongest proposals:
  - Ihara: graph-RH ⇔ Ramanujan held on 64 graphs, with no exceptions;
  - zeta-zero spacings match GUE (0.173), not GOE (0.285), so a Hilbert–Pólya operator could not be
    time-reversal invariant;
  - Collatz stopping-time variance follows the random-walk first-passage law (97 against 101 at large N);
  - a 3-state transducer computes the Collatz step.
[Run report](docs/research/derive-node/SEMANTIC-REFRAME-RUN.md).

### Research, invention and comparison

"Research X", "Investigate X" and "Propose a testable hypothesis about X" run three methods in parallel on one
authorized snapshot:
- **Innovation:** cross-chunk proposals;
- **Hypothesis generation:** source predictions with proposed tests;
- **Nammade:** passage comparison.

The **abductive bridge** then emits a schema-bound hypothesis only when two quoted bounds on one observable conflict
and differ on a regime variable named in the passages. Everything stays `UNVERIFIED_HYPOTHESIS` with
`promotion: blocked`.

"Invention: X" proposes cited cross-chunk connections. Follow it with "Explain proposal 1" and "Go deeper" in the
same session.

Worked examples:
- dark matter: a velocity-dependent cross-section test linking dwarf-galaxy cores to the Bullet Cluster bound;
- the Fernhouse invention fixture;
- leptogenesis, from a cited hypothesis to a numerical scan with `app.scan_leptogenesis`.

[Research and cycles guide](docs/research-cycle-user-guide.md) · [Invention and CrossDomain](docs/taxonomy-invention-spec.md) ·
[Abductive bridge](docs/abductive-bridge-node.md) · [Nammade](docs/nammade-channel-equilibrium-node.md) ·
[Constraint evaluator](docs/invention-constraint-evaluator-spec.md) · [Evidence research workspace](docs/evidence-research-spec.md).

### Several knowledge bases: CrossDomain and Constraint Check

Name sources with a knowledge-base prefix (`physics-seesaw.md`, `math-rotations.md`) and select two to seven
prefixes. "CrossDomain: Casas-Ibarra using KBs: physics, math" joins one cited premise from each and checks a shared
relation. "Constraint Check: Leptogenesis using KBs: physics, math, experiment" compares a prediction with a bound,
or two measured intervals, after unit conversion. A missing premise is reported as a gap.
[CrossDomain spec](docs/cross-domain-research-spec.md).

### Relationship loops

"Show relationship loops for Alpha", or `cycle_search={"seed": "Alpha", "limits": {"max_rounds": 1000}}`, finds
closed source-backed paths. For example: "Alpha causes Beta; Beta causes Gamma; Gamma causes Alpha". It never infers
the shortcut. Default 1,000 rounds, ceiling 100,000. [Cycle guide](docs/research-cycle-user-guide.md).

### Frontier: ranked hypotheses across a knowledge base

Added in 1.15.0. Frontier proposes possibilities that no single source states. It collects the relations your
sources state ("A limits B", "B drives C", "X undermines Y") and tries every combination around a topic, within
budgets. A candidate is kept only if it passes three checks:

1. **Abductive:** the relations combine into a coherent explanation.
2. **Deductive:** every premise is an exact source span, no source negates a premise or the conclusion, and the rule
   engine does not contradict it.
3. **Pre-thinker:** the candidate is not malformed, circular, drawn from one source, or a restatement of one
   sentence.

```python
reply = app.ask("Frontier: grokking.")                          # or "What unexplored connections exist around grokking?"
receipt = reply["frontier"]
receipt["status"]                                               # hypotheses, shortage, insufficient_evidence, partial
for item in receipt["hypotheses"]:
    item["text"], item["scores"], item["citations"], item["falsification_test"], item.get("check")
reply = app.ask("grokking", frontier={"deepen_top": 3, "limits": {"max_seconds": 60}})
```

- **Output.**
  - 10 to 50 entries (hard cap 50). Fewer gives `shortage`; the list is never padded.
  - Each entry has `source_support`, `deductive_relevance` and `novelty` scores (0–1), citations with exact quotes,
    assumptions and a falsification test.
  - Ranking is by support, then relevance, then novelty. Relevance is lowered for terms found almost everywhere, and
    no single term may fill the top of the list.
- **Automatic check.**
  - The first five entries are checked with Deepen and marked with their verdict, and a contested entry is flagged
    with the contradicting quote. Set `deepen_top` (0–10) to change how many.
  - The checks share Frontier's request budget. `candidate_search_complete` and `leading_check` distinguish a
    finished candidate search from an unfinished check; useful candidates stay available, explicitly labelled
    incomplete.
- **Budgets.**
  - Rounds, candidates, edges, memory and time, with defaults of 1,000 rounds of 256 candidates, 200,000
    candidates and 60 s.
  - A stopped run sets `incomplete: true`.
  - The first prompt on a knowledge base parses it (tens of seconds for about 1,000 chunks); later prompts take
    seconds.
- **Parser.** With the `prompt_nlp` extra and an English spaCy model, relations come from a dependency parse;
  otherwise a regex reader is used. `FRONTIER_PARSER` names a model or forces `regex`.

On evaluation corpora of 64–153 arXiv papers, a minority of entries were strong research leads and many were weak.
Treat the list as candidates to screen. [Design](docs/frontier-node-design.md) ·
[Evaluation](docs/reviews/2026-11-21-frontier-v3/report.md).

#### Best practice: screen the whole list, not just the top

Frontier ranks by source support first, so the top slots often go to generic entries backed by many papers ("qubit
count", "noise", "sampling cost"). In a quantum computing run (155 papers, 12 topics), the most specific entries sat
at ranks 5–26. In that run, 110 of 300 distinct entries appeared under several topics.

1. **Phrase the topic as the field does.** "Two-level system defects" found the right papers, but "two-level
   systems" matched "system size". `topic_match.drift_warning` flags this.
2. **Turn on screening.** `frontier={"screen": True}`:
   - drops generic entries;
   - ranks the rest by `0.6 × relevance + 0.4 × novelty`;
   - checks a shortlist of 15 (`{"screen": {"shortlist": n}}`, 5–30) with Deepen and its novelty review.

   Document artefacts are always filtered: section headers, author names, merged words.
3. **Give broad topics time.** Pass `"limits": {"max_seconds": 120}` and check `incomplete`. When checks are
   requested, generation stops at 80% of the budget so the checks can run. On 6,033 full-text chunks a screened
   run took 64 s with all 15 checks done, and 22 s when repeated (term vectors are reused within the process).
   Entries that cite damaged or noisy chunks carry `source_warnings`; see
   [Knowledge-base validation](#knowledge-base-validation).
4. **Act on `lead_status`, not the verdict alone:**
   - only `testable` leads come with an experiment design;
   - `needs_semantic_resolution` and `contested_tension` get a `resolve_first` plan;
   - `coverage_gap` means the knowledge base is too thin to judge.
5. **Check prior art.** The built-in novelty review only searches your knowledge base. Operators can register
   `cpu_llm.literature_arxiv.ArxivReviewer` and request `external_review`, which reports `prior_art_status`.

```python
receipt = app.ask("Frontier: barren plateaus.",
                  frontier={"screen": True, "limits": {"max_seconds": 120}})["frontier"]
receipt["topic_match"], receipt["screen"]["dropped_generic"]
for h in receipt["hypotheses"]:
    check = h.get("check") or {}
    h["text"], check.get("lead_status"), check.get("novelty_kb"), check.get("design")
```

Every entry stays an `UNVERIFIED_HYPOTHESIS`. A `potential_prior_art` record is a candidate for a reviewer, not a
finding. [Quantum computing run and audit](docs/reviews/2026-11-25-quantum-computing/report.md) ·
[v2 spec](docs/frontier-deepen-v2-spec.md).

### Deepen: examine one hypothesis

Added in 1.15.0. Deepen takes one hypothesis and checks it link by link against the same sources. Pass a Frontier
entry, write "Deepen: A may constrain C through B.", say "Deepen idea 3" after a Frontier answer in the same
session, or use a plain form: "A may reduce C", "A limits C via B", "C may grow exponentially with A".

```python
receipt = app.ask("Deepen this.", deepen=frontier_entry)["deepen"]
receipt["lead_status"]      # testable, needs_semantic_resolution, contested_tension, coverage_gap, ...
receipt["verdict"]          # all_links_supported, partly_supported, contested, bridge_mismatch, unsupported, incomplete
receipt["links"]            # each: source, target, status, support, counter (each citation has endpoint_match)
receipt["predictions"], receipt["setups"], receipt["confounders"]
receipt["test_plan"]        # design, manipulate, measure, strata, steps, fails_if, variable_types, suggested_procedures
```

Each link is `supported`, `contested`, `bridge_mismatch`, `counter_only`, `weak` or `missing`. A source stating the
opposite direction or negating the link counts against it.
- **Different terms.** When the only contrary source uses differently worded terms, the link is a
  `bridge_mismatch`.
- **Quarantine.** Contested and meaning-mismatched leads get a `resolve_first` plan that lists what to resolve, not
  an experiment.
- **Typed designs.** Variables are typed. A fixed property, such as Pauli weight, or a noise source routes to a
  stratified or observational design instead of a 2×2 factorial.

- **Direction.** Text hypotheses keep their requested direction, and Deepen checks the composed effect across every
  link, including three-edge chains, so two negative links can support a positive end-to-end effect.
- **Negation.** A negation keeps its relation and citation: "does not reduce" does not negate "increases".
- **Details.** Inspect `direction_check`, `path_nodes` and `test_plan.mediators`.

[Correctness fixes and regression evidence](docs/frontier-deepen-correctness-spec.md). For Frontier's own entries, "supported" is nearly guaranteed, because each
entry is built from source sentences. The informative signals include `contested`, `missing`, and, in the research review enhancements below, the separate composition and plan-readiness assessments. In one evaluation run,
Frontier proposed that low weight decay increases generalization through the grokking phase; Deepen marked it
contested, because the cited paper also states that *increasing* weight decay leads to that phase.
[Deepen node](docs/deepen-node.md).

#### Scientific workflow: AI-bottleneck research example

After ingesting the literature, ask:

> What unexplored connections exist around inference energy and output quality?

In a source-scoped run over 25 papers (360 chunks), Frontier returned:

> implementation of H2O and vLLM may jointly drive throughput, and their effects may compound.

Then ask **“Deepen idea 1.”** in the same session. Deepen found cited evidence
for the individual throughput improvements and proposed a four-condition
experiment: neither system, H2O alone, vLLM alone, and both together, comparing
the joint effect with the separate effects. This is a proposed experiment, not
an executed measurement or evidence of a combined benefit.

The example demonstrates hypothesis construction and experiment planning, with
important limits: it shifted from energy/output quality to throughput, and an
independent literature check found the broad H2O–vLLM combination had already
been explored. `all_links_supported` means evidence was found for the component
links; it does not validate their composition, establish causation, or certify
novelty. Review the source meanings, operationalize the variables, check current
literature, and execute the experiment before drawing a scientific conclusion.

The [recorded AI-bottlenecks run](docs/reviews/2026-11-21-ai-bottlenecks-fixed-run/report.md)
documents the exact prompts, outputs, corpus, and remaining weaknesses. Use
Frontier and Deepen as research assistants for generating and examining leads,
not as substitutes for scientific validation.

#### Research review enhancements (1.16.0)

Added in 1.16.0: seven improvements, made while **preserving multiple
possibilities**: semantic bridge warnings; separate composition and interaction
assessments; operational definitions and measurement hints; careful candidate
control roles; cited conditions and source settings; progressive follow-ups;
and optional literature overlap review. These annotate alternatives without
changing Frontier's generation, ranking or result limits. You can examine several
entries independently rather than accepting one answer:

```python
frontier = app.ask("Frontier: inference throughput.")["frontier"]
reviews = [
    app.ask("Examine this proposal.",
            deepen={"hypothesis": idea, "novelty": True},
            session_id=f"research-option-{i}")
    for i, idea in enumerate(frontier["hypotheses"][:3], 1)
]
follow_up = app.ask("Go deeper.", session_id="research-option-1")
```

Inspect `deepen.composition`, `test_plan.readiness`, `test_plan.variables`,
`research_actions`, and `novelty_review`. A follow-up focuses on the next
unresolved requirement and states whether source content changed. It does not
invent progress when measurements or definitions are missing. Supply variable
definitions and an experimental protocol through the documented hypothesis
envelope to refine the plan. External literature review stays off unless both
the operator and the request enable it; local overlap is not proof of novelty.
See [Deepen usage and adapter setup](docs/deepen-node.md#research-assessments-1160)
and the [seven-part specification](docs/deepen-research-strengthening-spec.md).

### Deterministic finance

`LedgerCovenant` evaluates supplied covenant fields and `RefundProof` reviews supplied sales-tax findings, with
explicit precision and rounding. The direct validator needs no database:

```python
from cpu_llm.finance import validate_message
result = validate_message("""Decide this LedgerCovenant test.
comparator: lte
threshold: 4.50
numerator: compliance_certificate 9000001
denominator: compliance_certificate 2000000
ratio places: 6
""")
print(result["text"])     # 4.5000005 -> six-place half-up 4.500001 > 4.500000: BREACH
```

Supplied fields are not authenticated records, and a breach result is not a legal finding.

### Simpler wording (PrismLexicon)

Off by default. `Appliance(prismlexicon=True)` plus `target_level="A2"`, or "Use simple English." after a question,
simplifies a small set of context-checked expressions. Quotations and evidence are unchanged.
[PrismLexicon](docs/prismlexicon.md).

### Chunk management and large documents

- **Inventory:** "How many chunks do we have?" or "List chunks for notes.pdf"; also `app.chunk_inventory(...)` and
  `POST /v1/chunks`.
- **Deleting one chunk:** "Delete chunk notes-p0001" or `app.delete_chunk(...)` returns a preview and a
  confirmation token (five minutes, tied to the caller and row revision). Team callers need the `admin` role.
- **Large files:** `app.ingest("book.pdf", encoder_workers=4)` tries parallel encoding (one to four workers). A
  162-page PDF took 85.7 s with one worker. Chunks are encoded in length order, and fact terms already seen are not
  encoded again; on a 5,684-chunk knowledge base a 36k-character paper takes about 13–14 s. For a folder,
  `consolidate="end"` runs the resonance consolidation once at the end instead of after every document.

[Chunk management](docs/chunk-management-spec.md) · [Ingestion performance](docs/ingestion-performance-spec.md).

### Knowledge-base validation

Frontier, Deepen and Invention reason only over what was ingested, so a damaged corpus gives damaged hypotheses.
`app.validate_kb("catastrophic forgetting")` grades the stored knowledge base for the caller's sources (read-only,
deterministic) and returns, per document, a verdict (`ok`, `review`, `exclude_suggested`) with reasons:

- **Text integrity:** words split by PDF extraction ("kno wledge"), line-break hyphens ("catas- trophic"), marks
  inside words ("na¨ıve"), merged words ("SA-SFTconsistently"), replacement and control characters.
- **Noise:** bibliography chunks, tables and equations, fragments, duplicate chunks (which look like independent
  support).
- **Topic coverage:** documents that never mention the topic can only add off-topic hubs.
- **Engine readiness:** the relations each document gives the engines, and the share whose terms are too weak to
  anchor a hypothesis.

The grade runs from A (ready) to D (fix the corpus first), with advice. Nothing is deleted: excluding a document is
the owner's decision (`delete_source`). `app.ingest(path, validate="report")` adds the same report for the files
being ingested; `validate="repair"` also joins extraction breaks that the ingested text itself attests ("kno
wledge" becomes "knowledge" only when "knowledge" occurs elsewhere) before storing, and counts every repair.
Frontier responses carry `source_quality`, and a hypothesis that cites a damaged or noisy chunk carries
`source_warnings`.

On 86 full-text arXiv papers about catastrophic forgetting (6,033 chunks), the report took 10 s: grade B, 2
documents suggested for exclusion (one never mentions the topic), 219 chunks with repairable breaks, and 46% of
extracted relations with a weak term.

### Optional external LLM fallback

Off by default. A configured provider adapter can answer eligible unsupported standalone requests. Those replies
are labelled `external_unverified`; strict mode bypasses it. With orchestration, the fallback is used only when the
request asks for it: `orchestration={"fallback": {...}}`, described in
[Compound intelligence](#compound-intelligence-opt-in).
[Configuration](docs/library-consumer-guide.md#optional-external-llm-fallback).

## HTTP service

```shell
cpu-llm-serve --secrets credentials.json --host 127.0.0.1 --port 8765
```

```shell
curl -s http://127.0.0.1:8765/v1/ask -H "Authorization: Bearer $CPU_LLM_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message": "Frontier: grokking.", "session_id": "s1"}'
```

- **Routes** (all POST): `/v1/ask`, `/v1/ingest`, `/v1/correct`, `/v1/delete`, `/v1/chunks`, `/v1/delete-chunk`.
- **Credentials:** the file stores SHA-256 digests only, each with a tenant and the allowed source prefixes.
  Plaintext secrets are refused.
- **Strict mode** is available per request (`"strict_evidence": true` or the header) or for the whole service
  (`--strict-evidence`).
- **Capacity:** the service handles one request at a time, has no built-in TLS, and binds to loopback by default.
  Put it behind your own gateway.

[OpenAPI 3.1 contract](docs/openapi.json) · [HTTP and credentials](docs/library-consumer-guide.md#authenticated-http-service) ·
[Enterprise pilot runbook](docs/enterprise-pilot-runbook.md).

## Requirements and limits

- **Runtime:**
  - Python 3.11 or later;
  - PostgreSQL with pgvector 0.7 or later (older versions lack `subvector`);
  - about 3 GB of RAM per appliance;
  - the `all-mpnet-base-v2` encoder cache (a one-time download, or prepared offline).
- **Optional:**
  - the `prompt_nlp` extra and a spaCy English model, for better Frontier and Deepen extraction and prompt parsing;
  - the `coreference` and `fastcoreference` extras, for reference resolution;
  - the Hello Doctor AI Doctor Engine (`CPU_LLM_AI_DOCTOR_PATH`), for the healthcare prototype;
  - provider API keys in the encrypted vault (`CPU_LLM_VAULT_KEY`), for the experimental external-LLM modes.
- **Scripts:** construct and call the appliance under `if __name__ == "__main__":` on every platform; otherwise the
  worker pool fails to start, and the error says so.
- **Language:** English, with bounded grammars. Topic matching is lexical, and aliases, joins and conflict detection
  are incomplete.
- **Evidence:** hashes prove consistency with stored text, not that a source is true. A strict quote can preserve an
  incorrect source. "Zero hallucination" is a property of the strict contract, not a general accuracy guarantee.
- **Hypotheses:** no node fits curves, runs simulations or changes a hypothesis into a verified result.

## Verification

The repository suite for 1.16.0 reports **1,343 passed, 56 skipped, 3 xfailed and 3 failed**. The three failures
predate this release (`test_cycle_composition` ×2 and `test_request_pipeline_benchmark`). The run used a disposable
PostgreSQL 16 with pgvector 0.8. The installed wheel was checked in a clean environment.
[1.16.0 build validation](docs/releases/1.16.0-build-validation.md) · [Testing results](docs/testing-results.md).

The compound-intelligence work, which is not yet in a PyPI release, reports **1,743 passed, 62 skipped, 3 xfailed and no
failures** (the three long-standing failures were fixed; see the CHANGELOG). That run used
the AI Doctor Engine installed, PostgreSQL 16 with pgvector 0.8 and the cached encoder.
[Implementation Status](docs/designs/hybrid-intelligence/CPU-LLM_Implementation_Status.md).

Demos (after database and encoder setup):

```shell
cpu-llm-demo healthcare --out healthcare-demo-output
cpu-llm-demo conversation --out conversation-demo-output
```

These are component and integration checks on authored fixtures, not an independent accuracy benchmark.

## Enterprise and commercial evaluation

The Apache 2.0 package is free for self-managed use by organizations of any size. For paid pilots, implementation
or support, contact **Amin Parva** through Insight IT Solutions:
[CPU-LLM enquiries](https://www.insightits.com/research-tools/cpu-llm).

Pilot scopes include private-credit covenant monitoring, on-premises and sovereign deployments, and regulatory
workflow adapters. These are integration opportunities, not claims of deployed results or automatic compliance.

## Discovery experiments

The [`experiments/`](experiments/) folder catalogs open-problem discovery runs that use
the engine's Frontier → Deepen nodes to surface novel, citation-grounded hypotheses from
primary literature, verify novelty independently, filter by human judgment, and — where
cheap enough — **test** the hypothesis empirically. The workflow is *machine proposes and
grounds; human judges; data decide*, and every engine output stays
`UNVERIFIED_HYPOTHESIS` until tested.

Each folder below holds a short, house-style **PDF preprint**, the figures, and the
reproducible code. All claims are `UNVERIFIED_HYPOTHESIS`; none is professional advice or a
claim about any specific deployed system.

**AI / machine learning**

- **[The critical brain — do power-law avalanches prove it?](experiments/critical-brain-do-power-laws-prove-it/)**
  ([PDF](experiments/critical-brain-do-power-laws-prove-it/critical-brain-do-power-laws-prove-it.pdf)) —
  supplies the **non-critical control** the Touboul–Destexhe critique said was missing. Power-law exponents
  **don't** separate a critical branching process, a subcritical one, and a stochastic mimic (all τ≈1.5–1.7),
  but the **crackling-noise scaling relation** γ=(α−1)/(τ−1) and **shape collapse** flag the mimic decisively
  (γ≈0 vs predicted 1.8). Criticality is falsifiable — if the scaling battery is reported with controls.
- **[Lottery tickets — the mask or the numbers?](experiments/lottery-ticket-mask-or-the-numbers/)**
  ([PDF](experiments/lottery-ticket-mask-or-the-numbers/lottery-ticket-mask-or-the-numbers.pdf)) —
  partitions the winning-ticket advantage into **mask structure / init sign / init magnitude** (LeNet-300-100,
  MNIST). The **mask dominates and grows with sparsity** (random mask collapses to 0.65 at 97% while the winning
  mask holds 0.92), the init helps **only through its sign**, and exact init **magnitudes contribute ~0** —
  reconciling Frankle–Carbin (init matters, via sign) with the structure skeptics.
- **[Adam vs SGD — is the generalization gap real?](experiments/adam-vs-sgd-is-the-gap-real/)**
  ([PDF](experiments/adam-vs-sgd-is-the-gap-real/adam-vs-sgd-is-the-gap-real.pdf)) —
  reconciles Wilson ("real") vs the tuning camp ("artifact") with a single **adaptivity dial** (a=0 SGD → a=1
  Adam). The gap is a **smooth, tunable consequence of adaptivity**, and **test error collapses onto the
  solution norm** (r=+0.99 linear, +1.00 MLP) regardless of optimizer label; weight decay (AdamW) is a real but
  blunt lever.
- **[How does BatchNorm actually help?](experiments/how-does-batchnorm-actually-help/)**
  ([PDF](experiments/how-does-batchnorm-actually-help/how-does-batchnorm-actually-help.pdf)) —
  ranks the three explanations (Ioffe's internal covariate shift, Santurkar's loss-smoothing,
  Kohler/Arora's length–direction decoupling) against optimization speed on a deep MLP. **ICS is a
  bystander** (plain vs BN have equal ICS but BN trains 9× faster at ≥100× the LR; tripling ICS costs
  nothing), smoothing is real but partial, and **gradient conditioning / max-stable-LR carries the benefit**
  (predicts speed at |r|=0.81 vs 0.22 for ICS).
- **[Do flat minima cause generalization?](experiments/flat-minima-do-they-cause-generalization/)**
  ([PDF](experiments/flat-minima-do-they-cause-generalization/flat-minima-do-they-cause-generalization.pdf)) —
  reconciles flatness/SAM ("flat minima generalize") vs Dinh et al. ("sharp minima can generalize", since ReLU
  rescaling makes sharpness arbitrary). The sharpness→generalization link is carried by a *gauge coordinate* — the
  layer **imbalance** ‖a‖²−b². Raw sharpness predicts generalization only on the **balanced manifold optimizers
  occupy** (r=+0.48); the Dinh rescaling attack (function & generalization identical) collapses it (+0.48→+0.23)
  while a scale-invariant (ASAM) sharpness is immune (+0.61→+0.60). Imbalance is the gauge coordinate: raw
  predictiveness decays monotonically with it. Both camps right in their regime. Hardened (architecture robustness
  incl. depth 3; a quantitative imbalance→mis-prediction bound; invariance-vs-decoy control) **and tested on real
  MNIST networks**: a function-preserving rescaling moves raw sharpness 562% (adaptive 5%) and erases its +0.86
  correlation with the generalization gap — Dinh's critique reproduced on real nets.
- **[Is in-context learning literally gradient descent?](experiments/in-context-learning-is-it-gradient-descent/)**
  ([PDF](experiments/in-context-learning-is-it-gradient-descent/in-context-learning-is-it-gradient-descent.pdf)) —
  reconciles "ICL = gradient descent" (von Oswald/Akyürek/Dai) vs "ICL = ridge/Bayes": the comparison is
  under-identified — on isotropic in-context covariates the tuned mechanisms are the *same estimator* and
  their loss curves coincide. Under an *anisotropic* covariate spectrum they separate, and the
  per-eigendirection recovered-weight curve is a fingerprint (geometric → GD, shrinkage → ridge, flat →
  preconditioned-GD/OLS) that names the mechanism and recovers the effective GD step count. Hardened (finite-sample
  classification, mixture recovery, distribution shift) **and tested on a real model** (gpt-4o-mini): its ICL
  fingerprint is a *regularized* learner (ridge/GD-like), not OLS — ~3.6× closer to ridge than least squares.
- **[Emergent abilities: real, or a metric mirage?](experiments/emergent-abilities-mirage-vs-real/)**
  ([PDF](experiments/emergent-abilities-mirage-vs-real/emergent-abilities-mirage-vs-real.pdf)) —
  reconciles Wei (real emergence) vs Schaeffer (*"Are Emergent Abilities a Mirage?"*): an "emergent" jump
  is under-identified, but two measurements separate a metric mirage from a genuine phase transition —
  whether the apparent threshold *shifts with task length* (mirage: ~`w·ln k`; real: fixed) and whether
  the jump *survives a smooth metric* (mirage: flattens; real: stays sharp). The threshold shift
  *measures* how much of an observed emergence is metric vs capability.
- **[Is LLM reasoning real, or pattern-matching?](experiments/llm-reasoning-collapse-diagnostic/)**
  ([PDF](experiments/llm-reasoning-collapse-diagnostic/llm-reasoning-collapse-diagnostic.pdf)) —
  reconciles the *Illusion of Thinking* fight: a reasoning "collapse" is under-identified (a
  budget-limited genuine reasoner and a pattern-matcher both collapse), but two measurements —
  budget-elasticity of the collapse threshold × surface-perturbation sensitivity — put the two
  camps on orthogonal axes, and "double the tokens" becomes a *measurement* of how much was real.
  Hardened **and tested on a real LLM** (gpt-4o-mini / Tower of Hanoi): the same model's collapse is
  rescued 0→100% by more tokens when truncation binds, but budget-invariant when it's a competence limit.
- **[Does RL expand reasoning, or only sharpen it?](experiments/rl-reasoning-sharpening-vs-expansion/)**
  ([PDF](experiments/rl-reasoning-sharpening-vs-expansion/rl-reasoning-sharpening-vs-expansion.pdf)) —
  the Yue "sharpening" vs ProRL "expansion" debate is one pass@k phase boundary
  ε*(D) = 1/m(D) − 1 (closed form = simulation); the crossover budget k\* explodes with output
  diversity, so a feasible pass@k can mislabel sharpening as expansion. Hardened.
- **[Is AI "model collapse" inevitable?](experiments/model-collapse-knife-edge/)**
  ([PDF](experiments/model-collapse-knife-edge/model-collapse-knife-edge.pdf)) — reconciles the
  replace/accumulate/small-fraction camps: runaway collapse is a knife-edge at zero fresh real
  data, with a (N·γ)^(−½) degradation law. Hardened **and reproduced empirically on a VAE/MNIST**.
- **[Grokking: Muon × misalignment](experiments/grokking-muon-misalignment/)**
  ([PDF](experiments/grokking-muon-misalignment/Grokking-Muon-misalignment-interaction.pdf)) — an
  engine-proposed optimizer×misalignment interaction, **confirmed empirically** (2×2 + 18
  robustness runs): Muon ~2× more robust to misalignment than AdamW.
- **[Superposition's double edge](experiments/superposition-double-edge/)**
  ([PDF](experiments/superposition-double-edge/Superposition-double-edge.pdf)) — two routes to
  superposition have opposite efficiency signatures, and the fast one trades training speed for
  adversarial robustness; validated on MNIST.

**Life sciences & complex systems**

- **[Collateral-sensitivity cycling](experiments/collateral-sensitivity-cycling/)**
  ([PDF](experiments/collateral-sensitivity-cycling/Collateral-sensitivity-cycling.pdf)) — a
  minimal model shows most of the antibiotic-cycling benefit is resistance *steering*; CS adds
  value only with ≥3 drugs and cross-resistance. Hardened.
- **[Epidemic behavioral protections](experiments/epidemic-behavioral-synergy/)**
  ([PDF](experiments/epidemic-behavioral-synergy/Epidemic-behavioral-synergy.pdf)) — when two
  behavioral precautions compound and when they don't: a factorial resolution of a literature split.
- **[Metacommunity stability](experiments/metacommunity-portfolio-vs-connectivity/)**
  ([PDF](experiments/metacommunity-portfolio-vs-connectivity/Metacommunity-portfolio-vs-connectivity.pdf)) —
  regional stability is a portfolio effect in the number of asynchronous patches, not how they are
  wired; connectivity decides only under disturbance. Hardened.
- **[NFAT5: sodium × hyperglycemia](experiments/nfat5-salt-glucose-vsmc-senescence/)**
  ([PDF](experiments/nfat5-salt-glucose-vsmc-senescence/NFAT5-salt-glucose-VSMC-senescence.pdf)) —
  an unstudied biomedical convergence on vascular-cell senescence, grounded with cited sources for
  expert triage (not medical advice).

Supporting surveys and honest negative results (where the engine does *not* work — crypto, math)
are summarized in [`experiments/README.md`](experiments/README.md).

See [`experiments/README.md`](experiments/README.md) for the full catalog and the
convention for adding new experiments.

## Documentation map

- **Start here:**
  - [Consumer guide](docs/library-consumer-guide.md): the full ask contract, result routing, HTTP;
  - [Prompt-to-node map](docs/prompt-flag-map.md);
  - [Changelog](CHANGELOG.md).
- **Answers and documents:**
  - [Strict evidence](docs/strict-evidence-spec.md);
  - [Document manual](docs/document-generation-user-guide.md);
  - [Architecture](docs/current-design.md).
- **Reasoning:**
  - [Inference guide](inference-guide.md);
  - [Research and cycles](docs/research-cycle-user-guide.md);
  - [Invention and CrossDomain](docs/taxonomy-invention-spec.md);
  - [Abductive bridge](docs/abductive-bridge-node.md).
- **Hypothesis nodes:**
  - [Frontier design](docs/frontier-node-design.md);
  - [Deepen node](docs/deepen-node.md);
  - [Evaluations](docs/reviews/2026-11-21-frontier-v3/report.md).
- **Compound intelligence:**
  - [Design documents and reports](docs/designs/hybrid-intelligence/);
  - [Implementation Status](docs/designs/hybrid-intelligence/CPU-LLM_Implementation_Status.md);
  - [Claude Regression Report](docs/designs/hybrid-intelligence/CPU-LLM_Claude_Regression_Report.md).
- **Operations:**
  - [Database](docs/development-database.md);
  - [Offline encoder](docs/offline-setup.md);
  - [Enterprise runbook](docs/enterprise-pilot-runbook.md);
  - [Release provenance](docs/release-publishing.md).
- **Background:**
  - [Whitepaper](https://www.insightits.com/research-tools/cpu-llm/whitepaper);
  - [Nammade Continuum, Verified Edition](docs/nammade-continuum-verified-edition.md), the author's companion article
    (saving it did not run a physics audit).

## License and citation

Code: [Apache-2.0](LICENSE). Bundled WikiText-2 data is under **CC BY-SA 3.0/GFDL** with separate attribution;
see [third-party notices](THIRD_PARTY_NOTICES.md). The Apache label does not cover the bundled data.

The design and evaluation are described in the preprint
[*CPU-LLM: A CPU-First Evidence Engine for Cited Answers, Deterministic Checks and Labelled
Hypotheses*](https://doi.org/10.5281/zenodo.24453546) (Zenodo, DOI
[10.5281/zenodo.24453546](https://doi.org/10.5281/zenodo.24453546)). The source is in [paper/](paper/).
Cite it as:

```bibtex
@misc{parva2026cpullm,
  author    = {Parva, Amin},
  title     = {{CPU-LLM}: A {CPU}-First Evidence Engine for Cited Answers, Deterministic Checks and Labelled Hypotheses},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.24453546},
  note      = {Preprint; software version 1.16.0}
}
```

When you report results, also give the exact version or commit you evaluated.
