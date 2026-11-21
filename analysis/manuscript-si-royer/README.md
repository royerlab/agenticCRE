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

The reference build uses Python 3.9.21, lxml 5.4.0, pypdf 6.19.0, Inkscape 1.0.2, Poppler 20.11.0 (`pdftocairo`), fontconfig and Liberation Sans Regular and Bold. The verifier also uses PyMuPDF 1.25.3 and Pillow 11.1.0. On the lab cluster these Python packages are available in `~/.conda/envs/litemind_env/bin/python`.

## Print style

- The plates use TabulaTrack's Liberation Sans face and lowercase bold panel letters. A single set of type rules applies across the supplement. [TabulaTrack figure style](https://github.com/royerlab/tabulatrack-paper/blob/55ed0c07646390e13f751d6080008bcd19b847a9/figures/style.py)
- Each canvas is 165.9 mm wide at final placement. Panel letters are 10 pt and most live labels are 7 pt. Dense tables, legends and axes use 6–6.5 pt where required. The two layout modules set spacing against the pinned annotations. [In-silico transcriptomics print guide](https://github.com/royerlab/paper-in-silico-spatiotemporal-transcriptomics/blob/0bbb6ea50ee444942207bde506295c347dc0063b/figures/STYLE_GUIDE.md)
- Category colors and notation follow the original agenticCRE panels. Four bright label colors use darker ink for legibility on paper. The PDF embeds the fonts and the PNG is rendered from that PDF at 300 dpi. Annotations drawn as vector paths in the scientific build retain their original geometry. [Luxar shared manuscript style](https://github.com/royerlab/luxar-paper/blob/a959db53f84b5347f5355aded654c67c84a5c88f/_shared/mpl_style.py)
