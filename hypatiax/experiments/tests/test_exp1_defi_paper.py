"""The Exp1 DeFi tables in the manuscript match the pinned result files."""
from pathlib import Path

from scripts.paper import make_exp1_defi_tex as gen

PAPER = Path(__file__).resolve().parents[3] / "paper"


def test_tables_are_in_sync():
    contents = gen.blocks()
    seen = set()
    for name in ("jmlr_paper_main_skeleton.tex", "supp_benchmark_report_skeleton.tex"):
        text = (PAPER / name).read_text()
        assert gen.fill(text, contents) == text, f"rerun scripts/paper/make_exp1_defi_tex.py: {name}"
        seen |= {k for k in contents if f"% BEGIN exp1-defi:{k}\n" in text}
    assert seen == set(contents)
