---
name: sequence-validation
description: >
  Quality control for designed regulatory sequences. Validates GC content,
  homopolymer runs, off-target activity, and sequence composition to ensure
  designs are suitable for experimental testing.
license: MIT
category: analysis
tags: [qc, validation, off-target, quality]
compute_required: true
gpu_recommended: L40S
---

# Sequence Validation - Quality Control

Validate designed sequences for experimental readiness.

## Overview

The `sequence-validation` skill performs comprehensive quality control on designed regulatory sequences to ensure they are:

- Chemically synthesizable (GC content, homopolymers)
- Biologically plausible (sequence composition)
- Functionally specific (off-target activity)
- Ready for wet-lab testing

## Prerequisites

| Requirement | Description |
|-------------|-------------|
| Python | 3.10+ with agenticcre package installed |
| GPU | For off-target prediction (optional) |

## Quick Start

**Local Python:**
```python
from agenticcre.sdk.tools.decima_tools import decima_predict

def validate_sequence(sequence, target_celltype, timepoint="16hpf"):
    """Basic sequence validation."""

    # 1. Sequence composition checks
    gc_content = (sequence.count('G') + sequence.count('C')) / len(sequence)

    # 2. Homopolymer check
    max_homopolymer = max(
        len(max(sequence.split(base), key=len))
        for base in 'ATCG' if base in sequence
    )

    # 3. Activity prediction for off-target check
    pred_result = decima_predict(sequence, return_full=True)

    return {
        "gc_content": gc_content,
        "gc_optimal": 0.4 <= gc_content <= 0.6,
        "max_homopolymer": max_homopolymer,
        "homopolymer_ok": max_homopolymer <= 6,
        "mean_activity": pred_result['mean'],
        "max_activity": pred_result['max'],
        "activity_std": pred_result['std']
    }

# Example usage
result = validate_sequence("ATCGATCG...", "myotome")
print(f"GC content: {result['gc_content']:.2%}")
print(f"Validation passed: {result['gc_optimal'] and result['homopolymer_ok']}")
```

## Validation Checks

### 1. GC Content
| Range | Status | Notes |
|-------|--------|-------|
| 40-60% | Optimal | Ideal for synthesis and stability |
| 30-40% or 60-70% | Acceptable | May work but monitor |
| <30% or >70% | Warning | Synthesis may fail |

### 2. Homopolymer Runs
| Length | Status | Notes |
|--------|--------|-------|
| ≤4 | Optimal | No issues expected |
| 5-6 | Acceptable | Monitor synthesis quality |
| ≥7 | Warning | May cause synthesis errors |

### 3. Off-Target Activity
| Metric | Good | Acceptable | Poor |
|--------|------|------------|------|
| Specificity (target - background) | >0.2 | 0.1-0.2 | <0.1 |
| Activity std | >0.1 | 0.05-0.1 | <0.05 |

### 4. Restriction Sites
Check for common restriction enzyme sites that may interfere with cloning:
- EcoRI (GAATTC)
- BamHI (GGATCC)
- HindIII (AAGCTT)
- NotI (GCGGCCGC)

## Example Usage

### Comprehensive Validation
```python
def comprehensive_validation(sequence, target_celltype, timepoint="16hpf"):
    """Full validation suite for designed sequences."""

    from agenticcre.sdk.tools.decima_tools import decima_predict, decima_filter_tasks

    issues = []

    # GC content
    gc = (sequence.count('G') + sequence.count('C')) / len(sequence)
    if gc < 0.3 or gc > 0.7:
        issues.append(f"GC content {gc:.1%} outside optimal range")

    # Homopolymers
    for base in 'ATCG':
        runs = sequence.split(base)
        max_gap = max(len(r) for r in runs) if runs else 0
        if max_gap >= 7:
            issues.append(f"Long {base} homopolymer run (length {max_gap})")

    # Restriction sites
    restriction_sites = {
        'EcoRI': 'GAATTC',
        'BamHI': 'GGATCC',
        'HindIII': 'AAGCTT'
    }
    for name, site in restriction_sites.items():
        if site in sequence:
            issues.append(f"Contains {name} site at position {sequence.find(site)}")

    # Off-target activity
    pred = decima_predict(sequence, return_full=True)
    filter_result = decima_filter_tasks(target_celltype, timepoint)

    predictions = pred['predictions']
    target_preds = [predictions[i] for i in filter_result['target_indices']]
    background_preds = [predictions[i] for i in filter_result['background_indices']]

    target_mean = sum(target_preds) / len(target_preds)
    background_mean = sum(background_preds) / len(background_preds)
    specificity = target_mean - background_mean

    if specificity < 0.1:
        issues.append(f"Low specificity ({specificity:.3f})")

    return {
        "passed": len(issues) == 0,
        "issues": issues,
        "gc_content": gc,
        "specificity": specificity,
        "target_mean": target_mean,
        "background_mean": background_mean
    }
```

### Batch Validation
```python
def validate_batch(sequences, target_celltype, timepoint="16hpf"):
    """Validate multiple sequences."""

    results = []
    for i, seq in enumerate(sequences):
        result = comprehensive_validation(seq, target_celltype, timepoint)
        result['sequence_id'] = i
        results.append(result)

    passed = sum(1 for r in results if r['passed'])
    print(f"Validation: {passed}/{len(sequences)} passed")

    return results
```

## Validation Report Format

```json
{
  "sequence_id": "design_001",
  "passed": true,
  "score": 0.85,
  "checks": {
    "gc_content": {
      "value": 0.52,
      "status": "pass",
      "optimal_range": [0.4, 0.6]
    },
    "homopolymers": {
      "max_length": 4,
      "status": "pass",
      "threshold": 6
    },
    "restriction_sites": {
      "found": [],
      "status": "pass"
    },
    "specificity": {
      "value": 0.234,
      "status": "pass",
      "threshold": 0.1
    },
    "off_target_max": {
      "value": 0.15,
      "status": "pass",
      "threshold": 0.3
    }
  },
  "recommendations": []
}
```

## When to Use This Skill

**Use `sequence-validation` when:**
- After optimization, before wet-lab testing
- Screening multiple designed sequences
- Preparing sequences for synthesis
- Quality control for design campaigns

**Use with:**
- `decima-optimize` → `sequence-validation`
- `cre-pipeline` includes validation automatically

## Composite Quality Score

The overall quality score combines multiple metrics:

```
score = (
    0.3 * gc_score +           # GC in optimal range
    0.2 * homopolymer_score +  # No long runs
    0.3 * specificity_score +  # High target specificity
    0.1 * complexity_score +   # Sequence complexity
    0.1 * synthesis_score      # No problematic features
)
```

### Grade Interpretation
| Score | Grade | Recommendation |
|-------|-------|----------------|
| ≥0.8 | A | Ready for synthesis |
| 0.6-0.8 | B | Minor concerns, proceed with caution |
| 0.4-0.6 | C | Review issues before synthesis |
| <0.4 | D | Re-optimize or manual review needed |

## Technical Notes

- Validation is fast for composition checks (no GPU)
- Off-target check requires GPU for prediction
- Run validation on all designs before synthesis orders
- Save validation reports for lab records

## See Also

- `sequence-analysis` - Motif interpretation
- `decima-optimize` - Design sequences
- `cre-pipeline` - Full workflow with validation
