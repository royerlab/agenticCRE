# Composite Scoring Framework: Implementation Plan

**Project**: AgenticCRE - Cell-Type-Specific Regulatory Element Design
**Date**: December 15, 2025
**Author**: Yang-Joon Kim (with Claude Code)
**Status**: PLANNING PHASE - Ready for Implementation

---

## Executive Summary

This document outlines the implementation plan for a flexible, biology-focused composite scoring framework for ranking candidate regulatory DNA sequences. The framework addresses three key priorities:

1. **Oracle-based metrics**: Cell-type specificity, expression level, signal-to-noise ratio
2. **Distance to natural sequences**: Embedding-based similarity to endogenous enhancers
3. **User-defined flexibility**: Configurable weights for different scoring components

**Note**: The complete detailed implementation plan was developed in the Claude Code conversation on December 15, 2025. This document provides a high-level overview and should be expanded with full implementation details from that conversation.

---

## Requirements Summary

Based on user requirements:

| Requirement | Decision | Rationale |
|-------------|----------|-----------|
| ISM scores | Generate later | Build ISM-independent metrics first |
| Validation | Wet-lab planned | Emphasize biological plausibility |
| Benchmarks | Infrastructure ready | Prepare for natural enhancer comparison |
| Optimization target | Flexible composite | User-configurable weights |
| Synthesis budget | Not a constraint | Focus on comprehensive scoring |

---

## Implementation Phases

### Phase 1: Oracle-Based Metrics Module (2-3 hours)
**File**: `scripts/evaluation/oracle_metrics.py` (NEW)

**Purpose**: Compute comprehensive oracle model-based metrics

**Metrics to implement**:
- Expression level (raw prediction for target)
- Fold enrichment (target / mean_offtarget)
- Specificity z-score
- Gini coefficient
- Rank (1-25 among celltypes)
- Signal-to-noise ratio
- Jensen-Shannon divergence

---

### Phase 2: Sequence Embedding & Distance Module (2-3 hours)
**File**: `scripts/evaluation/sequence_embedding.py` (NEW)

**Purpose**: Convert sequences to numerical embeddings for comparison

**Embedding methods**:
1. K-mer composition (256D for k=4)
2. Decima latent representations (128-512D)
3. Expression profile embeddings (25D)

**Distance metrics**:
- Cosine similarity
- Euclidean distance
- Jensen-Shannon divergence

---

### Phase 3: Benchmark Suite Infrastructure (1 hour)
**File**: `scripts/evaluation/benchmark_suite.py` (NEW)

**Purpose**: Compare designed sequences to natural enhancers

**Features**:
- Load natural enhancer benchmarks from CSV
- Compute embeddings for benchmarks
- Calculate distance statistics
- Generate comparison reports

---

### Phase 4: Composite Scoring Framework (2 hours)
**File**: Update `scripts/evaluation/evaluate_sequence.py`

**Purpose**: Flexible multi-component scoring

**Default weights**:
```python
DEFAULT_SCORE_WEIGHTS = {
    'oracle_expression_level': 0.15,
    'oracle_specificity_zscore': 0.25,
    'oracle_snr': 0.10,
    'distance_to_natural': 0.20,
    'motif_diversity': 0.10,
    'motif_significance': 0.10,
    'ism_weighted_motifs': 0.10,  # Zero until ISM available
}
```

---

### Phase 5: Updated Evaluation Pipeline (1 hour)
**File**: Update `scripts/evaluation/batch_evaluate_designs.py`

**Purpose**: Integrate all new components

**New outputs per sequence**:
```
evaluations/{celltype}_{approach}/
├── motifs.csv                 # Existing
├── evaluation_score.json      # Existing
├── oracle_metrics.json        # NEW
├── embeddings.npy             # NEW (optional)
├── composite_score.json       # NEW
└── evaluation_report.txt      # NEW
```

---

### Phase 6: TF Synergy (Optional, 2-3 hours)
**File**: `scripts/evaluation/tf_synergy.py` (NEW, optional)

**Purpose**: Known TF partnerships and biological validation

---

## Total Estimated Time

**Core development**: 8-10 hours
**With optional extensions**: 10-13 hours

---

## Example Usage

### Basic composite scoring
```bash
python scripts/evaluation/batch_evaluate_designs.py \
    --celltypes "myotome" \
    --score_weights config/scoring_weights.yaml
```

### With benchmarks
```bash
python scripts/evaluation/batch_evaluate_designs.py \
    --celltypes "myotome" \
    --benchmark_file benchmarks/myotome_enhancers.csv \
    --embedding_method expression
```

### Custom weights via JSON
```bash
python scripts/evaluation/batch_evaluate_designs.py \
    --celltypes "myotome" \
    --score_weights '{
        "oracle_specificity_zscore": 0.40,
        "distance_to_natural": 0.30,
        "oracle_expression_level": 0.30
    }'
```

---

## Success Criteria

✅ All 50 sequences can be evaluated with composite scores
✅ Scores are reproducible and interpretable
✅ Missing components (ISM, benchmarks) handled gracefully
✅ User can customize weights via CLI or config
✅ Output includes comprehensive reports and JSON
✅ Runtime is reasonable (<5 min per sequence on GPU)
✅ Infrastructure ready for natural enhancer comparison

---

## Related Documentation

- `SCORING_FRAMEWORK.md` - Strategic brainstorming and design rationale
- `WORKFLOW.md` - 3-phase pipeline overview (Phase 2 details)
- `docs/guides/SEQUENCE_EVALUATION_GUIDE.md` - User guide for evaluation pipeline
- `README.md` - Project overview and quick start

---

## Next Steps

1. Review and approve this implementation plan
2. Create feature branch: `feat/composite-scoring`
3. Implement phases 1-5 in order
4. Write unit and integration tests
5. Update all documentation
6. Merge to main after testing

---

**For detailed implementation specifications including full code examples, API designs, and comprehensive technical details, refer to the Claude Code conversation from December 15, 2025.**

**Last Updated**: December 15, 2025
