"""Derive engines for the meta-orchestrator.

``symbolic.derive`` runs the CPU Derive node (cited, checked derivations). ``symbolic.llm_derive`` adds one
bounded external step through the run's ``ExternalGateway``: a model proposes lemmas and formal restatements in
the Derive grammar, and Derive checks every one (``cpu_llm.derive_assist``). Without hybrid options, in strict
mode, or when the tenant's disclosure policy refuses, it runs exactly the CPU path. Claims:

- a derivation of the problem itself is ``derived`` with a replayable proof id;
- a derived proposal is ``derived`` as itself (its own text), never as the problem;
- a refuted problem is ``contradicted``;
- proposals that were not derived become ``external_unverified`` hypotheses; refuted proposals are reported, not
  claimed.
"""
from __future__ import annotations

import time
from typing import Any

from cpu_llm.compound.domains import IntelligenceDomain as D
from cpu_llm.compound.ledger import FORMAL_SCOPE
from cpu_llm.compound.policy import Feature
from cpu_llm.compound.registry import Engine, manifest
from cpu_llm.compound.schemas import (Claim, EpistemicStatus, NodeReceipt, Provenance, ReceiptStatus, digest)

_ANSWER = {'derived': 'derived_inference', 'refuted': 'contradicted', 'needs_clarification': 'needs_clarification',
           'derived_approximate': 'computed_approximate', 'open_problem': 'partial', 'lemmas_derived': 'partial',
           'unresolved': 'partial', 'incomplete': 'partial'}
_RECEIPT = {'needs_clarification': ReceiptStatus.INCOMPLETE, 'partial': ReceiptStatus.INCOMPLETE}


def _problem(task) -> str:
    return str(task.typed_input.get('problem') or task.typed_input.get('query') or '').strip()


def _receipt(engine, ctx, task, assisted: dict, started: float) -> NodeReceipt:
    from cpu_llm.derive_assist import format_assist
    status = assisted['status']
    answer = _ANSWER.get(status, 'partial')
    prov = Provenance(origin=task.capability_id, origin_version=engine.manifest.version, task_id=task.task_id,
                      snapshot_id=ctx.snapshot_id)
    text = format_assist(assisted)
    claims: list[Claim] = []
    direct = assisted['direct']
    if status == 'derived':
        claims.append(Claim(text=f"Derived: {assisted['problem']}", status=EpistemicStatus.DERIVED, provenance=prov, scope=FORMAL_SCOPE,
                            conditions=tuple(direct.get('assumptions') or ()),
                            proof_ids=('derive:' + digest([assisted['problem'], direct.get('steps')], length=16),)))
    elif status == 'refuted':
        claims.append(Claim(text=f"Refuted: {assisted['problem']}", status=EpistemicStatus.CONTRADICTED,
                            provenance=prov, polarity='negative', scope=FORMAL_SCOPE,
                            proof_ids=('derive:' + digest([assisted['problem'], direct.get('counterexample')],
                                                          length=16),)))
    for item in assisted['proposals']:
        if item['status'] == 'derived':
            claims.append(Claim(text=f"Derived lemma: {item['statement']}", status=EpistemicStatus.DERIVED,
                                provenance=prov, scope=FORMAL_SCOPE, conditions=tuple(item.get('assumptions') or ()),
                                proof_ids=('derive:' + digest([item['statement'], item['rules']], length=16),)))
        elif item['status'] == 'computed':
            claims.append(Claim(text=f"Computed, for this range only: {item['reason']}",
                                status=EpistemicStatus.COMPUTED_VERIFIED, provenance=prov, scope=FORMAL_SCOPE,
                                conditions=(f"only the integers in {item['statement']}",),
                                proof_ids=('probe:' + digest([item['probe']], length=16),)))
        elif item['status'] == 'counterexample':
            claims.append(Claim(text=f"Counterexample computed, needs independent review: {item['reason']}",
                                status=EpistemicStatus.REVIEW_REQUIRED, provenance=prov, scope=FORMAL_SCOPE))
        elif item['status'] != 'refuted':
            claims.append(Claim(text=f"Proposed, not derived: {item['statement']}",
                                status=EpistemicStatus.EXTERNAL_UNVERIFIED, provenance=prov, modality='hypothetical',
                                scope=FORMAL_SCOPE))
    response = dict(status=answer, answer_status=answer, reply=dict(text=text, body=text, answer_status=answer),
                    answer_evidence=[], derive=assisted,
                    judgment=dict(outcome=answer, complete=status in ('derived', 'refuted')))
    receipt = NodeReceipt(task_id=task.task_id, capability_id=task.capability_id,
                          capability_version=engine.manifest.version,
                          status=_RECEIPT.get(answer, ReceiptStatus.OK), answer_status=answer, text=text,
                          claims=claims, duration_ms=round((time.perf_counter() - started) * 1000, 2),
                          complete=status in ('derived', 'refuted'), _legacy=response)
    receipt.typed_output['derive'] = dict(status=status, open_problem=assisted.get('open_problem'),
                                          external=assisted.get('external'),
                                          proposals=len(assisted['proposals']),
                                          derived=sum(p['status'] == 'derived' for p in assisted['proposals']),
                                          false_proposals_caught=assisted['false_proposals_caught'],
                                          caught_by_math_node=assisted.get('caught_by_math_node', 0),
                                          computations=assisted.get('computations', 0),
                                          kb_coverage=assisted['kb_coverage'])
    receipt.assumptions = list(direct.get('assumptions') or [])
    if status == 'open_problem':
        receipt.uncertainty = 'a known open problem; only the listed statements were checked'
    return receipt


class DeriveEngine(Engine):
    manifest = manifest(
        "symbolic.derive", "1.0.0", D.SYMBOLIC, ["derive"],
        "Cited, checked derivations: identities, divisibility and parity (residues, factoring), sums, "
        "explanations. Refutes false statements with a counterexample.",
        produces=["derived", "contradicted", "computed_approximate"], verification="checked_derivation",
        limitations=["Derive grammar only", "Bounded search", "Open problems are never marked derived"],
        failure_codes=("needs_clarification", "incomplete"), priority=20, cacheable=True,
        estimated_latency_ms=4000)

    def run(self, ctx, task, run) -> NodeReceipt:
        from cpu_llm.derive_assist import assist
        started = time.perf_counter()
        return _receipt(self, ctx, task, assist(_problem(task), None), started)


class LLMDeriveEngine(Engine):
    """Derive with an external proposer. Planned ahead of the CPU engine when external intelligence is on."""

    manifest = manifest(
        "symbolic.llm_derive", "1.0.0", D.SYMBOLIC, ["derive"],
        "Derive first; when it does not settle the problem, an external model proposes lemmas, formal "
        "restatements and bounded computations. The Math node runs the computations and screens each statement "
        "at small integers; Derive proves the survivors. The model's labels are never trusted.",
        produces=["derived", "contradicted", "computed_verified", "external_unverified"],
        verification="checked_derivation",
        limitations=["The problem is derived only by Derive itself", "At most three proposal rounds",
                     "Computations are evidence for their range only",
                     "Open problems are never marked derived"],
        failure_codes=("needs_clarification", "incomplete", "denied", "budget"), priority=19, external=True,
        hypothesis=True, feature=Feature.EXTERNAL_INTELLIGENCE, estimated_latency_ms=20000)

    def run(self, ctx, task, run) -> NodeReceipt:
        from cpu_llm.compound.engines.discovery import _hybrid_gateway
        from cpu_llm.derive_assist import assist
        started = time.perf_counter()
        gateway = _hybrid_gateway(ctx, run)
        calls: list[dict[str, Any]] = []
        propose = None if gateway is None else _proposer(gateway, calls)
        assisted = assist(_problem(task), propose)
        assisted['external_calls'] = calls
        if gateway is None:
            assisted['external'] = 'cpu_only' if assisted['external'] != 'not_needed' else 'not_needed'
        return _receipt(self, ctx, task, assisted, started)


def _proposer(gateway, calls: list):
    from cpu_llm.compound.providers import ProviderRequest
    from cpu_llm.derive_assist import SYSTEM

    adapters = gateway.select("math_reformulator", gateway.options.get("providers", []))
    if not adapters:
        return None
    adapter = adapters[0]

    def propose(task: dict) -> dict | None:
        request = ProviderRequest(purpose="derive_reformulation", system=SYSTEM, task=task,
                                  response_schema="derive-proposals-v1", max_tokens_in=1500)
        result = gateway.call(adapter, request)
        calls.append(dict(provider_id=adapter.config.provider_id, status=result.status,
                          round=task.get('round')))
        return result.data if result.status == "ok" and isinstance(result.data, dict) else None
    return propose


def register_derive_engines(registry) -> None:
    for engine in (DeriveEngine(), LLMDeriveEngine()):
        if not registry.has(engine.manifest.capability_id):
            registry.register(engine)
