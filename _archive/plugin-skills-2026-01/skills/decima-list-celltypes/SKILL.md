---
name: decima-list-celltypes
description: >
  List all available cell types at a given developmental timepoint.
  Use this to discover what cell types can be targeted for optimization.
license: MIT
category: design-tools
tags: [discovery, cell-type, timepoint, catalog]
compute_required: false
---

# Decima List Cell Types - Discovery

Discover available cell types at developmental timepoints.

## Overview

The `decima-list-celltypes` skill lists all cell types available in the Decima model at a given developmental timepoint. Use this to:

- Discover what cell types you can target for optimization
- Verify correct cell type names before designing
- Explore the model's cell type coverage

## Prerequisites

| Requirement | Description |
|-------------|-------------|
| Python | 3.10+ with agenticcre package installed |
| Decima Checkpoint | For task metadata (no GPU needed) |

## Quick Start

**Local Python:**
```python
from agenticcre.sdk.tools.decima_tools import decima_list_celltypes

result = decima_list_celltypes(timepoint="16hpf")

print(f"Available cell types at 16hpf: {result['count']}")
for ct in result['celltypes'][:10]:
    print(f"  - {ct}")
```

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `timepoint` | string | No | "16hpf" | Developmental timepoint |

## Output

Returns a dictionary with:

| Field | Type | Description |
|-------|------|-------------|
| `celltypes` | list | Sorted list of cell type names |
| `count` | int | Number of unique cell types |
| `timepoint` | string | The timepoint queried |

## Example Usage

### List All Cell Types
```python
from agenticcre.sdk.tools.decima_tools import decima_list_celltypes

result = decima_list_celltypes(timepoint="16hpf")

print(f"=== Cell Types at 16hpf ({result['count']} total) ===")
for celltype in result['celltypes']:
    print(f"  {celltype}")
```

### Search for Specific Types
```python
result = decima_list_celltypes(timepoint="16hpf")

# Find neural-related cell types
neural_types = [ct for ct in result['celltypes'] if 'neural' in ct.lower()]
print(f"Neural cell types: {neural_types}")

# Find muscle-related
muscle_types = [ct for ct in result['celltypes'] if 'myo' in ct.lower() or 'muscle' in ct.lower()]
print(f"Muscle cell types: {muscle_types}")
```

### Compare Timepoints
```python
timepoints = ["10hpf", "14hpf", "16hpf", "18hpf", "24hpf"]

for tp in timepoints:
    result = decima_list_celltypes(timepoint=tp)
    print(f"{tp}: {result['count']} cell types")
```

## Available Timepoints

| Timepoint | Description | Typical Cell Type Count |
|-----------|-------------|------------------------|
| 10hpf | Early development | ~50-100 |
| 14hpf | Pre-somitogenesis | ~100-150 |
| 16hpf | Somitogenesis | ~150-200 |
| 18hpf | Late somitogenesis | ~150-200 |
| 24hpf | 1 day post fertilization | ~200-250 |

## Common Cell Types

### Structural/Tissue Types
- `myotome` - Muscle tissue
- `notochord` - Axial support structure
- `epidermis` - Outer epithelium
- `endoderm` - Inner layer

### Neural Types
- `neural_tube` - Central nervous system precursor
- `neural_crest` - Migratory neural cells
- `brain` - Brain regions
- `spinal_cord` - Spinal cord

### Blood/Immune
- `blood_progenitors` - Hematopoietic progenitors
- `erythroid` - Red blood cell lineage
- `myeloid` - White blood cell lineage

### Mesoderm
- `lateral_mesoderm` - Lateral plate mesoderm
- `somite` - Segmented mesoderm
- `heart` - Cardiac tissue

## When to Use This Skill

**Use `decima-list-celltypes` when:**
- Starting a new design project
- Verifying a cell type name exists
- Exploring what the model can target
- Planning multi-celltype campaigns

**Then use:**
- `decima-optimize` to design for a cell type
- `decima-filter-tasks` to understand task indices

## Technical Notes

- Cell type names come from zebrafish anatomy ontology
- Names are normalized (lowercase, underscores)
- Some cell types appear at multiple timepoints
- Count varies by timepoint (more differentiated at 24hpf)

## See Also

- `decima-filter-tasks` - Filter tasks by cell type
- `decima-optimize` - Design for a cell type
- `cre-design` - Natural language design interface
