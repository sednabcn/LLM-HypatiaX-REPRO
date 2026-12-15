import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "ci" / "evaluate_defi_4060_checkpoint.py"
spec = importlib.util.spec_from_file_location("evaluate_defi_4060_checkpoint", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def _checkpoint(root):
    (root / "checkpoint_manifest_4060.json").write_text(json.dumps({
        "validated": True,
        "defi_stats_run_id": module.EXPECTED_CAMPAIGN_ID,
        "split_protocol": "pca_4060_pc1",
        "families_completed": ["A", "B", "C", "D"],
        "expected_seeds": [42, 99, 123, 777, 2024],
        "expected_total_cases": 74,
        "expected_case_count": 74,
    }))
    for seed in module.SEEDS:
        folder = root / f"seed{seed}"
        folder.mkdir()
        (folder / f"exp1_hypatiax_stats_4060_seed{seed}.json").write_text(json.dumps({
            "seed": seed,
            "defi_stats_run_id": module.EXPECTED_CAMPAIGN_ID,
            "families_completed": ["A", "B", "C", "D"],
            "equation_count": 74,
            "record_count": 222,
        }))


def test_rejects_wrong_campaign_id(tmp_path):
    _checkpoint(tmp_path)
    with (tmp_path / "checkpoint_manifest_4060.json").open() as f:
        data = json.load(f)
    data["defi_stats_run_id"] = "wrong-campaign"
    (tmp_path / "checkpoint_manifest_4060.json").write_text(json.dumps(data))
    try:
        module.evaluate(tmp_path, 49480509798, module.EXPECTED_CAMPAIGN_ID)
    except ValueError as exc:
        assert "defi_stats_run_id mismatch" in str(exc)
    else:
        raise AssertionError("campaign mismatch was not rejected")


def test_rejects_missing_seed(tmp_path):
    _checkpoint(tmp_path)
    (tmp_path / "seed2024" / "exp1_hypatiax_stats_4060_seed2024.json").unlink()
    try:
        module.evaluate(tmp_path, 49480509798, module.EXPECTED_CAMPAIGN_ID)
    except FileNotFoundError as exc:
        assert "seed 2024" in str(exc)
    else:
        raise AssertionError("missing seed was not rejected")
