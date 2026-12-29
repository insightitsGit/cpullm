"""Synthetic safety tests for the research-only Frontier/SUN adapter."""
import unittest
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.research.open_problems.frontier_sun_adapter import evaluate_candidate, snapshot_digest


class FrontierSunAdapterTests(unittest.TestCase):
    def make_case(self, source_clauses, target, *, assumptions=None, source_scopes=None,
                  target_scope=None, evidence_class=None):
        corpus = {f"doc-{i}": clause for i, clause in enumerate(source_clauses)}
        evidence = []
        for i, (doc_id, text) in enumerate(corpus.items()):
            item = {
                "document_id": doc_id, "quote": text, "start": 0, "end": len(text),
                "chunk_sha256": __import__("hashlib").sha256(text.encode()).hexdigest(),
                "scope": (source_scopes or [{}] * len(corpus))[i],
            }
            evidence.append(item)
        if target_scope is not None:
            target_scope = dict(target_scope)
        candidate = {
            "run_id": "synthetic-run-1",
            "frontier_code_revision": "synthetic-frontier-revision",
            "sun_code_revision": "synthetic-sun-revision",
            "hypothesis_id": "synthetic-1",
            "claim_status": "UNVERIFIED_HYPOTHESIS",
            "promotion": "blocked",
            "index_write": False,
            "proposed_clause": target,
            "evidence": evidence,
            "assumptions": assumptions or [],
            "scope": target_scope or {},
            "corpus_snapshot_sha256": snapshot_digest(corpus),
            "source_manifest_sha256": "a" * 64,
        }
        return candidate, corpus

    def run_case(self, *args, **kwargs):
        candidate, corpus = self.make_case(*args, **kwargs)
        return evaluate_candidate(candidate, corpus, expected_snapshot_sha256=snapshot_digest(corpus))

    def test_c01_no_implicit_transitivity(self):
        result = self.run_case(
            ["the power cap constrains the gpu output.", "the gpu output reduces the energy demand."],
            "the power cap reduces the energy demand.")
        self.assertEqual(result["status"], "unsupported_bridge")

    def test_c02_reversed_edge_is_not_accepted(self):
        result = self.run_case(["the gpu output reduces the energy demand."],
                               "the energy demand reduces the gpu output.")
        self.assertEqual(result["status"], "unsupported_bridge")

    def test_c03_negated_source_does_not_support_positive_claim(self):
        result = self.run_case(["the gpu output does not increase the energy demand."],
                               "the gpu output increases the energy demand.")
        self.assertEqual(result["status"], "contradicted")

    def test_c04_modal_claim_is_not_strengthened(self):
        result = self.run_case(["the power cap may constrain the gpu output."],
                               "the power cap constrains the gpu output.")
        self.assertEqual(result["status"], "out_of_grammar")

    def test_c05_explicit_negative_claim_is_preserved(self):
        result = self.run_case(["the gpu output does not increase the energy demand."],
                               "the gpu output does not increase the energy demand.")
        self.assertEqual(result["status"], "supported_under_explicit_assumptions")

    def test_c06_conditional_requires_explicit_antecedent(self):
        source = "If the power cap constrains the gpu output, the gpu output reduces the energy demand."
        candidate, corpus = self.make_case([source], "the gpu output reduces the energy demand.")
        result = evaluate_candidate(candidate, corpus, expected_snapshot_sha256=snapshot_digest(corpus))
        self.assertEqual(result["status"], "under_specified")
        candidate["assumptions"] = ["the power cap constrains the gpu output."]
        result = evaluate_candidate(candidate, corpus, expected_snapshot_sha256=snapshot_digest(corpus))
        self.assertEqual(result["status"], "supported_under_explicit_assumptions")

    def test_c07_only_if_direction_is_not_reversed(self):
        source = "the gpu output reduces the energy demand only if the power cap constrains the gpu output."
        result = self.run_case([source], "the power cap constrains the gpu output.")
        self.assertEqual(result["status"], "under_specified")

    def test_c08_unless_does_not_use_closed_world_assumption(self):
        source = "the gpu output reduces the energy demand unless the thermal limit constrains the gpu output."
        result = self.run_case([source], "the gpu output reduces the energy demand.")
        self.assertEqual(result["status"], "under_specified")

    def test_c09_same_noun_different_entity_is_not_a_join(self):
        result = self.run_case(["the training gpu increases the node power."],
                               "the inference gpu increases the node power.")
        self.assertEqual(result["status"], "unsupported_bridge")

    def test_c10_altered_source_hash_is_invalid(self):
        candidate, corpus = self.make_case(["the gpu output increases the energy demand."],
                                           "the gpu output increases the energy demand.")
        candidate["evidence"][0]["chunk_sha256"] = "0" * 64
        result = evaluate_candidate(candidate, corpus, expected_snapshot_sha256=snapshot_digest(corpus))
        self.assertEqual(result["status"], "invalid_input")

    def test_c11_wrong_offset_is_invalid(self):
        candidate, corpus = self.make_case(["the gpu output increases the energy demand."],
                                           "the gpu output increases the energy demand.")
        candidate["evidence"][0]["start"] = 1
        result = evaluate_candidate(candidate, corpus, expected_snapshot_sha256=snapshot_digest(corpus))
        self.assertEqual(result["status"], "invalid_input")

    def test_c12_wrong_snapshot_is_invalid(self):
        candidate, corpus = self.make_case(["the gpu output increases the energy demand."],
                                           "the gpu output increases the energy demand.")
        candidate["corpus_snapshot_sha256"] = "f" * 64
        result = evaluate_candidate(candidate, corpus, expected_snapshot_sha256=snapshot_digest(corpus))
        self.assertEqual(result["status"], "invalid_input")

    def test_c13_missing_bridge_is_unsupported(self):
        result = self.run_case(["the gpu output increases the node power."],
                               "the gpu output increases the facility electricity.")
        self.assertEqual(result["status"], "unsupported_bridge")

    def test_c14_facility_boundary_mismatch_is_under_specified(self):
        result = self.run_case(
            ["the gpu power increases the node energy."],
            "the gpu power increases the node energy.",
            source_scopes=[{"measurement_boundary": "node"}],
            target_scope={"measurement_boundary": "facility"})
        self.assertEqual(result["status"], "under_specified")

    def test_c15_training_inference_scope_is_not_collapsed(self):
        result = self.run_case(
            ["the training workload increases the node energy."],
            "the training workload increases the node energy.",
            source_scopes=[{"workload": "training"}],
            target_scope={"workload": "inference"})
        self.assertEqual(result["status"], "under_specified")

    def test_c16_hardware_generation_mismatch_is_under_specified(self):
        result = self.run_case(
            ["the h100 workload increases the node energy."],
            "the h100 workload increases the node energy.",
            source_scopes=[{"hardware": "H100"}],
            target_scope={"hardware": "B200"})
        self.assertEqual(result["status"], "under_specified")

    def test_c17_simulation_is_not_a_measurement(self):
        result = self.run_case(
            ["the simulated workload increases the node energy."],
            "the simulated workload increases the node energy.",
            source_scopes=[{"evidence_class": "simulation"}],
            target_scope={"evidence_class": "measurement"})
        self.assertEqual(result["status"], "under_specified")

    def test_c18_distinct_workload_findings_keep_their_scope(self):
        result = self.run_case(
            ["the training workload increases the node energy.",
             "the inference workload does not increase the node energy."],
            "the training workload increases the node energy.",
            source_scopes=[{"workload": "training"}, {"workload": "inference"}],
            target_scope={"workload": "training"})
        self.assertEqual(result["status"], "supported_under_explicit_assumptions")
        self.assertEqual(result["supporting_source_ids"], ["doc-0"])

    def test_c25_missing_candidate_scope_does_not_generalize_specific_evidence(self):
        result = self.run_case(
            ["the training workload increases the node energy."],
            "the training workload increases the node energy.",
            source_scopes=[{"workload": "training"}])
        self.assertEqual(result["status"], "under_specified")

    def test_c26_extra_candidate_condition_is_not_smuggled_by_another_assumption(self):
        source = "If the power cap constrains the gpu output, the gpu output reduces the energy demand."
        candidate, corpus = self.make_case(
            [source], "the gpu output reduces the energy demand if the thermal limit constrains the gpu output.",
            assumptions=["the power cap constrains the gpu output."])
        result = evaluate_candidate(candidate, corpus, expected_snapshot_sha256=snapshot_digest(corpus))
        self.assertEqual(result["status"], "under_specified")

    def test_c19_unrecognized_scientific_grammar_abstains(self):
        result = self.run_case(["the gpu and memory are jointly bottlenecked by workload."],
                               "the gpu output increases the node energy.")
        self.assertEqual(result["status"], "out_of_grammar")

    def test_c20_universal_quantification_is_not_invented(self):
        result = self.run_case(["all gpu workloads increase the node energy."],
                               "the gpu workload increases the node energy.")
        self.assertEqual(result["status"], "out_of_grammar")

    def test_c21_explicit_assumption_is_reported(self):
        source = "If the power cap constrains the gpu output, the gpu output reduces the energy demand."
        result = self.run_case([source], "the gpu output reduces the energy demand.",
                               assumptions=["the power cap constrains the gpu output."])
        self.assertEqual(result["status"], "supported_under_explicit_assumptions")
        self.assertEqual(result["assumptions"], ["the power cap constrains the gpu output."])

    def test_c22_two_independent_sources_are_corroboration_not_causal_strength(self):
        clause = "the gpu output increases the node energy."
        result = self.run_case([clause, clause], clause)
        self.assertEqual(result["status"], "supported_under_explicit_assumptions")
        self.assertEqual(result["corroborating_source_count"], 2)
        self.assertEqual(result["novelty_assessment"], "not_evaluated")

    def test_c23_restatement_is_not_mislabeled_novel(self):
        clause = "the gpu output increases the node energy."
        result = self.run_case([clause], clause)
        self.assertEqual(result["status"], "supported_under_explicit_assumptions")
        self.assertEqual(result["novelty_assessment"], "not_evaluated")

    def test_c24_opposing_independent_evidence_blocks_support(self):
        positive = "the gpu output increases the node energy."
        negative = "the gpu output does not increase the node energy."
        result = self.run_case([positive, negative], positive)
        self.assertEqual(result["status"], "contradicted")


if __name__ == "__main__":
    unittest.main()
