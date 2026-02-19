"""
Design Module

Objective functions for regulatory sequence design.

This module provides objective functions that can be used with gReLU's
optimization tools to design sequences with specific properties.

Note: We use "objective function" (not "loss function") because we are
optimizing DNA sequences, not training neural network weights.

Available classes:
    - SimpleLoss: Basic objective (maximize target, minimize off-targets)
    - SimilarityWeightedLoss: Objective with similarity-based off-target weighting
    - MultiTissueLoss: Objective for targeting multiple tissue groups with weights
    - TemporalSpecificityObjective: Joint optimization of celltype + temporal pattern

Available functions:
    - create_task_loss: Convenience function to create SimpleLoss from task names
    - create_similarity_weighted_loss: Create similarity-weighted objective with auto-loading
    - create_multi_tissue_loss: Create multi-tissue objective for complex targeting
    - create_temporal_objective: Create temporal specificity objective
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

    >>> # Temporal specificity (celltype + temporal pattern)
    >>> from agenticcre.design import create_temporal_objective
    >>> obj = create_temporal_objective(
    ...     target_celltype="myotome",
    ...     timepoints=["16hpf", "19hpf", "24hpf"],
    ...     pattern="increasing",
    ... )
    >>> score = obj(predictions)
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
from agenticcre.design.temporal_objective import (
    TemporalSpecificityObjective,
    TemporalPattern,
    PatternConfig,
    create_temporal_objective,
)

__all__ = [
    # Simple objective
    "SimpleLoss",
    "create_task_loss",
    # Similarity-weighted objective
    "SimilarityWeightedLoss",
    "create_similarity_weighted_loss",
    "load_similarity_data",
    # Multi-tissue objective
    "MultiTissueLoss",
    "create_multi_tissue_loss",
    "load_tissue_data",
    # Temporal specificity objective
    "TemporalSpecificityObjective",
    "TemporalPattern",
    "PatternConfig",
    "create_temporal_objective",
]
