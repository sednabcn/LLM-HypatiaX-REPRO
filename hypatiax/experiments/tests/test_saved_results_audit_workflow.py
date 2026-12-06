"""Safety contract tests for the manual DeFi Exp1 saved-results audit workflow."""
from __future__ import annotations

import ast
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[3]


def test_saved_results_audit_workflow_is_manual_and_read_only():
    workflow_path = ROOT / ".github/workflows/defi_exp1_saved_results_audit.yml"
    workflow = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))
    trigger = workflow.get("on", workflow.get(True, {}))

    assert set(trigger) == {"workflow_dispatch"}
    assert workflow["permissions"] == {"contents": "read"}
    assert set(workflow["jobs"]) == {"audit"}
    steps = workflow["jobs"]["audit"]["steps"]
    assert not any("run_all.sh" in str(step.get("run", "")) for step in steps)
    assert not any("ci_runner_repro.yml" in str(step.get("run", "")) for step in steps)
    assert any(step.get("uses", "").startswith("actions/upload-artifact@") for step in steps)
    audit_step = next(step for step in steps if step.get("name") == "Run offline saved-results audit")
    assert '["audit_date"]' in audit_step["run"]
    assert "AUDIT_DATE" in audit_step["run"]
    assert "DEFI_EXP1_FOUR_RUNNER_SAVED_RESULTS_AUDIT_${AUDIT_DATE}.md" in audit_step["run"]


def test_saved_results_audit_has_per_equation_reason_breakdown_and_is_valid_python():
    script = ROOT / "scripts/analysis/audit_saved_defi_exp1_four_runners.py"
    source = script.read_text(encoding="utf-8")
    ast.parse(source)

    assert "def reason_summary(" in source
    assert '"reason_counts_by_equation_id"' in source
    assert "historical_inputs_modified" in source
