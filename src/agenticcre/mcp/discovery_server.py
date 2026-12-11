"""
MCP server for discovery and data access tools.

Wraps atlas data, ATAC-seq, differential expression, and promoter
extraction tools as MCP tools for upstream analysis and sequence sourcing.

Tools (20):
- atlas_search: Search for available atlases
- atlas_info: Get detailed atlas information
- atlas_check_local: Check local atlas availability
- atlas_download: Download atlas data
- list_available_species: List supported species
- atac_check_availability: Check ATAC-seq data availability
- atac_peaks_near_tss: Find ATAC peaks near gene TSS
- refine_promoter_boundaries: Refine promoter bounds with ATAC data
- de_analysis: Differential expression analysis
- list_available_celltypes: List cell types in an atlas
- extract_promoters: Extract promoter sequences for genes
- extract_genomic_sequences: Extract genomic sequences for given regions
- get_tss_coordinates: Get TSS coordinates for genes
- census_browse: Browse CZ CELLxGENE Census cell types
- census_validate_expression: Validate gene expression in Census
- census_de_genes: Differential expression genes from Census
- zebrahub_list_datasets: Browse public Zebrahub RNA datasets
- zebrahub_list_celltypes: List Zebrahub anatomical labels and counts
- zebrahub_de_genes: Expression-only DE from a public Zebrahub dataset
- peaks_from_de_genes: Find ATAC peaks near DE genes
"""

import asyncio
import inspect
import json
from typing import Any, Dict

from claude_agent_sdk import tool
from agenticcre.mcp.server_factory import create_sdk_mcp_server

from agenticcre.mcp.schema_utils import enrich_description

# Lazy imports
_atlas = None
_atac = None
_de = None
_promoter = None
_census = None
_peaks_parts_list = None


def _get_atlas():
    global _atlas
    if _atlas is None:
        from agenticcre.sdk.tools import atlas_tools as _atlas
    return _atlas


def _get_census():
    global _census
    if _census is None:
        from agenticcre.sdk.tools import census_tools as _census
    return _census


def _get_atac():
    global _atac
    if _atac is None:
        from agenticcre.sdk.tools import atac_tools as _atac
    return _atac


def _get_de():
    global _de
    if _de is None:
        from agenticcre.sdk.tools import de_tools as _de
    return _de


def _get_promoter():
    global _promoter
    if _promoter is None:
        from agenticcre.sdk.tools import promoter_tools as _promoter
    return _promoter


def _get_peaks_parts_list():
    global _peaks_parts_list
    if _peaks_parts_list is None:
        from agenticcre.sdk.tools import peaks_parts_list_tools as _peaks_parts_list
    return _peaks_parts_list


# ---------------------------------------------------------------------------
# Atlas tools
# ---------------------------------------------------------------------------

@tool(
    "atlas_search",
    enrich_description(
        "Search for available single-cell atlases by species and timepoint. "
        "Returns information about atlas data sources for DE analysis and "
        "cell-type similarity computation",
        "atlas_search",
    ),
    {
        "type": "object",
        "properties": {
            "species": {
                "type": "string",
                "enum": ["zebrafish", "human", "mouse"],
                "description": "Species to search (default: zebrafish)",
                "default": "zebrafish",
            },
            "timepoint": {
                "type": "string",
                "description": "Filter by developmental timepoint",
            },
            "modality": {
                "type": "string",
                "enum": ["RNA", "ATAC", "multiome"],
                "description": "Data modality to filter by",
            },
        },
        "required": [],
    },
)
async def atlas_search_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_atlas()
    signature = inspect.signature(mod.atlas_search)
    try:
        signature.bind(**args)
    except TypeError as exc:
        error = {"error": str(exc), "accepted_arguments": list(signature.parameters)}
        return {"content": [{"type": "text", "text": json.dumps(error)}], "isError": True}
    result = await asyncio.to_thread(mod.atlas_search, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "atlas_info",
    enrich_description(
        "Get detailed information about a specific atlas including available "
        "timepoints, modalities, and local data availability",
        "atlas_info",
    ),
    {
        "type": "object",
        "properties": {
            "atlas_id": {
                "type": "string",
                "description": "Atlas identifier (e.g., 'zebrahub')",
            },
            "species": {
                "type": "string",
                "description": "Species (default: zebrafish)",
                "default": "zebrafish",
            },
        },
        "required": ["atlas_id"],
    },
)
async def atlas_info_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_atlas()
    result = await asyncio.to_thread(mod.atlas_info, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "atlas_check_local",
    enrich_description(
        "Check if atlas data is available locally for immediate use",
        "atlas_check_local",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "atlas_id": {
                "type": "string",
                "description": "Atlas identifier",
            },
            "species": {
                "type": "string",
                "description": "Species (default: zebrafish)",
                "default": "zebrafish",
            },
            "modality": {
                "type": "string",
                "description": "Data modality (default: RNA)",
                "default": "RNA",
            },
        },
        "required": ["atlas_id"],
    },
)
async def atlas_check_local_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_atlas()
    result = await asyncio.to_thread(mod.atlas_check_local, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "atlas_download",
    enrich_description(
        "Check atlas availability or return manual download instructions; automated download is not implemented",
        "atlas_download",
        risk_tier="MEDIUM",
    ),
    {
        "type": "object",
        "properties": {
            "atlas_id": {
                "type": "string",
                "description": "Atlas identifier to resolve",
            },
            "species": {"type": "string", "default": "zebrafish"},
            "modality": {"type": "string", "default": "RNA"},
            "force": {"type": "boolean", "default": False,
                      "description": "Return manual download instructions even if locally available"},
            "output_dir": {
                "type": "string",
                "description": "Target directory for download",
            },
        },
        "required": ["atlas_id"],
        "additionalProperties": False,
    },
)
async def atlas_download_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_atlas()
    result = await asyncio.to_thread(mod.atlas_download, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "list_available_species",
    enrich_description(
        "List all species with available atlas data",
        "list_available_species",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {},
        "required": [],
    },
)
async def list_available_species_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_atlas()
    result = await asyncio.to_thread(mod.list_available_species)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# ATAC tools
# ---------------------------------------------------------------------------

@tool(
    "atac_check_availability",
    enrich_description(
        "Check if ATAC-seq (chromatin accessibility) data is available for an "
        "atlas and timepoint. ATAC data is optional for the workflow",
        "atac_check_availability",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "atlas_id": {
                "type": "string",
                "description": "Atlas identifier (default: zebrahub)",
                "default": "zebrahub",
            },
            "timepoint": {
                "type": "string",
                "description": (
                    "Developmental stage to check. Zebrahub ATAC is staged in "
                    "SOMITES, not hpf: one of 0somites, 5somites, 10somites, "
                    "15somites, 20somites, 30somites (~10-24 hpf). This is a "
                    "DIFFERENT vocabulary from the Decima RNA timepoints "
                    "(10hpf...10dpf) — an hpf value here returns nothing."
                ),
                "enum": [
                    "0somites", "5somites", "10somites",
                    "15somites", "20somites", "30somites",
                ],
            },
        },
        "required": [],
    },
)
async def atac_check_availability_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_atac()
    result = await asyncio.to_thread(mod.atac_check_availability, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "atac_peaks_near_tss",
    enrich_description(
        "Find ATAC-seq peaks near gene TSS to identify accessible promoter regions. "
        "Can refine promoter boundaries for optimization",
        "atac_peaks_near_tss",
    ),
    {
        "type": "object",
        "properties": {
            "genes": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of gene names to search near",
            },
            "timepoint": {
                "type": "string",
                "description": (
                    "Developmental stage (default: 15somites). Zebrahub ATAC is "
                    "staged in SOMITES, not hpf — a value like '16hpf' matches "
                    "nothing. 15somites is the closest stage to the repo-wide "
                    "16hpf default."
                ),
                "enum": [
                    "0somites", "5somites", "10somites",
                    "15somites", "20somites", "30somites",
                ],
                "default": "15somites",
            },
            "atlas_id": {
                "type": "string",
                "description": "Atlas identifier (default: zebrahub)",
                "default": "zebrahub",
            },
            "window": {
                "type": "integer",
                "description": "Window size around TSS in bp (default: 2000)",
                "default": 2000,
            },
        },
        "required": ["genes"],
    },
)
async def atac_peaks_near_tss_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_atac()
    result = await asyncio.to_thread(mod.atac_peaks_near_tss, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "refine_promoter_boundaries",
    enrich_description(
        "Refine promoter sequence boundaries using ATAC peak information. "
        "Extends boundaries to include accessible chromatin regions",
        "refine_promoter_boundaries",
    ),
    {
        "type": "object",
        "properties": {
            "promoters": {
                "type": "array",
                "description": "List of promoter dicts from extract_promoters",
            },
            "atac_peaks": {
                "type": "array",
                "description": "List of ATAC peak dicts from atac_peaks_near_tss",
            },
            "extend_to_peak": {
                "type": "boolean",
                "description": "Whether to extend boundaries to peak edges (default: True)",
                "default": True,
            },
        },
        "required": ["promoters", "atac_peaks"],
    },
)
async def refine_promoter_boundaries_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_atac()
    result = await asyncio.to_thread(mod.refine_promoter_boundaries, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Differential expression tools
# ---------------------------------------------------------------------------

@tool(
    "de_analysis",
    enrich_description(
        "Compute differential expression in the local Zebrahub RNA atlas for "
        "a zebrafish cell type. Returns ranked genes with log fold changes and p-values",
        "de_analysis",
        when_to_use="Use to find marker genes whose promoters can seed optimization",
    ),
    {
        "type": "object",
        "properties": {
            "celltype": {
                "type": "string",
                "description": "Target cell type for DE analysis",
            },
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint (default: 16hpf)",
                "default": "16hpf",
            },
            "top_n": {
                "type": "integer",
                "description": "Number of top genes to return (default: 10)",
                "default": 10,
            },
            "method": {
                "type": "string",
                "enum": ["wilcoxon", "t-test", "logreg"],
                "description": "Statistical method (default: wilcoxon)",
                "default": "wilcoxon",
            },
            "min_fold_change": {
                "type": "number",
                "description": "Minimum log fold change (default: 1.5)",
                "default": 1.5,
            },
        },
        "required": ["celltype"],
    },
)
async def de_analysis_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_de()
    result = await asyncio.to_thread(mod.de_analysis, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "list_available_celltypes",
    enrich_description(
        "List all available cell types at a developmental timepoint in the "
        "single-cell atlas. Useful for discovering queryable cell types",
        "list_available_celltypes",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint (default: 16hpf)",
                "default": "16hpf",
            },
        },
        "required": [],
    },
)
async def list_available_celltypes_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_de()
    result = await asyncio.to_thread(mod.list_available_celltypes, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Promoter extraction tools
# ---------------------------------------------------------------------------

@tool(
    "extract_promoters",
    enrich_description(
        "Extract promoter DNA sequences for a list of genes. Uses gene "
        "annotations to find TSS and extracts upstream/downstream sequences. "
        "Useful for initializing optimization from natural promoters of DE genes",
        "extract_promoters",
    ),
    {
        "type": "object",
        "properties": {
            "genes": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of gene names to extract promoters for",
            },
            "species": {
                "type": "string",
                "enum": ["zebrafish", "human", "mouse"],
                "description": "Species (default: zebrafish)",
                "default": "zebrafish",
            },
            "upstream": {
                "type": "integer",
                "description": "Bases upstream of TSS (default: 500)",
                "default": 500,
            },
            "downstream": {
                "type": "integer",
                "description": "Bases downstream of TSS (default: 100)",
                "default": 100,
            },
        },
        "required": ["genes"],
    },
)
async def extract_promoters_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_promoter()
    result = await asyncio.to_thread(mod.extract_promoters, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "extract_genomic_sequences",
    enrich_description(
        "Extract DNA for arbitrary genomic intervals such as VISTA, ENCODE, "
        "or literature-derived enhancer coordinates. Use when you already have "
        "coordinates and need real sequence instead of placeholder Ns",
        "extract_genomic_sequences",
    ),
    {
        "type": "object",
        "properties": {
            "regions": {
                "type": "array",
                "items": {"type": ["string", "object"]},
                "description": "Intervals like chr6:113043843-113054294 or dicts with chrom/start/end",
            },
            "species": {
                "type": "string",
                "enum": ["zebrafish", "human", "mouse"],
                "description": "Species (default: zebrafish)",
                "default": "zebrafish",
            },
            "one_based": {
                "type": "boolean",
                "description": "Interpret coordinates as 1-based inclusive (default true)",
                "default": True,
            },
            "assembly": {
                "type": "string",
                "description": (
                    "Genome build the coordinates are on. SELECTS the FASTA, so pass "
                    "it whenever the coordinates came from another tool. Mouse runs "
                    "two builds at once: NCBI's current mouse annotation is GRCm39, "
                    "while the Rosa26 insertion site and Borzoi track annotations are "
                    "mm10. mammalian_known_cres returns rows on BOTH (ENCODE SCREEN "
                    "serves mouse on mm10, NCBI RefSeq only on GRCm39), so pass the "
                    "build named on that record rather than one build for the set. "
                    "The same interval on the "
                    "two is ~25% identical (chance), and reading the wrong one returns "
                    "wrong DNA rather than an error. Omitting it uses the species "
                    "annotation default and returns an assembly_warning. "
                    "human: GRCh38/hg38 | mouse: GRCm39, mm10 | zebrafish: GRCz11"
                ),
            },
        },
        "required": ["regions"],
    },
)
async def extract_genomic_sequences_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_promoter()
    result = await asyncio.to_thread(mod.extract_genomic_sequences, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "get_tss_coordinates",
    enrich_description(
        "Get TSS (Transcription Start Site) coordinates for a list of genes. "
        "Returns chromosome, position, and strand information",
        "get_tss_coordinates",
    ),
    {
        "type": "object",
        "properties": {
            "genes": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of gene names",
            },
            "species": {
                "type": "string",
                "enum": ["zebrafish", "human", "mouse"],
                "description": "Species (default: zebrafish)",
                "default": "zebrafish",
            },
        },
        "required": ["genes"],
    },
)
async def get_tss_coordinates_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_promoter()
    result = await asyncio.to_thread(mod.get_tss_coordinates, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# CZ CELLxGENE Census tools (human + mouse atlas)
# ---------------------------------------------------------------------------

@tool(
    "census_browse",
    enrich_description(
        "Browse celltypes and tissues in the CZ CELLxGENE Census atlas "
        "(~125M+ human + mouse scRNA-seq cells, ~1,845 datasets). Single tool, "
        "four modes: pass `tissue` only to list celltypes in that tissue; "
        "pass `cell_type` only to see which tissues contain it (with the "
        "dominant tissue's fraction); pass both to get a joint cell count + "
        "biological-plausibility flag; pass neither (optionally `contains`) "
        "for atlas-wide top celltypes. Always returns a `guidance` string "
        "telling the agent whether to ask the user a clarifying question. "
        "Use BEFORE grelu_optimize to disambiguate vague user requests like "
        "'design for liver' or 'design for hepatocytes'.",
        "census_browse",
        when_to_use=(
            "Use FIRST when the user mentions a tissue, celltype, or both "
            "and you need to confirm the request maps to a real Census entry"
        ),
    ),
    {
        "type": "object",
        "properties": {
            "organism": {
                "type": "string",
                "enum": ["human", "mouse"],
                "default": "human",
            },
            "tissue": {
                "type": "string",
                "description": "Tissue name (e.g., 'lung', 'liver', 'brain').",
            },
            "cell_type": {
                "type": "string",
                "description": "Exact celltype label (e.g., 'hepatocyte', 'T cell').",
            },
            "contains": {
                "type": "string",
                "description": "Case-insensitive substring on celltype labels.",
            },
            "top_n": {
                "type": "integer",
                "default": 30,
            },
            "use_tissue_general": {
                "type": "boolean",
                "default": True,
                "description": (
                    "True → coarse `tissue_general` (recommended). "
                    "False → fine-grained anatomical site."
                ),
            },
        },
        "required": [],
    },
)
async def census_browse_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_census()
    result = await asyncio.to_thread(mod.census_browse, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "census_validate_expression",
    enrich_description(
        "Look up population mean/variance for a list of Ensembl gene IDs in "
        "a target celltype from CZ CELLxGENE Census. Use AFTER grelu_optimize "
        "to sanity-check that marker genes near a designed sequence are "
        "actually expressed in the target celltype. Ensembl IDs only — "
        "symbols not accepted. Cost: ~15s per query.",
        "census_validate_expression",
        when_to_use=(
            "Use AFTER a design step to validate biological premise; or "
            "BEFORE design to confirm the user's gene list is expressed."
        ),
    ),
    {
        "type": "object",
        "properties": {
            "max_cells": {"type": "integer", "minimum": 2, "default": 100000},
            "seed": {"type": "integer", "minimum": 0, "default": 0},
            "gene_ids": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Ensembl IDs (ENSG... for human, ENSMUSG... for mouse).",
            },
            "target_celltype": {"type": "string"},
            "organism": {"type": "string", "enum": ["human", "mouse"], "default": "human"},
            "tissue": {"type": "string"},
            "use_tissue_general": {"type": "boolean", "default": True},
        },
        "required": ["gene_ids", "target_celltype"],
    },
)
async def census_validate_expression_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_census()
    result = await asyncio.to_thread(mod.census_validate_expression, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


_ZEBRAHUB_SCOPE = {
    "dataset": {"type": "string", "description": "Exact Discover dataset ID or title from zebrahub_list_datasets."},
    "timepoint": {"type": ["string", "null"], "default": None,
                  "description": "Source stage. Pass null for all stages of the selected dataset."},
}


async def _run_zebrahub(name, args):
    from agenticcre.sdk.tools import zebrahub_tools
    result = await asyncio.to_thread(getattr(zebrahub_tools, name), **args)
    return {"content": [{"type": "text", "text": json.dumps(result)}],
            "isError": "error" in result}


@tool("zebrahub_list_datasets", "Browse stage, lineage and full Zebrahub public RNA datasets.",
      {"type": "object", "properties": {}})
async def zebrahub_list_datasets_mcp(args):
    return await _run_zebrahub("zebrahub_list_datasets", args)


@tool("zebrahub_list_celltypes", "List observed Zebrahub Discover anatomical labels and counts.",
      {"type": "object", "properties": _ZEBRAHUB_SCOPE})
async def zebrahub_list_celltypes_mcp(args):
    return await _run_zebrahub("zebrahub_list_celltypes", args)


@tool("zebrahub_de_genes", "Compute zebrafish expression-only Wilcoxon DE from a public Discover RNA dataset.",
      {"type": "object", "required": ["target_celltype"], "properties": {
          **_ZEBRAHUB_SCOPE, "target_celltype": {"type": "string"},
          "off_target_celltypes": {"type": "array", "items": {"type": "string"}},
          "max_cells": {"type": "integer", "minimum": 4, "maximum": 50000},
          "top_n": {"type": "integer", "minimum": 1, "maximum": 1000}}})
async def zebrahub_de_genes_mcp(args):
    return await _run_zebrahub("zebrahub_de_genes", args)


@tool(
    "census_de_genes",
    enrich_description(
        "Compute Wilcoxon top-N marker genes for a target celltype vs "
        "off-targets in CZ CELLxGENE Census via scanpy.rank_genes_groups. "
        "Returns ranked Ensembl IDs and gene symbols with log-fold-change and "
        "adjusted p-value. These markers identify loci for regulatory annotation. "
        "Subsamples to max_cells (default 50,000); ~30-90s for max_cells=50k, "
        "~10s for max_cells=5k.",
        "census_de_genes",
        when_to_use=(
            "Use BEFORE design to select endogenous ISM seeds, or to "
            "build the off_target list for a Specificity transform."
        ),
        prerequisites="Run census_browse first to confirm celltype labels",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {"type": "string"},
            "organism": {"type": "string", "enum": ["human", "mouse"], "default": "human"},
            "off_target_celltypes": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Explicit off-targets. Omit to compare vs `rest`.",
            },
            "tissue": {"type": "string"},
            "n_genes": {"type": "integer", "default": 50},
            "max_cells": {
                "type": "integer",
                "default": 50000,
                "description": "Maximum total cells sampled for the comparison.",
            },
            "use_tissue_general": {"type": "boolean", "default": True},
            "seed": {"type": "integer", "default": 0},
        },
        "required": ["target_celltype"],
    },
)
async def census_de_genes_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_census()
    result = await asyncio.to_thread(mod.census_de_genes, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Zebrahub-Multiome peaks-parts-list (V3) — biologist distal-enhancer tool
# ---------------------------------------------------------------------------

@tool(
    "peaks_from_de_genes",
    enrich_description(
        "Query Zebrahub-Multiome peaks-parts-list (V3) for a DE gene list. "
        "Returns per-peak rows with V3 leave-one-out z-scores (31 celltypes), "
        "Cicero linked_gene, peak_type, strand-aware side (upstream/downstream), "
        "and distance_to_tss. Zebrafish only. The defaults are WIDE: every "
        "peak_type (promoter + intergenic + intronic + exonic), both sides of "
        "the TSS, within 50 kb, max_z >= 2.0. Narrow them with peak_type_keep "
        "and side when you want only distal 5' elements. Each peak always "
        "reports its own strand-aware side, whatever the side filter is. "
        "Check the `error` / `zero_reason` / `gtf_status` fields before using "
        "the result: an empty `peaks` list always carries a `zero_reason`, and "
        "error='gtf_unresolved' means the reference GTF is broken rather than "
        "that the gene has no peaks. error='tss_ambiguous' means a symbol you "
        "passed names more than one GTF gene record, so no TSS was chosen for "
        "it: read `genes_ambiguous` for the competing gene_ids and loci, pick "
        "one, and treat that symbol's side/strand/tss_position as missing. "
        "Trust `side` and `strand` only when strand_resolved is true. The "
        "return is PAGED: limit defaults to 25 rows out of n_matched, so an "
        "absent gene may be off the page rather than absent from the data. "
        "Read per_gene_counts and genes_trimmed_out before concluding that a "
        "gene has no qualifying peak; raise limit, pass limit=null for every "
        "row, or page with offset. Use this for celltype-restricted "
        "distal-enhancer candidate selection; do NOT "
        "interpret motif/TF mechanism here (that's the comp-biologist).",
        "peaks_from_de_genes",
    ),
    {
        "type": "object",
        "properties": {
            "genes": {
                "type": "array",
                "items": {"type": "string"},
                "description": "DE / marker gene symbols (case-sensitive; zebrafish symbols are lowercase, e.g. 'pax2a')",
            },
            "organism": {
                "type": "string",
                "enum": ["zebrafish"],
                "default": "zebrafish",
                "description": "Only zebrafish is supported (Zebrahub-Multiome cache)",
            },
            "target_celltype": {
                "type": "string",
                "description": (
                    "Rank peaks with matching top1_celltype first. Check target_celltype_status "
                    "across all qualifying peaks before paging. An unknown label gets nearest_celltype_labels; "
                    "in_vocabulary_no_top1_hit means to keep the valid target. vocabulary_unavailable "
                    "means the tool could not verify the label against the cache."
                ),
            },
            "min_z": {
                "type": "number",
                "default": 2.0,
                "description": "V3 z-score floor on max_z (celltype specificity gate)",
            },
            "max_distance_bp": {
                "type": "integer",
                "default": 50000,
                "description": "Peaks beyond this absolute distance from any matching gene's TSS are dropped",
            },
            "peak_type_keep": {
                "type": "array",
                "items": {"type": "string"},
                "default": ["promoter", "intergenic", "intronic", "exonic"],
                "description": (
                    "Peak categories to keep. The cache has exactly these four. "
                    "Default keeps all of them; pass ['intergenic', 'promoter'] "
                    "to ignore peaks inside the gene body"
                ),
            },
            "side": {
                "type": "string",
                "enum": ["upstream", "downstream", "both"],
                "default": "both",
                "description": (
                    "Side filter relative to the TSS, strand-aware. 'both' (default) "
                    "keeps every peak; 'upstream' keeps only 5' peaks. Each peak "
                    "reports its own side either way"
                ),
            },
            "include_linked": {
                "type": "boolean",
                "default": True,
                "description": "Match on Cicero linked_gene (distal regulatory link)",
            },
            "include_nearest": {
                "type": "boolean",
                "default": False,
                "description": "Match on nearest_gene (off by default to avoid mis-anchoring)",
            },
            "return_wide": {
                "type": "boolean",
                "default": False,
                "description": "Include all 31 z_<celltype> columns per row",
            },
            "limit": {
                # ["integer", "null"], not "integer": null is the documented way
                # to remove the row cap, and a schema that cannot express it
                # leaves the agent no way to ask for the whole result.
                "type": ["integer", "null"],
                "default": 25,
                "description": (
                    "Rows on this page; DEFAULT 25, so a call that omits it gets a "
                    "first page and not every matching peak. Pass null for every "
                    "row (the result-size budget still applies). Paging runs in a "
                    "coverage-first order, so each query gene's best peak survives "
                    "the cut before any gene's second peak does. n_matched counts "
                    "the whole result and n_returned counts this page; read "
                    "per_gene_counts and genes_trimmed_out before concluding a gene "
                    "has no qualifying peak"
                ),
            },
            "offset": {
                "type": "integer",
                "default": 0,
                "description": (
                    "Skip this many rows of the paging order before filling the "
                    "page. Use it with limit to reach the rows n_matched counts "
                    "and this page does not carry"
                ),
            },
            "cache_path": {
                "type": "string",
                "description": (
                    "Override the V3 peak-metadata parquet cache path. Leave unset "
                    "to use the configured zebrahub_multiome_dir location; set it to "
                    "repair a run that returned error='cache_not_found'"
                ),
            },
            "gtf_path": {
                "type": "string",
                "description": (
                    "Override the GRCz11 GTF used for the strand-aware TSS lookup. "
                    "Leave unset to use the configured zebrafish_gtf / reference_root "
                    "path; set it to repair a run that returned "
                    "error='gtf_unresolved'"
                ),
            },
        },
        "required": ["genes"],
    },
)
async def peaks_from_de_genes_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_peaks_parts_list()
    result = await asyncio.to_thread(mod.peaks_from_de_genes, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Server factory
# ---------------------------------------------------------------------------

def create_discovery_server():
    """Create the discovery MCP server.

    Tools (20): 13 atlas/ATAC/DE/promoter/sequence tools, 3 Census tools
    (browse / validate_expression / de_genes), 3 zebrahub_* tools
    (list_datasets / list_celltypes / de_genes) and peaks_from_de_genes.
    """
    return create_sdk_mcp_server(
        "discovery",
        version="1.0.0",
        tools=[
            atlas_search_mcp,
            atlas_info_mcp,
            atlas_check_local_mcp,
            atlas_download_mcp,
            list_available_species_mcp,
            atac_check_availability_mcp,
            atac_peaks_near_tss_mcp,
            refine_promoter_boundaries_mcp,
            de_analysis_mcp,
            list_available_celltypes_mcp,
            extract_promoters_mcp,
            extract_genomic_sequences_mcp,
            get_tss_coordinates_mcp,
            census_browse_mcp,
            census_validate_expression_mcp,
            census_de_genes_mcp,
            zebrahub_list_datasets_mcp,
            zebrahub_list_celltypes_mcp,
            zebrahub_de_genes_mcp,
            peaks_from_de_genes_mcp,
        ],
    )
