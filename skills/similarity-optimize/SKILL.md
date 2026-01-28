---
name: similarity-optimize
description: ISM optimization with similarity-weighted loss for biologically-informed specificity
version: 1.0.0
category: optimization
dependencies:
  - torch
  - grelu
---

# Similarity-Weighted Optimization

Optimize DNA sequences using ISM (In Silico Mutagenesis) with similarity-weighted loss. This penalizes off-target activity more heavily for cell types that are biologically dissimilar to the target.

## When to Use

- **Biologically-informed design**: When you want off-target penalties weighted by cell-type relationships
- **Tissue-specific enhancers**: Designing for tissues with known similar/dissimilar cell types
- **Improved specificity**: When standard ISM produces sequences active in related cell types

## Key Concept

Standard ISM treats all off-target cell types equally. Similarity-weighted loss:

- **Low penalty** for activity in similar cell types (e.g., somite when targeting myotome)
- **High penalty** for activity in dissimilar cell types (e.g., brain when targeting myotome)

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| target_celltype | string | Yes | - | Target cell type (e.g., "myotome") |
| start_sequence | string | No | random | Starting DNA sequence |
| timepoint | string | No | "16hpf" | Developmental timepoint |
| similarity_power | number | No | 2.0 | Higher values amplify similarity differences |
| lambda_offtarget | number | No | 1.0 | Weight for off-target penalty |
| max_iterations | integer | No | 100 | Maximum optimization rounds |

## Example Usage

```
User: Optimize a sequence for myotome specificity using similarity weighting

Agent should:
1. Call similarity_optimize(
     target_celltype="myotome",
     timepoint="16hpf",
     similarity_power=2.0,
     max_iterations=100
   )
2. Return optimized sequence with score and similarity weights used
```

## Expected Output

```json
{
  "best_sequence": "ATCGATCG...",
  "best_score": 0.234,
  "start_score": 0.05,
  "improvement": 0.184,
  "target_mean": 0.45,
  "weighted_background_mean": 0.22,
  "similarity_weights": {
    "neural_crest": 0.15,
    "epidermis": 0.85,
    "brain": 0.92
  }
}
```

## Understanding Similarity Power

| Power | Effect |
|-------|--------|
| 0.0 | Equal weights (same as standard ISM) |
| 1.0 | Linear weighting by dissimilarity |
| 2.0 | Quadratic (default) - moderate amplification |
| 3.0+ | Strong differentiation between similar/dissimilar |

## Integration with Workflow

Use after extracting promoters:

```
Promoter extraction → Similarity-weighted optimization → Validation
```

Or combine with multi-init for best results:

```
Multiple promoters → Multi-init with similarity weights → Rank candidates
```

## Related Skills

- `multi-init-optimize`: Run similarity-weighted optimization from multiple starts
- `get_similarity_weights`: Preview similarity weights before optimization
- `decima-optimize`: Standard ISM without similarity weighting

## Notes

- Requires precomputed similarity matrix (cosine similarity from atlas PCA)
- Similarity is computed from gene expression profiles
- Higher similarity_power is more aggressive about penalizing dissimilar cell types
