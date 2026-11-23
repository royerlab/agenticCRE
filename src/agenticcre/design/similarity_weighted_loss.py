"""
Similarity-weighted loss functions for regulatory sequence design.

This module provides loss functions that weight off-target penalties by
celltype similarity. The key insight is that activation in dissimilar celltypes
(e.g., brain when targeting myotome) should be penalized more heavily than
activation in similar celltypes (e.g., somite when targeting myotome).

Key Features:
- Similarity-based weighting of off-target penalties
- Configurable similarity power (1.0=linear, 2.0=quadratic)
- Compatible with Decima's 304-task output format
- Supports celltype similarity computed from expression profiles

Formula:
    score = target_mean - lambda * weighted_offtarget_mean

    where weighted_offtarget_mean = sum(weight[i] * activity[i]) / sum(weight[i])
          weight[i] = (1 - similarity(target_celltype, offtarget_celltype_i)) ^ power
                    = dissimilarity(target_celltype, offtarget_celltype_i) ^ power

Usage:
    >>> from agenticcre.design.similarity_weighted_loss import SimilarityWeightedLoss
    >>> from agenticcre.design.similarity_weighted_loss import load_similarity_data
    >>>
    >>> # Load precomputed similarity data
    >>> similarity_matrix, task_to_celltype = load_similarity_data()
    >>>
    >>> # Create loss function for myotome (task 72)
    >>> loss_fn = SimilarityWeightedLoss(
    ...     target_task_indices=[72],
    ...     offtarget_task_indices=[61, 67, 74, ...],
    ...     similarity_matrix=similarity_matrix,
    ...     task_to_celltype=task_to_celltype,
    ...     lambda_offtarget=1.0,
    ...     similarity_power=2.0
    ... )
    >>>
    >>> # Use with Decima predictions
    >>> predictions = model.predict(sequence)
    >>> score = loss_fn(predictions)  # Higher is better
    >>>
    >>> # Inspect similarity weights
    >>> loss_fn.summary()
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

from agenticcre.data import paths


# data/similarities/ is git-ignored and has no published source, so the three
# call sites that need it must say that instead of naming a build step the
# reader cannot run. Two of them named scripts/compute_zebrahub_similarity.py,
# which moved to _archive/scripts-2026-05/consolidation/ and is no longer a
# runnable instruction. See issue #450.
SIMILARITY_MATRIX_HINT = (
    "data/similarities/celltype_similarity_cosine.csv is not distributed: it is "
    "git-ignored and has no public source yet. notebooks/02_similarity_computation.py "
    "builds it, but reads a Zebrahub atlas and a PCA table that are not published. "
    "Choose another off-target mode, or set $AGENTICCRE_REPO_ROOT to a checkout "
    "that already holds the matrix."
)


class SimilarityWeightedLoss:
    """
    Loss function that weights off-target penalties by celltype similarity.

    This loss function improves on simple mean-based penalties by considering
    the biological relationships between celltypes. Off-targets that are more
    dissimilar to the target celltype receive higher penalty weights.

    Mathematical Formulation:
        score = target_mean - lambda * weighted_offtarget_mean

        target_mean = mean(predictions[target_indices])

        weighted_offtarget_mean = sum_i(w[i] * predictions[i]) / sum_i(w[i])

        w[i] = (1 - similarity(target_celltype, offtarget_celltype_i)) ^ power
             = dissimilarity(target_celltype, offtarget_celltype_i) ^ power

    Attributes:
        target_task_indices: Task indices to maximize (e.g., [72] for myotome_16hpf)
        offtarget_task_indices: Task indices to minimize (e.g., [61, 67, 74, ...])
        similarity_matrix: DataFrame of pairwise celltype similarities
        task_to_celltype: Dict mapping task index to celltype info
        lambda_offtarget: Weight for off-target penalty (default: 1.0)
        similarity_power: Exponent for similarity weighting (default: 1.0)
                         Higher values amplify similarity differences
        offtarget_weights: Precomputed similarity weights for each off-target

    Example:
        >>> # Load data
        >>> similarity_matrix = pd.read_csv("data/similarities/expression_pearson.csv", index_col=0)
        >>> with open("data/task_to_celltype_mapping.json") as f:
        ...     task_to_celltype = json.load(f)
        ...
        >>> # Create loss function
        >>> loss = SimilarityWeightedLoss(
        ...     target_task_indices=[72],  # myotome_16hpf
        ...     offtarget_task_indices=[60, 61],  # adaxial cell, brain
        ...     similarity_matrix=similarity_matrix,
        ...     task_to_celltype=task_to_celltype,
        ...     lambda_offtarget=1.0,
        ...     similarity_power=2.0
        ... )
        ...
        >>> # Compute score
        >>> predictions = np.array([...])  # (304,) from Decima
        >>> score = loss(predictions)
        >>> loss.summary()  # Show similarity weights
    """

    def __init__(
        self,
        target_task_indices: List[int],
        offtarget_task_indices: List[int],
        similarity_matrix: pd.DataFrame,
        task_to_celltype: Dict[int, Dict[str, str]],
        lambda_offtarget: float = 1.0,
        similarity_power: float = 1.0,
    ):
        """
        Initialize similarity-weighted loss function.

        Args:
            target_task_indices: Indices of tasks to maximize (e.g., [72])
            offtarget_task_indices: Indices of tasks to minimize (e.g., [61, 67, ...])
            similarity_matrix: DataFrame of pairwise celltype similarities
                              Index and columns are celltype names
                              Values are similarities in [0, 1]
            task_to_celltype: Dict mapping task index (as string or int) to dict with keys:
                             - "celltype": celltype name
                             - "timepoint": developmental timepoint
                             - "celltype_timepoint": combined identifier
                             - "n_cells": number of cells
            lambda_offtarget: Weight for off-target penalty (default: 1.0)
            similarity_power: Exponent for similarity weights (default: 1.0)
                            power=1.0: Linear weighting
                            power=2.0: Quadratic weighting (amplify differences)
                            power=0.0: Equal weighting (reduces to SimpleLoss)

        Raises:
            ValueError: If indices overlap, are invalid, or celltype mapping fails
        """
        self.target_task_indices = [int(idx) for idx in target_task_indices]
        self.offtarget_task_indices = [int(idx) for idx in offtarget_task_indices]
        self.similarity_matrix = similarity_matrix
        self.lambda_offtarget = lambda_offtarget
        self.similarity_power = similarity_power

        # Convert task_to_celltype keys to ints if they're strings
        self.task_to_celltype = {}
        for k, v in task_to_celltype.items():
            self.task_to_celltype[int(k)] = v

        # Validate indices
        self._validate_indices()

        # Compute similarity weights for off-targets
        self.offtarget_weights = self._compute_offtarget_weights()

    def _validate_indices(self):
        """Validate task indices and check for overlaps."""
        # Check for overlap
        target_set = set(self.target_task_indices)
        offtarget_set = set(self.offtarget_task_indices)
        overlap = target_set & offtarget_set
        if overlap:
            raise ValueError(
                f"Target and off-target indices overlap: {overlap}. "
                "Each task must be either target OR off-target, not both."
            )

        # Check at least one target
        if len(self.target_task_indices) == 0:
            raise ValueError("Must specify at least one target task index.")

        # Check all indices are in mapping
        all_indices = set(self.target_task_indices) | set(self.offtarget_task_indices)
        missing_indices = []
        for idx in all_indices:
            if idx not in self.task_to_celltype:
                missing_indices.append(idx)

        if missing_indices:
            raise ValueError(
                f"Task indices not found in task_to_celltype mapping: {missing_indices}. "
                f"Available indices: {sorted(self.task_to_celltype.keys())[:10]}..."
            )

    def _compute_offtarget_weights(self) -> np.ndarray:
        """
        Compute similarity weights for each off-target task.

        Returns:
            Array of weights, shape (n_offtargets,)
            Each weight represents similarity between target and off-target celltype

        Algorithm:
            1. Get target celltype(s)
            2. For each off-target, look up celltype
            3. Compute average similarity between target and off-target celltypes
            4. Apply similarity_power transformation
        """
        if len(self.offtarget_task_indices) == 0:
            return np.array([])

        # Get target celltypes
        target_celltypes = []
        for idx in self.target_task_indices:
            celltype = self.task_to_celltype[idx]["celltype"]
            target_celltypes.append(celltype)

        # Compute weights for each off-target
        weights = []
        for offtarget_idx in self.offtarget_task_indices:
            offtarget_celltype = self.task_to_celltype[offtarget_idx]["celltype"]

            # Average similarity to all target celltypes
            similarities = []
            for target_celltype in target_celltypes:
                # Look up similarity in matrix
                # Handle case where celltype might not be in similarity matrix
                if target_celltype in self.similarity_matrix.index and \
                   offtarget_celltype in self.similarity_matrix.columns:
                    sim = self.similarity_matrix.loc[target_celltype, offtarget_celltype]
                    similarities.append(sim)
                else:
                    # If celltype not in matrix, use default similarity of 0.5
                    similarities.append(0.5)

            avg_similarity = np.mean(similarities)

            # NORMALIZE similarity from [-1, 1] to [0, 1]
            # PCA-based cosine similarity can be negative (opposite transcriptional states)
            # Without normalization, negative similarities produce weights > 1.0 which breaks optimization
            # Example: similarity = -0.3 → dissim = 1.3 → weight = 1.69 (BROKEN!)
            # After normalization: similarity = 0.35 → dissim = 0.65 → weight = 0.42 (FIXED!)
            similarity_normalized = (avg_similarity + 1.0) / 2.0

            # Apply power transformation to DISSIMILARITY (1 - similarity)
            # This ensures dissimilar celltypes receive HIGHER penalty weights
            # Example: brain (dissimilar to myotome) should be penalized MORE than
            #          somite (similar to myotome)
            #
            # Similarity power controls strength of differentiation:
            #   power=1.0: Linear (4× difference between sim=0.8 and sim=0.2)
            #   power=2.0: Quadratic (16× difference, current default)
            #   power=0.5: Square root (2× difference, less aggressive)
            dissimilarity = 1.0 - similarity_normalized
            weight = dissimilarity ** self.similarity_power
            weights.append(weight)

        return np.array(weights)

    def evaluate(self, predictions: np.ndarray) -> float:
        """
        Compute similarity-weighted objective score.

        Args:
            predictions: Model predictions, shape (n_tasks,) or (n_tasks, n_bins)
                        For Decima: (304,) or (304, n_bins)

        Returns:
            Objective score (higher is better)

        Formula:
            score = target_mean - lambda * weighted_offtarget_mean

        Example:
            >>> predictions = np.random.rand(304)
            >>> score = loss.evaluate(predictions)
            >>> print(f"Score: {score:.4f}")
        """
        # Handle both 1D (n_tasks,) and 2D (n_tasks, n_bins) predictions
        if predictions.ndim == 1:
            # Shape: (n_tasks,)
            target_activities = predictions[self.target_task_indices]
            offtarget_activities = predictions[self.offtarget_task_indices] if self.offtarget_task_indices else np.array([])
        elif predictions.ndim == 2:
            # Shape: (n_tasks, n_bins) - average across bins
            target_activities = predictions[self.target_task_indices, :].mean(axis=1)
            offtarget_activities = predictions[self.offtarget_task_indices, :].mean(axis=1) if self.offtarget_task_indices else np.array([])
        else:
            raise ValueError(
                f"Predictions must be 1D (n_tasks,) or 2D (n_tasks, n_bins), "
                f"got shape {predictions.shape}"
            )

        # Convert tensors to numpy if needed
        import torch
        if isinstance(target_activities, torch.Tensor):
            target_activities = target_activities.cpu().numpy()
        if isinstance(offtarget_activities, torch.Tensor):
            offtarget_activities = offtarget_activities.cpu().numpy()

        # Compute target activity (maximize)
        target_mean = target_activities.mean()

        # Compute weighted off-target penalty (minimize)
        if len(offtarget_activities) > 0 and len(self.offtarget_weights) > 0:
            # Weighted average: sum(w[i] * activity[i]) / sum(w[i])
            weighted_sum = np.sum(self.offtarget_weights * offtarget_activities)
            weight_total = np.sum(self.offtarget_weights)
            weighted_offtarget_mean = weighted_sum / weight_total
        else:
            weighted_offtarget_mean = 0.0

        # Final score: maximize target, minimize weighted off-targets
        score = target_mean - self.lambda_offtarget * weighted_offtarget_mean

        return float(score)

    def __call__(self, predictions: np.ndarray) -> float:
        """
        Allow loss function to be called directly.

        Args:
            predictions: Model predictions

        Returns:
            Objective score (higher is better)
        """
        return self.evaluate(predictions)

    def summary(self, top_k: int = 10) -> str:
        """
        Print summary of similarity weights for off-targets.

        Args:
            top_k: Number of top-weighted off-targets to show

        Returns:
            String summary of weights

        Example:
            >>> loss.summary(top_k=5)
        """
        lines = []
        lines.append("\n" + "=" * 70)
        lines.append("SIMILARITY-WEIGHTED LOSS SUMMARY")
        lines.append("=" * 70)
        lines.append("")

        # Target info
        lines.append(f"Target tasks ({len(self.target_task_indices)}):")
        for idx in self.target_task_indices:
            info = self.task_to_celltype[idx]
            lines.append(f"  Task {idx}: {info['celltype']} at {info['timepoint']}")
        lines.append("")

        # Parameters
        lines.append("Parameters:")
        lines.append(f"  lambda_offtarget: {self.lambda_offtarget}")
        lines.append(f"  similarity_power: {self.similarity_power}")
        lines.append("")

        # Off-target weights
        if len(self.offtarget_task_indices) > 0:
            lines.append(f"Off-target tasks ({len(self.offtarget_task_indices)}):")
            lines.append(f"  Weight statistics:")
            lines.append(f"    Mean: {self.offtarget_weights.mean():.4f}")
            lines.append(f"    Std: {self.offtarget_weights.std():.4f}")
            lines.append(f"    Range: [{self.offtarget_weights.min():.4f}, {self.offtarget_weights.max():.4f}]")
            lines.append("")

            # Sort by weight (descending)
            sorted_indices = np.argsort(self.offtarget_weights)[::-1]

            lines.append(f"Top {min(top_k, len(sorted_indices))} most heavily weighted off-targets:")
            for i, idx_pos in enumerate(sorted_indices[:top_k]):
                task_idx = self.offtarget_task_indices[idx_pos]
                weight = self.offtarget_weights[idx_pos]
                info = self.task_to_celltype[task_idx]
                lines.append(f"  {i+1}. Task {task_idx} (weight={weight:.4f}): {info['celltype']} at {info['timepoint']}")
            lines.append("")

            lines.append(f"Bottom {min(top_k, len(sorted_indices))} least weighted off-targets:")
            for i, idx_pos in enumerate(sorted_indices[-top_k:][::-1]):
                task_idx = self.offtarget_task_indices[idx_pos]
                weight = self.offtarget_weights[idx_pos]
                info = self.task_to_celltype[task_idx]
                lines.append(f"  {i+1}. Task {task_idx} (weight={weight:.4f}): {info['celltype']} at {info['timepoint']}")
        else:
            lines.append("No off-target tasks specified")

        lines.append("")
        lines.append("=" * 70)

        summary_str = "\n".join(lines)
        print(summary_str)
        return summary_str

    def __repr__(self) -> str:
        """String representation for debugging."""
        return (
            f"SimilarityWeightedLoss("
            f"n_targets={len(self.target_task_indices)}, "
            f"n_offtargets={len(self.offtarget_task_indices)}, "
            f"lambda={self.lambda_offtarget}, "
            f"power={self.similarity_power})"
        )


def load_similarity_data(
    project_root: Optional[Path] = None
) -> Tuple[pd.DataFrame, Dict[int, Dict[str, str]]]:
    """
    Load precomputed similarity matrix and task-to-celltype mapping.

    Args:
        project_root: Root directory of project (default: auto-detect)

    Returns:
        Tuple of (similarity_matrix, task_to_celltype)
        - similarity_matrix: DataFrame of pairwise celltype similarities
        - task_to_celltype: Dict mapping task index to celltype info

    Example:
        >>> similarity_matrix, task_to_celltype = load_similarity_data()
        >>> print(similarity_matrix.shape)
        (154, 154)
        >>> print(task_to_celltype[72])
        {'celltype': 'myotome', 'timepoint': '16hpf', ...}
    """
    if project_root is None:
        similarity_path = paths.repo_path(
            "data", "similarities", "celltype_similarity_cosine.csv"
        )
        mapping_path = paths.repo_path("data", "task_to_celltype_mapping.json")
    else:
        project_root = Path(project_root)
        similarity_path = (
            project_root / "data" / "similarities" / "celltype_similarity_cosine.csv"
        )
        mapping_path = project_root / "data" / "task_to_celltype_mapping.json"

    # Load similarity matrix (PCA-based cosine similarity)
    if not similarity_path.exists():
        raise FileNotFoundError(
            f"Similarity matrix not found at {similarity_path}. " + SIMILARITY_MATRIX_HINT
        )
    similarity_matrix = pd.read_csv(similarity_path, index_col=0)

    # Load task-to-celltype mapping
    if not mapping_path.exists():
        raise FileNotFoundError(
            f"Task-to-celltype mapping not found at {mapping_path}. "
            "Reinstall agenticcre so setup.py copies it into agenticcre/_resources, "
            "or run from a source checkout that keeps it under data/."
        )
    with open(mapping_path) as f:
        task_to_celltype = json.load(f)

    # Convert string keys to ints
    task_to_celltype = {int(k): v for k, v in task_to_celltype.items()}

    return similarity_matrix, task_to_celltype


def create_similarity_weighted_loss(
    target_task_indices: List[int],
    offtarget_task_indices: List[int],
    lambda_offtarget: float = 1.0,
    similarity_power: float = 1.0,
    project_root: Optional[Path] = None
) -> SimilarityWeightedLoss:
    """
    Convenience function to create similarity-weighted loss with auto-loading.

    This function automatically loads the similarity matrix and task-to-celltype
    mapping, then creates the loss function.

    Args:
        target_task_indices: Indices of tasks to maximize
        offtarget_task_indices: Indices of tasks to minimize
        lambda_offtarget: Weight for off-target penalty (default: 1.0)
        similarity_power: Exponent for similarity weights (default: 1.0)
        project_root: Root directory of project (default: auto-detect)

    Returns:
        SimilarityWeightedLoss object

    Example:
        >>> loss = create_similarity_weighted_loss(
        ...     target_task_indices=[72],  # myotome_16hpf
        ...     offtarget_task_indices=[60, 61, 67],  # adaxial, brain, heart
        ...     lambda_offtarget=1.0,
        ...     similarity_power=2.0
        ... )
        >>> loss.summary()
    """
    # Load data
    similarity_matrix, task_to_celltype = load_similarity_data(project_root)

    # Create loss
    return SimilarityWeightedLoss(
        target_task_indices=target_task_indices,
        offtarget_task_indices=offtarget_task_indices,
        similarity_matrix=similarity_matrix,
        task_to_celltype=task_to_celltype,
        lambda_offtarget=lambda_offtarget,
        similarity_power=similarity_power
    )


# Example usage
if __name__ == "__main__":
    print("Similarity-Weighted Loss Example")
    print("=" * 70)
    print()

    # Example 1: Load data and create loss function
    print("Example 1: Creating similarity-weighted loss")
    print("-" * 70)

    try:
        # Auto-load similarity data
        similarity_matrix, task_to_celltype = load_similarity_data()

        print(f"✓ Loaded similarity matrix: {similarity_matrix.shape}")
        print(f"✓ Loaded task mappings: {len(task_to_celltype)} tasks")
        print()

        # Create loss for myotome (task 72) vs a few off-targets
        target_task = 72  # myotome_16hpf
        offtarget_tasks = [60, 61, 67, 74, 73]  # adaxial, brain, heart, fin, eye

        loss = SimilarityWeightedLoss(
            target_task_indices=[target_task],
            offtarget_task_indices=offtarget_tasks,
            similarity_matrix=similarity_matrix,
            task_to_celltype=task_to_celltype,
            lambda_offtarget=1.0,
            similarity_power=2.0
        )

        print(f"✓ Created loss function: {loss}")
        print()

        # Show summary
        loss.summary(top_k=5)

        # Example 2: Evaluate on sample predictions
        print("\nExample 2: Evaluating on sample predictions")
        print("-" * 70)

        # Simulate Decima predictions (304 tasks)
        np.random.seed(42)
        predictions = np.random.rand(304)

        # Boost target task
        predictions[target_task] = 0.9

        # Vary off-target activities
        predictions[60] = 0.7  # adaxial (similar to myotome) - should be penalized heavily
        predictions[61] = 0.3  # brain (dissimilar) - should be penalized lightly

        score = loss(predictions)

        print(f"Target activity (task {target_task}): {predictions[target_task]:.4f}")
        print(f"Offtarget activities:")
        for idx in offtarget_tasks:
            celltype = task_to_celltype[idx]["celltype"]
            print(f"  Task {idx} ({celltype}): {predictions[idx]:.4f}")
        print()
        print(f"Overall score: {score:.4f}")
        print()

        # Example 3: Compare with unweighted loss
        print("Example 3: Comparison with unweighted SimpleLoss")
        print("-" * 70)

        from agenticcre.design.simple_loss import SimpleLoss

        simple_loss = SimpleLoss(
            target_task_indices=[target_task],
            offtarget_task_indices=offtarget_tasks,
            lambda_offtarget=1.0
        )

        simple_score = simple_loss(predictions)
        similarity_score = loss(predictions)

        print(f"SimpleLoss (equal weighting): {simple_score:.4f}")
        print(f"SimilarityWeightedLoss: {similarity_score:.4f}")
        print(f"Difference: {abs(similarity_score - simple_score):.4f}")
        print()
        print("Note: Similarity-weighted loss penalizes similar celltypes more heavily,")
        print("      leading to different scores when off-target activities vary.")

    except FileNotFoundError as e:
        print(f"Error: {e}")
