"""AUDIT L37: result exports write null + status, never bare -Infinity.
Checkpoint serializers are asserted per-suite because their contracts differ."""
import ast
import io
import json
from pathlib import Path

import pytest

BENCH = Path(__file__).resolve().parents[1] / "benchmarks"
SUITES = ["run_comparative_suite_benchmark_v2.py", "run_comparative_suite_benchmark_pca.py"]
def _ns(name):
    lines = (BENCH / name).read_text(encoding="utf-8").splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines)
              if "# --- BEGIN null-json helpers" in line]
    ends = [i for i, line in enumerate(lines)
            if "# --- END null-json helpers" in line]
    assert len(starts) == 1 and len(ends) == 1 and starts[0] < ends[0], (
        f"{name}: helper markers are missing, duplicated, or misordered"
    )

    tree = ast.parse("".join(lines[starts[0] + 1:ends[0]]), filename=name)
    nodes = tree.body
    expected_names = ["_status_of", "_nulls", "_dump_json_null"]
    valid = (
        len(nodes) == 5
        and isinstance(nodes[0], ast.Import)
        and [(a.name, a.asname) for a in nodes[0].names] == [("math", "_jmath")]
        and isinstance(nodes[1], ast.Import)
        and [(a.name, a.asname) for a in nodes[1].names] == [("numbers", "_jnum")]
        and all(isinstance(n, ast.FunctionDef) for n in nodes[2:])
        and [n.name for n in nodes[2:]] == expected_names
    )
    assert valid, f"{name}: unexpected statements or imports in helper block"

    ns = {"json": json, "np": pytest.importorskip("numpy")}
    exec(compile(tree, name, "exec"), ns)
    return ns


@pytest.mark.parametrize("name", SUITES)
def test_helpers_write_strict_json_with_null(name):
    ns = _ns(name)
    buf = io.StringIO()
    ns["_dump_json_null"](
        {"r2": float("-inf"), "rmse": float("inf"), "x": [float("nan"), 0.5], "r2_status": ns["_status_of"](float("-inf"))},
        buf, indent=2)
    s = buf.getvalue()
    assert "Infinity" not in s and "NaN" not in s
    d = json.loads(s, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
    assert d["r2"] is None and d["rmse"] is None and d["x"] == [None, 0.5]
    assert d["r2_status"] == "failed"


@pytest.mark.parametrize("name", SUITES)
def test_status_and_numpy_floats(name):
    np = pytest.importorskip("numpy")
    ns = _ns(name)
    assert ns["_status_of"](0.9) == "ok" and ns["_status_of"](None) == "failed"
    assert ns["_status_of"](True) == "failed"
    out = ns["_nulls"]({"a": np.float32("inf"), "b": np.float64("nan"), "c": np.float64(1.5), "d": 3})
    assert out == {"a": None, "b": None, "c": 1.5, "d": 3}
    # Extended NumPy floats and arrays must not leak bare NaN/Infinity tokens.
    extended = np.longdouble("nan")
    array_out = ns["_nulls"]({"extended": extended, "array": np.array([1.0, np.nan, np.inf])})
    assert array_out == {"extended": None, "array": [1.0, None, None]}
    buf = io.StringIO()
    ns["_dump_json_null"](array_out, buf)
    strict = json.loads(buf.getvalue(), parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
    assert strict == {"extended": None, "array": [1.0, None, None]}


@pytest.mark.parametrize("name", SUITES)
def test_wiring_in_suite_source(name):
    t = (BENCH / name).read_text(encoding="utf-8")
    tree = ast.parse(t, filename=name)
    helper_defs = [
        node for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "_dump_json_null"
    ]
    export_calls = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "_dump_json_null"
    ]
    assert len(helper_defs) == 1, f"{name}: expected one _dump_json_null definition"
    assert len(export_calls) >= 3, f"{name}: expected at least three strict-JSON export call sites"
    assert '"r2_status":    _status_of(self.r2)' in t and '"rmse_status":  _status_of(self.rmse)' in t
    # v2 normalizes non-finite checkpoint metrics to JSON null; PCA keeps
    # its legacy default=str serializer. Both checkpoint writers stay atomic.
    checkpoint_methods = [
        node for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "save_checkpoint"
    ]
    assert checkpoint_methods, f"{name}: expected save_checkpoint implementation"
    checkpoint_calls = [
        node for method in checkpoint_methods
        for node in ast.walk(method)
        if isinstance(node, ast.Call)
    ]
    if name == "run_comparative_suite_benchmark_v2.py":
        assert any(
            isinstance(node.func, ast.Name) and node.func.id == "_dump_json_null"
            for node in checkpoint_calls
        ), f"{name}: checkpoint must use the strict-JSON null serializer"
    else:
        assert any(
            isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "json" and node.func.attr == "dump"
            and len(node.args) >= 2
            and isinstance(node.args[0], ast.Name) and node.args[0].id == "payload"
            and isinstance(node.args[1], ast.Name) and node.args[1].id == "f"
            and any(k.arg == "default" and isinstance(k.value, ast.Name)
                    and k.value.id == "str" for k in node.keywords)
            for node in checkpoint_calls
        ), f"{name}: PCA checkpoint must preserve default=str serialization"
    assert any(
        isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "os" and node.func.attr == "replace"
        for node in checkpoint_calls
    ), f"{name}: checkpoint must be atomically replaced"
