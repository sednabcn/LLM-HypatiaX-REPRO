from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "ci_runner_repro.yml"


def test_automatic_defi_family_d_requires_and_uploads_strict_aggregate():
    workflow = WORKFLOW.read_text(encoding="utf-8")

    verify = workflow.split(
        "      - name: Verify strict aggregate report for completed automatic DeFi campaign",
        1,
    )[1].split("      - name:", 1)[0]
    upload = workflow.split(
        "      - name: Upload validated automatic DeFi aggregate",
        1,
    )[1].split("      - name:", 1)[0]

    campaign_gate = (
        "startsWith(inputs.aggregate_run_id, 'defi74-auto-')"
        " && endsWith(inputs.defi_stats_config, ':D')"
    )
    assert campaign_gate in verify
    assert campaign_gate in upload
    assert "expected_seeds = [42, 99, 123, 777, 2024]" in verify
    assert "expected_records = 74 * len(expected_seeds) * 3" in verify
    assert 'payload.get("validated") is not True' in verify
    assert 'payload.get("observed_arm_records") != expected_records' in verify
    assert "report.md" in verify
    assert "case_seed_records.csv" in verify
    assert "retention-days: 90" in upload
    assert "-aggregate" in upload


def test_family_d_runs_strict_aggregator_before_checkpoint_commit():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    checkpoint = workflow.split(
        "      - name: Validate and commit cumulative family checkpoint",
        1,
    )[1].split("      - name:", 1)[0]

    assert 'if [[ "${FAMILY}" == "D" ]]; then' in checkpoint
    assert "aggregate_exp1_hypatiax_stats_defi.py" in checkpoint
    assert "git add -f "${CHECKPOINT_ROOT}"" in checkpoint
