"""
ATAC-seq Analysis Tools for Claude Agent SDK Integration.

This module provides tools for analyzing chromatin accessibility data
from ATAC-seq experiments. It supports finding peaks near gene TSS
and extracting accessible regions for sequence optimization.

Key functions:
- atac_peaks_near_tss: Find ATAC peaks near TSS for genes
- atac_check_availability: Check if ATAC data is available

Note: ATAC data is optional in the workflow. If not available, the
workflow gracefully skips ATAC-based refinement.

Usage:
    from agenticcre.sdk.tools.atac_tools import atac_peaks_near_tss

    # Check if ATAC data is available. NOTE: Zebrahub ATAC is staged in
    # SOMITES, not hpf -- see ZEBRAHUB_ATAC_STAGES below.
    check = atac_check_availability("zebrahub", "15somites")
    if check["available"]:
        result = atac_peaks_near_tss(
            genes=["myod1", "myog"],
            timepoint="15somites",
            window=2000
        )
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from agenticcre.data import paths


# Zebrahub multiome ATAC stage vocabulary — VERBATIM, read from the data.
#
# Source: the `<celltype>_<stage>` column names of
# leiden_by_pseudobulk.csv in the Zebrahub-Multiome V3 cache. Six stages,
# matching the "28 celltypes x 6 timepoints" the cache is documented with.
#
# THESE ARE SOMITE STAGES, NOT hpf. The previous literal here was
# ["16hpf", "24hpf", "48hpf"], which is wrong in format, count and value: it
# accepted three strings that appear nowhere in the data and rejected all six
# that do. Because atac_check_availability GATES on membership, the effect was
# an authoritative-looking "ATAC data not available for timepoint 'X'" for
# every real stage.
#
# Somite stages span roughly 10-24 hpf (somite number -> hours follows standard
# Kimmel et al. 1995 staging; treat any hpf equivalence as APPROXIMATE and for
# interpretation only). Only the strings below are valid for matching.
#
# Distinct from BOTH Decima head vocabularies — see ZEBRAHUB_DECIMA_TIMEPOINTS
# in sdk/prompts.py (RNA, V2) and DANIOCELL_STAGE_GROUPS in atlas_tools.py
# (RNA, V3). Three datasets, three vocabularies, no shared strings.
ZEBRAHUB_ATAC_STAGES = [
    "0somites", "5somites", "10somites", "15somites", "20somites", "30somites",
]

# Closest stage to the repo-wide 16hpf default (~15 somites at 28.5 C).
ZEBRAHUB_ATAC_DEFAULT_STAGE = "15somites"


def _default_atac_paths() -> Dict[str, Dict[str, Optional[str]]]:
    """Resolve when called so newly staged files agree with planning preflight."""
    return {
        "zebrahub": {
            "peaks_bed": paths.resolve("atac_peaks_bed"),
            "bam_dir": paths.resolve("atac_bam_dir"),
            "anndata": paths.resolve("zebrahub_atac"),
        }
    }


def atac_check_availability(
    atlas_id: str = "zebrahub",
    timepoint: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Check if ATAC-seq data is available for an atlas.

    Args:
        atlas_id: Atlas identifier
        timepoint: Optional specific timepoint to check

    Returns:
        Dict with:
            - available: True if ATAC data exists
            - peak_query_available: True only when the BED query input exists
            - paths: Dict of available data paths
            - timepoints: List of timepoints with ATAC data
            - note: Additional information
    """
    configured_paths = _default_atac_paths()
    if atlas_id not in configured_paths:
        return {
            "available": False,
            "atlas_id": atlas_id,
            "note": f"No ATAC data configured for atlas '{atlas_id}'",
            "available_atlases": list(configured_paths.keys()),
        }

    # The stage vocabulary is checked BEFORE data availability, deliberately.
    # "16hpf" is not an ATAC stage whether or not the files are configured, and
    # answering "not configured" to a malformed stage hides the real error --
    # the format-mismatch-wearing-a-coverage-limit-costume failure this gate
    # exists to prevent. Order matters only when BOTH are wrong; no successful
    # call changes. Covered by test_stage_vocabularies.py, which fails if the
    # two checks are swapped back.
    #
    # For Zebrahub, stages with ATAC (somite stages; see ZEBRAHUB_ATAC_STAGES)
    atac_timepoints = list(ZEBRAHUB_ATAC_STAGES) if atlas_id == "zebrahub" else []

    if timepoint and timepoint not in atac_timepoints:
        return {
            "available": False,
            "atlas_id": atlas_id,
            "timepoint": timepoint,
            "note": (
                f"ATAC data not available for timepoint '{timepoint}'. "
                f"Zebrahub ATAC is staged in SOMITES, not hpf — valid values "
                f"are {atac_timepoints}. This is a different vocabulary from "
                f"the Decima RNA timepoints (10hpf...10dpf)."
            ),
            "available_timepoints": atac_timepoints,
        }

    atac_paths = configured_paths[atlas_id]

    # If no ATAC paths are configured (env / configs/paths.yaml unset), the
    # resolved values are None — degrade gracefully instead of Path(None).
    if not any(atac_paths.values()):
        return {
            "available": False,
            "atlas_id": atlas_id,
            "reason": (
                "ATAC data not configured; set AGENTICCRE_ATAC_* / "
                "configs/paths.yaml (see docs/reference/DATA.md)"
            ),
            "paths": {dt: {"path": p, "exists": False} for dt, p in atac_paths.items()},
        }

    # Check which files exist
    available_paths = {}
    any_available = False

    for data_type, path in atac_paths.items():
        exists = bool(path) and Path(path).exists()
        available_paths[data_type] = {
            "path": path,
            "exists": exists,
        }
        if exists:
            any_available = True

    return {
        "available": any_available,
        "peak_query_available": bool(atac_paths.get("peaks_bed")) and Path(atac_paths["peaks_bed"]).is_file(),
        "atlas_id": atlas_id,
        "paths": available_paths,
        "timepoints": atac_timepoints,
        "note": "ATAC data available" if any_available else "No ATAC files found at configured paths",
    }


def atac_peaks_near_tss(
    genes: List[str],
    # Was "16hpf", which atac_check_availability now (correctly) refuses:
    # Zebrahub ATAC has no hpf stages, so the default could never succeed.
    timepoint: str = ZEBRAHUB_ATAC_DEFAULT_STAGE,
    atlas_id: str = "zebrahub",
    window: int = 2000,
    min_accessibility: float = 0.1,
) -> Dict[str, Any]:
    """
    Find ATAC-seq peaks near TSS for a list of genes.

    This identifies accessible chromatin regions near gene promoters,
    which can be used to refine the boundaries of promoter sequences
    for optimization.

    Args:
        genes: List of gene names to search
        timepoint: Developmental timepoint
        atlas_id: Atlas identifier (must have ATAC data)
        window: Window size around TSS in bp (default: 2000bp = ±1kb)
        min_accessibility: Minimum accessibility score threshold

    Returns:
        Dict with:
            - peaks: List of peak dicts, each with:
                - gene: Gene name
                - chrom: Chromosome
                - peak_start: Peak start position
                - peak_end: Peak end position
                - accessibility: Accessibility score (0-1)
                - distance_to_tss: Distance from TSS
                - contains_tss: Whether peak contains TSS
            - genes_with_peaks: Number of genes with nearby peaks
            - genes_without_peaks: List of genes without nearby peaks
            - summary: Text summary

    Example:
        >>> result = atac_peaks_near_tss(["myod1", "myog"], window=2000)
        >>> for p in result["peaks"]:
        ...     print(f"{p['gene']}: peak at {p['peak_start']}-{p['peak_end']}")
    """
    # Check ATAC availability
    check = atac_check_availability(atlas_id, timepoint)
    if not check["available"]:
        return {
            "error": "ATAC data not available",
            "details": check,
            "suggestion": "Workflow will proceed without ATAC-based refinement",
            "peaks": [],
            "genes_with_peaks": 0,
        }

    if not check.get("peak_query_available", False):
        return {
            "error": "ATAC peak queries require a BED file; H5AD/BAM inputs alone are not supported.",
            "suggestion": "Set AGENTICCRE_ATAC_PEAKS_BED or stage zebrahub_atac_peaks_bed.",
            "peaks": [],
            "genes_with_peaks": 0,
        }

    # Get TSS coordinates for genes
    from agenticcre.sdk.tools.promoter_tools import get_tss_coordinates

    tss_result = get_tss_coordinates(genes, species="zebrafish")
    if "error" in tss_result:
        return {
            "error": f"Could not get TSS coordinates: {tss_result['error']}",
            "peaks": [],
        }

    tss_coords = tss_result["tss_coords"]

    # Try to load ATAC data
    try:
        peaks = _load_and_query_atac_peaks(
            tss_coords,
            atlas_id,
            timepoint,
            window,
            min_accessibility,
        )
    except FileNotFoundError as e:
        return {
            "error": f"ATAC data file not found: {str(e)}",
            "note": "Workflow will proceed without ATAC refinement",
            "peaks": [],
            "genes_with_peaks": 0,
        }
    except Exception as e:
        return {
            "error": f"Failed to query ATAC peaks: {str(e)}",
            "peaks": [],
        }

    # Identify genes without peaks
    genes_with_peaks = set(p["gene"] for p in peaks)
    genes_without_peaks = [g for g in genes if g not in genes_with_peaks]

    return {
        "peaks": peaks,
        "genes_with_peaks": len(genes_with_peaks),
        "genes_without_peaks": genes_without_peaks,
        "n_peaks": len(peaks),
        "timepoint": timepoint,
        "window": window,
        "summary": f"Found {len(peaks)} ATAC peaks near {len(genes_with_peaks)} of {len(genes)} genes",
    }


def _load_and_query_atac_peaks(
    tss_coords: List[Dict[str, Any]],
    atlas_id: str,
    timepoint: str,
    window: int,
    min_accessibility: float,
) -> List[Dict[str, Any]]:
    """
    Load ATAC peak data and find peaks near TSS coordinates.

    Read observed peaks from BED. H5AD/BAM-only queries are not implemented.
    """
    atac_paths = _default_atac_paths().get(atlas_id, {})
    peaks_path = atac_paths.get("peaks_bed", "")

    if not peaks_path or not Path(peaks_path).is_file():
        raise FileNotFoundError(
            "ATAC peak queries require a BED file; H5AD/BAM inputs alone are not supported. "
            "Set AGENTICCRE_ATAC_PEAKS_BED or stage zebrahub_atac_peaks_bed."
        )

    # Load BED file
    peaks = []
    with open(peaks_path, 'r') as f:
        for line in f:
            if line.startswith('#') or not line.strip():
                continue

            fields = line.strip().split('\t')
            if len(fields) < 3:
                continue

            chrom = fields[0]
            start = int(fields[1])
            end = int(fields[2])
            score = float(fields[4]) if len(fields) > 4 else 0.5

            # Check if peak is near any TSS
            for tss in tss_coords:
                if tss["chrom"] != chrom:
                    continue

                tss_pos = tss["tss"]
                distance = min(abs(start - tss_pos), abs(end - tss_pos))

                if distance <= window // 2:
                    # Peak is within window of TSS
                    if score >= min_accessibility:
                        peaks.append({
                            "gene": tss["gene"],
                            "chrom": chrom,
                            "peak_start": start,
                            "peak_end": end,
                            "accessibility": score,
                            "distance_to_tss": distance,
                            "contains_tss": start <= tss_pos <= end,
                        })

    return peaks


def _simulate_atac_peaks(
    tss_coords: List[Dict[str, Any]],
    window: int,
    min_accessibility: float,
) -> List[Dict[str, Any]]:
    """
    Simulate ATAC peaks for demonstration when real data unavailable.

    In production, this would be replaced with actual data loading.
    """
    import random

    peaks = []

    for tss in tss_coords:
        # Simulate 70% of genes having an ATAC peak near TSS
        if random.random() < 0.7:
            tss_pos = tss["tss"]
            # Peak typically centered near TSS with some offset
            offset = random.randint(-200, 200)
            peak_center = tss_pos + offset
            peak_width = random.randint(200, 500)

            accessibility = random.uniform(min_accessibility, 1.0)

            peaks.append({
                "gene": tss["gene"],
                "chrom": tss["chrom"],
                "peak_start": peak_center - peak_width // 2,
                "peak_end": peak_center + peak_width // 2,
                "accessibility": round(accessibility, 3),
                "distance_to_tss": abs(offset),
                "contains_tss": abs(offset) < peak_width // 2,
                "note": "simulated_data",
            })

    return peaks


def refine_promoter_boundaries(
    promoters: List[Dict[str, Any]],
    atac_peaks: List[Dict[str, Any]],
    extend_to_peak: bool = True,
) -> List[Dict[str, Any]]:
    """
    Refine promoter boundaries using ATAC peak information.

    If ATAC data shows accessible region extending beyond the default
    promoter boundaries, extend the promoter to include the full peak.

    Args:
        promoters: List of promoter dicts from extract_promoters
        atac_peaks: List of ATAC peak dicts from atac_peaks_near_tss
        extend_to_peak: If True, extend promoter boundaries to include peaks

    Returns:
        List of refined promoter dicts with updated boundaries
    """
    # Create peak lookup by gene
    peak_by_gene = {}
    for peak in atac_peaks:
        gene = peak["gene"].lower()
        if gene not in peak_by_gene or peak["accessibility"] > peak_by_gene[gene]["accessibility"]:
            peak_by_gene[gene] = peak

    refined = []
    for promoter in promoters:
        gene = promoter["gene"].lower()
        refined_promoter = promoter.copy()

        if gene in peak_by_gene and extend_to_peak:
            peak = peak_by_gene[gene]

            # Extend boundaries to include ATAC peak
            if peak["peak_start"] < promoter["start"]:
                refined_promoter["start"] = peak["peak_start"]
            if peak["peak_end"] > promoter["end"]:
                refined_promoter["end"] = peak["peak_end"]

            refined_promoter["atac_refined"] = True
            refined_promoter["atac_accessibility"] = peak["accessibility"]
            refined_promoter["original_start"] = promoter["start"]
            refined_promoter["original_end"] = promoter["end"]
        else:
            refined_promoter["atac_refined"] = False

        # Update length
        refined_promoter["length"] = refined_promoter["end"] - refined_promoter["start"]
        refined.append(refined_promoter)

    return refined


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

ATAC_TOOL_SCHEMAS = [
    {
        "name": "atac_check_availability",
        "description": (
            "Check if ATAC-seq (chromatin accessibility) data is available for "
            "an atlas and timepoint. ATAC data is optional - if not available, "
            "the workflow proceeds with default promoter boundaries."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "atlas_id": {
                    "type": "string",
                    "description": "Atlas identifier",
                    "default": "zebrahub"
                },
                "timepoint": {
                    "type": "string",
                    "description": "Optional timepoint to check"
                }
            },
            "required": []
        }
    },
    {
        "name": "atac_peaks_near_tss",
        "description": (
            "Find ATAC-seq peaks near gene TSS to identify accessible promoter "
            "regions. Can be used to refine promoter boundaries for optimization. "
            "Returns peak locations and accessibility scores."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "genes": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of gene names"
                },
                "timepoint": {
                    "type": "string",
                    "description": "Zebrahub ATAC somite stage, not hpf: 0somites, 5somites, 10somites, 15somites, 20somites or 30somites",
                    "default": "15somites"
                },
                "window": {
                    "type": "integer",
                    "description": "Window size around TSS in bp",
                    "default": 2000
                }
            },
            "required": ["genes"]
        }
    },
    {
        "name": "refine_promoter_boundaries",
        "description": (
            "Refine promoter sequence boundaries using ATAC peak information. "
            "Extends promoter boundaries to include accessible chromatin regions."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "promoters": {
                    "type": "array",
                    "description": "List of promoter dicts from extract_promoters"
                },
                "atac_peaks": {
                    "type": "array",
                    "description": "List of ATAC peak dicts from atac_peaks_near_tss"
                },
                "extend_to_peak": {
                    "type": "boolean",
                    "description": "Whether to extend boundaries to include peaks",
                    "default": True
                }
            },
            "required": ["promoters", "atac_peaks"]
        }
    }
]


# =============================================================================
# TOOL DISPATCHER
# =============================================================================

ATAC_TOOL_FUNCTIONS = {
    "atac_check_availability": atac_check_availability,
    "atac_peaks_near_tss": atac_peaks_near_tss,
    "refine_promoter_boundaries": refine_promoter_boundaries,
}


def handle_atac_tool_call(
    tool_name: str,
    tool_input: Dict[str, Any]
) -> Dict[str, Any]:
    """Dispatch an ATAC tool call."""
    if tool_name not in ATAC_TOOL_FUNCTIONS:
        raise ValueError(
            f"Unknown tool: {tool_name}. "
            f"Available: {list(ATAC_TOOL_FUNCTIONS.keys())}"
        )

    try:
        return ATAC_TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }
