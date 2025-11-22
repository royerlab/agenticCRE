"""
Data Module

Atlas loading, filtering, and profile computation for single-cell data.
"""

from .atlas_loader import (
    load_atlas,
    validate_atlas,
    filter_by_celltype,
    filter_by_stage,
    filter_by_tissue,
    get_metadata_summary,
    subset_highly_variable_genes,
    save_atlas,
)

from .profile_computer import (
    compute_expression_profiles,
    compute_temporal_profiles,
    compute_pairwise_profiles,
    compute_differential_genes,
    compute_accessibility_profiles,
    compute_profile_statistics,
    normalize_profiles,
    validate_profiles,
    save_profiles,
    load_profiles,
)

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
