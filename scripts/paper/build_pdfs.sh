#!/usr/bin/env bash
# Regenerate the exp1_v4c tables, compile the manuscript and supplements, and put the PDFs in paper/.
set -euo pipefail
cd "$(dirname "$0")/../.."
python3 scripts/paper/make_v4c_tex.py
python3 scripts/paper/make_exp1_defi_tex.py
out=$(mktemp -d)
cd paper
# the supplements read the main paper's labels, so it is built first
for f in jmlr_paper_main_skeleton supp_benchmark_report_skeleton supp_routing_improvements_skeleton; do
  TEXINPUTS=".:..:$out:" BIBINPUTS=".:..:" latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir="$out" "$f.tex"
  cp "$out/$f.pdf" .
done
