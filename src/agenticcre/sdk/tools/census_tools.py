"""
Census Tool Wrappers for Claude Agent SDK Integration.

Agent-facing wrappers around `agenticcre.tools.census_tools.CensusTools` for
human + mouse celltype discovery, expression validation, and DE-gene
analysis against the CZ CELLxGENE Census atlas.

Three tools:

- `census_browse(organism, tissue, cell_type, contains, top_n)` — single tool,
  four modes (atlas-wide / tissue-only / celltype-only / both). Always
  returns a `guidance` string the orchestrator can use to decide whether
  to ask the user a clarifying question.
- `census_validate_expression(gene_ids, target_celltype, organism, tissue)`
  — population-level mean and variance for a gene list in a target celltype.
- `census_de_genes(target_celltype, organism, off_target_celltypes, ...)`
  — Wilcoxon top-N marker genes for the target vs off-targets, via scanpy.

See `docs/reference/census-doc.md` for the API reference.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Union

# Module-level singleton (one CensusTools per (process, version))
_tools_instance: Optional[Any] = None


def get_census_tools_instance(census_version: Optional[str] = None) -> Any:
    """Get or create the CensusTools singleton."""
    global _tools_instance
    if _tools_instance is None or (
        census_version is not None and _tools_instance.census_version != census_version
    ):
        from agenticcre.tools.census_tools import CensusTools

        _tools_instance = CensusTools(census_version=census_version)
    return _tools_instance


def reset_census_tools_instance():
    """Reset the singleton (useful for testing)."""
    global _tools_instance
    _tools_instance = None


# =============================================================================
# TOOL FUNCTIONS
# =============================================================================

def census_browse(
    organism: str = "human",
    tissue: Optional[str] = None,
    cell_type: Optional[str] = None,
    contains: Optional[str] = None,
    top_n: int = 30,
    use_tissue_general: bool = True,
    census_version: Optional[str] = None,
) -> Dict[str, Any]:
    """Browse celltypes / tissues in CZ CELLxGENE Census via a tissue × celltype
    crosstab. Single tool, four usage modes:

    - `tissue` only → ranked celltypes in that tissue (agent should ask the
      user which to target if multiple)
    - `cell_type` only → tissues containing that celltype, with the dominant
      tissue and its fraction (agent can auto-proceed if dominance > 70%)
    - both → joint cell count + plausibility flag (warn if rare)
    - neither → atlas-wide top celltypes (optionally filtered by `contains`)

    Always filters on `is_primary_data == True` to dedupe cells reused
    across datasets. ~1s for a typical query.

    Args:
        organism: "human" or "mouse".
        tissue: optional tissue name (e.g., "lung", "liver").
        cell_type: optional celltype name (e.g., "hepatocyte").
        contains: optional case-insensitive substring on celltype labels.
        top_n: cap on rows returned (default 30).
        use_tissue_general: True → use coarse `tissue_general` column;
            False → use fine `tissue` column. Default True.
        census_version: optional Census LTS version pin.

    Returns:
        Mode-dependent dict; the `mode` key is always set to one of
        `"atlas_wide" | "celltypes_in_tissue" | "tissues_for_celltype" | "joint"`.
        All modes include a `guidance` string that the orchestrator should
        use to decide whether to AskUserQuestion or proceed.
    """
    tools = get_census_tools_instance(census_version=census_version)
    try:
        return tools.browse_celltypes(
            organism=organism,
            tissue=tissue,
            cell_type=cell_type,
            contains=contains,
            top_n=top_n,
            use_tissue_general=use_tissue_general,
        )
    except ValueError as e:
        # Input-validation error (e.g., unsupported organism)
        return {
            "error": "Invalid input to census_browse",
            "details": str(e),
        }
    except Exception as e:
        # Network / Census-side failure
        return {
            "error": "census_browse failed",
            "details": str(e),
            "suggestion": (
                "Verify outbound HPC network access (Census streams from S3) "
                "and that AGENTICCRE_CENSUS_VERSION points to a valid LTS "
                "release (e.g., '2025-11-08')."
            ),
        }


# Backwards-compat alias for any caller that already imported the old name
census_search_celltypes = census_browse


def census_validate_expression(
    gene_ids: List[str],
    target_celltype: str,
    organism: str = "human",
    tissue: Optional[str] = None,
    use_tissue_general: bool = True,
    census_version: Optional[str] = None,
    max_cells: int = 100_000,
    seed: int = 0,
) -> Dict[str, Any]:
    """Look up population mean/variance for a list of Ensembl gene IDs in a
    target celltype (and optionally a target tissue).

    Use to sanity-check a designed sequence: after grelu_optimize produces a
    putative enhancer, look up the marker genes' population expression in
    the target celltype to confirm the biological premise.

    Args:
        gene_ids: list of Ensembl IDs (`ENSG…` for human, `ENSMUSG…` for mouse).
            Symbols are NOT accepted.
        target_celltype: exact celltype label.
        organism: "human" or "mouse".
        tissue: optional tissue restriction (e.g., "liver").
        use_tissue_general: True → coarse `tissue_general`; False → fine.
        census_version: optional LTS version pin.
        max_cells: uniform cell sample cap (>=2); no relative-error guarantee.
        seed: nonnegative deterministic sampling seed.

    Returns: dict with organism, target_celltype, tissue, n_cells,
        n_genes_requested, n_genes_found, genes (list of dicts with
        feature_id/feature_name/mean/variance, sorted by mean desc),
        missing_gene_ids, guidance, census_version.
    """
    tools = get_census_tools_instance(census_version=census_version)
    try:
        return tools.validate_expression(
            gene_ids=gene_ids,
            target_celltype=target_celltype,
            organism=organism,
            tissue=tissue,
            use_tissue_general=use_tissue_general,
            max_cells=max_cells,
            seed=seed,
        )
    except ValueError as e:
        return {"error": "Invalid input to census_validate_expression", "details": str(e)}
    except Exception as e:
        return {
            "error": "census_validate_expression failed",
            "details": str(e),
            "suggestion": (
                "Verify outbound HPC network access (Census streams from S3); "
                "confirm gene_ids are Ensembl IDs (not symbols); confirm "
                "celltype label exists via census_browse."
            ),
        }


def census_de_genes(
    target_celltype: str,
    organism: str = "human",
    off_target_celltypes: Optional[List[str]] = None,
    tissue: Optional[str] = None,
    n_genes: int = 50,
    max_cells: int = 50000,
    use_tissue_general: bool = True,
    seed: int = 0,
    census_version: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute Wilcoxon top-N differentially-expressed genes for a target
    celltype vs off-targets, via scanpy on a Census-fetched AnnData.

    Output drives endogenous-seed selection: the top markers' promoters are
    high-quality candidate ISM seeds for cell-type-specific enhancer design.

    Args:
        target_celltype: exact celltype label.
        organism: "human" or "mouse".
        off_target_celltypes: list of celltypes to compare against. If None,
            target is compared vs every other celltype in the resulting
            AnnData ("rest" strategy).
        tissue: optional tissue restriction.
        n_genes: top-N to return (default 50).
        max_cells: subsample cap to keep DE tractable (default 50,000).
        use_tissue_general: coarse vs fine tissue column.
        seed: subsampling random seed.
        census_version: optional LTS version pin.

    Returns: dict with organism, target_celltype, off_target_celltypes,
        tissue, method, n_cells_used, n_cells_target, n_cells_off,
        subsampled, max_cells, top_genes (list of dicts with feature_id,
        feature_name, score, log2fc, pval, adj_pval, rank), guidance,
        census_version.

    Performance: ~30-90s for max_cells=50,000; ~10s for max_cells=5,000.
    """
    tools = get_census_tools_instance(census_version=census_version)
    try:
        return tools.de_genes(
            target_celltype=target_celltype,
            organism=organism,
            off_target_celltypes=off_target_celltypes,
            tissue=tissue,
            n_genes=n_genes,
            max_cells=max_cells,
            use_tissue_general=use_tissue_general,
            seed=seed,
        )
    except ValueError as e:
        return {"error": "Invalid input to census_de_genes", "details": str(e)}
    except Exception as e:
        return {
            "error": "census_de_genes failed",
            "details": str(e),
            "suggestion": (
                "Verify outbound HPC network access; confirm celltype labels "
                "via census_browse; if memory error, reduce max_cells."
            ),
        }


# =============================================================================
# TOOL SCHEMAS (Anthropic API format)
# =============================================================================

CENSUS_TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
        "name": "census_browse",
        "description": (
            "Browse celltypes and tissues in the CZ CELLxGENE Census atlas "
            "(~125M+ human + mouse scRNA-seq cells). Single tool, four modes:\n"
            "- pass `tissue` only → ranked celltypes in that tissue\n"
            "- pass `cell_type` only → tissues containing that celltype + the "
            "dominant tissue's fraction (use it to decide if a clarifying "
            "question is needed)\n"
            "- pass both → joint cell count + biological-plausibility flag\n"
            "- pass neither (optionally `contains`) → atlas-wide top celltypes\n"
            "Use this BEFORE grelu_optimize/grelu_predict to pick a real "
            "celltype label and tissue context. Always returns a `guidance` "
            "string telling you whether to ask the user a clarifying question."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "organism": {
                    "type": "string",
                    "enum": ["human", "mouse"],
                    "default": "human",
                },
                "tissue": {
                    "type": "string",
                    "description": (
                        "Tissue name (e.g., 'lung', 'liver', 'brain'). Filters "
                        "cells by `tissue_general` (coarse) by default; pass "
                        "use_tissue_general=false to filter by `tissue` (fine)."
                    ),
                },
                "cell_type": {
                    "type": "string",
                    "description": (
                        "Exact celltype label (e.g., 'hepatocyte', 'T cell'). "
                        "Use census_browse with no filters first to discover "
                        "the right label."
                    ),
                },
                "contains": {
                    "type": "string",
                    "description": (
                        "Case-insensitive substring on celltype labels."
                    ),
                },
                "top_n": {
                    "type": "integer",
                    "default": 30,
                    "description": "Cap on returned rows.",
                },
                "use_tissue_general": {
                    "type": "boolean",
                    "default": True,
                    "description": (
                        "True → coarse tissue grouping (recommended). "
                        "False → fine-grained anatomical site."
                    ),
                },
            },
            "required": [],
        },
    },
    {
        "name": "census_validate_expression",
        "description": (
            "Look up population-level mean and variance for a list of "
            "Ensembl gene IDs in a target celltype (and optionally tissue) "
            "from CZ CELLxGENE Census. Use AFTER grelu_optimize to "
            "sanity-check that the marker genes near a designed sequence "
            "are actually expressed in the target celltype. Always uses "
            "Ensembl IDs — symbols are not accepted. Costs ~15s per query."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "max_cells": {"type": "integer", "minimum": 2, "default": 100000},
                "seed": {"type": "integer", "minimum": 0, "default": 0},
                "gene_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Ensembl gene IDs (e.g., ['ENSG00000118137'] for human, "
                        "'ENSMUSG…' for mouse). Keep ≤ 20 for interactive latency."
                    ),
                },
                "target_celltype": {
                    "type": "string",
                    "description": "Exact celltype label (use census_browse first).",
                },
                "organism": {
                    "type": "string",
                    "enum": ["human", "mouse"],
                    "default": "human",
                },
                "tissue": {
                    "type": "string",
                    "description": "Optional tissue restriction (e.g., 'liver').",
                },
                "use_tissue_general": {
                    "type": "boolean",
                    "default": True,
                },
            },
            "required": ["gene_ids", "target_celltype"],
        },
    },
    {
        "name": "census_de_genes",
        "description": (
            "Compute Wilcoxon top-N differentially-expressed (marker) genes "
            "for a target celltype vs off-targets in CZ CELLxGENE Census. "
            "Returns ranked Ensembl IDs with log-fold-change and adjusted "
            "p-value. Use to pick endogenous regulatory regions for ISM "
            "seeds: the top markers' promoters are good cell-type-specific "
            "enhancer candidates. Subsamples to max_cells (default 50,000); "
            "~30-90s wall time, ~10s for max_cells=5,000."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "target_celltype": {
                    "type": "string",
                    "description": "Exact celltype label (use census_browse first).",
                },
                "organism": {
                    "type": "string",
                    "enum": ["human", "mouse"],
                    "default": "human",
                },
                "off_target_celltypes": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Optional explicit list of off-target celltypes to "
                        "compare against. If omitted, target is compared "
                        "vs every other celltype in the result (`rest`)."
                    ),
                },
                "tissue": {
                    "type": "string",
                    "description": "Optional tissue restriction.",
                },
                "n_genes": {
                    "type": "integer",
                    "default": 50,
                    "description": "Top-N markers to return.",
                },
                "max_cells": {
                    "type": "integer",
                    "default": 50000,
                    "description": (
                        "Subsample cap. Use 5,000 for fast iteration, "
                        "50,000+ for publication-quality DE."
                    ),
                },
                "use_tissue_general": {
                    "type": "boolean",
                    "default": True,
                },
                "seed": {
                    "type": "integer",
                    "default": 0,
                    "description": "Subsampling random seed.",
                },
            },
            "required": ["target_celltype"],
        },
    },
]


# =============================================================================
# DISPATCHER
# =============================================================================

TOOL_FUNCTIONS = {
    "census_browse": census_browse,
    "census_validate_expression": census_validate_expression,
    "census_de_genes": census_de_genes,
}


def handle_tool_call(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """Dispatch a Census tool call."""
    if tool_name not in TOOL_FUNCTIONS:
        return {
            "error": f"Unknown tool: {tool_name}. "
            f"Available: {list(TOOL_FUNCTIONS.keys())}",
            "tool_name": tool_name,
        }
    try:
        return TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }


def get_tool_schemas() -> List[Dict[str, Any]]:
    """Get all Census tool schemas."""
    return CENSUS_TOOL_SCHEMAS


def get_available_tool_names() -> List[str]:
    """Get available Census tool names."""
    return list(TOOL_FUNCTIONS.keys())
