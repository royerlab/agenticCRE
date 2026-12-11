"""
Temporal objective functions for CRE design.

This module provides objective functions that jointly optimize for:
1. Celltype specificity (high target, low off-target at each timepoint)
2. Temporal expression patterns (increasing, decreasing, pulse, sustained)

The key insight is that 74 celltypes in DanioDecima appear at multiple timepoints,
creating natural trajectories that can be optimized for specific temporal dynamics.

Example:
    >>> from agenticcre.design.temporal_objective import TemporalSpecificityObjective
    >>>
    >>> # Design myotome enhancer with increasing expression
    >>> objective = TemporalSpecificityObjective(
    ...     target_celltype="myotome",
    ...     timepoints=["16hpf", "19hpf", "24hpf", "5dpf", "10dpf"],
    ...     pattern="increasing",
    ... )
    >>>
    >>> score = objective(predictions)
    >>> diagnostics = objective.get_diagnostics(predictions)
"""

import json
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np


class TemporalPattern(Enum):
    """Supported temporal expression patterns."""

    INCREASING = "increasing"
    """Expression increases monotonically over timepoints."""

    DECREASING = "decreasing"
    """Expression decreases monotonically over timepoints."""

    PULSE = "pulse"
    """Expression peaks at a specific timepoint, then decreases."""

    SUSTAINED = "sustained"
    """Expression rises initially, then maintains high level."""

    CUSTOM = "custom"
    """User-provided template trajectory."""


@dataclass
class PatternConfig:
    """Configuration for temporal pattern constraints.

    Attributes:
        pattern_type: Type of temporal pattern (increasing, decreasing, pulse, sustained, custom)
        peak_timepoint: For PULSE pattern, the timepoint at which expression peaks
        onset_timepoint: For SUSTAINED pattern, when expression reaches maintenance level
        template: For CUSTOM pattern, user-provided target trajectory (normalized 0-1)
        tolerance: Allowed deviation from strict pattern (0 = strict, higher = more lenient)

    Example:
        >>> # Pulse peaking at 19hpf
        >>> config = PatternConfig(
        ...     pattern_type=TemporalPattern.PULSE,
        ...     peak_timepoint="19hpf",
        ... )
        >>>
        >>> # Sustained after 16hpf
        >>> config = PatternConfig(
        ...     pattern_type=TemporalPattern.SUSTAINED,
        ...     onset_timepoint="16hpf",
        ... )
    """
    pattern_type: TemporalPattern = TemporalPattern.INCREASING
    peak_timepoint: Optional[str] = None
    onset_timepoint: Optional[str] = None
    template: Optional[List[float]] = None
    tolerance: float = 0.0


def load_task_mappings(
    project_root: Optional[Path] = None,
) -> Tuple[Dict[int, Dict], Dict[str, List[int]]]:
    """
    Load task-to-celltype and celltype-to-task mappings.

    Returns:
        Tuple of (task_to_celltype, celltype_to_tasks_by_timepoint)
    """
    if project_root is None:
        package_root = Path(__file__).resolve().parents[1]
        bundled_root = package_root / "_resources"
        if (bundled_root / "data" / "task_to_celltype_mapping.json").is_file():
            project_root = bundled_root
        else:
            # Editable/source installations retain the canonical root data.
            project_root = package_root.parent.parent
    else:
        project_root = Path(project_root)

    # Load task-to-celltype mapping (an explicit project_root always wins).
    task_mapping_path = project_root / "data" / "task_to_celltype_mapping.json"
    if not task_mapping_path.exists():
        raise FileNotFoundError(
            f"Task mapping not found at {task_mapping_path}. "
            "Reinstall agenticcre so setup.py copies it into agenticcre/_resources, "
            "or run from a source checkout that keeps it under data/."
        )
    with open(task_mapping_path) as f:
        task_to_celltype = json.load(f)
    task_to_celltype = {int(k): v for k, v in task_to_celltype.items()}

    # Build celltype_timepoint -> task indices mapping
    celltype_timepoint_to_tasks: Dict[str, List[int]] = {}
    for task_idx, info in task_to_celltype.items():
        key = f"{info['celltype']}_{info['timepoint']}"
        if key not in celltype_timepoint_to_tasks:
            celltype_timepoint_to_tasks[key] = []
        celltype_timepoint_to_tasks[key].append(task_idx)

    return task_to_celltype, celltype_timepoint_to_tasks


def build_temporal_objective(
    target_celltype: str,
    timepoints: Optional[List[str]],
    temporal_pattern: str,
    *,
    peak_timepoint: Optional[str] = None,
    lambda_offtarget: float = 1.0,
    lambda_pattern: float = 0.3,
    lambda_smooth: float = 0.1,
    lambda_magnitude: float = 0.1,
    project_root: Optional[Path] = None,
) -> "TemporalSpecificityObjective":
    """Build the same validated temporal objective for SDK and optimizer scoring."""
    if timepoints is None or len(timepoints) < 2:
        raise ValueError(
            "timepoints must be provided with at least 2 timepoints when using "
            f"temporal_pattern. Got: {timepoints}"
        )
    config = PatternConfig(
        pattern_type=TemporalPattern(temporal_pattern.lower()),
        peak_timepoint=peak_timepoint,
    )
    return TemporalSpecificityObjective(
        target_celltype=target_celltype,
        timepoints=timepoints,
        pattern=config,
        lambda_offtarget=lambda_offtarget,
        lambda_pattern=lambda_pattern,
        lambda_smooth=lambda_smooth,
        lambda_magnitude=lambda_magnitude,
        project_root=project_root,
    )


class TemporalSpecificityObjective:
    """
    Objective function that jointly optimizes celltype specificity and temporal patterns.

    This objective enables designing CREs that are:
    1. Specific to a target celltype (high target, low off-target) at each timepoint
    2. Follow a desired temporal expression pattern (increasing, decreasing, pulse, sustained)

    Mathematical Formulation:
        score = mean(specificity_t) - λ_smooth * TV(trajectory) - λ_pattern * pattern_penalty + λ_mag * mean(trajectory)

        Where:
        - specificity_t = target_mean_t - λ_off * offtarget_mean_t
        - TV(trajectory) = Σ|e(t+1) - e(t)|² (total variation / smoothness)
        - pattern_penalty = pattern-specific violation penalty
        - trajectory = [target_mean_t for t in timepoints]

    Attributes:
        target_celltype: Name of the target celltype (e.g., "myotome")
        timepoints: List of timepoints to optimize over (e.g., ["16hpf", "19hpf", "24hpf"])
        pattern_config: Configuration for temporal pattern constraints
        lambda_offtarget: Weight for off-target penalty at each timepoint
        lambda_pattern: Weight for temporal pattern violation penalty
        lambda_smooth: Weight for smoothness regularization
        lambda_magnitude: Weight for expression magnitude bonus

    Example:
        >>> # Myotome enhancer with increasing expression
        >>> objective = TemporalSpecificityObjective(
        ...     target_celltype="myotome",
        ...     timepoints=["16hpf", "19hpf", "24hpf", "5dpf", "10dpf"],
        ...     pattern="increasing",
        ...     lambda_offtarget=1.5,
        ...     lambda_pattern=0.5,
        ... )
        >>>
        >>> score = objective(predictions)
        >>> print(f"Score: {score:.4f}")
        >>>
        >>> # Get detailed diagnostics
        >>> diag = objective.get_diagnostics(predictions)
        >>> print(f"Trajectory: {diag['trajectory']}")
        >>> print(f"Pattern penalty: {diag['pattern_penalty']:.4f}")
    """

    def __init__(
        self,
        target_celltype: str,
        timepoints: List[str],
        pattern: Union[str, TemporalPattern, PatternConfig] = "increasing",
        lambda_offtarget: float = 1.0,
        lambda_pattern: float = 0.3,
        lambda_smooth: float = 0.1,
        lambda_magnitude: float = 0.1,
        time_weighted: bool = False,  # Future: weight by time gaps
        project_root: Optional[Path] = None,
    ):
        """
        Initialize temporal specificity objective.

        Args:
            target_celltype: Name of target celltype (e.g., "myotome", "heart")
            timepoints: List of timepoints (e.g., ["16hpf", "19hpf", "24hpf"])
            pattern: Temporal pattern - can be:
                     - str: "increasing", "decreasing", "pulse", "sustained"
                     - TemporalPattern enum
                     - PatternConfig for detailed configuration
            lambda_offtarget: Weight for off-target penalty (default: 1.0)
            lambda_pattern: Weight for pattern violation penalty (default: 0.3)
            lambda_smooth: Weight for smoothness regularization (default: 0.1)
            lambda_magnitude: Weight for expression magnitude bonus (default: 0.1)
            time_weighted: If True, weight penalties by time gaps (future feature)
            project_root: Project root directory (auto-detected if None)
        """
        self.target_celltype = target_celltype
        self.timepoints = sorted(timepoints, key=self._timepoint_sort_key)
        self.lambda_offtarget = lambda_offtarget
        self.lambda_pattern = lambda_pattern
        self.lambda_smooth = lambda_smooth
        self.lambda_magnitude = lambda_magnitude
        self.time_weighted = time_weighted
        self.project_root = project_root

        # Parse pattern configuration
        self.pattern_config = self._parse_pattern(pattern)

        # Load task mappings
        self.task_to_celltype, self.celltype_timepoint_to_tasks = load_task_mappings(
            project_root
        )

        # Validate and build task indices
        self._validate_inputs()
        self._build_task_indices()

        # Compute time gaps if needed (for future time-weighted mode)
        if self.time_weighted:
            self._compute_time_gaps()

    def _parse_pattern(
        self, pattern: Union[str, TemporalPattern, PatternConfig]
    ) -> PatternConfig:
        """Parse pattern argument into PatternConfig."""
        if isinstance(pattern, PatternConfig):
            return pattern
        elif isinstance(pattern, TemporalPattern):
            return PatternConfig(pattern_type=pattern)
        elif isinstance(pattern, str):
            try:
                pattern_type = TemporalPattern(pattern.lower())
                return PatternConfig(pattern_type=pattern_type)
            except ValueError:
                valid = [p.value for p in TemporalPattern]
                raise ValueError(
                    f"Invalid pattern '{pattern}'. Valid patterns: {valid}"
                )
        else:
            raise TypeError(
                f"pattern must be str, TemporalPattern, or PatternConfig, "
                f"got {type(pattern)}"
            )

    @staticmethod
    def _timepoint_sort_key(tp: str) -> Tuple[int, int]:
        """Sort timepoints properly (hpf before dpf)."""
        tp_lower = tp.lower()
        if 'hpf' in tp_lower:
            return (0, int(tp_lower.replace('hpf', '')))
        elif 'dpf' in tp_lower:
            return (1, int(tp_lower.replace('dpf', '')))
        else:
            # Unknown format, sort lexicographically
            return (2, hash(tp))

    def _validate_inputs(self):
        """Validate that target celltype exists at specified timepoints."""
        missing_timepoints = []
        for tp in self.timepoints:
            key = f"{self.target_celltype}_{tp}"
            if key not in self.celltype_timepoint_to_tasks:
                missing_timepoints.append(tp)

        if missing_timepoints:
            # Find available timepoints for this celltype
            available = []
            for key in self.celltype_timepoint_to_tasks.keys():
                if key.startswith(f"{self.target_celltype}_"):
                    available.append(key.split("_")[-1])

            raise ValueError(
                f"Celltype '{self.target_celltype}' not found at timepoints: {missing_timepoints}. "
                f"Available timepoints for {self.target_celltype}: {sorted(available, key=self._timepoint_sort_key)}"
            )

        # Validate pattern config
        if self.pattern_config.pattern_type == TemporalPattern.PULSE:
            if self.pattern_config.peak_timepoint is None:
                raise ValueError(
                    "PULSE pattern requires peak_timepoint to be specified. "
                    "Use PatternConfig(pattern_type=TemporalPattern.PULSE, peak_timepoint='19hpf')"
                )
            if self.pattern_config.peak_timepoint not in self.timepoints:
                raise ValueError(
                    f"peak_timepoint '{self.pattern_config.peak_timepoint}' not in timepoints: {self.timepoints}"
                )

        if self.pattern_config.pattern_type == TemporalPattern.CUSTOM:
            if self.pattern_config.template is None:
                raise ValueError(
                    "CUSTOM pattern requires template to be specified."
                )
            if len(self.pattern_config.template) != len(self.timepoints):
                raise ValueError(
                    f"Template length ({len(self.pattern_config.template)}) must match "
                    f"number of timepoints ({len(self.timepoints)})"
                )

    def _build_task_indices(self):
        """Build target and off-target task indices for each timepoint."""
        self.target_tasks_by_timepoint: Dict[str, List[int]] = {}
        self.offtarget_tasks_by_timepoint: Dict[str, List[int]] = {}

        for tp in self.timepoints:
            # Target tasks
            key = f"{self.target_celltype}_{tp}"
            self.target_tasks_by_timepoint[tp] = self.celltype_timepoint_to_tasks.get(key, [])

            # Off-target tasks: all other tasks at this timepoint
            target_set = set(self.target_tasks_by_timepoint[tp])
            offtarget_tasks = []
            for task_idx, info in self.task_to_celltype.items():
                if info["timepoint"] == tp and task_idx not in target_set:
                    offtarget_tasks.append(task_idx)
            self.offtarget_tasks_by_timepoint[tp] = sorted(offtarget_tasks)

    def _compute_time_gaps(self):
        """Compute time gaps between consecutive timepoints (in hours)."""
        self.time_gaps = []

        def tp_to_hours(tp: str) -> float:
            tp_lower = tp.lower()
            if 'hpf' in tp_lower:
                return float(tp_lower.replace('hpf', ''))
            elif 'dpf' in tp_lower:
                return float(tp_lower.replace('dpf', '')) * 24
            else:
                return 0.0

        for i in range(len(self.timepoints) - 1):
            gap = tp_to_hours(self.timepoints[i + 1]) - tp_to_hours(self.timepoints[i])
            self.time_gaps.append(max(gap, 1.0))  # Minimum 1 hour to avoid division by zero

    def _get_trajectory(self, predictions: np.ndarray) -> np.ndarray:
        """Extract target expression trajectory across timepoints."""
        trajectory = []
        for tp in self.timepoints:
            target_tasks = self.target_tasks_by_timepoint[tp]
            if target_tasks:
                trajectory.append(float(predictions[target_tasks].mean()))
            else:
                trajectory.append(0.0)
        return np.array(trajectory)

    def _compute_specificities(self, predictions: np.ndarray) -> List[float]:
        """Compute specificity at each timepoint."""
        specificities = []
        for tp in self.timepoints:
            target_tasks = self.target_tasks_by_timepoint[tp]
            offtarget_tasks = self.offtarget_tasks_by_timepoint[tp]

            target_mean = predictions[target_tasks].mean() if target_tasks else 0.0
            offtarget_mean = predictions[offtarget_tasks].mean() if offtarget_tasks else 0.0

            specificity = float(target_mean - self.lambda_offtarget * offtarget_mean)
            specificities.append(specificity)

        return specificities

    def _compute_smoothness(self, trajectory: np.ndarray) -> float:
        """Compute smoothness penalty (total variation)."""
        if len(trajectory) < 2:
            return 0.0

        diffs = np.diff(trajectory)

        if self.time_weighted and hasattr(self, 'time_gaps'):
            # Normalize by time gaps (larger gaps → smaller penalty for same change)
            weighted_diffs = diffs / np.array(self.time_gaps)
            return float(np.sum(weighted_diffs ** 2))
        else:
            return float(np.sum(diffs ** 2))

    def _compute_pattern_penalty(self, trajectory: np.ndarray) -> float:
        """Compute pattern violation penalty."""
        if len(trajectory) < 2:
            return 0.0

        pattern_type = self.pattern_config.pattern_type
        diffs = np.diff(trajectory)

        if pattern_type == TemporalPattern.INCREASING:
            # Penalize any decrease: violation when e(t+1) < e(t)
            violations = np.maximum(0, -diffs)
            return float(np.sum(violations ** 2))

        elif pattern_type == TemporalPattern.DECREASING:
            # Penalize any increase: violation when e(t+1) > e(t)
            violations = np.maximum(0, diffs)
            return float(np.sum(violations ** 2))

        elif pattern_type == TemporalPattern.PULSE:
            # Expression should increase to peak, then decrease
            peak_tp = self.pattern_config.peak_timepoint
            peak_idx = self.timepoints.index(peak_tp)

            penalty = 0.0

            # Before peak: should be increasing
            for i in range(peak_idx):
                if diffs[i] < 0:  # Decrease before peak
                    penalty += diffs[i] ** 2

            # After peak: should be decreasing
            for i in range(peak_idx, len(diffs)):
                if diffs[i] > 0:  # Increase after peak
                    penalty += diffs[i] ** 2

            return float(penalty)

        elif pattern_type == TemporalPattern.SUSTAINED:
            # Expression rises initially, then maintains (no decrease)
            # Find onset point (first timepoint where expression > 50% of max)
            if self.pattern_config.onset_timepoint:
                onset_idx = self.timepoints.index(self.pattern_config.onset_timepoint)
            else:
                # Auto-detect: first point > 50% of trajectory max
                threshold = 0.5 * trajectory.max()
                onset_indices = np.where(trajectory > threshold)[0]
                onset_idx = onset_indices[0] if len(onset_indices) > 0 else len(trajectory) // 2

            # After onset: penalize decreases
            penalty = 0.0
            for i in range(onset_idx, len(diffs)):
                if diffs[i] < 0:
                    penalty += diffs[i] ** 2

            return float(penalty)

        elif pattern_type == TemporalPattern.CUSTOM:
            # Match custom template
            template = np.array(self.pattern_config.template)

            # Normalize both to [0, 1] for comparison
            traj_min, traj_max = trajectory.min(), trajectory.max()
            if traj_max > traj_min:
                traj_norm = (trajectory - traj_min) / (traj_max - traj_min)
            else:
                traj_norm = np.zeros_like(trajectory)

            temp_min, temp_max = template.min(), template.max()
            if temp_max > temp_min:
                temp_norm = (template - temp_min) / (temp_max - temp_min)
            else:
                temp_norm = np.zeros_like(template)

            # MSE between normalized trajectories
            return float(np.mean((traj_norm - temp_norm) ** 2))

        return 0.0

    def evaluate(self, predictions: np.ndarray) -> float:
        """
        Compute the temporal specificity objective score.

        Args:
            predictions: Model predictions, shape (n_tasks,) or (n_tasks, n_bins)

        Returns:
            Objective score (higher is better)
        """
        # Handle 2D predictions (average across bins)
        if predictions.ndim == 2:
            predictions = predictions.mean(axis=1)

        # Get trajectory and specificities
        trajectory = self._get_trajectory(predictions)
        specificities = self._compute_specificities(predictions)

        # Compute components
        specificity_score = np.mean(specificities)
        smoothness_penalty = self._compute_smoothness(trajectory)
        pattern_penalty = self._compute_pattern_penalty(trajectory)
        magnitude_bonus = trajectory.mean()

        # Combined score
        total = (
            specificity_score
            - self.lambda_smooth * smoothness_penalty
            - self.lambda_pattern * pattern_penalty
            + self.lambda_magnitude * magnitude_bonus
        )

        return float(total)

    def __call__(self, predictions: np.ndarray) -> float:
        """Allow objective to be called directly."""
        return self.evaluate(predictions)

    def get_diagnostics(self, predictions: np.ndarray) -> Dict[str, Any]:
        """
        Get detailed breakdown of objective components.

        Args:
            predictions: Model predictions

        Returns:
            Dict with trajectory, specificities, penalties, and component scores
        """
        if predictions.ndim == 2:
            predictions = predictions.mean(axis=1)

        trajectory = self._get_trajectory(predictions)
        specificities = self._compute_specificities(predictions)

        # Per-timepoint target and offtarget means
        target_means = []
        offtarget_means = []
        for tp in self.timepoints:
            target_tasks = self.target_tasks_by_timepoint[tp]
            offtarget_tasks = self.offtarget_tasks_by_timepoint[tp]
            target_means.append(float(predictions[target_tasks].mean()) if target_tasks else 0.0)
            offtarget_means.append(float(predictions[offtarget_tasks].mean()) if offtarget_tasks else 0.0)

        return {
            # Trajectory info
            "timepoints": self.timepoints,
            "trajectory": trajectory.tolist(),
            "target_means": target_means,
            "offtarget_means": offtarget_means,

            # Specificity info
            "specificities": specificities,
            "mean_specificity": float(np.mean(specificities)),

            # Pattern info
            "pattern_type": self.pattern_config.pattern_type.value,
            "peak_timepoint": self.pattern_config.peak_timepoint,
            "pattern_penalty": self._compute_pattern_penalty(trajectory),

            # Smoothness info
            "smoothness_penalty": self._compute_smoothness(trajectory),

            # Magnitude info
            "mean_expression": float(trajectory.mean()),
            "max_expression": float(trajectory.max()),
            "min_expression": float(trajectory.min()),

            # Total score
            "total_score": self.evaluate(predictions),

            # Weights used
            "weights": {
                "lambda_offtarget": self.lambda_offtarget,
                "lambda_pattern": self.lambda_pattern,
                "lambda_smooth": self.lambda_smooth,
                "lambda_magnitude": self.lambda_magnitude,
            },
        }

    def summary(self) -> str:
        """Print summary of objective configuration."""
        lines = []
        lines.append("\n" + "=" * 70)
        lines.append("TEMPORAL SPECIFICITY OBJECTIVE")
        lines.append("=" * 70)
        lines.append("")

        lines.append(f"Target celltype: {self.target_celltype}")
        lines.append(f"Timepoints: {' → '.join(self.timepoints)}")
        lines.append(f"Pattern: {self.pattern_config.pattern_type.value}")

        if self.pattern_config.peak_timepoint:
            lines.append(f"  Peak timepoint: {self.pattern_config.peak_timepoint}")
        if self.pattern_config.onset_timepoint:
            lines.append(f"  Onset timepoint: {self.pattern_config.onset_timepoint}")

        lines.append("")
        lines.append("Weights:")
        lines.append(f"  λ_offtarget: {self.lambda_offtarget}")
        lines.append(f"  λ_pattern:   {self.lambda_pattern}")
        lines.append(f"  λ_smooth:    {self.lambda_smooth}")
        lines.append(f"  λ_magnitude: {self.lambda_magnitude}")

        lines.append("")
        lines.append("Task counts per timepoint:")
        for tp in self.timepoints:
            n_target = len(self.target_tasks_by_timepoint[tp])
            n_offtarget = len(self.offtarget_tasks_by_timepoint[tp])
            lines.append(f"  {tp}: {n_target} target, {n_offtarget} off-target")

        lines.append("")
        lines.append("=" * 70)

        summary_str = "\n".join(lines)
        print(summary_str)
        return summary_str

    def __repr__(self) -> str:
        return (
            f"TemporalSpecificityObjective("
            f"target='{self.target_celltype}', "
            f"timepoints={self.timepoints}, "
            f"pattern='{self.pattern_config.pattern_type.value}')"
        )


# Convenience function
def create_temporal_objective(
    target_celltype: str,
    timepoints: List[str],
    pattern: str = "increasing",
    peak_timepoint: Optional[str] = None,
    onset_timepoint: Optional[str] = None,
    lambda_offtarget: float = 1.0,
    lambda_pattern: float = 0.3,
    lambda_smooth: float = 0.1,
    lambda_magnitude: float = 0.1,
    project_root: Optional[Path] = None,
) -> TemporalSpecificityObjective:
    """
    Convenience function to create temporal specificity objective.

    Args:
        target_celltype: Name of target celltype
        timepoints: List of timepoints
        pattern: "increasing", "decreasing", "pulse", "sustained", or "custom"
        peak_timepoint: For pulse pattern, when expression peaks
        onset_timepoint: For sustained pattern, when maintenance begins
        lambda_offtarget: Off-target penalty weight
        lambda_pattern: Pattern violation penalty weight
        lambda_smooth: Smoothness penalty weight
        lambda_magnitude: Expression magnitude bonus weight
        project_root: Project root directory

    Returns:
        TemporalSpecificityObjective instance

    Example:
        >>> # Increasing myotome expression
        >>> obj = create_temporal_objective(
        ...     target_celltype="myotome",
        ...     timepoints=["16hpf", "19hpf", "24hpf"],
        ...     pattern="increasing",
        ... )
        >>>
        >>> # Pulse peaking at 19hpf
        >>> obj = create_temporal_objective(
        ...     target_celltype="heart",
        ...     timepoints=["16hpf", "19hpf", "24hpf"],
        ...     pattern="pulse",
        ...     peak_timepoint="19hpf",
        ... )
    """
    # Build pattern config
    pattern_type = TemporalPattern(pattern.lower())
    pattern_config = PatternConfig(
        pattern_type=pattern_type,
        peak_timepoint=peak_timepoint,
        onset_timepoint=onset_timepoint,
    )

    return TemporalSpecificityObjective(
        target_celltype=target_celltype,
        timepoints=timepoints,
        pattern=pattern_config,
        lambda_offtarget=lambda_offtarget,
        lambda_pattern=lambda_pattern,
        lambda_smooth=lambda_smooth,
        lambda_magnitude=lambda_magnitude,
        project_root=project_root,
    )


# Example usage
if __name__ == "__main__":
    print("Temporal Specificity Objective Examples")
    print("=" * 70)
    print()

    try:
        # Example 1: Increasing myotome expression
        print("Example 1: Myotome with INCREASING expression")
        print("-" * 70)

        obj1 = TemporalSpecificityObjective(
            target_celltype="myotome",
            timepoints=["16hpf", "19hpf", "24hpf", "5dpf", "10dpf"],
            pattern="increasing",
            lambda_offtarget=1.5,
            lambda_pattern=0.5,
        )

        print(f"Created: {obj1}")
        obj1.summary()

        # Simulate predictions
        np.random.seed(42)
        predictions = np.random.rand(304) * 0.3

        # Boost target tasks with increasing pattern
        for i, tp in enumerate(obj1.timepoints):
            for task_idx in obj1.target_tasks_by_timepoint[tp]:
                predictions[task_idx] = 0.3 + 0.1 * i  # Increasing

        score1 = obj1(predictions)
        diag1 = obj1.get_diagnostics(predictions)

        print(f"\nScore: {score1:.4f}")
        print(f"Trajectory: {[f'{x:.3f}' for x in diag1['trajectory']]}")
        print(f"Pattern penalty: {diag1['pattern_penalty']:.4f}")
        print()

        # Example 2: Pulse pattern
        print("\nExample 2: Heart with PULSE pattern peaking at 19hpf")
        print("-" * 70)

        obj2 = create_temporal_objective(
            target_celltype="heart",
            timepoints=["16hpf", "19hpf"],
            pattern="pulse",
            peak_timepoint="19hpf",
        )

        print(f"Created: {obj2}")
        obj2.summary()

        # Simulate pulse pattern
        for task_idx in obj2.target_tasks_by_timepoint["16hpf"]:
            predictions[task_idx] = 0.4
        for task_idx in obj2.target_tasks_by_timepoint["19hpf"]:
            predictions[task_idx] = 0.8

        score2 = obj2(predictions)
        diag2 = obj2.get_diagnostics(predictions)

        print(f"\nScore: {score2:.4f}")
        print(f"Trajectory: {[f'{x:.3f}' for x in diag2['trajectory']]}")
        print()

        # Example 3: Sustained pattern
        print("\nExample 3: Diencephalon with SUSTAINED expression")
        print("-" * 70)

        obj3 = create_temporal_objective(
            target_celltype="diencephalon",
            timepoints=["19hpf", "24hpf", "2dpf", "3dpf"],
            pattern="sustained",
        )

        print(f"Created: {obj3}")
        obj3.summary()

        print("\nAll examples completed successfully!")

    except FileNotFoundError as e:
        print(f"Error: {e}")
        print("\nPlease ensure the required data files exist:")
        print("  - data/task_to_celltype_mapping.json")
