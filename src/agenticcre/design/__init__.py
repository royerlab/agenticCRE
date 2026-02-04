"""
Design Module

Loss functions and optimization strategies for regulatory sequence design.

This module provides objective functions that can be used with gReLU's
optimization tools to design sequences with specific properties.

Available classes:
    - SimpleLoss: Basic loss function (maximize target, minimize off-targets)
    - SimilarityWeightedLoss: Loss function with similarity-based off-target weighting
    - MultiTissueLoss: Loss function for targeting multiple tissue groups with weights

Available functions:
    - create_task_loss: Convenience function to create SimpleLoss from task names
    - create_similarity_weighted_loss: Create similarity-weighted loss with auto-loading
    - create_multi_tissue_loss: Create multi-tissue loss for complex targeting
    - load_tissue_data: Load tissue group definitions and task mappings

Example:
    >>> from agenticcre.design import create_task_loss
    >>>
    >>> loss_fn = create_task_loss(
    ...     target_task_names=['muscle'],
    ...     offtarget_task_names=['neuron', 'blood'],
    ...     task_name_to_idx={'muscle': 0, 'neuron': 1, 'blood': 2}
    ... )
    >>>
    >>> import numpy as np
    >>> predictions = np.array([0.8, 0.2, 0.1])
    >>> score = loss_fn(predictions)

    >>> # Multi-tissue targeting
    >>> from agenticcre.design import MultiTissueLoss
    >>> loss = MultiTissueLoss(
    ...     target_tissues={"skeletal_muscle": 1.0, "cardiac": 0.5},
    ...     timepoint_filter="16hpf",
    ... )
    >>> score = loss(predictions)
"""

from agenticcre.design.simple_loss import SimpleLoss, create_task_loss
from agenticcre.design.similarity_weighted_loss import (
    SimilarityWeightedLoss,
    create_similarity_weighted_loss,
    load_similarity_data,
)
from agenticcre.design.multi_tissue_loss import (
    MultiTissueLoss,
    create_multi_tissue_loss,
    load_tissue_data,
)

__all__ = [
    # Simple loss
    "SimpleLoss",
    "create_task_loss",
    # Similarity-weighted loss
    "SimilarityWeightedLoss",
    "create_similarity_weighted_loss",
    "load_similarity_data",
    # Multi-tissue loss
    "MultiTissueLoss",
    "create_multi_tissue_loss",
    "load_tissue_data",
]
