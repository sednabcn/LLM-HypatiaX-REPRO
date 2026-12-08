"""Regression tests for exp1b_pca artifact integrity and metric coverage."""

import importlib.util
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
VALIDATOR_PATH = ROOT / "scripts/ci/exp1b_pca_seed_outputs.py"
SPEC = importlib.util.spec_from_file_location("exp1b_pca_seed_outputs_integrity", VALIDATOR_PATH)
assert SPEC and SPEC.loader
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)
CASE_IDS = validator.expected_equation_ids()


def _row(seed: int, index: int, *, score=1.0) -> dict:
    return {
        "equation_id": CASE_IDS[index],
        "seed": seed,
        "split_protocol": {
            "name": "pca_40_60_pc1",
            "test_fraction": 0.6,
            "train_size": 80,
            "test_size": 120,
            "n_samples": 200,
            "random_state": seed,
            "split_is_transductive": True,
            "feature_scaling": "none",
        },
        "results": {
            "neural_network": {"test_r2": 0.5},
            "hybrid": {
                "test_r2": score,
                "test_r2_status": "constant_target" if score is None else "ok",
            },
        },
    }


def test_validator_rejects_missing_or_mismatched_pca_split_provenance(tmp_path):
    rows = [_row(42, index) for index in range(validator.EXPECTED_CASES)]
    rows[0]["split_protocol"]["test_fraction"] = 0.2
    source = tmp_path / "bad.json"
    source.write_text(json.dumps(rows), encoding="utf-8")
    try:
        validator.load_and_validate(source, 42)
    except SystemExit as exc:
        assert "inconsistent PCA 40/60 split metadata" in str(exc)
    else:
        raise AssertionError("wrong PCA split metadata was accepted")



def test_validator_rejects_74_unique_but_noncanonical_equation_ids(tmp_path):
    rows = [_row(42, index) for index in range(validator.EXPECTED_CASES)]
    rows[-1]["equation_id"] = "not-in-the-canonical-catalogue"
    source = tmp_path / "wrong-catalogue.json"
    source.write_text(json.dumps(rows), encoding="utf-8")
    try:
        validator.load_and_validate(source, 42)
    except SystemExit as exc:
        assert "canonical DeFi-74 catalogue" in str(exc)
    else:
        raise AssertionError("noncanonical 74-case set was accepted")


def test_summary_uses_all_cases_and_reports_finite_metric_coverage(tmp_path):
    for seed in validator.SEEDS:
        rows = [
            _row(seed, index, score=None if index in (0, 1) else 1.0)
            for index in range(validator.EXPECTED_CASES)
        ]
        validator.result_file(tmp_path, seed).write_text(
            json.dumps(rows), encoding="utf-8"
        )

    import argparse
    validator.finalize(argparse.Namespace(directory=tmp_path))
    summary = json.loads((tmp_path / "exp1b_pca_summary.json").read_text())
    assert summary["n_total"] == 370
    assert summary["n_scored"] == 360
    assert summary["n_undefined"] == 10
    assert summary["n_pass"] == 360
    assert summary["solve_rate"] == 360 / 370
    assert summary["finite_metric_solve_rate"] == 1.0
    assert summary["metric_coverage"] == 360 / 370
    assert summary["per_seed"]["42"]["n_total"] == 74
    assert summary["per_seed"]["42"]["n_scored"] == 72
    assert summary["per_seed"]["42"]["n_undefined"] == 2


def test_hybrid_metric_never_falls_back_to_unscoped_case_level_fields():
    assert validator.finite_r2({"r2": 1.0, "results": {}}) is None
    assert validator.finite_r2({
        "r2": 1.0, "results": {"hybrid": {"test_r2": None}}
    }) is None


def test_runner_preserves_existing_outputs_until_all_seed_outputs_validate():
    source = (ROOT / "scripts/ci/run_exp1b_pca.sh").read_text(encoding="utf-8")
    assert "STAGING_DIR=" in source
    assert "Preflight the entire replacement set" in source
    assert "rm -f " not in source
    assert "trap cleanup EXIT" in source
    assert "exp1b_pca_summary.json" in source
    assert "mv -f " in source



def test_exp1b_pca_uses_cpu_torch_index_without_redirecting_all_dependencies():
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/ci_runner_repro.yml").read_text(encoding="utf-8")
    )
    job = workflow["jobs"]["pca_run_exp1b"]
    install = next(
        step["run"] for step in job["steps"]
        if step.get("name") == "Install dependencies"
    )
    assert "pip install torch --index-url https://download.pytorch.org/whl/cpu" in install
    assert "pip install numpy scipy scikit-learn pysr juliacall pint anthropic python-dotenv psutil" in install
    assert "anthropic torch --index-url" not in install
