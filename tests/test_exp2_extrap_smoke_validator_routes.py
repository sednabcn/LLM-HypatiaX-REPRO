from __future__ import annotations

import pytest

from scripts.ci.validate_exp2_extrap_smoke import _validate_hybrid_method


def _v50_2_result(engine_variant: str) -> dict:
    return {
        "metadata": {
            "benchmark_provenance": {
                "engine": "HybridDiscoverySystem",
                "engine_implementation": "v50_2",
                "engine_version": "5.4",
                "engine_variant": engine_variant,
            },
            "implementation_provenance": {
                "engine_family": "hybrid_discovery",
                "native_v60_pipeline": False,
            },
        }
    }


@pytest.mark.parametrize(
    "variant",
    ["llm_only", "llm_plus_pysr", "pysr_fallback"],
)
def test_v50_2_validator_accepts_explicit_runtime_routes(variant: str) -> None:
    audit = _validate_hybrid_method(_v50_2_result(variant), "case/method6", "v50_2")
    assert audit["engine_implementation"] == "v50_2"
    assert audit["engine_variant"] == variant
    assert audit["native_v60_pipeline"] is False


@pytest.mark.parametrize("variant", ["route_unclassified", "native_v60", "unknown"])
def test_v50_2_validator_rejects_unapproved_or_non_v50_2_routes(variant: str) -> None:
    with pytest.raises(ValueError, match="unexpected V50.2 engine variant"):
        _validate_hybrid_method(_v50_2_result(variant), "case/method6", "v50_2")
