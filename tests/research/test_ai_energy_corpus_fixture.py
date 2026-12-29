"""Integrity tests for the frozen AI-energy Frontier V2 corpus."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "experiments" / "ai-energy-frontier-v2" / "fixtures"


class AiEnergyCorpusFixtureTests(unittest.TestCase):
    def test_curated_corpus_and_manifest_are_consistent(self):
        corpus = json.loads((FIXTURES / "corpus.json").read_text(encoding="utf-8"))
        manifest = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
        sources = manifest["sources"]
        self.assertTrue(80 <= len(corpus) <= 120)
        self.assertEqual(manifest["unique_documents"], len(corpus))
        self.assertEqual(len(sources), len(corpus))
        self.assertEqual(manifest["screening"]["retained_documents"], len(corpus))
        self.assertEqual(manifest["screening"]["raw_retrieved_documents"] -
                         manifest["screening"]["excluded_documents"], len(corpus))
        self.assertEqual(manifest["content_mode"], "title_and_abstract_only")

        corpus_ids = [row[0] for row in corpus]
        source_ids = [row["arxiv_id"].replace(".", "_") for row in sources]
        self.assertEqual(len(corpus_ids), len(set(corpus_ids)))
        self.assertEqual(set(corpus_ids), set(source_ids))
        self.assertEqual(len(manifest["curated_seed_ids"]), 15)
        self.assertTrue(set(manifest["curated_seed_ids"]).issubset({row["arxiv_id"] for row in sources}))

        excluded_ids = {row["arxiv_id"] for row in manifest["screening"]["exclusions"]}
        self.assertFalse(excluded_ids.intersection({row["arxiv_id"] for row in sources}))


if __name__ == "__main__":
    unittest.main()
