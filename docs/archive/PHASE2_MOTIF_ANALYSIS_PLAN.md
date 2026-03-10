---
**⚠️ DEPRECATION NOTICE**

**Status**: SUPERSEDED
**Date Superseded**: December 15, 2025
**Superseded by**:
- `COMPOSITE_SCORING_IMPLEMENTATION_PLAN.md` - Full implementation plan
- `WORKFLOW.md` - Phase 2 (Evaluation) documentation
- `docs/guides/SEQUENCE_EVALUATION_GUIDE.md` - User guide

This document represents the original planning phase for TF motif analysis. The project has evolved to include comprehensive composite scoring with oracle-based metrics, sequence embeddings, and flexible user-defined weighting.

**For current implementation details, see the documents listed above.**

---

# [HISTORICAL DOCUMENT] Detailed Implementation Plan: Motif Scanning Pipeline

**Date**: December 5, 2025
**Original Status**: Awaiting approval to proceed

---

## Overview

Create a complete analysis pipeline to scan evolved sequences for TF motifs and evaluate the input sequence. 
For example, for a given DNA sequence, identify the TF binding motifs, and use Deep Research and Web Research to see if the identified TFs whose binding motifs are present are associated with specific biological pathways (ZFIN) or FishEnrichR. This will help evaluate the synthetic sequence with human interpretable features.

**Key Question**: For a given synthetic regualtory DNA sequence, optimized for cell-type- and tiempoint-specificity with "oracle" models (sequence-to-function models, like Decima), can we interpret the sequence's features such as TF binding motifs, etc., and use these features to "score" the sequences for "evaluation"?

---

## Part 2.1: Create `scripts/analyze_evolved_sequences.py`

### Purpose
Analyze a single evolved sequence (one celltype, one approach) to:
- Extract final evolved sequence from design CSV
- Run ISM (In Silico Mutagenesis) to get per-position importance
- Scan for TF motifs using JASPAR database
- Calculate ISM weights for each motif
- Generate visualizations

### Script Structure

```python
#!/usr/bin/env python3
"""
Analyze evolved sequences: ISM analysis + TF motif scanning

Usage:
    python scripts/analyze_evolved_sequences.py \
        --design_csv results/directed_evo_celltypes_16hpf/designs/brain/simple/optimization_history.csv \
        --celltype "brain" \
        --approach "simple" \
        --model_checkpoint /hpc/scratch/.../pretrained_decima-human_rep0_lr3e-05_seed42/version_0 \
        --output_dir results/directed_evo_celltypes_16hpf/analysis/brain/simple
"""
```

### Key Functions to Implement

#### 1. `load_model(checkpoint_path, device)`
**Purpose**: Load Decima model from checkpoint directory

**Implementation**:
```python
def load_model(checkpoint_path, device):
    """Load model from checkpoint"""
    # Find checkpoint file recursively
    checkpoint_files = glob.glob(
        os.path.join(checkpoint_path, "**", "*epoch*.ckpt"),
        recursive=True
    )
    if not checkpoint_files:
        raise FileNotFoundError(f"No checkpoint found in {checkpoint_path}")

    ckpt_file = sorted(checkpoint_files)[0]

    # Load checkpoint
    ckpt = torch.load(ckpt_file, map_location='cpu', weights_only=False)
    state_dict = ckpt['state_dict']
    model_params = ckpt['hyper_parameters']['model_params']
    train_params = ckpt['hyper_parameters']['train_params']
    data_params = ckpt['hyper_parameters'].get('data_params', {})

    # Import LightningModel
    sys.path.insert(0, '/hpc/mydata/mathias.voges/Projects/research/seq2fun/step/decima-main/src/decima/')
    from lightning import LightningModel

    # Create and load model
    model = LightningModel(model_params, train_params, data_params)
    model.load_state_dict(state_dict)
    model = model.to(device)
    model.eval()

    # Freeze parameters
    for param in model.parameters():
        param.requires_grad = False

    return model, data_params
```

**Returns**: `(model, data_params)`

---

#### 2. `extract_final_sequence(design_csv)`
**Purpose**: Get final evolved sequence from optimization history

**Implementation**:
```python
def extract_final_sequence(design_csv):
    """Extract final evolved sequence from design CSV"""
    df = pd.read_csv(design_csv)

    # Get last row
    final_row = df.iloc[-1]
    final_sequence = final_row['optimized_element']

    # Validate
    if len(final_sequence) != 200:
        raise ValueError(f"Expected 200bp sequence, got {len(final_sequence)}")

    return final_sequence
```

**Returns**: `str` (200bp DNA sequence)

---

#### 3. `run_ism_analysis(model, sequence, target_tasks, background_tasks, genomic_context)`
**Purpose**: Run In Silico Mutagenesis to get per-position importance scores

**Implementation**:
```python
def run_ism_analysis(model, sequence, target_tasks, background_tasks,
                     genomic_context, tss_offset, cargo_seq):
    """Run ISM analysis on evolved sequence"""
    from grelu.sequence.mutate import mutate
    from grelu.sequence.format import strings_to_one_hot

    sequence_length = len(sequence)
    ism_scores = np.zeros((sequence_length, 4))  # 4 bases

    # Place sequence in context
    full_sequence = place_sequence(genomic_context, sequence + cargo_seq, tss_offset)

    # Get baseline prediction
    baseline_pred = make_prediction(model, full_sequence, sequence + cargo_seq,
                                   window_size=len(genomic_context),
                                   tss_offset=tss_offset)
    baseline_specificity = (baseline_pred[target_tasks].mean() -
                           baseline_pred[background_tasks].mean())

    # Test all mutations
    for position in range(sequence_length):
        current_base = sequence[position]
        base_to_idx = {'A': 0, 'C': 1, 'G': 2, 'T': 3}

        for base in ['A', 'C', 'G', 'T']:
            if base == current_base:
                continue

            # Create mutation
            mutated_seq = sequence[:position] + base + sequence[position+1:]
            full_mutated = place_sequence(genomic_context, mutated_seq + cargo_seq,
                                         tss_offset)

            # Get prediction
            mutated_pred = make_prediction(model, full_mutated, mutated_seq + cargo_seq,
                                          window_size=len(genomic_context),
                                          tss_offset=tss_offset)
            mutated_specificity = (mutated_pred[target_tasks].mean() -
                                  mutated_pred[background_tasks].mean())

            # ISM score = effect of mutation
            delta = mutated_specificity - baseline_specificity
            ism_scores[position, base_to_idx[base]] = abs(delta)

    # Mean absolute ISM score per position
    mean_ism_per_position = np.mean(ism_scores, axis=1)

    return mean_ism_per_position, ism_scores
```

**Returns**:
- `mean_ism_per_position`: array of shape (200,)
- `ism_scores`: array of shape (200, 4) with per-base ISM scores

---

#### 4. `scan_for_motifs(sequence, ism_scores, motif_db='JASPAR2024_CORE_vertebrates')`
**Purpose**: Scan sequence for TF motifs and calculate ISM weights

**Implementation**:
```python
def scan_for_motifs(sequence, ism_scores, motif_db='JASPAR2024_CORE_vertebrates',
                   pval_threshold=0.05):
    """Scan sequence for TF motifs using grelu"""
    from grelu.interpret.motifs import scan_sequences

    # Scan for motifs
    motif_hits = scan_sequences(
        sequences=[sequence],
        motif_db=motif_db,
        threshold=pval_threshold,
        rc=True  # Scan both strands
    )

    # Calculate ISM weight for each motif
    motif_results = []
    for hit in motif_hits:
        start = hit['start']
        end = hit['end']

        # Calculate mean ISM weight in motif region
        ism_weight = np.mean(np.abs(ism_scores[start:end]))

        motif_results.append({
            'motif_name': hit['motif_name'],
            'motif_id': hit.get('motif_id', ''),
            'start': start,
            'end': end,
            'strand': hit['strand'],
            'score': hit.get('score', 0),
            'pvalue': hit['pvalue'],
            'ism_weight': ism_weight,
            'sequence': sequence[start:end]
        })

    return pd.DataFrame(motif_results)
```

**Returns**: `pd.DataFrame` with columns `[motif_name, motif_id, start, end, strand, score, pvalue, ism_weight, sequence]`

---

#### 5. `plot_evolution_trajectory(design_csv, output_path)`
**Purpose**: Plot optimization progress over rounds

**Implementation**:
```python
def plot_evolution_trajectory(design_csv, output_path):
    """Plot evolution trajectory"""
    df = pd.read_csv(design_csv)

    fig, axes = plt.subplots(3, 1, figsize=(12, 10))

    # Plot target mean
    axes[0].plot(df['round'], df['target_mean'], 'b-', linewidth=2, label='Target')
    axes[0].set_ylabel('Target Activity')
    axes[0].set_title('Evolution Trajectory')
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)

    # Plot background mean
    axes[1].plot(df['round'], df['background_mean'], 'r-', linewidth=2, label='Background')
    axes[1].set_ylabel('Background Activity')
    axes[1].legend()
    axes[1].grid(True, alpha=0.3)

    # Plot specificity
    axes[2].plot(df['round'], df['specificity'], 'g-', linewidth=2, label='Specificity')
    axes[2].set_xlabel('Optimization Round')
    axes[2].set_ylabel('Specificity (Target - Background)')
    axes[2].legend()
    axes[2].grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
```

---

#### 6. `plot_ism_heatmap(sequence, ism_scores, output_path)`
**Purpose**: Visualize ISM scores as heatmap

**Implementation**:
```python
def plot_ism_heatmap(sequence, ism_scores, output_path):
    """Plot ISM heatmap"""
    fig, ax = plt.subplots(figsize=(20, 4))

    # Create heatmap (4 bases × 200 positions)
    sns.heatmap(ism_scores.T, cmap='YlOrRd', ax=ax,
                yticklabels=['A', 'C', 'G', 'T'],
                cbar_kws={'label': 'ISM Score (|Δ Specificity|)'})

    # Add sequence annotation on top
    for i, base in enumerate(sequence):
        ax.text(i + 0.5, -0.5, base, ha='center', va='center',
               fontsize=6, family='monospace')

    ax.set_xlabel('Position')
    ax.set_ylabel('Alternative Base')
    ax.set_title('In Silico Mutagenesis Heatmap')

    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
```

---

#### 7. `plot_motif_logos(motif_df, sequence, top_n=10, output_dir)`
**Purpose**: Generate sequence logos for top motifs

**Implementation**:
```python
def plot_motif_logos(motif_df, sequence, top_n=10, output_dir):
    """Plot sequence logos for top N motifs by ISM weight"""
    import logomaker

    # Sort by ISM weight
    top_motifs = motif_df.nlargest(top_n, 'ism_weight')

    os.makedirs(output_dir, exist_ok=True)

    for idx, row in top_motifs.iterrows():
        motif_seq = row['sequence']
        motif_name = row['motif_name'].replace('/', '_')

        # Create position frequency matrix
        counts_mat = logomaker.alignment_to_matrix([motif_seq])

        # Generate logo
        fig, ax = plt.subplots(figsize=(len(motif_seq) * 0.5, 2))
        logo = logomaker.Logo(counts_mat, ax=ax)
        logo.style_spines(visible=False)

        ax.set_title(f"{row['motif_name']} (ISM weight: {row['ism_weight']:.3f})")
        ax.set_xlabel('Position')
        ax.set_ylabel('Probability')

        output_path = os.path.join(output_dir, f"motif_{idx:03d}_{motif_name}.png")
        plt.tight_layout()
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
```

---

### Command-Line Arguments

```python
parser = argparse.ArgumentParser(description='Analyze evolved sequences')
parser.add_argument('--design_csv', required=True,
                   help='Path to optimization_history.csv')
parser.add_argument('--celltype', required=True,
                   help='Target celltype name')
parser.add_argument('--approach', required=True, choices=['simple', 'weighted'],
                   help='Loss function approach')
parser.add_argument('--model_checkpoint', required=True,
                   help='Path to model checkpoint directory')
parser.add_argument('--output_dir', required=True,
                   help='Output directory for results')
parser.add_argument('--timepoint', default='16hpf',
                   help='Timepoint for celltype filtering')
parser.add_argument('--motif_pval_threshold', type=float, default=0.05,
                   help='Motif p-value threshold')
parser.add_argument('--device', type=int, default=0,
                   help='GPU device')
parser.add_argument('--chrom', default='4',
                   help='Chromosome for genomic context')
parser.add_argument('--tss_start', type=int, default=29480218,
                   help='TSS start position')
parser.add_argument('--window_size', type=int, default=524288,
                   help='Genomic window size')
parser.add_argument('--tss_offset', type=int, default=163840,
                   help='TSS offset in window')
```

### Output Files

```
{output_dir}/
├── trajectory.csv              # Round-by-round optimization metrics
├── final_motifs.csv            # TF motifs with ISM weights
├── ism_scores.npy              # Raw ISM scores (200 positions × 4 bases)
├── ism_mean_per_position.npy   # Mean ISM per position (200,)
├── evolution_trajectory.png    # Optimization plot
├── ism_heatmap.png             # ISM visualization
└── motif_logos/                # Directory with motif logos
    ├── motif_001_TFAP2A.png
    ├── motif_002_SOX2.png
    └── ...
```

### Dependencies

```python
import pandas as pd
import numpy as np
import torch
import anndata
import sys
import os
from pathlib import Path
import glob
import argparse
import matplotlib.pyplot as plt
import seaborn as sns
import logomaker

from grelu.sequence.format import strings_to_one_hot, intervals_to_strings
from grelu.sequence.mutate import mutate
from grelu.interpret.motifs import scan_sequences

# Decima-specific imports
sys.path.insert(0, '/hpc/mydata/mathias.voges/Projects/research/seq2fun/step/decima-main/src/decima/')
from lightning import LightningModel
```

---

## Part 2.2: Create `scripts/submit_analyze_evolved.sh`

### Purpose
SLURM array job to analyze all 50 designs in parallel (25 celltypes × 2 approaches)

### Script Structure

```bash
#!/bin/bash
#SBATCH --job-name=analyze_evolved_%a
#SBATCH --array=0-49  # 25 celltypes × 2 approaches = 50 jobs
#SBATCH --output=results/directed_evo_celltypes_16hpf/analysis_logs/job_%A_%a.out
#SBATCH --error=results/directed_evo_celltypes_16hpf/analysis_logs/job_%A_%a.err
#SBATCH --time=2:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --mem=50G
#SBATCH --cpus-per-task=4
```

### Key Components

#### 1. Genomepy Cache Isolation
```bash
# Create logs directory
mkdir -p results/directed_evo_celltypes_16hpf/analysis_logs

# ==============================================================================
# GENOMEPY CACHE ISOLATION (CRITICAL!)
# ==============================================================================
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"

echo "Cleaning up any existing genomepy caches..."
rm -rf ~/.local/share/genomepy 2>/dev/null || true
rm -rf ~/.cache/genomepy 2>/dev/null || true
rm -rf /tmp/genomepy* 2>/dev/null || true

mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
echo "✓ Genomepy isolated cache: $GENOMEPY_CACHE_DIR"

unset XDG_CACHE_HOME
```

#### 2. Module Loading
```bash
module purge
module load anaconda/25.3.1
module load cuda/12.1

conda activate /hpc/mydata/yang-joon.kim/.conda/envs/gReLu

cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE
```

#### 3. Array Index Mapping
```bash
# Define celltypes (same as submit_all_celltypes.sh)
CELLTYPES=(
    "adaxial cell"
    "brain"
    "common myeloid progenitor"
    "ectodermal cell"
    "floor plate"
    "hatching gland cell"
    "head mesenchyme"
    "heart"
    "hematopoietic system"
    "lateral mesoderm"
    "lens placode"
    "midbrain hindbrain boundary"
    "myotome"
    "neural crest"
    "neural tube"
    "notochord"
    "optic vesicle"
    "otic placode"
    "paraxial mesoderm"
    "periderm"
    "pronephros"
    "somite"
    "spinal cord neural tube"
    "telencephalon"
    "trigeminal placode"
)

# Map array index to celltype and approach
if [ ${SLURM_ARRAY_TASK_ID} -lt 25 ]; then
    APPROACH="simple"
    CELLTYPE_IDX=${SLURM_ARRAY_TASK_ID}
else
    APPROACH="weighted"
    CELLTYPE_IDX=$((${SLURM_ARRAY_TASK_ID} - 25))
fi

CELLTYPE="${CELLTYPES[$CELLTYPE_IDX]}"
```

#### 4. Input/Output Paths
```bash
# Input: evolved sequence from design phase
DESIGN_CSV="results/directed_evo_celltypes_16hpf/designs/${CELLTYPE}/${APPROACH}/optimization_history.csv"

# Output: analysis results
OUTPUT_DIR="results/directed_evo_celltypes_16hpf/analysis/${CELLTYPE}/${APPROACH}"
mkdir -p "$OUTPUT_DIR"

# Model checkpoint (same as used in design phase)
MODEL_CHECKPOINT="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
```

#### 5. Job Information Logging
```bash
echo "=========================================================================="
echo "MOTIF ANALYSIS JOB"
echo "=========================================================================="
echo ""
echo "Job ID:       ${SLURM_JOB_ID}"
echo "Array Task:   ${SLURM_ARRAY_TASK_ID}"
echo "Node:         ${SLURM_NODELIST}"
echo "Start Time:   $(date)"
echo ""
echo "Configuration:"
echo "  Celltype:   ${CELLTYPE}"
echo "  Approach:   ${APPROACH}"
echo "  Input CSV:  ${DESIGN_CSV}"
echo "  Output:     ${OUTPUT_DIR}"
echo ""
echo "=========================================================================="
```

#### 6. Python Execution
```bash
python scripts/analyze_evolved_sequences.py \
    --design_csv "$DESIGN_CSV" \
    --celltype "$CELLTYPE" \
    --approach "$APPROACH" \
    --model_checkpoint "$MODEL_CHECKPOINT" \
    --output_dir "$OUTPUT_DIR" \
    --timepoint "16hpf" \
    --device 0

EXIT_CODE=$?
```

#### 7. Error Handling
```bash
echo ""
echo "=========================================================================="
echo "Job Completed"
echo "=========================================================================="
echo ""
echo "Exit code:    ${EXIT_CODE}"
echo "End time:     $(date)"
echo ""

if [ ${EXIT_CODE} -eq 0 ]; then
    echo "✓ SUCCESS"
    echo ""
    echo "Outputs generated:"
    ls -lh "$OUTPUT_DIR"
else
    echo "✗ FAILED"
    echo ""
    echo "Troubleshooting:"
    echo "  - Check input CSV exists: $DESIGN_CSV"
    echo "  - Check model checkpoint: $MODEL_CHECKPOINT"
    echo "  - Review error log: results/directed_evo_celltypes_16hpf/analysis_logs/job_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}.err"
fi

exit ${EXIT_CODE}
```

---

## Part 2.3: Create `scripts/compare_motifs.py`

### Purpose
Compare TF motifs between simple and weighted approaches across all celltypes

### Script Structure

```python
#!/usr/bin/env python3
"""
Compare motifs between simple and weighted approaches

Usage:
    python scripts/compare_motifs.py \
        --analysis_dir results/directed_evo_celltypes_16hpf/analysis \
        --output_dir results/directed_evo_celltypes_16hpf/motif_comparison
"""
```

### Key Functions to Implement

#### 1. `load_all_motifs(analysis_dir)`
**Purpose**: Load all motif CSV files from analysis directory

**Implementation**:
```python
def load_all_motifs(analysis_dir):
    """Load all motif CSV files"""
    motif_files = glob.glob(
        os.path.join(analysis_dir, "**/final_motifs.csv"),
        recursive=True
    )

    all_motifs = []
    for filepath in motif_files:
        # Parse celltype and approach from path
        # Example: .../analysis/brain/simple/final_motifs.csv
        parts = Path(filepath).parts
        celltype = parts[-3]
        approach = parts[-2]

        df = pd.read_csv(filepath)
        df['celltype'] = celltype
        df['approach'] = approach

        all_motifs.append(df)

    combined = pd.concat(all_motifs, ignore_index=True)
    return combined
```

**Returns**: `pd.DataFrame` with all motifs, including celltype and approach columns

---

#### 2. `compute_motif_statistics(motifs_df)`
**Purpose**: Calculate overlap metrics per celltype

**Implementation**:
```python
def compute_motif_statistics(motifs_df):
    """Compute per-celltype motif statistics"""
    results = []

    celltypes = motifs_df['celltype'].unique()

    for celltype in celltypes:
        # Get motifs for this celltype
        simple_motifs = set(
            motifs_df[(motifs_df['celltype'] == celltype) &
                     (motifs_df['approach'] == 'simple')]['motif_name']
        )
        weighted_motifs = set(
            motifs_df[(motifs_df['celltype'] == celltype) &
                     (motifs_df['approach'] == 'weighted')]['motif_name']
        )

        # Calculate statistics
        intersection = simple_motifs & weighted_motifs
        union = simple_motifs | weighted_motifs

        jaccard_index = len(intersection) / len(union) if union else 0

        results.append({
            'celltype': celltype,
            'n_simple': len(simple_motifs),
            'n_weighted': len(weighted_motifs),
            'n_shared': len(intersection),
            'n_simple_only': len(simple_motifs - weighted_motifs),
            'n_weighted_only': len(weighted_motifs - simple_motifs),
            'jaccard_index': jaccard_index,
            'percent_shared': 100 * len(intersection) / max(len(simple_motifs), len(weighted_motifs))
        })

    return pd.DataFrame(results)
```

**Returns**: `pd.DataFrame` with per-celltype statistics

---

#### 3. `identify_differential_motifs(motifs_df, ism_weight_threshold=1.0)`
**Purpose**: Find motifs unique to each approach

**Implementation**:
```python
def identify_differential_motifs(motifs_df, ism_weight_threshold=1.0):
    """Identify motifs unique to simple or weighted approaches"""
    # Filter by ISM weight
    motifs_df = motifs_df[motifs_df['ism_weight'] >= ism_weight_threshold].copy()

    simple_only = []
    weighted_only = []
    shared = []

    celltypes = motifs_df['celltype'].unique()

    for celltype in celltypes:
        ct_df = motifs_df[motifs_df['celltype'] == celltype]

        simple_motifs = set(ct_df[ct_df['approach'] == 'simple']['motif_name'])
        weighted_motifs = set(ct_df[ct_df['approach'] == 'weighted']['motif_name'])

        # Simple-specific
        for motif in (simple_motifs - weighted_motifs):
            row = ct_df[(ct_df['motif_name'] == motif) &
                       (ct_df['approach'] == 'simple')].iloc[0]
            simple_only.append({
                'celltype': celltype,
                'motif_name': motif,
                'ism_weight': row['ism_weight'],
                'pvalue': row['pvalue']
            })

        # Weighted-specific
        for motif in (weighted_motifs - simple_motifs):
            row = ct_df[(ct_df['motif_name'] == motif) &
                       (ct_df['approach'] == 'weighted')].iloc[0]
            weighted_only.append({
                'celltype': celltype,
                'motif_name': motif,
                'ism_weight': row['ism_weight'],
                'pvalue': row['pvalue']
            })

        # Shared motifs (compare ISM weights)
        for motif in (simple_motifs & weighted_motifs):
            simple_row = ct_df[(ct_df['motif_name'] == motif) &
                              (ct_df['approach'] == 'simple')].iloc[0]
            weighted_row = ct_df[(ct_df['motif_name'] == motif) &
                                (ct_df['approach'] == 'weighted')].iloc[0]
            shared.append({
                'celltype': celltype,
                'motif_name': motif,
                'ism_weight_simple': simple_row['ism_weight'],
                'ism_weight_weighted': weighted_row['ism_weight'],
                'ism_weight_diff': weighted_row['ism_weight'] - simple_row['ism_weight']
            })

    return (pd.DataFrame(simple_only),
            pd.DataFrame(weighted_only),
            pd.DataFrame(shared))
```

**Returns**: Tuple of 3 DataFrames `(simple_only, weighted_only, shared)`

---

#### 4. `plot_motif_enrichment_heatmap(motifs_df, output_path)`
**Purpose**: Create heatmap showing motif enrichment across celltypes

**Implementation**:
```python
def plot_motif_enrichment_heatmap(motifs_df, output_path):
    """Plot motif enrichment heatmap"""
    # Pivot to create matrix: celltypes × motifs
    # Use ISM weight as value

    # Get top motifs by frequency
    top_motifs = (motifs_df.groupby('motif_name')
                          .size()
                          .nlargest(30)
                          .index.tolist())

    # Filter to top motifs
    df_filtered = motifs_df[motifs_df['motif_name'].isin(top_motifs)].copy()

    # Create separate matrices for simple and weighted
    simple_matrix = df_filtered[df_filtered['approach'] == 'simple'].pivot_table(
        index='celltype',
        columns='motif_name',
        values='ism_weight',
        fill_value=0
    )

    weighted_matrix = df_filtered[df_filtered['approach'] == 'weighted'].pivot_table(
        index='celltype',
        columns='motif_name',
        values='ism_weight',
        fill_value=0
    )

    # Plot side-by-side
    fig, axes = plt.subplots(1, 2, figsize=(24, 10))

    sns.heatmap(simple_matrix, cmap='YlOrRd', ax=axes[0],
                cbar_kws={'label': 'ISM Weight'})
    axes[0].set_title('Simple Approach')
    axes[0].set_xlabel('Motif')
    axes[0].set_ylabel('Celltype')

    sns.heatmap(weighted_matrix, cmap='YlOrRd', ax=axes[1],
                cbar_kws={'label': 'ISM Weight'})
    axes[1].set_title('Weighted Approach')
    axes[1].set_xlabel('Motif')
    axes[1].set_ylabel('')

    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
```

---

#### 5. `plot_venn_diagrams(motifs_df, output_dir)`
**Purpose**: Create Venn diagrams showing motif overlap per celltype

**Implementation**:
```python
def plot_venn_diagrams(motifs_df, output_dir):
    """Plot Venn diagrams for each celltype"""
    from matplotlib_venn import venn2

    os.makedirs(output_dir, exist_ok=True)

    celltypes = motifs_df['celltype'].unique()

    for celltype in celltypes:
        ct_df = motifs_df[motifs_df['celltype'] == celltype]

        simple_motifs = set(ct_df[ct_df['approach'] == 'simple']['motif_name'])
        weighted_motifs = set(ct_df[ct_df['approach'] == 'weighted']['motif_name'])

        fig, ax = plt.subplots(figsize=(8, 6))
        venn2([simple_motifs, weighted_motifs],
              set_labels=('Simple', 'Weighted'),
              ax=ax)
        ax.set_title(f'{celltype}\nMotif Overlap')

        output_path = os.path.join(output_dir,
                                  f"{celltype.replace(' ', '_')}_motif_overlap.png")
        plt.tight_layout()
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
```

---

#### 6. `generate_summary_report(statistics_df, simple_only_df, weighted_only_df, output_path)`
**Purpose**: Generate markdown summary report

**Implementation**:
```python
def generate_summary_report(statistics_df, simple_only_df, weighted_only_df,
                           shared_df, output_path):
    """Generate markdown summary report"""
    with open(output_path, 'w') as f:
        f.write("# Motif Comparison: Simple vs. Weighted Approaches\n\n")
        f.write(f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("---\n\n")

        f.write("## Overall Statistics\n\n")
        f.write(f"- **Total celltypes analyzed**: {len(statistics_df)}\n")
        f.write(f"- **Mean Jaccard index**: {statistics_df['jaccard_index'].mean():.3f}\n")
        f.write(f"- **Celltypes with >90% overlap**: {(statistics_df['jaccard_index'] > 0.9).sum()}\n")
        f.write(f"- **Celltypes with <50% overlap**: {(statistics_df['jaccard_index'] < 0.5).sum()}\n\n")

        f.write("## Per-Celltype Statistics\n\n")
        f.write(statistics_df.to_markdown(index=False))
        f.write("\n\n")

        f.write("## Unique Motifs\n\n")
        f.write(f"### Simple-Only Motifs (n={len(simple_only_df)})\n\n")
        if len(simple_only_df) > 0:
            top_simple = simple_only_df.nlargest(10, 'ism_weight')
            f.write(top_simple.to_markdown(index=False))
        else:
            f.write("*No unique motifs found in simple approach*\n")
        f.write("\n\n")

        f.write(f"### Weighted-Only Motifs (n={len(weighted_only_df)})\n\n")
        if len(weighted_only_df) > 0:
            top_weighted = weighted_only_df.nlargest(10, 'ism_weight')
            f.write(top_weighted.to_markdown(index=False))
        else:
            f.write("*No unique motifs found in weighted approach*\n")
        f.write("\n\n")

        f.write("## Interpretation\n\n")
        mean_jaccard = statistics_df['jaccard_index'].mean()
        if mean_jaccard > 0.9:
            f.write("**High overlap**: Simple and weighted approaches converge to nearly identical ")
            f.write("regulatory logic. Despite potentially different loss function rankings during ")
            f.write("optimization, the final sequences encode similar TF binding sites.\n\n")
        elif mean_jaccard > 0.7:
            f.write("**Moderate overlap**: Simple and weighted approaches show substantial similarity ")
            f.write("in TF binding sites, with some differences. The weighted approach may select ")
            f.write("slightly different motif combinations.\n\n")
        else:
            f.write("**Low overlap**: Simple and weighted approaches produce meaningfully different ")
            f.write("regulatory sequences. The weighted loss function successfully drives evolution ")
            f.write("toward different TF binding patterns.\n\n")
```

---

### Command-Line Arguments

```python
parser = argparse.ArgumentParser(description='Compare motifs between approaches')
parser.add_argument('--analysis_dir', required=True,
                   help='Analysis directory containing {celltype}/{approach}/final_motifs.csv')
parser.add_argument('--output_dir', required=True,
                   help='Output directory for comparison results')
parser.add_argument('--ism_weight_threshold', type=float, default=1.0,
                   help='Minimum ISM weight for differential motif analysis')
```

### Output Files

```
results/directed_evo_celltypes_16hpf/motif_comparison/
├── motif_statistics.csv           # Per-celltype overlap metrics
├── unique_motifs_simple.csv       # Motifs only in simple approach
├── unique_motifs_weighted.csv     # Motifs only in weighted approach
├── shared_motifs_comparison.csv   # ISM weight differences for shared motifs
├── enrichment_heatmap.png         # Motif family enrichment
├── venn_diagrams/                 # Per-celltype Venn diagrams
│   ├── brain_motif_overlap.png
│   ├── neural_crest_motif_overlap.png
│   └── ...
└── MOTIF_COMPARISON_SUMMARY.md    # Human-readable report
```

---

## File Organization After Implementation

```
agenticCRE/
├── scripts/
│   ├── analyze_evolved_sequences.py          # NEW (~500 lines)
│   ├── compare_motifs.py                      # NEW (~400 lines)
│   ├── submit_analyze_evolved.sh             # NEW (~150 lines)
│   └── slurm_scripts/
│       └── submit_all_celltypes.sh            # MODIFIED (Phase 1 - genomepy fix)
│
└── results/directed_evo_celltypes_16hpf/
    ├── designs/                               # EXISTING
    │   └── {celltype}/{approach}/
    │       └── optimization_history.csv
    │
    ├── analysis/                              # NEW DIRECTORY
    │   ├── analysis_logs/                     # SLURM logs
    │   └── {celltype}/{approach}/
    │       ├── trajectory.csv
    │       ├── final_motifs.csv
    │       ├── ism_scores.npy
    │       ├── ism_mean_per_position.npy
    │       ├── evolution_trajectory.png
    │       ├── ism_heatmap.png
    │       └── motif_logos/
    │
    └── motif_comparison/                      # NEW DIRECTORY
        ├── motif_statistics.csv
        ├── unique_motifs_simple.csv
        ├── unique_motifs_weighted.csv
        ├── shared_motifs_comparison.csv
        ├── enrichment_heatmap.png
        ├── venn_diagrams/
        └── MOTIF_COMPARISON_SUMMARY.md
```

---

## Testing Strategy

### Test 1: Single Sequence Analysis (Quick Validation)

**Purpose**: Verify analyze_evolved_sequences.py works correctly

**Steps**:
```bash
# Pick one completed design (e.g., brain, simple)
python scripts/analyze_evolved_sequences.py \
    --design_csv results/directed_evo_celltypes_16hpf/designs/brain/simple/optimization_history.csv \
    --celltype "brain" \
    --approach "simple" \
    --model_checkpoint /hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0 \
    --output_dir results/directed_evo_celltypes_16hpf/analysis/brain/simple \
    --device 0
```

**Expected Outputs**:
- `trajectory.csv` - Evolution metrics per round
- `final_motifs.csv` - TF motifs with ISM weights (should have >0 rows)
- `ism_scores.npy` - ISM scores array (200 × 4)
- `ism_mean_per_position.npy` - Mean ISM per position (200,)
- `evolution_trajectory.png` - Should show increasing specificity
- `ism_heatmap.png` - Should show non-zero ISM scores
- `motif_logos/` - Directory with logo PNGs

**Validation Checks**:
1. All files created successfully
2. `final_motifs.csv` has expected columns: `[motif_name, motif_id, start, end, strand, score, pvalue, ism_weight, sequence]`
3. ISM heatmap shows variation (not all zeros/uniform)
4. Evolution trajectory shows optimization progress (target increasing, background decreasing)
5. At least some motifs found (not empty dataframe)

**Time Estimate**: ~10-15 minutes

---

### Test 2: Small Array Job (6 Analyses)

**Purpose**: Test SLURM array job infrastructure

**Steps**:
```bash
# Temporarily modify submit_analyze_evolved.sh
# Change: #SBATCH --array=0-49
# To:     #SBATCH --array=0-5

# Submit test job (3 celltypes × 2 approaches = 6 jobs)
sbatch scripts/submit_analyze_evolved.sh
```

**Celltypes Tested** (array indices 0-5):
- 0: adaxial cell, simple
- 1: brain, simple
- 2: common myeloid progenitor, simple
- 3: adaxial cell, weighted
- 4: brain, weighted
- 5: common myeloid progenitor, weighted

**Monitor**:
```bash
# Check job status
squeue -u $USER

# Check logs
tail -f results/directed_evo_celltypes_16hpf/analysis_logs/job_*_0.out
```

**Validation Checks**:
1. All 6 jobs complete successfully
2. No genomepy cache errors in stderr logs
3. All expected output directories created
4. Compare outputs across celltypes/approaches for sanity

**Time Estimate**: ~1 hour (6 jobs × 10 min each)

---

### Test 3: Motif Comparison (Subset)

**Purpose**: Verify compare_motifs.py works on test data

**Steps**:
```bash
# Run comparison on the 6 test analyses
python scripts/compare_motifs.py \
    --analysis_dir results/directed_evo_celltypes_16hpf/analysis \
    --output_dir results/directed_evo_celltypes_16hpf/motif_comparison_test \
    --ism_weight_threshold 1.0
```

**Expected Outputs**:
- `motif_statistics.csv` - Should have 3 rows (3 celltypes tested)
- `unique_motifs_simple.csv` - May be empty or have few rows
- `unique_motifs_weighted.csv` - May be empty or have few rows
- `shared_motifs_comparison.csv` - Shared motifs with ISM weight comparisons
- `enrichment_heatmap.png` - Heatmap with 3 celltypes
- `venn_diagrams/` - 3 Venn diagram PNGs
- `MOTIF_COMPARISON_SUMMARY.md` - Markdown report

**Validation Checks**:
1. Statistics CSV has reasonable Jaccard indices (0-1 range)
2. Venn diagrams show overlap between simple/weighted
3. Summary report generates without errors
4. If Jaccard index is very high (>0.95), expect few unique motifs

**Time Estimate**: ~5 minutes

---

## Dependencies to Install/Verify

Before starting implementation, verify all required packages:

```bash
# Activate environment
conda activate gReLu

# Check core dependencies
python -c "import logomaker; print('✓ logomaker')" || echo "✗ logomaker MISSING"
python -c "from grelu.interpret.motifs import scan_sequences; print('✓ grelu motif scanning')" || echo "✗ grelu motifs MISSING"
python -c "import matplotlib; import seaborn; print('✓ plotting')" || echo "✓ plotting"
python -c "from matplotlib_venn import venn2; print('✓ matplotlib-venn')" || echo "✗ matplotlib-venn MISSING"
python -c "import pandas; print('✓ pandas')" || echo "✗ pandas MISSING"

# Install missing packages if needed
pip install logomaker matplotlib-venn
```

**Note**: If `grelu.interpret.motifs.scan_sequences` is not available, we'll need to use an alternative motif scanning tool (e.g., FIMO from MEME suite).

---

## Implementation Timeline

### Week 1: Script Development
- **Days 1-2**: Implement `analyze_evolved_sequences.py`
  - Core functions (load_model, extract_sequence, ISM analysis)
  - Motif scanning integration
  - Visualization functions
  - Test on single sequence (Test 1)

- **Day 3**: Implement `submit_analyze_evolved.sh`
  - SLURM array job structure
  - Genomepy isolation
  - Array index mapping
  - Test with small array (Test 2)

- **Days 4-5**: Implement `compare_motifs.py`
  - Load and aggregate motif data
  - Statistics computation
  - Visualization functions
  - Summary report generation
  - Test on subset (Test 3)

### Week 2: Full Deployment
- **Day 1**: Submit full array job (50 analyses)
  - Monitor for failures
  - Debug any issues
  - ~4 hours compute time

- **Day 2**: Run motif comparison on all results
  - Generate all comparison outputs
  - Review results for biological insights

- **Day 3**: Update analysis reports
  - Add motif analysis section to `APPROACH_COMPARISON_SUMMARY.md`
  - Interpret biological significance
  - Prepare figures for publication

---

## Expected Biological Insights

After completing Phase 2, we will be able to answer:

### 1. Do simple vs. weighted approaches encode similar regulatory logic?
- **If motifs are nearly identical (Jaccard > 0.9)**:
  - Both approaches converge to similar regulatory programs
  - The loss function differences didn't drive meaningfully different TF binding patterns
  - Supports the deterministic ISM finding - subtle differences don't matter

- **If motifs differ substantially (Jaccard < 0.7)**:
  - The approaches encode different regulatory mechanisms
  - Weighted approach may favor certain TF families over others
  - Despite identical ISM paths, final sequences have biological differences

### 2. Which TF binding sites drive cell-type specificity?
- **High ISM weight motifs** are critical for specificity
- Compare with known celltype regulators (e.g., SOX2 for neural, PAX6 for eye, etc.)
- Validate biological relevance of designed sequences

### 3. Are there approach-specific motif patterns?
- **Simple approach**: May favor general regulatory elements
- **Weighted approach**: May select celltype-specific TFs more precisely
- Analyze TF family enrichments (developmental regulators, signaling pathway TFs, etc.)

### 4. Publication-Ready Visualizations
- **ISM heatmaps**: Show which positions matter most for specificity
- **Motif enrichment heatmaps**: Compare TF binding across celltypes/approaches
- **Trajectory plots**: Document optimization dynamics
- **Venn diagrams**: Visualize motif overlap per celltype

---

## Next Steps After Phase 2

Based on results, potential follow-ups:

### If Motifs Are Nearly Identical:
1. **Confirms deterministic ISM limitation**: Loss function differences too subtle
2. **Test stochastic methods**: Genetic algorithms, simulated annealing
3. **Amplify loss differences**: Try stronger similarity weighting (higher power)

### If Motifs Differ Substantially:
1. **Investigate biological relevance**: Which approach found better TF combinations?
2. **Experimental validation**: Test designed sequences in vivo (zebrafish transgenics)
3. **Mechanistic analysis**: Why did weighted approach select different TFs?

---

## Questions for User Review

Please review this plan and provide feedback on:

1. **Scope**: Is this the right level of analysis detail, or should we simplify?
2. **Dependencies**: Can you verify that `grelu.interpret.motifs` is available in your gReLu environment?
3. **Resources**: 50 jobs × 2 hours = 100 GPU-hours. Is this acceptable?
4. **Prioritization**: Should we implement all 3 scripts, or start with analyze_evolved_sequences.py only?
5. **Modifications**: Any changes to motif databases, ISM parameters, or output formats?

---

**Ready to proceed with implementation once you approve the plan!**
