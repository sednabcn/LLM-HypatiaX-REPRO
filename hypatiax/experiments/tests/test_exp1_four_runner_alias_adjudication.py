"""Contract tests for the four-runner source-backed alias sensitivity audit."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_four_runner_alias_audit_is_read_only_and_keeps_missing_ground_truth_separate():
    path = ROOT / "scripts/analysis/adjudicate_exp1_four_runner_source_backed_aliases.py"
    source = path.read_text(encoding="utf-8")
    ast.parse(source)

    assert "input_files()" in source
    assert '"strict_status"' in source
    assert '"source_backed_status"' in source
    assert '"ground_truth_missing"' in source
    assert '"invalid_aliases"' in source
    assert '"historical_inputs_modified": False' in source
    assert '"experiments_rerun": False' in source
    assert "write_text" in source


def test_alias_sensitivity_audit_does_not_mutate_primary_audit_or_saved_inputs():
    path = ROOT / "scripts/analysis/adjudicate_exp1_four_runner_source_backed_aliases.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    forbidden = {"unlink", "replace", "rename", "write_bytes"}
    calls = {
        node.func.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }
    assert not (calls & forbidden)
