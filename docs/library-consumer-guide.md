# Library consumer guide for agents

For the current working-tree architecture and optional conversation features,
see [the current design](current-design.md), [clarification loops](clarification-loops.md),
and [reference resolution setup](reference-resolution.md). These describe changes
in this checkout and do not imply that an identically numbered PyPI upload includes them.

This guide describes the current source checkout, including document/tone changes made after the published 1.10.0 artifacts. An installed package with the same version number may lack these newer changes. Historical 1.9.x reviews describe their recorded revisions, not the current API. For executable document recipes, start with the [document and tone user manual](document-generation-user-guide.md).

Read [README](../README.md) for installation and capability limits. This document supplies the integration contract, not a certificate of general correctness.

## Constructing and closing an appliance

```python
from cpu_llm.pipeline import Appliance

with Appliance(namespace="tenant_alpha") as app:
    # Ingest data before asking this tenant questions.
    pass
```

Constructor arguments are `checkpoint: Path | None`, and keyword-only `dsn`, `child_safety`, `namespace`, `on_escalate`, `reference_backend`, `prompt_backend`, `resonance_tags`, `strict_evidence`, and `small_talk`. The optional reference backend is `None` (default), `"coreferee"`, `"fastcoref"`, or an adapter; install the required models before enabling it. `dsn=None` uses `VECTORPRISM_PG_DSN` and then the development DSN in `retrieval.py`. Constructing an appliance loads the encoder/retrieval stack, connects to PostgreSQL, creates local state, and starts a reusable Thinker pool. It is not a lightweight pure-function wrapper.

When running a Python script on Windows, put appliance construction and calls inside a function invoked under `if __name__ == "__main__":`; the worker pool uses child processes. The README contains a complete guarded example. The short snippets in this guide describe operations to perform inside that application entry point.

Use `with` or `close()` for worker cleanup. Keep one stable working directory for a deployment: local graph, word tags/relations, resonance assets, and format cache live beneath `.chorusgraph/cpu-llm/`, with a subdirectory for named namespaces. These files are separate from PostgreSQL. Reusing the same working directory/namespace for a different DSN does not automatically isolate the local cache.

Namespaces are normalized to lowercase; runs of characters outside `[a-z0-9_]` become `_`, surrounding underscores are stripped, and the result is capped at 48 characters. Different raw names can normalize to the same tenant. Provision and store canonical tenant IDs rather than accepting arbitrary names as independent identities. The default tenant is `cpu-llm`; named tenants use `ns_<slug>` schemas and their own vector tables.

## Complete ask contract

The optional keyword `style=None | <tone string> | StyleOptions(...)`, or an explicit prompt directive such as `in a friendly tone`, enables bounded verified generation. The tone directive is removed from the topic query; the knowledge base supplies facts, not finished friendly sentences. API tone overrides prompt tone, strict evidence disables generation, and tone does not persist to future turns. Existing HTTP models do not expose a style field, but prompt-text tone works through HTTP.

Publication depends on the result path. For individual factual tasks, `stylistic.text` is a companion and canonical `reply.text` is preserved. For evidence-backed documents, successful tone construction publishes verified prose in `reply.text`; original source proofs remain in `answer_evidence` and `document.sections[].quotes`, and `rendered_response.canonical_text` keeps the quotation view. Unsupported records remain literal quotations. Inspect status, verification, tone alignment and skip/rejection reasons. Neither path is unrestricted generation or an independent truth/clinical audit. See the [tone contract](stylistic-generation-spec.md) and [document manual](document-generation-user-guide.md).

```python
result = app.ask("What color is the Aster?", style="formal")
generated = result.get("stylistic", {})
if generated.get("status") == "generated":
    print(generated["text"])  # Derived paraphrase; sources remain in generated["proof"].
else:
    print(result.get("reply", {}).get("text", ""))
```

After ingesting the relevant five facts, a longer companion can be requested with:

```python
from cpu_llm.stylistic import StyleOptions, Relationship

result = app.ask(
    "Tell me the color, habitat, shape, material, and weight of the Aster.",
    style=StyleOptions(tone="friendly", relationship=Relationship.COLLEAGUE,
                       max_sentences=3, clauses_per_sentence=2),
)
sidecar = result.get("stylistic", {})
if sidecar.get("status") in {"generated", "unchanged"}:
    print(sidecar["text"])
    print(sidecar["proof"])
```

Tone channels are friendly, poetic, formal, emotional, serious, playful, melancholic, empathetic, analytical and intimate. Ten-channel mixtures use a normalized immutable `tone_weights` tuple in that order. The small factual lexicon does not contain expressive romantic/poetic prose: `tone_alignment="neutral_fallback"` reports that limitation. Relationship flags combine with bitwise OR; exclusions take precedence. For example, familial plus romantic still forbids intimate tone. Neutral/unknown relationships do not authorize intimate diction. Style cannot add facts to fill a word count; it respects the existing response sentence budget and declines a composition that cannot retain every claim.

Current signature, with annotations simplified for readability:

```python
def ask(
    message,
    propositions=None,
    *,
    discover=False,
    imagine=False,
    deep=False,
    math=False,
    finance=False,
    payment=None,
    authority=None,
    objective=None,
    hypothesis=None,
    causal_graph=None,
    realization="deterministic",
    account=False,
    grade=None,
    child_safety=None,
    session_id=None,
    caller=None,
    as_of=None,
    style=None,
    strict_evidence=False,
    small_talk=None,
): ...
```

- `message`: English question/request text. Automatic typo correction can change it using the tenant's stored vocabulary. Inspect `typos` and, when present, `original_message` before interpreting a decision.
- `propositions`: an optional list of `cpu_llm.ir.schema.EIRProposition` objects for cognition. This is an advanced override; the pipeline also requires compatible retrieved tensor/proposition pairing. It is not a list of plain strings and is not an unrestricted fact-injection interface.
- `discover`: enable the discovery loop; merely asking why does not enable it. This is an optional evidence-gathering path, not permission to invent missing parameters.
- `imagine`, `deep`, `math`, `finance`: force their respective optional agents on the ordinary graph path. Document requests use their declared bounded snapshot strategy instead; they do not execute specialist proposals. Other behavior is classified from the request. There are no public `summarize=`, `sources=`, or `format=` kwargs; ask for those in the message.
- `payment`, `authority`: supply both or neither. Mismatched presence raises `ValueError`. These are the proposal/authority objects consumed by PrismAgenticPay; this is separate from local `finance_result` checks and is not a payment execution API.
- `objective`, `hypothesis`, `causal_graph`: caller-owned PrismThinker context objects. The pipeline does not supply a missing target or causal graph merely because a passage has a number or says because. A caller causal graph is a supplied assertion, not a graph independently proved from text.
- `realization`: `"deterministic"`, `"evidence_neural"`, or `"model01"`; other values raise `ValueError`. Model01 already runs as a graph node on the ordinary path, so `"model01"` does not select a separately trained model. `"evidence_neural"` invokes an additional N0 realization result with deterministic fallback because no trained construction-ranker checkpoint is shipped. It does not force every reply producer through a new neural verifier.
- `account`: opt into the N0 full-account planning/rendering path. It can affect displayed text when no other optional agent takes precedence. It is not a general multi-record reasoning switch or a universal provenance report.
- `grade`, `child_safety`: accepted but discarded by `ask` in this checkout. Normal results explicitly report child safety off. These keywords do not enforce a safety policy.
- `session_id`: explicit context key for ranking clarification and reference resolution. Reuse it for related turns. State is also isolated by tenant, caller, source scope, and historical timestamp; it expires after 30 minutes and is not durable. Omitting it creates no shared context. `cancel` and `start over` clear both conversation stores. See the conversation documents linked above.
- `caller`: a `CallerContext` whose `tenant_id` must equal the appliance tenant. `None` means trusted, unscoped access within that tenant. A wrong type raises `TypeError`; a tenant mismatch raises `TenantNotFoundError`.
- `as_of`: optional integer timestamp passed to retrieval validity filtering. It is an advanced history selector, not a complete transactional snapshot across graph, local files, and all optional agents.

Scoped or historical turns restrict legacy deep-search, comparison, summary, and
creative agents to the current turn's authorized, time-filtered retrieval rows.
They do not expand through current-only article/tag/lexical-memory lookups. This
can reduce their coverage; it does not provide a historical snapshot of all stores.
Historical initial retrieval also skips current-only article, tag, and fact-graph
expansion. Dictionary queries and attribute retries retain `as_of` and source scope.

An application can opt into a retrieval-only retry by passing a callable
`query_rewriter(system_prompt, question)` to `Appliance`. The callable returns
JSON text such as `{"query": "requirements for sending gifts from the UK abroad"}`
or `{"query": null}`. It receives the original question text, which may contain
private user information. Use a provider the application has authorized for
that data. No provider is called when the option is unset.

For an ordinary single-turn `insufficient_evidence` result, the engine checks
one proposed query and retries with that query used solely to add evidence
candidates. It keeps the original question, caller scope, and requested
snapshot. A retry can replace the result only with an audited answer that has
source citations. Strict evidence, specialist routes, compound requests,
blocked requests and conversational sessions bypass the retry. The existing
external answer fallback remains a separate opt-in feature.

In a diagnostic replay on seven policy retrieval misses, four local Qwen prompts were compared at the same source and chunk budget. Paraphrase, action and scope, decisive-clause, and append-only vocabulary prompts all retained 17 of 19 reviewed evidence spans and recovered zero additional decisions. The append-only prompt yielded five usable variants, compared with two or three for the full rewrites. It preserved outbound direction in the overseas-gift example, but the authorized source still concerned inbound shipments. The deterministic VAT phrase entry remained the verified way to recover that case in the earlier replay.

The same question need not produce identical results across installations: model discovery, indexed data, typo vocabulary, optional modes, checkpoints, local state, and runtime versions matter. Creative selection can vary even on one installation.

## Delivery judgment

`result["judgment"]` is schema `channel-evidence-judgment-v1`. Read `outcome`
before treating `reply.text` as a fact. `answered` and `evidence_quote` name
the accepted spans in `evidence` and any join or alias premises in `supporting`.
`clarification`, `conflicting`, `unsupported`, and `blocked` leave `answer`
empty. `insufficient_evidence` leaves `answer` empty when the body was replaced
or the final check held it. An empty-retrieval abstention keeps its abstention
sentence (`judgment.verification` is `abstention`). `evidence_quote` puts the
licensed spans in `reply.text` and leaves `answer` empty. `channels` separates
a recognized question form from an enabled vector head; a prototype score there
is not a probability and not proof. `shine_final` is the grounding record for the claims that left `ask()`.
`reused_graph_verdict: true` means those claims are the licensed sentences and
the earlier grounding node already accepted them. A negation, a prefixed
claim, or an added clause does not qualify. Specialist replies record
`shine_final.role = "specialist_contract"` and `checked: true` when the
displayed text was compared with the summary, math result, or other producer
text. That flag alone is not a proof. A reason `prefixed_text_removed` or
`appended_text_removed` means an extra sentence was dropped and the licensed
body was kept. `final_text_not_in_evidence` means the body itself was not the
licensed sentence and the answer was withheld. `selector_rejected` means the
requested entity had no matching evidence, so an earlier sentence about a
different entity was not returned. On `conflicting`, read `reply.text` for
both source sentences and do not treat `answer` as a chosen value. On a Shine
hold, `reply.body` and `supported_text` are cleared with `reply.text`.
`rejected_candidate` is diagnostic and is not the answer.

A sense clarification means the stored classes name two referents, or the
question never picked one. It does not mean the name occurred in several
sentences. Resonance tags stay off unless the appliance is constructed with
`resonance_tags=True`.

## Result routing for an agent

There is no single universal `success` or `verified` flag. Read the following layers separately:

1. **Transport/access/execution:** catch typed exceptions from Python, or inspect HTTP status. Check returned `error`, `access_error`, `__partial__`, and `__node_error__` before assuming a normal result. A graph failure can return a partial dictionary without `reply`. Empty caller scope returns a non-answer dictionary with `access_error="allowed_sources_empty"`, empty `related`, and no query encoding; HTTP may still be 200.
2. **Delivery:** inspect `guard_decision`, `delivery_blocked`, `shine_enforced`, and `shine_ok`. Treat explicit holds as authoritative. Do not use debug candidates to reconstruct a withheld response.
3. **Actual response producer:** examine `reply.situation`, `reply.draft`, `model01`, `frame_result`, `math_result`, `finance_result`, and `realization_result`. Optional keys can be absent. `reply.text` is the displayed string; `answer` can be narrowed or cleared by query assessment and can differ from the displayed specialist/Model01 result. `reply.body` is not a universal verification boundary.
4. **Evidence and limitations:** inspect producer-specific status, evidence, verification scope, and unresolved questions. A quote from an unrelated paragraph is not an answer. Candidate retrieval does not prove completeness or uniqueness.
5. **Application decision:** apply your own acceptance/approval policy after these checks. Do not convert a convenient displayed YES into an automated action without validating the queried proposition and source evidence.

A minimal integration can preserve these layers without manufacturing a single safety verdict:

```python
def response_view(result):
    reply = result.get("reply") or {}
    return {
        "error": result.get("error") or result.get("access_error") or result.get("__node_error__"),
        "partial": bool(result.get("__partial__")),
        "held": bool(
            result.get("delivery_blocked")
            or result.get("shine_enforced")
            or result.get("shine_ok") is False
            or result.get("guard_decision") not in (None, "allow")
        ),
        "display_text": reply.get("text", ""),
        "base_answer": result.get("answer"),
        "base_audit_passed": result.get("audit_passed"),
        "answer_status": result.get("answer_status"),
        "judgment": result.get("judgment"),
        "shine_final": result.get("shine_final"),
        "answer_evidence": result.get("answer_evidence") or [],
        "verification_scope": result.get("verification_scope"),
        "situation": reply.get("situation"),
        "draft": reply.get("draft"),
        "frame": result.get("frame_result"),
        "finance": result.get("finance_result"),
        "math": result.get("math_result"),
        "model01": result.get("model01"),
        "realization": result.get("realization_result"),
        "gather_questions": result.get("gather_questions") or [],
    }
```

This helper only organizes data. `held=False` or `base_audit_passed=True` is not proof that a rule conclusion, draft header, or learned wording is correct.

For recognized definition, named-attribute, present-action/location, weight, and source queries, also read `answer_status`. For example, the contract handles “What is the harbor kestrel?”, “Which city is the capital of France?”, “Where does the harbor kestrel nest?”, and “How much does the harbor kestrel weigh?”. `answered` means the query-binding checks found support in the audited base answer; it does not prove source truth or general semantic correctness. `insufficient_evidence` means the recognized relation was not found in the retrieved rows; `reply.text` is then “The retrieved passages do not settle that.” or “No passage was retrieved.” `conflicting` means the attribute matcher found distinct stored values and chose neither. `evidence_quote` means a binding sentence was retrieved but was not the audited answer, so the text is a passage preview. `answer_evidence` lists the document id and sentence for that status. `retrieved_candidates` lists what retrieval returned, including rows that do not support the claim. These fields are also copied into `reply`. `audit_passed` still covers the base proposition path, not every possible reply producer. `thinker_directive` is the thinker route; in the 18 October feature demonstration every prompt, including supported answers, stayed `gather`, so `gather` is not an abstention signal.

That contract does not cover arithmetic, event frames, ranking questions, or rule questions. Those keep their own producers. A checked sentence is not replaced by a rule reader that returns verdict `NONE`. See the [latest targeted review](reviews/2026-10-19/review-9d6fbe8.md) for verified fixes and the [18 October note](answerability-evaluation-2026-10-18.md) for the earlier, narrower comparison.

`reply.situation.verdict` can be `YES`, `NO`, `CONTESTED`, `UNKNOWN`, `CAUSE`, or `NONE`. The verdict follows the modality the question asks. “Is business class forbidden?” is NO when the passages show that it is allowed, and YES when the passages state that prohibition. “Is it required?” stays `UNKNOWN` when the passages only show an allowance. A rule that says something is allowed when a condition holds does not forbid the other cases and does not add the word “only”; those cases are `UNKNOWN`. A requirement whose condition does not hold is still reported as not required by that rule. When the numeric reader returns `NONE`, a permission question can quote a stored ban or upper limit only when the sentence is about the asked action: the same verb and a shared object, or at least two shared content words. A hedge (`may not be`), a ban inside a relative clause, a single shared word, and a conditional sentence do not become a verdict. A quantity is compared only with a limit in the same unit; a lot number or date does not turn the ban check off. If a ban and a limit both match, the verdict is `CONTESTED`. Otherwise the result stays `NONE`. Its `because` values are source **sentences**, not document IDs or source URLs. The current fact-bridge path may append background statements to its evidence pool for category joins; those statements are not used as ban or limit evidence. Verify sentences against the original retrieved rows before treating them as citations. The current learned writer also lacks a candidate-verification call. See the [correctness handoff](handoff-claim-verification-review.md).

When no specialist owns the turn and the question is outside answerability, `reply.text` shows one Model01 sentence: the sentence that states a ranking when one does, otherwise the first licensed sentence. A later sentence that only shares a topic word is not displayed. `model01["text"]` can still be longer than that line. A ranking question adds one `Ranking:` section. A summary, explanation, or list keeps the checked sentence and appends its section.

`frame_result` includes `status`, `text`, `verified`, evidence/gaps, and compatibility fields. A `verified` frame result refers to that frame transformation, not universal source truth. `realization_result` has its own status, mode, construction IDs, bindings, and verification fields; its verifier still has known construction-mutation gaps.

`related` uses `chunk_id`, usually with `chunk_text`, score/category. `passages` uses `document_id`. Keep identifiers alongside the exact evidence snapshot. `brief.sources`, draft sources, and realization evidence IDs have different scopes; do not concatenate them into a supposedly exhaustive citation list without normalization.

For channel answers, `supporting_evidence` retains explicit identity premises used
to bind the question's name to the source's name. It is separate from the selected
`answer_evidence`, so an alias need not be repeated as the answer sentence.
Applicable membership and class-alias premises for a universal-rule join remain
with its quoted evidence. See [the response-case checklist](response-cases.md).

## Ingestion and lower-level calls

```python
from cpu_llm.documents import SourceDocument

document = SourceDocument("agent-notes", ("The harbor kestrel is a coastal falcon.",))
# With an existing app:
# receipt = app.ingest(document)
# ids = receipt["ids"]
```

`ingest` returns `documents`, `chunks`, `ids`, `connections`. Paragraph boundaries and normalized names determine IDs. Files opened by a reader generally use their stem; an explicitly supplied `SourceDocument` name that includes a suffix can retain that suffix in its normalized slug. Use the returned IDs and unique source names instead of reverse-engineering them.

`catalog_chunks(chunks, propositions=None, *, replace_prefix=None)` accepts `(document_id, text)` pairs and an optional dictionary of supplied EIR propositions keyed by ID, returning the chunk count. `index_chunks` is another lower-level write. Prefer `ingest` for ordinary source ingestion: directly passing strings/propositions through internal APIs is not equivalent to having the reader extract and validate every claim.

Do not let untrusted callers choose arbitrary server filesystem paths or broad replacement prefixes. The HTTP `source` form is a path on the **server**, not a client-side file upload. Paragraph bodies are an alternative to paths.

## Trusted caller scopes versus authentication

```python
from cpu_llm.access import CallerContext

caller = CallerContext.make(
    "tenant_alpha", "agent_a", ["agent-notes-p"], request_id="request-001"
)
# result = app.ask("What is the harbor kestrel?", caller=caller)
```

The scoped retrieval SQL accepts a paragraph id or a source prefix ending in `-p`, then filters before dense ranking/LIMIT. `hr-p` matches `hr-p0001` and `hr-p0001-v1700000000`. It does not match `hr-policy-p0001`. `CallerContext.make` rejects any other token, including an informal prefix such as `agent`. `allowed_sources=[]` means no reads. The trusted Python API without `caller` is unscoped; it is not equivalent to an authenticated caller with an empty scope.

Direct `ingest` uses the appliance's tenant. Authenticate and authorize writes through `Entry` or your own trusted boundary. Possession of a `CallerContext` does not prove authentication. Namespaces provide application and schema isolation under one database credential. The current source adds scoped inventory and requires admin credentials for deletion through `Entry`. See the [chunk management spec](chunk-management-spec.md).

## Authenticated HTTP service

The checked-in [OpenAPI 3.1 contract](openapi.json) documents all four POST routes,
request examples, bearer authentication and strict-policy precedence. It is a
documentation artifact: the 1.11.0 stdlib server does not serve `/openapi.json` or
Swagger UI. Unknown body fields are currently ignored; the schema documents
recommended client types without claiming full runtime schema enforcement.
For deployment prerequisites, see [database setup](development-database.md) and
[encoder caching](offline-setup.md).

Create a high-entropy bearer secret outside source control. For example, set it in `CPU_LLM_TOKEN` using your secret manager or shell. Generate the credential file from its digest without embedding the secret in the file:

```python
import json
import os
from pathlib import Path
from cpu_llm.entry import secret_sha256

credentials = {"credentials": [{
    "id": "agent_a",
    "caller_id": "agent_a",
    "tenant_id": "tenant_alpha",
    "allowed_sources": ["agent-notes-p"],
    "secret_sha256": secret_sha256(os.environ["CPU_LLM_TOKEN"]),
}]}
Path("credentials.json").write_text(json.dumps(credentials), encoding="utf-8")
```

Plaintext `secret` entries are refused. The current source reads the credential file at authentication time. Use an atomic file replacement to remove a credential or set its `revoked` field to `true`. Request authentication hashes the presented secret and compares digests using `hmac.compare_digest`. The optional `--audit-db` and `--audit-retention-days` controls record authenticated mutation attempts. See the [enterprise pilot runbook](enterprise-pilot-runbook.md).

```powershell
cpu-llm-serve --secrets credentials.json --host 127.0.0.1 --port 8765
```

Every route below is POST with a JSON object and `Authorization: Bearer <actual-secret>`. The process defaults to loopback; it has no built-in TLS, rate limiting, or production request-size/timeout policy.

- `/v1/ingest`: `{"name":"agent-notes","paragraphs":["The harbor kestrel is a coastal falcon."]}`. A server path, `{"source":"server/path/agent-notes.pdf"}`, is accepted only when the process was started with `--ingest-root`, the resolved path stays inside that directory, and every document produced from it is inside the caller's source scope. One document outside that scope refuses the whole request. Without `--ingest-root`, a path is refused and a name plus paragraphs still works. This is JSON ingestion, not multipart upload.
- `/v1/ask`: `{"message":"What is the harbor kestrel?"}`. Additional forwarded fields are exactly `discover`, `imagine`, `deep`, `math`, `finance`, `as_of`, `session_id`. `session_id` is kept for clarification and reference resolution. `grade` and `child_safety` are not forwarded. Other Python `ask` arguments are not exposed by this route; extra JSON keys are not forwarded. The route calls `Appliance.ask`, not `ask_concurrent`.
- `/v1/correct`: `document_id`, `prior_sentence`, `new_sentence`, `actor_id`, and required integer `timestamp`. Supply the exact previous wording and actual document ID. The authenticated source scope is checked.
- `/v1/delete`: `{"source":"agent-notes"}` deletes a whole source prefix, not one paragraph.
- `/v1/chunks` (current source) accepts optional `source`, `limit`, and `offset` and returns the scoped active count and a page of IDs.
- `/v1/delete-chunk` (current source) accepts `document_id` for preview and the same ID with `confirmation` for deletion. The credential must have `"role": "admin"` and access to the target. The current source also requires admin credentials for `/v1/delete`.

Example request using the standard library:

```python
import json
import os
import urllib.request

request = urllib.request.Request(
    "http://127.0.0.1:8765/v1/ask",
    data=json.dumps({"message": "What is the harbor kestrel?"}).encode("utf-8"),
    headers={
        "Authorization": "Bearer " + os.environ["CPU_LLM_TOKEN"],
        "Content-Type": "application/json",
    },
    method="POST",
)
with urllib.request.urlopen(request, timeout=60) as response:
    result = json.load(response)
print(response_view(result))
```

Run ingestion first. `response_view` is the helper above. Set a client timeout appropriate to encoder startup and the request; the service does not make every turn finish within a fixed duration.

Mapped errors return `{"error": code, "message": text}`: authentication failures use 401; source/tenant/access refusals 403; storage errors 503; caught `ValueError` requests 400. An unserved path returns 404. Unexpected exceptions are not universally wrapped into this JSON contract. `urllib` raises `HTTPError` for non-2xx responses; read its body to inspect a mapped error, and distinguish it from a timeout/connection failure.

The service caches one appliance per tenant. In the 1.11.1 patch, all HTTP requests execute serially on the serving thread, where the lazy tenant factory must construct thread-affine SQLite/graph state. Do not supply a preconstructed appliance from a different thread. Connections close after responses to prevent idle keepalive clients from holding the serial server. `/v1/ask` calls ordinary `ask`, not `ask_concurrent`; concurrent seat dispatch remains a separate Python API. The published 1.11.0 threaded server can raise SQLite thread-ownership errors across clients, including sequential requests.

## Corrections and history

```python
# Existing app and an actual returned document ID:
# receipt = app.correct(
#     document_id, prior_sentence, new_sentence,
#     actor_id="agent_a", timestamp=1792281600, caller=caller,
# )
# historical = app.ask(question, caller=caller, as_of=earlier_timestamp)
```

The timestamp is an integer Unix timestamp in seconds. The prior text must match the currently located live graph node. Replacement text must round-trip through the proposition realizer. The receipt includes `new_id`, actor/timestamp, and `prior_kept`; retain it. Reusing a correction ID/timestamp raises rather than silently replacing the correction.

The code appends a graph node and SUPERSEDES edge, retires a vector interval, and saves the new vector row. These are multiple writes without a single cross-store transaction. Do not promise atomic rollback or a complete historical snapshot; verify corrected/historical retrieval on your deployed instance, including process restart. Exact paragraph scopes may need updating for newly versioned IDs; source-level `-p` scopes include version suffixes.

`delete_source` removes vector, graph, word-index, and resonance-tag entries by source prefix. The receipt's `resonance_tags` counts are the tags and word rows removed. The PrismResonance ledger and shared word relations stay unchanged. It is distinct from a correction, is not a tombstone, and does not establish deletion from every secondary artifact or external backup. Inspect `nodes_remaining` and the returned counts. `resonance_tags` defaults to off. `Appliance(..., resonance_tags=True)` keeps the tag store. While it is on, a one-word question whose tags split into more than one sense asks `clarification.slot="sense"`. With `session_id`, the reply is a number or the shown words on that same session. Without it, no pending state is stored: restate the complete question with the intended meaning.

## Concurrent calls and capacity outcomes

`ask_concurrent(message, *, request_id=None, caller=None, thinker_factory=None, **kwargs)` runs synchronously on an assigned local seat and passes `kwargs` to `ask`. It does not itself return a Future. `thinker_factory` is an advanced/test hook; ordinary consumers should retain the default.

Successful results add `seat` and `request_id`. `other_server` means the turn was not executed on another server; arrange external routing or backpressure. `seat_failed` is a request failure, not an abstention. Failed work may require reconciliation before retrying any writes. Follow-up state and other mutable stores are still shared at the appliance level; this path is experimental rather than a blanket thread-safety guarantee.

Capacity byte accounting and remote-fabric frames are not proof of an actual distributed database or deployed worker. See the outstanding capacity findings in the handoff before relying on autoscaling decisions.

## Finance inputs

The pure `cpu_llm.finance.validate_message(message, *, forced=False)` returns `triggered`, `reasons`, `products`, `text`, and `checks`. It does not need PostgreSQL and does not initialize an appliance. Inspect each check's `completed`, `verdict`, and limitation fields where provided; dispatcher-level `triggered=True` does not mean the input was valid or accepted.

Product inputs can be labeled lines or JSON embedded in the message. A JSON form can use a `product` field or nested `refundproof`, `ledgercovenant`, and `ledgerlock` sections. Do not turn numeric strings into binary floats before passing them to the validators. Labeled values remain text.

- RefundProof: supplied vendor/invoice/tax/evidence/rule/approval data; no external registration, filing, recovery, or human approval is performed by this library call.
- LedgerCovenant: supplied figures, precedence, thresholds, and relevant provisions; an absent or ambiguous figure is not filled from external records.
- Ledgerlock: supported document type, document text, field ID/value/confidence, and character offsets. For `Wages 84210.00`, the matching span is `[6:14]`. The digest is SHA-256 of the decision data, not an Ed25519 signature or proof that the underlying document is authentic.

Canonical behavior and concrete valid/invalid inputs are in [test_finance.py](../tests/test_finance.py) and the corresponding [finance modules](../src/cpu_llm/finance/). User-visible financial conclusions need their domain-specific review; this interface describes local validation, not an external authority decision.

## Validation and troubleshooting

The complete suite requires the PostgreSQL service, cached/downloadable encoder assets, writable temporary storage, and for service tests permission to bind a local port. Optional fact-bridge model tests may skip or run according to installed checkpoints.

The October 25 join/response review ran the complete suite against isolated
PostgreSQL 18.1/pgvector: **420 passed, 2 optional checkpoint tests skipped**, with
no exclusions or deselections. See the [validation record](reviews/2026-10-25/join-review.md)
and full transcript. The earlier documentation-only selection with database
connection failures is historical and is superseded for this checkout.

Common distinctions:

- Constructor/database error: infrastructure or permission failure, not a semantic unknown answer.
- Empty `related`: no candidates in the selected tenant/scope, not proof no such fact exists anywhere.
- `needs_evidence_propositions`: retrieved text lacks a supported stored proposition; a quote can still be displayed.
- Wrong namespace or working directory: the CLI and Python instance may be reading different tenant/cache state.
- Unexpected local-model load: inspect `FACTBRIDGE_MODELS` and the package-root model directories. An invalid override does not disable lookup of later fallback locations.
- Missing dependency/checkpoint on automatic ML fallback: a deployment provisioning issue; setting `realization="deterministic"` is not currently a reliable disable switch for that separate path.
- Rejected output: retain the returned non-answer/hold. Do not retry by stripping safety fields or changing a failed verification flag.

See [the review handoff](handoff-claim-verification-review.md) for specific unresolved correctness defects. Documentation should identify them rather than imply they were repaired by changing the README.

## Strict evidence option

Default built-in social turns have `answer_status="conversation"` and no
document evidence. Strict policy v3 explicitly types them as built-in policy
responses; disable them with `small_talk=False` or service `--no-small-talk`
when only evidence/calculation/nonanswer envelopes are desired. Mixed greeting
and factual requests preserve their substantive content. See
[the conversation contract](conversation-spec.md).

For source-quotation-only responses, pass `strict_evidence=True` to `ask`, send
`X-CPU-LLM-Evidence-Mode: strict`, or put `[strict-evidence]` on the first prompt
line. An appliance constructor flag or `cpu-llm-serve --strict-evidence` enforces
the policy for all requests. See [the versioned contract](strict-evidence-spec.md)
for supported source/question templates, result statuses and limitations.
This disables learned answer generation; it does not establish medical truth.
The strict evidence policy includes bounded multi-question requests,
recorded within-batch references, explicit one-hop evidence joins, direct-fact
overviews and exact arithmetic. New statuses include `derived_calculation`,
`partial` and `completed`; inspect individual `task_results`. Historical version
1 contracts are preserved in the Git history. No clinical decision approval is
implied by either version.

### Optional external LLM fallback

The Python API defaults to CPU-LLM's evidence pipeline. To allow an external model to handle eligible unsupported requests, configure an `ExternalLLMFallback` on the appliance.

```python
import os

from cpu_llm.external_fallback import ExternalLLMFallback
from cpu_llm.pipeline import Appliance


def open_appliance(provider_generate):
    # The application supplies a synchronous (prompt, bearer_token) -> str adapter.
    fallback = ExternalLLMFallback(
        generate=provider_generate,
        enabled=True,
        api_key=os.getenv("MY_PROVIDER_API_KEY"),
    )
    return Appliance(external_llm_fallback=fallback)
```

For workload identity, supply `oidc_access_token` instead of `api_key`. This callback must obtain a current access token accepted by the provider through the application's identity client. Missing credentials and provider errors preserve CPU-LLM's original response. The provider adapter should raise on authentication failure and enforce its own timeout.

The node only handles guard-approved, unsupported, standalone requests. Strict Evidence Mode, clarification, insufficient evidence, batches, session turns, and specialist workflows stay on their existing paths. The adapter receives the original prompt and credential. CPU-LLM does not attach retrieved passages or session history. Successful external replies carry `external_unverified`, empty evidence, and a visible verification notice.
