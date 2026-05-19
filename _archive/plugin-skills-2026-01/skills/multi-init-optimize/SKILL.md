---
name: multi-init-optimize
description: Run optimization from multiple starting sequences to find best candidates
version: 1.0.0
category: optimization
dependencies:
  - torch
  - grelu
---

# Multi-Initialization Optimization

Run ISM optimization from multiple starting sequences in parallel. This increases the chance of finding high-quality designs by exploring different regions of sequence space.

## When to Use

- **Promoter-based design**: Optimize from promoters of multiple DE genes
- **Exploration**: When uncertain which starting sequence is best
- **Robust design**: Want multiple candidate sequences ranked by quality

## Why Multiple Initializations?

ISM is greedy and can get stuck in local optima. Starting from multiple natural promoters:
- Explores different sequence contexts
- Each DE gene promoter has different TF binding sites
- Produces diverse candidate sequences for experimental validation

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| target_celltype | string | Yes | - | Target cell type |
| start_sequences | array | Yes | - | List of {gene, sequence} dicts |
| timepoint | string | No | "16hpf" | Developmental timepoint |
| max_iterations | integer | No | 100 | Iterations per sequence |
| use_similarity_weights | boolean | No | true | Use similarity-weighted loss |
| similarity_power | number | No | 2.0 | Similarity weighting power |
| parallel | boolean | No | true | Run in parallel |

## Example Usage

```
User: Optimize from the top 5 myotome DE gene promoters

Agent should:
1. Run de_analysis to get top 5 genes
2. Run extract_promoters to get sequences
3. Call multi_init_optimize(
     target_celltype="myotome",
     start_sequences=[
       {"gene": "myod1", "sequence": "ATCG..."},
       {"gene": "myog", "sequence": "ATCG..."},
       ...
     ],
     max_iterations=50
   )
4. Return ranked candidates
```

## Expected Output

```json
{
  "candidates": [
    {
      "gene": "myod1",
      "rank": 1,
      "start_score": 0.05,
      "final_score": 0.25,
      "improvement": 0.20,
      "optimized_sequence": "ATCG..."
    },
    {
      "gene": "myog",
      "rank": 2,
      "start_score": 0.08,
      "final_score": 0.22,
      "improvement": 0.14,
      "optimized_sequence": "ATCG..."
    }
  ],
  "best_candidate": {...},
  "summary": {
    "mean_improvement": 0.15,
    "best_score": 0.25
  }
}
```

## Typical Workflow

```
1. DE analysis → Top 10 genes
           ↓
2. Promoter extraction → 10 starting sequences
           ↓
3. Multi-init optimize → 10 candidates ranked by score
           ↓
4. Take top 3-5 for validation (JASPAR, TFmodisco, Polygraph)
           ↓
5. Final selection based on validation results
```

## Related Skills

- `de-analysis`: Get genes for promoter extraction
- `promoter-extract`: Get starting sequences
- `similarity-optimize`: Single-sequence optimization
- `jaspar-scan`: Validate candidate motifs

## Notes

- Parallel execution may fail on GPU - falls back to sequential
- Typical runtime: ~5-15 minutes for 10 sequences × 50 iterations
- Consider running on SLURM for longer optimizations
