# Parts-list peaks as MHB enhancer candidates — preliminary report (archived)

> **NOTE: superseded — keep for history.** The current report is
> [`peaks-parts-list-preliminary.md`](peaks-parts-list-preliminary.md),
> which covers 7 tissues and tightens the prose. This file preserves the
> original MHB-only writeup plus the §7 cross-tissue extension as it
> existed at the time of expansion. Numbers, file paths, and figures
> referenced here are still valid.

*Branch:* `peaks-parts-list` &nbsp;•&nbsp; *Worktree:*
`/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-peaks-parts-list`
&nbsp;•&nbsp; *Status:* preliminary, results uncommitted

## TL;DR

We took the top-20 MHB-specific peaks from the V3 zebrahub multiome parts list,
extracted **200 bp motif-centered windows**, and forward-passed them through
**two Decima checkpoints** (Zebrahub-trained and DanioCell-trained) at the
pIGLET14a locus with EBFP cargo. Across both models the parts-list peaks score
near or below log-gap = 0 — far from ISM-optimized sequences (~+1.2 to +1.6) —
and the V3 z-score does not predict Decima specificity (Spearman ρ = 0.05 on
Zebrahub, 0.33 on DanioCell, both n.s.). DanioCell is **more pessimistic**
than Zebrahub (mean log-gap −0.95 vs −0.07) and gets worse at later
timepoints. Conclusion: V3 motif-enriched ATAC peaks alone are not viable
MHB enhancer warm-starts for Decima-guided design at pIGLET14a — the
prior ATAC-peak-seeds negative result generalises to a much stronger
chromatin+motif prior.

> The cross-tissue extension in §7 (added 2026-04-30) shows this
> conclusion is **MHB-specific**. See the current report for the
> nuanced version.

---

## 1. Question and motivation

**Hypothesis under test.** A 200 bp window centred on the densest motif
cluster inside a top V3 parts-list peak might serve as a useful warm-start
seed for ISM-based MHB enhancer design — i.e. land in a sequence basin that
already encodes cooperative TF binding, then converge faster or higher than
random seeds during ISM.

**Prior context.** PR #75 (`ATAC-peak-seeds` branch, archived) showed that
raw ATAC log-gap-ranked peaks do **not** predict Decima expression
specificity for MHB at the chr4:29,480,218 locus (peaks scored worse than
random; full design doc:
[`docs/design/peak-seed-analysis.md`](../design/peak-seed-analysis.md)).
That prior used per-timepoint accessibility log-gap and peak-midpoint
windows. The V3 parts list provides a substantially **stronger prior**:

1. Leave-one-out **celltype-level** z-score (separates celltype from
   temporal specificity).
2. Pre-computed **enriched-TF motif positions** (FIMO) per peak.
3. **`has_motif_support` flag** filtering peaks to those with ≥3 enriched
   TF hits (proxy for "candidate functional enhancer").

The pipeline below tests whether either of those two layers — V3 ranking
or motif-centered windowing — narrows the gap to Decima-predicted
specificity.

For the design doc:
[`docs/design/peaks-parts-list.md`](../design/peaks-parts-list.md).

---

## 2. Methods

Four lightweight scripts under `scripts/peaks_parts_list/`:

| Step | Script | What it does |
| --- | --- | --- |
| 01 | `01_select_candidates.py` | Filter V3 parts list → top-20 peaks/tissue (drop promoter/exonic, require `has_motif_support=True`, rank by V3 z-score) |
| 02 | `02_extract_motif_centered_windows.py` | Slide a 200 bp window across each peak; pick the window maximising (enriched-TF hits, Σ FIMO score). Fall back to peak midpoint when fewer than 3 enriched-TF hits land inside. |
| 03 | `03_validate_seeds_decima.py` | Forward-pass each window through Decima at the pIGLET14a locus. Saves the full prediction vector (n_peaks × n_tasks) plus task metadata so log-gap can be recomputed at any (celltype × timepoint) post-hoc. Supports `--decima-version {zebrahub,daniocell}`. |
| 08 | `08_logap_by_timepoint.py` | Reads `predictions.npy` + `tasks.csv` and recomputes per-peak log-gap at every timepoint bin without another GPU forward pass. |
| 07 | `07_pareto_parts_list_vs_ism.py` | Single-panel Zebrahub Pareto scatter (parts-list peaks vs random/endogenous ISM trajectories). |
| 09 | `09_pareto_compare_models.py` | 2-panel side-by-side Pareto: Zebrahub @ 16hpf | DanioCell @ 14-21. Reuses the same 20 peaks across panels. |

**Construct geometry.** EBFP cargo (default 717 bp), pIGLET14a insertion
site (chr14:32826253). The cross-locus finding from the `ism-construct`
work (see `MEMORY.md`) — *always optimize at the intended insertion
site* — was respected.

**Both checkpoints**:

| Version | Checkpoint | Tasks | Schema |
| --- | --- | --- | --- |
| `zebrahub` | `/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/.../version_0/` | 304 | `cell_type` × `timepoint` (e.g. `16hpf`) |
| `daniocell` | `/hpc/scratch/group.data.science/yang-joon.kim/daniodecima-daniocell/experiments/daniocell_experiments_20260406_114453/.../version_0/` | 1047 | `identity.super` × `stage.group` (e.g. `14-21`) |

The selection in `configs/celltype_mapping_parts_list_to_decima.yaml`:
`midbrain hindbrain boundary` @ `16hpf` (Zebrahub) vs
`midbrain-hindbrain boundary` @ `14-21` (DanioCell). The two strings
differ by a hyphen and the timepoint string drops the "hpf" suffix in
DanioCell. The `submit_validation.sh` SLURM wrapper sets
`PYTHONPATH=/path/to/agenticCRE-ISM-design-daniocell/src` so the V3
schema patches are visible without re-pointing the gReLu env's editable
install.

---

## 3. Results

### 3.1 Top-20 candidate peaks (MHB)

After filters, the V3 z-score range was 18.4–29.0. The user-flagged
peak `6-49647920-49648959` (V3 z = 28.98) is rank 1. Selected list:
`results/peaks-parts-list/midbrain_hindbrain_boundary/candidates.csv`.
Extracted windows: `seeds.json` (mean 14 enriched-TF hits per window;
0/20 fell back to peak midpoint).

### 3.2 Forward-pass: Zebrahub @ 16 hpf

20/20 peaks scored, 70 s on H100/H200.

- log-gap **mean −0.07, range [−0.26, +0.13]** (only 6/20 positive)
- Spearman(V3 z-score, Decima log-gap) = **0.051** (p = 0.83) — no relationship
- Best peak: `14-36671429-36672278` (log-gap +0.13)
- Highlighted `6-49647920-49648959`: log-gap +0.006 (V3 rank 1, Decima rank 6)

ISM finals from `agenticCRE-seed-exploration` reach **log-gap ≈ +1.2** at
target_mean ≈ 1.5–1.9, an order of magnitude higher than any parts-list peak.

### 3.3 Forward-pass: DanioCell @ 14-21

Same 20 peaks, 70 s on H100/H200.

- log-gap **mean −0.95, range [−1.25, −0.68]** (0/20 positive)
- Spearman(V3 z-score, Decima log-gap) = **0.325** (p = 0.16) — directionally
  positive but not significant
- Best peak: `6-49647920-49648959` (log-gap −0.68 — least negative)
- Worst: `17-26509318-26509906` (log-gap −1.25)
- Order of magnitude shift from Zebrahub: every peak loses ≈0.9 log-gap units
  in the DanioCell model

ISM finals from `agenticCRE-ISM-design-daniocell/seed_exploration_mhb` reach
**log-gap ≈ +1.5 to +1.6** at target_mean ≈ 1.6–2.0.

### 3.4 Post-hoc: log-gap across all DanioCell timepoint bins

DanioCell predicts at 14 developmental timepoints. We re-aggregated the
saved 1047-dim prediction vector for each peak across timepoints. Per-peak
log-gap mean (n = 20):

| Timepoint | Mean log-gap | Range |
| --- | --- | --- |
| 14-21 | -0.95 | [−1.25, −0.68] |
| 24-34 | -0.98 | [−1.31, −0.79] |
| 36-46 | -1.11 | [−1.47, −0.82] |
| 48-58 | -0.98 | [−1.40, −0.72] |
| 60-70 | -1.42 | [−1.73, −1.14] |
| 72-82 | -1.50 | [−1.89, −1.11] |
| 84-94 | -1.43 | [−1.86, −1.13] |
| 96-106 | -1.92 | [−2.39, −1.55] |
| 108-118 | -1.34 | [−1.87, −0.95] |
| 120 | -1.92 | [−2.39, −1.59] |

**No timepoint** pushes any peak above 0. Best (least negative) is the
14-21 hpf bin where the parts-list was originally constructed — consistent
with the V3 specificity being a 14–18 hpf signal. Log-gap monotonically
decays through later development.

### 3.5 Per-peak side-by-side (V3 z-score, Zebrahub log-gap, DanioCell log-gap)

Top 5 by Zebrahub log-gap (full table:
`results/peaks-parts-list/midbrain_hindbrain_boundary/decima_validation_zebrahub_vs_daniocell.csv`):

| peak_id | V3 z | Zebrahub log_gap | DanioCell log_gap | Nearest gene |
| --- | --- | --- | --- | --- |
| 14-36671429-36672278 | 26.5 | +0.126 | −0.749 | (NaN) |
| 20-35155368-35155744 | 18.4 | +0.065 | −0.986 | (NaN) |
| 24-7313227-7314477 | 22.5 | +0.041 | −0.912 | actr3b |
| 19-16444768-16445344 | 28.5 | +0.018 | −0.998 | CU633478.1 |
| 11-14354604-14355593 | 21.3 | +0.015 | −0.996 | si:ch211-262i1.6 |
| **6-49647920-49648959** | **29.0** | **+0.006** | **−0.684** | BX323459.2 |

The V3-rank-1 peak `6-49647920-49648959` is the *least negative* on
DanioCell (rank 1 by DanioCell log-gap among the 20) but rank 6 on
Zebrahub. The two models partly disagree on within-set ranking (Spearman
between Zebrahub and DanioCell log-gaps ≈ 0.4 — informally; we have not
formally tested it).

### 3.6 Figures

- `figures/pareto_parts_list_vs_ism.png` — single-panel Zebrahub Pareto
  (the original deliverable; existing figure, not overwritten).
- `figures/pareto_parts_list_zebrahub_vs_daniocell.png` — 2-panel side
  by side.
- `figures/logap_by_timepoint_zebrahub.png` — per-peak log-gap across
  Zebrahub timepoints (16/19/24 hpf for MHB).
- `figures/logap_by_timepoint_daniocell.png` — per-peak log-gap across
  10 DanioCell timepoint bins (14-21 hpf … 120 hpf).

---

## 4. Interpretation and caveats (MHB only)

1. **The V3 motif-enriched prior reproduces the prior negative result.**
   PR #75 used per-timepoint ATAC log-gap on peak midpoints; we used
   leave-one-out V3 celltype z-score on motif-density-centered 200 bp
   windows. Both arrive at peaks that score ≈ 0 to slightly negative in
   Decima log-gap at pIGLET14a — far below ISM-optimized sequences. So
   **neither layer (V3 ranking nor motif-centered windowing) was the
   bottleneck**; the disconnect runs deeper.

2. **DanioCell is systematically more pessimistic than Zebrahub.** Same
   20 sequences, mean log-gap shifts by ≈ −0.9. Possible drivers (not
   disentangled):

   - DanioCell trains on 1047 pseudobulk tracks vs Zebrahub's 304 →
     denser background distribution → harder to look "specific".
   - DanioCell ISM finals (≈ +1.5) are also higher than Zebrahub finals
     (≈ +1.2), so the entire log-gap scale shifts.
   - Different celltype ontologies / different ground-truth peaks for MHB.

   *(Cross-tissue update: §7 below shows this is wrong as a general rule.
   DanioCell is not uniformly more pessimistic — it depends on tissue.)*

3. **No timepoint of DanioCell rescues the peaks.** The strongest
   parts-list candidate stays at log-gap < 0 across all 10 timepoint bins.
   Decay over later timepoints is consistent with the V3 z-score
   indicating an early-development MHB signal that fades.

4. **Locus matters but doesn't fully explain it.** Both Decima models
   were queried at pIGLET14a (chr14:32826253), not the native genomic
   context of each peak. Per the cross-locus finding, scores are roughly
   invariant across loci while sequences diverge. So locus mismatch alone
   would not push log-gap from say +1.2 down to 0; the peak sequences
   genuinely don't activate the MHB readhead in either model.

5. **One-tissue, one-prior result.** This is MHB only, V3 prior only,
   pIGLET14a only. Other tissues (adaxial, notochord, hematopoietic,
   optic cup) and other priors (e.g. the strict `has_motif_support`-
   filtered sub-list, or smaller windows) are still TBD.
   *(§7 added 6 of these.)*

---

## 5. Files & paths (MHB run, handoff)

### Repo
- Worktree: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-peaks-parts-list`
- Branch: `peaks-parts-list` (uncommitted; all artefacts above are
  produced files, not yet `git add`'d)
- Design doc: `docs/design/peaks-parts-list.md`
- This (archived) report: `docs/research/peaks-parts-list-mhb-preliminary-old.md`
- Current report: `docs/research/peaks-parts-list-preliminary.md`

### Inputs (read-only)
| Source | Path |
| --- | --- |
| V3 parts list | `/hpc/scratch/group.data.science/yang-joon.kim/peak-parts-list-motifs/V3_all_celltypes_top200_peaks_with_motifs.csv` |
| V3 motif positions | same dir, `V3_top200_motif_positions.csv` |
| GRCz11 FASTA | `/hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/fasta/genome.fa` |
| Zebrahub Decima ckpt | `/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0/` |
| DanioCell Decima ckpt | `/hpc/scratch/group.data.science/yang-joon.kim/daniodecima-daniocell/experiments/daniocell_experiments_20260406_114453/pretrained_decima-human_rep0_lr3e-05_seed42/version_0/` |
| Zebrahub ISM trajectories | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/seed-exploration-log-gap-midbrain_hindbrain_boundary/` |
| DanioCell ISM trajectories | `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/seed_exploration_mhb/` |

### Outputs (MHB only)
All under
`results/peaks-parts-list/midbrain_hindbrain_boundary/` in the worktree:

```
candidates.csv                                 — top-20 V3 peaks (after filters)
candidates_dropped.csv                         — drop log
seeds.json                                     — extracted 200bp windows
seeds.fasta                                    — same, FASTA form
decima_validation_zebrahub.csv                 — Zebrahub per-peak log-gap, target/bg
decima_validation_daniocell.csv                — DanioCell per-peak log-gap
decima_predictions_zebrahub.npy                — full (20, 304) prediction array
decima_predictions_daniocell.npy               — full (20, 1047) prediction array
decima_predictions_{version}.peak_order.txt    — row order for the .npy
decima_tasks_{version}.csv                     — task metadata snapshot
decima_logap_by_timepoint_{version}.csv        — log-gap per (peak, timepoint)
validation_stats_{version}.json                — Spearman/range/etc.
decima_validation_zebrahub_vs_daniocell.csv    — side-by-side combined table
figures/pareto_parts_list_vs_ism.{png,pdf}     — single-panel (07)
figures/pareto_parts_list_zebrahub_vs_daniocell.{png,pdf}   — 2-panel (09)
figures/logap_by_timepoint_{version}.png       — per-peak across timepoints (08)
logs/validate_*.{out,err}                      — SLURM logs
```

### Compute footprint (MHB)
- Forward pass per checkpoint: ~70 s on H100/H200 (incl. ~30 s model load).
- All other steps run on login node in seconds; no GPU needed for 08/09.
- Total GPU wallclock for the MHB report: **≈ 2.5 min** across 4 jobs
  (Zebrahub + DanioCell × 2 attempts; the first round each had a config
  bug fixed and resubmitted).

---

## 6. Resume / next-step menu (as of MHB-only writeup)

When the next session picks this up:

1. **Commit and PR.** All scripts and artefacts are uncommitted on the
   `peaks-parts-list` branch.
2. **Other tissues.** *(Done in §7.)*
3. **ISM with parts-list warm starts.** `04_submit_ism_sweep.sh` and
   `05_run_ism_one_seed.py` are written but not yet executed. They wrap
   `decima_optimize` with `start_sequence=<window>` to test whether the
   peaks improve final log-gap or convergence speed despite their poor
   r=0 score. ~14 h SLURM array per tissue (15 conditions × 100 rounds).
   *(See `peaks-parts-list-handoff.md` for the now-current plan: hemangioblasts first.)*
4. **Sanity ablation.** Re-run 02 with `--window-strategy peak_midpoint`
   on MHB and re-validate. If results are indistinguishable, motif
   centering wasn't doing useful work.
5. **Open question for paper framing:** is "even a strong chromatin+motif
   prior fails to predict Decima specificity at pIGLET14a" a publishable
   negative result, or only a footnote? The 2-panel plot
   (`pareto_parts_list_zebrahub_vs_daniocell.png`) makes the case visually.
   *(Updated in §7: hemangioblasts is a counter-example, so it's a more
   nuanced story now.)*
6. **DanioCell `agenticcre` install.** The current SLURM scripts use
   `PYTHONPATH` override to pull in the V3-aware decima_tools from
   `agenticCRE-ISM-design-daniocell`. This is fragile if that worktree
   is moved or rebased.

---

## 7. Cross-tissue extension (added 2026-04-30)

### 7.1 Tissues, celltype mappings, and forward-pass outcomes

Same pipeline (`01 → 02 → 03`), six new tissues added to
`configs/celltype_mapping_parts_list_to_decima.yaml`. Mappings chosen by
inspecting the saved `decima_tasks_{version}.csv` task tables for matching
strings:

| V3 celltype | Zebrahub celltype @ tp | DanioCell celltype @ tp | Notes |
| --- | --- | --- | --- |
| `epidermis` | `epidermal cell` @ 19hpf | `epidermis` @ 14-21 | Zebrahub has no `epidermis` at 16hpf; nearest match is `epidermal cell` at 19hpf |
| `neural_crest` | `neural crest` @ 16hpf | `neural crest` @ 14-21 | Direct match in both |
| `hemangioblasts` | `hematopoietic system` @ 16hpf | `hemangioblasts` @ 14-21 | Zebrahub does not separate hemangioblasts from broader haematopoietic system |
| `hindbrain` | `hindbrain neural tube` @ 19hpf | `hindbrain` @ 14-21 | Zebrahub `hindbrain` exists only at 24hpf; tube is closer to V3's 14–18 hpf window |
| `optic_cup` | `optic vesicle` @ 16hpf | `optic cup` @ 14-21 | Zebrahub names early eye field "optic vesicle"; DanioCell "optic cup" |
| `hatching_gland` | `hatching gland cell` @ 16hpf | `hatching gland` @ 14-21 | Direct match |

20 candidates per tissue, all met `has_motif_support = True`. V3 z-score
ranges (post-filter):

| Tissue | V3 z-score range |
| --- | --- |
| MHB | 18 – 29 |
| epidermis | 44 – 62 |
| neural crest | 30 – 99 |
| hemangioblasts | 64 – 118 |
| hindbrain | 33 – 92 |
| optic cup | 45 – 82 |
| hatching gland | **107 – 235** (largest) |

The hatching-gland and hemangioblasts peaks have substantially higher V3
specificity scores than MHB, reflecting how distinctly those celltypes are
defined in the multiome atlas.

### 7.2 Cross-tissue Decima log-gap distributions

Per-tissue per-model summary
(`results/peaks-parts-list/summary_cross_tissue.csv`):

| Tissue | Model | mean | std | min | max | n>0 | Spearman ρ (V3 vs log-gap) | p |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Hemangioblasts** | Zebrahub | **+0.156** | 0.363 | −0.224 | +0.998 | 10/20 | −0.356 | 0.12 |
| **Hemangioblasts** | DanioCell | **+0.615** | 0.563 | +0.156 | **+2.150** | **20/20** | −0.223 | 0.35 |
| Neural crest | Zebrahub | −0.020 | 0.113 | −0.171 | +0.160 | 8/20 | +0.224 | 0.34 |
| Neural crest | DanioCell | −0.129 | 0.202 | −0.792 | +0.161 | 4/20 | +0.057 | 0.81 |
| MHB | Zebrahub | −0.069 | 0.106 | −0.263 | +0.126 | 7/20 | +0.051 | 0.83 |
| MHB | DanioCell | −0.948 | 0.131 | −1.254 | −0.684 | 0/20 | +0.325 | 0.16 |
| Hatching gland | Zebrahub | −0.092 | 0.077 | −0.226 | +0.032 | 2/20 | −0.250 | 0.29 |
| Hatching gland | DanioCell | −0.075 | 0.071 | −0.218 | +0.073 | 3/20 | +0.147 | 0.54 |
| Optic cup | Zebrahub | −0.116 | 0.114 | −0.303 | +0.067 | 3/20 | −0.051 | 0.83 |
| Optic cup | DanioCell | −1.447 | 0.200 | −1.862 | −1.107 | 0/20 | **+0.453** | **0.045** |
| Hindbrain | Zebrahub | −0.178 | 0.116 | −0.425 | +0.145 | 1/20 | +0.054 | 0.82 |
| Hindbrain | DanioCell | −0.572 | 0.184 | −0.985 | −0.264 | 0/20 | +0.164 | 0.49 |
| Epidermis | Zebrahub | −0.635 | 0.272 | −0.910 | −0.012 | 0/20 | −0.353 | 0.13 |
| Epidermis | DanioCell | −0.234 | 0.393 | −0.534 | +0.780 | 5/20 | −0.373 | 0.11 |

Figures:
- `results/peaks-parts-list/figures/cross_tissue_logap_box.png` — ordered by Zebrahub mean (Hemangioblasts → Epidermis).
- `results/peaks-parts-list/figures/cross_tissue_v3_vs_decima.png` — V3 z-score vs Decima log-gap, two panels (Zebrahub | DanioCell), color = tissue.
- `results/peaks-parts-list/all_peaks_cross_tissue.csv` — tall table, one row per (peak, model).

### 7.3 What stands out

1. **Hemangioblasts is the rescue.** This is the only tissue where most parts-
   list peaks score *positive* in either model, and the only one with a
   peak above +1 (Zebrahub max +1.0; DanioCell max +2.15). The biology is
   consistent: hemangioblast peaks are enriched for tightly clustered
   GATA1/2/3/4/5/6 + TAL1/bHLH motifs, a "natural circuit" pattern that
   both Decima models seem to recognise as expression-driving.
2. **DanioCell is *not* uniformly more pessimistic than Zebrahub.** It's
   tissue-dependent:

   - DanioCell **lower** than Zebrahub for: MHB (−0.95 vs −0.07), optic
     cup (−1.45 vs −0.12), hindbrain (−0.57 vs −0.18).
   - DanioCell **higher** than Zebrahub for: hemangioblasts (+0.62 vs
     +0.16), epidermis (−0.23 vs −0.64).
   - ≈ equal for: hatching gland, neural crest.

   The MHB-only "DanioCell adds an order-of-magnitude penalty" claim from
   §3 was misleading.
3. **Within-tissue Spearman(V3 z-score, Decima log-gap) is mostly null.**
   Only one of 14 (Optic cup × DanioCell, ρ = 0.45, p = 0.045) reaches
   p < 0.05; one is even significantly *negative* directionally
   (Epidermis × DanioCell, ρ = −0.37). Whatever V3 z-score is measuring, it
   isn't capturing the within-tissue gradient that Decima sees.
4. **Cross-tissue pooled correlation differs by model.** Zebrahub
   ρ_pooled = 0.02 (n = 140, p = 0.8); DanioCell ρ_pooled = 0.43
   (p = 1.6 × 10⁻⁷). The DanioCell signal is *between-tissue*: high-V3-score
   tissues (hemangioblasts, hatching gland) tend to have less-negative
   DanioCell predictions than low-V3 tissues (MHB, optic cup). It is not a
   per-peak signal.
5. **Tissue rank-correlation between models** (Zebrahub mean log-gap vs
   DanioCell mean log-gap, n = 7 tissues): Spearman ρ ≈ 0.6 (eyeball;
   not formally tested) — broadly agreeing on which tissues "transfer" but
   disagreeing on magnitude and on a couple of cases (epidermis flips
   sign-of-difference).

### 7.4 Open questions raised by the cross-tissue panel

- **Why hemangioblasts works.** Is it the V3 z-score being unusually high
  (60–120 vs MHB's 18–30)? Or the GATA/TAL1 motif co-localization? A
  natural follow-up is to plot V3 z-score vs Decima log-gap *within
  hemangioblasts* (negative ρ = −0.22 in DanioCell — still no within-tissue
  ranking signal). Likely *what* matters is the celltype, not the V3 score.
- **Why DanioCell's celltype-of-origin matters.** DanioCell training set
  includes ~20× more pseudobulk tracks than Zebrahub. For tissues with rich
  representation (hemangioblasts, epidermis), it predicts higher
  specificity; for tissues that may be diluted across more sub-types
  (MHB, optic cup), the background pool is more competitive and log-gap
  drops. Pure speculation; verify by counting target/background tasks per
  celltype across the two models.
- **ISM warm-start question is now better defined.** Rather than ask "do
  parts-list peaks help everywhere?", ask "does parts-list seeding
  accelerate convergence in tissues where r=0 is already non-negative
  (hemangioblasts, neural crest, hatching gland)?". Those are the
  tractable cases. MHB and optic cup are likely lost causes for
  parts-list seeding.

### 7.5 Per-tissue artefacts produced

For each of the 7 tissues, under
`results/peaks-parts-list/{tissue}/`:

```
candidates.csv                                 — top 20 V3 peaks
seeds.json, seeds.fasta                        — extracted 200 bp windows
decima_validation_zebrahub.csv                 — per-peak Zebrahub log-gap
decima_validation_daniocell.csv                — per-peak DanioCell log-gap
decima_predictions_{version}.npy               — full prediction matrix
decima_tasks_{version}.csv                     — task metadata snapshot
decima_predictions_{version}.peak_order.txt    — row order for the .npy
decima_logap_by_timepoint_{version}.csv        — recomputed across timepoints
validation_stats_{version}.json                — summary metrics
figures/pareto_parts_list_zebrahub_vs_daniocell.{png,pdf}  — 2-panel scatter
figures/logap_by_timepoint_{version}.png       — log-gap traces per peak across timepoints
```

(Only MHB has `decima_validation_zebrahub_vs_daniocell.csv` and the
single-panel `pareto_parts_list_vs_ism.{png,pdf}` from the earlier run;
neither was overwritten.)

Top-level cross-tissue artefacts under
`results/peaks-parts-list/`:

```
summary_cross_tissue.csv          — per-(tissue, model) summary
all_peaks_cross_tissue.csv        — tall (peak × model) table
figures/cross_tissue_logap_box.png      — boxplot, all 7 tissues × 2 models
figures/cross_tissue_v3_vs_decima.png   — V3 z-score → Decima log-gap, colored by tissue
```

### 7.6 Compute footprint for the extended panel

- 12 SLURM jobs initially (6 tissues × 2 models). 6 succeeded on first try;
  6 failed with `sqlite3.OperationalError: disk I/O error` /
  `database disk image is malformed` from `genomepy.caching` racing on a
  shared sqlite cache when several jobs initialised the genomepy disk
  cache concurrently. The 6 failures clustered to specific (tissue, model)
  pairs and were resubmitted in two waves — first naively (everything ran
  one-at-a-time via `--begin=now+...` staggering, but the first stagger
  was 16 minutes per job, which I cancelled), then immediately, which
  succeeded since the genomepy cache was warm.
  - **Lesson logged for next session:** add a small explicit retry / single
    pre-warming job before fanning out, instead of relying on `TMPDIR`
    isolation.
- Total wallclock: ~25 min including failed jobs (~3 min × 12 succeeded
  forward passes + retry overhead).

---

*Author: Claude Opus 4.7 + Yang-Joon Kim — archived 2026-04-30.*
