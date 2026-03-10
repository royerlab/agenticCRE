# Decima ZebraHub Fine-tuned Checkpoint Documentation

**Date Created:** December 1, 2025
**Project:** Zebrafish Muscle Enhancer Optimization
**Location:** `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/reports/muscle_promoters_decima_zf/`

---

## Overview

This document provides comprehensive information about the Decima model checkpoint used for zebrafish muscle enhancer optimization, including the complete analysis pipeline, scripts, and checkpoint details.

---

## Q&A: Analysis Pipeline and Scripts

**Question:** Just to recap, what are the scripts used to get this output? For example, which model checkpoint was used, and which function/script was used for this?

### Original Optimization (Generated the base data)

**Script:** `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/scripts/design_muscle_enhancer_zebrafish.py`

**Model Checkpoint:**
```
/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0
```

**Key Configuration:**
- Zebrafish-specific Decima checkpoint (pretrained on human, fine-tuned for zebrafish)
- Genome: GRCz11 (zebrafish)
- Target: myotome at 16hpf
- Genomic location: chr4:29480218
- Element length: 200 bp
- Cargo: EBFP (717 bp)
- Max iterations: 50

**Core Tool Class:** `ZebrafishDecimaTools` (in `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/src/agenticcre/tools/zebrafish_decima_tools.py`)

**Original Output (from optimization):**
- `zebrafish_muscle_enhancer_opt_history.csv` (50 rounds × sequence + metrics)
- `zebrafish_muscle_enhancer_16hpf.fasta` (final sequence)
- `zebrafish_muscle_enhancer_results.txt` (summary)

---

### Analysis Scripts (Created during this session)

#### **Phase 1: Basic Visualization**
**Script:** `visualize_optimization.py`

**Input:** `zebrafish_muscle_enhancer_opt_history.csv`

**Output:**
- `specificity_progression.png`
- `activity_metrics.png`
- `combined_optimization_summary.png`
- `improvement_rate.png`

---

#### **Phase 2: Per-Cell-Type Analysis**
**Script:** `analyze_celltype_activities.py`

**What it does:**
- Loads optimization history (start & final sequences)
- Re-predicts activities using `ZebrafishDecimaTools.predict_activity()`
- Gets activities for **all 25 cell types** at 16hpf
- Calculates aggregated statistics

**Input:**
- `zebrafish_muscle_enhancer_opt_history.csv` (for sequences)
- Same model checkpoint as original

**Output:**
- `celltype_activities_16hpf.csv` (25 cell types)
- `celltype_activities_all_timepoints.csv` (all timepoints)

**Visualization Script:** `visualize_celltype_activities.py`

**Output:**
- `enhanced_specificity_visualization.png`
- `celltype_activity_profiles.png`
- `leakiness_assessment.png`
- `start_vs_final_comparison.png`
- `activity_heatmap.png`

**Job Script:** `run_celltype_analysis.sh` (GPU job, ~2 min)

---

#### **Phase 3: Per-Round Trajectories**
**Script:** `extract_perround_trajectories.py`

**What it does:**
- Loads all 50 sequences from optimization history
- For each sequence, predicts activity for 7 selected cell types using `ZebrafishDecimaTools.predict_activity()`
- 50 rounds × 7 cell types = 350 predictions

**Selected Cell Types:**
```python
['myotome',           # Target
 'adaxial cell',      # Top 1
 'paraxial mesoderm', # Top 2
 'somite',            # Top 3
 'head mesenchyme',   # Bottom 1
 'lateral mesoderm',  # Bottom 2
 'pronephros']        # Bottom 3
```

**Input:**
- `zebrafish_muscle_enhancer_opt_history.csv`
- Same model checkpoint

**Output:**
- `celltype_trajectories_per_round.csv` (50 rounds × 7 cell types)

**Visualization Scripts:**
- `visualize_perround_trajectories.py` (created individual plots - deleted)
- `create_unified_overlay.py` (final unified plot)

**Output:**
- `trajectory_overlay_comparison.png`
- `combined_trajectories_panel.png`
- `all_trajectories_comparison.png`
- `specificity_gaps_evolution.png`

**Job Script:** `run_trajectory_analysis.sh` (GPU job, ~8 min)

---

#### **Phase 4: Quantitative Metrics**
**Script:** `calculate_specificity_metrics.py`

**What it does:**
- Loads per-round trajectories
- Calculates 14 metrics for each round:
  - **Dynamic Range:** fold_enrichment, log2_fold_change, activity_span, dynamic_range_db
  - **Signal-to-Noise:** snr_classic, contrast_to_noise, z_score, cv_background
  - **Selectivity:** specificity_index, selectivity_top3, separation_from_max_bg, gini_coefficient, shannon_entropy, normalized_entropy

**Input:**
- `celltype_trajectories_per_round.csv`

**Output:**
- `specificity_metrics_per_round.csv` (50 rounds × 14 metrics)

**Visualization Script:** `visualize_specificity_metrics.py`

**Output:**
- `specificity_metrics_summary_table.png`
- `specificity_metrics_timeseries.png`
- `specificity_dr_snr_combined.png`
- `specificity_radar_plot.png`

---

### Summary Pipeline

```
ORIGINAL OPTIMIZATION:
design_muscle_enhancer_zebrafish.py
└─> zebrafish_muscle_enhancer_opt_history.csv (50 sequences + target_mean/background_mean)

PHASE 1: Basic viz (no GPU needed)
visualize_optimization.py
└─> 4 basic plots

PHASE 2: All cell types (GPU needed)
analyze_celltype_activities.py [GPU]
├─> celltype_activities_16hpf.csv (25 cell types)
└─> celltype_activities_all_timepoints.csv

visualize_celltype_activities.py
└─> 5 per-cell-type plots

PHASE 3: Trajectories (GPU needed)
extract_perround_trajectories.py [GPU]
└─> celltype_trajectories_per_round.csv (50 rounds × 7 cell types)

create_unified_overlay.py
└─> 4 trajectory plots

PHASE 4: Metrics (no GPU needed)
calculate_specificity_metrics.py
└─> specificity_metrics_per_round.csv (50 rounds × 14 metrics)

visualize_specificity_metrics.py
└─> 4 metric plots
```

---

### Key Model Information

**Model Type:** Decima (sequence-to-function model for regulatory elements)

**Source:** `/hpc/mydata/mathias.voges/Projects/research/seq2fun/step/decima-main/src/decima/`

**Checkpoint Details:**
- Pre-trained on human data (`pretrained_decima-human`)
- Fine-tuned for zebrafish (rep0, lr=3e-05, seed=42)
- Date: 2025-06-18

**Input Format:**
- Full genomic sequence (524 kb window)
- Element inserted at TSS_OFFSET (163,840 bp from window start)
- Mask indicating element position
- Predicts activity across all tasks (cell types × timepoints)

All analysis scripts use the **same prediction function** (`ZebrafishDecimaTools.predict_activity()`) ensuring consistency!

---

## Q&A: Checkpoint File Location

**Question:** Where can I find the checkpoint file for "Checkpoint Details: Pre-trained on human data (pretrained_decima-human), Fine-tuned for zebrafish (rep0, lr=3e-05, seed=42), Date: 2025-06-18"?

### **Checkpoint File**

**Full Path:**
```
/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0/checkpoints/epoch=5-step=5514.ckpt
```

**File Size:** 2.0 GB

**Created:** June 18, 2025, 5:05 PM

---

### **Checkpoint Details**

From `hparams.yaml` located at:
```
/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0/hparams.yaml
```

#### **Model Configuration:**
- `init_mode: pretrained`
- `pretrained_source: decima-human` (WandB: grelu/borzoi)
- `n_tasks: 304` (zebrafish cell types × timepoints)
- `replicate: 0`
- `seed: 42`

#### **Training Configuration:**
- `optimizer: adam`
- `lr: 3.0e-05`
- `max_epochs: 40` (stopped at epoch 5)
- `batch_size: 4`
- `accumulate_grad_batches: 5` (effective batch size = 20)
- `loss: poisson_multinomial`
- `precision: 16-mixed` (mixed precision training)
- `early_stopping_patience: 10` (with min_delta=0.0001)

#### **Training Setup:**
- GPU acceleration
- Gradient clipping (norm, val=1)
- Weight decay: 0
- Total weight regularization: 0.0001

---

### **Alternative Checkpoint**

There's also a `last.ckpt` checkpoint:
```
/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0/checkpoints/last.ckpt
```
(Also 2.0 GB, created June 19, 2025)

However, the code specifically uses the **epoch=5** checkpoint by searching for `*epoch*.ckpt` files and taking the first sorted result.

---

### **How to Use This Checkpoint**

The `ZebrafishDecimaTools` class automatically finds and loads this checkpoint when you provide the experiment directory:

```python
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

tools = ZebrafishDecimaTools(
    checkpoint_dir="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0",
    genome='GRCz11',
    tss_location=('4', 29480218),
    window_size=524288,
    tss_offset=163840,
    device='cuda'
)

# Predict activity for a sequence
predictions = tools.predict_activity(
    element_sequence='ATCG...',  # 200 bp element
    cargo_seq='ATGGC...'         # Optional cargo (e.g., EBFP)
)
```

The checkpoint contains the full model weights initialized from the human Decima model and fine-tuned for zebrafish prediction across 304 tasks!

---

## Directory Structure

```
/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0/
├── checkpoints/
│   ├── epoch=5-step=5514.ckpt    (2.0 GB) ← Used by scripts
│   └── last.ckpt                  (2.0 GB)
├── hparams.yaml                   (1.3 KB)
├── events.out.tfevents.*          (71 KB - TensorBoard logs)
├── Human_Decima_0-attr-th05-16hpf.h5       (8.0 GB)
├── Human_Decima_0-attr-th05-all.h5         (12 GB)
├── Human_Decima_0_fulltestset_cres_16hpf.pkl  (929 KB)
└── Human_Decima_0_fulltestset_cres_all.pkl    (929 KB)
```

---

## Additional Information

### **Model Architecture**
The checkpoint is based on the Decima architecture, which uses:
- Convolutional layers for sequence processing
- Attention mechanisms for context integration
- Multi-task output head (304 tasks)
- Pretrained weights from human regulatory sequence data

### **Fine-tuning Process**
- Started from `decima-human` pretrained weights
- Fine-tuned on zebrafish regulatory sequence data
- Training stopped at epoch 5 (likely due to early stopping or convergence)
- Used Poisson multinomial loss for count-based predictions

### **Checkpoint Loading Implementation**
The checkpoint loading is handled in `zebrafish_decima_tools.py`:

```python
def _load_model(self):
    """Lazy load the zebrafish Decima model from checkpoint."""
    if self.model is None:
        # Find checkpoint file
        checkpoint_path = self._find_checkpoint_file()

        # Load checkpoint
        ckpt = torch.load(checkpoint_path, map_location='cpu', weights_only=False)
        state_dict = ckpt['state_dict']
        model_params = ckpt['hyper_parameters']['model_params']
        train_params = ckpt['hyper_parameters']['train_params']
        self.data_params = ckpt['hyper_parameters'].get('data_params', {})

        # Initialize and load model
        self.model = LightningModel(model_params, train_params, self.data_params)
        self.model.load_state_dict(state_dict)
        self.model = self.model.to(self.device)
        self.model.eval()
```

---

## References

- Decima source code: `/hpc/mydata/mathias.voges/Projects/research/seq2fun/step/decima-main/src/decima/`
- ZebraHub project: Related to zebrafish regulatory sequence analysis
- Original human Decima: WandB project `grelu/borzoi`

---

## Notes

- All predictions in this project use this exact checkpoint for consistency
- The checkpoint predicts activity across 304 zebrafish tasks (cell types × developmental timepoints)
- Model requires GPU for efficient inference
- Input sequences must be provided in genomic context (524 kb windows)

---

**Last Updated:** December 1, 2025
