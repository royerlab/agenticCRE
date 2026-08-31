"""
Motif Validation Tools for Claude Agent SDK Integration.

This module provides tools for validating TF motifs by cross-referencing
with known cell-type markers from biological databases like ZFIN
(Zebrafish Information Network) and literature.

Key functions:
- validate_motifs: Cross-reference motifs with known markers
- get_known_markers: Get known marker TFs for a cell type

Usage:
    from agenticcre.sdk.tools.motif_validate_tools import validate_motifs

    result = validate_motifs(
        motifs=[{"tf_name": "MyoD", ...}, ...],
        target_celltype="myotome",
        species="zebrafish"
    )
    for m in result["validated_motifs"]:
        print(f"{m['tf_name']}: known_marker={m['known_marker']}")
"""

from typing import Any, Dict, List, Optional
import requests


# Known cell-type marker TFs (curated from literature)
# This serves as a fallback when ZFIN API is unavailable
KNOWN_MARKERS = {
    "zebrafish": {
        "myotome": {
            "markers": ["myod1", "myog", "myf5", "myf6", "mef2a", "mef2c", "mef2d",
                       "myh1", "acta1", "tnni2", "tnnc1", "tpm3"],
            "tf_families": ["bHLH", "MADS-box"],
            "evidence": "ZFIN expression patterns, literature"
        },
        "neural_crest": {
            "markers": ["sox10", "sox9a", "sox9b", "foxd3", "snai1a", "snai1b", "snai2",
                       "tfap2a", "tfap2c", "twist1a", "twist1b", "dlx2a", "dlx5a"],
            "tf_families": ["SOX", "Fox", "Zinc finger", "bHLH", "Homeodomain"],
            "evidence": "ZFIN expression patterns"
        },
        "notochord": {
            "markers": ["ta", "tbxta", "tbx6", "ntla", "noto", "foxa2", "shha", "col2a1a"],
            "tf_families": ["T-box", "Fox"],
            "evidence": "ZFIN, Stemple lab publications"
        },
        "neural_tube": {
            "markers": ["pax6a", "pax6b", "sox2", "sox3", "neurog1", "neurod1", "neurod4",
                       "ascl1a", "ascl1b", "olig2", "nkx2.2a"],
            "tf_families": ["Homeodomain", "SOX", "bHLH"],
            "evidence": "ZFIN expression patterns"
        },
        "blood_progenitors": {
            "markers": ["gata1a", "gata2a", "tal1", "lmo2", "runx1", "myb", "spi1a", "spi1b"],
            "tf_families": ["GATA", "bHLH", "Runt", "ETS"],
            "evidence": "ZFIN, Davidson lab publications"
        },
        "heart": {
            "markers": ["nkx2.5", "gata4", "gata5", "gata6", "tbx5a", "tbx5b", "mef2ca",
                       "hand2", "tbx20"],
            "tf_families": ["Homeodomain", "GATA", "T-box", "MADS-box", "bHLH"],
            "evidence": "ZFIN, Stainier lab publications"
        },
        "endoderm": {
            "markers": ["sox17", "foxa1", "foxa2", "foxa3", "gata5", "gata6", "hhex"],
            "tf_families": ["SOX", "Fox", "GATA", "Homeodomain"],
            "evidence": "ZFIN expression patterns"
        },
        "epidermis": {
            "markers": ["tp63", "dlx3b", "gata3", "krt4", "krt5"],
            "tf_families": ["p53", "Homeodomain", "GATA"],
            "evidence": "ZFIN expression patterns"
        },
        "lens_placode": {
            "markers": ["pax6a", "pax6b", "six3a", "six3b", "mab21l1", "prox1a", "foxe3"],
            "tf_families": ["Homeodomain", "Six", "Fox"],
            "evidence": "ZFIN, Fuhrmann lab publications"
        },
        "retina": {
            "markers": ["vsx2", "rx1", "rx2", "rx3", "six3a", "six6a", "pax6a", "crx"],
            "tf_families": ["Homeodomain", "Six"],
            "evidence": "ZFIN expression patterns"
        },
        "optic_cup": {
            "markers": ["pax6a", "pax6b", "sox2", "rax", "rx1", "rx2", "rx3", "six3a", "six3b",
                       "otx2", "otx2b", "vsx2", "lhx2b", "mab21l1", "mab21l2"],
            "tf_families": ["Homeodomain", "SOX", "Six", "LIM"],
            "evidence": "ZFIN expression patterns, eye development literature"
        },
        "optic cup": {
            "markers": ["pax6a", "pax6b", "sox2", "rax", "rx1", "rx2", "rx3", "six3a", "six3b",
                       "otx2", "otx2b", "vsx2", "lhx2b", "mab21l1", "mab21l2"],
            "tf_families": ["Homeodomain", "SOX", "Six", "LIM"],
            "evidence": "ZFIN expression patterns, eye development literature"
        },
        "eye": {
            "markers": ["pax6a", "pax6b", "sox2", "rax", "rx1", "rx2", "rx3", "six3a", "six3b",
                       "otx2", "otx2b", "vsx2", "lhx2b", "crx", "nr2e3", "nrl"],
            "tf_families": ["Homeodomain", "SOX", "Six", "Nuclear receptor"],
            "evidence": "ZFIN expression patterns"
        },
        # ---------- Somitogenesis and mesoderm ----------
        "somite": {
            "markers": ["mesp-a", "mesp-b", "mesp-ba", "mesp-bb", "tbx6", "tbx6l", "her1", "her7",
                       "ripply1", "ripply2", "msgn1", "tbx24", "myf5", "myod1", "pax3a", "pax7a",
                       "dmrt2a", "foxc1a", "foxc1b", "mespaa", "mespab"],
            "tf_families": ["bHLH", "T-box", "Homeodomain", "Fox", "DMRT"],
            "evidence": "ZFIN expression patterns, Oates lab somitogenesis clock publications"
        },
        "presomitic_mesoderm": {
            "markers": ["msgn1", "tbx6", "tbx6l", "her1", "her7", "hes6", "deltaC", "deltaD",
                       "notch1a", "tbx16", "spt", "ntla", "fgf8a", "wnt3a", "cdx4", "cdx1a",
                       "draculin", "eve1", "mixl1", "eomesa"],
            "tf_families": ["bHLH", "T-box", "Homeodomain", "Notch pathway"],
            "evidence": "ZFIN expression patterns, segmentation clock literature"
        },
        "tailbud": {
            "markers": ["ntla", "ta", "tbxta", "tbx16", "spt", "cdx4", "cdx1a", "wnt3a", "wnt8a",
                       "fgf8a", "eve1", "msgn1", "brachyury", "sox2", "noto", "tbx6", "flh",
                       "mixl1", "eomesa", "draculin"],
            "tf_families": ["T-box", "Homeodomain", "SOX", "bHLH"],
            "evidence": "ZFIN expression patterns, posterior body formation literature"
        },
        # ---------- Brain regions ----------
        "hindbrain": {
            "markers": ["krox20", "egr2b", "hoxb1a", "hoxb1b", "hoxb2a", "hoxb3a", "hoxb4a",
                       "hoxa2b", "hoxa3a", "mafba", "valentino", "pax2a", "fgf3", "fgf8a",
                       "gbx1", "gbx2", "irx3a", "irx7", "en2a", "en2b", "atoh1a", "ptf1a"],
            "tf_families": ["Homeodomain", "Hox", "Zinc finger", "bHLH", "MAF"],
            "evidence": "ZFIN expression patterns, rhombomere patterning literature"
        },
        "forebrain": {
            "markers": ["emx1", "emx2", "emx3", "foxg1a", "foxg1b", "dlx1a", "dlx2a", "dlx5a",
                       "dlx6a", "nkx2.1a", "nkx2.1b", "lhx6a", "lhx8a", "six3a", "six3b",
                       "pax6a", "pax6b", "otx2", "otx2b", "arxa", "gsx2", "fezf2"],
            "tf_families": ["Homeodomain", "Fox", "Zinc finger", "LIM"],
            "evidence": "ZFIN expression patterns, telencephalon development literature"
        },
        "midbrain": {
            "markers": ["pax2a", "pax2b", "en2a", "en2b", "otx2", "otx2b", "wnt1", "fgf8a",
                       "gbx1", "gbx2", "irx1a", "irx1b", "lmx1ba", "lmx1bb", "her5", "dbx1a",
                       "pax5", "pax8", "nr4a2b", "pitx3"],
            "tf_families": ["Homeodomain", "bHLH", "LIM", "Nuclear receptor"],
            "evidence": "ZFIN expression patterns, midbrain-hindbrain boundary literature"
        },
        # ---------- Endodermal organ progenitors ----------
        "liver_progenitor": {
            "markers": ["prox1a", "prox1b", "hhex", "foxa1", "foxa2", "foxa3", "gata6", "gata4",
                       "nr5a2", "onecut1", "onecut3", "hnf4a", "tbx3a", "sox17", "cebpa",
                       "hlx1", "nr1h4"],
            "tf_families": ["Homeodomain", "Fox", "GATA", "Nuclear receptor", "bZIP"],
            "evidence": "ZFIN expression patterns, Stainier lab liver development publications"
        },
        "pancreas_progenitor": {
            "markers": ["pdx1", "ptf1a", "sox9b", "nkx2.2a", "nkx6.1", "pax6b", "mnx1", "hb9",
                       "neurod1", "insm1a", "insm1b", "arxa", "hnf1ba", "isl1", "gata6",
                       "hnf4a", "onecut1", "foxa2", "foxa3", "rfx6"],
            "tf_families": ["Homeodomain", "bHLH", "SOX", "GATA", "Fox"],
            "evidence": "ZFIN expression patterns, Stainier lab pancreas development publications"
        },
        # ---------- Specialized cell types ----------
        "ionocyte": {
            "markers": ["foxi3a", "foxi3b", "gcm2", "atp1a1a.4", "atp1b1b", "slc12a10.2",
                       "ca2", "ca15a", "trpv6", "kcnj1a.1", "clcn2c", "foxi1", "grhl2b",
                       "dlc", "jagged1b", "notch3"],
            "tf_families": ["Fox", "GCM", "Zinc finger", "Grainyhead"],
            "evidence": "ZFIN expression patterns, Bhatt lab ionocyte publications"
        },
        "pharyngeal_arch": {
            "markers": ["dlx2a", "dlx2b", "dlx3b", "dlx4a", "dlx4b", "dlx5a", "dlx6a",
                       "hand2", "msx1a", "msx1b", "msx2a", "msx2b", "nkx3.2", "barx1",
                       "sox9a", "sox9b", "runx2a", "runx2b", "twist1a", "twist1b",
                       "tfap2a", "hoxa2b", "hoxb2a", "bapx1", "gsc", "pitx1", "pitx2"],
            "tf_families": ["Homeodomain", "bHLH", "SOX", "Runt", "Hox", "AP-2"],
            "evidence": "ZFIN expression patterns, Nusslein-Volhard/Kimmel pharyngeal arch literature"
        },
        # ---------- Lateral plate mesoderm ----------
        "lateral_plate_mesoderm": {
            "markers": ["drl", "hand2", "tbx5a", "foxf1", "eomesa", "foxh1", "mixl1",
                       "gata5", "gata6", "lmo2"],
            "tf_families": ["Zinc finger", "T-box", "Forkhead", "Homeodomain", "GATA"],
            "evidence": "Mosimann 2015, Prummel 2019, tissue groups JSON"
        },
    },
    "human": {
        "muscle": {
            "markers": ["MYOD1", "MYOG", "MYF5", "MYF6", "MEF2A", "MEF2C", "MEF2D"],
            "tf_families": ["bHLH", "MADS-box"],
            "evidence": "GTEx, ENCODE"
        },
        # Add more human cell types as needed
    },
}


#: Declared orthologue / historical-alias groups. Each tuple names ONE gene
#: under every symbol it is known by, so that a scanned PWM name can match a
#: curated marker written under a different symbol. Matching is exact
#: normalized equality, either directly or within one of these groups.
#:
#: This map exists because marker matching used to be a bidirectional
#: substring test (``normalized_name in m or m in normalized_name``). The
#: zebrafish notochord marker list contains the two-letter gene symbol
#: ``ta`` (the old name for ``tbxta``), so on the real 879-PWM JASPAR2024
#: CORE vertebrates set that test credited 23 names as known notochord
#: markers with relevance_score 1.0 and evidence "ZFIN, Stemple lab
#: publications". Only FOXA2, NOTO, Tbx6 and TBXT were genuine; GATA1-6,
#: STAT1-6, TAL1 and DMRTA1/2 all collided on "ta".
#:
#: Add an entry only for an orthologue or historical rename you can cite.
#: Equality plus this map is the ONLY partial matching allowed here.
TF_ALIAS_GROUPS: tuple = (
    # Brachyury. Human TBXT (historical symbol T) == zebrafish tbxta,
    # previously named ta / ntla.
    ("tbxt", "t", "tbxta", "ta", "ntla", "brachyury"),
    # MyoD. JASPAR names the PWM "MyoD"; marker lists use myod1.
    ("myod1", "myod", "myf3"),
)

#: normalized symbol -> the full alias group it belongs to.
_ALIAS_LOOKUP: Dict[str, frozenset] = {
    name: frozenset(group)
    for group in TF_ALIAS_GROUPS
    for name in group
}


def _normalize_tf_name(tf_name: str) -> str:
    """Normalize a TF name for comparison.

    Lowercasing only. It does NOT strip paralogue suffixes -- the old suffix
    loop here ``break``ed without modifying anything, so it never did -- and
    callers must not rely on it to bridge symbol differences. Use
    ``_matching_markers`` for that.
    """
    return tf_name.strip().lower()


def _matching_markers(tf_name: str, known_markers) -> set:
    """Return the normalized markers in ``known_markers`` that ``tf_name`` is.

    Exact normalized equality, widened only by the declared alias groups in
    ``TF_ALIAS_GROUPS``. Never a substring test: a substring test credits
    every PWM whose name happens to contain a short marker symbol.
    """
    normalized = _normalize_tf_name(tf_name)
    candidates = _ALIAS_LOOKUP.get(normalized, frozenset([normalized]))
    return set(candidates) & set(known_markers)


def get_known_markers(
    target_celltype: str,
    species: str = "zebrafish",
) -> Dict[str, Any]:
    """
    Get known marker transcription factors for a cell type.

    Args:
        target_celltype: Target cell type name (e.g., 'myotome')
        species: Species name (default: 'zebrafish')

    Returns:
        Dict with:
            - markers: List of known marker TF names
            - tf_families: List of TF families enriched in this cell type
            - evidence: Source of information
            - n_markers: Number of markers
    """
    # Normalize celltype name
    celltype_lower = target_celltype.lower()

    if species not in KNOWN_MARKERS:
        return {
            "error": f"Species '{species}' not in database",
            "available_species": list(KNOWN_MARKERS.keys()),
        }

    species_markers = KNOWN_MARKERS[species]

    # Try exact match first
    if celltype_lower in species_markers:
        info = species_markers[celltype_lower]
        return {
            "celltype": target_celltype,
            "species": species,
            "markers": info["markers"],
            "tf_families": info["tf_families"],
            "evidence": info["evidence"],
            "n_markers": len(info["markers"]),
        }

    # Try partial match
    for ct, info in species_markers.items():
        if celltype_lower in ct or ct in celltype_lower:
            return {
                "celltype": ct,
                "matched_from": target_celltype,
                "species": species,
                "markers": info["markers"],
                "tf_families": info["tf_families"],
                "evidence": info["evidence"],
                "n_markers": len(info["markers"]),
            }

    return {
        "error": f"Cell type '{target_celltype}' not found in {species} database",
        "available_celltypes": list(species_markers.keys()),
        "species": species,
    }


def validate_motifs(
    motifs: List[Dict[str, Any]],
    target_celltype: str,
    species: str = "zebrafish",
    query_zfin: bool = True,
) -> Dict[str, Any]:
    """
    Validate motifs by cross-referencing with known cell-type markers.

    This function checks whether discovered TF motifs correspond to known
    marker genes for the target cell type. This provides biological validation
    that the designed sequence contains relevant regulatory elements.

    Args:
        motifs: List of motif dicts, each with at least 'tf_name' key
               (e.g., from jaspar_scan or tfmodisco_discover)
        target_celltype: Target cell type (e.g., 'myotome')
        species: Species name (default: 'zebrafish')
        query_zfin: If True, query ZFIN API for additional validation

    Returns:
        Dict with:
            - validated_motifs: List of validated motif dicts, each with:
                - tf_name: TF name from input
                - known_marker: True if TF is a known marker
                - marker_for: List of cell types this TF is a marker for
                - evidence: Source of evidence
                - relevance_score: 0-1 score of relevance to target
            - unexpected_motifs: Motifs not known as markers (may be novel)
            - missing_expected: Expected markers not found in motifs
            - summary: Text summary of validation
            - validation_stats: Statistics about the validation

    Example:
        >>> motifs = jaspar_scan(sequence)["motifs"]
        >>> result = validate_motifs(motifs, "myotome", "zebrafish")
        >>> print(result["summary"])
        "8 of 15 motifs are known myotome markers"
    """
    if not motifs:
        return {
            "error": "No motifs provided for validation",
            "validated_motifs": [],
        }

    # Get known markers for target cell type
    markers_info = get_known_markers(target_celltype, species)

    if "error" in markers_info:
        # Can't validate without marker database
        return {
            "validated_motifs": [
                {"tf_name": m.get("tf_name", "Unknown"), "known_marker": None,
                 "note": "Could not validate - cell type not in database"}
                for m in motifs
            ],
            "error": markers_info["error"],
            "target_celltype": target_celltype,
        }

    known_markers = set(_normalize_tf_name(m) for m in markers_info["markers"])
    expected_families = set(markers_info["tf_families"])

    # Validate each motif
    validated_motifs = []
    unexpected_motifs = []
    found_markers = set()

    for motif in motifs:
        tf_name = motif.get("tf_name", "Unknown")
        tf_family = motif.get("tf_family", "Unknown")

        # Check if this TF is a known marker. Exact equality, widened only
        # by the declared alias groups -- see TF_ALIAS_GROUPS.
        matched = _matching_markers(tf_name, known_markers)
        is_known_marker = bool(matched)

        # Check if family is expected
        is_expected_family = tf_family in expected_families

        # Calculate relevance score
        if is_known_marker:
            relevance_score = 1.0
            # Record the MARKER that matched, not the scanned name, so
            # missing_expected stays honest across alias groups.
            found_markers.update(matched)
        elif is_expected_family:
            relevance_score = 0.5
        else:
            relevance_score = 0.1

        validated_motif = {
            "tf_name": tf_name,
            "tf_family": tf_family,
            "known_marker": is_known_marker,
            "expected_family": is_expected_family,
            "relevance_score": relevance_score,
        }

        # Add position info if present
        for key in ["start", "end", "strand", "score", "pvalue"]:
            if key in motif:
                validated_motif[key] = motif[key]

        if is_known_marker:
            validated_motif["evidence"] = markers_info["evidence"]
            validated_motif["marker_for"] = [target_celltype]
            validated_motifs.append(validated_motif)
        else:
            unexpected_motifs.append(validated_motif)

    # Find missing expected markers
    missing_expected = [
        m for m in markers_info["markers"]
        if _normalize_tf_name(m) not in found_markers
    ]

    # Compute statistics
    n_validated = len(validated_motifs)
    n_total = len(motifs)
    validation_rate = n_validated / n_total if n_total > 0 else 0

    # Summary
    summary = f"{n_validated} of {n_total} motifs are known {target_celltype} markers"
    if missing_expected:
        summary += f". Missing expected: {', '.join(missing_expected[:5])}"
        if len(missing_expected) > 5:
            summary += f" (+{len(missing_expected) - 5} more)"

    # Query ZFIN for additional information (if enabled and available)
    zfin_info = None
    if query_zfin and species == "zebrafish":
        try:
            zfin_info = _query_zfin_markers(target_celltype)
        except Exception:
            zfin_info = {"note": "ZFIN query failed"}

    return {
        "validated_motifs": validated_motifs,
        "unexpected_motifs": unexpected_motifs,
        "missing_expected": missing_expected,
        "target_celltype": target_celltype,
        "species": species,
        "summary": summary,
        "validation_stats": {
            "n_validated": n_validated,
            "n_unexpected": len(unexpected_motifs),
            "n_total": n_total,
            "validation_rate": validation_rate,
            "n_missing_expected": len(missing_expected),
        },
        "zfin_info": zfin_info,
    }


def _query_zfin_markers(
    celltype: str,
    timeout: int = 10,
) -> Dict[str, Any]:
    """
    Query ZFIN API for cell-type specific marker genes.

    Note: This is a simplified implementation. Full ZFIN API integration
    would require more sophisticated queries.
    """
    try:
        # ZFIN API endpoint for gene expression
        # This is a placeholder - actual ZFIN API requires different approach
        base_url = "https://zfin.org/action/marker/search"

        # For now, return placeholder
        return {
            "source": "ZFIN",
            "query": celltype,
            "note": "Direct ZFIN API integration pending. Using curated database.",
        }

    except Exception as e:
        return {
            "error": f"ZFIN query failed: {str(e)}",
        }


def compare_to_literature(
    tf_name: str,
    target_celltype: str,
    species: str = "zebrafish",
) -> Dict[str, Any]:
    """
    Get literature evidence for a TF's role in a cell type.

    Args:
        tf_name: Transcription factor name
        target_celltype: Cell type of interest
        species: Species name

    Returns:
        Dict with literature evidence and relevance assessment
    """
    # Simplified implementation - would integrate with PubMed/ZFIN in production
    markers_info = get_known_markers(target_celltype, species)
    if "error" in markers_info:
        return {"error": markers_info["error"]}

    known_markers = {_normalize_tf_name(m) for m in markers_info["markers"]}

    # Same guard as validate_motifs. Fixing only one of the two copies moves
    # the substring bug rather than removing it.
    is_known = bool(_matching_markers(tf_name, known_markers))

    return {
        "tf_name": tf_name,
        "target_celltype": target_celltype,
        "is_known_marker": is_known,
        "evidence_source": markers_info["evidence"] if is_known else "No direct evidence",
        "expected_tf_families": markers_info.get("tf_families", []),
        "suggestion": "See ZFIN or relevant literature for detailed evidence" if is_known else
                     "Consider experimental validation for this TF",
    }


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

MOTIF_VALIDATE_TOOL_SCHEMAS = [
    {
        "name": "validate_motifs",
        "description": (
            "Validate discovered TF motifs by cross-referencing with known cell-type "
            "marker databases (ZFIN for zebrafish). Checks whether motifs in a designed "
            "sequence correspond to known regulatory factors for the target cell type. "
            "Returns validation status and relevance scores for each motif."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "motifs": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "tf_name": {"type": "string"},
                            "tf_family": {"type": "string"}
                        },
                        "required": ["tf_name"]
                    },
                    "description": "List of motifs from jaspar_scan or tfmodisco_discover"
                },
                "target_celltype": {
                    "type": "string",
                    "description": "Target cell type (e.g., 'myotome')"
                },
                "species": {
                    "type": "string",
                    "description": "Species name",
                    "default": "zebrafish",
                    "enum": ["zebrafish", "human", "mouse"]
                }
            },
            "required": ["motifs", "target_celltype"]
        }
    },
    {
        "name": "get_known_markers",
        "description": (
            "Get list of known marker transcription factors for a cell type. "
            "Returns TF names and families that are known to be active in the "
            "specified cell type based on literature and databases."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "target_celltype": {
                    "type": "string",
                    "description": "Target cell type name"
                },
                "species": {
                    "type": "string",
                    "description": "Species name",
                    "default": "zebrafish"
                }
            },
            "required": ["target_celltype"]
        }
    }
]


# =============================================================================
# TOOL DISPATCHER
# =============================================================================

MOTIF_VALIDATE_TOOL_FUNCTIONS = {
    "validate_motifs": validate_motifs,
    "get_known_markers": get_known_markers,
    "compare_to_literature": compare_to_literature,
}


def handle_motif_validate_tool_call(
    tool_name: str,
    tool_input: Dict[str, Any]
) -> Dict[str, Any]:
    """Dispatch a motif validation tool call."""
    if tool_name not in MOTIF_VALIDATE_TOOL_FUNCTIONS:
        raise ValueError(
            f"Unknown tool: {tool_name}. "
            f"Available: {list(MOTIF_VALIDATE_TOOL_FUNCTIONS.keys())}"
        )

    try:
        return MOTIF_VALIDATE_TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }
