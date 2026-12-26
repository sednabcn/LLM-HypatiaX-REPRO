"""The committed manuscript tables match the committed exp1_v4c records."""
from pathlib import Path

from scripts.paper import make_v4c_tex as gen

ROOT = Path(__file__).resolve().parents[3]
RECORDS = ROOT / "hypatiax/data/results/comparison_results/exp1_v4c/full"


def test_tables_are_in_sync():
    for name, text in gen.build(gen.load(RECORDS)).items():
        assert (ROOT / "paper/exp1" / name).read_text() == text, f"rerun scripts/paper/make_v4c_tex.py: {name}"
