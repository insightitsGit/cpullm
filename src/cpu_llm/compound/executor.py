"""Bounded execution of the plan DAG (Design 01 section 5, steps 3 and 6).

* Each round executes the ready tasks; independent, concurrency-safe engines run in
  parallel (bounded by ``max_parallel``), everything else runs sequentially.
* Receipts are merged in stable task order, never completion order.
* Every engine call is charged against the shared budget *before* it starts.
* Follow-up tasks are scheduled only for a specific gap, deduplicated by task
  fingerprint, and stop when no progress is possible.
* Errors become receipts; a failing engine never takes down the run, and messages
  are scrubbed of secrets before they are recorded.
"""

from __future__ import annotations

import concurrent.futures as futures
import time
from typing import Any

from cpu_llm.compound.budget import BudgetExceeded, Cancelled
from cpu_llm.compound.schemas import NodeReceipt, ReceiptStatus, TaskEnvelope, failure_receipt


def _call(task: TaskEnvelope, ctx, run) -> NodeReceipt:
    engine = run.registry.get(task.capability_id)
    version = engine.manifest.version
    try:
        run.budget.token.check()
    except Cancelled as exc:
        return failure_receipt(task, version, ReceiptStatus.CANCELLED, "cancelled", str(exc))
    cache_key = None
    if engine.manifest.cacheable:
        from cpu_llm.compound.schemas import digest
        cache_key = digest([ctx.scope_key, task.capability_id, version, task.fingerprint])
        cached = run.services.cache.get(cache_key)
        if cached is not None:
            run.event("cache_hit", task_id=task.task_id)
            receipt = NodeReceipt(**{**{k: getattr(cached, k) for k in cached.__dataclass_fields__},
                                     "task_id": task.task_id})
            receipt.usage = dict(receipt.usage, cached=True)
            return receipt
    try:
        run.budget.charge("node_calls")
    except BudgetExceeded as exc:
        return failure_receipt(task, version, ReceiptStatus.BUDGET_EXHAUSTED, "budget:" + exc.resource, str(exc))
    started = time.perf_counter()
    try:
        receipt = engine.run(ctx, task, run)
    except Cancelled as exc:
        return failure_receipt(task, version, ReceiptStatus.CANCELLED, "cancelled", str(exc))
    except BudgetExceeded as exc:
        return failure_receipt(task, version, ReceiptStatus.BUDGET_EXHAUSTED, "budget:" + exc.resource, str(exc))
    except Exception as exc:  # an engine failure is a receipt, not a crash
        message = run.services.redactor.scrub(f"{type(exc).__name__}: {exc}")[:300]
        return failure_receipt(task, version, ReceiptStatus.FAILED, "engine_error", message,
                               duration_ms=round((time.perf_counter() - started) * 1000, 2))
    if not isinstance(receipt, NodeReceipt):
        return failure_receipt(task, version, ReceiptStatus.FAILED, "invalid_receipt", "engine returned no receipt")
    if receipt.task_id != task.task_id or receipt.capability_id != task.capability_id:
        return failure_receipt(task, version, ReceiptStatus.FAILED, "invalid_receipt", "receipt is not bound to task")
    if cache_key is not None and receipt.status is ReceiptStatus.OK:
        run.services.cache.put(cache_key, receipt)
    return receipt


def _run_batch(batch: list[TaskEnvelope], ctx, run) -> dict[str, NodeReceipt]:
    results: dict[str, NodeReceipt] = {}
    parallel = [t for t in batch if run.registry.get(t.capability_id).manifest.concurrency_safe]
    serial = [t for t in batch if t not in parallel]
    workers = int(run.budget.limits.get("max_parallel", 1))
    if len(parallel) > 1 and workers > 1:
        pool = futures.ThreadPoolExecutor(max_workers=min(workers, len(parallel)),
                                          thread_name_prefix="compound")
        try:
            submitted = {pool.submit(_call, t, ctx, run): t for t in parallel}
            done, pending = futures.wait(submitted, timeout=run.budget.token.remaining())
            for future in done:
                task = submitted[future]
                results[task.task_id] = future.result()
            for future in pending:
                task = submitted[future]
                future.cancel()
                results[task.task_id] = failure_receipt(task, run.registry.get(task.capability_id).manifest.version,
                                                        ReceiptStatus.TIMED_OUT, "deadline", "deadline reached")
            if pending:
                run.budget.token.cancel("deadline")
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
    else:
        serial = parallel + serial
    for task in sorted(serial, key=lambda t: (t.priority, t.task_id)):
        results[task.task_id] = _call(task, ctx, run)
    return results


def execute(tasks: list[TaskEnvelope], ctx, run, *, follow_up=None) -> tuple[dict[str, NodeReceipt], list[TaskEnvelope], str]:
    """Run the DAG in rounds. Returns receipts, every executed task (plan + follow-ups) and the stop reason."""
    pending = sorted(tasks, key=lambda t: (t.priority, t.task_id))
    executed: list[TaskEnvelope] = []
    receipts: dict[str, NodeReceipt] = {}
    seen = {t.fingerprint for t in pending}
    stop = "completed"
    while pending:
        if run.budget.token.cancelled:
            stop = run.budget.token.reason or "cancelled"
            break
        finished = set(receipts)
        known = finished | {t.task_id for t in pending}
        ready = [t for t in pending if all(d in finished or d not in known for d in t.dependencies)]
        if not ready:
            stop = "dependency_cycle"
            break
        try:
            run.budget.charge("rounds")
        except BudgetExceeded:
            stop = "budget:rounds"
            break
        run.event("round", tasks=[t.task_id for t in ready])
        batch = _run_batch(ready, ctx, run)
        for task in ready:
            pending.remove(task)
            executed.append(task)
            receipts[task.task_id] = batch[task.task_id]
            run.ledger.extend(batch[task.task_id].claims)
            run.event("receipt", **batch[task.task_id].summary())
        if any(r.status is ReceiptStatus.BUDGET_EXHAUSTED for r in batch.values()):
            stop = next(r.stop_reason for r in batch.values() if r.status is ReceiptStatus.BUDGET_EXHAUSTED)
        added = 0
        if follow_up is not None and not run.budget.token.cancelled:
            for task in follow_up(ready, batch, ctx, run):
                if task.fingerprint in seen:
                    run.event("follow_up_rejected", task_id=task.task_id, reason="repeated identical work")
                    continue
                seen.add(task.fingerprint)
                pending.append(task)
                added += 1
                run.event("follow_up", task_id=task.task_id, parent_id=task.parent_id, goal=task.goal)
        pending.sort(key=lambda t: (t.priority, t.task_id))
        if stop.startswith("budget:"):
            break
    if pending and stop == "completed":
        stop = run.budget.token.reason or "incomplete"
    for task in pending:   # every planned item is accounted for
        manifest_version = run.registry.get(task.capability_id).manifest.version
        receipts[task.task_id] = failure_receipt(
            task, manifest_version,
            ReceiptStatus.BUDGET_EXHAUSTED if stop.startswith("budget:") else ReceiptStatus.CANCELLED,
            stop, "not executed before the run stopped")
        executed.append(task)
    return receipts, executed, stop


def follow_up_policy(ready: list[TaskEnvelope], receipts: dict[str, NodeReceipt], ctx, run) -> list[TaskEnvelope]:
    """Targeted, deterministic follow-ups. Only a specific, resolvable gap schedules work."""
    tasks: list[TaskEnvelope] = []
    deepen_top = int(run.options.get("deepen_top", 2 if ctx.mode == "research" else 0))
    for task in ready:
        receipt = receipts[task.task_id]
        if ctx.strict:
            continue
        # 1. Missing evidence: one deeper authorized retrieval, then abstain.
        if task.capability_id == "core.answer" and receipt.answer_status in ("insufficient_evidence", "unsupported") \
                and not task.typed_input.get("deep") and receipt.status is not ReceiptStatus.BLOCKED:
            tasks.append(TaskEnvelope(task_id=task.task_id + ".deep", capability_id="core.answer", goal="deep_retrieval",
                                      typed_input=dict(task.typed_input, deep=True), parent_id=task.task_id,
                                      priority=task.priority, origin="follow_up", policy_ref=task.policy_ref))
        # 2. Research: Deepen the leading Frontier candidates (full candidate objects, never re-parsed text).
        if task.capability_id == "discovery.frontier" and deepen_top > 0 and run.registry.has("discovery.deepen"):
            policy = run.services.policies.get(ctx.tenant_id)
            manifest = run.registry.get("discovery.deepen").manifest
            if not run.registry.authorize(manifest, policy=policy, flags=run.services.flags, strict=ctx.strict,
                                          caller_roles=ctx.roles):
                continue
            for rank, item in enumerate((receipt.typed_output.get("hypotheses") or [])[:deepen_top], 1):
                tasks.append(TaskEnvelope(
                    task_id=f"{task.task_id}.deepen{rank}", capability_id="discovery.deepen", goal="deepen",
                    typed_input=dict(query=f"Deepen: {item['text']}", hypothesis=item, intent="deepen"),
                    parent_id=task.task_id, priority=manifest.priority, origin="follow_up",
                    policy_ref=task.policy_ref))
        # 3. Research: a Frontier shortage, or a result that drifted off the topic, is diagnosed and repaired by the
        #    Adaptive Discovery Bridge.
        drifted = bool((receipt.typed_output.get("topic_match") or {}).get("drift_warning"))
        if task.capability_id == "discovery.frontier" and ctx.mode == "research" \
                and (receipt.answer_status in ("shortage", "insufficient_evidence") or drifted) \
                and run.registry.has("discovery.bridge"):
            policy = run.services.policies.get(ctx.tenant_id)
            manifest = run.registry.get("discovery.bridge").manifest
            if run.registry.authorize(manifest, policy=policy, flags=run.services.flags, strict=ctx.strict,
                                      caller_roles=ctx.roles):
                tasks.append(TaskEnvelope(
                    task_id=f"{task.task_id}.bridge", capability_id="discovery.bridge", goal="discovery_repair",
                    typed_input=dict(task.typed_input, intent="discovery_repair"), parent_id=task.task_id,
                    priority=manifest.priority, origin="follow_up", policy_ref=task.policy_ref))
        # 4. The orchestrator decides on Discovery Synthesis (no prompt prefix needed): enough Frontier seeds in
        #    research mode or for a research request, or always when the caller asks. Never under strict mode.
        if task.capability_id == "discovery.frontier" and receipt.answer_status == "hypotheses" \
                and _wants_synthesis(task, receipt, ctx, run) and run.registry.has("discovery.synthesis"):
            policy = run.services.policies.get(ctx.tenant_id)
            manifest = run.registry.get("discovery.synthesis").manifest
            if run.registry.authorize(manifest, policy=policy, flags=run.services.flags, strict=ctx.strict,
                                      caller_roles=ctx.roles):
                run.event("decision", decision="discovery_synthesis", parent=task.task_id,
                          seeds=len(receipt.typed_output.get("hypotheses") or []))
                tasks.append(TaskEnvelope(
                    task_id=f"{task.task_id}.synthesis", capability_id="discovery.synthesis",
                    goal="discovery_synthesis",
                    typed_input=dict(topic=task.typed_input.get("topic") or task.typed_input.get("query"),
                                     query=task.typed_input.get("query"), intent="discovery_synthesis"),
                    parent_id=task.task_id, priority=manifest.priority, origin="follow_up",
                    policy_ref=task.policy_ref))
    return tasks


SYNTHESIS_MIN_SEEDS = 2


def _wants_synthesis(task, receipt, ctx, run) -> bool:
    policy = run.options.get("synthesis", "auto")
    if policy == "never":
        return False
    if any(t == "discovery_synthesis" for t in run.intents):   # already planned explicitly
        return False
    seeds = len(receipt.typed_output.get("hypotheses") or [])
    if policy == "always":
        return seeds >= 1
    research = ctx.mode == "research" or task.typed_input.get("intent") == "research" or "research" in run.intents
    return research and seeds >= SYNTHESIS_MIN_SEEDS
