---
name: decima-predict
description: >
  Predict regulatory activity of a DNA sequence across 304 zebrafish cell types
  at various developmental timepoints using the Decima deep learning model.
  Returns activity predictions and summary statistics.
license: MIT
category: design-tools
tags: [prediction, activity, cell-type, decima]
compute_required: true
gpu_recommended: L40S
---

# Decima Predict - Activity Prediction

Predict regulatory element activity across 304 zebrafish cell types.

## Overview

The `decima-predict` skill uses the Decima deep learning model to predict how active a given DNA sequence will be as a regulatory element across different cell types and developmental timepoints. This is essential for:

- Evaluating designed sequences before wet-lab testing
- Understanding cell-type specificity of existing elements
- Comparing activity profiles between sequences

## Prerequisites

| Requirement | Description |
|-------------|-------------|
| Python | 3.10+ with agenticcre package installed |
| GPU | 24GB+ VRAM (L40S recommended) |
| SLURM | For HPC execution (recommended) |
| Decima Checkpoint | Zebrafish model checkpoint |

## Quick Start

**SLURM Execution:**
```bash
sbatch scripts/slurm_decima.sh \
  --action predict \
  --sequence "ATCGATCGATCG..."
```

**Local Python:**
```python
from agenticcre.sdk.tools.decima_tools import decima_predict

result = decima_predict(
    sequence="ATCGATCGATCG...",  # Your 200bp sequence
    cargo_seq=""                  # Optional cargo sequence
)

print(f"Mean activity: {result['mean']:.4f}")
print(f"Max activity: {result['max']:.4f}")
print(f"Across {result['num_tasks']} cell type predictions")
```

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `sequence` | string | Yes | - | DNA sequence (A/T/C/G only, typically 200bp) |
| `cargo_seq` | string | No | "" | Optional cargo sequence (e.g., EBFP reporter) |
| `return_full` | bool | No | false | Include full predictions array |

## Output

Returns a dictionary with:

| Field | Type | Description |
|-------|------|-------------|
| `shape` | list | Predictions array shape (e.g., [304]) |
| `num_tasks` | int | Number of cell type predictions (304) |
| `mean` | float | Mean activity across all cell types |
| `max` | float | Maximum activity in any cell type |
| `min` | float | Minimum activity |
| `std` | float | Standard deviation of activity |
| `predictions` | list | Full predictions array (if return_full=true) |

## Example Usage

### Basic Prediction
```python
from agenticcre.sdk.tools.decima_tools import decima_predict

# Generate a test sequence
sequence = "ATCG" * 50  # 200bp

result = decima_predict(sequence)
print(f"Activity summary:")
print(f"  Mean: {result['mean']:.4f}")
print(f"  Max:  {result['max']:.4f}")
print(f"  Min:  {result['min']:.4f}")
print(f"  Std:  {result['std']:.4f}")
```

### With Cargo Sequence
```python
# EBFP cargo sequence for experimental validation
ebfp_cargo = "ATGGTGAGCAAGGGCGAG..."  # Your cargo

result = decima_predict(
    sequence="ATCGATCG...",
    cargo_seq=ebfp_cargo
)
```

### Get Full Predictions
```python
result = decima_predict(
    sequence="ATCGATCG...",
    return_full=True
)

# Access individual cell type predictions
predictions = result['predictions']  # List of 304 values
```

## Interpreting Results

### Activity Levels
| Activity Value | Interpretation |
|----------------|----------------|
| > 0.5 | High activity |
| 0.2 - 0.5 | Moderate activity |
| 0.1 - 0.2 | Low activity |
| < 0.1 | Minimal/no activity |

### Specificity Assessment
- **High std**: Sequence is cell-type specific
- **Low std**: Sequence is broadly active (ubiquitous)
- **High max, low mean**: Strong specificity to few cell types

## When to Use This Skill

**Use `decima-predict` when:**
- Evaluating a designed or existing sequence
- Comparing activity between sequences
- Checking activity before/after optimization
- Understanding baseline activity

**Use `decima-optimize` instead when:**
- You want to improve a sequence for specificity
- You need to design a new regulatory element

## Technical Notes

- Model predicts activity for 304 cell types across zebrafish development
- Optimal input length is 200bp (model's training window)
- Predictions are relative activity levels, not absolute expression
- First prediction includes model loading (~30s cold start)

## Performance

| Metric | Value |
|--------|-------|
| Cold start | ~30 seconds |
| Per sequence | ~0.5 seconds |
| Memory | ~20GB VRAM |
| Batch capability | Yes (via local execution) |

## See Also

- `decima-optimize` - Optimize sequence for specificity
- `decima-filter-tasks` - Filter predictions by cell type
- `decima-list-celltypes` - List available cell types
