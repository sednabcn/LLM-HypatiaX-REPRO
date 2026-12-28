# HYPATIAX-X funding proposal drafts

The EPSRC and Innovate UK versions describe the same 24-month programme, with distinct funding-facing narratives. They are alternative or carefully reconciled funding routes; do not submit duplicate costs. The documents are not submitted applications.

The initial PDFs used a separate renderer. The GitHub Actions build now compiles both LaTeX sources using TeX Live and validates the PDFs before publishing them. To build locally with a complete TeX Live installation, from this directory run:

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
Successful builds on `docs/project-figures` publish both validated PDFs back to that branch, provided the source commit is still current. The artifact also includes the LaTeX sources, four figures, and compilation diagnostics. The workflow does not publish to master or change the scientific manuscripts.

## Author and affiliation

Ruperto Pedro Bonet Chaple, PhD, Independent Researcher, London, United Kingdom (ruperto.bonet@modelphysmat.com), as stated in the repository manuscript. Authorship does not establish grant-host eligibility or confirm a named PI, applicant institution or partner.

## 28 December 2026 evidence update

Both proposals now use the [expanded Core-15 scoring audit](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/docs/two-paper-research-programme/paper1/EXPANDED_CORE15_AUDIT.md), preserving the distinction between retrospective evidence and proposed 24-month research. The familiar-equation route result motivates the already planned memorisation controls; no superiority or financial-regime result is claimed. No experiments were launched.
