"""
Data Module

Atlas loading, filtering, and profile computation for single-cell data.

Exports are resolved lazily to avoid importing heavy optional dependencies
(e.g. SciPy/scanpy stack used by profile computation) when callers only need a
lightweight data helper such as ``agenticcre.data.mammalian_atlases``.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

_ATLAS_EXPORTS = {
    "load_atlas",
    "validate_atlas",
    "filter_by_celltype",
    "filter_by_stage",
    "filter_by_tissue",
    "get_metadata_summary",
    "subset_highly_variable_genes",
    "save_atlas",
}

_PROFILE_EXPORTS = {
    "compute_expression_profiles",
    "compute_temporal_profiles",
    "compute_pairwise_profiles",
    "compute_differential_genes",
    "compute_accessibility_profiles",
    "compute_profile_statistics",
    "normalize_profiles",
    "validate_profiles",
    "save_profiles",
    "load_profiles",
}

__all__ = [
    # Atlas operations
    "load_atlas",
    "validate_atlas",
    "filter_by_celltype",
    "filter_by_stage",
    "filter_by_tissue",
    "get_metadata_summary",
    "subset_highly_variable_genes",
    "save_atlas",
    # Profile operations
    "compute_expression_profiles",
    "compute_temporal_profiles",
    "compute_pairwise_profiles",
    "compute_differential_genes",
    "compute_accessibility_profiles",
    "compute_profile_statistics",
    "normalize_profiles",
    "validate_profiles",
    "save_profiles",
    "load_profiles",
]


def __getattr__(name: str) -> Any:
    """Lazily resolve public data-module exports."""
    if name in _ATLAS_EXPORTS:
        module = import_module("agenticcre.data.atlas_loader")
        value = getattr(module, name)
        globals()[name] = value
        return value
    if name in _PROFILE_EXPORTS:
        module = import_module("agenticcre.data.profile_computer")
        value = getattr(module, name)
        globals()[name] = value
        return value
    raise AttributeError(f"module 'agenticcre.data' has no attribute {name!r}")
