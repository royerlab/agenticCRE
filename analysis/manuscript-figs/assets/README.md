# Figure 1 assets, taken from the author's hand-assembled figure

Two sets of art, both cut from one file and both unredrawn:

```
/hpc/projects/data.science/yangjoon.kim/github_repos/manuscript-agentic-reg-seq-design/figures/Fig_agent_architecture/Fig_agent_architecture.pdf
```

`micrographs/` holds the six zebrafish images as pixels, byte for byte. `cartoons/` holds
53 clips taken from all three panels of the source figure. Each directory has a
`manifest.json` with the measured numbers; this file says what the sets are and how to
place them.

**If you are building a panel, read `CARTOON_GUIDE.md` beside this file first.** It gives
a per-glyph parts list in placement order, says what each cartoon means and how it is
drawn, and records the defects in the original that you must not copy forward.

`fig1_glyphs/` is a third set, cut on 2026-11-08 from the author's later Illustrator Figure 1
(sha256 b0f2a768...) for Figure 2 panel a: the user, the orchestrator face, a speech bubble,
the report sheet and the arrow. `harness/extract_fig1_glyphs.py` writes it and stops if
Figure 1 has moved a glyph; re-run it after the author edits Figure 1.

---

## micrographs/

Six 8-bit RGB PNG files, 748 x 391 px (two are 747 x 391). They form a 3-row by 2-column
grid at the bottom right of panel c of the source figure.

| file | row | column | channel | label in the original |
|---|---|---|---|---|
| `r1c1_control_tbxta_brightfield.png` | 1 | 1 | brightfield + mNeonGreen merged | `-1tbxta:mNeongreen` |
| `r1c2_control_tbxta_mNeonGreen.png` | 1 | 2 | mNeonGreen | `-1tbxta:mNeongreen` |
| `r2c1_design1_C02_brightfield.png` | 2 | 1 | brightfield + mNeonGreen merged | `synthetic enhancer 1: C02` |
| `r2c2_design1_C02_mNeonGreen.png` | 2 | 2 | mNeonGreen | `synthetic enhancer 1: C02` |
| `r3c1_design2_randomseed42_brightfield.png` | 3 | 1 | brightfield + mNeonGreen merged | `synthetic enhancer 2: random_seed_42` |
| `r3c2_design2_randomseed42_mNeonGreen.png` | 3 | 2 | mNeonGreen | `synthetic enhancer 2: random_seed_42` |

In the original each label belongs to the row below it, and the labels for rows 2 and 3
overlap the images above them by about 3.2 pt, because the row gaps are only 3.4 pt and
the labels are about 7 pt tall. A 500 um scale bar is drawn over the bottom edge of row 1,
and its text straddles the gutter between the two columns. Give each row label its own
gutter when you rebuild the grid.

The numbering also conflicts inside the original. The shipped list in panel c ranks
`ISM_random_seed_42` first and `ISM_NOTO16_C02_noto_v2` second, while the micrograph
labels call C02 `synthetic enhancer 1` and random_seed_42 `synthetic enhancer 2`. The
filenames above follow the micrograph labels. Fix the numbering in the new figure and say
which scheme you used.

### These are the published pixels

Each file was decoded and compared element by element with the FlateDecode stream inside
the PDF. All six match exactly. Nothing was converted, inverted, rescaled, gamma-adjusted,
recoloured, cropped or downsampled.

### Do not process them per tile

The three embryos differ in signal, and a per-tile percentile stretch destroys that
difference. Measured on the raw green channel, 99.5th percentile, scaled 0 to 1:

| row | construct | raw green p99.5 |
|---|---|---|
| 1 | control | **0.871** |
| 2 | synthetic enhancer 1 (C02) | 0.310 |
| 3 | synthetic enhancer 2 (random_seed_42) | 0.137 |

Stretching each tile to its own percentile maps all three to the same white point and makes
the three embryos look alike. If the panel needs brightening, apply one display range to all
six files and state that range in the legend.

### Placing them

Each tile sits at 48.2 x 25.2 pt in the source, which is 1117 ppi. At 300 dpi one tile
prints up to 63.3 mm wide, so a two-column block prints up to 126 mm. That clears the
Nature Methods 180 mm double-column width with room over. At 600 dpi the ceiling is 31.7 mm
per tile.

Place them at their native aspect ratio, 748:391 (1.913:1). Do not stretch to fit.

---

## cartoons/

Fifty-three glyphs cut out of the source figure: 35 from old panel a, 9 from old panel b
and 9 from old panel c. Each is a `.pdf` plus a 300 dpi `.png` preview of the same name.
Forty-four are pure vector; nine carry the original raster cell blobs or micrographs.
Every glyph that has text embeds a subset of Avenir-Light, so they render without the font
installed.

The tables below cover the first 24, cut from old panel a. `CARTOON_GUIDE.md` covers all
53, with what each one depicts and which step it stands for.

### Biologist column

| glyph | pt (w x h) | vector | note |
|---|---|---|---|
| `celltype_blob_row` | 104.5 x 29.0 | raster blobs | four blobs, dashed ring on the first, no caption |
| `celltype_blob_row_labeled` | 110.4 x 39.1 | raster blobs | the same plus `celltype of interest` |
| `volcano_plot_annotated` | 147.4 x 102.7 | raster blobs | plot, four small blobs, dashed ring, callout |
| `enhancer_rank_bars_biologist` | 45.6 x 37.2 | yes | three ranked enhancer tracks with TSS arrows |

### AI/ML column

| glyph | pt (w x h) | vector | note |
|---|---|---|---|
| `dna_input_onehot` | 38.0 x 34.5 | yes | ACGTACGT ruler, arrow, one-hot grid |
| `neural_net` | 45.9 x 43.0 | yes | five-layer feed-forward network |
| `rnaseq_tracks` | 66.5 x 69.1 | yes | three coverage traces, shared axis |
| `rnaseq_tracks_titled` | 75.3 x 76.0 | yes | the same with the section heading |
| `gene_model_tss` | 41.2 x 5.7 | yes | four navy exons, TSS arrow |
| `ism_construct_bar` | 45.7 x 9.7 | yes | grey bar plus red enhancer block |
| `ism_heatmap` | 112.8 x 27.8 | yes | ACGT by position, highlighted column |
| `ism_heatmap_with_key` | 112.8 x 37.5 | yes | the same plus the lower-higher key |
| `ism_next_round_arrow` | 25.2 x 37.2 | yes | right-hand elbow and rotated label only |
| `ism_target_offtarget_curve` | 110.9 x 44.3 | yes | target and off-target against iteration |
| `ism_loop_full` | 148.5 x 129.5 | yes | the whole ISM assembly in one piece |

### Computational biologist column

| glyph | pt (w x h) | vector | note |
|---|---|---|---|
| `comp_biologist_panel` | 145.4 x 164.7 | yes | the whole lavender container |
| `enhancer_rank_bars_comp` | 52.0 x 37.0 | yes | three ranked design tracks |
| `motif_scan_track` | 134.0 x 18.0 | yes | TF-motif slab as scanned |
| `motif_addsubtract_track` | 134.0 x 18.0 | yes | the slab after the edit |
| `motif_scan_addsub_assembly` | 138.0 x 137.0 | yes | scan, arrow and edit in one piece |
| `designed_construct_bar` | 54.0 x 17.0 | yes | the designed output construct |

### Wet lab, and the whole band

| glyph | pt (w x h) | vector | note |
|---|---|---|---|
| `wetlab_reporter_construct` | 45.7 x 10.8 | yes | reporter construct on white |
| `wetlab_cell_row` | 104.5 x 29.0 | raster blobs | the four blobs faded back |
| `panelA_full` | 497.8 x 243.5 | raster blobs | the complete old panel a |

### Placing them

A cropped PDF has no margin: its page box is the ink. Scale it and position it; do not
re-crop it.

```latex
\includegraphics[width=36.9mm]{assets/cartoons/celltype_blob_row.pdf}
```

```python
# matplotlib / pdfrw / PyPDF2 style placement: the page box is already tight
w_pt, h_pt = 104.49, 28.96          # from manifest.json -> glyphs.<name>.page_pt
```

The four raster-bearing glyphs sit at 1225 to 1913 ppi, so each tolerates a six-fold
enlargement before any pixel falls under 300 dpi. `manifest.json` carries the exact ceiling
per glyph. The twenty vector glyphs have no ceiling.

### Three limits worth knowing before you lay the figure out

The volcano plot cannot be separated from its `identify top DE genes` callout or from the
four small cell blobs. The callout text starts at x = 106.4 pt and the plot's own red points
run to x = 116 pt, so any rectangle that drops the text also clips data. Take
`volcano_plot_annotated` whole, or regenerate the plot from the differential-expression
table.

Four glyphs cut from inside the lavender container carry its pale background fill:
`enhancer_rank_bars_comp`, `motif_scan_track`, `motif_addsubtract_track` and
`designed_construct_bar`. Place them on a matching background, or take
`motif_scan_addsub_assembly` or `comp_biologist_panel` and keep the container.

The `next round` arrowhead sits over the construct bar, 60 pt left of the arrow's elbow, so
`ism_next_round_arrow` holds only the elbow and the label. Use `ism_loop_full` when the
complete arrow matters.

---

## How the cartoons were cut

```bash
cropglyph.sh IN.pdf OUT.pdf X Y_FROM_TOP W H
```

`pdftocairo -pdf` clips the page to the box and keeps vector. `gs -sDEVICE=bbox` measures
the ink that survived. A second `gs` pass shifts that ink to the origin on a page cut to
fit. The `gs` pass runs with `-dDownsampleColorImages=false` and
`-dColorImageFilter=/FlateEncode`, so embedded rasters cross the crop without
recompression.

Coordinates are points from the page TOP-LEFT, which is what `pdftocairo -x -y` take. Every
box used is recorded in `cartoons/manifest.json` under `crop_box_pt`, so any glyph can be
re-cut wider or narrower from the same source.

A copy of the script sits beside this file:

```
/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/analysis/manuscript-figs/assets/cropglyph.sh
```

It needs `pdftocairo` and `gs`. Neither `pdfcrop`, `pdfjam`, `qpdf` nor `mutool` is
installed on this machine, which is why the recipe uses those two.

## How the row, column and channel were read

Three independent checks agree.

The page content stream was parsed and the transformation matrix of each `/ImN Do` operator
gives each image's exact rectangle on the page. Separately, each extracted image was
correlated against a 300 dpi render of each of the six grid cells, and the
correlation-maximising assignment is identical to the placement result. Separately again,
the pixels settle the channel: column 1 has mean red equal to mean blue equal to mean green,
column 2 has mean red and mean blue near zero.

Construct names are a reading, not a fact. The row labels are recorded verbatim in
`micrographs/manifest.json` as `label_in_original`. Panel c of the source figure lists the
shipped set as `ISM_random_seed_42`, `ISM_NOTO16_C02_noto_v2` and `ISM_NOTO16_C03_foxa2`,
with `ISM_NOTO16_C01_tbxta` kept as a control, and the three row labels match three of those
four names. The manifest flags every construct field with `construct_name_is_inferred`.
