---
name: motif-validate
description: Validate TF motifs by cross-referencing with known cell-type markers
version: 1.0.0
category: tf-analysis
dependencies: []
---

# Motif Validation

Cross-reference discovered TF motifs with known cell-type markers from biological databases (ZFIN for zebrafish). This validates that your designed sequence contains biologically relevant regulatory elements.

## When to Use

- **Biological validation**: Confirm designed sequence has expected TFs
- **Quality check**: Verify optimization produced relevant motifs
- **Discovery**: Identify unexpected TF binding sites

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| motifs | array | Yes | - | List of motif dicts from jaspar_scan |
| target_celltype | string | Yes | - | Target cell type for validation |
| species | string | No | "zebrafish" | Species for marker database |

## Example Usage

```
User: Are the motifs in my optimized myotome sequence known muscle markers?

Agent should:
1. First run jaspar_scan on the sequence
2. Call validate_motifs(motifs=scan_result["motifs"], target_celltype="myotome")
3. Report which TFs are known markers vs unexpected
```

## Expected Output

```json
{
  "validated_motifs": [
    {
      "tf_name": "MyoD",
      "known_marker": true,
      "marker_for": ["myotome"],
      "evidence": "ZFIN expression patterns",
      "relevance_score": 0.95
    }
  ],
  "unexpected_motifs": [
    {
      "tf_name": "SP1",
      "known_marker": false,
      "relevance_score": 0.1
    }
  ],
  "missing_expected": ["myf5", "myf6"],
  "summary": "8 of 12 motifs are known myotome markers"
}
```

## Validation Categories

| Category | Meaning |
|----------|---------|
| validated_motifs | Known markers for target cell type |
| unexpected_motifs | TFs not known to be cell-type specific |
| missing_expected | Expected markers not found in sequence |

## Known Marker Database

Currently includes curated markers for zebrafish cell types:
- myotome: myod1, myog, myf5, myf6, mef2a/c/d
- neural_crest: sox10, foxd3, snai1/2, tfap2a
- notochord: ta, tbxta, noto, foxa2
- neural_tube: pax6, sox2, neurog1
- blood_progenitors: gata1a, tal1, runx1

## Integration with Workflow

```
JASPAR scan → Motif validation → Final report
     ↓              ↓               ↓
  TF list      known markers?   biological QC
```

## Related Skills

- `jaspar-scan`: Get motifs for validation
- `get_known_markers`: List expected TFs for a cell type
- `tfmodisco-discover`: Find novel motifs

## Notes

- Unexpected motifs aren't necessarily bad - may be novel regulatory elements
- Missing expected markers suggest sequence may need further optimization
- Cross-reference with literature for TFs not in database
