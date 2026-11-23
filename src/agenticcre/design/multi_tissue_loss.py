"""
Multi-tissue loss functions for regulatory sequence design.

This module provides loss functions that target multiple tissue groups with configurable
weights. It enables designing CREs that are active in multiple related tissues while
suppressing activity in unrelated tissues.

Key Features:
- Target multiple tissue groups with individual weights (e.g., skeletal_muscle: 1.0, cardiac: 0.5)
- Three off-target modes: "all_other", "explicit", "similarity_weighted"
- Timepoint filtering for developmental stage-specific designs
- Per-tissue specificity reporting for evaluation

Mathematical Formulation:
    score = weighted_target_mean - lambda * weighted_offtarget_mean

    weighted_target_mean = sum(w_tissue[i] * tissue_mean[i]) / sum(w_tissue[i])
    tissue_mean[i] = mean(predictions[tasks_in_tissue_i])

Usage:
    >>> from agenticcre.design.multi_tissue_loss import MultiTissueLoss
    >>>
    >>> # Target muscle tissues at 16hpf
    >>> loss = MultiTissueLoss(
    ...     target_tissues={"skeletal_muscle": 1.0, "cardiac": 0.5},
    ...     timepoint_filter="16hpf",
    ... )
    >>>
    >>> # Use with Decima predictions
    >>> predictions = model.predict(sequence)
    >>> score = loss(predictions)  # Higher is better
    >>>
    >>> # Get per-tissue specificities
    >>> specificities = loss.compute_tissue_specificities(predictions)
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple, Union

import numpy as np
import pandas as pd

from agenticcre.data import paths
from agenticcre.design.similarity_weighted_loss import SIMILARITY_MATRIX_HINT


def load_tissue_data(
    project_root: Optional[Path] = None,
) -> Tuple[Dict, Dict[int, Dict], Dict[str, List[int]]]:
    """
    Load tissue group definitions, task mappings, and celltype-to-task mappings.

    Args:
        project_root: Root directory of project (default: auto-detect)

    Returns:
        Tuple of (tissue_groups, task_to_celltype, celltype_to_tasks)
        - tissue_groups: Dict of tissue group definitions from celltype_tissue_groups_refined.json
        - task_to_celltype: Dict mapping task index to celltype info
        - celltype_to_tasks: Dict mapping celltype name to list of task indices

    Example:
        >>> tissue_groups, task_to_celltype, celltype_to_tasks = load_tissue_data()
        >>> print(tissue_groups["skeletal_muscle"]["celltypes"])
        ['adaxial cell', 'muscle', 'muscle pioneer', ...]
    """
    def _data_path(name: str) -> Path:
        if project_root is None:
            return paths.repo_path("data", name)
        return Path(project_root) / "data" / name

    missing_hint = (
        "Reinstall agenticcre so setup.py copies it into agenticcre/_resources, "
        "or run from a source checkout that keeps it under data/."
    )

    # Load tissue group definitions
    tissue_groups_path = _data_path("celltype_tissue_groups_refined.json")
    if not tissue_groups_path.exists():
        raise FileNotFoundError(
            f"Tissue groups file not found at {tissue_groups_path}. " + missing_hint
        )
    with open(tissue_groups_path) as f:
        tissue_data = json.load(f)
    tissue_groups = tissue_data.get("tissue_groups", {})

    # Load task-to-celltype mapping
    task_mapping_path = _data_path("task_to_celltype_mapping.json")
    if not task_mapping_path.exists():
        raise FileNotFoundError(
            f"Task-to-celltype mapping not found at {task_mapping_path}. " + missing_hint
        )
    with open(task_mapping_path) as f:
        task_to_celltype = json.load(f)
    # Convert string keys to ints
    task_to_celltype = {int(k): v for k, v in task_to_celltype.items()}

    # Load celltype-to-task mapping
    celltype_mapping_path = _data_path("celltype_to_task_mapping.json")
    if not celltype_mapping_path.exists():
        raise FileNotFoundError(
            f"Celltype-to-task mapping not found at {celltype_mapping_path}. " + missing_hint
        )
    with open(celltype_mapping_path) as f:
        celltype_data = json.load(f)
    # Use the all-timepoints mapping
    celltype_to_tasks = celltype_data.get("celltype_to_task_all_timepoints", {})

    return tissue_groups, task_to_celltype, celltype_to_tasks


class MultiTissueLoss:
    """
    Loss function for targeting multiple tissue groups with configurable weights.

    This loss function enables designing CREs that are active in multiple related
    tissue groups (e.g., skeletal_muscle + cardiac for pan-muscle expression) while
    suppressing activity in unrelated tissues.

    Mathematical Formulation:
        score = weighted_target_mean - lambda * weighted_offtarget_mean

        weighted_target_mean = sum(w_tissue[i] * tissue_mean[i]) / sum(w_tissue[i])
        tissue_mean[i] = mean(predictions[tasks_in_tissue_i])

    Off-target Modes:
        - "all_other": All non-target tissues penalized equally (default)
        - "explicit": Only specified off-target tissues penalized
        - "similarity_weighted": Penalty based on celltype dissimilarity

    Attributes:
        target_tissues: Dict mapping tissue names to weights
        target_celltypes: Optional dict mapping celltype names to weights (for fine control)
        offtarget_tissues: Optional dict mapping tissue names to weights (for explicit mode)
        offtarget_mode: One of "all_other", "explicit", "similarity_weighted"
        timepoint_filter: Optional filter for developmental timepoints
        lambda_offtarget: Weight for off-target penalty
        similarity_power: Exponent for similarity weighting (similarity_weighted mode only)

    Example:
        >>> # Target all muscle-related tissues
        >>> loss = MultiTissueLoss(
        ...     target_tissues={"skeletal_muscle": 1.0, "cardiac": 0.5},
        ...     timepoint_filter="16hpf",
        ... )
        >>>
        >>> # Target muscle, heavily penalize neural
        >>> loss = MultiTissueLoss(
        ...     target_tissues={"skeletal_muscle": 1.0},
        ...     offtarget_tissues={"neural": 2.0, "blood_hematopoietic": 1.5},
        ...     offtarget_mode="explicit",
        ... )
    """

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
    ):
        """
        Initialize multi-tissue loss function.

        Args:
            target_tissues: Dict mapping tissue group names to weights
                           e.g., {"skeletal_muscle": 1.0, "cardiac": 0.5}
            target_celltypes: Optional dict mapping specific celltype names to weights
                             for fine-grained control beyond tissue groups
            offtarget_tissues: Optional dict mapping tissue names to weights
                              Required for "explicit" mode, ignored for "all_other"
            offtarget_mode: One of:
                           - "all_other" (default): All non-target tissues penalized equally
                           - "explicit": Only specified off-target tissues penalized
                           - "similarity_weighted": Penalty based on celltype dissimilarity
            timepoint_filter: Optional filter for developmental timepoints
                             Can be single string ("16hpf") or list (["14hpf", "16hpf", "19hpf"])
            lambda_offtarget: Weight for off-target penalty (default: 1.0)
            similarity_power: Exponent for similarity weighting (default: 1.0)
                            Only used when offtarget_mode="similarity_weighted"
            project_root: Root directory of project (default: auto-detect)

        Raises:
            ValueError: If tissue names are invalid, target/offtarget overlap, or invalid mode
        """
        self.target_tissues = target_tissues
        self.target_celltypes = target_celltypes or {}
        self.offtarget_tissues = offtarget_tissues or {}
        self.offtarget_mode = offtarget_mode
        self.lambda_offtarget = lambda_offtarget
        self.similarity_power = similarity_power

        # Normalize timepoint filter to list
        if timepoint_filter is None:
            self.timepoint_filter = None
        elif isinstance(timepoint_filter, str):
            self.timepoint_filter = [timepoint_filter]
        else:
            self.timepoint_filter = list(timepoint_filter)

        # Load data
        self.project_root = project_root
        self.tissue_groups, self.task_to_celltype, self.celltype_to_tasks = load_tissue_data(
            project_root
        )

        # Validate inputs
        self._validate_inputs()

        # Build task index mappings
        self._build_task_mappings()

        # Load similarity data if needed
        if self.offtarget_mode == "similarity_weighted":
            self._load_similarity_data()
            self._compute_similarity_weights()

    def _validate_inputs(self):
        """Validate tissue names, modes, and check for overlaps."""
        valid_tissues = set(self.tissue_groups.keys())

        # Validate target tissues
        invalid_targets = set(self.target_tissues.keys()) - valid_tissues
        if invalid_targets:
            raise ValueError(
                f"Invalid target tissue names: {invalid_targets}. "
                f"Valid tissues: {sorted(valid_tissues)}"
            )

        # Validate off-target tissues
        if self.offtarget_tissues:
            invalid_offtargets = set(self.offtarget_tissues.keys()) - valid_tissues
            if invalid_offtargets:
                raise ValueError(
                    f"Invalid off-target tissue names: {invalid_offtargets}. "
                    f"Valid tissues: {sorted(valid_tissues)}"
                )

        # Check for target/offtarget overlap
        if self.offtarget_tissues:
            overlap = set(self.target_tissues.keys()) & set(self.offtarget_tissues.keys())
            if overlap:
                raise ValueError(
                    f"Target and off-target tissues overlap: {overlap}. "
                    "Each tissue must be either target OR off-target, not both."
                )

        # Validate offtarget mode
        valid_modes = {"all_other", "explicit", "similarity_weighted"}
        if self.offtarget_mode not in valid_modes:
            raise ValueError(
                f"Invalid offtarget_mode: {self.offtarget_mode}. "
                f"Valid modes: {valid_modes}"
            )

        # Explicit mode requires offtarget_tissues
        if self.offtarget_mode == "explicit" and not self.offtarget_tissues:
            raise ValueError(
                "offtarget_mode='explicit' requires offtarget_tissues to be specified."
            )

        # Validate timepoints if filter specified
        if self.timepoint_filter:
            all_timepoints = set()
            for task_info in self.task_to_celltype.values():
                all_timepoints.add(task_info["timepoint"])
            invalid_timepoints = set(self.timepoint_filter) - all_timepoints
            if invalid_timepoints:
                raise ValueError(
                    f"Invalid timepoints: {invalid_timepoints}. "
                    f"Valid timepoints: {sorted(all_timepoints)}"
                )

        # Must have at least one target
        if not self.target_tissues and not self.target_celltypes:
            raise ValueError("Must specify at least one target tissue or celltype.")

    def _build_task_mappings(self):
        """Build task index mappings for target and off-target tissues."""
        # Collect all task indices that match timepoint filter
        if self.timepoint_filter:
            valid_tasks = {
                idx
                for idx, info in self.task_to_celltype.items()
                if info["timepoint"] in self.timepoint_filter
            }
        else:
            valid_tasks = set(self.task_to_celltype.keys())

        # Build tissue -> task indices mapping
        self.tissue_to_tasks: Dict[str, List[int]] = {}
        for tissue_name, tissue_info in self.tissue_groups.items():
            celltypes = tissue_info.get("celltypes", [])
            tasks = []
            for celltype in celltypes:
                if celltype in self.celltype_to_tasks:
                    for task_idx in self.celltype_to_tasks[celltype]:
                        if task_idx in valid_tasks:
                            tasks.append(task_idx)
            self.tissue_to_tasks[tissue_name] = sorted(set(tasks))

        # Build target task indices with weights
        self.target_task_indices: List[int] = []
        self.target_task_weights: Dict[int, float] = {}

        # Add tasks from target tissues
        for tissue_name, weight in self.target_tissues.items():
            for task_idx in self.tissue_to_tasks.get(tissue_name, []):
                if task_idx not in self.target_task_weights:
                    self.target_task_indices.append(task_idx)
                    self.target_task_weights[task_idx] = weight
                else:
                    # Take max weight if task appears in multiple target tissues
                    self.target_task_weights[task_idx] = max(
                        self.target_task_weights[task_idx], weight
                    )

        # Add tasks from target celltypes (fine-grained control)
        for celltype_name, weight in self.target_celltypes.items():
            if celltype_name in self.celltype_to_tasks:
                for task_idx in self.celltype_to_tasks[celltype_name]:
                    if task_idx in valid_tasks:
                        if task_idx not in self.target_task_weights:
                            self.target_task_indices.append(task_idx)
                            self.target_task_weights[task_idx] = weight
                        else:
                            self.target_task_weights[task_idx] = max(
                                self.target_task_weights[task_idx], weight
                            )

        self.target_task_indices = sorted(set(self.target_task_indices))

        # Build off-target task indices
        target_task_set = set(self.target_task_indices)

        if self.offtarget_mode == "all_other":
            # All non-target tasks
            self.offtarget_task_indices = sorted(valid_tasks - target_task_set)
            self.offtarget_task_weights = {idx: 1.0 for idx in self.offtarget_task_indices}

        elif self.offtarget_mode == "explicit":
            # Only specified off-target tissues
            self.offtarget_task_indices = []
            self.offtarget_task_weights = {}
            for tissue_name, weight in self.offtarget_tissues.items():
                for task_idx in self.tissue_to_tasks.get(tissue_name, []):
                    if task_idx not in target_task_set:
                        if task_idx not in self.offtarget_task_weights:
                            self.offtarget_task_indices.append(task_idx)
                            self.offtarget_task_weights[task_idx] = weight
                        else:
                            self.offtarget_task_weights[task_idx] = max(
                                self.offtarget_task_weights[task_idx], weight
                            )
            self.offtarget_task_indices = sorted(set(self.offtarget_task_indices))

        elif self.offtarget_mode == "similarity_weighted":
            # All non-target tasks, weights computed later from similarity
            self.offtarget_task_indices = sorted(valid_tasks - target_task_set)
            # Weights will be set in _compute_similarity_weights()
            self.offtarget_task_weights = {}

    def _load_similarity_data(self):
        """Load celltype similarity matrix for similarity_weighted mode."""
        if self.project_root is None:
            similarity_path = paths.repo_path(
                "data", "similarities", "celltype_similarity_cosine.csv"
            )
        else:
            similarity_path = (
                Path(self.project_root)
                / "data"
                / "similarities"
                / "celltype_similarity_cosine.csv"
            )

        if not similarity_path.exists():
            raise FileNotFoundError(
                f"Similarity matrix not found at {similarity_path}. " + SIMILARITY_MATRIX_HINT
            )
        self.similarity_matrix = pd.read_csv(similarity_path, index_col=0)

    def _compute_similarity_weights(self):
        """Compute similarity-based weights for off-target tasks."""
        if not hasattr(self, "similarity_matrix"):
            return

        # Get target celltypes
        target_celltypes: Set[str] = set()
        for task_idx in self.target_task_indices:
            celltype = self.task_to_celltype[task_idx]["celltype"]
            target_celltypes.add(celltype)

        # Compute weights for each off-target
        for task_idx in self.offtarget_task_indices:
            offtarget_celltype = self.task_to_celltype[task_idx]["celltype"]

            # Average similarity to all target celltypes
            similarities = []
            for target_celltype in target_celltypes:
                if (
                    target_celltype in self.similarity_matrix.index
                    and offtarget_celltype in self.similarity_matrix.columns
                ):
                    sim = self.similarity_matrix.loc[target_celltype, offtarget_celltype]
                    similarities.append(sim)
                else:
                    # Default similarity if not found
                    similarities.append(0.5)

            avg_similarity = np.mean(similarities) if similarities else 0.5

            # Normalize similarity from [-1, 1] to [0, 1]
            similarity_normalized = (avg_similarity + 1.0) / 2.0

            # Weight = dissimilarity ^ power
            # Higher dissimilarity = higher penalty weight
            dissimilarity = 1.0 - similarity_normalized
            weight = dissimilarity**self.similarity_power

            self.offtarget_task_weights[task_idx] = weight

    def evaluate(self, predictions: np.ndarray) -> float:
        """
        Compute multi-tissue objective score.

        Args:
            predictions: Model predictions, shape (n_tasks,) or (n_tasks, n_bins)
                        For Decima: (304,) or (304, n_bins)

        Returns:
            Objective score (higher is better)

        Formula:
            score = weighted_target_mean - lambda * weighted_offtarget_mean
        """
        # Handle both 1D (n_tasks,) and 2D (n_tasks, n_bins) predictions
        if predictions.ndim == 1:
            pred_1d = predictions
        elif predictions.ndim == 2:
            # Average across bins
            pred_1d = predictions.mean(axis=1)
        else:
            raise ValueError(
                f"Predictions must be 1D (n_tasks,) or 2D (n_tasks, n_bins), "
                f"got shape {predictions.shape}"
            )

        # Convert tensors to numpy if needed
        try:
            import torch

            if isinstance(pred_1d, torch.Tensor):
                pred_1d = pred_1d.cpu().numpy()
        except ImportError:
            pass

        # Compute weighted target mean
        if self.target_task_indices:
            target_activities = pred_1d[self.target_task_indices]
            target_weights = np.array(
                [self.target_task_weights[idx] for idx in self.target_task_indices]
            )
            weighted_target_mean = np.sum(target_weights * target_activities) / np.sum(
                target_weights
            )
        else:
            weighted_target_mean = 0.0

        # Compute weighted off-target mean
        if self.offtarget_task_indices and self.offtarget_task_weights:
            offtarget_activities = pred_1d[self.offtarget_task_indices]
            offtarget_weights = np.array(
                [self.offtarget_task_weights[idx] for idx in self.offtarget_task_indices]
            )
            weighted_offtarget_mean = np.sum(offtarget_weights * offtarget_activities) / np.sum(
                offtarget_weights
            )
        else:
            weighted_offtarget_mean = 0.0

        # Final score
        score = weighted_target_mean - self.lambda_offtarget * weighted_offtarget_mean

        return float(score)

    def __call__(self, predictions: np.ndarray) -> float:
        """Allow loss function to be called directly."""
        return self.evaluate(predictions)

    def compute_tissue_specificities(self, predictions: np.ndarray) -> Dict[str, float]:
        """
        Compute per-tissue specificity scores.

        Specificity for each tissue is computed as the mean activity in that tissue
        divided by the total activity across all tissues.

        Args:
            predictions: Model predictions, shape (n_tasks,) or (n_tasks, n_bins)

        Returns:
            Dict mapping tissue names to specificity scores (0 to 1)
            Higher values indicate more specific activity in that tissue

        Example:
            >>> specificities = loss.compute_tissue_specificities(predictions)
            >>> print(specificities)
            {'skeletal_muscle': 0.45, 'cardiac': 0.32, 'neural': 0.05, ...}
        """
        # Handle both 1D and 2D predictions
        if predictions.ndim == 1:
            pred_1d = predictions
        elif predictions.ndim == 2:
            pred_1d = predictions.mean(axis=1)
        else:
            raise ValueError(f"Predictions must be 1D or 2D, got shape {predictions.shape}")

        # Convert tensors to numpy if needed
        try:
            import torch

            if isinstance(pred_1d, torch.Tensor):
                pred_1d = pred_1d.cpu().numpy()
        except ImportError:
            pass

        # Compute mean activity per tissue
        tissue_means: Dict[str, float] = {}
        for tissue_name, task_indices in self.tissue_to_tasks.items():
            if task_indices:
                tissue_means[tissue_name] = float(pred_1d[task_indices].mean())
            else:
                tissue_means[tissue_name] = 0.0

        # Compute total activity
        total_activity = sum(tissue_means.values())

        # Compute specificities
        if total_activity > 0:
            specificities = {
                tissue: mean / total_activity for tissue, mean in tissue_means.items()
            }
        else:
            specificities = {tissue: 0.0 for tissue in tissue_means}

        return specificities

    def summary(self, top_k: int = 10) -> str:
        """
        Print summary of multi-tissue loss configuration.

        Args:
            top_k: Number of top tasks to show per category

        Returns:
            String summary
        """
        lines = []
        lines.append("\n" + "=" * 70)
        lines.append("MULTI-TISSUE LOSS SUMMARY")
        lines.append("=" * 70)
        lines.append("")

        # Target tissues
        lines.append("TARGET TISSUES:")
        for tissue_name, weight in sorted(
            self.target_tissues.items(), key=lambda x: -x[1]
        ):
            n_tasks = len(self.tissue_to_tasks.get(tissue_name, []))
            lines.append(f"  {tissue_name}: weight={weight:.2f}, tasks={n_tasks}")
        lines.append("")

        # Target celltypes (if any)
        if self.target_celltypes:
            lines.append("TARGET CELLTYPES (fine-grained):")
            for celltype_name, weight in sorted(
                self.target_celltypes.items(), key=lambda x: -x[1]
            ):
                lines.append(f"  {celltype_name}: weight={weight:.2f}")
            lines.append("")

        # Off-target info
        lines.append(f"OFF-TARGET MODE: {self.offtarget_mode}")
        if self.offtarget_mode == "explicit" and self.offtarget_tissues:
            lines.append("OFF-TARGET TISSUES:")
            for tissue_name, weight in sorted(
                self.offtarget_tissues.items(), key=lambda x: -x[1]
            ):
                n_tasks = len(self.tissue_to_tasks.get(tissue_name, []))
                lines.append(f"  {tissue_name}: weight={weight:.2f}, tasks={n_tasks}")
        lines.append("")

        # Parameters
        lines.append("PARAMETERS:")
        lines.append(f"  lambda_offtarget: {self.lambda_offtarget}")
        if self.offtarget_mode == "similarity_weighted":
            lines.append(f"  similarity_power: {self.similarity_power}")
        if self.timepoint_filter:
            lines.append(f"  timepoint_filter: {self.timepoint_filter}")
        lines.append("")

        # Task counts
        lines.append("TASK COUNTS:")
        lines.append(f"  Target tasks: {len(self.target_task_indices)}")
        lines.append(f"  Off-target tasks: {len(self.offtarget_task_indices)}")
        lines.append("")

        # Sample target tasks
        if self.target_task_indices:
            lines.append(f"SAMPLE TARGET TASKS (top {min(top_k, len(self.target_task_indices))}):")
            for idx in self.target_task_indices[:top_k]:
                info = self.task_to_celltype[idx]
                weight = self.target_task_weights.get(idx, 1.0)
                lines.append(
                    f"  Task {idx}: {info['celltype']} @ {info['timepoint']} (weight={weight:.2f})"
                )
            lines.append("")

        # Sample off-target tasks (by weight if available)
        if self.offtarget_task_indices and self.offtarget_task_weights:
            sorted_offtargets = sorted(
                self.offtarget_task_indices,
                key=lambda x: -self.offtarget_task_weights.get(x, 1.0),
            )
            lines.append(
                f"TOP {min(top_k, len(sorted_offtargets))} HIGHEST-WEIGHTED OFF-TARGETS:"
            )
            for idx in sorted_offtargets[:top_k]:
                info = self.task_to_celltype[idx]
                weight = self.offtarget_task_weights.get(idx, 1.0)
                lines.append(
                    f"  Task {idx}: {info['celltype']} @ {info['timepoint']} (weight={weight:.4f})"
                )
            lines.append("")

        lines.append("=" * 70)

        summary_str = "\n".join(lines)
        print(summary_str)
        return summary_str

    def __repr__(self) -> str:
        """String representation for debugging."""
        return (
            f"MultiTissueLoss("
            f"target_tissues={list(self.target_tissues.keys())}, "
            f"mode={self.offtarget_mode}, "
            f"n_targets={len(self.target_task_indices)}, "
            f"n_offtargets={len(self.offtarget_task_indices)}, "
            f"lambda={self.lambda_offtarget})"
        )


def create_multi_tissue_loss(
    target_tissues: Dict[str, float],
    target_celltypes: Optional[Dict[str, float]] = None,
    offtarget_tissues: Optional[Dict[str, float]] = None,
    offtarget_mode: str = "all_other",
    timepoint_filter: Optional[Union[str, List[str]]] = None,
    lambda_offtarget: float = 1.0,
    similarity_power: float = 1.0,
    project_root: Optional[Path] = None,
) -> MultiTissueLoss:
    """
    Convenience function to create multi-tissue loss.

    Args:
        target_tissues: Dict mapping tissue group names to weights
        target_celltypes: Optional dict mapping specific celltype names to weights
        offtarget_tissues: Optional dict mapping tissue names to weights
        offtarget_mode: One of "all_other", "explicit", "similarity_weighted"
        timepoint_filter: Optional filter for developmental timepoints
        lambda_offtarget: Weight for off-target penalty (default: 1.0)
        similarity_power: Exponent for similarity weighting (default: 1.0)
        project_root: Root directory of project (default: auto-detect)

    Returns:
        MultiTissueLoss object

    Example:
        >>> loss = create_multi_tissue_loss(
        ...     target_tissues={"skeletal_muscle": 1.0, "cardiac": 0.5},
        ...     timepoint_filter="16hpf",
        ... )
    """
    return MultiTissueLoss(
        target_tissues=target_tissues,
        target_celltypes=target_celltypes,
        offtarget_tissues=offtarget_tissues,
        offtarget_mode=offtarget_mode,
        timepoint_filter=timepoint_filter,
        lambda_offtarget=lambda_offtarget,
        similarity_power=similarity_power,
        project_root=project_root,
    )


# Example usage
if __name__ == "__main__":
    print("Multi-Tissue Loss Examples")
    print("=" * 70)
    print()

    try:
        # Example 1: Target all muscle-related tissues at 16hpf
        print("Example 1: Target skeletal muscle + cardiac at 16hpf")
        print("-" * 70)

        loss1 = MultiTissueLoss(
            target_tissues={"skeletal_muscle": 1.0, "cardiac": 0.5},
            timepoint_filter="16hpf",
        )

        print(f"Created: {loss1}")
        loss1.summary(top_k=5)

        # Simulate predictions
        np.random.seed(42)
        predictions = np.random.rand(304)

        # Boost muscle tasks
        for idx in loss1.target_task_indices[:5]:
            predictions[idx] = 0.8

        score1 = loss1(predictions)
        print(f"Score with boosted targets: {score1:.4f}")
        print()

        # Example 2: Explicit off-target mode
        print("\nExample 2: Target muscle, explicitly penalize neural and blood")
        print("-" * 70)

        loss2 = MultiTissueLoss(
            target_tissues={"skeletal_muscle": 1.0},
            offtarget_tissues={"neural": 2.0, "blood_hematopoietic": 1.5},
            offtarget_mode="explicit",
        )

        print(f"Created: {loss2}")
        loss2.summary(top_k=5)

        score2 = loss2(predictions)
        print(f"Score: {score2:.4f}")
        print()

        # Example 3: Similarity-weighted mode
        print("\nExample 3: Similarity-weighted off-target penalties")
        print("-" * 70)

        loss3 = MultiTissueLoss(
            target_tissues={"skeletal_muscle": 1.0, "notochord": 0.3},
            offtarget_mode="similarity_weighted",
            similarity_power=2.0,
            timepoint_filter="16hpf",
        )

        print(f"Created: {loss3}")
        loss3.summary(top_k=5)

        score3 = loss3(predictions)
        print(f"Score: {score3:.4f}")
        print()

        # Example 4: Compute tissue specificities
        print("\nExample 4: Per-tissue specificity analysis")
        print("-" * 70)

        specificities = loss1.compute_tissue_specificities(predictions)
        print("Top 5 tissues by specificity:")
        sorted_specs = sorted(specificities.items(), key=lambda x: -x[1])[:5]
        for tissue, spec in sorted_specs:
            print(f"  {tissue}: {spec:.4f}")
        print()

        print("\nAll examples completed successfully!")

    except FileNotFoundError as e:
        print(f"Error: {e}")
        print("\nPlease ensure the required data files exist:")
        print("  - data/celltype_tissue_groups_refined.json")
        print("  - data/task_to_celltype_mapping.json")
        print("  - data/celltype_to_task_mapping.json")
        print("  - data/similarities/celltype_similarity_cosine.csv (for similarity_weighted mode)")
