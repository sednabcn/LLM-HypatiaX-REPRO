import pytest

from hypatiax.experiments.benchmarks.exp2_llm_mode import (
    resolve_exp2_hybrid_llm_settings,
)
from scripts.ci.run_exp2_hybrid_discovery_route_smoke import (
    validate_no_llm_contract,
)


def test_exp2_hybrid_defaults_to_registered_llm_hybrid_mode():
    assert resolve_exp2_hybrid_llm_settings({}) == (True, "hybrid")


@pytest.mark.parametrize("value", ["0", "false", "no", "off"])
def test_exp2_hybrid_explicit_disable_selects_pure_pysr(value):
    assert resolve_exp2_hybrid_llm_settings(
        {"HYPATIAX_EXP2_HYBRID_USE_LLM": value}
    ) == (False, "none")


@pytest.mark.parametrize("value", ["1", "true", "yes", "on"])
def test_exp2_hybrid_explicit_enable_selects_hybrid(value):
    assert resolve_exp2_hybrid_llm_settings(
        {"HYPATIAX_EXP2_HYBRID_USE_LLM": value}
    ) == (True, "hybrid")


def test_exp2_hybrid_rejects_ambiguous_disable_values():
    with pytest.raises(ValueError, match="HYPATIAX_EXP2_HYBRID_USE_LLM"):
        resolve_exp2_hybrid_llm_settings(
            {"HYPATIAX_EXP2_HYBRID_USE_LLM": "sometimes"}
        )


def test_no_llm_route_smoke_requires_provider_not_called_and_mode_none():
    validate_no_llm_contract([
        {"llm_provider_called": False, "llm_mode_active": "none"},
        {"llm_provider_called": False, "llm_mode_active": "none"},
    ])


@pytest.mark.parametrize(
    "direction",
    [
        {"llm_provider_called": True, "llm_mode_active": "hybrid"},
        {"llm_provider_called": None, "llm_mode_active": "none"},
        {"llm_provider_called": False, "llm_mode_active": "hybrid"},
        {"llm_provider_called": False, "llm_mode_active": None},
    ],
)
def test_no_llm_route_smoke_fails_closed_on_missing_or_positive_llm_evidence(direction):
    with pytest.raises(ValueError, match="no-LLM contract violated"):
        validate_no_llm_contract([direction])
