---
name: tfmodisco-discover
description: De novo motif discovery from ISM importance scores using TFmodisco
version: 1.0.0
category: tf-analysis
dependencies:
  - modisco-lite
  - numpy
---

# TFmodisco Motif Discovery

Discover de novo TF binding motifs from ISM (In Silico Mutagenesis) importance scores. Unlike JASPAR scanning which matches known motifs, TFmodisco can discover novel regulatory patterns.

## When to Use

- **Novel discovery**: Find motifs not in standard databases
- **ISM interpretation**: Understand what patterns drive predictions
- **Compare designed vs natural**: See if synthetic sequences have novel patterns

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| sequences | array | Yes | - | List of DNA sequences analyzed |
| ism_scores | array | Yes | - | ISM importance scores (n_seqs, seq_len, 4) |
| top_n_patterns | int | No | 20 | Number of patterns to extract |
| min_seqlets | int | No | 10 | Minimum seqlets per pattern |

## Example Usage

```
User: What novel motifs are driving myotome specificity in my designed sequence?

Agent should:
1. First run ISM to get importance scores
2. Call tfmodisco_discover(sequences=[seq], ism_scores=scores)
3. Report discovered patterns and compare to known TFs
```

## Expected Output

```json
{
  "patterns": [
    {
      "pattern_id": "pattern_0",
      "consensus": "CAGCTG",
      "n_seqlets": 45,
      "information_content": 12.5,
      "best_match": {
        "tf_name": "MyoD",
        "database": "JASPAR",
        "similarity": 0.92
      }
    },
    {
      "pattern_id": "pattern_1",
      "consensus": "TGACCA",
      "n_seqlets": 32,
      "information_content": 10.2,
      "best_match": null,
      "note": "Potentially novel motif"
    }
  ],
  "n_patterns": 2,
  "n_seqlets_total": 77
}
```

## Workflow Integration

```
ISM optimization → TFmodisco discovery → Pattern interpretation
       ↓                  ↓                      ↓
  importance         de novo              known TF?
   scores            patterns            novel pattern?
```

## Interpreting Results

| Result Type | Interpretation |
|-------------|----------------|
| High similarity match | Known TF binding site |
| Low similarity match | Variant of known motif |
| No match | Potentially novel regulatory element |
| Many seqlets | Strong, recurring pattern |
| Few seqlets | Weak or context-specific pattern |

## Related Skills

- `jaspar-scan`: Known motif scanning (complementary approach)
- `motif-validate`: Cross-reference with cell-type markers
- `decima-optimize`: Generate ISM scores for input

## Technical Notes

- Requires ISM importance scores as input
- Uses modisco-lite for efficient pattern extraction
- Compares patterns to JASPAR for annotation
- Higher information content = more specific pattern
- Novel patterns may represent regulatory grammar not in databases
