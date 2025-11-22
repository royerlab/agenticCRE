"""
Zebrafish-specific loss functions for sequence design.

This module provides loss functions optimized for zebrafish Decima models,
using the "specificity" metric: target_mean - background_mean

Key difference from SimpleLoss:
- Specificity-based (difference of means)
- Compatible with cell type filtering
- No lambda weighting (direct difference)

Usage:
    >>> from agenticcre.design.zebrafish_loss import ZebrafishSpecificityLoss
    >>>
    >>> loss_fn = ZebrafishSpecificityLoss(
    ...     target_task_indices=[0, 1, 2],
    ...     background_task_indices=[3, 4, 5, ...]
    ... )
    >>>
    >>> predictions = model.predict(sequence)
    >>> specificity = loss_fn(predictions)  # Higher = better
"""

from typing import List, Union
import numpy as np


class ZebrafishSpecificityLoss:
    """
    Specificity-based loss function for zebrafish sequence design.

    Computes: specificity = mean(target) - mean(background)

    This is simpler than SimpleLoss - no lambda weighting, just the raw
    difference. Positive values mean target is more active than background.

    Attributes:
        target_task_indices: Indices of target tasks (e.g., myotome at 16hpf)
        background_task_indices: Indices of background tasks (all others at 16hpf)

    Example:
        >>> loss = ZebrafishSpecificityLoss(
        ...     target_task_indices=[72, 60, 81],  # Myotome, adaxial, somite
        ...     background_task_indices=[61, 67, 74, ...]  # Brain, heart, etc.
        ... )
        >>> predictions = np.array([...])  # (304,) from Decima
        >>> specificity = loss(predictions)
        >>> print(f"Specificity: {specificity:.4f}")
    """

    def __init__(
        self,
        target_task_indices: List[int],
        background_task_indices: List[int]
    ):
        """
        Initialize specificity loss.

        Args:
            target_task_indices: Indices of tasks to maximize
            background_task_indices: Indices of tasks to minimize

        Raises:
            ValueError: If indices overlap or are empty
        """
        self.target_task_indices = list(target_task_indices)
        self.background_task_indices = list(background_task_indices)

        # Validate
        if len(self.target_task_indices) == 0:
            raise ValueError("Must specify at least one target task index")

        target_set = set(self.target_task_indices)
        background_set = set(self.background_task_indices)
        overlap = target_set & background_set
        if overlap:
            raise ValueError(
                f"Target and background indices overlap: {overlap}. "
                "Each task must be either target OR background."
            )

    def evaluate(self, predictions: np.ndarray) -> float:
        """
        Compute specificity score.

        Args:
            predictions: Model predictions, shape (n_tasks,) or (n_tasks, n_bins)

        Returns:
            Specificity score (higher is better)
        """
        # Handle both 1D and 2D predictions
        if predictions.ndim == 1:
            target_activities = predictions[self.target_task_indices]
            if len(self.background_task_indices) > 0:
                background_activities = predictions[self.background_task_indices]
            else:
                background_activities = np.array([])
        elif predictions.ndim == 2:
            # Average across bins first
            target_activities = predictions[self.target_task_indices, :].mean(axis=1)
            if len(self.background_task_indices) > 0:
                background_activities = predictions[self.background_task_indices, :].mean(axis=1)
            else:
                background_activities = np.array([])
        else:
            raise ValueError(
                f"Predictions must be 1D or 2D, got shape {predictions.shape}"
            )

        # Compute means
        target_mean = target_activities.mean()
        background_mean = background_activities.mean() if len(background_activities) > 0 else 0.0

        # Specificity = target - background
        specificity = target_mean - background_mean

        return float(specificity)

    def __call__(self, predictions: np.ndarray) -> float:
        """
        Allow calling loss function directly.

        Args:
            predictions: Model predictions

        Returns:
            Specificity score
        """
        return self.evaluate(predictions)

    def __repr__(self) -> str:
        """String representation."""
        return (
            f"ZebrafishSpecificityLoss("
            f"target_indices={self.target_task_indices}, "
            f"background_indices={len(self.background_task_indices)} tasks)"
        )


def create_specificity_loss(
    target_task_indices: List[int],
    background_task_indices: List[int]
) -> ZebrafishSpecificityLoss:
    """
    Convenience function to create specificity loss.

    Args:
        target_task_indices: Indices of target tasks
        background_task_indices: Indices of background tasks

    Returns:
        ZebrafishSpecificityLoss object

    Example:
        >>> loss = create_specificity_loss(
        ...     target_task_indices=[72, 60, 81],
        ...     background_task_indices=[61, 67, 74, 73, 75]
        ... )
    """
    return ZebrafishSpecificityLoss(
        target_task_indices=target_task_indices,
        background_task_indices=background_task_indices
    )


# Example usage
if __name__ == "__main__":
    print("Zebrafish Specificity Loss Example")
    print("=" * 70)
    print()

    # Example 1: Good sequence (target > background)
    print("Example 1: Good sequence")
    loss = ZebrafishSpecificityLoss(
        target_task_indices=[0, 1, 2],
        background_task_indices=[3, 4, 5, 6, 7]
    )

    # Simulate predictions (target high, background low)
    predictions = np.array([0.8, 0.7, 0.75,  # Target: high
                           0.2, 0.15, 0.18, 0.22, 0.19])  # Background: low

    specificity = loss(predictions)
    target_mean = predictions[[0, 1, 2]].mean()
    background_mean = predictions[[3, 4, 5, 6, 7]].mean()

    print(f"  Target mean: {target_mean:.4f}")
    print(f"  Background mean: {background_mean:.4f}")
    print(f"  Specificity: {specificity:.4f}")
    print(f"  ✓ Positive specificity = good sequence!")
    print()

    # Example 2: Bad sequence (target < background)
    print("Example 2: Bad sequence")
    bad_predictions = np.array([0.3, 0.25, 0.28,  # Target: low
                               0.7, 0.8, 0.75, 0.72, 0.78])  # Background: high

    bad_specificity = loss(bad_predictions)
    bad_target_mean = bad_predictions[[0, 1, 2]].mean()
    bad_background_mean = bad_predictions[[3, 4, 5, 6, 7]].mean()

    print(f"  Target mean: {bad_target_mean:.4f}")
    print(f"  Background mean: {bad_background_mean:.4f}")
    print(f"  Specificity: {bad_specificity:.4f}")
    print(f"  ✗ Negative specificity = bad sequence")
    print()

    # Example 3: Comparison with SimpleLoss
    print("Example 3: Comparison with SimpleLoss")
    from agenticcre.design.simple_loss import SimpleLoss

    # Same task setup
    simple_loss = SimpleLoss(
        target_task_indices=[0, 1, 2],
        offtarget_task_indices=[3, 4, 5, 6, 7],
        lambda_offtarget=1.0  # Equal weighting
    )

    simple_score = simple_loss(predictions)

    print(f"  ZebrafishSpecificityLoss: {specificity:.4f}")
    print(f"  SimpleLoss (lambda=1.0): {simple_score:.4f}")
    print(f"  Same result? {abs(specificity - simple_score) < 0.001}")
    print()
    print("Note: ZebrafishSpecificityLoss is SimpleLoss with lambda=1.0 fixed")
