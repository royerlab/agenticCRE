"""
Agents Module

Autonomous biological agents for sequence design and data analysis.

This module provides agent classes that can reason about tasks and
autonomously select and execute tools to accomplish goals.

Available classes:
    - BiologicalAgent: Base agent class with tool calling capabilities
    - DesignAgent: Specialized agent for regulatory sequence design

Example:
    >>> from agenticcre.agents import DesignAgent
    >>>
    >>> # Create agent
    >>> agent = DesignAgent(organism='human')
    >>>
    >>> # Design enhancer
    >>> result = agent.design_enhancer(
    ...     target_task_names=['muscle'],
    ...     offtarget_task_names=['neuron', 'blood'],
    ...     task_name_to_idx={'muscle': 0, 'neuron': 1, 'blood': 2},
    ...     start_sequence='ATCG' * 50
    ... )
    >>>
    >>> print(f"Score improved by: {result['score_improvement']:.4f}")
"""

from agenticcre.agents.base_agent import BiologicalAgent
from agenticcre.agents.design_agent import DesignAgent
from agenticcre.agents.meta_agent import MetaAgent

__all__ = [
    "BiologicalAgent",
    "DesignAgent",
    "MetaAgent",
]
