# Temporal Objective Function Implementation

**Branch**: `obj-functions`
**PR**: #12
**Date**: February 2026

## Overview

This document describes the implementation of temporal expression pattern optimization for CRE design. The feature enables designing synthetic promoters that achieve both **celltype specificity** AND **desired temporal dynamics**.

## Motivation

DanioDecima predicts expression across 304 tasks spanning 10 developmental timepoints (10hpf → 10dpf). Of these, **74 celltypes appear at multiple timepoints**, creating natural developmental trajectories. This enables optimizing not just *where* a sequence is expressed, but *when* and *how* expression changes over time.

### Use Cases

1. **Developmental timing**: Design promoters that turn on at specific developmental stages
2. **Increasing expression**: Ramp up expression as tissue matures
3. **Transient expression**: Pulse of expression at a specific timepoint
4. **Sustained expression**: Stable expression after onset

## Implementation

### Files Added/Modified

| File | Purpose |
|------|---------|
| `src/agenticcre/design/temporal_objective.py` | Core `TemporalSpecificityObjective` class |
| `src/agenticcre/design/__init__.py` | Module exports |
| `src/agenticcre/tools/zebrafish_decima_tools.py` | Integration into `optimize_sequence()` |
| `src/agenticcre/sdk/tools/decima_tools.py` | SDK wrapper with temporal parameters |

### Key Classes

```python
class TemporalPattern(Enum):
    INCREASING = "increasing"   # Expression increases over time
    DECREASING = "decreasing"   # Expression decreases over time
    PULSE = "pulse"             # Peak at specific timepoint
    SUSTAINED = "sustained"     # Stable after onset
    CUSTOM = "custom"           # User-defined weights

class TemporalSpecificityObjective:
    def __init__(
        self,
        target_celltype: str,
        timepoints: List[str],
        pattern: Union[str, TemporalPattern, PatternConfig],
        lambda_offtarget: float = 1.0,
        lambda_pattern: float = 0.3,
        lambda_smooth: float = 0.1,
        lambda_magnitude: float = 0.1,
        ...
    ):
```

### Mathematical Formulation

The objective function combines multiple terms:

```
score = mean(specificity_t) - λ_smooth * TV(trajectory)
        - λ_pattern * pattern_penalty + λ_mag * mean(trajectory)
```

Where:
- **specificity_t**: Celltype specificity at each timepoint (target - mean(off-targets))
- **TV(trajectory)**: Total variation penalty for trajectory smoothness
- **pattern_penalty**: Deviation from desired temporal pattern
- **mean(trajectory)**: Average expression magnitude (encourages strong expression)

### Pattern Penalties

| Pattern | Penalty Formula |
|---------|-----------------|
| INCREASING | Sum of negative differences between consecutive timepoints |
| DECREASING | Sum of positive differences between consecutive timepoints |
| PULSE | Mean squared distance from peak timepoint |
| SUSTAINED | Total variation after first timepoint |

## Usage

### Direct Class Usage

```python
from agenticcre.design import create_temporal_objective

obj = create_temporal_objective(
    target_celltype="myotome",
    timepoints=["16hpf", "19hpf", "24hpf"],
    pattern="increasing",
)

# Get score and diagnostics
score, diagnostics = obj(predictions, return_diagnostics=True)
```

### Via decima_optimize

```python
from agenticcre.sdk.tools.decima_tools import decima_optimize

# Standard optimization (unchanged)
result = decima_optimize(
    start_sequence=seq,
    target_celltype="myotome",
    timepoint="16hpf",
)

# Temporal optimization
result = decima_optimize(
    start_sequence=seq,
    target_celltype="myotome",
    temporal_pattern="increasing",
    timepoints=["16hpf", "19hpf", "24hpf"],
    lambda_pattern=0.3,
)
```

### New Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `temporal_pattern` | str | None | Pattern: "increasing", "decreasing", "pulse", "sustained" |
| `timepoints` | list | None | Timepoints to optimize (defaults to all available) |
| `lambda_pattern` | float | 0.3 | Weight for pattern fidelity |
| `lambda_smooth` | float | 0.1 | Weight for trajectory smoothness |
| `lambda_magnitude` | float | 0.1 | Weight for expression magnitude |
| `peak_timepoint` | str | None | Required for "pulse" pattern |

## Design Decisions

### 1. Opt-in by Default

Temporal optimization is **disabled by default** (`temporal_pattern=None`). This preserves existing single-timepoint behavior and avoids surprising users with changed optimization dynamics.

### 2. Joint vs Sequential Optimization

We chose **joint optimization** over a two-stage approach (optimize specificity first, then pattern). Joint optimization allows trade-offs between specificity and temporal pattern to be balanced by the λ weights.

### 3. Weight Defaults

The default weights (λ_pattern=0.3, λ_smooth=0.1, λ_mag=0.1) were chosen to:
- Prioritize celltype specificity (primary objective)
- Apply moderate pattern enforcement
- Avoid over-smoothing trajectories
- Encourage sufficient expression magnitude

### 4. Lazy Imports

The temporal objective module is imported lazily in `zebrafish_decima_tools.py` to avoid loading dependencies when not needed:

```python
if temporal_pattern is not None:
    from agenticcre.design import create_temporal_objective
```

## Testing

```bash
# Verify imports
cd /path/to/agenticCRE-obj-functions
PYTHONPATH="${PWD}/src:$PYTHONPATH" python3 -c "
from agenticcre.design import create_temporal_objective, TemporalPattern
print('Imports OK')
"

# Run unit tests
pytest tests/test_temporal_objective.py -v
```

## Future Enhancements

1. **Time-weighted optimization**: Weight timepoints differently (e.g., emphasize later timepoints)
2. **Multi-celltype temporal**: Different patterns for different celltypes
3. **Learned patterns**: Extract typical trajectories from training data
4. **Visualization**: Plot optimization trajectory over iterations

## References

- [TEMPORAL_OBJECTIVE_STRATEGIES.md](./TEMPORAL_OBJECTIVE_STRATEGIES.md) - Initial brainstorming
- [OBJECTIVE_FUNCTIONS.md](./OBJECTIVE_FUNCTIONS.md) - Core objective function reference
- [ISM_OPTIMIZATION_CAVEATS.md](./ISM_OPTIMIZATION_CAVEATS.md) - Diagnosis of simple objective issues
