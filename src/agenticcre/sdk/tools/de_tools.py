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
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from agenticcre import paths as artifact_paths
from agenticcre.data import paths


# Logical atlas name -> (data_manifest.yaml artifact, agenticcre.data.paths key,
# environment variables). The two entries MUST name DIFFERENT artifacts. The
# fallback in _resolve_atlas_path() moves from "zebrahub" to "zebrahub_rna", and
# a fallback that re-resolves the same key can never succeed -- which is what
# the old lookup did, resolving paths.resolve("zebrahub_master") for both.
#
# Each environment variable appears under exactly ONE entry. ZEBRAHUB_RNA_ATLAS_PATH
# is deliberately absent: data/paths.py maps it to the key 'zebrahub_rna', so
# offering it for 'zebrahub' too would point one name at two different files.
_ATLAS_SOURCES: Dict[str, Tuple[str, str, Tuple[str, ...]]] = {
    "zebrahub": (
        "zebrahub_rna_master",
        "zebrahub_master",
        ("ZEBRAHUB_ATLAS_PATH", "AGENTICCRE_ZEBRAHUB_MASTER"),
    ),
    "zebrahub_rna": (
        "zebrahub_rna_for_decima",
        "zebrahub_rna",
        ("AGENTICCRE_ZEBRAHUB_RNA",),
    ),
}

# HAZARD (latent): the 'zebrahub_rna' entry names a DIFFERENT atlas from
# 'zebrahub', so the fallback can load a biologically different file. The
# mitigation is that de_analysis() and list_available_celltypes() return the
# resolved atlas_path, so the caller can see which file answered.


def _atlas_candidates(atlas_name: str = "zebrahub") -> List[str]:
    """Every path ``atlas_name`` could live at, in precedence order.

    Environment variables, then the ``configs/paths.yaml`` key read by
    ``agenticcre.data.paths``, then the ``data_manifest.yaml`` artifact.
    ``agenticcre.data.paths`` reaches the manifest's fetch-data CACHE only (its
    ``MANIFEST_BRIDGE`` is cache-only on purpose), so without this last step the
    manifest's ``legacy_default`` -- the only copy that exists on the lab
    filesystem -- stays unreachable from this module.
    """
    manifest_name, path_key, env_keys = _ATLAS_SOURCES.get(
        atlas_name, ("", atlas_name, ())
    )
    candidates: List[str] = []
    for env_key in env_keys:
        val = os.environ.get(env_key)
        if val:
            candidates.append(val)
    try:
        val = paths.resolve(path_key)
    except KeyError:
        val = None
    if val:
        candidates.append(str(val))
    if manifest_name:
        hit = artifact_paths.resolve(manifest_name, env_vars=env_keys)
        if hit:
            candidates.append(str(hit))
    deduped: List[str] = []
    for cand in candidates:
        if cand not in deduped:
            deduped.append(cand)
    return deduped


def _get_atlas_path(atlas_name: str = "zebrahub") -> str:
    """First configured path for ``atlas_name`` that is a file on disk.

    Returns the first configured path when none is, and ``""`` when nothing is
    configured at all. Never returns ``None``: ``Path(None)`` raises a bare
    ``TypeError`` that hides the actionable message built by
    ``_atlas_not_found_message()``.
    """
    candidates = _atlas_candidates(atlas_name)
    for cand in candidates:
        if Path(cand).is_file():
            return cand
    return candidates[0] if candidates else ""


def _missing_override(env_keys: Tuple[str, ...]) -> Optional[Tuple[str, str]]:
    """An override among ``env_keys`` that is set and names no file, or None.

    Scoped to the keys of ONE ``_ATLAS_SOURCES`` entry on purpose. Scanning
    every entry's keys at once made a stale ``$AGENTICCRE_ZEBRAHUB_RNA`` -- which
    can only ever serve the ``zebrahub_rna`` fallback -- refuse a ``zebrahub``
    path that existed and was correct.

    Scoped once more, WITHIN the entry: an entry's keys are ranked, and
    ``_atlas_candidates`` takes the first one that is a file. So a broken
    lower-ranked variable must not veto a higher-ranked one that works, for the
    same reason. This returns a variable to refuse on only when NO set variable
    in the entry names a file. The refusal itself is kept: an entry whose
    operator pointed it at a missing file still fails loud rather than loading
    another atlas in its place.
    """
    set_values = [
        (env_key, os.environ.get(env_key) or "")
        for env_key in env_keys
        if os.environ.get(env_key)
    ]
    if not set_values:
        return None
    if any(Path(value).is_file() for _key, value in set_values):
        return None
    return set_values[0]


def _atlas_not_found_message(
    requested: Optional[str] = None,
    missing_override: Optional[Tuple[str, str]] = None,
) -> str:
    """Name every path and every override that was tried, so the caller can fix it."""
    parts = ["Atlas file not found."]
    if missing_override:
        env_key, value = missing_override
        parts.append(
            f"${env_key} is set to '{value}', which is not a file. Refusing to load a "
            "different atlas in its place: correct or unset that variable."
        )
    # `is not None`, not truthiness: ``_load_atlas("")`` is an explicit empty
    # path, and it is refused. Under a truthy test that refusal printed a
    # message naming only the defaults, so it read as "nothing is configured"
    # rather than "the path you passed is not a file".
    if requested is not None:
        # Wording pinned by tests/unit/test_data_capabilities.py, which asserts
        # that an explicit path is refused by name and no default is put in its
        # place. The detail below is additional, not a replacement.
        parts.append(
            f"Explicit atlas_path is not an existing file: {requested!r}. "
            "No default atlas was substituted."
        )
    for name, (manifest_name, path_key, env_keys) in _ATLAS_SOURCES.items():
        tried = _atlas_candidates(name) or ["<nothing configured>"]
        parts.append(
            f"Tried for '{name}': {tried} "
            f"(env {list(env_keys)}; configs/paths.yaml key '{path_key}'; "
            f"data_manifest.yaml artifact '{manifest_name}')."
        )
    parts.append(
        "To fix, do ONE of: pass atlas_path=<file.h5ad> to this tool; add the key to "
        "this worktree's configs/paths.yaml; run `agenticcre fetch-data --artifact "
        "zebrahub_rna_master`; or set one of the environment variables above BEFORE "
        "the process that serves this tool starts -- an export in another shell does "
        "not reach the running server. Do not create files or symlinks inside a shared "
        "data directory to satisfy this error."
    )
    return " ".join(parts)


def _resolve_atlas_path(atlas_path: Optional[str] = None) -> str:
    """The atlas file to read, or ``FileNotFoundError`` naming what was tried.

    Substitutes nothing silently: an explicit ``atlas_path`` that is not a file,
    or an environment override that is not, is an error. Loading the manifest's
    legacy default instead would hand the caller genes from a different atlas
    with no signal that it happened.
    """
    if atlas_path is not None:
        if not Path(atlas_path).is_file():
            raise FileNotFoundError(_atlas_not_found_message(requested=str(atlas_path)))
        return str(atlas_path)

    # Walk the entries in precedence order, checking each entry's OWN overrides
    # as its turn comes. An entry explicitly pointed at a missing file still
    # fails loud; an entry never reached cannot veto one that resolved.
    for name, (_manifest_name, _path_key, env_keys) in _ATLAS_SOURCES.items():
        missing = _missing_override(env_keys)
        if missing:
            raise FileNotFoundError(_atlas_not_found_message(missing_override=missing))
        candidate = _get_atlas_path(name)
        if candidate and Path(candidate).is_file():
            return candidate

    raise FileNotFoundError(_atlas_not_found_message())


# Snapshot of the resolved default per atlas, taken at import time. Kept for
# backwards compatibility; _get_atlas_path() re-resolves on every call, so an
# environment variable set after import still takes effect.
DEFAULT_ATLAS_PATHS = {name: _get_atlas_path(name) for name in _ATLAS_SOURCES}


def _load_atlas(atlas_path: Optional[str] = None):
    """
    Load single-cell atlas data.

    Args:
        atlas_path: Path to atlas H5AD file. If None, resolves the default
            Zebrahub atlas. A path that is not an existing file raises instead
            of being replaced by another atlas.

    Returns:
        AnnData object with single-cell data
    """
    try:
        import anndata as ad
    except ImportError:
        raise ImportError("anndata required. Install with: pip install anndata")

    return ad.read_h5ad(_resolve_atlas_path(atlas_path))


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
        min_fold_change: Minimum fold change as a linear ratio (default: 1.5)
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

    # Resolve once so every return below can name the file it read. Without
    # this an operator cannot tell which atlas produced a gene list.
    atlas_path = _resolve_atlas_path(atlas_path)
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
                "atlas_path": atlas_path,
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
            "atlas_path": atlas_path,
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
            "atlas_path": atlas_path,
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
                "atlas_path": atlas_path,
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
            "atlas_path": atlas_path,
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
            "atlas_path": atlas_path,
        }

    except Exception as e:
        return {
            "error": f"DE analysis failed: {str(e)}",
            "celltype": target_celltype,
            "timepoint": timepoint,
            "n_cells_target": n_cells_target,
            "atlas_path": atlas_path,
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
    atlas_path = _resolve_atlas_path(atlas_path)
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
            "atlas_path": atlas_path,
        }

    # Get cell type counts
    celltype_counts = adata_timepoint.obs[celltype_col].value_counts()
    celltypes = sorted(celltype_counts.index.tolist())

    return {
        "celltypes": celltypes,
        "count": len(celltypes),
        "timepoint": timepoint,
        "cell_counts": celltype_counts.to_dict(),
        "atlas_path": atlas_path,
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
