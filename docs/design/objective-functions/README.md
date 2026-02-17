# Objective Functions for CRE Design

This directory contains documentation for objective functions used in sequence optimization.

> **Why "objective function" not "loss function"?**
> - **Loss function**: Used to train neural networks (minimizing loss w.r.t. model parameters)
> - **Objective function**: Used to optimize sequences (maximizing score w.r.t. DNA sequence)
>
> We are doing the latter, so "objective function" is the correct terminology.

## Documents

| Document | Description |
|----------|-------------|
| [OBJECTIVE_FUNCTIONS.md](OBJECTIVE_FUNCTIONS.md) | Core objective functions (SimpleLoss, SimilarityWeightedLoss, MultiTissueLoss) |
| [TEMPORAL_OBJECTIVE_STRATEGIES.md](TEMPORAL_OBJECTIVE_STRATEGIES.md) | Strategies for encoding temporal dynamics (smoothness, patterns, Soft-DTW) |
| [ISM_OPTIMIZATION_CAVEATS.md](ISM_OPTIMIZATION_CAVEATS.md) | Diagnosis of issues with simple `target - background` objectives |

## Quick Reference

### Current Objectives (Implemented)

```python
# SimpleLoss - Basic difference
score = target_mean - λ * offtarget_mean

# MultiTissueLoss - Weighted tissues
score = weighted_target_mean - λ * weighted_offtarget_mean

# SimilarityWeightedLoss - Dissimilarity-based penalties
score = target_mean - λ * Σ(dissimilarity^p * offtarget)
```

### Temporal Objectives (In Development)

```python
# With smoothness regularization
score = specificity - λ_smooth * TV(trajectory)

# With pattern constraint (e.g., monotonic increasing)
score = specificity - λ_pattern * monotonicity_violation

# With Soft-DTW shape matching
score = specificity - λ_shape * SoftDTW(trajectory, template)
```

## Implementation Files

| Objective | File |
|-----------|------|
| SimpleLoss | `src/agenticcre/design/simple_loss.py` |
| ZebrafishSpecificityLoss | `src/agenticcre/design/zebrafish_loss.py` |
| SimilarityWeightedLoss | `src/agenticcre/design/similarity_weighted_loss.py` |
| MultiTissueLoss | `src/agenticcre/design/multi_tissue_loss.py` |
| TemporalObjective | `src/agenticcre/design/temporal_objective.py` (planned) |

## See Also

- [ISM_caveats.md](../../ISM_caveats.md) - Original diagnosis document
- [MULTI_TISSUE_LOSS_PLAN.md](../../MULTI_TISSUE_LOSS_PLAN.md) - MultiTissueLoss design plan
