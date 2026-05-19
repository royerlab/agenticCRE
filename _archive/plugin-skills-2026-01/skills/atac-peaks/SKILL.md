---
name: atac-peaks
description: Analyze chromatin accessibility peaks near gene TSS for promoter refinement
version: 1.0.0
category: data-discovery
dependencies:
  - scanpy
  - anndata
---

# ATAC Peaks Analysis

Analyze chromatin accessibility (ATAC-seq) data to identify open chromatin regions near gene transcription start sites. This helps refine promoter boundaries to focus on truly accessible regulatory regions.

## When to Use

- **Promoter refinement**: Narrow down promoter regions to accessible chromatin
- **Tissue-specific accessibility**: Check if region is accessible in target cell type
- **Multi-modal integration**: Combine RNA-seq DE genes with ATAC accessibility

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| genes | array | Yes | - | List of gene names to analyze |
| timepoint | string | No | "16hpf" | Developmental timepoint |
| window | int | No | 2000 | bp window around TSS |
| celltype | string | No | - | Optional filter for cell-type-specific peaks |

## Example Usage

```
User: Which promoter regions of my DE genes are actually accessible in myotome?

Agent should:
1. Check ATAC data availability for timepoint
2. Call atac_peaks_near_tss(genes=["myod1", "myog"], celltype="myotome")
3. Report accessible regions and suggest refined boundaries
```

## Expected Output

```json
{
  "peaks": [
    {
      "gene": "myod1",
      "peak_start": -450,
      "peak_end": -100,
      "accessibility_score": 0.85,
      "celltype_specific": true,
      "summit": -275
    },
    {
      "gene": "myog",
      "peak_start": -600,
      "peak_end": -200,
      "accessibility_score": 0.72,
      "celltype_specific": true,
      "summit": -400
    }
  ],
  "n_genes_with_peaks": 2,
  "n_genes_no_peaks": 0,
  "atac_source": "zebrahub_16hpf"
}
```

## Workflow Integration

```
DE analysis → ATAC peaks → Promoter extraction
     ↓            ↓              ↓
  top genes   accessible     refined
              regions        sequences
```

## Graceful Handling

This skill handles missing ATAC data gracefully:

| Scenario | Behavior |
|----------|----------|
| ATAC available | Return peak information |
| ATAC unavailable | Return warning, suggest using full TSS window |
| Gene not found | Mark as "no_peaks", continue with others |

## Output Fields

| Field | Description |
|-------|-------------|
| peak_start | Start position relative to TSS (negative = upstream) |
| peak_end | End position relative to TSS |
| accessibility_score | Normalized accessibility (0-1) |
| celltype_specific | True if peak is enriched in target cell type |
| summit | Position of maximum accessibility |

## Related Skills

- `de-analysis`: Get DE genes for ATAC analysis
- `promoter-extract`: Extract sequences from accessible regions
- `atlas-search`: Check ATAC data availability

## Notes

- ATAC data is optional - workflow continues without it
- Zebrahub provides multiome (RNA + ATAC) for some timepoints
- Cell-type-specific peaks are more informative than bulk
- Summit position often marks key regulatory region
- Window size affects sensitivity vs specificity tradeoff
