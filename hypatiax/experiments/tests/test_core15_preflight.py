"""Offline unit tests for the Core-15 isolated preflight entry point."""
import importlib.util
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[3] / "ci_runner" / "core15_preflight.py"
SPEC = importlib.util.spec_from_file_location("core15_preflight", MODULE_PATH)
preflight = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(preflight)


def test_results_directory_must_be_absolute_and_outside_checkout(tmp_path):
    inside = preflight.ROOT / "tmp-core15-preflight-test"
    try:
        try:
            preflight.validate_results_dir(str(inside))
        except ValueError as exc:
            assert "outside the repository" in str(exc)
        else:
            raise AssertionError("repository-local results directory was accepted")
    finally:
        if inside.exists():
            inside.rmdir()

    try:
        preflight.validate_results_dir("relative/results")
    except ValueError as exc:
        assert "absolute path" in str(exc)
    else:
        raise AssertionError("relative results directory was accepted")


def test_results_directory_must_be_empty_and_checkpoint_is_never_reused(tmp_path):
    nonempty = tmp_path / "nonempty"
    nonempty.mkdir()
    (nonempty / "old.json").write_text("{}", encoding="utf-8")
    try:
        preflight.validate_results_dir(str(nonempty))
    except ValueError as exc:
        assert "new or empty" in str(exc)
    else:
        raise AssertionError("nonempty results directory was accepted")

    fresh = tmp_path / "fresh"
    fresh.mkdir()
    (fresh / preflight.CHECKPOINT_NAME).write_text("{}", encoding="utf-8")
    try:
        preflight.validate_results_dir(str(fresh))
    except ValueError as exc:
        assert "existing checkpoint" in str(exc)
    else:
        raise AssertionError("existing checkpoint was accepted")


def test_runtime_gate_reports_python_and_package_drift():
    runtime = {
        "python_version_ok": False,
        "packages": {
            "pysr": {"actual": "1.0", "expected": "2.0.0a1", "ok": False},
            "numpy": {"actual": "2.3.5", "expected": "2.3.5", "ok": True},
        },
        "julia": {"version": "julia version 1.10.0", "ok": False},
    }
    errors = preflight.runtime_errors(runtime)
    assert "requires Python 3.12.x" in errors
    assert "pysr version mismatch: expected 2.0.0a1, got 1.0" in errors
    assert "requires Julia 1.11.x on PATH" in errors


def test_runtime_gate_passes_when_all_declared_versions_match():
    runtime = {
        "python_version_ok": True,
        "packages": {
            "pysr": {"actual": "2.0.0a1", "expected": "2.0.0a1", "ok": True},
        },
        "julia": {"version": "julia version 1.11.2", "ok": True},
    }
    assert preflight.runtime_errors(runtime) == []


def test_smoke_environment_uses_protocol_model_and_seed_not_shell_overrides(tmp_path):
    protocol = {
        "llm_model": "claude-sonnet-4-6",
        "llm_temperature": 0.25,
        "seeds": {"default": 7, "pysr_seed": 123},
    }
    env = preflight.build_smoke_environment(
        protocol,
        tmp_path / "results",
        {
            "LLM_MODEL": "stale-shell-model",
            "PYSR_SEED": "999",
            "LLM_TEMPERATURE": "0.9",
            "HYPATIAX_LLM_CACHE_DIR": "/tmp/old-cache",
            "ANTHROPIC_API_KEY": "sk-test-placeholder",
        },
    )
    assert env["LLM_MODEL"] == "claude-sonnet-4-6"
    assert env["PYSR_SEED"] == "123"
    assert env["LLM_TEMPERATURE"] == "0.25"
    assert "HYPATIAX_LLM_CACHE_DIR" not in env
    assert env["ANTHROPIC_API_KEY"] == "sk-test-placeholder"


def test_smoke_environment_requires_protocol_model():
    try:
        preflight.build_smoke_environment({"seeds": {}}, Path("/tmp/results"), {})
    except ValueError as exc:
        assert "llm_model" in str(exc)
    else:
        raise AssertionError("missing protocol model was accepted")


def test_manifest_fingerprints_protocol_and_source_and_marks_execution_off():
    protocol = MODULE_PATH.parents[1] / "config" / "fresh_rerun.yaml"
    manifest = preflight.build_manifest(
        protocol, Path("/tmp/core15-results"), "a" * 40,
        {"python_version_ok": True, "packages": {}, "julia": {"ok": True}},
    )
    assert manifest["schema"] == "core15_isolated_preflight_v1"
    assert len(manifest["protocol_sha256"]) == 64
    assert "ci_runner/core15_preflight.py" in manifest["source_sha256"]
    assert "hypatiax/experiments/benchmarks/exp1_ablation.py" in manifest["source_sha256"]
    assert all(len(value) == 64 for value in manifest["source_sha256"].values())
    assert manifest["execution"] == {
        "provider_calls_started": False,
        "pysr_execution_started": False,
        "benchmark_started": False,
    }


def test_smoke_environment_rejects_protocol_temperature_drift(tmp_path):
    protocol = {
        "llm_model": "claude-sonnet-4-6",
        "llm_temperature": 0.5,
        "seeds": {"pysr_seed": 42},
    }
    try:
        preflight.build_smoke_environment(protocol, tmp_path / "results", {})
    except ValueError as exc:
        assert "llm_temperature=0.25" in str(exc)
    else:
        raise AssertionError("non-canonical Core-15 temperature was accepted")


def test_smoke_environment_requires_protocol_temperature(tmp_path):
    protocol = {
        "llm_model": "claude-sonnet-4-6",
        "seeds": {"pysr_seed": 42},
    }
    try:
        preflight.build_smoke_environment(protocol, tmp_path / "results", {})
    except ValueError as exc:
        assert "llm_temperature" in str(exc)
    else:
        raise AssertionError("missing protocol temperature was accepted")



def test_prepare_smoke_environment_requires_provider_key_before_execution(tmp_path):
    protocol = {
        "llm_model": "claude-sonnet-4-6",
        "llm_temperature": 0.25,
        "seeds": {"pysr_seed": 42},
    }
    for key in ("", "invalid-key"):
        try:
            preflight.prepare_smoke_environment(
                protocol, tmp_path / "results", {"ANTHROPIC_API_KEY": key}
            )
        except RuntimeError as exc:
            assert "ANTHROPIC_API_KEY" in str(exc)
        else:
            raise AssertionError("invalid provider key was accepted")


def test_prepare_smoke_environment_validates_protocol_before_execution(tmp_path):
    try:
        preflight.prepare_smoke_environment(
            {"llm_model": "", "llm_temperature": 0.25, "seeds": {}},
            tmp_path / "results",
            {"ANTHROPIC_API_KEY": "sk-test-placeholder"},
        )
    except ValueError as exc:
        assert "llm_model" in str(exc)
    else:
        raise AssertionError("invalid smoke protocol was accepted")



def test_launch_smoke_process_does_not_mark_execution_when_spawn_fails(tmp_path, monkeypatch):
    manifest = {
        "status": "preflight_passed_smoke_not_started",
        "execution": {
            "provider_calls_started": False,
            "pysr_execution_started": False,
            "benchmark_started": False,
        },
    }
    manifest_path = tmp_path / "manifest.json"

    def fail_to_spawn(*args, **kwargs):
        raise OSError("executable unavailable")

    monkeypatch.setattr(preflight.subprocess, "Popen", fail_to_spawn)
    process = preflight.launch_smoke_process(
        manifest, manifest_path, ["missing-executable"], tmp_path, {}
    )

    persisted = __import__("json").loads(manifest_path.read_text(encoding="utf-8"))
    assert process is None
    assert persisted["status"] == "smoke_failed"
    assert persisted["smoke_error"] == "executable unavailable"
    assert persisted["execution"] == {
        "provider_calls_started": False,
        "pysr_execution_started": False,
        "benchmark_started": False,
    }


def test_launch_smoke_process_marks_execution_after_successful_spawn(tmp_path, monkeypatch):
    manifest = {
        "status": "preflight_passed_smoke_not_started",
        "execution": {
            "provider_calls_started": False,
            "pysr_execution_started": False,
            "benchmark_started": False,
        },
    }
    manifest_path = tmp_path / "manifest.json"

    class StartedProcess:
        pass

    process = StartedProcess()
    monkeypatch.setattr(preflight.subprocess, "Popen", lambda *args, **kwargs: process)
    result = preflight.launch_smoke_process(
        manifest, manifest_path, ["python"], tmp_path, {}
    )

    persisted = __import__("json").loads(manifest_path.read_text(encoding="utf-8"))
    assert result is process
    assert persisted["status"] == "smoke_started"
    assert all(persisted["execution"].values())


def test_smoke_environment_rejects_non_integer_protocol_seeds(tmp_path):
    base = {
        "llm_model": "claude-sonnet-4-6",
        "llm_temperature": 0.25,
    }
    for invalid_seed in (42.7, True, False, None):
        protocol = {**base, "seeds": {"pysr_seed": invalid_seed}}
        try:
            preflight.build_smoke_environment(protocol, tmp_path / "results", {})
        except ValueError as exc:
            assert "pysr_seed must be an integer" in str(exc)
        else:
            raise AssertionError(
                f"non-integer protocol seed {invalid_seed!r} was accepted"
            )


def test_smoke_environment_accepts_integer_string_protocol_seed(tmp_path):
    protocol = {
        "llm_model": "claude-sonnet-4-6",
        "llm_temperature": 0.25,
        "seeds": {"pysr_seed": "123"},
    }
    env = preflight.build_smoke_environment(protocol, tmp_path / "results", {})
    assert env["PYSR_SEED"] == "123"

