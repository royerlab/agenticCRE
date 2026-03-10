# Temporal Dynamics in CRE Objective Functions

**Date**: February 2026
**Status**: Design exploration
**Authors**: Yang-Joon Kim, Claude

## Overview

This document explores strategies for incorporating temporal dynamics into objective functions for CRE (cis-regulatory element) design using Decima predictions. The goal is to optimize sequences that exhibit not just cell-type specificity at a single timepoint, but also desired temporal expression patterns across development.

## Background

### Current Setup

DanioDecima predicts expression for **304 tasks** across **10 developmental timepoints**:

| Timepoint | Tasks | Stage |
|-----------|-------|-------|
| 10hpf | 12 | End of gastrulation |
| 12hpf | 23 | Early somitogenesis |
| 14hpf | 25 | ~10 somites |
| 16hpf | 25 | ~15 somites |
| 19hpf | 27 | ~20 somites |
| 24hpf | 32 | 1 day |
| 2dpf | 41 | 2 days |
| 3dpf | 36 | 3 days |
| 5dpf | 38 | 5 days |
| 10dpf | 45 | 10 days |

**Key observation**: 74 cell types appear at multiple timepoints, creating natural temporal trajectories. For example:
- `myotome`: 16hpf → 19hpf → 24hpf → 5dpf → 10dpf
- `heart`: 16hpf → 19hpf
- `diencephalon`: 19hpf → 24hpf → 2dpf → 3dpf

### Current Objective Function

```python
# Simple specificity (what Decima paper uses)
score = mean(target_expression) - mean(offtarget_expression)

# Per timepoint in our tools
score = target_mean_at_t - background_mean_at_t
```

**Problem**: This optimizes independently per timepoint with no temporal coherence.

## Design Goals

1. **Temporal Smoothness**: Avoid abrupt changes in expression across development
2. **Temporal Patterns**: Enable specification of desired dynamics (increasing, decreasing, pulse)
3. **Co-optimization**: Balance celltype specificity with temporal pattern fidelity
4. **Biological Plausibility**: Match known enhancer behavior patterns

---

## Strategy 1: Temporal Smoothness Regularization

### Concept

Add a regularization term that penalizes abrupt changes in expression across consecutive timepoints.

### Mathematical Formulation

```
L_total = L_specificity + λ_smooth * L_smoothness

L_smoothness = Σ_t ||e(t+1) - e(t)||²  # Total Variation (TV) penalty
```

Where:
- `e(t)` = expression at timepoint t for target celltype
- `λ_smooth` = regularization strength (hyperparameter)

### Variants

**1. L2 Smoothness (Tikhonov)**
```python
def smoothness_l2(expressions: List[float]) -> float:
    """Penalize squared differences between consecutive timepoints."""
    diffs = np.diff(expressions)
    return np.sum(diffs ** 2)
```

**2. L1 Smoothness (Total Variation)**
```python
def smoothness_tv(expressions: List[float]) -> float:
    """Penalize absolute differences - allows sharp transitions but penalizes many."""
    diffs = np.diff(expressions)
    return np.sum(np.abs(diffs))
```

**3. Weighted Smoothness**
```python
def smoothness_weighted(expressions: List[float], weights: List[float]) -> float:
    """Weight smoothness by timepoint importance or time gaps."""
    diffs = np.diff(expressions)
    return np.sum(weights * diffs ** 2)
```

### Implementation Sketch

```python
class TemporalSmoothnessLoss:
    def __init__(
        self,
        target_celltype: str,
        timepoints: List[str],
        lambda_smooth: float = 0.1,
        smoothness_type: str = "l2",  # "l2", "tv", "weighted"
    ):
        self.celltype_timepoint_tasks = self._build_task_mapping(target_celltype, timepoints)
        self.lambda_smooth = lambda_smooth
        self.smoothness_type = smoothness_type

    def evaluate(self, predictions: np.ndarray) -> float:
        # Get expression trajectory
        trajectory = [predictions[tasks].mean() for tasks in self.celltype_timepoint_tasks]

        # Base specificity score (per timepoint, then averaged)
        specificity_scores = [...]
        base_score = np.mean(specificity_scores)

        # Smoothness penalty
        if self.smoothness_type == "l2":
            penalty = np.sum(np.diff(trajectory) ** 2)
        elif self.smoothness_type == "tv":
            penalty = np.sum(np.abs(np.diff(trajectory)))

        return base_score - self.lambda_smooth * penalty
```

### Pros/Cons

| Pros | Cons |
|------|------|
| Simple to implement | Doesn't specify *what* pattern is desired |
| Differentiable | May penalize biologically relevant sharp transitions |
| Works with existing optimization | Requires tuning λ_smooth |

### References

- [Total Variation Denoising](https://en.wikipedia.org/wiki/Total_variation_denoising)
- [Temporal smoothness regularization in soft sensors](https://www.sciencedirect.com/science/article/abs/pii/S0959152415000335)

---

## Strategy 2: Temporal Pattern Constraints

### Concept

Explicitly encode desired temporal dynamics (increasing, decreasing, pulse, etc.) as soft or hard constraints.

### Pattern Types

```
1. MONOTONIC_INCREASING:  e(t) < e(t+1) for all t
2. MONOTONIC_DECREASING:  e(t) > e(t+1) for all t
3. EARLY_PEAK:            e(0) > e(t) for t > 0
4. LATE_PEAK:             e(T) > e(t) for t < T
5. PULSE:                 e(0) < e(t_peak) > e(T)
6. TRANSIENT:             e(t_on:t_off) > threshold, else low
7. SUSTAINED:             e(t_on:T) > threshold
```

### Mathematical Formulation

**Soft constraint approach** (differentiable):

```python
def monotonic_increasing_penalty(expressions: List[float]) -> float:
    """Penalize violations of monotonic increase."""
    violations = 0.0
    for i in range(len(expressions) - 1):
        diff = expressions[i+1] - expressions[i]
        if diff < 0:  # Violation
            violations += diff ** 2  # Quadratic penalty
    return violations

def pulse_pattern_loss(
    expressions: List[float],
    peak_timepoint: int,
    rise_rate: float = 1.0,
    fall_rate: float = 1.0
) -> float:
    """Match a pulse pattern peaking at specified timepoint."""
    target_pattern = []
    for t in range(len(expressions)):
        if t < peak_timepoint:
            target_pattern.append(rise_rate * t / peak_timepoint)
        else:
            target_pattern.append(1.0 - fall_rate * (t - peak_timepoint) / (len(expressions) - peak_timepoint))

    # Normalize target to match expression scale
    target_scaled = np.array(target_pattern) * max(expressions)
    return np.sum((np.array(expressions) - target_scaled) ** 2)
```

**Hard constraint approach** (for GA/discrete optimization):

```python
def check_monotonic_constraint(expressions: List[float], direction: str = "increasing") -> bool:
    """Return True if constraint satisfied."""
    diffs = np.diff(expressions)
    if direction == "increasing":
        return np.all(diffs >= 0)
    elif direction == "decreasing":
        return np.all(diffs <= 0)
```

### Implementation: Constrained Monotonic Network

Recent work on [Constrained Monotonic Neural Networks](https://openreview.net/forum?id=uKYvlNgahrz) provides architectures that guarantee monotonicity. While we're optimizing sequences (not training networks), the soft constraint approach is analogous.

### Pros/Cons

| Pros | Cons |
|------|------|
| Explicit control over dynamics | Requires biological knowledge of desired pattern |
| Can match known enhancer behaviors | More complex to specify |
| Interpretable | May over-constrain solutions |

---

## Strategy 3: Soft-DTW Shape Matching

### Concept

Use [Soft Dynamic Time Warping (Soft-DTW)](https://arxiv.org/abs/1703.01541) to match predicted temporal profiles to a reference shape. Soft-DTW is differentiable and can be used as a loss function.

### Why DTW?

Standard MSE loss requires exact alignment between predicted and target timepoints. DTW allows:
- Flexibility in timing (phase shifts)
- Focus on overall shape rather than exact values
- Robustness to missing timepoints

### Mathematical Formulation

```
L_shape = SoftDTW(predicted_trajectory, target_trajectory, γ)
```

Where `γ` controls smoothness (larger γ → smoother, more differentiable).

### Target Trajectories

```python
# Pre-defined temporal templates
TEMPORAL_TEMPLATES = {
    "early_transient": [0.0, 0.8, 1.0, 0.6, 0.3, 0.1, 0.05, 0.02, 0.01, 0.0],
    "late_onset": [0.0, 0.0, 0.1, 0.2, 0.4, 0.6, 0.8, 0.9, 1.0, 1.0],
    "sustained": [0.0, 0.5, 0.8, 0.9, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
    "biphasic": [0.0, 0.8, 1.0, 0.4, 0.2, 0.3, 0.6, 0.9, 1.0, 0.8],
    "pulse_16hpf": [0.0, 0.2, 0.5, 1.0, 0.5, 0.2, 0.1, 0.05, 0.02, 0.01],
}
```

### Implementation Sketch

```python
from sdtw import SoftDTW  # or tslearn

class SoftDTWTemporalLoss:
    def __init__(
        self,
        target_celltype: str,
        target_template: Union[str, List[float]],
        gamma: float = 1.0,
        lambda_shape: float = 0.5,
    ):
        if isinstance(target_template, str):
            self.target_trajectory = TEMPORAL_TEMPLATES[target_template]
        else:
            self.target_trajectory = target_template
        self.gamma = gamma
        self.lambda_shape = lambda_shape
        self.sdtw = SoftDTW(gamma=gamma)

    def evaluate(self, predictions: np.ndarray) -> float:
        # Extract predicted trajectory
        pred_trajectory = self._get_trajectory(predictions)

        # Normalize to [0, 1]
        pred_norm = (pred_trajectory - pred_trajectory.min()) / (pred_trajectory.max() - pred_trajectory.min() + 1e-8)
        target_norm = np.array(self.target_trajectory)

        # Soft-DTW distance (lower = better match)
        shape_distance = self.sdtw(pred_norm.reshape(-1, 1), target_norm.reshape(-1, 1))

        # Base specificity score
        specificity = self._compute_specificity(predictions)

        # Combined: maximize specificity, minimize shape distance
        return specificity - self.lambda_shape * shape_distance
```

### Pros/Cons

| Pros | Cons |
|------|------|
| Flexible shape matching | More computationally expensive |
| Handles phase shifts | Requires template specification |
| Well-studied in time series | May need custom backward pass |
| Differentiable (soft version) | Less interpretable than explicit constraints |

### References

- [Soft-DTW: a Differentiable Loss Function for Time-Series](https://arxiv.org/abs/1703.01541)
- [DILATE: Shape and Time distortion loss](https://arxiv.org/pdf/2104.04610)

---

## Strategy 4: Multi-Objective Pareto Optimization

### Concept

Treat celltype specificity and temporal pattern fidelity as separate objectives, finding the Pareto-optimal frontier of solutions.

### Why Pareto?

- Avoids arbitrary weighting of objectives (λ)
- Provides a set of solutions showing tradeoffs
- User can select preferred tradeoff post-hoc
- Well-suited for exploration of design space

### Objectives

```python
objectives = [
    "specificity",           # max(target) - max(background)
    "temporal_smoothness",   # min(total_variation)
    "pattern_fidelity",      # min(distance_to_template)
    "absolute_expression",   # max(target_expression)
]
```

### Implementation: NSGA-II

```python
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.core.problem import Problem

class TemporalCREProblem(Problem):
    def __init__(self, model, target_celltype, target_template):
        super().__init__(
            n_var=SEQUENCE_LENGTH,  # Or number of mutable positions
            n_obj=3,  # Specificity, smoothness, pattern
            n_constr=0,
            xl=0,  # Lower bound (A=0, C=1, G=2, T=3)
            xu=3,  # Upper bound
        )
        self.model = model
        self.target_celltype = target_celltype
        self.target_template = target_template

    def _evaluate(self, X, out, *args, **kwargs):
        # X is population of sequences
        f1 = []  # Specificity (minimize negative)
        f2 = []  # Smoothness (minimize TV)
        f3 = []  # Pattern distance (minimize)

        for seq in X:
            preds = self.model.predict(seq)
            trajectory = self._get_trajectory(preds)

            f1.append(-self._specificity(preds))  # Negative for minimization
            f2.append(self._total_variation(trajectory))
            f3.append(self._pattern_distance(trajectory))

        out["F"] = np.column_stack([f1, f2, f3])
```

### Visualization

```
        ↑ Pattern Fidelity
        |    ●
        |   ● ●
        |  ●   ●    Pareto Front
        | ●     ●
        |●       ●
        +----------→ Specificity
```

### Pros/Cons

| Pros | Cons |
|------|------|
| No arbitrary weighting | More complex to run |
| Explores tradeoff space | Returns many solutions (need selection) |
| Theoretically principled | Slower than single-objective |
| User flexibility | May need population-based optimization |

### References

- [Pareto evolution of gene networks](https://pubmed.ncbi.nlm.nih.gov/22874123/)
- [Multi-objective optimization in gene regulatory networks](https://arxiv.org/abs/1607.00886)
- [Pareto-optimal sampling for protein sequence design](https://pmc.ncbi.nlm.nih.gov/articles/PMC11952807/)

---

## Strategy 5: Trajectory-Aware Composite Loss

### Concept

Combine all strategies into a single configurable loss function with explicit trajectory semantics.

### Mathematical Formulation

```
L_total = α * L_specificity + β * L_smoothness + γ * L_pattern + δ * L_magnitude

Where:
- L_specificity = mean(target) - λ_off * mean(offtarget)  # Per timepoint, averaged
- L_smoothness = TV(trajectory) or L2(diff(trajectory))
- L_pattern = DTW(trajectory, template) or monotonicity_penalty
- L_magnitude = -mean(target)  # Ensure sufficient expression level
```

### Implementation

```python
@dataclass
class TemporalPattern:
    """Specification of desired temporal dynamics."""
    pattern_type: str  # "increasing", "decreasing", "pulse", "sustained", "custom"
    peak_timepoint: Optional[str] = None  # For pulse patterns
    template: Optional[List[float]] = None  # For custom patterns


class TemporalObjective:
    """
    Unified temporal objective function for CRE optimization.

    Combines:
    1. Celltype specificity (per timepoint)
    2. Temporal smoothness regularization
    3. Temporal pattern constraints
    4. Expression magnitude

    Example:
        >>> objective = TemporalObjective(
        ...     target_celltype="myotome",
        ...     timepoints=["16hpf", "19hpf", "24hpf"],
        ...     pattern=TemporalPattern(pattern_type="increasing"),
        ...     lambda_offtarget=1.5,
        ...     lambda_smooth=0.1,
        ...     lambda_pattern=0.3,
        ... )
        >>> score = objective(predictions)
    """

    def __init__(
        self,
        target_celltype: str,
        timepoints: List[str],
        pattern: Optional[TemporalPattern] = None,
        lambda_offtarget: float = 1.0,
        lambda_smooth: float = 0.1,
        lambda_pattern: float = 0.0,
        lambda_magnitude: float = 0.1,
        smoothness_type: str = "l2",
    ):
        self.target_celltype = target_celltype
        self.timepoints = sorted(timepoints, key=self._timepoint_sort_key)
        self.pattern = pattern
        self.lambda_offtarget = lambda_offtarget
        self.lambda_smooth = lambda_smooth
        self.lambda_pattern = lambda_pattern
        self.lambda_magnitude = lambda_magnitude
        self.smoothness_type = smoothness_type

        # Build task mappings
        self._build_task_indices()

    def _timepoint_sort_key(self, tp: str) -> Tuple[int, int]:
        """Sort timepoints properly (hpf before dpf)."""
        if 'hpf' in tp:
            return (0, int(tp.replace('hpf', '')))
        else:
            return (1, int(tp.replace('dpf', '')))

    def _get_trajectory(self, predictions: np.ndarray) -> np.ndarray:
        """Extract expression trajectory across timepoints."""
        trajectory = []
        for tp in self.timepoints:
            task_indices = self.target_tasks_by_timepoint[tp]
            if task_indices:
                trajectory.append(predictions[task_indices].mean())
            else:
                trajectory.append(0.0)
        return np.array(trajectory)

    def _compute_specificity_per_timepoint(self, predictions: np.ndarray) -> List[float]:
        """Compute specificity at each timepoint."""
        specificities = []
        for tp in self.timepoints:
            target_tasks = self.target_tasks_by_timepoint[tp]
            offtarget_tasks = self.offtarget_tasks_by_timepoint[tp]

            if target_tasks:
                target_mean = predictions[target_tasks].mean()
            else:
                target_mean = 0.0

            if offtarget_tasks:
                offtarget_mean = predictions[offtarget_tasks].mean()
            else:
                offtarget_mean = 0.0

            specificities.append(target_mean - self.lambda_offtarget * offtarget_mean)

        return specificities

    def _compute_smoothness(self, trajectory: np.ndarray) -> float:
        """Compute temporal smoothness penalty."""
        if len(trajectory) < 2:
            return 0.0

        diffs = np.diff(trajectory)

        if self.smoothness_type == "l2":
            return np.sum(diffs ** 2)
        elif self.smoothness_type == "tv":
            return np.sum(np.abs(diffs))
        else:
            return np.sum(diffs ** 2)

    def _compute_pattern_loss(self, trajectory: np.ndarray) -> float:
        """Compute pattern matching loss."""
        if self.pattern is None:
            return 0.0

        if self.pattern.pattern_type == "increasing":
            # Penalize decreases
            diffs = np.diff(trajectory)
            violations = np.sum(np.maximum(0, -diffs) ** 2)
            return violations

        elif self.pattern.pattern_type == "decreasing":
            # Penalize increases
            diffs = np.diff(trajectory)
            violations = np.sum(np.maximum(0, diffs) ** 2)
            return violations

        elif self.pattern.pattern_type == "pulse":
            # Match pulse pattern
            peak_idx = self.timepoints.index(self.pattern.peak_timepoint)
            template = self._generate_pulse_template(len(trajectory), peak_idx)
            # Normalize and compute MSE
            traj_norm = trajectory / (trajectory.max() + 1e-8)
            return np.sum((traj_norm - template) ** 2)

        elif self.pattern.pattern_type == "sustained":
            # Penalize decreases after initial rise
            # Find first timepoint with >50% of max
            threshold_idx = np.argmax(trajectory > 0.5 * trajectory.max())
            if threshold_idx < len(trajectory) - 1:
                maintenance_phase = trajectory[threshold_idx:]
                diffs = np.diff(maintenance_phase)
                violations = np.sum(np.maximum(0, -diffs) ** 2)
                return violations
            return 0.0

        elif self.pattern.pattern_type == "custom" and self.pattern.template is not None:
            template = np.array(self.pattern.template)
            # Normalize both to [0, 1]
            traj_norm = (trajectory - trajectory.min()) / (trajectory.max() - trajectory.min() + 1e-8)
            temp_norm = (template - template.min()) / (template.max() - template.min() + 1e-8)
            return np.sum((traj_norm - temp_norm) ** 2)

        return 0.0

    def _generate_pulse_template(self, length: int, peak_idx: int) -> np.ndarray:
        """Generate a pulse template peaking at specified index."""
        template = np.zeros(length)
        for i in range(length):
            if i <= peak_idx:
                template[i] = i / peak_idx
            else:
                template[i] = 1.0 - (i - peak_idx) / (length - peak_idx)
        return template

    def evaluate(self, predictions: np.ndarray) -> float:
        """Compute total objective score."""
        # Get trajectory
        trajectory = self._get_trajectory(predictions)

        # 1. Specificity (averaged across timepoints)
        specificities = self._compute_specificity_per_timepoint(predictions)
        specificity_score = np.mean(specificities)

        # 2. Smoothness penalty
        smoothness_penalty = self._compute_smoothness(trajectory)

        # 3. Pattern loss
        pattern_loss = self._compute_pattern_loss(trajectory)

        # 4. Magnitude bonus (ensure sufficient expression)
        magnitude_bonus = trajectory.mean()

        # Combine
        total_score = (
            specificity_score
            - self.lambda_smooth * smoothness_penalty
            - self.lambda_pattern * pattern_loss
            + self.lambda_magnitude * magnitude_bonus
        )

        return float(total_score)

    def __call__(self, predictions: np.ndarray) -> float:
        return self.evaluate(predictions)

    def get_diagnostics(self, predictions: np.ndarray) -> Dict[str, Any]:
        """Return detailed breakdown of all components."""
        trajectory = self._get_trajectory(predictions)
        specificities = self._compute_specificity_per_timepoint(predictions)

        return {
            "trajectory": trajectory.tolist(),
            "specificities_per_timepoint": dict(zip(self.timepoints, specificities)),
            "mean_specificity": np.mean(specificities),
            "smoothness_penalty": self._compute_smoothness(trajectory),
            "pattern_loss": self._compute_pattern_loss(trajectory),
            "mean_expression": trajectory.mean(),
            "total_score": self.evaluate(predictions),
        }
```

---

## Recommended Implementation Roadmap

### Phase 1: Temporal Smoothness (Low-hanging fruit)

1. Add `lambda_smooth` parameter to `MultiTissueLoss`
2. Implement L2 and TV smoothness options
3. Test on myotome trajectory (16hpf → 24hpf)
4. Validate smoothness reduces "jumpy" predictions

### Phase 2: Pattern Constraints

1. Implement `TemporalPattern` dataclass
2. Add monotonic increasing/decreasing constraints
3. Add pulse pattern support
4. Test on known enhancer patterns (e.g., early vs late somite enhancers)

### Phase 3: Soft-DTW Integration

1. Add `tslearn` or custom soft-DTW implementation
2. Create template library for zebrafish development
3. Test shape matching accuracy
4. Compare with explicit constraints

### Phase 4: Multi-Objective Exploration

1. Implement Pareto optimization with `pymoo`
2. Run on muscle enhancer test case
3. Visualize tradeoff frontiers
4. Develop selection heuristics

---

## Open Questions

1. **Temporal resolution**: Should we interpolate between timepoints for smoother gradients?

2. **Celltype trajectory alignment**: When a celltype changes name across development (e.g., "segmental plate" → "somite" → "muscle"), how do we handle trajectory continuity?

3. **Multi-celltype temporal patterns**: What if we want different temporal dynamics for different cell types (e.g., early muscle, late neural)?

4. **Gradient flow**: For ISM-based optimization, how does the temporal penalty affect gradient direction?

5. **Biological validation**: Which temporal patterns are actually achievable with CRE modifications?

---

## References

### Temporal Dynamics in Gene Expression
- [Zebrahub Developmental Atlas](https://zebrahub.sf.czbiohub.org/) - 10 developmental stages
- [Temporal constraints on enhancer usage](https://www.nature.com/articles/s41467-025-66055-6) - Nature Comms 2025

### Loss Functions and Regularization
- [Soft-DTW: a Differentiable Loss Function](https://arxiv.org/abs/1703.01541)
- [DILATE: Shape and Time distortion loss](https://arxiv.org/pdf/2104.04610)
- [Total Variation Regularization](https://en.wikipedia.org/wiki/Total_variation_denoising)
- [Constrained Monotonic Neural Networks](https://openreview.net/forum?id=uKYvlNgahrz)

### Multi-Objective Optimization
- [Pareto evolution of gene networks](https://pubmed.ncbi.nlm.nih.gov/22874123/)
- [Multi-objective optimization tutorial](https://pmc.ncbi.nlm.nih.gov/articles/PMC6105305/)
- [Pareto-optimal sampling for protein design](https://pmc.ncbi.nlm.nih.gov/articles/PMC11952807/)

### Gene Regulatory Networks
- [Deriving GRN from optimization principles](https://www.pnas.org/doi/10.1073/pnas.2402925121) - PNAS 2024
- [Optimal control for morphogen patterning](https://www.sciencedirect.com/science/article/pii/S2405471223002922)

### Enhancer Design
- [DREAM framework for enhancer design](https://academic.oup.com/nar/article/52/21/13447/7825962) - NAR 2024
- [Decima: sequence determinants of gene expression](https://www.biorxiv.org/content/10.1101/2024.10.09.617507v2)
