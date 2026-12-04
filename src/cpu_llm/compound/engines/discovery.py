"""Discovery engines for the meta-orchestrator (Designs 03, 04 and 05).

* ``discovery.synthesis`` - Discovery Synthesis over the run's frozen authorized
  snapshot. When the operator enables external intelligence and the tenant allows
  disclosure, leading seeds are packaged and investigated externally (Design 04)
  and validated external proposals join the hypothesis graph; otherwise the run is
  CPU-only and makes zero external calls.
* ``discovery.bridge`` - diagnostic-driven query repair when Frontier stalls.

Both read the same snapshot as every other node, refuse strict mode (manifest
``strict_compatible=False``) and never write to the index.
"""

from __future__ import annotations

import time
from typing import Any

from cpu_llm.compound.domains import IntelligenceDomain as D
from cpu_llm.compound.engines.cpu_nodes import legacy_receipt
from cpu_llm.compound.policy import Feature
from cpu_llm.compound.registry import Engine, manifest


def _topic(task) -> str:
    data = task.typed_input
    return str(data.get("topic") or data.get("seed") or data.get("query") or "").strip()[:240]


def _response(status: str, text: str, hypotheses: list[dict], **extra: Any) -> dict[str, Any]:
    return dict(status=status, answer_status=status, reply=dict(text=text, body=text), answer_evidence=[],
                compound_hypotheses=[dict(text=h["text"], premises=h.get("premises") or []) for h in hypotheses],
                judgment=dict(outcome=status, complete=not extra.get("incomplete", False)), **extra)


def _hybrid_gateway(ctx, run):
    options = getattr(run, "hybrid", None)
    if not options or ctx.strict:
        return None
    from cpu_llm.compound.hybrid import ExternalGateway
    gateway = ExternalGateway(ctx, run, options)
    return gateway if gateway.available()[0] else None


class SynthesisEngine(Engine):
    manifest = manifest(
        "discovery.synthesis", "1.0.0", D.DISCOVERY, ["discovery_synthesis"],
        "Evolves Frontier and Invention candidates over one snapshot: recombination, alternative mechanisms, "
        "competing explanations, contradiction gates, Deepen checks, corpus novelty and diversity ranking.",
        produces=["unverified_hypothesis"], hypothesis=True, feature=Feature.DISCOVERY_SYNTHESIS,
        verification="composition_and_contradiction_gates", priority=46, estimated_latency_ms=15000,
        limitations=["Corpus-level lexical novelty only", "Never promoted or indexed",
                     "Scores are provisional rankings, not probabilities"])

    def run(self, ctx, task, run):
        from cpu_llm.compound.discovery.synthesis import run_synthesis
        started = time.perf_counter()
        snapshot = run.snapshot(ctx)
        topic = _topic(task)
        options = dict(task.typed_input.get("options") or {})
        external_receipts: dict[str, Any] = dict(status="cpu_only")
        seeds = None
        gateway = _hybrid_gateway(ctx, run)
        if gateway is not None:
            seeds, external_receipts = _investigate(ctx, run, gateway, topic, snapshot, options)
        result = run_synthesis(topic, snapshot.rows, options=options, app=run.app, seeds=seeds,
                               cancel=run.budget.token, run_id=f"syn-{ctx.request_id}-{task.task_id}")
        result["external"] = external_receipts
        status = result["status"]
        response = _response(status, result["report"], result["hypotheses"], discovery_synthesis=result,
                             incomplete=result["incomplete"])
        return legacy_receipt(task, self.manifest.version, response, ctx=ctx, started=started)


def _investigate(ctx, run, gateway, topic, snapshot, options):
    """Design 04: CPU seeds first, then one bounded external branch per leading seed."""
    from cpu_llm.compound.claims import ClaimVerifier
    from cpu_llm.compound.discovery.candidates import frontier_candidates, invention_candidates
    from cpu_llm.compound.discovery.seed import build_package, investigate
    seeds, receipts = [], {}
    found, receipts["frontier"] = frontier_candidates(topic, snapshot.rows)
    seeds.extend(found)
    found, receipts["invention"] = invention_candidates(run.app, topic, snapshot.rows)
    seeds.extend(found)
    # Packages carry a content-derived run id: the provider never sees internal request ids, and replay is exact.
    from cpu_llm.compound.schemas import digest
    seed_run = "seedrun-" + digest([getattr(snapshot, "snapshot_id", ""), topic], length=16)
    packages = [build_package(c, snapshot, objective=topic, run_id=seed_run) for c in seeds]
    limit = int(options.get("external_calls", 6))
    outcome = investigate(packages, gateway, ClaimVerifier(snapshot),
                          limits=dict(max_calls=limit, max_concurrent=min(4, int(run.budget.limits.get("max_parallel", 2)))),
                          cancel=run.budget.token)
    children = outcome.pop("children")
    outcome["packages"] = [p.public() for p in packages[:limit]]
    outcome["producers"] = receipts
    return seeds + children, outcome


class BridgeEngine(Engine):
    manifest = manifest(
        "discovery.bridge", "1.0.0", D.DISCOVERY, ["discovery_repair"],
        "Diagnoses why Frontier found too few candidates and retries with validated, objective-preserving "
        "query repairs from the authorized vocabulary.",
        produces=["unverified_hypothesis"], hypothesis=True, feature=Feature.ADAPTIVE_BRIDGE,
        verification="objective_and_drift_validation", priority=47, estimated_latency_ms=20000,
        limitations=["Deterministic repair uses snapshot vocabulary only", "Never invents premises"])

    def run(self, ctx, task, run):
        from cpu_llm.compound.discovery.bridge import run_bridge
        started = time.perf_counter()
        snapshot = run.snapshot(ctx)
        topic = _topic(task)
        planner = None
        gateway = _hybrid_gateway(ctx, run)
        if gateway is not None:
            planner = _planner(gateway, topic)
        result = run_bridge(topic, snapshot.rows, node="frontier", app=run.app, planner=planner,
                            cancel=run.budget.token)
        hypotheses = [c for c in result["candidates"]]
        status = "hypotheses" if result["recovered"] and hypotheses else (
            "insufficient_evidence" if not hypotheses else "shortage")
        lines = [f"Adaptive discovery bridge: {result['original']['classification']} on the original query; "
                 f"stop reason {result['stop_reason']}."]
        for attempt in result["attempts"][1:]:
            lines.append(f"- Retried '{attempt['query']}' ({attempt['strategy']}, {attempt['source']}): "
                         f"{attempt['returned']} candidates.")
        for h in hypotheses[:10]:
            lines.append(f"[UNVERIFIED_HYPOTHESIS] {h['text']} (query: {h['query_lineage']['query']})")
        if result["source_request"]:
            lines.append(result["source_request"]["instruction"] + " Terms: "
                         + ", ".join(result["source_request"]["terms"]) + ".")
        # Frontier found nothing on the topic even after repair: reach conceptually with the reasoning nodes.
        if status == "insufficient_evidence" and hasattr(run.app, "reasoning_recovery"):
            recovery = run.app.reasoning_recovery(topic, rows=snapshot.rows)
            result["reasoning_recovery"] = recovery
            recovered = recovery.get("leads") or []
            if recovered:
                lines.append(f"Conceptual recovery (advisory, reasoning nodes {', '.join(recovery['nodes_used'])}): "
                             f"{len(recovered)} graded leads from near-topic evidence. Not verified; not promoted.")
                for lead in recovered[:5]:
                    lines.append(f"[UNVERIFIED_HYPOTHESIS] {lead['text']} "
                                 f"(belief {lead['ensemble']['evidential_belief']:.2f})")
        response = _response(status, "\n".join(lines), hypotheses, discovery_bridge=result)
        return legacy_receipt(task, self.manifest.version, response, ctx=ctx, started=started)


def _planner(gateway, objective):
    from cpu_llm.compound.providers import ProviderRequest

    adapters = gateway.select("query_planner", gateway.options.get("providers", []))
    if not adapters:
        return None
    adapter = adapters[0]

    def plan(diagnostic):
        request = ProviderRequest(
            purpose="query_repair", response_schema="query-repair-v1", max_tokens_in=600,
            system=("You repair search queries for CPU-LLM's discovery engines. Keep the user's objective unchanged. "
                    "Propose at most three short queries using terms likely to appear in the user's sources. "
                    "Missing evidence needs new sources, not invented premises. Return JSON {\"proposals\": [{"
                    "\"query_id\", \"parent_attempt_id\", \"target_node\", \"query_text\", \"repair_strategy\", "
                    "\"rationale\", \"expected_new_coverage\", \"assumptions\", \"required_sources\"}]}."),
            task=dict(objective=objective, diagnostic=diagnostic.public()))
        result = gateway.call(adapter, request)
        if result.status != "ok" or not isinstance(result.data, dict):
            return []
        proposals = result.data.get("proposals")
        return list(proposals)[:3] if isinstance(proposals, list) else []
    return plan


def register_discovery_engines(registry) -> None:
    for engine in (SynthesisEngine(), BridgeEngine()):
        if not registry.has(engine.manifest.capability_id):
            registry.register(engine)
