"""Regression coverage for the isolated PySR worker's JSON return pipe."""

import ast
import base64
import json
import os
import pickle
import subprocess
import sys
from pathlib import Path


def _worker_source():
    repo_root = Path(__file__).resolve().parents[3]
    runner = repo_root / "hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py"
    tree = ast.parse(runner.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "_SUBPROCESS_WORKER"
            for target in node.targets
        ):
            return ast.literal_eval(node.value)
    raise AssertionError("_SUBPROCESS_WORKER source not found")


def test_worker_returns_json_when_stdout_inherits_nonblocking_flag():
    """Julia may leave fd 1 nonblocking; the result frame must still be complete."""
    payload = {
        "pkg_root_parent": str(Path(__file__).resolve().parents[3]),
        "method": "unknown_method_for_output_transport_test",
        "kwargs": {
            "X": [[1.0], [2.0]],
            "y": [1.0, 2.0],
            "var_names": ["x"],
            "description": "stdout transport regression",
            "metadata": {},
        },
    }
    encoded = base64.b64encode(pickle.dumps(payload))

    def set_nonblocking_stdout():
        import fcntl
        flags = fcntl.fcntl(1, fcntl.F_GETFL)
        fcntl.fcntl(1, fcntl.F_SETFL, flags | os.O_NONBLOCK)

    proc = subprocess.Popen(
        [sys.executable, "-c", _worker_source()],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        preexec_fn=set_nonblocking_stdout,
    )
    stdout, stderr = proc.communicate(input=encoded, timeout=30)

    assert proc.returncode == 0, stderr.decode(errors="replace")
    result = json.loads(stdout.decode("utf-8"))
    assert result == {
        "success": False,
        "error": "Unknown method: unknown_method_for_output_transport_test",
    }
