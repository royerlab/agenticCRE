# Manuscript SI figures

This directory typesets the 12 figures included by the supplement at manuscript revision `dd74082`. The input is the editable SVG that went into the paper. The original plotting scripts, frozen data and per-figure assertions are in [the agenticCRE scientific build](https://github.com/royerlab/agenticCRE/tree/d85acaa7475b931cfc5eef520e689865e34a124a/analysis/si-brainstorm-2026-09-17). The manuscript's per-figure provenance files record those inputs. The presentation pass adds the source and output checksums to each record.

## Rebuild

Use a manuscript checkout containing `dd7408221078670d51a6639ac33a4b9b3d937a24`. Run the following from this directory, setting the path to the destination worktree. The renderer reads the source artwork from Git, so it can safely rebuild in the same destination on subsequent runs.

```bash
paper=/path/to/agenticCRE-manuscript
python render.py "$paper" --output "$paper"
python verify.py "$paper"
```

Use `--figure SI-03` to render a single figure or set `--output` to a separate preview directory. The full run discovers the figure includes in the pinned supplement. The commented pilot and the supplementary table have separate manuscript status.

The reference build uses Python 3.9.21, lxml 5.4.0, pypdf 6.19.0, Inkscape 1.0.2, Poppler 20.11.0 (`pdftocairo`), fontconfig, Avenir Light, Avenir Roman and Arial for the Greek letters and arrows. The verifier also uses PyMuPDF 1.25.3 and Pillow 11.1.0. On the lab cluster these Python packages are available in `~/.conda/envs/litemind_env/bin/python`.

## Print style

The original SI defines the type hierarchy. Each of its 39 lowercase panel letters is set in 8 pt Avenir Light. Dense labels use 6 pt Avenir Light and the existing emphasized labels use 6 pt Avenir Roman. Selected headings keep their original 8 pt size. The renderer sets these sizes at the manuscript’s final 165.9 mm width. The PDF embeds the fonts and the PNG is rendered from that PDF at 300 dpi. Annotations already drawn as outlines retain their original geometry. [Original agenticCRE supplement](https://github.com/royerlab/agenticCRE-paper/tree/dd7408221078670d51a6639ac33a4b9b3d937a24/supp_figures)

The reference papers informed the placement of labels and keys. TabulaTrack puts a label directly on its calibration reference. SI-06 moves its reference labels toward the sparse end of the data. The transcriptomics benchmark aligns methods in repeated columns. SI-04 gives its overlap column a clear gutter, and SI-05 aligns the three score columns. Luxar’s compression plots share a key across the grid. The SI keeps its existing series colors, with darker ink for four bright label colors. [TabulaTrack calibration](https://github.com/royerlab/tabulatrack-paper/blob/55ed0c07646390e13f751d6080008bcd19b847a9/figures/calibration/design/calibration_si.pdf) · [Transcriptomics benchmark](https://github.com/royerlab/paper-in-silico-spatiotemporal-transcriptomics/blob/0bbb6ea50ee444942207bde506295c347dc0063b/figures/benchmark/benchmark.pdf) · [Luxar compression](https://github.com/royerlab/luxar-paper/blob/a959db53f84b5347f5355aded654c67c84a5c88f/preprint/figs/suppfig/compression.pdf)
