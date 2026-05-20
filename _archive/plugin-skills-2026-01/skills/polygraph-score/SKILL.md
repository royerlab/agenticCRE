---
name: polygraph-score
description: Score sequence naturalness by comparing to natural promoter embeddings
version: 1.0.0
category: validation
dependencies: []
---

# Polygraph Naturalness Scoring

Score how "natural" a designed DNA sequence is by comparing it to embeddings of real promoter/enhancer sequences. Synthetic sequences that are too different from natural sequences may have unpredictable behavior.

## When to Use

- **Quality control**: Check if designed sequence is realistic
- **Compare candidates**: Rank sequences by naturalness
- **Identify outliers**: Flag overly synthetic sequences

## Concept

The idea is that well-designed synthetic sequences should resemble natural regulatory elements in sequence space. Sequences that are very different might:
- Have unusual GC content
- Contain repetitive elements
- Lack natural regulatory grammar

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| sequences | array | Yes | - | List of DNA sequences to score |
| reference_set | string | No | "zebrafish_promoters" | Reference sequence set |
| embedding_model | string | No | "kmer" | Embedding model to use |

## Example Usage

```
User: How natural are my optimized sequences?

Agent should:
1. Call polygraph_score(sequences=[seq1, seq2, ...])
2. Report naturalness scores (0-1)
3. Flag any sequences with low scores
```

## Expected Output

```json
{
  "scores": [
    {
      "sequence_id": 0,
      "naturalness": 0.85,
      "synthetic_distance": 0.15,
      "nearest_natural": "myod1_promoter",
      "nearest_distance": 0.12
    }
  ],
  "mean_naturalness": 0.78,
  "n_natural": 8,
  "n_synthetic": 2,
  "distribution": {
    "min": 0.45,
    "max": 0.92,
    "median": 0.80
  }
}
```

## Interpreting Scores

| Naturalness | Interpretation |
|-------------|----------------|
| 0.8 - 1.0 | Very natural - similar to real promoters |
| 0.6 - 0.8 | Moderately natural - some differences |
| 0.4 - 0.6 | Somewhat synthetic - notable differences |
| 0.0 - 0.4 | Very synthetic - may be problematic |

## Integration with Workflow

```
Multi-init optimize → JASPAR scan → Polygraph score
         ↓                 ↓              ↓
   candidates          TF profile     naturalness
                                          ↓
                              Filter low-scoring sequences
```

## Related Skills

- `compare_naturalness`: Compare designed vs reference sequences
- `jaspar-scan`: Check TF binding sites
- `multi-init-optimize`: Generate candidate sequences

## Notes

- Uses k-mer frequency embeddings by default (fast, no dependencies)
- DNA-BERT embeddings available if transformers installed
- Naturalness doesn't guarantee function - just similarity to natural sequences
- Low naturalness might indicate optimization went too far
