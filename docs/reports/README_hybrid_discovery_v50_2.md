# HybridDiscoverySystem v50.2 method documentation

This directory contains the source materials for the v50.2 method note:

- `hybrid_discovery_system_v50_2.tex`: report source.
- `hybrid_discovery_system_v50_2_diagram.svg`: editable vector diagram source.

Build the report with a LaTeX installation:

```bash
pdflatex hybrid_discovery_system_v50_2.tex
```

Render the diagram as a JPEG with ImageMagick:

```bash
magick -background white hybrid_discovery_system_v50_2_diagram.svg -quality 88 hybrid_discovery_system_v50_2_diagram.jpg
```

The generated PDF/JPEG are build outputs; the committed source files are the reproducible source of record. The method note distinguishes implemented mechanisms, conservative safeguards, and open work. It does not claim a new benchmark success or imply that experiments were rerun.
