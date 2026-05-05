# Parts-list peaks as Decima enhancer candidates — preliminary report

*Branch:* `peaks-parts-list` ·
*Worktree:* `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-peaks-parts-list` ·
*Status:* preliminary, uncommitted

## 1. Summary

We tested whether **motif-centered 200 bp windows from the V3 zebrahub
multiome parts list** can serve as enhancer-candidate sequences for
DanioDecima at the pIGLET14a locus. For each of **7 cell types** (MHB,
epidermis, neural crest, hemangioblasts, hindbrain, optic cup, hatching
gland) we picked the top-20 V3-z-score peaks (require `has_motif_support`,
drop promoter/exonic), extracted a 200 bp window centred on the densest
enriched-TF cluster, and forward-passed each through **two Decima
checkpoints**: Zebrahub-trained (304 tasks) and DanioCell-trained
(1047 tasks).

**Headline finding — the MHB negative result does not generalize:**

| Tissue | Zebrahub mean log-gap | DanioCell mean log-gap | n peaks > 0 (Z / D) |
| --- | --- | --- | --- |
| **Hemangioblasts** | **+0.16** | **+0.62** (max +2.15) | **10/20, 20/20** |
| Neural crest | −0.02 | −0.13 | 8 / 4 |
| Hatching gland | −0.09 | −0.08 | 2 / 3 |
| MHB | −0.07 | −0.95 | 7 / 0 |
| Optic cup | −0.12 | −1.45 | 3 / 0 |
| Hindbrain | −0.18 | −0.57 | 1 / 0 |
| Epidermis | −0.64 | −0.23 | 0 / 5 |

**Hemangioblasts** is the clear standout — both models predict positive
log-gap, consistent with the cooperative GATA1/2/3/4/5/6 + TAL1/bHLH
clusters in those peaks. **MHB, optic cup, and hindbrain peaks** fail
to transfer in DanioCell (mean −0.95 to −1.45) but sit near zero on
Zebrahub. **Within-tissue Spearman(V3 z-score, Decima log-gap)** is null
in 13/14 cases (only Optic cup × DanioCell reaches p = 0.045). DanioCell
is **not** uniformly more pessimistic; the relationship between the two
models is tissue-specific.

**Implication**: ISM warm-start seeding from parts-list peaks is most
likely to pay off for **hemangioblasts** (r=0 already in viable
territory). MHB and optic cup are likely lost causes. Hatching gland and
neural crest are intermediate.

---

## 2. Methods

**Pipeline** (all under `scripts/peaks_parts_list/`):

| Step | Script | What it does |
| --- | --- | --- |
| 01 | `01_select_candidates.py` | Filter V3 parts list → top-20/tissue (drop promoter/exonic, require `has_motif_support`, rank by V3 z-score) |
| 02 | `02_extract_motif_centered_windows.py` | Slide 200 bp window over each peak; pick the window maximising (enriched-TF hit count, Σ FIMO score). Falls back to peak midpoint if < 3 enriched hits. |
| 03 | `03_validate_seeds_decima.py` | Forward-pass each window at pIGLET14a + EBFP cargo. `--decima-version {zebrahub,daniocell}` switches checkpoint. Saves the full prediction array (n_peaks × n_tasks) plus task metadata so log-gap can be recomputed at any (celltype × timepoint) post-hoc. |
| 08 | `08_logap_by_timepoint.py` | Reads `predictions.npy` + `tasks.csv`; recomputes per-peak log-gap at every timepoint bin without another forward pass. |
| 09 | `09_pareto_compare_models.py` | Per-tissue 2-panel Pareto: Zebrahub | DanioCell. Overlays ISM trajectories where available (currently MHB only). |
| 10 | `10_cross_tissue_summary.py` | Aggregates all tissues × both models → boxplot + V3-vs-Decima scatter + summary CSV. |

**Geometry**: pIGLET14a (chr14:32826253), EBFP cargo (717 bp). Always
optimize at the intended insertion site (per the cross-locus finding in
`MEMORY.md`).

**Checkpoints**

| Version | Path | Tasks | Schema |
| --- | --- | --- | --- |
| Zebrahub | `/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/.../version_0/` | 304 | `cell_type` × `timepoint` (`16hpf`) |
| DanioCell | `/hpc/scratch/group.data.science/yang-joon.kim/daniodecima-daniocell/experiments/daniocell_experiments_20260406_114453/.../version_0/` | 1047 | `identity.super` × `stage.group` (`14-21`) |

The DanioCell V3 task schema is supported by the
`agenticCRE-ISM-design-daniocell` worktree's `agenticcre` source. The
SLURM submit script prepends that to `PYTHONPATH` for this run, so the
gReLu env's editable install (currently
`agenticCRE-support-mammalian`) is left untouched.

**Selection details**: 20 candidates per tissue; all met
`has_motif_support = True`. V3 z-score ranges by tissue: hatching gland
107–235, hemangioblasts 64–118, others 18–99. Compute footprint: 14
forward-pass jobs total at ~70 s each on H100/H200 (after one round of
genomepy disk-cache races we recovered from on retry).

---

## 3. Results

### 3.1 Cross-tissue summary

Full table: `results/peaks-parts-list/summary_cross_tissue.csv`. The
in-line table in §1 contains the headline mean log-gap per (tissue, model).

Per-tissue Spearman ρ (V3 z-score, Decima log-gap) is mostly null:
- **Optic cup × DanioCell** is the only significant case (ρ = +0.45,
  p = 0.045).
- Three tissue-model pairs are directionally negative
  (Epidermis, Hatching gland, Hemangioblasts on Zebrahub) — high V3 doesn't
  mean high Decima.
- The cross-tissue *pooled* Zebrahub Spearman is ρ = 0.02 (p = 0.8);
  DanioCell pooled is ρ = 0.43 (p = 1.6 × 10⁻⁷). The DanioCell pooled
  signal is between-tissue (high-V3 tissues like hemangioblasts/hatching
  gland tend toward less-negative DanioCell predictions) — not a per-peak
  signal.

### 3.2 Interpretation

1. **Hemangioblasts is the rescue case.** Both models score these peaks
   positive; biology fits (tightly clustered GATA + TAL1/bHLH motifs).
2. **DanioCell is not uniformly worse than Zebrahub.** It penalises MHB /
   optic cup / hindbrain heavily; for hemangioblasts and epidermis it's
   *less* pessimistic. The original MHB-only "DanioCell adds an
   order-of-magnitude penalty" claim was tissue-specific.
3. **V3 z-score is an across-tissue ranking, not within-tissue.** Within
   any single celltype, peak-rank by V3 z-score does not match peak-rank
   by Decima log-gap. The two metrics measure different things at the
   peak level.
4. **DanioCell timepoint sweep (MHB)**: log-gap monotonically decays
   through later development; best (least negative) at 14-21 hpf. No
   timepoint pushes any MHB peak above 0. (See
   `figures/logap_by_timepoint_daniocell.png` per tissue.)
5. **Locus matters but is not the lever.** Cross-locus work
   (`agenticCRE-ism-construct`) showed log-gap is roughly invariant across
   loci while sequences diverge — so locus mismatch alone wouldn't drop
   log-gap from +1.2 to 0.

### 3.3 Figures

- `results/peaks-parts-list/figures/cross_tissue_logap_box.png` —
  side-by-side box+strip plot, all 7 tissues × 2 models.
- `results/peaks-parts-list/figures/cross_tissue_v3_vs_decima.png` — V3
  z-score vs Decima log-gap, color = tissue, two panels (Zebrahub /
  DanioCell).
- `results/peaks-parts-list/{tissue}/figures/pareto_parts_list_zebrahub_vs_daniocell.png`
  per tissue.
- `results/peaks-parts-list/{tissue}/figures/logap_by_timepoint_{version}.png`
  per (tissue, model).
- `results/peaks-parts-list/midbrain_hindbrain_boundary/figures/pareto_parts_list_vs_ism.{png,pdf}`
  — original single-panel Zebrahub Pareto for MHB, with ISM trajectories
  (kept; not overwritten).

---

## 4. Filepaths to resume

### 4.1 Worktree, branch, design docs
- Worktree: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-peaks-parts-list`
- Branch: `peaks-parts-list` (uncommitted; full `git status` will list every
  artefact below as untracked).
- Design doc: `docs/design/peaks-parts-list.md`
- This report: `docs/research/peaks-parts-list-preliminary.md`
- Handoff (next session): `docs/research/peaks-parts-list-handoff.md`

### 4.2 Inputs
| Source | Path |
| --- | --- |
| V3 parts list | `/hpc/scratch/group.data.science/yang-joon.kim/peak-parts-list-motifs/V3_all_celltypes_top200_peaks_with_motifs.csv` |
| V3 motif positions | same dir, `V3_top200_motif_positions.csv` |
| GRCz11 FASTA | `/hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/fasta/genome.fa` |
| Zebrahub Decima ckpt | `/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/.../version_0/` |
| DanioCell Decima ckpt | `/hpc/scratch/group.data.science/yang-joon.kim/daniodecima-daniocell/experiments/daniocell_experiments_20260406_114453/.../version_0/` |
| Zebrahub MHB ISM trajectories | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/seed-exploration-log-gap-midbrain_hindbrain_boundary/` |
| DanioCell MHB ISM trajectories | `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/seed_exploration_mhb/` |

### 4.3 Per-tissue outputs

Under `results/peaks-parts-list/{tissue}/` for each tissue (7 total):

```
candidates.csv                                  — top-20 V3 peaks
candidates_dropped.csv                          — drop log
seeds.json, seeds.fasta                         — extracted 200 bp windows
decima_validation_{zebrahub,daniocell}.csv      — per-peak log-gap & target/bg
decima_predictions_{version}.npy                — full (20, n_tasks) prediction matrix
decima_predictions_{version}.peak_order.txt     — row order for the .npy
decima_tasks_{version}.csv                      — task metadata snapshot
decima_logap_by_timepoint_{version}.csv         — log-gap per (peak, timepoint)
validation_stats_{version}.json                 — Spearman, mean, range
figures/pareto_parts_list_zebrahub_vs_daniocell.{png,pdf}
figures/logap_by_timepoint_{version}.png
```

MHB also has `decima_validation_zebrahub_vs_daniocell.csv` and the
single-panel `pareto_parts_list_vs_ism.{png,pdf}` from the earlier run.

### 4.4 Cross-tissue artefacts

Top-level under `results/peaks-parts-list/`:

```
summary_cross_tissue.csv          — one row per (tissue, model)
all_peaks_cross_tissue.csv        — tall (peak × model) table
figures/cross_tissue_logap_box.png
figures/cross_tissue_v3_vs_decima.png
all_decima_validation_zebrahub.csv      — concat of zebrahub per-tissue (single-tissue runs)
all_decima_validation_daniocell.csv     — same for DanioCell
logs/validate_*.{out,err}               — SLURM logs (28 files)
```

### 4.5 Config & SLURM
- `configs/celltype_mapping_parts_list_to_decima.yaml` — 11 tissues
  configured, 7 fully run.
- `scripts/peaks_parts_list/submit_validation.sh` — SLURM wrapper. Sets
  `PYTHONPATH` to the daniocell-branch `src/` and prepends
  `LD_LIBRARY_PATH=$CONDA_PREFIX/lib` to dodge the R-libstdc++ collision.
- `scripts/peaks_parts_list/run_post_validation.sh` — login-node helper:
  runs 09 + 08 per tissue + 10 across all.
- `scripts/peaks_parts_list/04_submit_ism_sweep.sh` +
  `05_run_ism_one_seed.py` — written but **not yet executed**. They are
  the entry point for the next session (see handoff doc).

---

*Author: Claude Opus 4.7 + Yang-Joon Kim*
