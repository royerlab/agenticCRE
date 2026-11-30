"""
MCP server for analysis tools.

Wraps motif scanning, de novo discovery, motif validation, and sequence
naturalness scoring as MCP tools.

Tools (15):
- jaspar_scan: Scan for known TF binding motifs (JASPAR)
- get_jaspar_motif_info: Get details for a specific JASPAR motif
- summarize_motif_hits: Summarize motif hits by TF family
- tfmodisco_discover: De novo motif discovery
- interpret_tfmodisco_results: Interpret discovered patterns
- validate_motifs: Cross-reference motifs with known markers
- get_known_markers: Get known TF markers for a cell type
- compare_to_literature: Compare TF list to published markers
- polygraph_score: Score sequence naturalness
- compare_naturalness: Compare naturalness of two sets
- quick_ood_score: Quick OOD scoring
- batch_ood_analysis: Batch OOD analysis
- compute_qc_score: Composite QC report (M4)
- fimo_scan: Motif scan with HOCOMOCO v12 default (PR-E.2, D-7)
- classify_tfs: TF role classifier (PR-E.2, D-7)
"""

import asyncio
import json
import os
from typing import Any, Dict

from claude_agent_sdk import tool
from agenticcre.mcp.server_factory import create_sdk_mcp_server

from agenticcre.mcp.schema_utils import enrich_description

# Lazy imports
_jaspar = None
_tfmodisco = None
_motif_validate = None
_polygraph = None
_polygraph_new = None
_motif = None
_fimo = None
_tf_classifier = None
_motif_window = None


def _get_motif_window():
    global _motif_window
    if _motif_window is None:
        from agenticcre.sdk.tools import motif_window_tools as _motif_window
    return _motif_window


def _get_fimo():
    """Lazy import of the comp-biologist motif/FIMO helpers (PR-E.2)."""
    global _fimo
    if _fimo is None:
        from agenticcre.sdk.tools import comp_bio_tools as _fimo
    return _fimo


def _get_tf_classifier():
    """Lazy import of the TF classifier (PR-E.2)."""
    global _tf_classifier
    if _tf_classifier is None:
        from agenticcre.sdk.tools import comp_bio_tools as _tf_classifier
    return _tf_classifier


def _get_jaspar():
    global _jaspar
    if _jaspar is None:
        from agenticcre.sdk.tools import jaspar_tools as _jaspar
    return _jaspar


def _get_tfmodisco():
    global _tfmodisco
    if _tfmodisco is None:
        from agenticcre.sdk.tools import tfmodisco_tools as _tfmodisco
    return _tfmodisco


def _get_motif_validate():
    global _motif_validate
    if _motif_validate is None:
        from agenticcre.sdk.tools import motif_validate_tools as _motif_validate
    return _motif_validate


def _get_polygraph():
    global _polygraph
    if _polygraph is None:
        from agenticcre.sdk.tools import polygraph_tools as _polygraph
    return _polygraph


def _get_polygraph_new():
    global _polygraph_new
    if _polygraph_new is None:
        import agenticcre.polygraph
        _polygraph_new = agenticcre.polygraph
    return _polygraph_new


def _get_motif():
    global _motif
    if _motif is None:
        from agenticcre.sdk.tools import motif_tools as _motif
    return _motif


# ---------------------------------------------------------------------------
# JASPAR tools
# ---------------------------------------------------------------------------

@tool(
    "jaspar_scan",
    enrich_description(
        "Scan a DNA sequence for transcription factor binding motifs using the "
        "JASPAR database. Returns motif hits with TF names, scores, p-values, "
        "and positions",
        "jaspar_scan",
        when_to_use="Use after optimization to identify TF binding sites in designed sequences",
    ),
    {
        "type": "object",
        "properties": {
            "sequence": {
                "type": "string",
                "description": "DNA sequence to scan for motifs",
            },
            "database": {
                "type": "string",
                "enum": ["JASPAR2024_CORE_vertebrates", "JASPAR2024_CORE_all", "JASPAR2022_CORE_vertebrates"],
                "description": "JASPAR database to use",
                "default": "JASPAR2024_CORE_vertebrates",
            },
            "pval_threshold": {
                "type": "number",
                "description": "P-value threshold for motif hits (default: 0.0001)",
                "default": 0.0001,
            },
            "top_n": {
                "type": "integer",
                "description": (
                    "Maximum number of hits to return (default: 50). "
                    "Hits are ranked by p-value first, so the most "
                    "significant ones are kept. The tool returns them in "
                    "ascending p-value order. n_hits_before_top_n reports "
                    "how many hits passed pval_threshold."
                ),
                "default": 50,
            },
        },
        "required": ["sequence"],
    },
)
async def jaspar_scan_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_jaspar()
    result = await asyncio.to_thread(mod.jaspar_scan, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "get_jaspar_motif_info",
    enrich_description(
        "Get detailed information about a specific JASPAR motif by its ID. "
        "Returns the position frequency matrix, consensus sequence, and metadata",
        "get_jaspar_motif_info",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "motif_id": {
                "type": "string",
                "description": "JASPAR motif ID (e.g., 'MA0004.1')",
            },
        },
        "required": ["motif_id"],
    },
)
async def get_jaspar_motif_info_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_jaspar()
    result = await asyncio.to_thread(mod.get_jaspar_motif_info, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "summarize_motif_hits",
    enrich_description(
        "Summarize motif hits by transcription factor and family. "
        "Shows distribution of TF binding sites in a sequence",
        "summarize_motif_hits",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "motifs": {
                "type": "array",
                "description": "List of motif dicts from jaspar_scan",
            },
        },
        "required": ["motifs"],
    },
)
async def summarize_motif_hits_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_jaspar()
    result = await asyncio.to_thread(mod.summarize_motif_hits, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# TFmodisco tools
# ---------------------------------------------------------------------------

@tool(
    "tfmodisco_discover",
    enrich_description(
        "De novo motif discovery. Runs TF-MoDISco through the modiscolite "
        "package on the importance scores you supply. If modiscolite is "
        "missing, the tool instead groups identical 11-mers from "
        "high-importance windows and returns fallback_used=true with "
        "method='exact_11mer_clusters'. Read the method field before you "
        "cite a pattern as a TF-MoDISco motif",
        "tfmodisco_discover",
        prerequisites="Requires ISM or gradient importance scores",
    ),
    {
        "type": "object",
        "properties": {
            "sequences": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of DNA sequences that were analyzed",
            },
            "ism_scores": {
                "type": "array",
                "description": "ISM importance scores, shape (n_seqs, seq_len, 4)",
            },
            "top_n_patterns": {
                "type": "integer",
                "description": "Maximum patterns to discover (default: 20)",
                "default": 20,
            },
            "min_seqlets": {
                "type": "integer",
                "description": "Minimum seqlets to support a pattern (default: 10)",
                "default": 10,
            },
            "min_metacluster_size": {
                "type": "integer",
                "description": (
                    "Seqlets a metacluster needs before TF-MoDISco clusters it "
                    "(default: 20). modiscolite's own default is 100, which "
                    "returns no patterns on a few dozen designed sequences. "
                    "Raise it for genome-scale input"
                ),
                "default": 20,
            },
        },
        "required": ["sequences"],
    },
)
async def tfmodisco_discover_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_tfmodisco()
    result = await asyncio.to_thread(mod.tfmodisco_discover, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "interpret_tfmodisco_results",
    enrich_description(
        "Interpret TFmodisco patterns by comparing to known JASPAR motifs. "
        "Identifies potential TF matches for discovered patterns. Every "
        "interpretation carries the method field of its pattern and the "
        "payload carries fallback_used; read them before you call any of "
        "these a TF-MoDISco motif",
        "interpret_tfmodisco_results",
    ),
    {
        "type": "object",
        "properties": {
            "patterns": {
                "type": "array",
                "description": "List of pattern dicts from tfmodisco_discover",
            },
            "compare_to_jaspar": {
                "type": "boolean",
                "description": "Whether to compare to JASPAR database (default: True)",
                "default": True,
            },
        },
        "required": ["patterns"],
    },
)
async def interpret_tfmodisco_results_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_tfmodisco()
    result = await asyncio.to_thread(mod.interpret_tfmodisco_results, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Motif validation tools
# ---------------------------------------------------------------------------

@tool(
    "validate_motifs",
    enrich_description(
        "Validate discovered TF motifs by cross-referencing with known cell-type "
        "marker databases (ZFIN for zebrafish). Returns validation status and "
        "relevance scores for each motif",
        "validate_motifs",
    ),
    {
        "type": "object",
        "properties": {
            "motifs": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "tf_name": {"type": "string"},
                        "tf_family": {"type": "string"},
                    },
                    "required": ["tf_name"],
                },
                "description": "List of motifs with tf_name (and optional tf_family)",
            },
            "target_celltype": {
                "type": "string",
                "description": "Target cell type to validate against",
            },
            "species": {
                "type": "string",
                "enum": ["zebrafish", "human", "mouse"],
                "description": "Species for marker database lookup (default: zebrafish)",
                "default": "zebrafish",
            },
        },
        "required": ["motifs", "target_celltype"],
    },
)
async def validate_motifs_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_motif_validate()
    result = await asyncio.to_thread(mod.validate_motifs, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "get_known_markers",
    enrich_description(
        "Get list of known marker transcription factors for a cell type. "
        "Returns TF names and families known to be active in the target cell type",
        "get_known_markers",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": "string",
                "description": "Target cell type (e.g., 'myotome', 'neural_crest')",
            },
            "species": {
                "type": "string",
                "description": "Species (default: zebrafish)",
                "default": "zebrafish",
            },
        },
        "required": ["target_celltype"],
    },
)
async def get_known_markers_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_motif_validate()
    result = await asyncio.to_thread(mod.get_known_markers, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "compare_to_literature",
    enrich_description(
        "Compare a list of TFs to published literature markers for a cell type. "
        "Cross-references with known regulatory networks",
        "compare_to_literature",
    ),
    {
        "type": "object",
        "properties": {
            "tf_list": {
                "type": "array",
                "items": {"type": "string", "minLength": 1},
                "description": "TF names to validate; an empty list returns no comparisons",
            },
            "species": {"type": "string", "default": "zebrafish",
                        "description": "Species forwarded to the literature marker lookup"},
            "target_celltype": {
                "type": "string",
                "description": "Target cell type to compare against",
            },
        },
        "required": ["tf_list", "target_celltype"],
        "additionalProperties": False,
    },
)
async def compare_to_literature_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_motif_validate()
    results = [await asyncio.to_thread(
        mod.compare_to_literature, tf_name=tf_name,
        target_celltype=args["target_celltype"], species=args.get("species", "zebrafish"),
    ) for tf_name in args["tf_list"]]
    result = {"target_celltype": args["target_celltype"],
              "species": args.get("species", "zebrafish"), "comparisons": results,
              "n_comparisons": len(results)}
    errors = [entry["error"] for entry in results if entry.get("error")]
    if errors:
        result["error"] = "; ".join(dict.fromkeys(errors))
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Polygraph tools (sequence naturalness)
# ---------------------------------------------------------------------------

# Shared by polygraph_score and quick_ood_score. Both are backed by the same
# estimator and the same zebrafish-only reference layer, so both must require
# the same declaration. A benchmark run called both with args
# {"sequences": [...]} only, which is why a Python-level species guard on one
# of them changes nothing: the field has to be advertised here for the agent to
# be able to declare it.
_ORGANISM_SCHEMA_PROPERTY: Dict[str, Any] = {
    "type": "string",
    "description": (
        "Organism this DESIGN is intended for - the genome the sequence will "
        "be tested in - NOT the species of the reference set. Every "
        "reference set available to this tool is ZEBRAFISH (GRCz11 / "
        "DanioDecima), so declaring 'human' or 'mouse' fails closed: no "
        "mammalian naturalness reference exists and there is no other "
        "reference set to switch to."
    ),
    "enum": ["zebrafish", "human", "mouse"],
}


@tool(
    "polygraph_score",
    enrich_description(
        "Score the naturalness of designed DNA sequences against the real "
        "zebrafish CRE catalog (natural promoters + distal enhancers). "
        "Returns 0-1 naturalness score (higher = more natural-like, i.e. "
        "more in-distribution vs. the catalog). FAILS CLOSED: if the "
        "reference_set asset is missing/unknown, returns an error "
        "(reference_available=False) instead of a fabricated score. "
        "ZEBRAFISH ONLY: every reference_set is GRCz11-derived and there is "
        "no human or mouse set. Declare the DESIGN's organism: a mammalian "
        "design fails closed (reference_available=False, scores=[], "
        "naturalness_unavailable_reason=species_mismatch) instead of getting "
        "back a number that compares it to zebrafish CREs. For a mammalian "
        "design this check and quick_ood_score are both unavailable; that is "
        "a known coverage gap, not a tool failure, and switching "
        "reference_set does not help.",
        "polygraph_score",
        when_to_use="Use for QC of designed sequences",
    ),
    {
        "type": "object",
        "properties": {
            "sequences": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of DNA sequences to score",
            },
            "reference_set": {
                "type": "string",
                "enum": [
                    "zebrafish_cre_catalog",
                    "zebrafish_atac",
                    "decima_train",
                    "decima_fullwindow",
                    "decima_systematic",
                ],
                "description": (
                    "Real reference set to score naturalness against (default: "
                    "zebrafish_cre_catalog — ~5000 natural zebrafish promoter + "
                    "distal-enhancer windows)."
                ),
                "default": "zebrafish_cre_catalog",
            },
            "organism": _ORGANISM_SCHEMA_PROPERTY,
        },
        "required": ["sequences", "organism"],
    },
)
async def polygraph_score_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_polygraph()
    result = await asyncio.to_thread(mod.polygraph_score, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "compare_naturalness",
    enrich_description(
        "Compare the naturalness distribution of designed sequences against "
        "known natural sequences",
        "compare_naturalness",
    ),
    {
        "type": "object",
        "properties": {
            "designed_sequences": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of designed DNA sequences",
            },
            "reference_sequences": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of natural reference DNA sequences",
            },
            "embedding_model": {
                "type": "string",
                "description": "Embedding model (default: kmer)",
                "default": "kmer",
            },
        },
        "required": ["designed_sequences", "reference_sequences"],
    },
)
async def compare_naturalness_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_polygraph()
    result = await asyncio.to_thread(mod.compare_naturalness, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Polygraph OOD tools (new — uses Genentech polygraph package)
# ---------------------------------------------------------------------------

@tool(
    "quick_ood_score",
    enrich_description(
        "Fast per-sequence OOD scoring using k-mer embeddings. For each designed "
        "sequence, computes: k-mer KNN distance to reference, nearest reference "
        "distance, GC content, edit distance, and OOD percentile. CPU-only, ~5s. "
        "ZEBRAFISH ONLY: every reference set is GRCz11 / DanioDecima-derived "
        "and there is no human or mouse set. Declare the DESIGN's organism: a "
        "mammalian design fails closed (per_sequence=[], "
        "ood_unavailable_reason=species_mismatch) instead of getting back an "
        "ood_percentile measured against zebrafish. This tool and "
        "polygraph_score are ONE estimator, not two independent axes - "
        "polygraph_score returns 1 - ood_percentile/100 from this engine - so "
        "their agreement is not corroboration.",
        "quick_ood_score",
        when_to_use="Use after ISM optimization to check if designed sequences are in-distribution",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "sequences": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of designed DNA sequences to score",
            },
            "reference_set": {
                "type": "string",
                "description": (
                    "Reference set: 'decima_fullwindow' (default; oracle "
                    "in-distribution check against DanioDecima training "
                    "windows) or path to TSV"
                ),
                "default": "decima_fullwindow",
            },
            "k": {
                "type": "integer",
                "description": "K-mer size (default: 6)",
                "default": 6,
            },
            "organism": _ORGANISM_SCHEMA_PROPERTY,
        },
        "required": ["sequences", "organism"],
    },
)
async def quick_ood_score_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_polygraph_new()
    result = await asyncio.to_thread(mod.quick_ood_score, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "batch_ood_analysis",
    enrich_description(
        "Comprehensive batch OOD analysis using Polygraph. Runs PCA, UMAP, "
        "1-NN statistics, KNN diversity, distance-to-reference, Hotelling T2, "
        "and SVM classification. Produces visualizations and per-sequence scores.",
        "batch_ood_analysis",
        when_to_use="Use after all designs are complete for paper-quality OOD assessment",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "designed_sequences": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of designed DNA sequences",
            },
            "reference_set": {
                "type": "string",
                "description": (
                    "Reference set: 'decima_fullwindow' (default; oracle "
                    "in-distribution check against DanioDecima training "
                    "windows) or path to TSV"
                ),
                "default": "decima_fullwindow",
            },
            "output_dir": {
                "type": "string",
                "description": "Directory to save results, plots, and report",
            },
            "sequence_labels": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Optional labels for each designed sequence",
            },
            "k": {
                "type": "integer",
                "description": "K-mer size (default: 6)",
                "default": 6,
            },
        },
        "required": ["designed_sequences"],
    },
)
async def batch_ood_analysis_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_polygraph_new()
    # batch_ood_analysis returns a dict with non-serializable objects (AnnData, DataFrame)
    # Extract only serializable parts
    result = await asyncio.to_thread(mod.batch_ood_analysis, **args)
    serializable = {
        "summary": result.get("summary", {}),
        "interpretation": result.get("interpretation", ""),
        "svm_performance": result.get("svm_performance", {}),
        "one_nn_stats": result.get("one_nn_stats", {}),
        "distribution_shift": result.get("distribution_shift", {}),
        "output_dir": result.get("output_dir"),
    }
    # Preserve top-level backend failure signals through result formatting. The
    # shared MCP factory decides whether their values mean operational failure.
    for signal in ("error", "status"):
        if signal in result:
            serializable[signal] = result[signal]
    # Include per-sequence scores as list of dicts
    per_seq = result.get("per_sequence")
    if per_seq is not None and hasattr(per_seq, "to_dict"):
        serializable["per_sequence"] = per_seq.to_dict(orient="records")
    return {"content": [{"type": "text", "text": json.dumps(serializable, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Note: motif_scan and motif_interpret placeholders removed (Apr 2026).
# For standalone motif scanning, use scripts/motif_scan/motif_scanner.py
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# M4: composite QC tool
# ---------------------------------------------------------------------------

@tool(
    "compute_qc_score",
    enrich_description(
        "Compute composite QC report for a designed regulatory sequence. "
        "Combines expression strength, log-gap specificity, off-target safety, "
        "Polygraph naturalness, motif preservation, and sequence complexity "
        "into a single PASS/WARN/FAIL verdict with composite score in [0,1]. "
        "Threshold defaults are derived from the MHB benchmark and "
        "objective-function evaluation protocol on origin/main. "
        "DECLARE THE CONTEXT on every call, or the verdict judges your "
        "design against defaults it may never have had: 'objective_mode' "
        "(a 'target_only' run never scored the background, so a negative "
        "log_gap is not an optimizer failure), 'expression_reference' (the "
        "target_mean that earns full credit on YOUR oracle; pass 1.0 for a "
        "bounded [0,1] accessibility oracle such as CATlas or MPRA, which "
        "the Decima default of 2.0 pins at half credit), and 'organism' "
        "(suppresses the zebrafish lightsheet and MHB calibration sentences "
        "for a known non-zebrafish design). Omitting 'background_per_celltype' "
        "leaves the off-target counts ABSENT, not zero; the hard-fail check "
        "does not run and the report says so.",
        "compute_qc_score",
        when_to_use="Call after running prediction + motif scan + Polygraph on a "
                    "designed sequence; produces the QC table that goes into "
                    "the design report.",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "sequence": {
                "type": "string",
                "description": "Designed DNA sequence (typically 200bp).",
            },
            "target_mean": {
                "type": "number",
                "description": "Predicted target celltype activity (Decima units).",
            },
            "background_mean": {
                "type": "number",
                "description": "Predicted mean background activity across non-target celltypes.",
            },
            "background_per_celltype": {
                "type": "object",
                "description": "Optional dict mapping celltype names to predicted activity. Enables off-target scoring.",
                "additionalProperties": {"type": "number"},
            },
            "naturalness": {
                "type": "number",
                "description": "Polygraph OOD naturalness score in [0, 1] (optional).",
            },
            "expected_motifs": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of TF names expected for the target celltype (optional).",
            },
            "motifs_found": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of TF names actually identified by motif scan (optional).",
            },
            "target_celltype": {
                "type": "string",
                "description": "Target celltype name (for the report).",
            },
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint (for the report).",
            },
            "objective_mode": {
                "type": "string",
                "description": (
                    "Objective the design was optimized under (e.g. "
                    "'log_gap', 'simple', 'target_only'). A 'target_only' run "
                    "scores target activity alone, so a negative log_gap is "
                    "the expected outcome of the requested objective, not an "
                    "optimizer failure."
                ),
            },
            "expression_reference": {
                "type": "number",
                "description": (
                    "target_mean that earns full expression credit on the "
                    "oracle that produced it. Default 2.0 (Decima). Pass 1.0 "
                    "for a bounded [0,1] accessibility oracle (CATlas, MPRA), "
                    "which the Decima anchor pins at half credit."
                ),
            },
            "organism": {
                "type": "string",
                "description": (
                    "Organism the design targets. A known non-zebrafish name "
                    "suppresses the zebrafish lightsheet and MHB calibration "
                    "sentences. An undeclared or unrecognised organism keeps "
                    "them."
                ),
            },
            "naturalness_unavailable_reason": {
                "type": "string",
                "description": (
                    "Why naturalness is absent, copied from polygraph_score "
                    "(e.g. 'species_mismatch', 'reference_asset_missing'). "
                    "Without it a run refused on species reads the same as "
                    "one where naturalness was never checked."
                ),
            },
        },
        "required": ["sequence"],
    },
)
async def compute_qc_score_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    """Compute composite QC report (M4).

    This handler forwards by explicit enumeration, not ``**args``. A
    parameter added to ``compute_qc`` and not added here is unreachable from
    the agent, which is how the first four below were lost.
    """
    from agenticcre.sdk.qc import compute_qc
    report = compute_qc(
        sequence=args["sequence"],
        target_mean=args.get("target_mean"),
        background_mean=args.get("background_mean"),
        background_per_celltype=args.get("background_per_celltype"),
        naturalness=args.get("naturalness"),
        expected_motifs=args.get("expected_motifs"),
        motifs_found=args.get("motifs_found"),
        target_celltype=args.get("target_celltype"),
        timepoint=args.get("timepoint"),
        objective_mode=args.get("objective_mode"),
        expression_reference=args.get("expression_reference"),
        organism=args.get("organism"),
        naturalness_unavailable_reason=args.get("naturalness_unavailable_reason"),
    )
    return {"content": [{"type": "text", "text": json.dumps(report.to_dict(), indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# PR-E.2: comp-biologist tools — fimo_scan + classify_tfs
# ---------------------------------------------------------------------------
#
# These two tools were added by PR-E.2 (D-7) to support the comp-biologist
# sub-agent. Both encode the negative-motif-evidence caveat from §3.2 of
# docs/reference/human-curation-review.md: absence of a motif hit at a given
# threshold/database does NOT mean the TF cannot bind.

@tool(
    "fimo_scan",
    enrich_description(
        "Scan a DNA sequence with a motif database (CisBP, JASPAR2024, "
        "HOCOMOCO v12, Vierstra v2). Returns per-match TF name + position + "
        "strand + score + p-value, plus a metadata block carrying the §3.2 "
        "negative-evidence caveat. OMIT motif_db to get the organism-aware "
        "default: zebrafish -> cisbp, human / mouse -> jaspar_2024. Request "
        "cisbp explicitly for the zebrafish MHB driver families "
        "(OTX/EN/GBX/LMX/DMBX), which JASPAR2024 absorbs into a generic "
        "homeodomain consensus. HOCOMOCO v12 and Vierstra v2 need their env "
        "vars set and are unprovisioned by default: every explicit "
        "hocomoco_v12 call in Run3 came back with n_motifs_scanned=0. An "
        "empty match list is not negative evidence until you have read BOTH "
        "metadata.n_motifs_scanned and metadata.error — a scan that loaded "
        "no PWMs returns 0 matches with no error key. Negative motif "
        "evidence is NOT absence of binding: PWMs are imperfect summaries, "
        "and missing hits do NOT prove a TF cannot bind (see "
        "metadata.coverage_caveat in the response).",
        "fimo_scan",
        when_to_use=(
            "Use as the first step when interpreting a designed sequence: "
            "scan for known TF motifs, then pass the TF list to classify_tfs."
        ),
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "sequence": {
                "type": "string",
                "description": "DNA sequence (A/C/G/T/N).",
            },
            "motif_db": {
                "type": "string",
                # Equal to comp_bio_tools.SUPPORTED_MOTIF_DBS, asserted by
                # tests/unit/test_analysis_server_schema_contract.py. 'cisbp'
                # was missing, so the one database installed with no extra
                # configuration for zebrafish was unreachable through MCP.
                "enum": ["cisbp", "jaspar_2024", "hocomoco_v12", "vierstra_v2"],
                "description": (
                    "Motif database. OMIT this field to get the "
                    "organism-aware default the loader applies: zebrafish -> "
                    "'cisbp', human / mouse -> 'jaspar_2024'. There is no "
                    "single schema default because the default depends on "
                    "'organism'. HOCOMOCO and Vierstra require "
                    "AGENTICCRE_HOCOMOCO_V12_PWM_DIR / "
                    "AGENTICCRE_VIERSTRA_V2_PWM_DIR and are unprovisioned "
                    "by default. 'cisbp' currently ships zebrafish PFMs only."
                ),
            },
            "p_threshold": {
                "type": "number",
                "description": "PWM p-value threshold (default 1e-4).",
                "default": 0.0001,
            },
            "organism": {
                "type": "string",
                "enum": ["zebrafish", "human", "mouse"],
                "description": "Organism context (default 'zebrafish').",
                "default": "zebrafish",
            },
            "tf_filter": {
                "type": "array",
                "items": {"type": "string"},
                "description": (
                    "Optional list of TF names to subset the scan; "
                    "case-insensitive."
                ),
            },
        },
        "required": ["sequence"],
    },
)
async def fimo_scan_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    """MCP wrapper around comp_bio_tools.fimo_scan."""
    mod = _get_fimo()
    is_error = False
    try:
        result = await asyncio.to_thread(mod.fimo_scan, **args)
    except FileNotFoundError as e:
        # Helpful, structured error: missing PWM data. Mark the envelope
        # explicitly; metadata.error alone is not a transport failure.
        is_error = True
        result = {
            "matches": [],
            "metadata": {
                # Never name a database the caller did not ask for. The
                # organism-aware default is resolved inside the loader, and
                # on this path the loader raised before reading anything.
                "motif_db": args.get("motif_db"),
                "motif_db_is_real": False,
                "p_threshold": args.get("p_threshold", 1e-4),
                "organism": args.get("organism", "zebrafish"),
                "n_motifs_scanned": 0,
                "n_matches": 0,
                "sequence_length": len(args.get("sequence", "") or ""),
                "coverage_caveat": mod.COVERAGE_CAVEAT,
                "error": str(e),
            },
        }
    return {
        "content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}],
        "isError": is_error,
    }


@tool(
    "classify_tfs",
    enrich_description(
        "Classify each TF as general-activator / general-repressor / "
        "celltype-specific / unknown against the curated tf_roles.yaml "
        "(top-150 across zebrafish + human + mouse, per D-7). Falls back "
        "to a PubMed esearch via WebFetch for unknowns when a webfetch "
        "hook is wired in. Per §3.2 of docs/reference/human-curation-review.md: never "
        "fabricate a classification — class='unknown' is the correct "
        "response when no curated or PubMed evidence exists.",
        "classify_tfs",
        when_to_use=(
            "Use after fimo_scan to interpret which detected TFs are "
            "celltype-specific drivers vs ubiquitous regulators."
        ),
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "tf_list": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of TF gene symbols (case-insensitive).",
            },
            "organism": {
                "type": "string",
                "enum": ["zebrafish", "human", "mouse"],
                "description": "Organism (default 'zebrafish').",
                "default": "zebrafish",
            },
            "celltype": {
                "type": "string",
                "description": (
                    "Optional celltype context. When set, every entry "
                    "with celltype in the YAML 'celltypes' list is "
                    "flagged matched_celltype=True."
                ),
            },
        },
        "required": ["tf_list"],
    },
)
async def classify_tfs_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    """MCP wrapper around comp_bio_tools.classify_tfs.

    The PubMed WebFetch fallback is intentionally NOT wired into the MCP
    layer here — fetching from external services from inside an MCP tool
    couples the comp-biologist sub-agent to network availability and
    obscures the audit trail. When a TF is missing from the YAML, the
    sub-agent should call the orchestrator-level WebFetch tool itself
    (with full reasoning logged) and re-run classify_tfs with the
    PubMed-derived class noted in its report's notes field.
    """
    mod = _get_tf_classifier()
    result = await asyncio.to_thread(
        mod.classify_tfs,
        tf_list=args.get("tf_list", []),
        organism=args.get("organism", "zebrafish"),
        celltype=args.get("celltype"),
    )
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Sliding-window motif scoring (biologist distal-enhancer candidate chop)
# ---------------------------------------------------------------------------

@tool(
    "score_motif_windows",
    enrich_description(
        "Slide a fixed window over a DNA sequence and return the top-K windows "
        "by motif hit count. Zebrafish uses cisBP_v2_danio_rerio consensus "
        "(closes the JASPAR2024 OTX/EN/GBX/LMX/DMBX/PAX gap). Human / mouse "
        "use JASPAR2024 PWMs via jaspar_scan. Output is signal-only "
        "(per-matrix hit counts, associated TFs, and optional positions). "
        "per_tf_counts contains hits with a single TF annotation. "
        "Use this to chop a peak into 500-bp synthesis-ready windows for "
        "biologist candidate selection.",
        "score_motif_windows",
    ),
    {
        "type": "object",
        "properties": {
            "sequence": {
                "type": "string",
                "description": "DNA sequence to scan (A/C/G/T/N)",
            },
            "organism": {
                "type": "string",
                "enum": ["zebrafish", "human", "mouse"],
                "description": "Selects motif DB: zebrafish→cisBP_v2_danio_rerio, human/mouse→JASPAR2024",
            },
            "window": {
                "type": "integer",
                "default": 500,
                "description": "Window length in bp",
            },
            "stride": {
                "type": "integer",
                "default": 50,
                "description": "Sliding step in bp",
            },
            "top_k": {
                "type": "integer",
                "default": 3,
                "description": "Number of top-scoring windows to return",
            },
            "celltype_motifs": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Optional list of TF names to up-weight; the celltype_weighted_count per window is hits whose TF (direct or indirect) overlaps this list",
            },
            "pval_threshold": {
                "type": "number",
                "default": 0.0001,
                "description": "JASPAR scan p-value threshold (ignored for zebrafish path)",
            },
            "include_hit_positions": {
                "type": "boolean",
                "default": True,
                "description": "Include per-hit positions inside each window",
            },
        },
        "required": ["sequence", "organism"],
    },
)
async def score_motif_windows_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_motif_window()
    result = await asyncio.to_thread(mod.score_motif_windows, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "pareto_rank",
    enrich_description(
        "Rank a population of candidate sequences by a 2D Pareto front "
        "(specificity gap vs target activity), applying a target_mean floor "
        "before ranking, and return highlight picks (max activity / max log_gap "
        "/ max simple_gap / max MHB-grammar)",
        "pareto_rank",
        when_to_use="Use in the master-report step to rank endogenous + ISM sequences together",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "population": {
                "type": "array",
                "description": "Each item: {seq_id, target_mean, background_mean, optional sequence/source/objective/motif_hits}",
                "items": {"type": "object"},
            },
            "target_floor": {"type": "number", "default": 0.5},
        },
        "required": ["population"],
    },
)
async def pareto_rank_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    from agenticcre.sdk.tools.pareto_tools import rank_pareto
    result = rank_pareto(args["population"], target_floor=args.get("target_floor", 0.5))
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Server factory
# ---------------------------------------------------------------------------

def create_analysis_server():
    """Create the analysis MCP server with 17 registered tools."""
    return create_sdk_mcp_server(
        "analysis",
        version="1.0.0",
        tools=[
            jaspar_scan_mcp,
            get_jaspar_motif_info_mcp,
            summarize_motif_hits_mcp,
            tfmodisco_discover_mcp,
            interpret_tfmodisco_results_mcp,
            validate_motifs_mcp,
            get_known_markers_mcp,
            compare_to_literature_mcp,
            polygraph_score_mcp,
            compare_naturalness_mcp,
            quick_ood_score_mcp,
            batch_ood_analysis_mcp,
            compute_qc_score_mcp,  # M4 (2026-05-04)
            fimo_scan_mcp,         # PR-E.2 (2026-05-07)
            classify_tfs_mcp,      # PR-E.2 (2026-05-07)
            score_motif_windows_mcp,  # biologist-peaks-distal (2026-05-26)
            pareto_rank_mcp,          # mhb-demo Pareto ranking (2026-06-09)
        ],
    )
