"""Regression tests for partial Exp1 artifact selection."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "scripts" / "ci" / "overlay_partial_ablation.py"


def test_overlay_ignores_historical_checkpoints_from_other_shards(tmp_path):
    artifacts = tmp_path / "artifacts"
    shard2 = artifacts / "results-exp1_ablation-shard2"
    shard2.mkdir(parents=True)

    # This tracked checkout file is stale and intentionally has no manifest.
    (shard2 / "exp1_ablation_checkpoint_shard0.json").write_text(
        json.dumps({"0": {"historical": True}}), encoding="utf-8"
    )

    manifest = {"fingerprint_sha256": "a" * 64}
    checkpoint = {"__reproducibility_manifest__": manifest}
    for equation_id in range(15):
        checkpoint[str(equation_id)] = {
            "pysr_only": {"completed": True},
            "hypatia": {"completed": True},
            "hypatia_nollm": {"completed": True},
        }
    (shard2 / "exp1_ablation_checkpoint_shard2.json").write_text(
        json.dumps(checkpoint), encoding="utf-8"
    )

    result = subprocess.run(
        [
            sys.executable, str(SCRIPT),
            "--results-dir", str(tmp_path / "results"),
            "--artifacts-dir", str(artifacts),
            "--nollm",
        ],
        capture_output=True, text=True, check=False,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "artifacts already cover every equation" in result.stdout
    assert "no reproducibility manifest" not in result.stdout + result.stderr
