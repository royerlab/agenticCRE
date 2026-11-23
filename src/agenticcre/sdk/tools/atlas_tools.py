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

    # Search for zebrafish atlases
    result = atlas_search(species="zebrafish", timepoint="16hpf")
    for atlas in result["atlases"]:
        print(f"{atlas['name']}: {atlas['timepoints']}")
"""

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import requests

from agenticcre.data import paths


# Default path to atlas registry (committed to this repo)
DEFAULT_REGISTRY_PATH = str(paths.repo_path("data", "atlases", "atlas_registry.json"))


# Re-export historical names for callers; canonical values live with model metadata.
from agenticcre.data.stage_vocabularies import (
    DANIOCELL_STAGE_GROUPS, DANIOCELL_TOTAL_HEADS, DANIOCELL_N_LABELS,
    DANIOCELL_N_LABELS_DISTINCT, DANIOCELL_STAGES_10_48_HPF,
    model_stage_axis,
)


def _validate_registry(registry: Any) -> Dict[str, Any]:
    """Remove the reserved metadata record and validate lookup-safe atlas records."""
    if not isinstance(registry, dict):
        raise ValueError("Atlas registry must be an object keyed by species")
    species_registry = {}
    for species, atlases in registry.items():
        if species == "_metadata":
            if not isinstance(atlases, dict):
                raise ValueError("Atlas registry _metadata must be an object")
            continue
        if not isinstance(atlases, dict) or species.startswith("_"):
            raise ValueError(f"Atlas registry species {species!r} must contain an object of atlas records")
        validated = {}
        for atlas_id, record in atlases.items():
            label = f"Atlas registry {species}/{atlas_id}"
            if not isinstance(record, dict) or not isinstance(record.get("name"), str):
                raise ValueError(f"{label} must be an object with a string name")
            record = dict(record)
            for field in ("timepoints", "modalities"):
                values = record.get(field, [])
                if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
                    raise ValueError(f"{label}.{field} must be a list of strings")
            local_paths = record.get("local_paths", {})
            if not isinstance(local_paths, dict) or not all(isinstance(value, str) for value in local_paths.values()):
                raise ValueError(f"{label}.local_paths must map modalities to string paths")
            vocabulary = record.get("stage_vocabulary")
            if vocabulary is not None:
                axis = model_stage_axis(vocabulary)
                if "timepoints" in record and record["timepoints"] != axis["values"]:
                    raise ValueError(f"{label}.timepoints conflicts with stage_vocabulary {vocabulary!r}")
                record["timepoints"] = list(axis["values"])
                record["timepoint_axis"] = "model_heads"
                record["model_stage_axis"] = axis
                # The old registry labels were not validated source sampling
                # stages. Do not relabel them as biological ground truth.
                record.setdefault("source_stage_axis", {
                    "kind": "source_data", "status": "not_validated", "values": None,
                    "note": "Source sampling stages are not inferred from model-head labels; consult the atlas source.",
                })
            else:
                record.setdefault("timepoint_axis", "source_data")
                record.setdefault("source_stage_axis", {
                    "kind": "source_data", "values": list(record.get("timepoints", [])),
                    "provenance": {"source": "atlas registry", "validation": "not independently validated"},
                })
            validated[atlas_id] = record
        species_registry[species] = validated
    return species_registry


def _load_registry(registry_path: Optional[str] = None) -> Dict[str, Any]:
    """Load atlas registry from JSON file.

    The shipped registry and ``_get_builtin_registry()`` disagree on citations,
    so substituting one for the other silently reports a different literature
    reference as fact. Resolve the default path at call time, so a wheel reads
    the copy in ``agenticcre/_resources``. An explicitly configured path that is
    missing raises, instead of serving the other registry without saying so.
    """
    explicit = registry_path is not None or "ATLAS_REGISTRY_PATH" in os.environ
    if registry_path is None:
        registry_path = os.environ.get(
            "ATLAS_REGISTRY_PATH",
            str(paths.repo_path("data", "atlases", "atlas_registry.json")),
        )

    path = Path(registry_path)
    if not path.exists():
        if explicit:
            raise FileNotFoundError(
                f"Atlas registry not found at {path}. The built-in registry carries "
                "different citations, so it is not substituted for a path you chose. "
                "Correct $ATLAS_REGISTRY_PATH, or unset it to read the shipped registry."
            )
        # No registry on disk: the built-in copy is the only source available.
        return _validate_registry(_get_builtin_registry())

    with open(path, 'r') as f:
        return _validate_registry(json.load(f))


def _get_builtin_registry() -> Dict[str, Any]:
    """Return built-in atlas registry (fallback when file not found)."""
    zebrahub_rna = paths.resolve("zebrahub_rna")
    return _validate_registry({
        "zebrafish": {
            "zebrahub": {
                "name": "Zebrahub",
                "description": "Comprehensive zebrafish developmental atlas from CZ Biohub",
                "url": "https://zebrahub.ds.czbiohub.org/",
                "data_url": "https://zebrahub.ds.czbiohub.org/download",
                "stage_vocabulary": "zebrahub-decima-v2",
                "modalities": ["RNA", "ATAC"],
                "species": "Danio rerio",
                "n_cells": 500000,
                "reference": "Farrell et al., Science 2018",
                "local_paths": {
                    **({"RNA": zebrahub_rna} if zebrahub_rna else {}),
                    "multiome": str(paths.repo_path("data", "atlases", "zebrahub_multiome_processed.h5ad"))
                }
            },
            "daniocell": {
                "name": "DanioCell",
                "description": "Zebrafish single-cell atlas from Sanger Institute",
                "url": "https://www.sanger.ac.uk/tool/daniocell/",
                "data_url": "https://www.ebi.ac.uk/arrayexpress/",
                "stage_vocabulary": "daniocell-decima-v3",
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
    })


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
        # Check timepoint filter. Compared STRIPPED on both sides, because the
        # DanioCell vocabulary is right-aligned (" 24-34") and the runtime
        # accepts either spelling — a gate that took only the padded form would
        # drop DanioCell for a caller who typed the stage it sees in a report.
        if timepoint and atlas_info.get("timepoints"):
            known = {str(t).strip() for t in atlas_info["timepoints"]}
            if str(timepoint).strip() not in known:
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
            "timepoint_axis": atlas_info.get("timepoint_axis"),
            "model_stage_axis": atlas_info.get("model_stage_axis"),
            "source_stage_axis": atlas_info.get("source_stage_axis"),
            "modalities": atlas_info.get("modalities", []),
            "n_cells": atlas_info.get("n_cells", 0),
            "reference": atlas_info.get("reference", ""),
            "has_local_data": any(
                bool(path) and Path(path).is_file()
                for path in atlas_info.get("local_paths", {}).values()
            ),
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
        exists = bool(path) and Path(path).is_file()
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
        "timepoint_axis": atlas.get("timepoint_axis"),
        "model_stage_axis": atlas.get("model_stage_axis"),
        "source_stage_axis": atlas.get("source_stage_axis"),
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
                    "description": "Optional specific timepoint (e.g., '16hpf')"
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
