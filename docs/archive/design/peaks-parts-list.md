# Parts-list peaks as ISM seed candidates

## Motivation

The prior `ATAC-peak-seeds` branch (PR #75) established the negative result:
raw ATAC specificity from the 640K zebrahub peak table does not predict DanioDecima
expression specificity. Peaks selected by per-celltype log-gap accessibility and
extracted at their midpoint scored *worse* than random 200 bp sequences on MHB
(-0.06 vs 0.02 log-gap) and only marginally above random on adaxial (0.19 vs 0.06).

This pipeline tests a stronger prior. The V3 peaks parts list
(`/hpc/scratch/group.data.science/yang-joon.kim/peak-parts-list-motifs/`)
differs from the raw ATAC ranking in three ways:

1. **V3 z-score** is leave-one-out, celltype-level, so it separates celltype
   specificity from temporal dynamics — the main failure mode of the prior
   per-timepoint log-gap ranking.
2. **Per-peak motif annotations** (`V3_top200_motif_positions.csv`) give exact
   coordinates of every enriched-TF FIMO hit inside the 200–1000 bp peak.
3. **`has_motif_support` flag** pre-filters to peaks with ≥3 enriched-TF hits —
   a biology-motivated proxy for "candidate functional enhancer" vs
   passenger/architectural peak.

Together these let us ask: if we extract a **200 bp window centred on the densest
motif cluster** within a top V3 peak, does it give ISM a better warm-start
than random? Faster? Higher ceiling?

## Pipeline

All artefacts live in `scripts/peaks_parts_list/` and
`configs/celltype_mapping_parts_list_to_decima.yaml`.

| Step | Script | Purpose |
| --- | --- | --- |
| 01 | `01_select_candidates.py` | Filter V3 parts list → top-20 peaks/tissue |
| 02 | `02_extract_motif_centered_windows.py` | Pick motif-dense 200 bp window, extract from GRCz11 |
| 03 | `03_validate_seeds_decima.py` | DanioDecima forward pass (log-gap before any ISM) |
| 04 | `04_submit_ism_sweep.sh` | SLURM array wrapper over all sweep conditions |
| 05 | `05_run_ism_one_seed.py` | Single-condition ISM runner (called per array task) |
| 06 | `06_analyze_sweep.py` | Aggregate trajectories → `aggregate.csv`, PNGs, `report.md` |

### Sweep arms

Each tissue runs three arms in one SLURM array job:

| Arm | Source | N | Rationale |
| --- | --- | --- | --- |
| A — random | `generate_random_sequence(200, seed∈{42,0,1,123,999})` | 5 | Baseline |
| B — endogenous | `_archive/scripts-2026-05/seed_exploration/01_prepare_endogenous_sequences.py` output (top DE genes → 200 bp upstream) | 5 | Known-gene prior |
| C — parts-list | Top-5 by Decima log-gap from 03, else top-5 by V3 z-score | 5 | **New arm under test** |

All arms call `decima_optimize(start_sequence=…, target_celltype=…, max_iterations=100,
objective_mode="log_gap")` with the pIGLET14a insertion site — matching Vera's
construct and the cross-locus finding in `MEMORY.md` (optimize at the intended
locus; chr4 sequences don't transfer).

### Window extraction

For `window_strategy="motif_centered"` (default):

1. Parse the peak's enriched-TF list from `top_tfs` (e.g. "GATA1(5), TAL1(4)…").
2. Pull rows from `V3_top200_motif_positions.csv` matching `peak_id` and keep
   hits whose `tf` is in the enriched set.
3. For each hit, consider the 200 bp window centred on its local position
   (clamped to peak bounds); score (n_hits_in_window, Σ FIMO score). Pick the
   best.
4. Fall back to peak midpoint if fewer than `min_enriched_hits` (default 3) fall
   in the best window.

For `window_strategy="peak_midpoint"` (ablation): always peak midpoint ± 100 bp
(matches the prior peak_seeds pipeline).

## Expected outcomes

Three possible results, each informative:

- **Arm C beats Arm A on final log-gap (paired).** Positive result: motif-dense
  natural sequences are useful warm-starts. This would be the main paper finding
  justifying parts-list seeding.
- **Arm C ties A in final log-gap but converges faster (rounds-to-half-max).**
  Still useful — parts-list saves GPU time even if it doesn't raise the ceiling.
- **Arm C ties or loses.** Deepens the prior negative result: even motif-dense
  natural sequences don't help DanioDecima's 524 kb window. The parts list has
  biological value for interpretation but not for model-guided design.

## Phase-2 expansion

Phase 1 scope is the same 5 tissues as the prior peak-seeds run (MHB, muscle,
notochord, hematopoietic, neuron_eye), so we can directly compare both ATAC
ranking approaches on the same cell types.

Phase 2 (only if phase 1 produces ≥1 positive result): expand to all 31
ML_coarse celltypes in the V3 parts list. This requires validating every
Decima celltype-string mapping against `decima_list_celltypes(timepoint='16hpf')`.

## Non-goals

- No new optimizer. Uses existing `decima_optimize` from `decima_tools.py`.
- No FIMO re-scan. Consumes the pre-computed `V3_top200_motif_positions.csv`.
- No LLM/agent integration in phase 1. That comes after the plain-script result
  is in hand.

## Data dependencies

- V3 parts list files at
  `/hpc/scratch/group.data.science/yang-joon.kim/peak-parts-list-motifs/`
- GRCz11 FASTA at `/hpc/reference/.../zebrafish_genome_GRCz11/fasta/genome.fa`
- DanioDecima checkpoint (inherits from `agenticcre.sdk.tools.decima_tools`
  defaults)

## Known constraints

- The `has_motif_support` flag was computed by the zebrahub team at V3 production
  time; we trust it without re-computing.
- Peaks in V3 are 200–1000 bp; peaks shorter than 200 bp get padded from
  flanking genome (rare; a handful of edge cases).
- `_archive/scripts-2026-05/seed_exploration/01_prepare_endogenous_sequences.py` needs to be run
  once per tissue before the sweep to populate arm B; otherwise arm B is
  silently empty and only arms A + C run.
