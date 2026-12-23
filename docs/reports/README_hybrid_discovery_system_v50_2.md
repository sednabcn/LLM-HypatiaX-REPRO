# HybridDiscoverySystem v50.2 method report

This directory contains the LaTeX report source and editable SVG architecture diagram.

## Build the PDF

From the repository root:

```bash
cd docs/reports
pdflatex -interaction=nonstopmode -halt-on-error hybrid_discovery_system_v50_2.tex
pdflatex -interaction=nonstopmode -halt-on-error hybrid_discovery_system_v50_2.tex
```

The resulting file is `hybrid_discovery_system_v50_2.pdf`.

## Export the diagram to JPG

Using ImageMagick:

```bash
magick -background white -density 180 hybrid_discovery_system_v50_2_diagram.svg -quality 90 hybrid_discovery_system_v50_2_diagram.jpg
```

Alternatively, open the SVG in Inkscape and export it as a JPEG.

## Evidence and interpretation

The report distinguishes diagnostic observations from benchmark acceptance. In particular, the historical diagnostic run discussed in the report is not represented as an official benchmark success. No new experiments are implied by this documentation.

## Files

- `hybrid_discovery_system_v50_2.tex` — report source.
- `hybrid_discovery_system_v50_2_diagram.svg` — editable architecture diagram source.
