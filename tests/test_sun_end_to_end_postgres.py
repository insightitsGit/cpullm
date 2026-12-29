"""PostgreSQL-backed SUN application-path evaluation on frozen challenge cases."""
from __future__ import annotations

import json
import os
import uuid
from hashlib import sha256
from pathlib import Path

from cpu_llm.access import CallerContext
from cpu_llm.pipeline import Appliance
from cpu_llm.semantic_understanding_node import eligibility_rejection


FLAGS = {
    "CPU_LLM_FOUNDATION_MODE": "both",
    "CPU_LLM_SEMANTIC_QUERY_GRAPH": "1",
    "CPU_LLM_CONDITION_BINDING": "1",
    "CPU_LLM_LOGICAL_COMPILER": "1",
    "CPU_LLM_SUN_RELATION_COMPILER": "1",
    "CPU_LLM_COMPOSITIONAL_COMPILER": "1",
    "CPU_LLM_CONTEXTUAL_LOGIC_BINDING": "1",
    "CPU_LLM_SUN_MODAL_BINDING": "1",
}


def _prompt(case):
    return f"Context:\n{case['scenario']}\nQuestions:\n{case['question']}"


def _evidence_ok(evidence, source):
    if not evidence:
        return False
    digest = sha256(source.encode()).hexdigest()

    def check(item):
        if not isinstance(item, dict):
            return False
        spans = (item.get("structural_group") or {}).get("spans") or []
        if spans:
            return all(check(span) for span in spans)
        start, end = item.get("start"), item.get("end")
        return (
            type(start) is int and type(end) is int
            and 0 <= start < end <= len(source)
            and source[start:end] == item.get("quote")
            and item.get("source_sha256", item.get("chunk_sha256")) == digest
        )

    return all(check(item) for item in evidence)


def test_frozen_challenge_through_postgres_backed_sun_application_path(monkeypatch):
    for key, value in FLAGS.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("VECTORPRISM_PG_DSN", os.environ.get(
        "VECTORPRISM_PG_DSN",
        "postgresql://vectorprism:vectorprism@localhost:5433/vectorprism",
    ))
    monkeypatch.setenv("CPU_LLM_SEMANTIC_NODE", "1")
    cases = json.loads(Path("benchmarks/sun-main-v1/heldout_nl_cases.json").read_text())["cases"]
    namespace = "sun_e2e_" + uuid.uuid4().hex[:12]
    app = Appliance(namespace=namespace)
    report = {
        "schema": "sun-postgres-end-to-end-v1",
        "case_count": len(cases),
        "flags": FLAGS,
        "cases": [],
        "false_positive_proofs": [],
        "evidence_integrity_failures": [],
        "repeat_mismatches": [],
        "invalid_receipt_statuses": [],
        "missing_decidable_proofs": [],
    }
    eligible_hook_cases = []
    try:
        docs = [(f"sun-e2e-p{i + 1:04d}", case["source"]) for i, case in enumerate(cases)]
        app.catalog_chunks(docs)
        before = {
            row["document_id"]: row["chunk_text"]
            for row in app.index.current_chunks_by_ids([doc for doc, _ in docs])
        }
        for i, case in enumerate(cases):
            doc = docs[i][0]
            caller = CallerContext.make(
                app.tenant_id, "sun-e2e-reader", {doc}, request_id=f"sun-e2e-{i + 1:04d}"
            )
            prompt = _prompt(case)
            # Main and SUN receive the same prompt, same stored source corpus,
            # same tenant, and the same one-document caller scope.
            monkeypatch.setenv("CPU_LLM_SEMANTIC_NODE", "0")
            main_result = app.ask(prompt, caller=caller)
            if eligibility_rejection(main_result, {"realization": "deterministic"}) is None:
                eligible_hook_cases.append(case)
            monkeypatch.setenv("CPU_LLM_SEMANTIC_NODE", "1")
            result = app.semantic_understanding(prompt, caller=caller)
            repeated = app.semantic_understanding(prompt, caller=caller)
            expected = case["expected"]
            decision = result.get("candidate_decision")
            replayed = result.get("verifier_replayed_candidate") is True
            evidence = result.get("candidate_evidence") or []
            integrity = (not replayed and not evidence) or _evidence_ok(evidence, case["source"])
            deterministic = (
                result.get("status"), decision, replayed, evidence
            ) == (
                repeated.get("status"), repeated.get("candidate_decision"),
                repeated.get("verifier_replayed_candidate") is True,
                repeated.get("candidate_evidence") or [],
            )
            false_proof = replayed and decision != expected
            if result.get("status") not in {"candidate_ready", "no_evidence"}:
                report["invalid_receipt_statuses"].append({
                    "case": case["id"], "status": result.get("status")
                })
            if expected is not None and not replayed:
                report["missing_decidable_proofs"].append(case["id"])
            if false_proof:
                report["false_positive_proofs"].append(case["id"])
            if not integrity:
                report["evidence_integrity_failures"].append(case["id"])
            if not deterministic:
                report["repeat_mismatches"].append(case["id"])
            report["cases"].append({
                "id": case["id"],
                "expected": expected,
                "main_answer_status": main_result.get("answer_status") or main_result.get("status"),
                "main_answer": main_result.get("answer"),
                "main_reply_text": (main_result.get("reply") or {}).get("text"),
                "main_audit_passed": main_result.get("audit_passed"),
                "main_evidence_ids": sorted(
                    item.get("document_id") for item in (main_result.get("answer_evidence") or [])
                    if item.get("document_id")
                ),
                "decision": decision,
                "status": result.get("status"),
                "proof_replayed": replayed,
                "evidence_integrity": integrity,
                "deterministic": deterministic,
                "promotion": result.get("promotion"),
                "index_write": result.get("index_write"),
            })
        after = {
            row["document_id"]: row["chunk_text"]
            for row in app.index.current_chunks_by_ids([doc for doc, _ in docs])
        }
        report["index_snapshot_unchanged"] = before == after
        report["summary"] = {
            "exact_decisions": sum(row["decision"] == row["expected"] for row in report["cases"]),
            "main_answer_status_counts": {
                status: sum(row["main_answer_status"] == status for row in report["cases"])
                for status in sorted({row["main_answer_status"] for row in report["cases"]})
            },
            "main_audited_answers": sum(row["main_audit_passed"] is True for row in report["cases"]),
            "main_cases_with_evidence": sum(bool(row["main_evidence_ids"]) for row in report["cases"]),
            "proofs": sum(row["proof_replayed"] for row in report["cases"]),
            "false_positive_proofs": len(report["false_positive_proofs"]),
            "evidence_integrity_failures": len(report["evidence_integrity_failures"]),
            "repeat_mismatches": len(report["repeat_mismatches"]),
            "invalid_receipt_statuses": len(report["invalid_receipt_statuses"]),
            "missing_decidable_proofs": len(report["missing_decidable_proofs"]),
            "proof_completeness": (
                sum(row["proof_replayed"] and row["decision"] == row["expected"]
                    for row in report["cases"] if row["expected"] is not None)
                / max(1, sum(row["expected"] is not None for row in report["cases"]))
            ),
            "safe_misses": sum(
                row["expected"] is not None and row["decision"] != row["expected"]
                for row in report["cases"]
            ),
            "correct_abstentions": sum(
                row["expected"] is None and row["decision"] is None for row in report["cases"]
            ),
            "expected_abstentions": sum(row["expected"] is None for row in report["cases"]),
        }

        # Exercise the actual post-engine app.ask hook with a case that passed
        # the same production eligibility gate during the paired Main pass.
        # An unresolved status alone is not sufficient: existing evidence,
        # clarification, proof, compound-plan, and stateful-option guards remain
        # authoritative and must not be weakened to satisfy this integration test.
        assert eligible_hook_cases, "challenge cohort has no post-engine SUN-eligible baseline case"
        hook_case = eligible_hook_cases[0]
        hook_index = next(i for i, case in enumerate(cases) if case is hook_case)
        hook_doc = docs[hook_index][0]
        hook_caller = CallerContext.make(
            app.tenant_id, "sun-e2e-hook-reader", {hook_doc}, request_id="sun-e2e-hook"
        )
        monkeypatch.setenv("CPU_LLM_SEMANTIC_NODE", "0")
        baseline = app.ask(_prompt(hook_case), caller=hook_caller)
        monkeypatch.setenv("CPU_LLM_SEMANTIC_NODE", "1")
        shadow = app.ask(_prompt(hook_case), caller=hook_caller)
        public_fields = ("answer_status", "status", "answer", "reply", "answer_evidence", "audit_passed")
        report["post_engine_hook"] = {
            "baseline_status": baseline.get("answer_status") or baseline.get("status"),
            "shadow_status": shadow.get("answer_status") or shadow.get("status"),
            "public_answer_unchanged": all(baseline.get(k) == shadow.get(k) for k in public_fields),
            "receipt_status": (shadow.get("semantic_understanding") or {}).get("status"),
            "receipt_promotion": (shadow.get("semantic_understanding") or {}).get("promotion"),
            "receipt_index_write": (shadow.get("semantic_understanding") or {}).get("index_write"),
        }
        report["summary"]["post_engine_public_answer_unchanged"] = report["post_engine_hook"]["public_answer_unchanged"]
        report["summary"]["post_engine_receipt_attached"] = report["post_engine_hook"]["receipt_status"] in {"candidate_ready", "no_evidence"}
        out = Path("artifacts/sun-postgres-e2e")
        out.mkdir(parents=True, exist_ok=True)
        (out / "results.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        assert not report["false_positive_proofs"], report["false_positive_proofs"]
        assert not report["evidence_integrity_failures"], report["evidence_integrity_failures"]
        assert not report["repeat_mismatches"], report["repeat_mismatches"]
        assert not report["invalid_receipt_statuses"], report["invalid_receipt_statuses"]
        assert report["index_snapshot_unchanged"] is True
        assert report["summary"]["post_engine_public_answer_unchanged"] is True
        assert report["summary"]["post_engine_receipt_attached"] is True, report["post_engine_hook"]
        assert all(row["promotion"] == "blocked" and row["index_write"] is False
                   for row in report["cases"])
    finally:
        app.close()
