"""Integration tests for frozen Frontier receipt normalization."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.research.open_problems import normalize_frontier_for_sun


class FrontierSunNormalizerTests(unittest.TestCase):
    def test_raw_frontier_receipt_is_bound_to_exact_chunk_and_evaluated(self):
        clause = "the gpu output increases the node energy."
        chunk_hash = hashlib.sha256(clause.encode("utf-8")).hexdigest()
        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            (run_dir / "frontier_raw.json").write_text(json.dumps({
                "frontier": {
                    "index_write": False,
                    "hypotheses": [{
                        "id": "h-001",
                        "text": clause,
                        "claim_status": "UNVERIFIED_HYPOTHESIS",
                        "promotion": "blocked",
                        "source_ids": ["doc-1"],
                        "citations": [{
                            "document_id": "doc-1",
                            "quote": clause,
                            "start": 0,
                            "end": len(clause),
                            "chunk_sha256": chunk_hash,
                        }],
                    }],
                },
            }), encoding="utf-8")
            (run_dir / "source_chunks.json").write_text(json.dumps({
                "schema": "frontier-source-chunk-bundle-v1",
                "chunks": {
                    "doc-1": {
                        "source_id": "pmid100",
                        "text": clause,
                        "chunk_sha256": chunk_hash,
                    }
                },
            }), encoding="utf-8")
            corpus_bytes = json.dumps([["doc-1", "synthetic title", [clause]]]).encode("utf-8")
            (run_dir / "corpus.json").write_bytes(corpus_bytes)
            source_manifest_bytes = json.dumps({"sources": []}).encode("utf-8")
            (run_dir / "manifest.json").write_bytes(source_manifest_bytes)
            (run_dir / "run_manifest.json").write_text(json.dumps({
                "run_id": "synthetic-r1",
                "frontier_code_revision": "frontier-sha",
                "sun_code_revision": "sun-sha",
                "corpus_file_sha256": hashlib.sha256(corpus_bytes).hexdigest(),
                "source_manifest_sha256": hashlib.sha256(source_manifest_bytes).hexdigest(),
            }), encoding="utf-8")

            with patch.object(sys, "argv", ["normalize_frontier_for_sun.py", "--run-dir", str(run_dir)]):
                self.assertEqual(normalize_frontier_for_sun.main(), 0)

            results = json.loads((run_dir / "sun_evaluation.json").read_text(encoding="utf-8"))
            summary = json.loads((run_dir / "sun_evaluation_summary.json").read_text(encoding="utf-8"))
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["status"], "supported_under_explicit_assumptions")
            self.assertEqual(results[0]["proof_replayed"], False)
            self.assertEqual(results[0]["verified_evidence"][0]["chunk_sha256"], chunk_hash)
            self.assertEqual(summary["status_counts"]["supported_under_explicit_assumptions"], 1)


if __name__ == "__main__":
    unittest.main()
