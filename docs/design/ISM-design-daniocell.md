# ISM CRE Design with DanioCell-Finetuned Decima

## Overview

This branch tests ISM (in silico mutagenesis) CRE design using a Decima checkpoint fine-tuned on the **DanioCell** single-cell atlas instead of Zebrahub. DanioCell has 3.4x more pseudobulk tracks (1,047 vs 304), 2.5x denser cell-type × stage coverage, and 14 developmental timepoints (3–120 hpf vs Zebrahub's 10 timepoints at 10 hpf–10 dpf).

### Why DanioCell

| Property | Zebrahub | DanioCell |
|----------|----------|-----------|
| Pseudobulk tracks | 304 | 1,047 |
| Cell types | 154 | 153 |
| Developmental stages | 10 | 14 (3–120 hpf) |
| Cell-type × stage coverage | 19.7% | 48.9% |
| MHB label | `midbrain hindbrain boundary` (1 tp) | `midbrain-hindbrain boundary` (10 tps) |

### DanioCell checkpoint

```
/hpc/scratch/group.data.science/yang-joon.kim/daniodecima-daniocell/experiments/
  daniocell_experiments_20260406_114453/
    pretrained_decima-human_rep0_lr3e-05_seed42/version_0
```

Gene-level Pearson r = 0.381 (matches Zebrahub DanioDecima at 0.38).

---

## Experiments

### Experiment 1: MHB Seed Exploration (DanioCell vs Zebrahub)

- **Target**: `midbrain-hindbrain boundary` at `14-21` hpf (1 target track, 73 background)
- **Seeds**: 5 random (42, 0, 1, 123, 999) + 3 endogenous (mbd3b, si:ch211-212k18.5, sox19a)
- **Objective**: log_gap (ε=0.1), 100 rounds
- **Results**: `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/seed_exploration_mhb/`

**Preliminary results (from first successful run before resubmission):**

| Seed | Round | Log-gap | Target | Background |
|------|-------|---------|--------|------------|
| seed=42 (completed) | 100 | **1.314** | 1.645 | 0.369 |
| seed=123 | 82 | 1.376 | 2.061 | 0.446 |
| seed=0 | 78 | 1.308 | 1.361 | 0.295 |
| endo sox19a | 78 | **1.447** | 1.480 | 0.272 |
| endo mbd3b | 80 | 1.357 | 1.662 | 0.354 |

DanioCell MHB at 14-21 hpf matches Zebrahub's ~1.3 log_gap baseline.

### Experiment 2: Temporal MHB (unique to DanioCell)

- **Target**: `midbrain-hindbrain boundary` at 4 timepoints
- **Seed**: 42 (same for all, isolates temporal effect)
- **Results**: `/hpc/scratch/.../ISM-design-daniocell/mhb_temporal/`

**Preliminary results:**

| Timepoint | BG cell types | Round | Log-gap |
|-----------|--------------|-------|---------|
| 14-21 hpf | 73 | 77 | 1.312 |
| 24-34 hpf | 90 | 73 | 1.616 |
| **48-58 hpf** | **106** | 75 | **2.203** |
| 72-82 hpf | 110 | 74 | 1.795 |

Later timepoints achieve much higher specificity — 48-58 hpf reached 2.2 log_gap (near Zebrahub's auto-design V8 record of 2.184), likely because more background cell types provide a sharper specificity signal.

---

## Objective Function Design — Current vs Future

### Current: Cell-type specificity within a single timepoint

For each run (e.g., MHB @ 48-58 hpf):

```
target:     MHB @ 48-58 hpf           (1 track)
background: all other cell types @ 48-58 hpf  (106 tracks)
objective:  log(target + ε) - log(mean(background) + ε)
```

This optimizes for **"be MHB-specific at this developmental stage"** — but does NOT penalize MHB activity at other timepoints. The CRE could be ON in MHB at all stages.

### Future direction: Joint cell-type + temporal specificity

DanioCell's dense temporal coverage (MHB spans 10 timepoints) enables a fundamentally new class of objective: designing CREs that are specific to both a cell type AND a developmental window.

**Example — "MHB-specific pulse at 48-58 hpf":**

```
target:     MHB @ 48-58 hpf                    (1 track)
background: all other cell types @ 48-58 hpf   (106 tracks)   ← cell-type penalty
          + MHB @ all other 9 timepoints        (9 tracks)     ← temporal penalty
objective:  log(target + ε) - log(mean(background) + ε)
```

**Design options (open questions):**

1. **Simple approach — expand background set**: Include MHB tracks from other timepoints in the background. Easy to implement (just modify the index lists passed to `optimize_sequence()`). But treats temporal off-target as equivalent to cell-type off-target — may be too aggressive.

2. **Weighted temporal penalty**: Separate terms for cell-type specificity and temporal specificity, with tunable weights:
   ```
   score = α * log_gap_celltype + β * log_gap_temporal
   ```
   Where `log_gap_temporal = log(MHB@target_tp + ε) - log(mean(MHB@other_tps) + ε)`.

3. **Temporal pattern objectives**: The codebase already has a `temporal_pattern` mode in `optimize_sequence()` with patterns like `pulse`, `sustained`, `increasing`, `decreasing`. These were designed for Zebrahub's simpler timepoint structure but could be adapted for DanioCell's `stage.group` labels.

4. **Multi-objective / Pareto**: Optimize cell-type specificity and temporal specificity as separate objectives, then select from the Pareto front.

**Biological motivation**: Developmental enhancers are often both tissue-specific AND temporally restricted. Designing a CRE that is ON in MHB only during 48-58 hpf (but not earlier or later) would be a much stronger demonstration of the model's regulatory grammar learning than cell-type specificity alone.

**Before implementing**: We should first analyze whether the current (cell-type-only) ISM naturally produces different CREs at different timepoints. If the designed sequences from the temporal experiment already diverge significantly (Hamming distance, motif composition), that tells us the model implicitly captures temporal information — and explicit temporal penalization would sharpen it further.

---

## Code Changes

### DanioCell checkpoint compatibility (backward-compatible)

The DanioCell checkpoint uses different column names than Zebrahub:
- Cell type: `identity.super` (vs `zebrafish_anatomy_ontology_class_fine`)
- Timepoint: `stage.group` (vs `timepoint`)
- `stage.group` values have leading whitespace (e.g., `' 14-21'`)

**Files modified:**
- `src/agenticcre/tools/zebrafish_decima_tools.py` — whitespace stripping on load + V3 column detection in `filter_celltypes()`
- `src/agenticcre/sdk/tools/decima_tools.py` — V3 column detection in `decima_filter_tasks()` and `decima_list_celltypes()`

### Results location

All results are saved to scratch (not in the git worktree):
```
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/
├── seed_exploration_mhb/     # Exp 1: 5 random + 3 endogenous seeds
├── mhb_temporal/             # Exp 2: 4 timepoints
└── logs/                     # SLURM stdout/stderr
```

---

## Scripts

| Script | Purpose |
|--------|---------|
| `scripts/run-ISM/run_daniocell_seed_exploration.py` | Parameterized ISM runner (cell type, timepoint, seed, checkpoint) |
| `scripts/run-ISM/submit_daniocell_mhb_seeds.sh` | SLURM array: 5 random seeds for MHB @ 14-21 |
| `scripts/run-ISM/submit_daniocell_mhb_endogenous.sh` | SLURM array: 3 endogenous seeds (mbd3b, si:ch211, sox19a) |
| `scripts/run-ISM/submit_daniocell_mhb_temporal.sh` | SLURM array: MHB @ 4 timepoints (seed=42) |
