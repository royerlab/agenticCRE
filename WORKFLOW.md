# AgenticCRE: Complete Workflow Documentation

**3-Phase Pipeline for Cell-Type-Specific Regulatory Element Design and Analysis**

Date: December 9, 2025
Author: Yang-Joon Kim

---

## Table of Contents

1. [Overview](#overview)
2. [Phase 1: Design](#phase-1-design)
3. [Phase 2: Evaluation](#phase-2-evaluation)
4. [Phase 3: Analysis](#phase-3-analysis)
5. [Directory Structure](#directory-structure)
6. [Quick Start](#quick-start)
7. [Detailed Usage](#detailed-usage)

---

## Overview

This project implements an end-to-end pipeline for designing, evaluating, and analyzing cell-type-specific regulatory DNA sequences (enhancers/promoters) for zebrafish embryonic development.

### Pipeline Phases

```
┌─────────────────┐      ┌─────────────────┐      ┌─────────────────┐
│   PHASE 1:      │      │   PHASE 2:      │      │   PHASE 3:      │
│   Design        │ ───> │   Evaluation    │ ───> │   Analysis      │
│                 │      │                 │      │                 │
│ • Directed Evo  │      │ • TF Motif      │      │ • Compare       │
│ • Oracle Model  │      │   Scanning      │      │   Approaches    │
│ • 2 Approaches  │      │ • ISM Weights   │      │ • Statistical   │
│ • 50 Sequences  │      │ • Quality Score │      │   Tests         │
└─────────────────┘      └─────────────────┘      └─────────────────┘
```

### Key Features

- **25 Cell Types**: Zebrafish embryonic cell types at 16hpf
- **2 Approaches**: Simple vs. Similarity-Weighted optimization
- **50 Sequences**: 25 celltypes × 2 approaches
- **Modular Pipeline**: Each phase is independent and reusable
- **Parallel Execution**: SLURM array jobs for HPC cluster
- **Comprehensive Analysis**: Motif scanning, scoring, statistical comparison

---

## Phase 1: Design

**Goal**: Generate cell-type-specific regulatory sequences using directed evolution with oracle models.

### Location
```
scripts/design/          # Design scripts
├── design_all_celltypes.py
└── slurm/
    └── submit_all_celltypes.sh
```

### Methods

1. **Simple Approach**: Standard directed evolution with basic loss function
2. **Weighted Approach**: Similarity-weighted penalization to avoid known promoter patterns

### Oracle Model

- **Model**: Decima (sequence-to-expression predictor)
- **Training**: Zebrafish single-cell RNA-seq data
- **Task**: Predict cell-type-specific gene expression from DNA sequence

### Execution

```bash
# Submit all 50 design jobs (25 celltypes × 2 approaches)
sbatch scripts/design/slurm/submit_all_celltypes.sh

# Monitor progress
squeue -u $USER
```

### Outputs

```
results/directed_evo_celltypes_16hpf/designs/
├── {celltype}_simple/
│   ├── optimized_sequence.txt          # Final DNA sequence
│   ├── optimization_trajectory.csv     # Fitness per generation
│   └── ...
└── {celltype}_weighted/
    └── ...
```

---

## Phase 2: Evaluation

**Goal**: Evaluate evolved sequences using TF motif scanning and compute quality scores.

### Location
```
scripts/evaluation/          # Evaluation pipeline
├── evaluate_sequence.py     # Core evaluation module
├── batch_evaluate_designs.py
└── slurm/
    └── submit_batch_evaluate.sh
```

### Methods

#### 1. TF Motif Scanning

**Library**: `grelu.interpret.motifs.scan_sequences()`
- **Backend**: pymemesuite v0.1.0-a3 (FIMO algorithm)
- **Database**: J. Vierstra consensus PWMs (637 vertebrate TFs)
- **Parameters**: p-value threshold = 0.0001, both strands

#### 2. ISM Weight Calculation

For each motif, compute mean absolute ISM (In Silico Mutagenesis) score:

```
ISM Weight = mean(|ISM_scores[motif_start:motif_end]|)
```

#### 3. Quality Scoring

Multi-component score (0-100):
- **Motif Diversity** (25%): Number of unique TF motifs
- **ISM Weight** (50%): Mean importance of motif regions
- **Significance** (15%): Proportion of significant motifs (p < 0.0001)
- **Pathway Relevance** (10%): Placeholder for biological pathway enrichment

### Execution

```bash
# Evaluate all 50 sequences
sbatch scripts/evaluation/slurm/submit_batch_evaluate.sh

# Or run locally for specific celltypes
python scripts/evaluation/batch_evaluate_designs.py \
    --celltypes "brain,myotome,neural_crest"

# Dry run to check what would be evaluated
python scripts/evaluation/batch_evaluate_designs.py --dry_run
```

### Outputs

```
results/directed_evo_celltypes_16hpf/evaluations/
└── {celltype}_{approach}/
    ├── motifs.csv                      # Detected TF motifs
    ├── evaluation_score.json           # Quality scores
    ├── motif_logos.png                 # Visualization: motif logos
    └── ism_heatmap.png                 # Visualization: ISM importance
```

**Key Files**:
- `motifs.csv`: Motif ID, position, strand, p-value, ISM weight
- `evaluation_score.json`: Total score, motif diversity, mean ISM weight, interpretation

---

## Phase 3: Analysis

**Goal**: Compare evaluation results between simple and weighted approaches.

### Location
```
scripts/analysis/          # Analysis & comparison
└── compare_evaluations.py
```

### Methods

#### 1. Motif Overlap Analysis

- **Jaccard Index**: |intersection| / |union|
- **Overlap Coefficient**: |intersection| / min(|A|, |B|)
- **Unique Motifs**: Motifs specific to each approach
- **Venn Diagrams**: Visual representation of overlap

#### 2. Score Comparison

Compare evaluation metrics between approaches:
- Total evaluation score (0-100)
- Motif diversity (number of unique motifs)
- Mean ISM weight (importance)

#### 3. Statistical Testing

- **Paired t-test**: Parametric test for paired samples (same celltypes)
- **Wilcoxon signed-rank test**: Non-parametric alternative
- **Cohen's d**: Effect size measure

### Execution

```bash
# Compare all 25 celltypes
python scripts/analysis/compare_evaluations.py

# Compare specific celltypes
python scripts/analysis/compare_evaluations.py \
    --celltypes "brain,myotome,neural_crest"

# Skip visualizations
python scripts/analysis/compare_evaluations.py --no_plots
```

### Outputs

```
results/directed_evo_celltypes_16hpf/comparisons/
├── {celltype}/
│   └── motif_overlap_venn.png          # Per-celltype Venn diagram
├── motif_overlap_summary_latest.csv    # Overlap metrics
├── score_comparison_latest.csv         # Score comparisons
├── statistical_tests_*.json            # Test results
├── score_comparison_plots_*.png        # Bar charts
└── score_distributions_*.png           # Histograms
```

---

## Directory Structure

```
agenticCRE/
├── scripts/
│   ├── design/                    # PHASE 1: Design workflows
│   │   ├── design_all_celltypes.py
│   │   └── slurm/
│   │       └── submit_all_celltypes.sh
│   │
│   ├── evaluation/                # PHASE 2: Evaluation pipeline
│   │   ├── __init__.py
│   │   ├── evaluate_sequence.py       # Core module
│   │   ├── batch_evaluate_designs.py  # Batch processing
│   │   └── slurm/
│   │       └── submit_batch_evaluate.sh
│   │
│   └── analysis/                  # PHASE 3: Analysis & comparison
│       ├── __init__.py
│       └── compare_evaluations.py
│
├── results/directed_evo_celltypes_16hpf/
│   ├── designs/                   # Phase 1 outputs
│   │   ├── {celltype}_simple/
│   │   └── {celltype}_weighted/
│   │
│   ├── evaluations/               # Phase 2 outputs
│   │   ├── {celltype}_simple/
│   │   └── {celltype}_weighted/
│   │
│   ├── comparisons/               # Phase 3 outputs
│   │   └── {celltype}/
│   │
│   └── logs/
│       ├── evaluation_logs/       # Phase 2 SLURM logs
│       └── ...                    # Other logs
│
├── SEQUENCE_EVALUATION_README.md  # Detailed evaluation docs
└── WORKFLOW.md                    # This file
```

---

## Quick Start

### Step 1: Design Sequences (Phase 1)

```bash
# Submit all design jobs
sbatch scripts/design/slurm/submit_all_celltypes.sh

# Wait for completion (4 hours per job)
squeue -u $USER
```

### Step 2: Evaluate Sequences (Phase 2)

```bash
# Submit all evaluation jobs
sbatch scripts/evaluation/slurm/submit_batch_evaluate.sh

# Wait for completion (1 hour per job)
squeue -u $USER
```

### Step 3: Compare Approaches (Phase 3)

```bash
# Run comparison analysis
python scripts/analysis/compare_evaluations.py
```

### Step 4: Review Results

```bash
# View summary statistics
cat results/directed_evo_celltypes_16hpf/comparisons/statistical_tests_*.json

# View evaluation scores
cat results/directed_evo_celltypes_16hpf/evaluations/*/evaluation_score.json
```

---

## Detailed Usage

### Design Phase

#### Single Celltype Design

```bash
python scripts/design/design_all_celltypes.py \
    --celltype "myotome" \
    --approach "simple"
```

#### Monitor Design Jobs

```bash
# Check job status
sacct -j JOB_ID --format=JobID,State,Elapsed,NodeList

# View logs
tail -f results/directed_evo_celltypes_16hpf/logs/job_*_*.out
```

### Evaluation Phase

#### Interactive Evaluation (Python)

```python
from scripts.evaluation.evaluate_sequence import evaluate_sequence

# Load your sequence
sequence = "ATCGATCG..."  # Your DNA sequence

# Evaluate
results = evaluate_sequence(
    sequence=sequence,
    ism_scores=None,  # Optional ISM scores
    celltype="myotome",
    timepoint="16hpf",
    output_dir="my_evaluation/",
    motif_pval_threshold=0.0001,
    motif_top_n=50,
    generate_plots=True
)

# Access results
print(f"Total Score: {results['score']['total_score']:.1f}/100")
print(f"Motifs Found: {len(results['motifs_df'])}")
print(f"Interpretation: {results['score']['interpretation']}")
```

#### Batch Evaluation (CLI)

```bash
# Evaluate specific celltypes
python scripts/evaluation/batch_evaluate_designs.py \
    --celltypes "brain,neural_crest,myotome" \
    --approaches "simple"

# Force re-evaluation (overwrite existing)
python scripts/evaluation/batch_evaluate_designs.py --force

# Dry run (preview what would be evaluated)
python scripts/evaluation/batch_evaluate_designs.py --dry_run
```

### Analysis Phase

#### Compare Specific Celltypes

```bash
python scripts/analysis/compare_evaluations.py \
    --celltypes "brain,myotome,neural_crest"
```

#### Access Comparison Results (Python)

```python
import pandas as pd
import json

# Load overlap metrics
overlap_df = pd.read_csv(
    "results/directed_evo_celltypes_16hpf/comparisons/motif_overlap_summary_latest.csv"
)

# Load score comparisons
scores_df = pd.read_csv(
    "results/directed_evo_celltypes_16hpf/comparisons/score_comparison_latest.csv"
)

# Load statistical tests
with open("results/.../statistical_tests_*.json", 'r') as f:
    stats = json.load(f)

print(f"Mean Jaccard Index: {overlap_df['jaccard_index'].mean():.3f}")
print(f"Score difference: {stats['total_score']['mean_diff']:.2f}")
```

---

## Key Parameters

### Design Phase

- **Sequence Length**: 200bp (default)
- **Optimization Rounds**: 10-50 generations
- **Oracle Model**: Decima (pretrained)
- **Loss Function**: Cross-entropy (simple) or weighted cross-entropy (weighted)

### Evaluation Phase

- **Motif P-value Threshold**: 0.0001 (default)
- **Top N Motifs**: 50 (default)
- **Motif Database**: J. Vierstra consensus PWMs (637 TFs)
- **ISM Method**: Per-position mutagenesis scoring

### Analysis Phase

- **Statistical Tests**: Paired t-test, Wilcoxon signed-rank
- **Significance Level**: α = 0.05
- **Effect Size**: Cohen's d

---

## Troubleshooting

### Common Issues

1. **Genomepy Cache Corruption**
   - **Symptom**: `AttributeError: 'NoneType' object has no attribute 'startswith'`
   - **Solution**: Scripts use per-job isolated caches automatically
   - **Manual Fix**: `rm -rf ~/.local/share/genomepy ~/.cache/genomepy`

2. **Missing Evaluation Results**
   - **Symptom**: "sequence_not_found" or "already_evaluated"
   - **Solution**: Check design outputs exist, use `--force` to re-evaluate

3. **SLURM Job Failures**
   - **Check logs**: `results/directed_evo_celltypes_16hpf/logs/*/job_*.err`
   - **Common causes**: Out of memory, timeout, missing dependencies

4. **Module Not Found Errors**
   - **Solution**: Ensure conda environment is activated:
     ```bash
     conda activate /hpc/mydata/yang-joon.kim/.conda/envs/gReLu
     ```

---

## Dependencies

### Python Packages

- `grelu`: TF motif scanning, ISM analysis
- `pymemesuite` (v0.1.0-a3): FIMO motif scanning backend
- `pandas`, `numpy`: Data manipulation
- `matplotlib`, `seaborn`: Visualization
- `scipy`: Statistical tests
- `matplotlib-venn`: Venn diagrams

### System Requirements

- **HPC Cluster**: SLURM workload manager
- **Phase 1 (Design)**: GPU (A100/H100/H200), 32GB RAM, 4 CPUs
- **Phase 2 (Evaluation)**: CPU-only, 8GB RAM, 2 CPUs
- **Phase 3 (Analysis)**: CPU-only, 4GB RAM, 1 CPU

---

## References

### Related Documentation

- [SEQUENCE_EVALUATION_README.md](SEQUENCE_EVALUATION_README.md) - Detailed evaluation pipeline documentation
- [PHASE2_MOTIF_ANALYSIS_PLAN.md](PHASE2_MOTIF_ANALYSIS_PLAN.md) - Original analysis plan

### Scientific Background

- **Decima Model**: Oracle for sequence-to-expression prediction
- **FIMO Algorithm**: Find Individual Motif Occurrences (Grant et al., 2011)
- **J. Vierstra PWMs**: Consensus TF binding motifs from DNase-seq data
- **ISM Method**: In Silico Mutagenesis for importance scoring

---

## Contact

For questions or issues, contact Yang-Joon Kim or consult the repository documentation.

**Last Updated**: December 9, 2025
