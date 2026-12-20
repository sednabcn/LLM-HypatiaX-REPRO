import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DS = ROOT / "reports/exp2_extrap_eval/failure_dataset"


def test_replay_check_flags_unknown_names_not_domain_artifacts(tmp_path):
    rows = [
        {"test": "a", "domain": "d", "method": "m", "formula": "def formula(x):\n    return zzz * x"},
        {"test": "b", "domain": "d", "method": "m", "formula": "def formula(x):\n    return pi * x"},
        {"test": "c", "domain": "d", "method": "m", "formula": "def formula(x):\n    return arcsin(3 * x)"},
    ]
    f = tmp_path / "r.json"
    f.write_text(json.dumps(rows))
    out = subprocess.run([sys.executable, str(ROOT / "scripts/ci/replay_saved_formulas_check.py"), str(f)],
                         capture_output=True, text=True)
    assert out.returncode == 1 and "zzz" in out.stdout
    assert out.stdout.count("FAIL") == 1  # pi resolves; arcsin domain is informational


def test_failure_dataset_is_internally_consistent():
    rows = list(csv.DictReader(open(DS / "failures_by_method.csv")))
    assert len(rows) == 588
    for r in rows:
        if r["category"] == "none":
            assert r["is_failure"] == "False"
        if r["category"] == "both":
            assert r["in_sample_fail"] == "True" and r["far_fail"] == "True"
        if r["category"] == "extrapolation_only":
            assert r["in_sample_fail"] == "False" and r["far_fail"] == "True"
    summary = json.loads((DS / "summary.json").read_text())
    assert summary["failures"] == sum(r["is_failure"] == "True" for r in rows) == 184
