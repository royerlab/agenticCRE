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

from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


# ---------------------------------------------------------------------------
# JASPAR PWM loading
#
# gReLU >= 1.1 removed ``grelu.interpret.motifs.get_motif_database``. JASPAR
# PWMs now come from ``grelu.io.motifs.get_jaspar`` (pyjaspar-backed, works
# offline; 879 PWMs for JASPAR2024 CORE vertebrates). The old import raised
# ImportError, and jaspar_scan's ``except ImportError`` branch routed every
# call to a 3-motif consensus-regex demo scanner (MyoD "CANNTG", Mef2, SRF)
# whose hits were then relabelled JASPAR2024 by comp_bio_tools.fimo_scan.
#
# The gReLU branch was dead twice over independently of that import: it
# passed ``sequences=`` / ``pval_threshold=`` against a real signature of
# ``(seqs, motifs, names, seq_ids, pthresh, rc, ...)``, and it iterated a
# pandas DataFrame expecting dicts. Fixing the import alone would not have
# produced a working scan.
# ---------------------------------------------------------------------------

#: ``database`` argument -> keyword arguments for ``get_jaspar``.
_JASPAR_DB_SPECS: Dict[str, Dict[str, Optional[str]]] = {
    "JASPAR2024_CORE_vertebrates": {
        "release": "JASPAR2024",
        "tax_group": "vertebrates",
    },
    "JASPAR2024_CORE_all": {"release": "JASPAR2024", "tax_group": None},
    "JASPAR2022_CORE_vertebrates": {
        "release": "JASPAR2022",
        "tax_group": "vertebrates",
    },
}

#: Release label per ``database``. Downstream consumers use this to prefix
#: accessions, so that a hit is never attributed to a release that did not
#: produce it.
JASPAR_RELEASE_BY_DATABASE: Dict[str, str] = {
    name: str(spec["release"]) for name, spec in _JASPAR_DB_SPECS.items()
}

#: pip extra that installs the PWM backend. ``grelu`` and ``pyjaspar`` are
#: NOT core dependencies (grelu drags torch), so a plain
#: ``pip install -e .'[dev]'`` cannot scan. Named in the error so the caller
#: does not have to guess.
MOTIF_EXTRA_HINT = (
    "Install the PWM backend with `pip install -e .'[motifs]'` "
    "(grelu + pyjaspar)."
)

#: Cap on the number of hits any adapter puts into one payload. The Run3
#: corpus lost 12 calls to oversized returns against a 1 MB SDK buffer; a
#: 1500 bp scan at p=1e-3 yields thousands of hits through the fimo_scan
#: match schema. Hits are p-value sorted before truncation, and every
#: truncated return declares ``n_hits_total`` beside ``n_matches``.
MAX_MOTIF_HITS_RETURNED = 500

#: Negative-evidence wording that must travel with every successful scan.
#: ``jaspar_scan`` has no organism parameter and hardwires
#: tax_group='vertebrates', so a zebrafish sequence comes back labelled with
#: human gene symbols. Kept as its own string rather than imported from
#: comp_bio_tools, to avoid an import cycle between the two modules.
COVERAGE_CAVEAT = (
    "Absence of a motif hit at this threshold/database does NOT mean the "
    "TF cannot bind. PWMs are imperfect summaries of in-vitro selection "
    "data; TF binding depends on chromatin context, cooperative "
    "interactions, and PTMs no scan captures. This tool scans JASPAR CORE "
    "vertebrates and has no organism parameter: TF names are the JASPAR "
    "(largely human/mouse) symbols, and JASPAR2024 lacks explicit "
    "zebrafish motifs for the OTX/EN/GBX/LMX/DMBX/IRX families. For a "
    "zebrafish sequence, re-scan with fimo_scan(motif_db='cisbp') before "
    "making any claim about those families."
)


@lru_cache(maxsize=4)
def _load_jaspar_pwms(database: str) -> Dict[str, Any]:
    """Load one JASPAR release as ``{"<accession>_<tf>": PPM}``.

    Each PPM is a ``(4, L)`` numpy array. Cached: a load costs a few
    seconds and callers scan many sequences.
    """
    from grelu.io.motifs import get_jaspar

    if database not in _JASPAR_DB_SPECS:
        raise ValueError(
            f"Unknown JASPAR database {database!r}; expected one of "
            f"{sorted(_JASPAR_DB_SPECS)}."
        )
    spec = _JASPAR_DB_SPECS[database]
    return get_jaspar(
        release=spec["release"],
        collection="CORE",
        tax_group=spec["tax_group"],
    )


def _split_jaspar_motif_name(name: str) -> Tuple[str, str]:
    """Split gReLU's ``"<accession>_<tf_name>"`` motif key into its parts."""
    accession, _, tf_name = name.partition("_")
    return accession, (tf_name or accession)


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
        top_n: Maximum number of motifs to return (default: 50). Hits are
               sorted by p-value ascending BEFORE this cut, so the strongest
               hits survive truncation.
        return_positions: If True, include hit positions (default: True)

    Returns:
        Dict with:
            - motifs: List of motif hit dicts, each containing:
                - tf_name: Transcription factor name
                - tf_family: TF family (e.g., "bHLH", "Homeodomain")
                - motif_id: JASPAR matrix ID (e.g., "MA0499.3")
                - score: FIMO log-odds score
                - pvalue: FIMO p-value of the match
                - start: Start position in sequence
                - end: End position in sequence
                - strand: Strand (+/-)
                - matched_seq: Matched sequence fragment
            - n_motifs: Number of motif hits returned (after top_n)
            - n_hits_total: Number of hits found before truncation
            - unique_tfs: Number of unique TFs among the returned hits
            - n_motifs_scanned: Number of PWMs scanned (NOT the number that hit)
            - tf_summary: Dict mapping TF name to hit count
            - sequence_length: Length of input sequence
            - coverage_caveat: Negative-evidence wording; see COVERAGE_CAVEAT

        On failure the dict carries ``error`` and NO ``motifs`` key. An error
        means the scan did not run: treat motif evidence as UNAVAILABLE, not
        as absence of motifs.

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
        motif_ppms = _load_jaspar_pwms(database)
    except Exception as exc:  # noqa: BLE001 - report the cause, never degrade
        return {
            "error": (
                f"JASPAR PWM database {database!r} could not be loaded "
                f"({type(exc).__name__}: {exc}). No scan was performed: treat "
                "motif evidence as UNAVAILABLE, not as absence of motifs. "
                f"{MOTIF_EXTRA_HINT}"
            ),
            "database": database,
            "n_motifs_scanned": 0,
            "sequence_length": len(sequence),
        }

    try:
        from grelu.interpret.motifs import scan_sequences

        hits = scan_sequences(
            seqs=[sequence],
            motifs=motif_ppms,
            pthresh=pval_threshold,
        )
    except Exception as exc:  # noqa: BLE001
        return {
            "error": (
                f"Motif scanning failed ({type(exc).__name__}: {exc}). Treat "
                "motif evidence as UNAVAILABLE, not as absence of motifs. "
                f"{MOTIF_EXTRA_HINT}"
            ),
            "database": database,
            "n_motifs_scanned": len(motif_ppms),
            "sequence_length": len(sequence),
        }

    # ``scan_sequences`` returns a DataFrame; an empty frame carries no columns.
    if len(hits) > 0:
        records = hits.sort_values("fimo_p-value", kind="stable").to_dict("records")
    else:
        records = []

    motifs: List[Dict[str, Any]] = []
    tf_counts: Dict[str, int] = {}

    for hit in records[:top_n]:
        motif_id, tf_name = _split_jaspar_motif_name(str(hit.get("motif", "")))

        motif_dict = {
            "tf_name": tf_name,
            "tf_family": _infer_tf_family(tf_name),
            "motif_id": motif_id,
            "score": float(hit.get("fimo_score", 0.0)),
            "pvalue": float(hit.get("fimo_p-value", 1.0)),
            "strand": hit.get("strand", "+"),
        }

        if return_positions:
            motif_dict.update({
                "start": int(hit.get("start", 0)),
                "end": int(hit.get("end", 0)),
                "matched_seq": str(hit.get("matched_seq", "")),
            })

        motifs.append(motif_dict)
        tf_counts[tf_name] = tf_counts.get(tf_name, 0) + 1

    return {
        "motifs": motifs,
        "n_motifs": len(motifs),
        "n_hits_total": len(records),
        "hits_truncated": len(records) > len(motifs),
        "unique_tfs": len(tf_counts),
        "n_motifs_scanned": len(motif_ppms),
        "tf_summary": tf_counts,
        "sequence_length": len(sequence),
        "pval_threshold": pval_threshold,
        "database": database,
        "coverage_caveat": COVERAGE_CAVEAT,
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
        motif_id: JASPAR matrix ID (e.g., "MA0499.3")

    Returns:
        Dict with motif information: ``tf_name``, ``consensus``, ``pwm``
        (the ``(4, L)`` position frequency matrix, as the MCP tool
        description promises), ``length``, ``family``.

    Note:
        ``MA0499.2`` is not in JASPAR2024 CORE vertebrates; the release
        carries ``MA0499.3_MYOD1``. That accession was only ever printed by
        the removed demo scanner.
    """
    try:
        from grelu.interpret.motifs import motifs_to_strings

        db = _load_jaspar_pwms("JASPAR2024_CORE_vertebrates")
    except Exception as exc:  # noqa: BLE001
        return {
            "error": (
                f"JASPAR PWM database could not be loaded "
                f"({type(exc).__name__}: {exc}). {MOTIF_EXTRA_HINT}"
            ),
            "motif_id": motif_id,
        }

    for name, ppm in db.items():
        accession, tf_name = _split_jaspar_motif_name(name)
        if accession != motif_id:
            continue
        consensus = motifs_to_strings({name: ppm})
        if isinstance(consensus, (list, tuple)):
            consensus = consensus[0] if consensus else ""
        matrix = np.asarray(ppm)
        return {
            "motif_id": accession,
            "tf_name": tf_name,
            "consensus": consensus,
            "tf_class": "Unknown",
            "family": _infer_tf_family(tf_name),
            "species": [],
            "pwm": matrix,
            "length": int(matrix.shape[1]),
        }

    return {
        "error": f"Motif {motif_id} not found in database",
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
