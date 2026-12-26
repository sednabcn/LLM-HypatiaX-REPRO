"""exp1_v4_failure: no calls after the API reports an empty balance."""
import os
import subprocess
from pathlib import Path

import pytest

from hypatiax.experiments.benchmarks import hypatiax_defi_benchmark_v4c as v4c

ROOT = Path(__file__).resolve().parents[3]


def test_stops_at_first_credit_error(tmp_path, monkeypatch):
    calls = []

    def fake(bench, case, seed, timeout_s, llm=None):
        calls.append(case[0])
        rec = v4c.failed_record(case, seed, "x")
        rec["errors"] = {}
        rec["llm"] = {"error": "BadRequestError: Your credit balance is too low" if len(calls) == 3 else None}
        return rec

    monkeypatch.setattr(v4c, "run_limited", fake)
    monkeypatch.setattr(v4c.base, "load_benchmark", lambda *a: None)
    with pytest.raises(SystemExit, match="API credit exhausted"):
        v4c.main(["--set", "pilot", "--seeds", "42", "99", "--out-dir", str(tmp_path)])
    assert len(calls) == 3


@pytest.mark.parametrize("status,rc", [("200", 0), ("400", 1)])
def test_preflight(tmp_path, status, rc):
    (tmp_path / "curl").write_text(f"#!/bin/sh\nprintf {status}\n")
    (tmp_path / "curl").chmod(0o755)
    env = dict(os.environ, PATH=f"{tmp_path}:{os.environ['PATH']}", ANTHROPIC_API_KEY="test")
    r = subprocess.run(["bash", str(ROOT / "scripts/ci/v4c_preflight.sh")], env=env, capture_output=True)
    assert r.returncode == rc
