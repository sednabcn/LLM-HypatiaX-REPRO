import json
import tempfile
import unittest
from pathlib import Path

from scripts.ci.validate_core15_arm_split_matrix import ARMS, PROTOCOLS, SEEDS, validate_matrix
from hypatiax.experiments.benchmarks.core15_matrix_worker import write_worker_completion_marker


class Core15MatrixValidationTests(unittest.TestCase):
    def _fixture(self, root: Path):
        manifest = {
            "fingerprint_sha256": "a" * 64,
            "experiment_config": {"conditions": list(ARMS), "worker_condition": None},
        }
        for protocol in PROTOCOLS:
            for arm in ARMS:
                child_dir = root / protocol / arm
                child_dir.mkdir(parents=True)
                for seed in SEEDS:
                    worker_dir = child_dir / f"seed{seed}"
                    worker_dir.mkdir()
                    checkpoint = {"__reproducibility_manifest__": manifest}
                    for eq_id in map(str, range(15)):
                        checkpoint[eq_id] = {
                            "_protocol_signature": "a" * 64,
                            "dataset_fingerprint": {"seed": seed, "eq": eq_id},
                            # A terminal scientific failure is still a completed evaluation;
                            # downstream statistics must exclude it by success/status fields.
                            arm: {"completed": True, "success": not (seed == 99 and eq_id == "0")},
                        }
                    (worker_dir / "exp1_ablation_checkpoint.json").write_text(json.dumps(checkpoint))
                    marker = {"status": "complete", "arm": arm, "split_protocol": protocol,
                              "seed": seed, "equations_expected": 15, "equations_terminal": 15,
                              "reproducibility_fingerprint": "a" * 64}
                    (worker_dir / "core15_arm_worker_complete.json").write_text(json.dumps(marker))

    def test_master_uses_rolling_window_of_three_children(self):
        workflow = (Path(__file__).resolve().parents[3] /
                    ".github" / "workflows" / "ci_runner_repro.yml").read_text()
        start = workflow.index('      - name: Dispatch Core-15 children with a rolling window of three')
        end = workflow.index('      - name: Upload Core-15 child-run manifest for independent aggregation', start)
        dispatch = workflow[start:end]
        self.assertIn("WINDOW_SIZE=3", dispatch)
        self.assertIn("core15-resume:", workflow)
        self.assertNotIn("core15_resume_children:", workflow)
        self.assertIn("RESUME_SPEC:", dispatch)
        self.assertIn('RESUME_CAMPAIGN_ID="${RESUME_PAYLOAD%%|*}"', dispatch)
        self.assertIn('"${TITLE}" != *"exp1_ablation_matrix_${ARM}"*', dispatch)
        self.assertNotIn('"${TITLE}" != *"campaign=${RESUME_CAMPAIGN_ID}"*', dispatch)
        self.assertIn("RESUMED[${KEY}]", dispatch)
        input_section = workflow.split("  workflow_dispatch:", 1)[1].split("concurrency:", 1)[0]
        input_count = sum(1 for line in input_section.splitlines()
                          if line.startswith("      ") and not line.startswith("       ")
                          and line.endswith(":"))
        self.assertLessEqual(input_count, 25)
        self.assertIn("DEADLINE=$(( $(date +%s) + 20700 ))", dispatch)
        self.assertIn("dispatching every remaining child", dispatch)
        self.assertIn("break", dispatch)
        self.assertIn("declare -A ACTIVE=()", dispatch)
        self.assertIn("while [[ ${NEXT_INDEX} -lt ${TOTAL_CHILDREN} && ${#ACTIVE[@]} -lt ${WINDOW_SIZE} ]]", dispatch)
        self.assertIn("for KEY in \"${COMPLETED_KEYS[@]}\"", dispatch)
        self.assertIn("unset 'ACTIVE[$KEY]'", dispatch)
        self.assertIn("Child ${KEY} succeeded; its slot is available for the next queued child.", dispatch)
        self.assertIn("Expected 12 dispatched Core-15 child runs", dispatch)
        self.assertIn("core15_matrix_aggregate:", workflow)
        self.assertIn("Wait for all 12 Core-15 children to finish successfully", workflow)
        self.assertIn("core15-child-runs-${{ github.run_id }}", workflow)
        master_section = workflow[workflow.index("  core15_matrix_master:"):workflow.index("  core15_matrix_aggregate:")]
        aggregate_section = workflow[workflow.index("  core15_matrix_aggregate:"):workflow.index("  pca_runner:")]
        self.assertNotIn("Download all 60 seed-worker artifacts", master_section)
        self.assertIn("Download all 60 seed-worker artifacts", aggregate_section)
        self.assertIn("timeout-minutes: 360", aggregate_section)
        self.assertIn('DOWNLOAD_ROOT="${RUNNER_TEMP}/core15_downloads"', aggregate_section)
        self.assertIn("EXPECTED_SEEDS=(42 99 123 777 2024)", aggregate_section)
        self.assertIn('SHARD_DEST="${DOWNLOAD_ROOT}/${SPLIT}/${ARM}/shard${SHARD}"', aggregate_section)
        self.assertIn('find "${SHARD_DEST}" -type d -name \'seed*\' -print', aggregate_section)
        self.assertIn('cp -a "${SEED_DIRS[0]}" "${DEST}/${SEED_NAME}"', aggregate_section)
        self.assertIn('Duplicate Core-15 seed artifact', aggregate_section)
        self.assertNotIn('--name "results-${EXP}-shard${SHARD}" --dir "${DEST}"', aggregate_section)
        self.assertNotIn("wait_for_batch", dispatch)
        self.assertNotIn("BATCH_KEYS", dispatch)
        self.assertIn("Persist validated Core-15 campaign in a permanent repository branch", aggregate_section)
        self.assertIn("contents: write", aggregate_section)
        self.assertIn('BRANCH="benchmark/core15/${CAMPAIGN_RUN_ID}-attempt-${RUN_ATTEMPT}"', aggregate_section)
        self.assertIn('DEST="benchmark_results/core15/${CAMPAIGN_RUN_ID}/attempt-${RUN_ATTEMPT}"', aggregate_section)
        self.assertIn('"files_sha256": checksums', aggregate_section)
        self.assertIn('git push origin "HEAD:refs/heads/${BRANCH}"', aggregate_section)
        self.assertIn('"validated": True', aggregate_section)

    def test_master_builds_one_shared_dataset_artifact_before_dispatch(self):
        workflow = (Path(__file__).resolve().parents[3] /
                    ".github" / "workflows" / "ci_runner_repro.yml").read_text()
        build = workflow.index("Build canonical datasets once for all four splits and five seeds")
        upload = workflow.index("Upload canonical Core-15 dataset bundle for child workers")
        dispatch = workflow.index("Dispatch Core-15 children with a rolling window of three")
        self.assertLess(build, upload)
        self.assertLess(upload, dispatch)
        self.assertIn("core15-dataset-bundle-${{ github.run_id }}", workflow)
        self.assertIn("Download canonical Core-15 dataset bundle", workflow)
        self.assertNotIn("Reuse the original canonical dataset bundle for Core-15 resume", workflow)
        self.assertNotIn('gh run download "${RESUME_CAMPAIGN_ID}"', workflow)
        self.assertIn('if: ${{ !startsWith(github.event.inputs.aggregate_run_id || \'\', \'core15-resume:\') }}', workflow.split("Upload canonical Core-15 dataset bundle for child workers", 1)[1].split("uses:", 1)[0])
        self.assertIn('if [[ -n "${RESUME_CAMPAIGN_ID}" && ${#RESUMED[@]} -ne 12 ]]', workflow)
        self.assertIn("Aggregation-only Core-15 resume requires all 12 successful child mappings", workflow)
        self.assertIn("retention-days: 90", workflow)
        self.assertIn("run-id: ${{ github.event.inputs.aggregate_run_id }}", workflow)
        builder = (Path(__file__).resolve().parents[3] /
                   "scripts" / "ci" / "build_core15_dataset_bundle.py").read_text()
        self.assertIn('"artifacts_expected": 300', builder)
        self.assertIn('"artifacts_written": len(files)', builder)
        experiment = (Path(__file__).resolve().parents[1] /
                      "benchmarks" / "exp1_ablation.py").read_text()
        self.assertIn("CORE15_DATASET_BUNDLE_DIR", experiment)
        self.assertIn("Shared Core-15 dataset artifact checksum mismatch", experiment)
        self.assertIn("Shared Core-15 dataset content fingerprint mismatch", experiment)

    def test_complete_matrix_merges_to_twenty_checkpoints(self):
        with tempfile.TemporaryDirectory() as temp:
            root, out = Path(temp) / "matrix", Path(temp) / "merged"
            self._fixture(root)
            summary = validate_matrix(root, out)
            self.assertEqual(summary["children_validated"], 12)
            self.assertEqual(summary["seed_workers_validated"], 60)
            self.assertEqual(summary["evaluation_cells_expected"], 900)
            self.assertEqual(summary["evaluation_cells_validated"], 900)
            self.assertEqual(summary["seed_workers_dispatch_model"], "one GitHub Actions worker job per seed")
            self.assertEqual(len(summary["merged_checkpoints"]), 20)
            merged = json.loads((out / PROTOCOLS[0] / f"seed{SEEDS[1]}" /
                                  "exp1_ablation_checkpoint.json").read_text())
            self.assertTrue(set(ARMS).issubset(merged["0"]))
            self.assertFalse(merged["0"]["pysr_only"]["success"])
            self.assertTrue(merged["0"]["pysr_only"]["completed"])

    def test_worker_marker_is_written_only_for_all_fifteen_terminal_records(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            checkpoint = {
                "__reproducibility_manifest__": {
                    "fingerprint_sha256": "b" * 64,
                    "experiment_config": {"conditions": list(ARMS), "worker_condition": None},
                }
            }
            for eq_id in map(str, range(15)):
                checkpoint[eq_id] = {
                    "_protocol_signature": "b" * 64,
                    "dataset_fingerprint": {"sha256": "c" * 64},
                    "pysr_only": {"completed": True, "success": eq_id != "0"},
                }
            checkpoint_path = root / "checkpoint.json"
            marker_path = root / "marker.json"
            checkpoint_path.write_text(json.dumps(checkpoint))
            marker = write_worker_completion_marker(
                checkpoint_path, marker_path, "pysr_only", "random_8020", 42
            )
            self.assertEqual(marker["equations_terminal"], 15)
            self.assertEqual(marker["reproducibility_fingerprint"], "b" * 64)
            self.assertTrue(marker_path.is_file())
            del checkpoint["14"]
            checkpoint_path.write_text(json.dumps(checkpoint))
            with self.assertRaises(ValueError):
                write_worker_completion_marker(
                    checkpoint_path, marker_path, "pysr_only", "random_8020", 42
                )

    def test_worker_marker_rejects_wrong_arm_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            checkpoint = {
                "__reproducibility_manifest__": {
                    "fingerprint_sha256": "d" * 64,
                    "experiment_config": {"conditions": list(ARMS), "worker_condition": None},
                }
            }
            for eq_id in map(str, range(15)):
                checkpoint[eq_id] = {
                    "_protocol_signature": "d" * 64,
                    "dataset_fingerprint": {"sha256": "e" * 64},
                    "hypatia": {"completed": True},
                }
            checkpoint_path = root / "checkpoint.json"
            checkpoint_path.write_text(json.dumps(checkpoint))
            with self.assertRaises(ValueError):
                write_worker_completion_marker(
                    checkpoint_path, root / "marker.json", "pysr_only", "pca_4060", 777
                )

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
