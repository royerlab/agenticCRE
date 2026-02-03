---
name: sequence-analysis
description: >
  Analyze designed sequences for transcription factor binding motifs using
  JASPAR database. Identify potential regulatory mechanisms and biological
  interpretation of designed CREs.
license: MIT
category: analysis
tags: [motif, tf-binding, jaspar, interpretation, ism]
compute_required: false
status: planned
---

# Sequence Analysis - Motif Scanning

Analyze designed sequences for TF binding motifs.

## Overview

The `sequence-analysis` skill analyzes designed regulatory sequences to identify:

- Transcription factor (TF) binding motifs from JASPAR
- Important positions via ISM (in silico mutagenesis)
- Biological interpretation of regulatory mechanisms

**Note:** This skill is planned for Phase 1b. Core functionality is available through the motif tools.

## Prerequisites

| Requirement | Description |
|-------------|-------------|
| Python | 3.10+ with agenticcre package installed |
| JASPAR Database | Motif position weight matrices |

## Planned Features

### Motif Scanning
```python
# Planned interface
from agenticcre.sdk.tools.motif_tools import motif_scan

result = motif_scan(
    sequence="ATCGATCG...",
    database="JASPAR_vertebrates",
    p_value_threshold=0.0001
)

# Returns matched motifs with positions and scores
for motif in result['matches']:
    print(f"{motif['tf_name']}: {motif['score']:.2f} at position {motif['start']}")
```

### ISM-Weighted Analysis
```python
# Identify important positions using ISM
result = motif_scan(
    sequence="ATCGATCG...",
    use_ism_weights=True,
    target_celltype="myotome"
)

# Returns motifs weighted by functional importance
```

### Biological Interpretation
```python
from agenticcre.sdk.tools.motif_tools import motif_interpret

result = motif_interpret(
    sequence="ATCGATCG...",
    target_celltype="myotome"
)

# Returns:
# - Key TF motifs found
# - Known regulators for target cell type
# - Potential regulatory mechanisms
```

## Current Status

This skill is **planned for Phase 1b** implementation. Current placeholder functions return:

```python
{
    "status": "not_configured",
    "message": "Motif analysis tools are planned for Phase 1b",
    "planned_features": [
        "JASPAR motif scanning",
        "ISM weight calculation",
        "ZFIN cross-reference",
        "FishEnrichR pathway analysis"
    ]
}
```

## Planned Workflow

1. **Motif Scanning**
   - Scan sequence against JASPAR vertebrate motifs
   - Apply p-value threshold for significance
   - Return ranked list of TF matches

2. **ISM Analysis**
   - Calculate position importance via mutagenesis
   - Weight motif scores by functional impact
   - Identify key regulatory positions

3. **Biological Interpretation**
   - Cross-reference with known cell-type markers
   - Query ZFIN for zebrafish TF information
   - Suggest regulatory mechanisms

## When to Use This Skill

**Use `sequence-analysis` when:**
- You want to understand WHY a designed sequence works
- Validating biological plausibility of designs
- Identifying key TF binding sites
- Preparing results for wet-lab validation

**Use after:**
- `decima-optimize` for designed sequences
- `decima-predict` to confirm activity

## Relationship to Other Skills

```
cre-design / decima-optimize
         |
         v
    sequence-analysis  <-- Explain WHY it works
         |
         v
    sequence-validation  <-- Confirm it's valid
```

## Technical Notes

### Planned Databases
- JASPAR 2024 vertebrate core collection
- ZFIN zebrafish gene database
- FishEnrichR pathway database

### Planned Output Format
```json
{
  "motifs": [
    {
      "tf_name": "MyoD",
      "tf_family": "bHLH",
      "score": 8.5,
      "p_value": 1e-5,
      "start": 45,
      "end": 52,
      "strand": "+",
      "sequence": "CAGCTGCC",
      "ism_weight": 0.85,
      "known_for_target": true
    }
  ],
  "interpretation": {
    "summary": "Sequence contains strong MyoD binding site",
    "key_tfs": ["MyoD", "Myogenin"],
    "biological_notes": "bHLH factors drive muscle differentiation"
  }
}
```

## See Also

- `sequence-validation` - Quality control for sequences
- `decima-optimize` - Design sequences to analyze
- `cre-pipeline` - Full workflow including analysis
