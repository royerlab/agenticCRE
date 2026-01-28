"""
JASPAR Motif Scanning Tools for Claude Agent SDK Integration.

This module provides tools for scanning DNA sequences against the JASPAR
database of transcription factor binding site motifs. It uses the gReLU
library's motif scanning capabilities.

Key functions:
- jaspar_scan: Scan a sequence for JASPAR motifs
- get_jaspar_motif_info: Get information about a specific motif

Usage:
    from agenticcre.sdk.tools.jaspar_tools import jaspar_scan

    result = jaspar_scan(
        sequence="ATCGATCG...",
        pval_threshold=0.0001,
        top_n=50
    )
    for motif in result["motifs"]:
        print(f"{motif['tf_name']}: {motif['score']:.2f} at {motif['start']}")
"""

from typing import Any, Dict, List, Optional

import numpy as np


def jaspar_scan(
    sequence: str,
    database: str = "JASPAR2024_CORE_vertebrates",
    pval_threshold: float = 0.0001,
    top_n: int = 50,
    return_positions: bool = True,
) -> Dict[str, Any]:
    """
    Scan a DNA sequence for JASPAR transcription factor binding motifs.

    Uses position weight matrices (PWMs) from the JASPAR database to identify
    potential TF binding sites in the input sequence.

    Args:
        sequence: DNA sequence to scan (A, T, G, C only)
        database: JASPAR database to use. Options:
                 - "JASPAR2024_CORE_vertebrates" (default)
                 - "JASPAR2024_CORE_all"
                 - "JASPAR2022_CORE_vertebrates"
        pval_threshold: P-value threshold for motif hits (default: 0.0001)
        top_n: Maximum number of motifs to return (default: 50)
        return_positions: If True, include hit positions (default: True)

    Returns:
        Dict with:
            - motifs: List of motif hit dicts, each containing:
                - tf_name: Transcription factor name
                - tf_family: TF family (e.g., "bHLH", "Homeodomain")
                - motif_id: JASPAR matrix ID (e.g., "MA0499.2")
                - score: PWM match score
                - pvalue: P-value of the match
                - start: Start position in sequence
                - end: End position in sequence
                - strand: Strand (+/-)
                - matched_seq: Matched sequence fragment
            - n_motifs: Total number of motifs found
            - unique_tfs: Number of unique TFs
            - tf_summary: Dict mapping TF name to hit count
            - sequence_length: Length of input sequence

    Example:
        >>> result = jaspar_scan("ATCGATCG" * 50, pval_threshold=0.001)
        >>> for m in result["motifs"][:5]:
        ...     print(f"{m['tf_name']}: p={m['pvalue']:.2e}")
    """
    # Validate sequence
    sequence = sequence.upper()
    valid_bases = set("ATGCN")
    if not all(b in valid_bases for b in sequence):
        invalid = set(sequence) - valid_bases
        return {
            "error": f"Invalid characters in sequence: {invalid}",
            "sequence_length": len(sequence),
        }

    try:
        # Try using gReLU for motif scanning
        from grelu.interpret.motifs import scan_sequences, get_motif_database

        # Get JASPAR motifs
        try:
            motif_db = get_motif_database(database)
        except Exception:
            # Fall back to a default if specific database not found
            motif_db = get_motif_database("JASPAR2022_CORE_vertebrates")

        # Scan sequence
        hits = scan_sequences(
            sequences=[sequence],
            motifs=motif_db,
            pval_threshold=pval_threshold,
        )

        # Process results
        motifs = []
        tf_counts = {}

        for hit in hits:
            if len(motifs) >= top_n:
                break

            tf_name = hit.get("motif_name", "Unknown")
            motif_id = hit.get("motif_id", "")
            score = float(hit.get("score", 0))
            pvalue = float(hit.get("pvalue", 1.0))
            start = int(hit.get("start", 0))
            end = int(hit.get("end", 0))
            strand = hit.get("strand", "+")

            # Extract matched sequence
            if return_positions and start < len(sequence):
                matched_seq = sequence[start:end]
            else:
                matched_seq = ""

            # Determine TF family (simplified)
            tf_family = _infer_tf_family(tf_name)

            motif_dict = {
                "tf_name": tf_name,
                "tf_family": tf_family,
                "motif_id": motif_id,
                "score": score,
                "pvalue": pvalue,
                "strand": strand,
            }

            if return_positions:
                motif_dict.update({
                    "start": start,
                    "end": end,
                    "matched_seq": matched_seq,
                })

            motifs.append(motif_dict)

            # Count TFs
            tf_counts[tf_name] = tf_counts.get(tf_name, 0) + 1

        return {
            "motifs": motifs,
            "n_motifs": len(motifs),
            "unique_tfs": len(tf_counts),
            "tf_summary": tf_counts,
            "sequence_length": len(sequence),
            "pval_threshold": pval_threshold,
            "database": database,
        }

    except ImportError:
        # Fall back to manual PWM scanning if gReLU not available
        return _scan_with_fallback(
            sequence, pval_threshold, top_n, return_positions
        )

    except Exception as e:
        return {
            "error": f"Motif scanning failed: {str(e)}",
            "sequence_length": len(sequence),
        }


def _infer_tf_family(tf_name: str) -> str:
    """Infer TF family from TF name (simplified heuristic)."""
    tf_lower = tf_name.lower()

    # Common TF families and their characteristic names
    family_patterns = {
        "bHLH": ["myod", "myog", "twist", "hand", "neurod", "ascl", "tcf", "myc", "max"],
        "Homeodomain": ["hox", "pax", "otx", "dlx", "lhx", "msx", "nkx", "emx", "pbx"],
        "Zinc finger": ["sp1", "klf", "egr", "zic", "gfi", "snai", "zeb", "gli"],
        "bZIP": ["jun", "fos", "atf", "creb", "cebp", "maf", "nrf", "bach"],
        "Nuclear receptor": ["rxr", "rar", "nr", "ppar", "thr", "vdr", "er"],
        "MADS-box": ["mef2", "srf"],
        "ETS": ["ets", "elk", "gabp", "fli", "erg"],
        "FOX": ["fox", "foxa", "foxo", "foxp"],
        "SOX": ["sox", "sry"],
        "Runt": ["runx"],
        "T-box": ["tbx", "brachyury"],
    }

    for family, patterns in family_patterns.items():
        if any(p in tf_lower for p in patterns):
            return family

    return "Unknown"


def _scan_with_fallback(
    sequence: str,
    pval_threshold: float,
    top_n: int,
    return_positions: bool,
) -> Dict[str, Any]:
    """
    Fallback motif scanning using basic PWM matching.

    This is a simplified implementation when gReLU is not available.
    """
    # Define some basic muscle-related motifs for demonstration
    # In practice, you would load full JASPAR database
    BASIC_MOTIFS = {
        "MyoD": {
            "consensus": "CANNTG",
            "family": "bHLH",
            "motif_id": "MA0499.2",
        },
        "Mef2": {
            "consensus": "YTAWWWWTAR",
            "family": "MADS-box",
            "motif_id": "MA0052.4",
        },
        "SRF": {
            "consensus": "CCWWWWWWGG",
            "family": "MADS-box",
            "motif_id": "MA0083.3",
        },
    }

    import re

    motifs = []
    tf_counts = {}

    for tf_name, motif_info in BASIC_MOTIFS.items():
        # Convert IUPAC to regex
        iupac_to_regex = {
            'A': 'A', 'T': 'T', 'G': 'G', 'C': 'C',
            'R': '[AG]', 'Y': '[CT]', 'S': '[GC]', 'W': '[AT]',
            'K': '[GT]', 'M': '[AC]', 'B': '[CGT]', 'D': '[AGT]',
            'H': '[ACT]', 'V': '[ACG]', 'N': '[ATGC]',
        }

        pattern = ''.join(iupac_to_regex.get(c, c) for c in motif_info["consensus"])

        # Search both strands
        for strand in ['+', '-']:
            search_seq = sequence if strand == '+' else _reverse_complement(sequence)

            for match in re.finditer(pattern, search_seq):
                start = match.start()
                end = match.end()

                if strand == '-':
                    # Adjust coordinates for reverse strand
                    start = len(sequence) - end
                    end = len(sequence) - match.start()

                # Simplified scoring (would need proper PWM for accurate scores)
                score = len(match.group())
                pvalue = 0.0001  # Placeholder

                if pvalue <= pval_threshold and len(motifs) < top_n:
                    motif_dict = {
                        "tf_name": tf_name,
                        "tf_family": motif_info["family"],
                        "motif_id": motif_info["motif_id"],
                        "score": score,
                        "pvalue": pvalue,
                        "strand": strand,
                    }

                    if return_positions:
                        motif_dict.update({
                            "start": start,
                            "end": end,
                            "matched_seq": sequence[start:end],
                        })

                    motifs.append(motif_dict)
                    tf_counts[tf_name] = tf_counts.get(tf_name, 0) + 1

    return {
        "motifs": motifs,
        "n_motifs": len(motifs),
        "unique_tfs": len(tf_counts),
        "tf_summary": tf_counts,
        "sequence_length": len(sequence),
        "pval_threshold": pval_threshold,
        "database": "fallback_basic",
        "note": "Using simplified fallback scanning. Install gReLU for full JASPAR.",
    }


def _reverse_complement(sequence: str) -> str:
    """Get reverse complement of DNA sequence."""
    complement = {'A': 'T', 'T': 'A', 'G': 'C', 'C': 'G', 'N': 'N'}
    return ''.join(complement.get(b, 'N') for b in reversed(sequence.upper()))


def get_jaspar_motif_info(
    motif_id: str,
) -> Dict[str, Any]:
    """
    Get information about a specific JASPAR motif.

    Args:
        motif_id: JASPAR matrix ID (e.g., "MA0499.2")

    Returns:
        Dict with motif information including consensus, TF name, etc.
    """
    try:
        from grelu.interpret.motifs import get_motif_database

        db = get_motif_database("JASPAR2024_CORE_vertebrates")

        for motif in db:
            if motif.get("id") == motif_id:
                return {
                    "motif_id": motif_id,
                    "tf_name": motif.get("name", "Unknown"),
                    "consensus": motif.get("consensus", ""),
                    "tf_class": motif.get("class", "Unknown"),
                    "family": motif.get("family", "Unknown"),
                    "species": motif.get("species", []),
                    "pwm": motif.get("pwm", None),
                }

        return {
            "error": f"Motif {motif_id} not found in database",
            "motif_id": motif_id,
        }

    except ImportError:
        return {
            "error": "gReLU not available for motif database access",
            "motif_id": motif_id,
        }


def summarize_motif_hits(
    motifs: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Summarize motif hits by TF family and name.

    Args:
        motifs: List of motif dicts from jaspar_scan

    Returns:
        Summary dict with counts and distributions
    """
    if not motifs:
        return {"error": "No motifs to summarize", "n_motifs": 0}

    tf_counts = {}
    family_counts = {}

    for m in motifs:
        tf = m.get("tf_name", "Unknown")
        family = m.get("tf_family", "Unknown")

        tf_counts[tf] = tf_counts.get(tf, 0) + 1
        family_counts[family] = family_counts.get(family, 0) + 1

    # Sort by count
    top_tfs = sorted(tf_counts.items(), key=lambda x: x[1], reverse=True)[:10]
    top_families = sorted(family_counts.items(), key=lambda x: x[1], reverse=True)

    return {
        "n_motifs": len(motifs),
        "unique_tfs": len(tf_counts),
        "unique_families": len(family_counts),
        "top_tfs": top_tfs,
        "family_distribution": dict(top_families),
        "tf_counts": tf_counts,
    }


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

JASPAR_TOOL_SCHEMAS = [
    {
        "name": "jaspar_scan",
        "description": (
            "Scan a DNA sequence for transcription factor binding motifs using the "
            "JASPAR database. Returns list of motif hits with TF names, scores, "
            "p-values, and positions. Useful for identifying what TFs might bind "
            "to a designed regulatory sequence."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sequence": {
                    "type": "string",
                    "description": "DNA sequence to scan (A, T, G, C only)"
                },
                "database": {
                    "type": "string",
                    "description": "JASPAR database to use",
                    "enum": ["JASPAR2024_CORE_vertebrates", "JASPAR2024_CORE_all",
                             "JASPAR2022_CORE_vertebrates"],
                    "default": "JASPAR2024_CORE_vertebrates"
                },
                "pval_threshold": {
                    "type": "number",
                    "description": "P-value threshold for motif hits",
                    "default": 0.0001
                },
                "top_n": {
                    "type": "integer",
                    "description": "Maximum number of motifs to return",
                    "default": 50
                }
            },
            "required": ["sequence"]
        }
    },
    {
        "name": "summarize_motif_hits",
        "description": (
            "Summarize motif hits by transcription factor and family. "
            "Shows distribution of TF binding sites in a sequence."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "motifs": {
                    "type": "array",
                    "description": "List of motif dicts from jaspar_scan"
                }
            },
            "required": ["motifs"]
        }
    }
]


# =============================================================================
# TOOL DISPATCHER
# =============================================================================

JASPAR_TOOL_FUNCTIONS = {
    "jaspar_scan": jaspar_scan,
    "get_jaspar_motif_info": get_jaspar_motif_info,
    "summarize_motif_hits": summarize_motif_hits,
}


def handle_jaspar_tool_call(
    tool_name: str,
    tool_input: Dict[str, Any]
) -> Dict[str, Any]:
    """Dispatch a JASPAR motif tool call."""
    if tool_name not in JASPAR_TOOL_FUNCTIONS:
        raise ValueError(
            f"Unknown tool: {tool_name}. "
            f"Available: {list(JASPAR_TOOL_FUNCTIONS.keys())}"
        )

    try:
        return JASPAR_TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }
