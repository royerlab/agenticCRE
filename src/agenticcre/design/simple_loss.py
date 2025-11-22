"""
Simple loss functions for regulatory sequence design.

This module provides basic objective functions for optimizing sequences.
The SimpleLoss class maximizes target task activity while minimizing off-target
activity, without sophisticated spatiotemporal weighting.

For MVP: Simple equal weighting of all off-targets.
Later iterations: Add similarity-based weighting (Priority 3.5).

Usage:
    >>> from agenticcre.design.simple_loss import create_task_loss
    >>>
    >>> # Define task mapping
    >>> task_to_idx = {
    ...     'muscle': 0,
    ...     'neuron': 1,
    ...     'blood': 2,
    ... }
    >>>
    >>> # Create loss function
    >>> loss_fn = create_task_loss(
    ...     target_task_names=['muscle'],
    ...     offtarget_task_names=['neuron', 'blood'],
    ...     task_name_to_idx=task_to_idx,
    ...     lambda_offtarget=0.5
    ... )
    >>>
    >>> # Use with predictions
    >>> import numpy as np
    >>> predictions = np.array([0.8, 0.2, 0.1])  # muscle high, others low
    >>> score = loss_fn(predictions)  # Higher is better
"""

from typing import Dict, List, Optional, Union

import numpy as np


class SimpleLoss:
    """
    Simple objective function for sequence optimization.

    Maximizes activity in target tasks while minimizing off-target activity.
    All off-targets are weighted equally (no similarity-based weighting).

    Objective:
        score = target_activity - lambda_offtarget * offtarget_activity

    Where:
        - target_activity = mean activity across target tasks
        - offtarget_activity = mean activity across off-target tasks
        - lambda_offtarget = penalty weight for off-target activity

    Attributes:
        target_task_indices: Indices of tasks to maximize
        offtarget_task_indices: Indices of tasks to minimize
        lambda_offtarget: Weight for off-target penalty (default: 0.5)

    Example:
        >>> loss = SimpleLoss(
        ...     target_task_indices=[0],  # Muscle
        ...     offtarget_task_indices=[1, 2],  # Neuron, blood
        ...     lambda_offtarget=0.5
        ... )
        >>> predictions = np.array([0.8, 0.2, 0.1])
        >>> score = loss(predictions)
        >>> print(f"Score: {score:.4f}")  # Higher is better
    """

    def __init__(
        self,
        target_task_indices: List[int],
        offtarget_task_indices: List[int],
        lambda_offtarget: float = 0.5,
    ):
        """
        Initialize simple loss function.

        Args:
            target_task_indices: Indices of tasks to maximize (e.g., [0] for muscle)
            offtarget_task_indices: Indices of tasks to minimize (e.g., [1, 2] for neuron, blood)
            lambda_offtarget: Weight for off-target penalty (default: 0.5)
                             Higher values penalize off-targets more strongly

        Raises:
            ValueError: If indices overlap or are invalid
        """
        self.target_task_indices = list(target_task_indices)
        self.offtarget_task_indices = list(offtarget_task_indices)
        self.lambda_offtarget = lambda_offtarget

        # Validate indices don't overlap
        target_set = set(self.target_task_indices)
        offtarget_set = set(self.offtarget_task_indices)
        overlap = target_set & offtarget_set
        if overlap:
            raise ValueError(
                f"Target and off-target indices overlap: {overlap}. "
                "Each task must be either a target OR off-target, not both."
            )

        # Validate at least one target
        if len(self.target_task_indices) == 0:
            raise ValueError("Must specify at least one target task index.")

    def evaluate(self, predictions: np.ndarray) -> float:
        """
        Compute objective score for predictions.

        Args:
            predictions: Model predictions, shape (n_tasks,) or (n_tasks, n_bins)
                        For Decima: (304,) or (304, n_bins)

        Returns:
            Objective score (higher is better)

        Example:
            >>> predictions = np.array([0.8, 0.2, 0.1])
            >>> loss = SimpleLoss([0], [1, 2], lambda_offtarget=0.5)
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

        # Compute target activity (maximize)
        target_score = target_activities.mean()

        # Compute off-target penalty (minimize)
        if len(offtarget_activities) > 0:
            offtarget_penalty = offtarget_activities.mean()
        else:
            offtarget_penalty = 0.0

        # Final score: maximize target, minimize off-targets
        score = target_score - self.lambda_offtarget * offtarget_penalty

        return float(score)

    def __call__(self, predictions: np.ndarray) -> float:
        """
        Allow loss function to be called directly.

        This enables using SimpleLoss objects as callables:
            loss_fn = SimpleLoss(...)
            score = loss_fn(predictions)  # Instead of loss_fn.evaluate(predictions)

        Args:
            predictions: Model predictions

        Returns:
            Objective score (higher is better)
        """
        return self.evaluate(predictions)

    def __repr__(self) -> str:
        """String representation for debugging."""
        return (
            f"SimpleLoss("
            f"target_indices={self.target_task_indices}, "
            f"offtarget_indices={self.offtarget_task_indices}, "
            f"lambda={self.lambda_offtarget})"
        )


def create_task_loss(
    target_task_names: List[str],
    offtarget_task_names: List[str],
    task_name_to_idx: Dict[str, int],
    lambda_offtarget: float = 0.5,
) -> SimpleLoss:
    """
    Create loss function from task names instead of indices.

    This is a convenience function that maps human-readable task names
    (e.g., 'muscle', 'neuron') to task indices for SimpleLoss.

    Args:
        target_task_names: Names of tasks to maximize (e.g., ['muscle'])
        offtarget_task_names: Names of tasks to minimize (e.g., ['neuron', 'blood'])
        task_name_to_idx: Mapping from task names to indices
                         (e.g., {'muscle': 0, 'neuron': 1, 'blood': 2})
        lambda_offtarget: Weight for off-target penalty (default: 0.5)

    Returns:
        SimpleLoss object configured with the specified tasks

    Raises:
        KeyError: If any task name is not in task_name_to_idx
        ValueError: If target and off-target names overlap

    Example:
        >>> task_to_idx = {'muscle': 0, 'neuron': 1, 'blood': 2}
        >>> loss_fn = create_task_loss(
        ...     target_task_names=['muscle'],
        ...     offtarget_task_names=['neuron', 'blood'],
        ...     task_name_to_idx=task_to_idx
        ... )
        >>> predictions = np.array([0.8, 0.2, 0.1])
        >>> score = loss_fn(predictions)
    """
    # Validate all task names exist in mapping
    all_task_names = set(target_task_names) | set(offtarget_task_names)
    missing_tasks = all_task_names - set(task_name_to_idx.keys())
    if missing_tasks:
        raise KeyError(
            f"Task names not found in task_name_to_idx: {missing_tasks}. "
            f"Available tasks: {list(task_name_to_idx.keys())}"
        )

    # Map task names to indices
    target_indices = [task_name_to_idx[name] for name in target_task_names]
    offtarget_indices = [task_name_to_idx[name] for name in offtarget_task_names]

    # Create and return SimpleLoss
    return SimpleLoss(
        target_task_indices=target_indices,
        offtarget_task_indices=offtarget_indices,
        lambda_offtarget=lambda_offtarget,
    )


# Example usage
if __name__ == "__main__":
    # Example 1: Using indices directly
    print("Example 1: Using indices directly")
    loss = SimpleLoss(
        target_task_indices=[0],
        offtarget_task_indices=[1, 2],
        lambda_offtarget=0.5
    )

    # Simulate Decima predictions for 3 tasks
    predictions = np.array([0.8, 0.2, 0.1])  # muscle high, others low
    score = loss(predictions)
    print(f"  Predictions: {predictions}")
    print(f"  Score: {score:.4f}")
    print()

    # Example 2: Using task names
    print("Example 2: Using task names")
    task_to_idx = {
        'muscle': 0,
        'neuron': 1,
        'blood': 2,
    }

    loss_fn = create_task_loss(
        target_task_names=['muscle'],
        offtarget_task_names=['neuron', 'blood'],
        task_name_to_idx=task_to_idx,
        lambda_offtarget=0.5
    )

    score = loss_fn(predictions)
    print(f"  Predictions: {predictions}")
    print(f"  Score: {score:.4f}")
    print(f"  Loss function: {loss_fn}")
    print()

    # Example 3: Bad sequence (off-targets high)
    print("Example 3: Bad sequence (off-targets high)")
    bad_predictions = np.array([0.3, 0.9, 0.8])  # muscle low, others high
    bad_score = loss_fn(bad_predictions)
    print(f"  Predictions: {bad_predictions}")
    print(f"  Score: {bad_score:.4f}")
    print(f"  (Negative score = bad sequence)")
