from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "ci" / "aggregate_exp1_pca_8020_seeds.py"
SPEC = importlib.util.spec_from_file_location("aggregate_exp1_pca_8020_seeds", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def _records(seed: int, *, undefined_hybrid: bool = False, wrong_protocol: bool = False):
    rows = []
    for i in range(74):
        rows.append({
            "equation_id": f"case-{i:02d}",
            "seed": seed,
            "extrapolation_intractable": i == 73,
            "split_protocol": {
                "name": "wrong_protocol" if wrong_protocol else "pca_80_20_pc1",
                "split_protocol": "pca_40_60_pc1",
                "random_state": seed,
                "train_fraction": 0.8,
                "test_fraction": 0.2,
                "train_size": 160,
                "test_size": 40,
                "split_method": "PCA(n_components=1) on raw, unstandardized features",
                "feature_scaling": "none",
                "n_samples": 200,
                "n_train": 160,
                "n_test": 40,
                "split_is_transductive": True,
                "requested_method": "pca_pc1_order",
                "realized_method": "pca_pc1_order",
                "shuffle": False,
                "selection_rule": "stable ascending oriented PC1; lowest 80% train, highest 20% test",
            },
            "results": {
                "hybrid": {
                    "test_r2": None if undefined_hybrid and i == 4 else (-1000.0 if i == 0 else 0.95),
                    "test_r2_status": (
                        "constant_target" if undefined_hybrid and i == 4 else "defined"
                    ),
                },
                "neural_network": {"test_r2": 0.90, "test_r2_status": "defined"},
            },
        })
    return rows


class TestPca8020Aggregate(unittest.TestCase):
    def _make_collection(self, root: Path, *, undefined_seed99: bool = False, wrong_seed: int | None = None):
        artifacts = root / "artifacts"
        output = root / "output"
        for shard, seed in enumerate(MODULE.SEEDS):
            artifact_dir = artifacts / f"results-exp1_pca_8020_seeds-shard{shard}"
            artifact_dir.mkdir(parents=True)
            name = f"{MODULE.RESULT_PREFIX}_seed{seed}.json"
            payload = _records(
                seed,
                undefined_hybrid=(undefined_seed99 and seed == 99),
                wrong_protocol=(wrong_seed == seed),
            )
            raw = json.dumps(payload, indent=2).encode("utf-8")
            (artifact_dir / name).write_bytes(raw)
            output.mkdir(parents=True, exist_ok=True)
            (output / name).write_bytes(raw)
        return artifacts, output

    def test_validates_five_seeds_and_separates_standard_from_intractable(self):
        with tempfile.TemporaryDirectory() as temp:
            artifacts, output = self._make_collection(Path(temp))
            manifest = MODULE.aggregate_artifacts(
                artifacts, output, run_id="46292067701", source_commit="abc123"
            )
            summary = json.loads((output / "exp1_pca_8020_seeds_summary_run46292067701.json").read_text())
            self.assertEqual(manifest["validated_seeds"], [42, 99, 123, 777, 2024])
            self.assertEqual(manifest["validated_case_records"], 370)
            self.assertEqual(summary["standard_case_records"], 365)
            self.assertEqual(summary["intractable_case_records"], 5)
            self.assertEqual(summary["n_finite_hybrid_all_370"], 370)
            self.assertEqual(summary["pooled_standard_case_metrics"]["hybrid_standard"]["n_finite_test_r2"], 365)
            self.assertEqual(len(summary["metadata_warnings"]), 1)

    def test_undefined_metric_is_not_confused_with_intractable_case(self):
        with tempfile.TemporaryDirectory() as temp:
            artifacts, output = self._make_collection(Path(temp), undefined_seed99=True)
            MODULE.aggregate_artifacts(
                artifacts, output, run_id="46292067701", source_commit="abc123"
            )
            summary = json.loads((output / "exp1_pca_8020_seeds_summary_run46292067701.json").read_text())
            self.assertEqual(summary["n_finite_hybrid_all_370"], 369)
            self.assertEqual(summary["n_undefined_hybrid_all_370"], 1)
            self.assertEqual(summary["per_seed"]["99"]["n_finite_hybrid_all_74"], 73)
            self.assertEqual(summary["per_seed"]["99"]["n_intractable_records"], 1)
            hybrid = summary["pooled_standard_case_metrics"]["hybrid_standard"]
            self.assertEqual(hybrid["undefined_or_nonfinite_test_r2_reasons"], {"constant_target": 1})
            self.assertEqual(hybrid["n_negative_test_r2"], 5)
            self.assertLess(hybrid["mean_test_r2_raw"], hybrid["mean_test_r2_clipped"])

    def test_allows_seed_dependent_pca_fit_diagnostics(self):
        with tempfile.TemporaryDirectory() as temp:
            artifacts, output = self._make_collection(Path(temp))
            # These describe each seed's own feature matrix/PCA fit and should
            # differ naturally while the protocol and partition sizes remain fixed.
            for seed in MODULE.SEEDS[1:]:
                shard = MODULE.SEEDS.index(seed)
                path = artifacts / f"results-exp1_pca_8020_seeds-shard{shard}" / f"{MODULE.RESULT_PREFIX}_seed{seed}.json"
                rows = json.loads(path.read_text())
                for row in rows:
                    split = row["split_protocol"]
                    split["pc1_explained_variance_ratio"] = 0.1 + seed / 10000
                    split["pc1_loadings"] = {"x": seed / 1000}
                    split["feature_summary"] = {"x": {"mean": float(seed), "std": 1.0}}
                    split["pc1_score_min"] = -float(seed)
                    split["pc1_score_max"] = float(seed)
                raw = json.dumps(rows, indent=2).encode("utf-8")
                path.write_bytes(raw)
                (output / path.name).write_bytes(raw)
            manifest = MODULE.aggregate_artifacts(
                artifacts, output, run_id="46310338685", source_commit="abc123"
            )
            self.assertEqual(manifest["validated_seeds"], [42, 99, 123, 777, 2024])

    def test_rejects_cross_seed_partition_size_mismatch(self):
        with tempfile.TemporaryDirectory() as temp:
            artifacts, output = self._make_collection(Path(temp))
            seed = 99
            path = artifacts / "results-exp1_pca_8020_seeds-shard1" / f"{MODULE.RESULT_PREFIX}_seed{seed}.json"
            rows = json.loads(path.read_text())
            for row in rows:
                split = row["split_protocol"]
                split["train_size"] = 159
                split["test_size"] = 41
                split["n_train"] = 159
                split["n_test"] = 41
                split["n_samples"] = 200
            raw = json.dumps(rows, indent=2).encode("utf-8")
            path.write_bytes(raw)
            (output / path.name).write_bytes(raw)
            with self.assertRaises(ValueError):
                MODULE.aggregate_artifacts(
                    artifacts, output, run_id="46310338685", source_commit="abc123"
                )

    def test_rejects_wrong_protocol_without_writing_aggregate(self):
        with tempfile.TemporaryDirectory() as temp:
            artifacts, output = self._make_collection(Path(temp), wrong_seed=123)
            with self.assertRaises(ValueError):
                MODULE.aggregate_artifacts(
                    artifacts, output, run_id="46292067701", source_commit="abc123"
                )
            self.assertFalse((output / "exp1_pca_8020_seeds_summary_run46292067701.json").exists())
            self.assertFalse((output / "pca_8020_seed_aggregate_manifest_run46292067701.json").exists())

    def test_rejects_artifact_that_differs_from_committed_seed_file(self):
        with tempfile.TemporaryDirectory() as temp:
            artifacts, output = self._make_collection(Path(temp))
            committed = output / f"{MODULE.RESULT_PREFIX}_seed42.json"
            committed.write_text("[]", encoding="utf-8")
            with self.assertRaises(ValueError):
                MODULE.aggregate_artifacts(
                    artifacts, output, run_id="46292067701", source_commit="abc123"
                )
            self.assertFalse((output / "exp1_pca_8020_seeds_summary_run46292067701.json").exists())

    def test_workflow_fresh_path_runs_workers_then_aggregates_current_run(self):
        root = Path(__file__).resolve().parents[3]
        workflow = (root / ".github" / "workflows" / "ci_runner_repro.yml").read_text(encoding="utf-8")
        planner = (root / ".github" / "scripts" / "compute_pending_task_matrix.py").read_text(encoding="utf-8")
        self.assertIn(
            'if EXP in ("exp1_four_way_matched", "exp2_protocol30_random_8020", '
            '"exp2_protocol30_pca_4060", "exp2_protocol30_smoke_random_8020", '
            '"exp2_protocol30_smoke_pca_4060", "exp1_4060_seeds", '
            '"exp1_8020_seeds", "exp1_pca_8020_seeds"):',
            planner,
        )
        self.assertIn("python3 .github/scripts/compute_pending_task_matrix.py", workflow)
        self.assertIn("  exp1_pca_8020_fresh_aggregate:", workflow)
        self.assertIn("needs: [plan, worker]", workflow)
        self.assertIn("needs.worker.result == 'success'", workflow)
        self.assertIn(
            "pattern: results-exp1_pca_8020_seeds-shard*",
            workflow,
        )
        self.assertIn('--run-id "${{ github.run_id }}"', workflow)
        self.assertIn('--source-commit "${{ github.sha }}"', workflow)
        self.assertIn("github.event.inputs.aggregate_run_id == ''", workflow)
        recovery_guard = workflow.split("exp1_pca_8020_recovery_aggregate:", 1)[1].split(
            "exp1_pca_8020_fresh_aggregate:", 1
        )[0]
        self.assertIn('run.status !== "completed"', recovery_guard)
        self.assertNotIn('run.conclusion !== "success"', recovery_guard)
        self.assertIn("aggregate_exp1_pca_8020_seeds.py", recovery_guard)


if __name__ == "__main__":
    unittest.main()
