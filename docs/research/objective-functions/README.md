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
| [OBJECTIVE_FUNCTION_REFERENCE.md](OBJECTIVE_FUNCTION_REFERENCE.md) | Canonical reference for the implemented objective functions |
| [MATHEMATICAL_RATIONALE.md](MATHEMATICAL_RATIONALE.md) | Derivations and rationale behind the objective formulations |
| [MULTI_TISSUE_LOSS_PLAN.md](MULTI_TISSUE_LOSS_PLAN.md) | MultiTissueLoss design plan |
| [TEMPORAL_OBJECTIVE_IMPLEMENTATION.md](TEMPORAL_OBJECTIVE_IMPLEMENTATION.md) | Temporal objective implementation notes |
| [OBJECTIVE_FUNCTIONS.md](../../archive/OBJECTIVE_FUNCTIONS.md) *(archived)* | Core objective functions (SimpleLoss, SimilarityWeightedLoss, MultiTissueLoss) |
| [TEMPORAL_OBJECTIVE_STRATEGIES.md](../../archive/TEMPORAL_OBJECTIVE_STRATEGIES.md) *(archived)* | Strategies for encoding temporal dynamics (smoothness, patterns, Soft-DTW) |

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

- [MULTI_TISSUE_LOSS_PLAN.md](MULTI_TISSUE_LOSS_PLAN.md) - MultiTissueLoss design plan
- [../MHB-benchmark.md](../MHB-benchmark.md) - 8-way objective function comparison
