---
name: decima-filter-tasks
description: >
  Filter Decima prediction tasks by cell type and developmental timepoint.
  Returns indices of target cell type tasks and background tasks for
  optimization setup.
license: MIT
category: design-tools
tags: [filtering, cell-type, timepoint, tasks]
compute_required: false
---

# Decima Filter Tasks - Cell Type Filtering

Filter prediction tasks by cell type and timepoint.

## Overview

The `decima-filter-tasks` skill identifies which Decima prediction tasks correspond to your target cell type and which are background (all other cell types at the same timepoint). This is useful for:

- Understanding what cell types will be optimized for/against
- Debugging optimization results
- Custom analysis of cell-type-specific predictions

## Prerequisites

| Requirement | Description |
|-------------|-------------|
| Python | 3.10+ with agenticcre package installed |
| Decima Checkpoint | For task metadata (no GPU needed for filtering) |

## Quick Start

**Local Python:**
```python
from agenticcre.sdk.tools.decima_tools import decima_filter_tasks

result = decima_filter_tasks(
    target_celltype="myotome",
    timepoint="16hpf"
)

print(f"Target tasks: {result['target_count']}")
print(f"Background tasks: {result['background_count']}")
print(f"Target cell types: {result['target_celltypes']}")
```

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `target_celltype` | string | Yes | - | Target cell type name |
| `timepoint` | string | No | "16hpf" | Developmental timepoint |

## Output

Returns a dictionary with:

| Field | Type | Description |
|-------|------|-------------|
| `target_count` | int | Number of target tasks |
| `background_count` | int | Number of background tasks |
| `target_indices` | list | List of target task indices |
| `background_indices` | list | List of background task indices |
| `target_celltypes` | list | Unique cell type names in target |
| `timepoint` | string | The timepoint used |

## Example Usage

### Basic Filtering
```python
from agenticcre.sdk.tools.decima_tools import decima_filter_tasks

result = decima_filter_tasks(
    target_celltype="myotome",
    timepoint="16hpf"
)

print(f"Myotome at 16hpf:")
print(f"  {result['target_count']} target tasks")
print(f"  {result['background_count']} background tasks")
print(f"  Cell types: {result['target_celltypes']}")
```

### Use with Predictions
```python
from agenticcre.sdk.tools.decima_tools import decima_predict, decima_filter_tasks

# Get predictions
pred_result = decima_predict(sequence, return_full=True)
predictions = pred_result['predictions']

# Filter tasks
filter_result = decima_filter_tasks("neural_crest", "16hpf")

# Calculate target vs background activity
target_preds = [predictions[i] for i in filter_result['target_indices']]
background_preds = [predictions[i] for i in filter_result['background_indices']]

target_mean = sum(target_preds) / len(target_preds)
background_mean = sum(background_preds) / len(background_preds)
specificity = target_mean - background_mean

print(f"Target mean: {target_mean:.4f}")
print(f"Background mean: {background_mean:.4f}")
print(f"Specificity: {specificity:.4f}")
```

### Explore Different Timepoints
```python
for timepoint in ["10hpf", "14hpf", "16hpf", "18hpf", "24hpf"]:
    result = decima_filter_tasks("notochord", timepoint)
    if result['target_count'] > 0:
        print(f"{timepoint}: {result['target_count']} target tasks")
```

## Understanding Task Filtering

### How Filtering Works

1. Load task metadata from Decima checkpoint
2. Filter by timepoint (exact match)
3. Filter target tasks by cell type name (partial match)
4. Background = all other tasks at same timepoint

### Cell Type Matching

The filter uses partial string matching on the `zebrafish_anatomy_ontology_class_fine` field:

```
Query: "myotome"
Matches: "myotome", "myotome_1", "myotome_anterior", etc.
```

## When to Use This Skill

**Use `decima-filter-tasks` when:**
- Setting up custom optimization workflows
- Debugging unexpected optimization results
- Understanding cell type representation in the model
- Analyzing prediction distributions

**You don't need this for:**
- Standard optimization (handled automatically)
- Getting predictions (use `decima-predict`)
- Listing cell types (use `decima-list-celltypes`)

## Technical Notes

- Task metadata comes from the Decima checkpoint
- No GPU required for filtering (CPU only)
- Total tasks at 16hpf: ~304
- Some cell types have multiple task entries

## See Also

- `decima-list-celltypes` - List all available cell types
- `decima-optimize` - Optimize for cell type specificity
- `decima-predict` - Predict activity across tasks
