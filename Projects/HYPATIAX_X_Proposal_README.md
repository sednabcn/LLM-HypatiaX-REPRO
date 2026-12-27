# HYPATIAX-X funding proposal drafts

The EPSRC and Innovate UK versions describe the same 24-month programme, with distinct funding-facing narratives. They are alternative or carefully reconciled funding routes; do not submit duplicate costs. The documents are not submitted applications.

Each PDF was rendered from the same structured content as the corresponding LaTeX source, using a separate PDF renderer. The LaTeX was not compile-tested in the authoring environment because the TeX distribution lacked the article class and package bundle. To build locally with a complete TeX Live installation, from this directory run:

```sh
latexmk -pdf HYPATIAX_X_Revised_24_Month_Proposal_EPSRC.tex
latexmk -pdf HYPATIAX_X_Revised_24_Month_Proposal_Innovate_UK.tex
```

Keep the four image files in this directory. The HDS v50.2 and historical v3c/PCA diagrams are the original repository images; the cover and schedule graphics are new. Both PDFs embed these images. The schedule and all step-level deliverables are proposed results, not achievements. The budget is illustrative; named host, staff, partners and competition remain to be confirmed.

Repository evidence is referenced at the pinned source commit. No experiments were launched during proposal preparation.

## Installing LaTeX and compiling on Ubuntu/Debian

The root `requirements.txt` is for Python only. It links to
`Projects/requirements-texlive.txt`, a separate system-package manifest
used by the dedicated GitHub Actions workflow. From the repository root:

```bash
sudo apt-get update
grep -Ev '^[[:space:]]*(#|$)' Projects/requirements-texlive.txt | xargs sudo apt-get install -y --no-install-recommends
cd Projects
latexmk -pdf -interaction=nonstopmode -halt-on-error HYPATIAX_X_Revised_24_Month_Proposal_EPSRC.tex
latexmk -pdf -interaction=nonstopmode -halt-on-error HYPATIAX_X_Revised_24_Month_Proposal_Innovate_UK.tex
```

The `Build HYPATIAX-X funding proposals` workflow installs the manifest
on Ubuntu 24.04, checks TeX packages, compiles the LaTeX documents and
uploads the PDFs and diagnostics. It only builds documents; it does not
run experiments or install the machine-learning Python environment.
The existing `paper/jmlr2e.sty` and `paper/references.bib` are available
through the workflow's TeX/BibTeX search paths; the proposals currently
retain their funding-specific formatting and explicit reference lists.
The committed separately-rendered PDFs will not be overwritten automatically.
