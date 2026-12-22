"""Offline Exp1 analysis: structural checks on the regenerated numbers (no LLM/network)."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("exp1_offline", ROOT / "scripts/analysis/exp1_offline_analysis.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_defi_five_seeds_74_cases_each():
    rows, per_case, routes, summary = mod.defi_tables()
    for cond, s in summary.items():
        assert s["n_records"] == 370, cond
        assert sorted(s["files"]) == sorted(mod.SEEDS), cond
    for r in rows:
        assert r["n_cases"] == 74 and r["n_finite"] + r["n_undefined"] == 74


def test_core15_denominators_and_pysr_complete():
    per_arm, _, comps, files, manifest = mod.core15_tables()
    assert manifest["all_complete"] is True
    for arm in mod.ARMS:
        assert per_arm[arm]["attempted"] == 75
        assert per_arm[arm]["success"] + per_arm[arm]["failed_or_missing"] == 75
    assert per_arm["pysr_only"]["success"] == 75
    assert per_arm["hypatia"]["success"] == 57
    # manifest-verified inputs reproduce the 2026-11-28 audit / roadmap figures
    assert per_arm["hypatia_nollm"]["success"] == 61
    assert [per_arm[a]["far_catastrophic_flag"] for a in mod.ARMS] == [5, 2, 0]
    for c in comps:
        assert c["holm_p"] is None or 0 <= c["holm_p"] <= 1


def test_holm_and_paired_helpers():
    assert mod.holm([0.01, 0.04, 0.03]) == [0.03, 0.06, 0.06]
    r = mod.paired({"a": 1.0, "b": 2.0, "c": 3.0}, {"a": 0.0, "b": 2.0, "c": 1.0})
    assert r["n_pairs"] == 3 and r["a_better"] == 2 and r["b_better"] == 0


def test_main_writes_outputs(tmp_path, monkeypatch):
    monkeypatch.setattr("sys.argv", ["x", "--out", str(tmp_path)])
    mod.main()
    s = json.loads((tmp_path / "summary.json").read_text())
    assert "core15_per_arm" in s and (tmp_path / "README.md").exists()
