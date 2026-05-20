# Sequence Length Concatenation: Simple-Gap vs Log-Gap Comparison

**Date:** 2026-03-06
**Author:** Yang-Joon Kim (with Claude)
**Target celltype:** midbrain hindbrain boundary (MHB) @ 16hpf
**Model:** DanioDecima (zebrafish)

## Summary

We tested whether concatenating multiple optimized 200bp MHB enhancers (→ 400, 600, 800, 1000bp) improves specificity, using two sets of source sequences optimized with different objective functions:

- **Simple-gap** (T − B_mean): high absolute expression, many off-targets
- **Log-gap** (log(T+ε) − log(B+ε)): lower absolute expression, much cleaner specificity

**Key findings:**
1. Log-gap sequences have **3x fewer off-targets** (>25% threshold: 7.4/24 vs 21.8/24)
2. Log-gap specificity ratio is remarkably **stable across lengths** (3.0x at 200bp, 3.0x at 800bp)
3. Both objectives show a **1000bp forward-concat crash** — the weakest sequence at the 3' end (closest to promoter) suppresses the entire construct
4. Best overall construct: **reverse concat at 800bp** with log-gap sequences (gap=1.87, ratio=2.94x)

---

## Conclusions

### 1. Log-gap objective produces dramatically cleaner designs than simple-gap

| Metric (at 200bp) | Simple-gap | Log-gap |
|---|---|---|
| Target expression | 4.60 (high) | 1.62 (moderate) |
| Target/Background ratio | 2.1x | **3.0x** |
| Off-targets >50% of target | 6.6/24 | **3.6/24** |
| Off-targets >25% of target | 21.8/24 | **7.4/24** |

Simple-gap pushes absolute expression ~3x higher but drags background up proportionally. Log-gap sacrifices raw brightness for a much cleaner on/off ratio — what actually matters for lightsheet imaging.

### 2. Concatenation increases absolute gap but does NOT improve specificity ratio

For log-gap sequences, the T/B ratio stays remarkably flat at ~3.0x from 200bp through 800bp. The absolute gap grows (1.18 at 200bp → 1.87 at reverse 800bp) because both target and background scale up proportionally.

**Longer constructs are brighter but not more specific.** If the 200bp construct is bright enough for the microscope, there is no specificity benefit to going longer.

### 3. Sequence order matters — strongest element must be at the 3' end

At 1000bp forward concatenation, the weakest sequence (rank5) at the 3' end (closest to promoter) suppresses the entire construct — target drops 40% below the 200bp baseline. Reverse concatenation (strongest at 3' end) avoids this crash entirely. This is consistent with proximal enhancer elements having dominant influence on transcription.

### Practical recommendations

- **200bp is sufficient** for cell-type-specific designs when using the log-gap objective (3.0x ratio, only 3–4 off-targets >50%)
- If more absolute expression is needed: **600bp forward-concat** (best ratio: 3.06x, fewest off-targets) or **800bp reverse-concat** (best absolute gap: 1.87)
- **Avoid 1000bp** without careful ordering — position effects dominate
- The persistent telencephalon off-target (~87–111% of target) is likely biological (shared TF programs with MHB), not an optimization failure

### Two orthogonal tuning knobs for CRE design

The central insight is that specificity and brightness are controlled by **two independent knobs**:

| Knob | Controls | Range tested |
|------|----------|-------------|
| **Objective function** (per 200bp element) | Specificity — ratio, off-target profile | simple-gap (2.1x ratio) → log-gap (3.0x ratio) |
| **Copy number** (n-mer concatenation) | Brightness — absolute expression level | 1x 200bp (target=1.65) → 3x 600bp (target=2.44) → 4x 800bp (target=2.68) |

The log-gap objective maximizes the T/B ratio and suppresses off-target cell types at the single-element level. Concatenation then scales up absolute expression while preserving that ratio. Critically, turning the brightness knob does not degrade what the specificity knob achieved — the two are orthogonal (at least up to 800bp, and provided the strongest element is placed at the 3' end).

**Design workflow:**
1. Optimize individual 200bp elements using the **log-gap objective** to maximize specificity
2. If the single 200bp element is bright enough for imaging, stop — you already have 3.0x ratio
3. If more brightness is needed, **concatenate 2–4 copies** (400–800bp) to scale expression ~1.5–1.6x without losing specificity
4. Always place the **strongest element at the 3' end** (closest to promoter) to avoid the position-dependent suppression effect

### Caveat

These results are *in silico* predictions from the DanioDecima model. The ratio stability across lengths is a model prediction — whether concatenated constructs actually express proportionally brighter in zebrafish embryos would need experimental validation (e.g., lightsheet imaging of reporter constructs at different lengths).

### Key figures for presentation

1. `offtarget_fraction_heatmap.png` — side-by-side simple-gap vs log-gap is the most visually compelling
2. `log_gap_and_ratio_vs_length.png` (log-gap) — the flat ratio line is the punchline: concatenation doesn't degrade specificity
3. `specificity_vs_length.png` — shows the 1000bp forward crash and reverse stability

---

## Experimental Design

21 conditions per experiment:
- **Individual baselines (5):** Top-5 sequences at 200bp each
- **Forward concatenation (4):** Rank-ordered (1+2, 1+2+3, etc.) → 400, 600, 800, 1000bp
- **Reverse concatenation (4):** Same sequences in reverse rank order
- **Random DNA controls (4):** Random sequences at each length
- **Padding controls (4):** Top-1 sequence + random DNA padding to each length

All constructs include EBFP cargo sequence appended 3' of the enhancer.

### Source Sequences

**Simple-gap top-5** (from combined seed exploration, simple-gap objective):

| Rank | Seed | Simple Gap | Log-Gap |
|------|------|-----------|---------|
| 1 | random_seed42 | 2.60 | 0.72 |
| 2 | random_seed7 | 2.56 | 0.83 |
| 3 | random_seed2024 | 2.51 | 0.76 |
| 4 | random_seed37 | 2.49 | 0.80 |
| 5 | random_seed0 | 2.46 | 0.75 |

**Log-gap top-5** (from log-gap seed exploration):

| Rank | Seed | Simple Gap | Log-Gap |
|------|------|-----------|---------|
| 1 | random_seed0 | 1.21 | 1.18 |
| 2 | random_seed42 | 1.22 | 1.17 |
| 3 | random_seed123 | 1.25 | 1.16 |
| 4 | endogenous_sox19a | 1.24 | 1.15 |
| 5 | random_seed1 | 0.98 | 1.15 |

---

## Results

### 1. Individual 200bp Baselines

| Metric | Simple-Gap | Log-Gap | Winner |
|--------|-----------|---------|--------|
| Target expression (mean) | 4.60 | 1.62 | Simple-gap (2.8x higher) |
| Background mean | 2.08 | 0.44 | Log-gap (4.7x lower) |
| Simple gap (T−B) | 2.52 | 1.18 | Simple-gap |
| Log-gap metric | 0.77 | **1.16** | Log-gap (+50%) |
| T/B ratio | 2.12x | **3.01x** | Log-gap (+42%) |
| Off-targets >50% of T | 6.6/24 | **3.6/24** | Log-gap (45% fewer) |
| Off-targets >25% of T | 21.8/24 | **7.4/24** | Log-gap (66% fewer) |
| Worst off-target (celltype) | neural tube (99%) | telencephalon (87%) | — |

**Interpretation:** Simple-gap drives absolute expression ~3x higher but brings background up proportionally. Log-gap achieves lower absolute expression but a much cleaner on/off ratio. For imaging applications where contrast matters more than raw brightness, log-gap is clearly superior.

### 2. Concatenation Scaling

#### Forward concatenation (rank order)

| Length | Simple-Gap Gap | Log-Gap Gap | Simple-Gap log-gap | Log-Gap log-gap | Simple-Gap >25% | Log-Gap >25% |
|--------|---------------|-------------|-------------------|-----------------|-----------------|--------------|
| 200bp | 2.52 | 1.18 | 0.77 | **1.16** | 21.8 | **7.4** |
| 400bp | 2.46 | 1.45 | 0.96 | **1.15** | 15 | **10** |
| 600bp | **3.13** | 1.74 | 0.96 | **1.16** | 15 | **10** |
| 800bp | **2.98** | 1.69 | 0.92 | **1.15** | 15 | **10** |
| 1000bp | **2.62** | 0.98 | 0.86 | **1.03** | 16 | **11** |

#### Reverse concatenation

| Length | Simple-Gap Gap | Log-Gap Gap | Simple-Gap log-gap | Log-Gap log-gap | Simple-Gap >25% | Log-Gap >25% |
|--------|---------------|-------------|-------------------|-----------------|-----------------|--------------|
| 400bp | **3.56** | 1.64 | 0.87 | **1.13** | 17 | **10** |
| 600bp | **3.68** | 1.52 | 0.93 | **1.09** | 16 | **11** |
| 800bp | **3.42** | 1.87 | 0.83 | **1.12** | 19 | **11** |
| 1000bp | **3.26** | 1.70 | 0.90 | **1.11** | 16 | **10** |

**Key observations:**
- Log-gap ratio is remarkably **flat** across 200–800bp (1.15–1.16), only dipping at 1000bp forward
- Simple-gap ratio actually *improves* with concatenation (0.77 → 0.96) but never reaches log-gap's baseline
- Both objectives show the 1000bp forward crash, but log-gap's is more dramatic (gap drops 42% vs 16%)
- Reverse concatenation is more stable for both objectives

### 3. Off-Target Profile Comparison

**Simple-gap worst off-targets at 200bp:**
- neural tube: **99%** of target
- trigeminal placode: **98%**
- spinal cord neural tube: **75%**
- periderm: **69%**
- telencephalon: **63%**
- ectodermal cell: **53%**
- lens placode: **55%**
- brain: **52%**

**Log-gap worst off-targets at 200bp:**
- telencephalon: **87%** of target
- neural tube: **64%** (down from 99%)
- spinal cord neural tube: **56%** (down from 75%)
- floor plate: **49%**
- trigeminal placode: **49%** (down from 98%)
- optic vesicle: **41%**

Log-gap dramatically cleans up neural tube (99% → 64%) and trigeminal placode (98% → 49%). The dominant off-target shifts from neural tube to telencephalon, which remains stubbornly high in both objectives — likely reflecting genuine biological similarity (shared TF programs with MHB).

### 4. The 1000bp Forward-Concat Crash

The most striking finding: at 1000bp forward concatenation, target expression **drops below the 200bp baseline** for log-gap sequences.

**Target/background decomposition (log-gap, forward):**

| Length | Target | Background | Target FC vs 200bp | BG FC vs 200bp |
|--------|--------|-----------|--------------------|----|
| 200bp | 1.65 | 0.44 | 1.00x | 1.00x |
| 400bp | 2.02 | 0.57 | 1.23x | 1.31x |
| 600bp | 2.44 | 0.70 | **1.49x** | 1.60x |
| 800bp | 2.38 | 0.69 | 1.44x | 1.57x |
| 1000bp | **1.43** | 0.45 | **0.87x** | 1.02x |

At 1000bp, target drops 40% from 800bp while background barely changes — the construct becomes less active, not just less specific.

**But reverse 1000bp is fine:** target=2.43, bg=0.73, gap=1.70, ratio=2.92x.

**Explanation:** The difference is which sequence sits at the 3' end (closest to the EBFP cargo/promoter):
- **Forward:** rank1–rank2–rank3–rank4–**rank5** → rank5 (random_seed1, weakest: gap=0.98) at 3' end
- **Reverse:** rank5–rank4–rank3–rank2–**rank1** → rank1 (random_seed0, strongest: gap=1.21) at 3' end

The 3' position appears critical. Rank5 at the 3' end suppresses the entire construct; rank1 at the 3' end preserves activity. This is consistent with proximal enhancer elements having more influence on transcription.

**Practical implication:** When building multi-copy enhancer constructs, **place the strongest sequence closest to the promoter** (3' end).

### 5. Best Constructs

| Rank | Construct | Gap | Log-Gap | Ratio | >50% | >25% |
|------|-----------|-----|---------|-------|------|------|
| 1 | Log-gap rev 800bp | **1.87** | 1.12 | 2.94x | 4 | 11 |
| 2 | Log-gap fwd 600bp | 1.74 | **1.16** | **3.06x** | **3** | 10 |
| 3 | Log-gap rev 1000bp | 1.70 | 1.11 | 2.92x | 4 | 10 |
| 4 | Log-gap fwd 800bp | 1.69 | 1.15 | 3.02x | 4 | 10 |

For imaging (prioritize ratio + low off-targets): **log-gap fwd 600bp** (3.06x ratio, only 3/24 off-targets >50%)
For maximum absolute gap: **log-gap rev 800bp** (gap=1.87)

---

## SLURM Resource Usage

### Simple-gap experiment
- **Job ID:** 27988799
- **Wall time:** 40 seconds
- **Memory:** 2.4 GB (of 64 GB requested)
- **CPU:** 14 seconds

### Log-gap experiment
- **Job ID:** 28010864
- **Wall time:** 18 seconds
- **Memory:** <8 GB (of 8 GB requested)
- **CPU:** 12 seconds
- **Node:** gpu-f-1 (NVIDIA H100 80GB HBM3)

**Recommended resources for future runs:** `--time=00:10:00 --mem=8G --cpus-per-task=4 --gres=gpu:1`

---

## File Paths

### Results

```
agenticCRE-seed-exploration/results/
├── sequence-length-mhb-simple-gap/        # Simple-gap experiment
│   ├── predictions/
│   │   ├── raw_predictions.npz            # Full 304-dim prediction vectors (21 conditions)
│   │   ├── condition_metadata.csv         # Condition names, categories, lengths, specificity
│   │   ├── specificity_metrics.csv        # Log-gap, ratio, off-target counts per condition
│   │   ├── per_celltype_activities.csv    # Per-celltype activity for every condition
│   │   └── length_experiment_summary.json
│   ├── figures/
│   │   ├── specificity_vs_length.png
│   │   ├── celltype_profile_heatmap.png
│   │   ├── target_background_decomposition.png
│   │   ├── order_sensitivity.png
│   │   ├── controls_comparison.png
│   │   ├── temporal_profile.png
│   │   ├── log_gap_and_ratio_vs_length.{png,pdf}
│   │   ├── celltype_expression_profiles.{png,pdf}
│   │   ├── offtarget_fraction_heatmap.{png,pdf}
│   │   ├── offtarget_counts_vs_length.{png,pdf}
│   │   └── expression_heatmap_similarity_ordered.{png,pdf}
│   └── logs/
│
├── sequence-length-mhb-log-gap/           # Log-gap experiment (same structure)
│   ├── predictions/
│   │   ├── raw_predictions.npz
│   │   ├── condition_metadata.csv
│   │   ├── specificity_metrics.csv
│   │   ├── per_celltype_activities.csv
│   │   └── length_experiment_summary.json
│   ├── figures/
│   │   ├── specificity_vs_length.png
│   │   ├── celltype_profile_heatmap.png
│   │   ├── target_background_decomposition.png
│   │   ├── order_sensitivity.png
│   │   ├── controls_comparison.png
│   │   ├── temporal_profile.png
│   │   ├── log_gap_and_ratio_vs_length.{png,pdf}
│   │   ├── celltype_expression_profiles.{png,pdf}
│   │   ├── offtarget_fraction_heatmap.{png,pdf}
│   │   ├── offtarget_counts_vs_length.{png,pdf}
│   │   └── expression_heatmap_similarity_ordered.{png,pdf}
│   └── logs/
│       ├── length_experiment_28010864.out  # Successful run
│       └── length_experiment_28010864.err
```

Full base path: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/`

### Source Data

```
# Simple-gap optimized sequences
agenticCRE-seed-exploration/results/seed-exploration-mhb-combined/figures/seed_exploration_summary.csv

# Log-gap optimized sequences
agenticCRE-obj-functions/results/seed-exploration-log-gap-midbrain_hindbrain_boundary/figures/seed_exploration_summary.csv
```

Full base path for obj-functions: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-obj-functions/`

### Scripts

All scripts live in `agenticCRE-seed-exploration/_archive/scripts-2026-05/sequence_length/`:

```
_archive/scripts-2026-05/sequence_length/
├── 01_predict_concatenated_lengths.py     # GPU prediction script (21 conditions)
│   Args: --summary-csv, --output-dir, --n-top
│
├── 02_submit_length_experiment.sh         # SLURM script for simple-gap experiment
│   Hardcoded to simple-gap paths
│
├── 03_analyze_length_experiment.py        # 6 standard analysis plots (CPU)
│   Args: --predictions-dir, --output-dir
│   Plots: specificity_vs_length, celltype_profile_heatmap,
│          target_background_decomposition, order_sensitivity,
│          controls_comparison, temporal_profile
│
├── 04_submit_log_gap_length.sh            # SLURM script for log-gap experiment
│   Points to log-gap summary CSV, reduced resources (10min/8GB)
│
├── _analyze_specificity_metrics.py        # Log-gap/ratio metrics + off-target profiles (CPU)
│   Args: --predictions-dir, --output-dir
│   Plots: log_gap_and_ratio_vs_length, celltype_expression_profiles,
│          offtarget_fraction_heatmap, offtarget_counts_vs_length
│   Also saves: specificity_metrics.csv, per_celltype_activities.csv
│
└── _plot_expression_heatmap.py            # Similarity-ordered heatmap (CPU)
    Args: --predictions-dir, --output-dir
    Requires: data/similarities/celltype_similarity_cosine.csv (in main repo)
    Plot: expression_heatmap_similarity_ordered
```

Full base path: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/`

### How to Reproduce

```bash
# 1. GPU predictions (submit as SLURM job)
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration

# Simple-gap:
sbatch _archive/scripts-2026-05/sequence_length/02_submit_length_experiment.sh

# Log-gap:
sbatch _archive/scripts-2026-05/sequence_length/04_submit_log_gap_length.sh

# 2. CPU analysis (run interactively or in a CPU job)
module load anaconda && module load data.science && conda activate gReLu

# For log-gap (substitute simple-gap paths for the other experiment):
PRED=results/sequence-length-mhb-log-gap/predictions
FIG=results/sequence-length-mhb-log-gap/figures

python _archive/scripts-2026-05/sequence_length/03_analyze_length_experiment.py \
    --predictions-dir $PRED --output-dir $FIG

python _archive/scripts-2026-05/sequence_length/_analyze_specificity_metrics.py \
    --predictions-dir $PRED --output-dir $FIG

python _archive/scripts-2026-05/sequence_length/_plot_expression_heatmap.py \
    --predictions-dir $PRED --output-dir $FIG
```

---

## Key Figures for Presentation

For a quick comparison, the most informative figures (in priority order):

1. **`offtarget_fraction_heatmap.png`** — Side-by-side between simple-gap and log-gap immediately shows the specificity improvement (green vs yellow/red)
2. **`log_gap_and_ratio_vs_length.png`** — Log-gap ratio stays flat; simple-gap starts lower and improves but never catches up
3. **`expression_heatmap_similarity_ordered.png`** — Shows which celltypes are biologically "sticky" off-targets
4. **`specificity_vs_length.png`** — The 1000bp forward crash and reverse stability
5. **`target_background_decomposition.png`** — Mechanistic explanation: T drops below baseline at 1000bp forward

---

## Open Questions

1. **Is the 3' position effect real or a model artifact?** Could test by placing the strongest sequence at position 3 of 5 (middle) vs position 5 (3' end) in a 1000bp construct.
2. **Would 600bp be sufficient for cloning?** The 600bp forward log-gap construct has the best ratio (3.06x) with only 3 off-targets >50%. If absolute expression is sufficient for imaging, this may be the optimal length.
3. **Does the telencephalon off-target matter experimentally?** It persists across both objectives. If MHB and telencephalon are anatomically distinct enough for imaging, 87% cross-reactivity may be acceptable.
4. **Cross-objective hybrid:** Could we concatenate the top log-gap sequence (for specificity) with a top simple-gap sequence (for expression) to get both high expression and clean ratio?
