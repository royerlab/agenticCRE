"""
Atlas Discovery and Management Tools for Claude Agent SDK Integration.

This module provides tools for discovering and managing single-cell atlases
from curated registries. It supports searching for atlases by species and
timepoint, and managing local atlas data.

Key functions:
- atlas_search: Search for available atlases
- atlas_info: Get detailed info about an atlas
- atlas_download: Download/cache atlas data

Usage:
    from agenticcre.sdk.tools.atlas_tools import atlas_search, atlas_info

    # Search for zebrafish atlases. Timepoint FORMAT is atlas-specific — read
    # an atlas's own `timepoint_format` field before querying it. Zebrahub
    # uses "16hpf"; DanioCell uses padded stage.group ranges like " 24-34".
    result = atlas_search(species="zebrafish", timepoint="16hpf")
    for atlas in result["atlases"]:
        print(f"{atlas['name']}: {atlas['timepoints']} ({atlas['timepoint_format']})")
"""

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import requests

from agenticcre.data import paths


# Default path to atlas registry (committed to this repo)
DEFAULT_REGISTRY_PATH = str(paths.repo_path("data", "atlases", "atlas_registry.json"))


# DanioCell (V3 schema) stage vocabulary — VERBATIM `stage.group` values.
#
# Read from the checkpoint, not authored: identical across three independent
# DanioCell checkpoints (pretrained rep0/rep1 and a random init) at
# 1047 heads / 14 stages / 153 labels. Asserted by
# tests/unit/test_stage_vocabularies.py.
#
# These are hpf RANGES (3 hpf -> 120 hpf = 5 dpf), NOT "<N>hpf" strings, and the
# LEADING WHITESPACE IS PART OF THE VALUE (right-aligned in the source atlas).
# Since tasks are matched by exact string equality, "24hpf" and even "24-34"
# both match zero heads where " 24-34" matches. Do not strip these.
#
# The previous literal here was ["10hpf", "14hpf", "18hpf", "24hpf"]: wrong
# format, wrong count, and carrying the same phantom 18hpf that made the
# Zebrahub vocabulary silently wrong. See ZEBRAHUB_DECIMA_TIMEPOINTS in
# sdk/prompts.py for the sibling (V2) checkpoint — the two are NOT
# interchangeable and their stage vocabularies share no strings.
DANIOCELL_STAGE_GROUPS = [
    "  3-4", "  5-6", "  7-9", " 10-12", " 14-21", " 24-34", " 36-46",
    " 48-58", " 60-70", " 72-82", " 84-94", " 96-106", "108-118", "120",
]
DANIOCELL_TOTAL_HEADS = 1047
DANIOCELL_N_LABELS = 153


def _load_registry(registry_path: Optional[str] = None) -> Dict[str, Any]:
    """Load atlas registry from JSON file."""
    if registry_path is None:
        registry_path = os.environ.get("ATLAS_REGISTRY_PATH", DEFAULT_REGISTRY_PATH)

    path = Path(registry_path)
    if not path.exists():
        # Return built-in registry as fallback
        return _get_builtin_registry()

    with open(path, 'r') as f:
        return json.load(f)


def _get_builtin_registry() -> Dict[str, Any]:
    """Return built-in atlas registry (fallback when file not found)."""
    return {
        "zebrafish": {
            "zebrahub": {
                "name": "Zebrahub",
                "description": "Comprehensive zebrafish developmental atlas from CZ Biohub",
                "url": "https://zebrahub.ds.czbiohub.org/",
                "data_url": "https://zebrahub.ds.czbiohub.org/download",
                # Zebrahub Decima head space — keep in sync with
                # prompts.ZEBRAHUB_DECIMA_TIMEPOINTS (single source of truth,
                # asserted by tests/unit/test_stage_vocabularies.py). The old
                # literal had a phantom 18hpf, used "48hpf" where the vocabulary
                # says "2dpf", and omitted 12hpf/19hpf/3dpf/10dpf entirely.
                #
                # THIS BRANCH IS THE FALLBACK, NOT THE DEFAULT RUNTIME PATH.
                # _load_registry above returns the parsed
                # data/atlases/atlas_registry.json whenever that tracked file
                # exists, which it always does in a checkout, so correcting
                # this literal alone changes nothing an agent receives. Fix
                # both copies. The test asserts both.
                "timepoints": ["10hpf", "12hpf", "14hpf", "16hpf", "19hpf",
                               "24hpf", "2dpf", "3dpf", "5dpf", "10dpf"],
                "timepoint_format": (
                    "Zebrahub Decima (V2 checkpoint) hpf/dpf labels, e.g. "
                    "'16hpf', '2dpf'. Matches sdk.prompts.ZEBRAHUB_DECIMA_TIMEPOINTS."
                ),
                "modalities": ["RNA", "ATAC"],
                "species": "Danio rerio",
                "n_cells": 500000,
                "reference": "Farrell et al., Science 2018",
                "local_paths": {
                    "RNA": paths.resolve("zebrahub_rna"),
                    "multiome": str(paths.repo_path("data", "atlases", "zebrahub_multiome_processed.h5ad"))
                }
            },
            "daniocell": {
                "name": "DanioCell",
                "description": "Zebrafish single-cell atlas from Sanger Institute",
                "url": "https://www.sanger.ac.uk/tool/daniocell/",
                "data_url": "https://www.ebi.ac.uk/arrayexpress/",
                # Verbatim stage.group values; see DANIOCELL_STAGE_GROUPS.
                "timepoints": list(DANIOCELL_STAGE_GROUPS),
                "timepoint_format": (
                    "DanioCell-Decima (V3 checkpoint) stage.group bins, written as "
                    "hpf RANGES (e.g. ' 24-34'), NOT '<N>hpf' strings. Leading "
                    "whitespace is part of the value and is load-bearing for the "
                    "exact-string-equality query filter; do not strip it."
                ),
                "modalities": ["RNA"],
                "species": "Danio rerio",
                # UNVERIFIED placeholders: n_cells, reference, description and
                # url were never checked against a source, and at least two are
                # wrong (DanioCell is Sur et al. 2023 from the Farrell lab, not
                # Wagner et al. 2018 from Sanger). Left as-is rather than
                # replaced with a second unchecked guess. Only `timepoints`
                # above is verified against the checkpoint.
                "n_cells": 100000,
                "reference": "Wagner et al., Science 2018",
                "local_paths": {}
            }
        },
        "human": {
            "human_cell_atlas": {
                "name": "Human Cell Atlas",
                "description": "Reference atlas of human cells",
                "url": "https://www.humancellatlas.org/",
                "data_url": "https://data.humancellatlas.org/",
                "timepoints": [],
                "modalities": ["RNA", "ATAC"],
                "species": "Homo sapiens",
                "n_cells": 10000000,
                "reference": "HCA Consortium",
                "local_paths": {}
            }
        },
        "mouse": {
            "tabula_muris": {
                "name": "Tabula Muris",
                "description": "Mouse tissue atlas",
                "url": "https://tabula-muris.ds.czbiohub.org/",
                "data_url": "https://figshare.com/projects/Tabula_Muris/27733",
                "timepoints": ["adult"],
                "modalities": ["RNA"],
                "species": "Mus musculus",
                "n_cells": 100000,
                "reference": "Tabula Muris Consortium, Nature 2018",
                "local_paths": {}
            }
        }
    }


def atlas_search(
    species: str = "zebrafish",
    timepoint: Optional[str] = None,
    modality: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Search for available single-cell atlases.

    Searches the curated atlas registry for atlases matching the specified
    criteria. Returns information about available data sources.

    Args:
        species: Species name (e.g., 'zebrafish', 'human', 'mouse')
        timepoint: Optional specific timepoint (e.g., '16hpf')
        modality: Optional data modality ('RNA', 'ATAC', 'multiome')

    Returns:
        Dict with:
            - atlases: List of matching atlas dicts
            - n_atlases: Number of atlases found
            - species: Species queried
            - filters_applied: Filters that were applied

    Example:
        >>> result = atlas_search("zebrafish", timepoint="16hpf")
        >>> for atlas in result["atlases"]:
        ...     print(f"{atlas['name']}: {atlas['url']}")
    """
    registry = _load_registry()

    # Normalize species name
    species_lower = species.lower()

    if species_lower not in registry:
        return {
            "error": f"Species '{species}' not found in registry",
            "available_species": list(registry.keys()),
            "n_atlases": 0,
            "atlases": [],
        }

    species_atlases = registry[species_lower]
    matching_atlases = []

    for atlas_id, atlas_info in species_atlases.items():
        # Check timepoint filter
        if timepoint and atlas_info.get("timepoints"):
            if timepoint not in atlas_info["timepoints"]:
                continue

        # Check modality filter
        if modality and atlas_info.get("modalities"):
            if modality not in atlas_info["modalities"]:
                continue

        # Add to results
        atlas_result = {
            "id": atlas_id,
            "name": atlas_info["name"],
            "description": atlas_info.get("description", ""),
            "url": atlas_info.get("url", ""),
            "timepoints": atlas_info.get("timepoints", []),
            # What format the "timepoints" strings above are in. Format is
            # atlas-specific — Zebrahub uses "16hpf"-style labels, DanioCell
            # uses padded stage.group ranges like " 24-34" (see the field on
            # each registry entry). Read this before building a timepoint
            # query; a hardcoded "16hpf" example does not generalize.
            "timepoint_format": atlas_info.get(
                "timepoint_format", "Not documented for this atlas."
            ),
            "modalities": atlas_info.get("modalities", []),
            "n_cells": atlas_info.get("n_cells", 0),
            "reference": atlas_info.get("reference", ""),
            "has_local_data": bool(atlas_info.get("local_paths")),
        }
        matching_atlases.append(atlas_result)

    return {
        "atlases": matching_atlases,
        "n_atlases": len(matching_atlases),
        "species": species,
        "filters_applied": {
            "timepoint": timepoint,
            "modality": modality,
        },
    }


def atlas_info(
    atlas_id: str,
    species: str = "zebrafish",
) -> Dict[str, Any]:
    """
    Get detailed information about a specific atlas.

    Args:
        atlas_id: Atlas identifier (e.g., 'zebrahub', 'daniocell')
        species: Species name

    Returns:
        Dict with detailed atlas information
    """
    registry = _load_registry()

    species_lower = species.lower()
    if species_lower not in registry:
        return {
            "error": f"Species '{species}' not found",
            "available_species": list(registry.keys()),
        }

    species_atlases = registry[species_lower]
    if atlas_id not in species_atlases:
        return {
            "error": f"Atlas '{atlas_id}' not found for {species}",
            "available_atlases": list(species_atlases.keys()),
        }

    atlas = species_atlases[atlas_id]

    # Check local availability
    local_status = {}
    for modality, path in atlas.get("local_paths", {}).items():
        exists = Path(path).exists()
        local_status[modality] = {
            "path": path,
            "available": exists,
            "size_gb": _get_file_size_gb(path) if exists else None,
        }

    return {
        "id": atlas_id,
        "name": atlas["name"],
        "description": atlas.get("description", ""),
        "species": atlas.get("species", species),
        "url": atlas.get("url", ""),
        "data_url": atlas.get("data_url", ""),
        "timepoints": atlas.get("timepoints", []),
        # See the matching comment in atlas_search: format is atlas-specific.
        "timepoint_format": atlas.get(
            "timepoint_format", "Not documented for this atlas."
        ),
        "modalities": atlas.get("modalities", []),
        "n_cells": atlas.get("n_cells", 0),
        "reference": atlas.get("reference", ""),
        "local_data": local_status,
        "has_local_data": any(s["available"] for s in local_status.values()),
    }


def _get_file_size_gb(path: str) -> Optional[float]:
    """Get file size in GB."""
    try:
        size_bytes = Path(path).stat().st_size
        return round(size_bytes / (1024 ** 3), 2)
    except Exception:
        return None


def atlas_check_local(
    atlas_id: str = "zebrahub",
    species: str = "zebrafish",
    modality: str = "RNA",
) -> Dict[str, Any]:
    """
    Check if atlas data is available locally.

    Args:
        atlas_id: Atlas identifier
        species: Species name
        modality: Data modality to check

    Returns:
        Dict with local availability status
    """
    info = atlas_info(atlas_id, species)

    if "error" in info:
        return info

    local_data = info.get("local_data", {})

    if modality in local_data:
        status = local_data[modality]
        return {
            "atlas_id": atlas_id,
            "species": species,
            "modality": modality,
            "available": status["available"],
            "path": status["path"],
            "size_gb": status.get("size_gb"),
            "ready_to_use": status["available"],
        }

    return {
        "atlas_id": atlas_id,
        "species": species,
        "modality": modality,
        "available": False,
        "error": f"Modality '{modality}' not configured for atlas '{atlas_id}'",
        "available_modalities": list(local_data.keys()),
    }


def atlas_download(
    atlas_id: str,
    species: str = "zebrafish",
    modality: str = "RNA",
    output_dir: Optional[str] = None,
    force: bool = False,
) -> Dict[str, Any]:
    """
    Download atlas data to local storage.

    Note: This is a placeholder - actual download would require authentication
    and appropriate data access agreements for most atlases.

    Args:
        atlas_id: Atlas identifier
        species: Species name
        modality: Data modality to download
        output_dir: Output directory for downloaded data
        force: Force re-download even if data exists

    Returns:
        Dict with download status
    """
    info = atlas_info(atlas_id, species)

    if "error" in info:
        return info

    # Check if already available
    local_check = atlas_check_local(atlas_id, species, modality)
    if local_check.get("available") and not force:
        return {
            "status": "already_available",
            "atlas_id": atlas_id,
            "path": local_check.get("path"),
            "message": "Data already exists locally. Use force=True to re-download.",
        }

    # For now, return instructions rather than actually downloading
    return {
        "status": "download_required",
        "atlas_id": atlas_id,
        "species": species,
        "modality": modality,
        "data_url": info.get("data_url", ""),
        "instructions": [
            f"1. Visit {info.get('url', 'the atlas website')}",
            "2. Download the H5AD file for your timepoint of interest",
            f"3. Place the file in: {output_dir or 'data/atlases/'}",
            "4. Update atlas_registry.json with the local path",
        ],
        "note": "Automated download not implemented - manual download required",
    }


def list_available_species() -> Dict[str, Any]:
    """
    List all species available in the atlas registry.

    Returns:
        Dict with species list and atlas counts
    """
    registry = _load_registry()

    species_list = []
    for species, atlases in registry.items():
        species_list.append({
            "species": species,
            "n_atlases": len(atlases),
            "atlas_names": [a.get("name", k) for k, a in atlases.items()],
        })

    return {
        "species": species_list,
        "n_species": len(species_list),
    }


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

ATLAS_TOOL_SCHEMAS = [
    {
        "name": "atlas_search",
        "description": (
            "Search for available single-cell atlases by species and timepoint. "
            "Returns information about atlas data sources that can be used for "
            "differential expression analysis and cell-type similarity computation."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "species": {
                    "type": "string",
                    "description": "Species name",
                    "default": "zebrafish",
                    "enum": ["zebrafish", "human", "mouse"]
                },
                "timepoint": {
                    "type": "string",
                    "description": (
                        "Optional specific timepoint, matched by exact string "
                        "equality. Format varies by atlas — check each result's "
                        "`timepoint_format` field before querying it. Zebrahub "
                        "uses hpf/dpf labels (e.g., '16hpf'); DanioCell uses "
                        "padded stage.group ranges (e.g., ' 24-34')."
                    )
                },
                "modality": {
                    "type": "string",
                    "description": "Optional data modality",
                    "enum": ["RNA", "ATAC", "multiome"]
                }
            },
            "required": []
        }
    },
    {
        "name": "atlas_info",
        "description": (
            "Get detailed information about a specific atlas including available "
            "timepoints, modalities, and local data availability."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "atlas_id": {
                    "type": "string",
                    "description": "Atlas identifier (e.g., 'zebrahub')"
                },
                "species": {
                    "type": "string",
                    "description": "Species name",
                    "default": "zebrafish"
                }
            },
            "required": ["atlas_id"]
        }
    },
    {
        "name": "atlas_check_local",
        "description": (
            "Check if atlas data is available locally for immediate use."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "atlas_id": {
                    "type": "string",
                    "description": "Atlas identifier"
                },
                "species": {
                    "type": "string",
                    "description": "Species name",
                    "default": "zebrafish"
                },
                "modality": {
                    "type": "string",
                    "description": "Data modality",
                    "default": "RNA"
                }
            },
            "required": ["atlas_id"]
        }
    }
]


# =============================================================================
# TOOL DISPATCHER
# =============================================================================

ATLAS_TOOL_FUNCTIONS = {
    "atlas_search": atlas_search,
    "atlas_info": atlas_info,
    "atlas_check_local": atlas_check_local,
    "atlas_download": atlas_download,
    "list_available_species": list_available_species,
}


def handle_atlas_tool_call(
    tool_name: str,
    tool_input: Dict[str, Any]
) -> Dict[str, Any]:
    """Dispatch an atlas tool call."""
    if tool_name not in ATLAS_TOOL_FUNCTIONS:
        raise ValueError(
            f"Unknown tool: {tool_name}. "
            f"Available: {list(ATLAS_TOOL_FUNCTIONS.keys())}"
        )

    try:
        return ATLAS_TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }
