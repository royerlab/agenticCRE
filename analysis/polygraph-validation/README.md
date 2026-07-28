# Polygraph naturalness — supplementary figure

Reproduction code for the Nature Methods SI figure explaining the k-mer
out-of-distribution (OOD) naturalness score used to QC designed CREs
(`polygraph_score` / `quick_ood_score`; see the `agenticcre.polygraph` engine and
the `zebrafish_cre_catalog` reference).

## What's here (committed)

| File | Role |
|------|------|
| `fig_embed.json` | **Canonical input data** for the figure — real validation numbers, cached so the panels regenerate in seconds without the GPU/engine. |
| `export_polygraph_panels.py` | Renders the **data panels** — c (UMAP), d (OOD histogram), e (calibration) — from `fig_embed.json`. |
| `export_polygraph_schematics.py` | Renders the **schematic panels** — a (reference construction), b (k-mer embedding). |

## What's NOT committed (local-only, gitignored)

`figures/` — the rendered panels (`panel_{a..e}_*.{pdf,svg,png}`). These are
**regenerated on demand** and deliberately kept out of git (see the
`analysis/polygraph-validation/figures/` rule in the repo `.gitignore`). Download
them from the HPC filesystem and edit in Illustrator / Affinity Designer.

## Regenerate

```bash
module load anaconda && conda activate gReLu   # only numpy + matplotlib are needed
python analysis/polygraph-validation/export_polygraph_panels.py
python analysis/polygraph-validation/export_polygraph_schematics.py
# -> writes analysis/polygraph-validation/figures/panel_{a..e}_*.{pdf,svg,png}
```

Each panel is emitted three ways: **`.svg`** (cleanest per-object import; text kept
as text via `svg.fonttype=none`), **`.pdf`** (vector, TrueType-embedded
`pdf.fonttype=42`), and **`.png`** (300 dpi raster). Palette matches the manuscript's
semantic colors (promoter = slate, distal = tan, design = sage, control = red).

## Data provenance (`fig_embed.json`)

The numbers were produced by the polygraph validation run over the
`zebrafish_cre_catalog` reference (n ≈ 4,500 endogenous 200 bp CREs, GRCz11 scATAC)
and the MHB ISM / AutoDesign designs, then PCA(50) → UMAP (`n_neighbors=30`,
`min_dist=0.25`). It holds: 1,500 subsampled reference UMAP points
(`umap.ref`, class 0 = distal / 1 = promoter), 5 design points + naturalness
(`umap.designs`), the within-reference 10-NN distance null (`hist.null`, median
0.0957 / 95th 0.0987), per-design distances/scores (`hist.designs`), the
off-manifold homopolymer distance (0.168), and the calibration summary
(CRE 0.43 / design 0.22 / dinuc-shuffle 0.36 / homopolymer 0.00).

An interactive version of this figure also lives in the Claude Designs project
*AgenticCRE-figures* (`figS_polygraph.jsx`), section `figS`.
