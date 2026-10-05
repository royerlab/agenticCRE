"""Offline discovery-data snapshot, collected before agent planning.

This checks runtime-resolved file presence, not H5AD/parquet schemas, model
availability, or remote reachability. In particular a published download URL
and a registered MCP tool do not make missing local data usable.
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

from agenticcre import paths as manifest_paths
from agenticcre.data import paths

# These are the eight unpublished discovery artifacts tracked by REL-06.
# None of the embedding records should gate sequence-based k-mer references.
ARTIFACT_KEYS = {
    "zebrahub_rna_master": "zebrahub_master",
    "zebrahub_rna_for_decima": "zebrahub_rna",
    "zebrahub_multiome": None,
    "zebrahub_atac_h5ad": "zebrahub_atac",
    "zebrahub_atac_peaks_bed": "atac_peaks_bed",
    "peak_metadata_cache_v3": "peak_cache",
    "promoter_embeddings": None,
    "enhancer_embeddings": None,
}


def _is_file(path) -> bool:
    try:
        return bool(path) and Path(path).is_file()
    except OSError:
        return False


def data_preflight(organism: str = "zebrafish") -> dict:
    """Report optional default discovery inputs without loading data or models."""
    if organism.lower() != "zebrafish":
        return {"organism": organism, "artifacts": {}, "capabilities": {}}

    # Reuse the fetch-data source classification; it performs no network calls.
    from agenticcre.cli.fetch_data import source_unavailability

    resolved = {name: paths.resolve(key) if key else None
                for name, key in ARTIFACT_KEYS.items()}
    # de_tools supports these historical overrides ahead of the normal resolver.
    master = os.environ.get("ZEBRAHUB_ATLAS_PATH") or resolved["zebrahub_rna_master"]
    if not _is_file(master):
        master = os.environ.get("ZEBRAHUB_RNA_ATLAS_PATH") or resolved["zebrahub_rna_master"]
    resolved["zebrahub_rna_master"] = master
    multiome = paths.resolve("zebrahub_multiome_dir")
    utility = None
    if multiome:
        base = Path(multiome) / "zebrahub-multiome-analysis"
        resolved["peak_metadata_cache_v3"] = resolved["peak_metadata_cache_v3"] or str(
            base / "notebooks/EDA_peak_parts_list/outputs/V3/peak_metadata_cache.parquet"
        )
        utility = str(base / "scripts/utils/marker_gene_peaks.py")
    utility_present = _is_file(utility)
    if not utility_present:
        try:
            utility_present = importlib.util.find_spec("marker_gene_peaks") is not None
        except (ImportError, ValueError):
            pass

    artifacts = {}
    for name, key in ARTIFACT_KEYS.items():
        # Unwired manifest-only assets are reported as staged, never as an
        # automatically usable tool capability. Do not infer a consumer.
        path = resolved[name] if key else manifest_paths.resolve(name)
        present = _is_file(path)
        record = manifest_paths.artifact(name) or {}
        source_error = source_unavailability(record)
        artifacts[name] = {
            "status": "local-file-present" if present else "unavailable",
            "path": str(path) if path else None,
            "runtime_default": bool(key),
            "source_error": source_error,
            "reason": ("File present; schema/content not validated." if present else
                       "No file at the runtime-resolved location. " + (source_error or
                       "Stage a compatible local artifact before using this analysis.")),
        }

    def capability(*dependencies, additional_missing=()):
        missing = [name for name in dependencies if artifacts[name]["status"] == "unavailable"]
        missing.extend(additional_missing)
        return {"status": "unavailable" if missing else "data-present",
                "dependencies": list(dependencies), "missing": missing}

    return {
        "organism": organism,
        "artifacts": artifacts,
        "capabilities": {
            "de_analysis (default Zebrahub atlas)": capability("zebrahub_rna_master"),
            # The query implementation reads BED; an H5AD or BAM directory
            # alone does not supply peaks to that implementation.
            "atac_peaks_near_tss": capability("zebrahub_atac_peaks_bed"),
            "peaks_from_de_genes": capability(
                "peak_metadata_cache_v3",
                additional_missing=() if utility_present else ("marker_gene_peaks utility",),
            ),
        },
    }


def format_data_preflight(snapshot: dict) -> str:
    """Planning constraints shared by orchestrator and delegated roles."""
    if not snapshot["artifacts"]:
        return ""
    lines = [
        "## Discovery data preflight (before planning)",
        "This snapshot overrides generic workflow instructions that assume these data exist.",
        "Do not plan or delegate an unavailable analysis as runnable. Skip optional steps and "
        "state the limitation; if required for the user's goal, report the missing prerequisite.",
        "Registered MCP tools and public atlas websites are not evidence of local data availability. "
        "A placeholder source cannot be downloaded; compatible locally supplied data may still be used.",
        "data-present/local-file-present means file presence only: schemas, content, runtime dependencies "
        "and scientific suitability still require validation. Explicit user-supplied inputs may satisfy "
        "a missing default; verify them before revising the plan.",
    ]
    for name, state in snapshot["capabilities"].items():
        detail = "; missing: " + ", ".join(state["missing"]) if state["missing"] else ""
        lines.append(f"- {name}: {state['status']}{detail}")
    for name, state in snapshot["artifacts"].items():
        detail = state["reason"]
        if state["status"] == "local-file-present":
            detail += f" Path: {state['path']}."
            if not state["runtime_default"]:
                detail += " Staged asset only; no automatic tool integration is asserted."
        lines.append(f"- {name}: {state['status']}. {detail}")
    lines.append("Missing precomputed embeddings do not disable analyses using explicit reference sequences.")
    return "\n".join(lines)
