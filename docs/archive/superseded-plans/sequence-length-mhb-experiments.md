# Plan: Sequence Length Effect on Specificity (Concatenation Experiment)

## Context

We have ~16 optimized 200bp MHB enhancer sequences from the seed exploration experiment. The question: if we concatenate multiple top-performing 200bp sequences, do we get higher cell-type specificity? Or does it plateau / increase off-target activity?

This is a **prediction-only** experiment (forward passes through Decima, no optimization). Quick initial test using top-5 sequences.

## What we'll create

Three files in `_archive/scripts-2026-05/sequence_length/`:

### 1. `01_predict_concatenated_lengths.py` (GPU script)

**Input:** Summary CSV with optimized 200bp sequences from seed exploration

**Conditions (~20 predictions):**
- **Individual baselines (5):** Each of top-5 sequences alone (200bp)
- **Top-N concatenated (4):** rank-ordered concatenation → 400bp (#1+#2), 600bp (#1+#2+#3), 800bp, 1000bp
- **Reverse-order (4):** Same groups but reversed order (tests order sensitivity)
- **Random controls (4):** Random DNA at 400/600/800/1000bp
- **Padding controls (4):** Top-1 sequence + random padding to each length

**Implementation:**
- Uses `ZebrafishDecimaTools` class from `src/agenticcre/tools/zebrafish_decima_tools.py`
- Calls `predict_activity(element_sequence, cargo_seq=EBFP_SEQ)` → returns (304,) array
- Stores full 304-dim prediction vectors (all celltypes × timepoints from one forward pass)
- Computes MHB specificity at 16hpf using `filter_celltypes()`
- Saves: `raw_predictions.npz`, `condition_metadata.csv`, summary JSON

**Top-5 sequences** (from summary CSV, sorted by final_specificity):
1. random_seed42 (2.60)
2. random_seed7 (2.56)
3. random_seed2024 (2.51)
4. random_seed37 (2.49)
5. random_seed0 (2.46)

### 2. `02_submit_length_experiment.sh` (SLURM script)

- Single GPU job (not array) — all ~20 predictions take <5 min
- 1 hour wall time, 1 GPU (H100/H200), 64GB RAM
- Genomepy cache isolation in `$TMPDIR`
- Follow pattern from `_archive/scripts-2026-05/seed_exploration/03_submit_seed_exploration.sh`

### 3. `03_analyze_length_experiment.py` (CPU analysis + plots)

Reads saved predictions, generates:
1. **Specificity vs length curve** — main result (200→1000bp)
2. **Celltype profile heatmap** — 25 celltypes at 16hpf × 5 lengths (does off-target go up too?)
3. **Target vs background decomposition** — separate target_mean and background_mean vs length
4. **Order sensitivity** — forward vs reverse at each length
5. **Controls comparison** — optimized vs random vs padding at each length
6. **Temporal profile** — MHB specificity at all timepoints for the 1000bp construct

### Output structure
```
results/sequence-length-mhb/
├── predictions/
│   ├── raw_predictions.npz
│   └── condition_metadata.csv
├── figures/
│   ├── specificity_vs_length.png
│   ├── celltype_profile_heatmap.png
│   ├── target_background_decomposition.png
│   ├── order_sensitivity.png
│   ├── controls_comparison.png
│   └── temporal_profile.png
└── length_experiment_summary.json
```

## Key files to reference
- `src/agenticcre/tools/zebrafish_decima_tools.py` — `predict_activity()`, `filter_celltypes()`
- `results/seed-exploration-mhb-combined/figures/seed_exploration_summary.csv` — source sequences
- `_archive/scripts-2026-05/seed_exploration/03_submit_seed_exploration.sh` — SLURM pattern
- `scripts/eye_enhancer_1kb/design_eye_enhancer_1kb.py` — 1kb element handling pattern

## Expected runtime
- Model loading: ~90s (one-time)
- Per prediction: ~2-3s
- Total: ~10-15 min including overhead
- SLURM: 1 hour allocation (generous)

## Verification
1. Submit SLURM job and confirm it completes
2. Check `condition_metadata.csv` has all ~20 conditions with specificity values
3. Run analysis script to generate plots
4. Key check: random controls should have near-zero specificity (sanity check)
5. Key check: individual 200bp specificities should match the seed exploration summary values
