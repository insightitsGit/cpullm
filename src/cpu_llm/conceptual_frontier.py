"""Bounded, source-cited analogy → abduction → argumentation pilot."""
from collections import defaultdict
from dataclasses import dataclass
import re
from time import monotonic

import numpy as np

from cpu_llm.cycle_exploration import Budget, StopSearch
from cpu_llm.frontier import FrontierLimits, build_graph, term_key
from cpu_llm.grammar_logic import build_blueprint
from cpu_llm.query_dictionary import interpret_prompt
from cpu_llm.reasoning.registry import get


@dataclass(frozen=True)
class StructuralMapping:
    source_subject: str
    source_object: str
    target_subject: str
    target_object: str
    relation: str
    premise_ids: tuple[str, str]
    alignment: float


def conceptual_target(query):
    if "?" not in query:
        return query.strip()
    blueprint = build_blueprint(query, interpret_prompt(query)["phrase_masks"])
    if not blueprint:
        return None
    obj = blueprint["object"]
    return re.sub(r"^(?:(?:for|to|on|about|the|a|an)\s+)+", "", obj, flags=re.I).strip() or None


def snapshot_advisory(topic, rows, pipeline, *, max_seconds=3):
    """Run an independent, bounded advisory pass over an already authorized snapshot."""
    from cpu_llm.reasoning_recovery import dense_encoder

    target = conceptual_target(topic)
    if not target or not callable(getattr(pipeline, "encode_texts", None)):
        return {"status": "skipped", "stop_reason": "no_target_concept" if not target else "no_encoder",
                "claim_status": "UNVERIFIED_HYPOTHESIS", "promotion": "blocked",
                "index_write": False, "candidates": []}
    return run_pilot(target, rows[:24], dense_encoder(pipeline),
                     limits=FrontierLimits(max_candidates=256, max_edges=128, max_results=5,
                                           min_results=1, max_seconds=max_seconds))


def run_pilot(topic, rows, encode, *, limits):
    base = {"schema": "conceptual-frontier-v1", "topic": topic, "claim_status": "UNVERIFIED_HYPOTHESIS",
            "promotion": "blocked", "index_write": False, "candidates": [], "rotations": []}
    if not rows:
        return {**base, "status": "insufficient_evidence", "stop_reason": "no_evidence"}
    budget = Budget(limits, clock=monotonic)
    budget.counters = dict(rounds=0, candidates=0, edges=0, bytes=0)
    graph = build_graph(rows, budget)
    target = term_key(topic)
    edges = sorted((edge for edge in graph.edges.values() if edge.proofs), key=lambda edge: edge.id)
    by_kind = defaultdict(list)
    existing = set()
    for edge in edges:
        by_kind[edge.kind].append(edge)
        existing.add((edge.subject_key, edge.kind, edge.object_key))
    surfaces = sorted({topic, *(edge.subject for edge in edges), *(edge.object for edge in edges)})
    mappings = defaultdict(list)
    alignments_checked = 0
    best_alignment = None
    stop = graph.stop_reason if not graph.complete else None
    try:
        budget.check()
        matrix = np.asarray(encode(surfaces), dtype=float)
        if matrix.ndim != 2 or len(matrix) != len(surfaces) or not np.isfinite(matrix).all():
            return {**base, "status": "unavailable", "stop_reason": "invalid_encoder_output"}
        vec = dict(zip(surfaces, matrix, strict=True))
        analogy = get("analogical")
        for seed in edges:
            if seed.subject_key == target or seed.hedged:
                continue
            for donor in by_kind[seed.kind]:
                budget.charge("candidates")
                key = (target, seed.kind, donor.object_key)
                if (donor.id == seed.id or donor.hedged or donor.subject_key == target
                        or donor.object_key == target or key in existing):
                    continue
                alignment = analogy.decide(a=vec[seed.subject], b=vec[seed.object],
                                           c=vec[topic], d=vec[donor.object]).value
                alignments_checked += 1
                best_alignment = alignment if best_alignment is None else max(best_alignment, alignment)
                if alignment >= 0.75:
                    budget.charge("bytes", 256 + sum(len(text.encode("utf-8")) for text in (
                        seed.subject, seed.object, topic, donor.object, seed.kind, seed.id, donor.id,
                    )))
                    mapping = StructuralMapping(seed.subject, seed.object, topic, donor.object,
                                                seed.kind, (seed.id, donor.id), alignment)
                    mappings[key].append(mapping)
    except StopSearch as exc:
        stop = str(exc)
    except (RuntimeError, ValueError, OSError) as exc:
        return {**base, "status": "unavailable", "stop_reason": type(exc).__name__}
    indexed = {edge.id: edge for edge in edges}
    # Use documented structural alignments as uncalibrated support, grouped by relation.
    for relation in sorted({key[1] for key in mappings}):
        competing = {key: candidates for key, candidates in mappings.items() if key[1] == relation}
        best = {key: max(candidates, key=lambda item: item.alignment) for key, candidates in competing.items()}
        coverage = sum(len(candidates) for candidates in competing.values())
        ranked = get("abductive").decide(hypotheses=[
            {"name": key[2], "prior": best[key].alignment, "coverage": len(candidates) / coverage}
            for key, candidates in competing.items()
        ]).detail["ranking"]
        for rank in ranked:
            if len(base["candidates"]) >= limits.max_results:
                stop = stop or "result_budget"
                break
            key = (target, relation, rank["name"])
            mapping = best[key]
            negative = graph.negatives.get(key, [])
            arguments = ["proposal", "counterevidence"] if negative else ["proposal"]
            attacks = [("counterevidence", "proposal")] if negative else []
            assessment = get("argumentation").decide(arguments=arguments, attacks=attacks, query="proposal")
            receipt = {"rotation": ["analogical", "abductive", "argumentation"], "mapping": mapping.__dict__,
                       "relative_fit": rank["posterior"], "argumentation": assessment.detail}
            base["rotations"].append(receipt)
            proofs = [proof for edge_id in mapping.premise_ids for proof in indexed[edge_id].proofs]
            base["candidates"].append({
                "question": f"Could the relation '{relation.replace('_', ' ')}' connect "
                            f"'{topic}' to '{mapping.target_object}'?",
                "subject": topic, "relation": relation, "object": mapping.target_object,
                "status": "disputed" if negative else "candidate", "claim_status": "UNVERIFIED_HYPOTHESIS",
                "evidence": proofs, "counterevidence": negative, "rotation": len(base["rotations"]) - 1,
            })
    return {**base, "status": "budget_exhausted" if stop else "completed" if mappings else "insufficient_evidence",
            "stop_reason": stop or ("rotation_complete" if mappings else "no_structural_mapping"),
            "budget_usage": budget.counters,
            "diagnostics": {"source_rows": len(rows), "relation_edges": len(edges),
                            "alignments_checked": alignments_checked, "best_alignment": best_alignment,
                            "minimum_alignment": 0.75, "accepted_mappings": sum(map(len, mappings.values()))}}
