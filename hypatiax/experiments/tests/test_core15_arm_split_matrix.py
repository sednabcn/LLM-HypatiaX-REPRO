import json
import tempfile
import unittest
from pathlib import Path

from scripts.ci.validate_core15_arm_split_matrix import ARMS, PROTOCOLS, SEEDS, validate_matrix


class Core15MatrixValidationTests(unittest.TestCase):
    def _fixture(self, root: Path):
        manifest = {"fingerprint_sha256": "same-protocol"}
        for protocol in PROTOCOLS:
            for arm in ARMS:
                child_dir = root / protocol / arm
                child_dir.mkdir(parents=True)
                workers = []
                for seed in SEEDS:
                    worker_dir = child_dir / f"seed{seed}"
                    worker_dir.mkdir()
                    checkpoint = {"__reproducibility_manifest__": manifest}
                    for eq_id in map(str, range(15)):
                        checkpoint[eq_id] = {
                            "_protocol_signature": "same-protocol",
                            "dataset_fingerprint": {"seed": seed, "eq": eq_id},
                            # A terminal scientific failure is still a completed evaluation;
                            # downstream statistics must exclude it by success/status fields.
                            arm: {"completed": True, "success": not (seed == 99 and eq_id == "0")},
                        }
                    (worker_dir / "exp1_ablation_checkpoint.json").write_text(json.dumps(checkpoint))
                    marker = {"status": "complete", "arm": arm, "split_protocol": protocol,
                              "seed": seed, "equations_expected": 15, "equations_terminal": 15,
                              "reproducibility_fingerprint": "same-protocol"}
                    (worker_dir / "core15_arm_worker_complete.json").write_text(json.dumps(marker))
                    workers.append(marker)
                child = {"status": "complete", "arm": arm, "split_protocol": protocol,
                         "seeds": list(SEEDS), "seed_workers_expected": 5,
                         "seed_workers_complete": 5, "workers": workers}
                (child_dir / "core15_arm_split_child_complete.json").write_text(json.dumps(child))

    def test_complete_matrix_merges_to_twenty_checkpoints(self):
        with tempfile.TemporaryDirectory() as temp:
            root, out = Path(temp) / "matrix", Path(temp) / "merged"
            self._fixture(root)
            summary = validate_matrix(root, out)
            self.assertEqual(summary["children_validated"], 12)
            self.assertEqual(summary["seed_workers_validated"], 60)
            self.assertEqual(len(summary["merged_checkpoints"]), 20)
            merged = json.loads((out / PROTOCOLS[0] / f"seed{SEEDS[1]}" /
                                  "exp1_ablation_checkpoint.json").read_text())
            self.assertTrue(set(ARMS).issubset(merged["0"]))
            self.assertFalse(merged["0"]["pysr_only"]["success"])
            self.assertTrue(merged["0"]["pysr_only"]["completed"])

    def test_missing_worker_is_fatal(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "matrix"
            self._fixture(root)
            (root / PROTOCOLS[0] / ARMS[0] / f"seed{SEEDS[0]}" /
             "core15_arm_worker_complete.json").unlink()
            with self.assertRaises(ValueError):
                validate_matrix(root, Path(temp) / "merged")

    def test_arm_dataset_fingerprint_mismatch_is_fatal(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "matrix"
            self._fixture(root)
            checkpoint_path = (root / PROTOCOLS[0] / ARMS[1] / f"seed{SEEDS[0]}" /
                               "exp1_ablation_checkpoint.json")
            checkpoint = json.loads(checkpoint_path.read_text())
            checkpoint["0"]["dataset_fingerprint"]["different"] = True
            checkpoint_path.write_text(json.dumps(checkpoint))
            with self.assertRaises(ValueError):
                validate_matrix(root, Path(temp) / "merged")


if __name__ == "__main__":
    unittest.main()
