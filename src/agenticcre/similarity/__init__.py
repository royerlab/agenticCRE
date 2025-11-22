"""
Similarity Module

Cell-type similarity computation from expression and accessibility profiles.
"""

from .similarity_computer import (
    CellTypeSimilarityComputer,
    compute_expression_similarity,
    save_similarity_matrix,
    load_similarity_matrix,
)

__all__ = [
    "CellTypeSimilarityComputer",
    "compute_expression_similarity",
    "save_similarity_matrix",
    "load_similarity_matrix",
]
