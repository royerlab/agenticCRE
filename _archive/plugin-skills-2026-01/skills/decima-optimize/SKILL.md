---
name: decima-optimize
description: >
  Optimize DNA sequences for cell-type-specific regulatory activity using
  directed evolution with greedy ISM (in silico mutagenesis). Iteratively
  improves specificity score (target activity - background activity).
license: MIT
category: design-tools
tags: [optimization, directed-evolution, ism, enhancer, promoter]
compute_required: true
gpu_recommended: L40S
---

# Decima Optimize - Directed Evolution

Optimize DNA sequences for cell-type-specific regulatory activity.

## Overview

The `decima-optimize` skill uses directed evolution via greedy in silico mutagenesis (ISM) to design DNA sequences with high specificity to target cell types. The algorithm:

1. Starts with a random or user-provided sequence
2. Tests all single-nucleotide mutations at each position
3. Keeps the best mutation that improves specificity
4. Repeats until convergence or max iterations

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
  --action optimize \
  --target-celltype myotome \
  --timepoint 16hpf \
  --max-iterations 50
```

**Local Python:**
```python
from agenticcre.sdk.tools.decima_tools import decima_optimize

result = decima_optimize(
    target_celltype="myotome",
    timepoint="16hpf",
    max_iterations=50
)

print(f"Optimized sequence: {result['best_sequence']}")
print(f"Specificity score: {result['best_score']:.4f}")
print(f"Improvement: {result['improvement']:.4f}")
```

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `target_celltype` | string | Yes | - | Target cell type (e.g., 'myotome') |
| `start_sequence` | string | No | random | Starting DNA sequence to optimize |
| `timepoint` | string | No | "16hpf" | Developmental timepoint |
| `element_length` | int | No | 200 | Length if generating random start |
| `max_iterations` | int | No | 50 | Maximum optimization rounds |
| `cargo_seq` | string | No | "" | Optional cargo sequence |
| `early_stopping_patience` | int | No | 10 | Rounds without improvement |
| `min_improvement` | float | No | 0.001 | Minimum improvement threshold |
| `verbose` | bool | No | true | Print progress |
| `output_csv` | string | No | None | Path to save history |

## Output

Returns a dictionary with:

| Field | Type | Description |
|-------|------|-------------|
| `best_sequence` | string | Optimized DNA sequence |
| `best_score` | float | Final specificity score |
| `start_score` | float | Initial specificity score |
| `improvement` | float | Score improvement (best - start) |
| `num_iterations` | int | Actual iterations run |
| `target_mean` | float | Mean activity in target cells |
| `background_mean` | float | Mean activity in background |
| `converged` | bool | Whether optimization converged early |
| `target_celltype` | string | Target cell type used |
| `timepoint` | string | Timepoint used |
| `history` | list | Per-iteration optimization history |

## Example Usage

### Design Muscle-Specific Enhancer
```python
from agenticcre.sdk.tools.decima_tools import decima_optimize

result = decima_optimize(
    target_celltype="myotome",
    timepoint="16hpf",
    max_iterations=50
)

print(f"Designed myotome enhancer:")
print(f"  Sequence: {result['best_sequence'][:50]}...")
print(f"  Specificity: {result['best_score']:.4f}")
print(f"  Target activity: {result['target_mean']:.4f}")
print(f"  Background: {result['background_mean']:.4f}")
print(f"  Converged: {result['converged']}")
```

### Optimize Existing Sequence
```python
# Start from an existing enhancer
existing_sequence = "ATCGATCGATCG..." * 17  # Your 200bp sequence

result = decima_optimize(
    target_celltype="neural_crest",
    start_sequence=existing_sequence,
    timepoint="18hpf",
    max_iterations=100
)

print(f"Improvement: {result['improvement']:.4f}")
```

### Save Optimization History
```python
result = decima_optimize(
    target_celltype="notochord",
    max_iterations=50,
    output_csv="/path/to/optimization_history.csv"
)

# History is also in result['history']
for i, step in enumerate(result['history'][:5]):
    print(f"Round {i}: score={step['score']:.4f}")
```

## Optimization Algorithm

### Greedy ISM (In Silico Mutagenesis)

```
for each iteration:
    for each position in sequence:
        for each nucleotide (A, T, C, G):
            if nucleotide != current:
                mutate sequence at position
                predict activity
                calculate specificity = target_mean - background_mean

    keep best single mutation
    if improvement < min_improvement for patience rounds:
        stop (converged)
```

### Specificity Score
```
specificity = mean(predictions[target_indices]) - mean(predictions[background_indices])
```

Where:
- `target_indices`: Cell types matching the target (e.g., all myotome tasks)
- `background_indices`: All other cell types at the same timepoint

## Parameter Tuning

| Goal | Recommendation |
|------|----------------|
| Quick exploration | `max_iterations=20` |
| Standard design | `max_iterations=50` |
| High optimization | `max_iterations=100` |
| Very aggressive | `max_iterations=200`, `early_stopping_patience=20` |

### Expected Results by Iteration Count

| Iterations | Typical Improvement | Runtime (L40S) |
|------------|---------------------|----------------|
| 20 | 0.05-0.10 | ~5 min |
| 50 | 0.10-0.20 | ~15 min |
| 100 | 0.15-0.25 | ~30 min |

## When to Use This Skill

**Use `decima-optimize` when:**
- Designing new cell-type-specific regulatory elements
- Improving specificity of existing sequences
- Running systematic design campaigns
- Need programmatic control over parameters

**Use `cre-design` instead when:**
- You want natural language interface
- You're new to CRE design
- You need guided assistance

## Common Cell Types

| Cell Type | Description | Best Timepoint |
|-----------|-------------|----------------|
| myotome | Muscle tissue | 16hpf, 24hpf |
| neural_crest | Neural crest cells | 16hpf, 18hpf |
| neural_tube | Neural tube | 16hpf, 24hpf |
| notochord | Notochord | 16hpf, 24hpf |
| epidermis | Epidermal cells | 16hpf |
| blood_progenitors | Blood progenitors | 24hpf |

Use `decima-list-celltypes` to see all available cell types.

## Technical Notes

- Greedy ISM tests 3 × sequence_length mutations per round
- Memory scales with sequence length (~20GB for 200bp)
- Convergence typically occurs within 30-60 iterations
- Multiple runs may find different local optima

## Performance

| Metric | Value |
|--------|-------|
| Cold start | ~30 seconds |
| Per iteration | ~15-20 seconds |
| Memory | ~24GB VRAM |
| Typical runtime | 10-30 minutes |

## Troubleshooting

| Issue | Solution |
|-------|----------|
| No target tasks found | Check cell type name with `decima-list-celltypes` |
| Low improvement | Try different random seed, increase iterations |
| Out of memory | Use SLURM with more GPU memory |
| Early convergence | Reduce `min_improvement`, increase `patience` |

## See Also

- `decima-predict` - Predict activity for a sequence
- `decima-filter-tasks` - Understand target/background tasks
- `decima-list-celltypes` - List available cell types
- `cre-design` - Natural language design interface
