"""Research-only, provenance-first adapter for frozen Frontier hypotheses.

This v0 adapter is intentionally narrower than a scientific reasoning engine.
It validates exact source spans and hashes, then uses the existing reviewed
SUN ground-clause grammar for direct/conditional support checks. It does not
infer transitivity, causation, cross-source identity, or scientific novelty.
No app.ask calls, environment mutation, index writes, or claim promotion.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
from typing import Any, Mapping

from cpu_llm.semantic_atoms import parse_clause, negate

SCHEMA = "frontier-sun-eval-v1"
AUTHORITY = "research_only"
STATUSES = {
    "supported_under_explicit_assumptions",
    "contradicted",
    "unsupported_bridge",
    "under_specified",
    "out_of_grammar",
    "invalid_input",
    "incomplete",
}
_SCOPE_KEYS = ("workload", "hardware", "measurement_boundary", "evidence_class", "time_window")


def _digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def snapshot_digest(corpus: Mapping[str, str]) -> str:
    """Stable hash of chunk IDs and exact ingested chunk-text hashes."""
    payload = {key: _digest(value) for key, value in sorted(corpus.items())}
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return _digest(encoded)


def _result(candidate: Mapping[str, Any], status: str, **extra: Any) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "run_id": candidate.get("run_id"),
        "corpus_snapshot_sha256": candidate.get("corpus_snapshot_sha256"),
        "source_manifest_sha256": candidate.get("source_manifest_sha256"),
        "frontier_code_revision": candidate.get("frontier_code_revision"),
        "sun_code_revision": candidate.get("sun_code_revision"),
        "grammar": "ground-clause-v1",
        "hypothesis_id": candidate.get("hypothesis_id"),
        "input_sha256": _digest(json.dumps(candidate, sort_keys=True, ensure_ascii=False, default=str)),
        "status": status,
        "authority": AUTHORITY,
        "promotion": "blocked",
        "index_write": False,
        **extra,
    }


def _invalid(candidate: Mapping[str, Any], reason: str, **extra: Any) -> dict[str, Any]:
    return _result(candidate, "invalid_input", reasons=[reason], **extra)


def _parse_ground_clause(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, str):
        return None
    return parse_clause(value)


def _same_scope(expected: Mapping[str, Any], actual: Mapping[str, Any]) -> tuple[bool, list[str]]:
    missing = []
    for key in _SCOPE_KEYS:
        expected_has = key in expected and expected[key] is not None
        actual_has = key in actual and actual[key] is not None
        if expected_has != actual_has or (expected_has and actual.get(key) != expected[key]):
            missing.append(key)
    return not missing, missing


def evaluate_candidate(
    candidate: Mapping[str, Any],
    corpus: Mapping[str, str],
    *,
    expected_snapshot_sha256: str,
) -> dict[str, Any]:
    """Evaluate one normalized, immutable Frontier candidate.

    Required candidate fields:
      hypothesis_id, claim_status, promotion, index_write, proposed_clause,
      evidence=[{document_id, quote, start, end, chunk_sha256, scope?}]

    Optional fields:
      assumptions=[ground-clause strings], scope={...}, corpus_snapshot_sha256.

    The corpus mapping is chunk_id -> exact ingested chunk_text. The offsets
    are Python Unicode character offsets into that exact chunk. A caller must
    not convert PDF byte offsets to character offsets without a validated map.
    """
    if not isinstance(candidate, Mapping) or not isinstance(corpus, Mapping):
        return _invalid(candidate if isinstance(candidate, Mapping) else {}, "candidate_or_corpus_not_mapping")
    if not isinstance(expected_snapshot_sha256, str) or len(expected_snapshot_sha256) != 64:
        return _invalid(candidate, "expected_snapshot_hash_missing_or_malformed")
    if any(not isinstance(key, str) or not isinstance(value, str) for key, value in corpus.items()):
        return _invalid(candidate, "corpus_ids_and_source_text_must_be_strings")
    actual_snapshot = snapshot_digest(corpus)
    if actual_snapshot != expected_snapshot_sha256:
        return _invalid(candidate, "corpus_snapshot_hash_mismatch",
                        expected_snapshot_sha256=expected_snapshot_sha256,
                        actual_snapshot_sha256=actual_snapshot)
    if candidate.get("corpus_snapshot_sha256") != actual_snapshot:
        return _invalid(candidate, "candidate_snapshot_hash_mismatch")
    manifest_hash = candidate.get("source_manifest_sha256")
    if not isinstance(manifest_hash, str) or len(manifest_hash) != 64 or any(ch not in "0123456789abcdef" for ch in manifest_hash.lower()):
        return _invalid(candidate, "source_manifest_hash_missing_or_malformed")
    for field in ("run_id", "frontier_code_revision", "sun_code_revision"):
        if not isinstance(candidate.get(field), str) or not candidate[field].strip():
            return _invalid(candidate, field + "_missing")
    if candidate.get("claim_status") != "UNVERIFIED_HYPOTHESIS":
        return _invalid(candidate, "candidate_not_unverified_hypothesis")
    if candidate.get("promotion") != "blocked" or candidate.get("index_write") is not False:
        return _invalid(candidate, "candidate_promotion_or_index_write_guard_failed")

    evidence = candidate.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        return _result(candidate, "incomplete", reasons=["no_evidence_records"])
    expected_scope = candidate.get("scope") or {}
    if not isinstance(expected_scope, Mapping):
        return _invalid(candidate, "candidate_scope_not_mapping")

    verified = []
    parsed_sources = []
    for index, item in enumerate(evidence):
        if not isinstance(item, Mapping):
            return _invalid(candidate, "evidence_record_not_mapping", evidence_index=index)
        doc_id = item.get("document_id")
        if not isinstance(doc_id, str) or doc_id not in corpus:
            return _invalid(candidate, "chunk_not_in_snapshot", evidence_index=index)
        source = corpus[doc_id]
        chunk_hash = _digest(source)
        if item.get("chunk_sha256") != chunk_hash:
            return _invalid(candidate, "chunk_hash_mismatch", evidence_index=index, document_id=doc_id)
        start, end, quote = item.get("start"), item.get("end"), item.get("quote")
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(source):
            return _invalid(candidate, "source_offsets_invalid", evidence_index=index, document_id=doc_id)
        if not isinstance(quote, str) or source[start:end] != quote:
            return _invalid(candidate, "source_quote_offset_mismatch", evidence_index=index, document_id=doc_id)
        scope = item.get("scope") or {}
        if not isinstance(scope, Mapping):
            return _invalid(candidate, "evidence_scope_not_mapping", evidence_index=index)
        scope_ok, missing_scope = _same_scope(expected_scope, scope)
        parsed = _parse_ground_clause(quote)
        verified.append({
            "document_id": doc_id,
            "start": start,
            "end": end,
            "quote_sha256": _digest(quote),
            "chunk_sha256": chunk_hash,
            "scope": deepcopy(dict(scope)),
            "scope_compatible": scope_ok,
            "scope_gaps": missing_scope,
            "ground_clause_accepted": parsed is not None,
            "parsed_head": list(parsed["head"]) if parsed is not None else None,
            "parsed_premises": [list(atom) for atom in (parsed.get("premises") or [])] if parsed is not None else [],
        })
        parsed_sources.append((parsed, scope_ok, doc_id))

    declared_source_ids = candidate.get("source_ids")
    if declared_source_ids is not None:
        if not isinstance(declared_source_ids, list) or set(declared_source_ids) != {row["document_id"] for row in verified}:
            return _invalid(candidate, "source_id_citation_set_mismatch")

    proposed = candidate.get("proposed_clause")
    target = _parse_ground_clause(proposed)
    if target is None:
        return _result(candidate, "out_of_grammar",
                       reasons=["candidate_not_accepted_by_reviewed_ground_clause_grammar"],
                       verified_evidence=verified, grammar="ground-clause-v1")

    assumptions = candidate.get("assumptions") or []
    if not isinstance(assumptions, list) or any(not isinstance(x, str) for x in assumptions):
        return _invalid(candidate, "assumptions_must_be_ground_clause_strings")
    parsed_assumptions = []
    for assumption in assumptions:
        parsed = _parse_ground_clause(assumption)
        if parsed is None or parsed.get("premises"):
            return _result(candidate, "out_of_grammar",
                           reasons=["assumption_not_a_simple_reviewed_ground_clause"],
                           verified_evidence=verified, grammar="ground-clause-v1")
        parsed_assumptions.append(parsed["head"])

    target_head = target["head"]
    target_conditions = set(target.get("premises") or [])
    if target.get("exceptions"):
        return _result(candidate, "out_of_grammar",
                       reasons=["candidate_exception_scope_not_supported_by_v0_adapter"],
                       verified_evidence=verified, grammar="ground-clause-v1")

    direct_support = []
    direct_contradictions = []
    conditional_support = []
    scope_gaps = []
    for parsed, scope_ok, doc_id in parsed_sources:
        if not scope_ok:
            scope_gaps.extend(verified_item["scope_gaps"] for verified_item in verified
                              if verified_item["document_id"] == doc_id)
            continue
        if parsed is None:
            continue
        source_head = parsed["head"]
        source_conditions = set(parsed.get("premises") or [])
        if source_head == negate(target_head) and source_conditions == target_conditions:
            direct_contradictions.append(doc_id)
        elif source_head == target_head:
            if source_conditions == target_conditions:
                direct_support.append(doc_id)
            elif source_conditions and not target_conditions and source_conditions.issubset(set(parsed_assumptions)):
                conditional_support.append(doc_id)
            elif source_conditions:
                reason = "source_and_candidate_conditions_do_not_match" if target_conditions else "explicit_source_conditions_not_supplied"
                scope_gaps.append([reason])
            elif target_conditions:
                scope_gaps.append(["candidate_adds_unsupported_conditions"])

    if direct_contradictions:
        return _result(candidate, "contradicted",
                       reasons=["explicit_opposite_polarity_in_scope_compatible_source"],
                       contradictory_source_ids=sorted(set(direct_contradictions)),
                       verified_evidence=verified, grammar="ground-clause-v1")
    if direct_support:
        return _result(candidate, "supported_under_explicit_assumptions",
                       support_kind="exact_source_proposition",
                       supporting_source_ids=sorted(set(direct_support)),
                       corroborating_source_count=len(set(direct_support)),
                       assumptions=assumptions, verified_evidence=verified,
                       proof_replayed=False, novelty_assessment="not_evaluated",
                       grammar="ground-clause-v1")
    if conditional_support:
        return _result(candidate, "supported_under_explicit_assumptions",
                       support_kind="source_conditional_plus_explicit_assumption",
                       supporting_source_ids=sorted(set(conditional_support)),
                       corroborating_source_count=len(set(conditional_support)),
                       assumptions=assumptions, verified_evidence=verified,
                       proof_replayed=False, novelty_assessment="not_evaluated",
                       grammar="ground-clause-v1")
    if scope_gaps:
        return _result(candidate, "under_specified",
                       reasons=sorted({reason for group in scope_gaps for reason in group}),
                       verified_evidence=verified, grammar="ground-clause-v1")
    if not any(parsed is not None for parsed, _, _ in parsed_sources):
        return _result(candidate, "out_of_grammar",
                       reasons=["no_cited_source_proposition_accepted_by_reviewed_grammar"],
                       verified_evidence=verified, grammar="ground-clause-v1")
    return _result(candidate, "unsupported_bridge",
                   reasons=["no_direct_source_entailment_and_no_approved_bridge_rule"],
                   verified_evidence=verified, grammar="ground-clause-v1")
