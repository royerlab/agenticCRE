"""
Design Module

Loss functions and optimization strategies for regulatory sequence design.

This module provides objective functions that can be used with gReLU's
optimization tools to design sequences with specific properties.

Available classes:
    - SimpleLoss: Basic loss function (maximize target, minimize off-targets)

Available functions:
    - create_task_loss: Convenience function to create loss from task names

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
"""

from agenticcre.design.simple_loss import SimpleLoss, create_task_loss

__all__ = [
    "SimpleLoss",
    "create_task_loss",
]
