---
name: cre-design
description: >
  Natural language interface for designing cell-type-specific cis-regulatory
  elements (enhancers, promoters). Translates user intent into design parameters
  and coordinates the optimization process using Decima deep learning models.
license: MIT
category: design-tools
tags: [design, enhancer, promoter, cell-type, natural-language]
compute_required: true
gpu_recommended: L40S
---

# CRE Design - Natural Language Interface

Design cell-type-specific regulatory elements by describing your biological goal in natural language.

## Overview

The `cre-design` skill provides an intuitive interface for designing enhancers and promoters. Simply describe what you want (e.g., "design a myotome-specific enhancer") and the system will:

1. Parse your goal to extract target cell type, timepoint, and constraints
2. Generate or accept a starting sequence
3. Optimize the sequence for cell-type specificity
4. Return the designed sequence with activity predictions

## Prerequisites

| Requirement | Description |
|-------------|-------------|
| Python | 3.10+ with agenticcre package installed |
| GPU | 24GB+ VRAM (L40S recommended) |
| SLURM | For HPC execution (recommended) |
| Decima Checkpoint | Zebrafish model checkpoint |

## Quick Start

**Natural Language Request:**
```
Design a myotome-specific enhancer at 16hpf with high specificity
```

**SLURM Execution:**
```bash
sbatch scripts/slurm_decima.sh \
  --action design \
  --goal "myotome-specific enhancer at 16hpf"
```

**Local Python:**
```python
from agenticcre.sdk.tools.decima_tools import decima_optimize

# Parse goal: "myotome-specific enhancer at 16hpf"
result = decima_optimize(
    target_celltype="myotome",
    timepoint="16hpf",
    max_iterations=50
)

print(f"Designed sequence: {result['best_sequence']}")
print(f"Specificity score: {result['best_score']:.4f}")
```

## Goal Parsing

The skill extracts the following from natural language goals:

| Component | Examples | Default |
|-----------|----------|---------|
| Target cell type | "myotome", "neural crest", "notochord" | Required |
| Timepoint | "16hpf", "24hpf", "10hpf" | "16hpf" |
| Element type | "enhancer", "promoter" | "enhancer" |
| Off-targets | "avoid epidermis", "minimize neural tube" | None |
| Specificity | "high specificity", "moderate" | "high" |

**Example Goal Parsing:**
```
Input: "Design a neural crest enhancer at 18hpf, avoiding epidermis"

Parsed:
- target_celltype: "neural_crest"
- timepoint: "18hpf"
- element_type: "enhancer"
- off_targets: ["epidermis"]
```

## Output

Returns a dictionary with:

| Field | Type | Description |
|-------|------|-------------|
| `designed_sequence` | string | Optimized DNA sequence (typically 200bp) |
| `specificity_score` | float | Target activity minus background activity |
| `target_mean` | float | Mean predicted activity in target cells |
| `background_mean` | float | Mean activity in non-target cells |
| `improvement` | float | Score improvement from baseline |
| `iterations` | int | Number of optimization rounds |
| `converged` | bool | Whether optimization converged early |

## Example Usage

### Basic Design
```
User: Design a muscle-specific enhancer

Claude: I'll design a myotome-specific enhancer at the default 16hpf timepoint.
[Executes decima_optimize with target_celltype="myotome"]

Result:
- Sequence: ATCG... (200bp)
- Specificity: 0.234
- Target activity: 0.45
- Background activity: 0.22
```

### With Constraints
```
User: Create a notochord enhancer at 24hpf with very high specificity

Claude: I'll optimize for notochord at 24hpf with extended iterations.
[Executes with target_celltype="notochord", timepoint="24hpf", max_iterations=100]
```

### From Existing Sequence
```
User: Optimize this sequence for neural tube: ATCGATCG...

Claude: I'll use your sequence as the starting point.
[Executes with start_sequence="ATCGATCG...", target_celltype="neural_tube"]
```

## When to Use This Skill

**Use `cre-design` when:**
- You want to describe your design goal in natural language
- You need a complete design workflow from goal to sequence
- You're new to CRE design and want guided assistance

**Use `decima-optimize` instead when:**
- You have specific parameters already defined
- You want programmatic control over the optimization
- You're running batch designs

## Available Cell Types

Common cell types at 16hpf:
- `myotome` - Muscle tissue
- `neural_crest` - Neural crest cells
- `neural_tube` - Neural tube
- `notochord` - Notochord
- `epidermis` - Epidermal cells
- `blood_progenitors` - Blood progenitor cells
- `lateral_mesoderm` - Lateral plate mesoderm

Use `decima-list-celltypes` skill to see all 304 available cell types.

## Technical Notes

- Default element length is 200bp (optimal for Decima model)
- Optimization uses greedy ISM (in silico mutagenesis)
- Specificity score = mean(target_predictions) - mean(background_predictions)
- Typical runtime: 10-30 minutes on L40S GPU
- Memory requirement: ~24GB VRAM

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Cell type not found | Use `decima-list-celltypes` to check available names |
| Low specificity | Increase `max_iterations`, try different starting sequence |
| Out of memory | Use SLURM with larger GPU allocation |
| Slow optimization | Reduce `max_iterations` or use smaller batch |

## See Also

- `decima-optimize` - Direct optimization interface
- `decima-predict` - Predict activity for a sequence
- `decima-list-celltypes` - Discover available cell types
- `cre-pipeline` - Full automated workflow with analysis
