# Multi-Tissue Loss Function Implementation Plan

## Summary
Implement `MultiTissueLoss` class that enables targeting multiple tissue groups with configurable weights for CRE design.

## File to Create
`/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-loss-functions/src/agenticcre/design/multi_tissue_loss.py`

## Core Features

### 1. Multi-Tissue Targeting with Weights
```python
loss = MultiTissueLoss(
    target_tissues={
        "skeletal_muscle": 1.0,  # Primary
        "cardiac": 0.5,          # Secondary
    },
)
```

### 2. Three Off-Target Modes
- **"all_other"** (default): All non-target tissues penalized equally
- **"explicit"**: Only specified off-target tissues penalized
- **"similarity_weighted"**: Penalty based on celltype dissimilarity

### 3. Timepoint Filtering
```python
loss = MultiTissueLoss(
    target_tissues={"skeletal_muscle": 1.0},
    timepoint_filter="16hpf",  # or ["14hpf", "16hpf", "19hpf"]
)
```

### 4. Per-Tissue Specificity Reporting
```python
specificities = loss.compute_tissue_specificities(predictions)
# {"skeletal_muscle": 0.45, "cardiac": 0.32}
```

## Class Signature

```python
class MultiTissueLoss:
    def __init__(
        self,
        target_tissues: Dict[str, float],
        target_celltypes: Optional[Dict[str, float]] = None,
        offtarget_tissues: Optional[Dict[str, float]] = None,
        offtarget_mode: str = "all_other",
        timepoint_filter: Optional[Union[str, List[str]]] = None,
        lambda_offtarget: float = 1.0,
        similarity_power: float = 1.0,
        project_root: Optional[Path] = None,
    ): ...

    def evaluate(self, predictions: np.ndarray) -> float: ...
    def __call__(self, predictions: np.ndarray) -> float: ...
    def compute_tissue_specificities(self, predictions: np.ndarray) -> Dict[str, float]: ...
    def summary(self, top_k: int = 10) -> str: ...
```

## Mathematical Formulation

```
score = weighted_target_mean - λ * weighted_offtarget_mean

weighted_target_mean = Σ(w_tissue[i] * tissue_mean[i]) / Σ(w_tissue[i])

tissue_mean[i] = mean(predictions[tasks_in_tissue_i])
```

## Data Files Used
| File | Purpose |
|------|---------|
| `data/celltype_tissue_groups_refined.json` | 14 tissue groups → celltypes |
| `data/task_to_celltype_mapping.json` | 304 tasks → celltype/timepoint |
| `data/celltype_to_task_mapping.json` | Reverse lookup |
| `data/similarities/celltype_similarity_cosine.csv` | For similarity_weighted mode |

## Implementation Steps

1. **Data loading function**: `load_tissue_data()` - loads tissue groups and task mappings
2. **Validation**: Check tissue names, no target/offtarget overlap, valid timepoints
3. **Task index computation**: Build tissue→tasks and celltype→tasks mappings with timepoint filtering
4. **Evaluation logic**: Weighted target mean minus weighted off-target penalty
5. **Reporting**: `summary()` and `compute_tissue_specificities()` methods
6. **Update `__init__.py`**: Export new class and function

## Files to Modify
1. **Create**: `src/agenticcre/design/multi_tissue_loss.py` (~300 lines)
2. **Edit**: `src/agenticcre/design/__init__.py` (add exports)

## Use Cases

### UC1: Target all muscle-related tissues
```python
loss = MultiTissueLoss(
    target_tissues={"skeletal_muscle": 1.0, "cardiac": 0.5},
    timepoint_filter="16hpf",
)
```

### UC2: Target muscle, heavily penalize neural
```python
loss = MultiTissueLoss(
    target_tissues={"skeletal_muscle": 1.0},
    offtarget_tissues={"neural": 2.0, "blood_hematopoietic": 1.5},
    offtarget_mode="explicit",
)
```

### UC3: Multi-tissue with similarity weighting
```python
loss = MultiTissueLoss(
    target_tissues={"skeletal_muscle": 1.0, "notochord": 0.3},
    offtarget_mode="similarity_weighted",
    similarity_power=2.0,
)
```

## Verification

```bash
# Run from loss-functions worktree
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-loss-functions

# Test the module loads
python -c "from agenticcre.design.multi_tissue_loss import MultiTissueLoss; print('OK')"

# Run the example in __main__
python -m agenticcre.design.multi_tissue_loss

# Run tests (after implementing)
python -m pytest tests/test_multi_tissue_loss.py -v
```
