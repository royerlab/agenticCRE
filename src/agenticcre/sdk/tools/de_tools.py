"""
Differential Expression Analysis Tools for Claude Agent SDK Integration.

This module provides tools for computing differentially expressed genes
from single-cell atlases. It wraps the existing profile_computer module
with a clean API suitable for agent tool calling.

Key functions:
- de_analysis: Compute DE genes for a target celltype
- de_analysis_schema: Anthropic API schema for the tool

Usage:
    from agenticcre.sdk.tools.de_tools import de_analysis, DE_TOOL_SCHEMAS

    # Compute DE genes for myotome
    result = de_analysis(
        celltype="myotome",
        timepoint="16hpf",
        top_n=10
    )
    print(result["genes"])  # ['myod1', 'myog', ...]
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from agenticcre.data import paths


def _get_atlas_path(atlas_name: str = "zebrahub") -> str:
    """Get atlas path from environment or default."""
    env_key = f"{atlas_name.upper()}_ATLAS_PATH"
    default = paths.resolve("zebrahub_master") if atlas_name in {"zebrahub", "zebrahub_rna"} else None
    return os.environ.get(env_key) or default or ""


def _load_atlas(atlas_path: Optional[str] = None):
    """
    Load single-cell atlas data.

    Args:
        atlas_path: Path to atlas H5AD file. If None, uses default Zebrahub.

    Returns:
        AnnData object with single-cell data
    """
    try:
        import anndata as ad
    except ImportError:
        raise ImportError("anndata required. Install with: pip install anndata")

    if atlas_path is None:
        atlas_path = _get_atlas_path("zebrahub")
        if not atlas_path or not Path(atlas_path).is_file():
            # Alternative defaults are allowed only during default discovery.
            atlas_path = _get_atlas_path("zebrahub_rna")
    elif not atlas_path or not Path(atlas_path).is_file():
        raise FileNotFoundError(
            f"Explicit atlas_path is not an existing file: {atlas_path!r}. "
            "No default atlas was substituted."
        )

    if not atlas_path or not Path(atlas_path).is_file():
        raise FileNotFoundError(
            f"Atlas file not found at {atlas_path}. "
            "Please set ZEBRAHUB_ATLAS_PATH environment variable or provide atlas_path."
        )

    return ad.read_h5ad(atlas_path)


def de_analysis(
    celltype: str,
    timepoint: str = "16hpf",
    atlas_path: Optional[str] = None,
    top_n: int = 10,
    method: str = "wilcoxon",
    min_fold_change: float = 1.5,
    celltype_col: str = "celltype",
    timepoint_col: str = "timepoint",
) -> Dict[str, Any]:
    """
    Compute differentially expressed genes for a target cell type.

    This function identifies genes that are significantly upregulated in the
    target cell type compared to all other cell types at the same timepoint.

    Args:
        celltype: Target cell type name (e.g., 'myotome', 'neural_crest').
            Literal exact labels take priority; case-insensitive exact or substring
            matches must identify a unique label.
        timepoint: Developmental timepoint (e.g., '16hpf', '24hpf')
        atlas_path: Path to single-cell atlas H5AD file. If None, uses default.
        top_n: Number of top DE genes to return (default: 10)
        method: Statistical test method ('wilcoxon', 't-test', 'logreg')
        min_fold_change: Minimum log2 fold change threshold (default: 1.5)
        celltype_col: Column name for cell type annotations
        timepoint_col: Column name for timepoint annotations

    Returns:
        Dict with:
            - genes: List of top DE gene names
            - log_fold_changes: List of log2 fold changes
            - pvalues: List of p-values
            - pvalues_adj: List of adjusted p-values
            - celltype: Target celltype queried
            - timepoint: Timepoint queried
            - n_cells_target: Number of cells in target group
            - n_cells_background: Number of cells in background
            - method: Statistical method used
        Ambiguous queries return an error with sorted matching_celltypes; retry
        with an exact label from that list.

    Example:
        >>> result = de_analysis("myotome", "16hpf", top_n=10)
        >>> print(result["genes"])
        ['myod1', 'myog', 'myhz2', ...]
    """
    try:
        import scanpy as sc
    except ImportError:
        raise ImportError("scanpy required for DE analysis. Install with: pip install scanpy")

    # Load atlas
    adata = _load_atlas(atlas_path)

    # Filter to timepoint
    if timepoint_col in adata.obs.columns:
        timepoint_mask = adata.obs[timepoint_col] == timepoint
        adata_timepoint = adata[timepoint_mask].copy()
        if adata_timepoint.n_obs == 0:
            return {
                "error": f"No cells found for timepoint '{timepoint}'",
                "available_timepoints": sorted(adata.obs[timepoint_col].unique().tolist()),
                "celltype": celltype,
                "timepoint": timepoint,
            }
    else:
        # No timepoint filtering if column doesn't exist
        adata_timepoint = adata

    # Check if celltype exists
    if celltype_col not in adata_timepoint.obs.columns:
        return {
            "error": f"Cell type column '{celltype_col}' not found in atlas",
            "available_columns": list(adata_timepoint.obs.columns),
            "celltype": celltype,
            "timepoint": timepoint,
        }

    available_celltypes = adata_timepoint.obs[celltype_col].unique().tolist()

    # Check for exact or partial match
    matching_celltypes = [ct for ct in available_celltypes if celltype.lower() in ct.lower()]
    if len(matching_celltypes) == 0:
        return {
            "error": f"Cell type '{celltype}' not found at {timepoint}",
            "available_celltypes": sorted(available_celltypes),
            "celltype": celltype,
            "timepoint": timepoint,
        }

    # Literal labels are authoritative, including labels differing only by case.
    if celltype in matching_celltypes:
        target_celltype = celltype
    else:
        exact_matches = [ct for ct in matching_celltypes if ct.lower() == celltype.lower()]
        candidates = exact_matches or matching_celltypes
        if len(candidates) > 1:
            return {
                "error": (
                    f"Cell type '{celltype}' is ambiguous at {timepoint}. "
                    "Retry with an exact label from matching_celltypes."
                ),
                "matching_celltypes": sorted(candidates),
                "celltype": celltype,
                "timepoint": timepoint,
            }
        target_celltype = candidates[0]

    # Count cells
    target_mask = adata_timepoint.obs[celltype_col] == target_celltype
    n_cells_target = int(target_mask.sum())
    n_cells_background = int((~target_mask).sum())

    if n_cells_target < 10:
        return {
            "error": f"Too few cells ({n_cells_target}) for DE analysis. Need at least 10.",
            "celltype": target_celltype,
            "timepoint": timepoint,
            "n_cells_target": n_cells_target,
        }

    # Run DE analysis using scanpy
    try:
        sc.tl.rank_genes_groups(
            adata_timepoint,
            groupby=celltype_col,
            groups=[target_celltype],
            reference="rest",
            method=method,
            n_genes=top_n * 2,  # Get more than needed for filtering
        )

        # Extract results
        de_results = sc.get.rank_genes_groups_df(adata_timepoint, group=target_celltype)

        # Filter by fold change
        de_results = de_results[de_results["logfoldchanges"] >= np.log2(min_fold_change)]

        # Take top N
        de_results = de_results.head(top_n)

        return {
            "genes": de_results["names"].tolist(),
            "log_fold_changes": de_results["logfoldchanges"].tolist(),
            "pvalues": de_results["pvals"].tolist(),
            "pvalues_adj": de_results["pvals_adj"].tolist(),
            "celltype": target_celltype,
            "timepoint": timepoint,
            "n_cells_target": n_cells_target,
            "n_cells_background": n_cells_background,
            "method": method,
            "n_genes_returned": len(de_results),
        }

    except Exception as e:
        return {
            "error": f"DE analysis failed: {str(e)}",
            "celltype": target_celltype,
            "timepoint": timepoint,
            "n_cells_target": n_cells_target,
        }


def list_available_celltypes(
    timepoint: str = "16hpf",
    atlas_path: Optional[str] = None,
    celltype_col: str = "celltype",
    timepoint_col: str = "timepoint",
) -> Dict[str, Any]:
    """
    List available cell types at a given timepoint.

    Args:
        timepoint: Developmental timepoint to query
        atlas_path: Path to atlas H5AD file
        celltype_col: Column name for cell type annotations
        timepoint_col: Column name for timepoint annotations

    Returns:
        Dict with:
            - celltypes: List of available cell types
            - count: Number of cell types
            - timepoint: Timepoint queried
            - cell_counts: Dict mapping celltype to cell count
    """
    adata = _load_atlas(atlas_path)

    # Filter to timepoint
    if timepoint_col in adata.obs.columns:
        timepoint_mask = adata.obs[timepoint_col] == timepoint
        adata_timepoint = adata[timepoint_mask].copy()
    else:
        adata_timepoint = adata

    if celltype_col not in adata_timepoint.obs.columns:
        return {
            "error": f"Cell type column '{celltype_col}' not found",
            "available_columns": list(adata_timepoint.obs.columns),
        }

    # Get cell type counts
    celltype_counts = adata_timepoint.obs[celltype_col].value_counts()
    celltypes = sorted(celltype_counts.index.tolist())

    return {
        "celltypes": celltypes,
        "count": len(celltypes),
        "timepoint": timepoint,
        "cell_counts": celltype_counts.to_dict(),
    }


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

DE_TOOL_SCHEMAS = [
    {
        "name": "de_analysis",
        "description": (
            "Compute differentially expressed genes for a target cell type compared "
            "to all other cell types at the same developmental timepoint. Uses scanpy's "
            "rank_genes_groups with Wilcoxon test by default. Returns top N genes with "
            "log fold changes and p-values."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "celltype": {
                    "type": "string",
                    "description": "Target cell type name (e.g., 'myotome', 'neural_crest', 'notochord')"
                },
                "timepoint": {
                    "type": "string",
                    "description": "Developmental timepoint (e.g., '16hpf', '24hpf')",
                    "default": "16hpf"
                },
                "top_n": {
                    "type": "integer",
                    "description": "Number of top DE genes to return",
                    "default": 10
                },
                "method": {
                    "type": "string",
                    "description": "Statistical test method",
                    "enum": ["wilcoxon", "t-test", "logreg"],
                    "default": "wilcoxon"
                },
                "min_fold_change": {
                    "type": "number",
                    "description": "Minimum fold change threshold",
                    "default": 1.5
                }
            },
            "required": ["celltype"]
        }
    },
    {
        "name": "list_available_celltypes",
        "description": (
            "List all available cell types at a given developmental timepoint in the "
            "single-cell atlas. Useful for discovering what cell types can be queried "
            "for differential expression analysis."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "timepoint": {
                    "type": "string",
                    "description": "Developmental timepoint (e.g., '16hpf', '24hpf')",
                    "default": "16hpf"
                }
            },
            "required": []
        }
    }
]


# =============================================================================
# TOOL DISPATCHER
# =============================================================================

DE_TOOL_FUNCTIONS = {
    "de_analysis": de_analysis,
    "list_available_celltypes": list_available_celltypes,
}


def handle_de_tool_call(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """
    Dispatch a DE tool call to the appropriate function.

    Args:
        tool_name: Name of the tool to call
        tool_input: Dictionary of tool input parameters

    Returns:
        Tool result as a dictionary
    """
    if tool_name not in DE_TOOL_FUNCTIONS:
        raise ValueError(
            f"Unknown DE tool: {tool_name}. "
            f"Available tools: {list(DE_TOOL_FUNCTIONS.keys())}"
        )

    try:
        return DE_TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }
