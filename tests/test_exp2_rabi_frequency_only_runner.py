from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "ci" / "run_exp2_rabi_frequency_only.sh"


def test_rabi_frequency_runner_is_strictly_single_equation_and_extrapolation_only():
    source = SCRIPT.read_text(encoding="utf-8")
    assert 'EQUATION_NAME="Rabi frequency of two-level atom in magnetic field"' in source
    assert 'FEYNMAN_ID="III.7.38"' in source
    assert 'DOMAIN="feynman_quantum"' in source
    assert '--test "${FEYNMAN_ID}"' in source
    assert "--extrap" in source
    assert "--no-llm-cache" in source
    assert "--no-checkpoint" in source
    assert "--hybrid-implementation v50_2" in source
    assert "for DOMAIN_ID in" not in source
    assert "FEYNMAN_DOMAINS" not in source


def test_rabi_frequency_runner_refuses_to_reuse_output_directory():
    source = SCRIPT.read_text(encoding="utf-8")
    assert '[[ ! -e "${OUTPUT_DIR}" ]]' in source
    assert "refusing to reuse results/checkpoints" in source
