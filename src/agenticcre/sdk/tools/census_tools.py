"""
Census Tool Wrappers for Claude Agent SDK Integration.

Agent-facing wrapper around `agenticcre.tools.census_tools.CensusTools` for
human + mouse celltype discovery via the CZ CELLxGENE Census atlas.

This module ships **one tool** in this PR:

- `census_browse(organism, tissue, cell_type, contains, top_n)` — single tool,
  four modes (atlas-wide / tissue-only / celltype-only / both), each returning
  a `guidance` string the orchestrator can use to decide whether to ask the
  user a clarifying question.

Two follow-up tools are scoped for the next PR — see
`docs/design/census-integration-plan.md`:
- `census_validate_expression` — mean/var lookup of a gene list
- `census_de_genes` — Wilcoxon top-N markers via scanpy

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


# =============================================================================
# TOOL SCHEMAS (Anthropic API format)
# =============================================================================

CENSUS_TOOL_SCHEMAS: List[Dict[str, Any]] = [
    # Schemas for census_validate_expression and census_de_genes will be
    # added in the follow-up PR.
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
    # Schemas for census_validate_expression and census_de_genes will be added
    # in the next commit on this branch.
]


# =============================================================================
# DISPATCHER
# =============================================================================

TOOL_FUNCTIONS = {
    "census_browse": census_browse,
    # `census_validate_expression` and `census_de_genes` arrive in the
    # follow-up PR. See `docs/design/census-integration-plan.md`.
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
