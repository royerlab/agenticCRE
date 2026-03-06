"""
Reusable utilities for gene exploration and CRE design workflows.

Public API:
    GeneTarget          - Configuration for a gene exploration run
    ExplorationResult   - Full result of explore_target()
    explore_target      - Run the exploration workflow
    lookup_target_celltype - Auto-detect cell type from gene name
    plot_activity_profile  - Bar chart of per-task predictions (lazy import)
"""

from agenticcre.utils.explore import (
    ExplorationResult,
    GeneTarget,
    Seed,
    TileResult,
    TilingResult,
    explore_target,
    generate_seeds,
    tile_and_score,
    tile_sequence,
)
from agenticcre.utils.gene_lookup import lookup_target_celltype


def __getattr__(name: str):
    """Lazy import for plotting (requires matplotlib)."""
    if name == "plot_activity_profile":
        from agenticcre.utils.plotting import plot_activity_profile
        return plot_activity_profile
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "GeneTarget",
    "ExplorationResult",
    "Seed",
    "TileResult",
    "TilingResult",
    "explore_target",
    "generate_seeds",
    "tile_and_score",
    "tile_sequence",
    "lookup_target_celltype",
    "plot_activity_profile",
]
