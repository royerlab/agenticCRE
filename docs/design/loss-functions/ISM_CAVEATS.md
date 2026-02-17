# ISM Optimization Caveats and Loss Function Analysis

## Problem Statement

During muscle enhancer optimization (myotome @ 16hpf), we observed that **both target AND background activity increased together**, resulting in low absolute specificity despite 4.1x improvement from baseline.

| Metric | Initial | Final | Change |
|--------|---------|-------|--------|
| Specificity | 0.010 | 0.040 | 4.1x |
| Target (myotome) | 0.063 | 0.210 | 3.3x |
| Background | 0.053 | 0.170 | 3.1x |

## Root Cause Analysis

### Current Loss Function (Simple)

The current `optimize_sequence()` in `src/agenticcre/tools/zebrafish_decima_tools.py` uses:

```python
specificity = target_mean - background_mean
```

This simple difference allows both values to increase as long as target increases slightly more than background. The optimizer finds mutations that make the sequence a **generally stronger enhancer** rather than a **cell-type-specific enhancer**.

### Available but Unused: MultiTissueLoss

We have a sophisticated loss function in `src/agenticcre/design/multi_tissue_loss.py` that is **NOT currently wired into the optimization**:

```python
from agenticcre.design.multi_tissue_loss import MultiTissueLoss

loss = MultiTissueLoss(
    target_tissues={"skeletal_muscle": 1.0},
    offtarget_mode="similarity_weighted",  # or "all_other", "explicit"
    lambda_offtarget=2.0,  # Stronger background suppression
    timepoint_filter="16hpf",
)

# Score formula: weighted_target_mean - lambda * weighted_offtarget_mean
score = loss(predictions)
```

## Feature Comparison

| Feature | MultiTissueLoss | Current optimize_sequence |
|---------|-----------------|---------------------------|
| Weighted targets | ✅ `target_tissues={"skeletal_muscle": 1.0, "cardiac": 0.5}` | ❌ Equal weights |
| Off-target penalty control | ✅ `lambda_offtarget` (tunable, default 1.0) | ❌ Fixed at 1.0 |
| Similarity-weighted penalties | ✅ `offtarget_mode="similarity_weighted"` | ❌ Not available |
| Explicit off-target suppression | ✅ `offtarget_tissues={"neural": 2.0}` | ❌ Not available |
| Timepoint filtering | ✅ `timepoint_filter="16hpf"` | ✅ Available |
| Per-tissue specificity reporting | ✅ `compute_tissue_specificities()` | ❌ Not available |

## Recommendations

### Short-term: Parameter Tuning

Even with the simple loss, increasing `lambda_offtarget` equivalent would help:
```python
# Instead of: specificity = target_mean - background_mean
# Use: specificity = target_mean - lambda_offtarget * background_mean
# where lambda_offtarget > 1.0 (e.g., 1.5 or 2.0)
```

### Medium-term: Integrate MultiTissueLoss

Wire `MultiTissueLoss` into `decima_optimize` tool with configurable parameters:

```python
def decima_optimize(
    target_celltype: str,
    timepoint: str,
    max_iterations: int = 100,
    # New parameters
    lambda_offtarget: float = 1.0,
    offtarget_mode: str = "all_other",  # or "similarity_weighted", "explicit"
    offtarget_tissues: Optional[Dict[str, float]] = None,
    ...
):
    # Use MultiTissueLoss instead of simple difference
    loss = MultiTissueLoss(
        target_celltypes={target_celltype: 1.0},
        offtarget_mode=offtarget_mode,
        offtarget_tissues=offtarget_tissues,
        lambda_offtarget=lambda_offtarget,
        timepoint_filter=timepoint,
    )

    # In optimization loop:
    score = loss(predictions)  # Instead of target_mean - background_mean
```

### Long-term: Similarity-Weighted Penalties

For maximum specificity, use similarity-weighted mode which penalizes similar cell types more:

```python
loss = MultiTissueLoss(
    target_tissues={"skeletal_muscle": 1.0},
    offtarget_mode="similarity_weighted",
    similarity_power=2.0,  # Square the dissimilarity for stronger effect
    lambda_offtarget=1.5,
    timepoint_filter="16hpf",
)
```

This uses the celltype similarity matrix (`data/similarities/celltype_similarity_cosine.csv`) to:
- Penalize expression in **similar** cell types (e.g., cardiac when targeting muscle) **more**
- Penalize expression in **dissimilar** cell types (e.g., neural) **less**

## Visualization Evidence

The ISM optimization trajectory (`results/muscle-enhancer-test/ism_combined_summary.png`) clearly shows:

1. **Panel A (Specificity)**: Steady improvement from 0.01 to 0.04
2. **Panel B (Target Activity)**: Increased from 0.06 to 0.21 (3.3x)
3. **Panel C (Background Activity)**: Also increased from 0.05 to 0.17 (3.1x)
4. **Panel D (Gap Visualization)**: The gray "specificity gap" between target and background widened, but both lines rose together

## Files to Modify

1. `src/agenticcre/tools/zebrafish_decima_tools.py` - Core optimization loop
2. `src/agenticcre/sdk/tools/decima_tools.py` - SDK wrapper, add parameters
3. `src/agenticcre/sdk/tools/similarity_optimize_tools.py` - Already uses similarity, verify consistency
4. `src/agenticcre/sdk/tools/multi_init_tools.py` - Multi-initialization wrapper

## Related Files

- `src/agenticcre/design/multi_tissue_loss.py` - MultiTissueLoss implementation
- `src/agenticcre/design/similarity_weighted_loss.py` - Alternative similarity-based loss
- `data/celltype_tissue_groups_refined.json` - Tissue group definitions
- `data/similarities/celltype_similarity_cosine.csv` - Celltype similarity matrix

## Test Case

The muscle enhancer test at `scripts/muscle-enhancer-test/` serves as a benchmark:
- Target: myotome @ 16hpf
- Expected: High specificity (target >> background)
- Observed: Low specificity (both increased together)
- Results: `results/muscle-enhancer-test/`

Re-run with `MultiTissueLoss` integration to validate improvement.
