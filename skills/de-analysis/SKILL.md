---
name: de-analysis
description: Compute differentially expressed genes for a target cell type from single-cell atlases
version: 1.0.0
category: gene-analysis
dependencies:
  - scanpy
  - anndata
---

# Differential Expression Analysis

Identify genes that are differentially expressed in a target cell type compared to all other cell types at the same developmental timepoint.

## When to Use

- **Finding marker genes**: Identify genes specific to a cell type (e.g., myod1 for myotome)
- **Promoter initialization**: Get top DE genes to extract promoters for optimization
- **Understanding cell identity**: Explore which TFs define a cell type

## Prerequisites

- Zebrahub or other single-cell atlas data available locally
- Target cell type must exist in the atlas at the specified timepoint

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| celltype | string | Yes | - | Target cell type (e.g., "myotome", "neural_crest") |
| timepoint | string | No | "16hpf" | Developmental timepoint |
| top_n | integer | No | 10 | Number of top DE genes to return |
| method | string | No | "wilcoxon" | Statistical test method |
| min_fold_change | number | No | 1.5 | Minimum fold change threshold |

## Example Usage

```
User: Find the top 10 differentially expressed genes for myotome at 16hpf

Agent should:
1. Call de_analysis(celltype="myotome", timepoint="16hpf", top_n=10)
2. Return gene list with statistics
```

## Expected Output

```json
{
  "genes": ["myod1", "myog", "myhz2", "acta1", "tnni2"],
  "log_fold_changes": [3.2, 2.8, 2.5, 2.3, 2.1],
  "pvalues_adj": [1e-15, 1e-12, 1e-10, 1e-9, 1e-8],
  "celltype": "myotome",
  "timepoint": "16hpf",
  "n_cells_target": 500,
  "n_cells_background": 12000
}
```

## Integration with Workflow

This skill is typically used as **Step 2** in the promoter design workflow:

```
1. Atlas discovery → 2. DE analysis → 3. Promoter extraction → 4. Optimization
```

The DE genes returned are then passed to `promoter-extract` to get starting sequences.

## Notes

- Uses Wilcoxon rank-sum test by default (robust, non-parametric)
- Requires at least 10 cells in target group for reliable DE
- Partial cell type name matching is supported (e.g., "myo" matches "myotome")
