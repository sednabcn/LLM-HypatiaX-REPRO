"""Regression tests for the five-worker exp1_pca_seeds aggregation path."""
import json
from pathlib import Path

import pytest

from scripts.ci.aggregate_exp1_pca_seeds_five import aggregate_seed_artifacts

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / ".github/workflows/ci_runner_repro.yml"
SEEDS = {0: 42, 1: 99, 2: 123, 3: 777, 4: 2024}
PREFIX = "hypatiax_defi_benchmark_pca_results_seed"


def _write_result(path: Path, seed: int) -> None:
    rows = [
        {
            "equation_id": f"case-{i:02d}",
            "seed": seed,
            "split_protocol": {
                "name": "pca_40_60_pc1",
                "train_size": 79,
                "test_size": 120,
                "test_fraction": 0.6,
            },
        }
        for i in range(74)
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows), encoding="utf-8")


def test_five_seed_aggregate_validates_and_promotes_all_workers(tmp_path):
    artifacts, output = tmp_path / "artifacts", tmp_path / "canonical"
    for shard, seed in SEEDS.items():
        _write_result(
            artifacts / f"results-exp1_pca_seeds-shard{shard}" / f"{PREFIX}{seed}.json",
            seed,
        )

    manifest = aggregate_seed_artifacts(artifacts, output, run_id="1234", commit="abc")

    assert manifest["validated_seeds"] == [42, 99, 123, 777, 2024]
    assert manifest["validated_case_records"] == 370
    assert manifest["baseline_seed"] == 42
    assert len(list(output.glob(f"{PREFIX}*.json"))) == 5
    saved = json.loads((output / "pca_seed_aggregate_manifest.json").read_text())
    assert saved["status"] == "passed"
    assert saved["workflow_run_id"] == "1234"


def test_five_seed_aggregate_rejects_missing_worker_without_partial_promotion(tmp_path):
    artifacts, output = tmp_path / "artifacts", tmp_path / "canonical"
    for shard, seed in list(SEEDS.items())[:3]:
        _write_result(
            artifacts / f"results-exp1_pca_seeds-shard{shard}" / f"{PREFIX}{seed}.json",
            seed,
        )

    with pytest.raises(ValueError, match="missing"):
        aggregate_seed_artifacts(artifacts, output)

    assert not list(output.glob("*.json"))


def test_workflow_runs_five_seed_aggregate_after_exp1_pca_seeds_workers():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    aggregate = workflow.split("  exp1_pca_seeds_aggregate:", 1)[1].split(
        "  exp1_pca_seed_aggregate:", 1
    )[0]
    assert "github.event.inputs.experiment == 'exp1_pca_seeds'" in aggregate
    assert "needs.plan.outputs.exp_id == 'exp1_pca_seeds'" in aggregate
    assert "needs.worker.result == 'success'" in aggregate
    assert "pattern: results-exp1_pca_seeds-shard*" in aggregate
    assert "aggregate_exp1_pca_seeds_five.py" in aggregate
    for seed in (42, 99, 123, 777, 2024):
        assert f"seed{seed}.json" in aggregate
    assert "pca_seed_aggregate_manifest.json" in aggregate
