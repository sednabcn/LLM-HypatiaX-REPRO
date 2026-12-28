"""Offline adapter contract tests; optional real-archive smoke check via CLI."""
import json
import math
from pathlib import Path
import tempfile
import unittest

import paper1_prepare_core15_archive as adapter


class ArchiveAdapterTests(unittest.TestCase):
    def test_wrong_archive_rejected_before_zip_read(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "bad.zip"
            path.write_bytes(b"not the pinned archive")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                adapter.prepare(path, Path(d) / "unused.json")

    def test_corrected_values_only(self):
        row = {"name": "case"}
        record = {"best_expression": "x", "test_r2": 0.1, "success": False, "scientific_status": "failed"}
        correction = {"equation": "case", "best_expression": "x",
                      "recorded": {"test_r2": 0.1, "success": False},
                      "corrected": {"test_r2": 0.9, "success": True}}
        adapter.apply_correction(row, record, correction)
        self.assertEqual(record["test_r2"], 0.9)
        self.assertIs(record["success"], True)
        self.assertEqual(record["scientific_status"], "failed")

    def test_correction_rejects_mismatched_old_value(self):
        record = {"best_expression": "x", "test_r2": 0.2}
        with self.assertRaisesRegex(ValueError, "old value mismatch"):
            adapter.apply_correction({"name": "case"}, record, {
                "equation": "case", "best_expression": "x",
                "recorded": {"test_r2": 0.1}, "corrected": {"test_r2": 0.9},
            })
        self.assertEqual(record["test_r2"], 0.2)

    def test_non_finite_values_handled_explicitly(self):
        self.assertTrue(adapter.equal({"a": [math.nan, -math.inf]}, {"a": [math.nan, -math.inf]}))
        self.assertFalse(adapter.equal(-math.inf, math.inf))
        self.assertEqual(adapter.json_safe({"a": [math.nan, -math.inf, 1.0]}), {"a": [None, None, 1.0]})

    def test_wrong_ledger_archive_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "ledger.json"
            path.write_text(json.dumps({"campaign_run_id": adapter.RUN, "artifact_sha256": "wrong"}))
            with self.assertRaisesRegex(ValueError, "pinned archive"):
                adapter.correction_map(path)

    def test_duplicate_ledger_records_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "ledger.json"
            rec = {"split": adapter.SPLIT, "arm": "hypatia", "seed": 42, "eq_i": 0}
            path.write_text(json.dumps({"campaign_run_id": adapter.RUN, "artifact_sha256": adapter.SHA,
                "original_artifact_modified": False, "scientific_gate_reevaluated": False, "records": [rec] * 8}))
            with self.assertRaisesRegex(ValueError, "unique correction"):
                adapter.correction_map(path)


if __name__ == "__main__":
    unittest.main()
