"""Regression contracts for liquidation formula-generation guidance."""

from pathlib import Path

from hypatiax.protocols.experiment_protocol_defi import DeFiExperimentProtocol


RUNNERS = (
    "hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c_4060.py",
    "hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py",
    "hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_pca.py",
    "hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_pca_8020.py",
)


def _by_name(cases, name):
    return next(case for case in cases if case[0] == name)


def test_liquidation_cases_supply_explicit_domain_guidance():
    protocol = DeFiExperimentProtocol()
    cases = protocol._generate_liquidation_tests(10)

    long_case = _by_name(cases, "Liquidation price for leveraged long position")
    short_case = _by_name(cases, "Liquidation price for leveraged short position")

    assert long_case[4]["constants"]["maintenance_margin"] == 0.8
    assert short_case[4]["constants"]["maintenance_margin"] == 0.8
    assert "Long liquidation is below entry" in long_case[4]["formula_guidance"]
    assert "Short liquidation is above entry" in short_case[4]["formula_guidance"]
    assert "leverage denominator" in long_case[4]["formula_guidance"]
    assert "leverage denominator" in short_case[4]["formula_guidance"]


def test_trading_liquidation_cases_supply_same_explicit_conventions():
    cases = DeFiExperimentProtocol()._generate_trading_tests(10)

    long_case = _by_name(cases, "Liquidation Price Long for leveraged long trading position")
    short_case = _by_name(cases, "Liquidation Price Short for leveraged short trading position")

    for case in (long_case, short_case):
        assert case[4]["constants"]["maintenance_margin"] == 0.8
        assert case[4]["formula_guidance"]
    assert "Long liquidation is below entry" in long_case[4]["formula_guidance"]
    assert "Short liquidation is above entry" in short_case[4]["formula_guidance"]


def test_all_four_runners_include_guidance_without_prompting_with_answer_key():
    root = Path(__file__).resolve().parents[1]
    for relative_path in RUNNERS:
        source = (root / relative_path).read_text()
        assert 'formula_guidance = metadata.get("formula_guidance")' in source
        assert "{guidance_block}" in source
        assert "ground_truth_expression" not in source[source.index("def _generate_llm_formula"):source.index("def _hybrid_predict_and_eval")]
