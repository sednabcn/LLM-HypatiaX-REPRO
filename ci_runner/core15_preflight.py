#!/usr/bin/env python3
"""Isolated, offline-first Core-15 preflight and explicitly gated one-equation smoke.

Default mode performs local checks only: it does not call a provider, import PySR,
initialize Julia, or launch an experiment. The smoke mode is deliberately opt-in.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROTOCOL = ROOT / "config" / "fresh_rerun.yaml"
PINNED_PACKAGES = {
    "pysr": "2.0.0a1",
    "anthropic": "0.73.0",
    "torch": "2.12.1+cpu",
    "numpy": "2.3.5",
    "scipy": "1.16.3",
    "sympy": "1.14.0",
    "pandas": "2.3.3",
    "scikit-learn": "1.7.2",
    "PyYAML": "6.0.3",
}
CACHE_VARIABLES = (
    "HYPATIAX_LLM_CACHE_DIR",
    "HYPATIAX_LLM_REPLAY_DIR",
    "HYPATIAX_LLM_FREEZE_CACHE",
)
CHECKPOINT_NAME = "exp1_ablation_checkpoint.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_output(*args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(ROOT), *args], text=True, stderr=subprocess.STDOUT
    ).strip()


def require_clean_checkout() -> str:
    status = git_output("status", "--porcelain", "--untracked-files=all")
    if status:
        raise RuntimeError("checkout is not clean; commit/stash changes before preflight")
    return git_output("rev-parse", "HEAD")


def validate_results_dir(raw: str) -> Path:
    path = Path(raw).expanduser()
    if not path.is_absolute():
        raise ValueError("--results-dir must be an absolute path")
    # Resolve the existing parent before creating the leaf so symlinked paths
    # cannot evade the outside-repository check.
    path = path.resolve()
    if path == ROOT or ROOT in path.parents:
        raise ValueError("--results-dir must be outside the repository checkout")
    if path.exists():
        if not path.is_dir():
            raise ValueError("--results-dir exists and is not a directory")
        checkpoint = path / CHECKPOINT_NAME
        if checkpoint.exists():
            raise ValueError(f"refusing existing checkpoint: {checkpoint}")
        if any(path.iterdir()):
            raise ValueError("--results-dir must be new or empty; refusing to reuse artifacts")
    else:
        path.mkdir(parents=True, exist_ok=False)
    return path


def check_runtime(*, check_julia: bool = True) -> dict[str, Any]:
    result: dict[str, Any] = {
        "python": sys.version,
        "python_version_ok": sys.version_info[:2] == (3, 12),
        "platform": platform.platform(),
        "packages": {},
        "julia": None,
    }
    for package, expected in PINNED_PACKAGES.items():
        try:
            actual = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            actual = None
        result["packages"][package] = {
            "actual": actual,
            "expected": expected,
            "ok": actual == expected,
        }
    if check_julia:
        try:
            completed = subprocess.run(
                ["julia", "--version"], check=True, capture_output=True,
                text=True, timeout=10,
            )
            version_text = (completed.stdout or completed.stderr).strip()
            result["julia"] = {
                "version": version_text,
                "ok": "1.11." in version_text,
            }
        except (OSError, subprocess.SubprocessError) as exc:
            result["julia"] = {"version": None, "ok": False, "error": str(exc)}
    return result


def load_protocol(path: Path) -> dict[str, Any]:
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError("PyYAML is required to parse the fresh protocol") from exc
    value = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(value, dict):
        raise ValueError("fresh protocol root must be a YAML mapping")
    if any("expected" in section for section in (value.get("benchmarks") or {}).values()):
        raise ValueError("fresh protocol must not contain historical expected-result targets")
    return value


def build_manifest(protocol: Path, results: Path, commit: str,
                   runtime: dict[str, Any]) -> dict[str, Any]:
    source_paths = [
        ROOT / "ci_runner/core15_preflight.py",
        ROOT / "hypatiax/experiments/benchmarks/exp1_ablation.py",
        ROOT / "hypatiax/experiments/benchmarks/exp1_ablation_contracts.py",
        ROOT / "requirements.txt",
        ROOT / "pyproject.toml",
    ]
    return {
        "schema": "core15_isolated_preflight_v1",
        "status": "preflight_blocked",
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "repository_commit": commit,
        "repository_clean_at_start": True,
        "protocol_file": str(protocol),
        "protocol_sha256": sha256_file(protocol),
        "source_sha256": {
            str(path.relative_to(ROOT)): sha256_file(path) for path in source_paths
        },
        "runtime": runtime,
        "results_dir": str(results),
        "checkpoint_path": str(results / CHECKPOINT_NAME),
        "cache_environment": {name: os.environ.get(name) for name in CACHE_VARIABLES},
        "provider_key_present": bool(os.environ.get("ANTHROPIC_API_KEY")),
        "execution": {
            "provider_calls_started": False,
            "pysr_execution_started": False,
            "benchmark_started": False,
        },
    }


def runtime_errors(runtime: dict[str, Any]) -> list[str]:
    errors = []
    if not runtime["python_version_ok"]:
        errors.append("requires Python 3.12.x")
    errors.extend(
        f"{name} version mismatch: expected {row['expected']}, got {row['actual']}"
        for name, row in runtime["packages"].items() if not row["ok"]
    )
    julia = runtime.get("julia")
    if julia is not None and not julia.get("ok"):
        errors.append("requires Julia 1.11.x on PATH")
    return errors


def build_smoke_environment(
    protocol_data: dict[str, Any], results: Path, base_env: dict[str, str]
) -> dict[str, str]:
    """Build smoke inputs from the frozen protocol, not inherited shell overrides."""
    model = protocol_data.get("llm_model")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("fresh protocol must declare a non-empty llm_model")
    seeds = protocol_data.get("seeds") or {}
    if not isinstance(seeds, dict):
        raise ValueError("fresh protocol seeds must be a mapping")
    raw_seed = seeds.get("pysr_seed", seeds.get("default", 42))
    # Do not let int() silently truncate floats or coerce booleans: either
    # would make the effective seed differ from the frozen protocol value.
    if isinstance(raw_seed, bool) or not isinstance(raw_seed, (int, str)):
        raise ValueError("fresh protocol pysr_seed must be an integer")
    try:
        seed = int(raw_seed)
    except ValueError as exc:
        raise ValueError("fresh protocol pysr_seed must be an integer") from exc

    try:
        temperature = float(protocol_data["llm_temperature"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("fresh protocol must declare numeric llm_temperature=0.25") from exc
    if not math.isfinite(temperature) or temperature != 0.25:
        raise ValueError(
            "Core-15 smoke requires frozen protocol llm_temperature=0.25"
        )

    env = dict(base_env)
    for name in CACHE_VARIABLES:
        env.pop(name, None)
    env.update({
        "RESULTS_DIR": str(results),
        "EXP1_ABLATION_CHECKPOINT": str(results / CHECKPOINT_NAME),
        "LLM_MODEL": model.strip(),
        "ONE_EQUATION": "1",
        "N_CORE15_TASKS": "1",
        "SHARD_INDEX": "0",
        "N_SHARDS": "1",
        "PYSR_SEED": str(seed),
        "POPULATIONS": "1",
        "N_ITERATIONS": "5",
        "PYSR_TIMEOUT": "90",
        "METHOD_TIMEOUT": "120",
        "HYPATIA_MAX_RETRIES": "1",
        "PYSR_POST_PROC_BUDGET": "30",
        "HYPATIAX_DISABLE_HARDCODED": "1",
        "HYPATIAX_DISABLE_PROMPT_HINTS": "1",
        "HYPATIAX_STRICT": "1",
        "HYPATIAX_R2_SIGN_FLIP": "0",
        "LLM_TEMPERATURE": "0.25",
        "HYPATIAX_RETRY_FAILED": "0",
    })
    return env


def prepare_smoke_environment(
    protocol_data: dict[str, Any], results: Path, base_env: dict[str, str]
) -> dict[str, str]:
    """Validate all local smoke prerequisites before recording execution intent."""
    api_key = base_env.get("ANTHROPIC_API_KEY", "")
    if not isinstance(api_key, str) or not api_key.startswith("sk-"):
        raise RuntimeError("smoke mode requires ANTHROPIC_API_KEY in the environment")
    return build_smoke_environment(protocol_data, results, base_env)


def launch_smoke_process(
    manifest: dict[str, Any], manifest_path: Path,
    command: list[str], cwd: Path, env: dict[str, str],
) -> Any | None:
    """Persist execution-started flags only after the child process is created."""
    manifest["status"] = "smoke_launching"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    try:
        process = subprocess.Popen(command, cwd=cwd, env=env)
    except OSError as exc:
        manifest["status"] = "smoke_failed"
        manifest["smoke_error"] = str(exc)
        manifest_path.write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        return None

    manifest["status"] = "smoke_started"
    manifest["execution"]["provider_calls_started"] = True
    manifest["execution"]["pysr_execution_started"] = True
    manifest["execution"]["benchmark_started"] = True
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return process


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", required=True,
                        help="new/empty absolute directory outside the checkout")
    parser.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL)
    parser.add_argument("--mode", choices=("preflight", "smoke"), default="preflight")
    parser.add_argument("--allow-live-provider-calls", action="store_true")
    parser.add_argument("--allow-pysr-execution", action="store_true")
    args = parser.parse_args()

    if args.mode == "smoke" and not (
        args.allow_live_provider_calls and args.allow_pysr_execution
    ):
        parser.error("smoke mode requires BOTH --allow-live-provider-calls and --allow-pysr-execution")
    if args.mode == "preflight" and (
        args.allow_live_provider_calls or args.allow_pysr_execution
    ):
        parser.error("execution approvals are only valid with --mode smoke")

    protocol = args.protocol.expanduser().resolve()
    if not protocol.is_file():
        parser.error(f"protocol file not found: {protocol}")

    try:
        commit = require_clean_checkout()
        results = validate_results_dir(args.results_dir)
        protocol_data = load_protocol(protocol)
        # A successful preflight must guarantee that the one-equation smoke
        # inputs can be constructed from this protocol before advertising readiness.
        build_smoke_environment(protocol_data, results, os.environ)
        runtime = check_runtime(check_julia=True)
        manifest = build_manifest(protocol, results, commit, runtime)
        errors = runtime_errors(runtime)
        if any(os.environ.get(name) for name in CACHE_VARIABLES):
            errors.append("inherited LLM cache/replay/freeze-cache variables must be unset")
        if errors:
            manifest["blockers"] = errors
            manifest_path = results / "core15_preflight_manifest.json"
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"status": "blocked", "blockers": errors,
                              "manifest": str(manifest_path)}, indent=2))
            return 2

        manifest["status"] = (
            "ready_for_explicit_smoke" if args.mode == "preflight"
            else "preflight_passed_smoke_not_started"
        )
        manifest["protocol_controls"] = {
            key: protocol_data.get(key) for key in (
                "run_id", "seeds", "llm_model", "llm_temperature",
                "llm_retries", "llm_k_runs", "pysr", "fresh_run_controls",
            )
        }
        manifest_path = results / "core15_preflight_manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        if args.mode == "preflight":
            print(json.dumps({"status": "ready_for_explicit_smoke",
                              "manifest": str(manifest_path),
                              "runtime": runtime}, indent=2))
            return 0

        try:
            env = prepare_smoke_environment(protocol_data, results, os.environ)
        except (RuntimeError, ValueError) as exc:
            manifest["status"] = "smoke_blocked"
            manifest["blockers"] = [str(exc)]
            manifest_path.write_text(
                json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
            )
            raise
        command = [
            sys.executable, str(ROOT / "hypatiax/experiments/benchmarks/exp1_ablation.py")
        ]
        process = launch_smoke_process(manifest, manifest_path, command, ROOT, env)
        if process is None:
            completed = None
        else:
            return_code = process.wait()
            manifest["smoke_exit_code"] = return_code
            manifest["status"] = "smoke_completed" if return_code == 0 else "smoke_failed"
            completed = process
        manifest["repository_clean_after_smoke"] = not bool(
            git_output("status", "--porcelain", "--untracked-files=all")
        )
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": manifest["status"],
                          "exit_code": manifest.get("smoke_exit_code"),
                          "manifest": str(manifest_path)}, indent=2))
        return 0 if completed is not None and completed.returncode == 0 else 1
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"CORE15 PREFLIGHT ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
