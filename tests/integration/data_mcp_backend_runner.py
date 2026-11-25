"""Test-only backend boundary for offline stdio transport acceptance.

The production server runner, factory, schemas, and MCP handlers remain live.
Only expensive or external SDK backend functions are replaced. Each response
echoes the exact function and keyword arguments received by its handler.
"""
from __future__ import annotations

import os
import sys
from unittest.mock import patch

from agenticcre.mcp import analysis_server, discovery_server
from agenticcre.mcp.server_runner import run_server
from agenticcre.sdk.tools import zebrahub_tools


# Explicit backend call signatures; the probes reject misspelled or unrelated
# arguments instead of accepting any keyword bag that reaches the boundary.
FUNCTION_PARAMETERS = {
    "jaspar_scan": "sequence database pval_threshold top_n",
    "get_jaspar_motif_info": "motif_id",
    "summarize_motif_hits": "motifs",
    "tfmodisco_discover": "sequences ism_scores top_n_patterns min_seqlets min_metacluster_size",
    "interpret_tfmodisco_results": "patterns compare_to_jaspar",
    "validate_motifs": "motifs target_celltype species",
    "get_known_markers": "target_celltype species",
    "compare_to_literature": "tf_name target_celltype species",
    "polygraph_score": "sequences reference_set organism",
    "compare_naturalness": "designed_sequences reference_sequences embedding_model",
    "quick_ood_score": "sequences reference_set k organism",
    "batch_ood_analysis": "designed_sequences reference_set output_dir sequence_labels k",
    "fimo_scan": "sequence motif_db p_threshold organism tf_filter",
    "classify_tfs": "tf_list organism celltype",
    "score_motif_windows": "sequence organism window stride top_k celltype_motifs pval_threshold include_hit_positions",
    "atlas_search": "species timepoint modality",
    "atlas_info": "atlas_id species",
    "atlas_check_local": "atlas_id species modality",
    "atlas_download": "atlas_id species modality force output_dir",
    "list_available_species": "",
    "atac_check_availability": "atlas_id timepoint",
    "atac_peaks_near_tss": "genes timepoint atlas_id window",
    "refine_promoter_boundaries": "promoters atac_peaks extend_to_peak",
    "de_analysis": "celltype timepoint top_n method min_fold_change",
    "list_available_celltypes": "timepoint",
    "extract_promoters": "genes species upstream downstream",
    "extract_genomic_sequences": "regions species one_based assembly",
    "get_tss_coordinates": "genes species",
    "census_browse": "organism tissue cell_type contains top_n use_tissue_general",
    "census_validate_expression": "gene_ids target_celltype organism tissue max_cells seed use_tissue_general",
    "zebrahub_list_datasets": "",
    "zebrahub_list_celltypes": "dataset timepoint",
    "zebrahub_de_genes": "dataset timepoint target_celltype off_target_celltypes max_cells top_n",
    "census_de_genes": "target_celltype organism off_target_celltypes tissue n_genes max_cells use_tissue_general seed",
    "peaks_from_de_genes": "genes organism target_celltype min_z max_distance_bp peak_type_keep side include_linked include_nearest return_wide",
}


# Small, deliberately recognizable result contracts. These are transport
# sentinels, not biologically meaningful results.
RESULT_FIELDS = {
    "jaspar_scan": {"motifs": [{"tf_name": "MYOD1", "score": 8.1}]},
    "get_jaspar_motif_info": {"motif_id": "MA0004.1", "consensus": "ACGT"},
    "summarize_motif_hits": {"n_motifs": 1, "tf_families": {"bHLH": 1}},
    "tfmodisco_discover": {"patterns": [{"name": "pattern_0"}]},
    "interpret_tfmodisco_results": {"interpretations": [{"pattern": "pattern_0"}]},
    "validate_motifs": {"validations": [{"tf_name": "MYOD1", "known": True}]},
    "get_known_markers": {"markers": ["MYOD1"]},
    "compare_to_literature": {"is_known_marker": True},
    "polygraph_score": {"scores": [0.75]},
    "compare_naturalness": {"designed_mean": 0.75},
    "quick_ood_score": {"scores": [{"ood_percentile": 0.2}]},
    "fimo_scan": {"matches": [{"tf_name": "MYOD1", "start": 2}]},
    "classify_tfs": {"classifications": [{"tf": "MYOD1", "role": "activator"}]},
    "score_motif_windows": {"windows": [{"start": 0, "end": 4, "score": 1.2}]},
    "atlas_search": {"atlases": [{"id": "fixture"}]},
    "atlas_info": {"id": "fixture", "modalities": ["RNA"]},
    "atlas_check_local": {"ready_to_use": True, "path": "/tmp/fixture.h5ad"},
    "atlas_download": {"status": "download_required", "path": "/tmp/fixture.h5ad"},
    "list_available_species": {"species": [{"species": "zebrafish"}]},
    "atac_check_availability": {"available": True, "timepoint": "15somites"},
    "atac_peaks_near_tss": {"peaks": [{"chrom": "chr1", "start": 100, "end": 200}]},
    "refine_promoter_boundaries": {"promoters": [{"start": 100, "end": 200}]},
    "de_analysis": {"genes": [{"gene": "myod1", "log_fold_change": 2.0}]},
    "list_available_celltypes": {"celltypes": ["myotome"]},
    "extract_promoters": {"promoters": [{"gene": "myod1", "sequence": "ACGT"}]},
    "extract_genomic_sequences": {"sequences": [{"region": "chr1:1-5", "sequence": "ACGT"}]},
    "get_tss_coordinates": {"coordinates": [{"gene": "myod1", "position": 100}]},
    "census_browse": {"celltypes": [{"name": "muscle cell", "n_cells": 42}]},
    "census_validate_expression": {"genes": [{"gene_id": "Myod1", "mean": 1.0}]},
    "zebrahub_list_datasets": {"datasets": [{"dataset_id": "fixture-rna"}]},
    "zebrahub_list_celltypes": {"cell_type_counts": {"heart": 12}},
    "zebrahub_de_genes": {"top_genes": [{"feature_name": "fixture_gene"}]},
    "census_de_genes": {"genes": [{"gene_id": "Myod1", "log_fold_change": 2.0}]},
    "peaks_from_de_genes": {"peaks": [{"peak_id": "chr1:100-200", "max_z": 4.0}]},
}


class Boundary:
    def __getattr__(self, function_name):
        def invoke(**kwargs):
            mode = os.environ.get("DATA_MCP_BACKEND_MODE")
            if function_name == "batch_ood_analysis" and mode in ("failed_status", "cancelled_status"):
                return {"status": mode.split("_")[0]}
            if function_name == "batch_ood_analysis" and mode == "scientific_metric":
                return {"summary": {"n_sequences": 1}, "error": 0.03, "status": "completed"}
            allowed = set(FUNCTION_PARAMETERS[function_name].split())
            unexpected = set(kwargs) - allowed
            if unexpected:
                raise AssertionError(f"{function_name} received unexpected arguments: {sorted(unexpected)}")
            if os.environ.get("DATA_MCP_BACKEND_MODE") == "failure":
                # Cover both structured backend failures and raised exceptions.
                if function_name.startswith(("get_", "extract_", "census_")):
                    raise RuntimeError(f"offline boundary failed: {function_name}")
                return {"error": f"offline boundary failed: {function_name}"}
            if function_name == "batch_ood_analysis":
                return {"summary": {"boundary_tool": function_name, "received": kwargs, "n_sequences": 1},
                        "interpretation": "test fixture", "output_dir": kwargs.get("output_dir")}
            return {"boundary_tool": function_name, "received": kwargs,
                    "status": "ok", **RESULT_FIELDS[function_name]}
        return invoke


for module, getters in (
    (analysis_server, ("_get_jaspar", "_get_tfmodisco", "_get_motif_validate",
                       "_get_polygraph", "_get_polygraph_new", "_get_fimo",
                       "_get_tf_classifier", "_get_motif_window")),
    (discovery_server, ("_get_atlas", "_get_atac", "_get_de", "_get_promoter",
                        "_get_census", "_get_peaks_parts_list")),
):
    for getter in getters:
        setattr(module, getter, lambda: Boundary())


# The public Zebrahub wrappers import their backend module inside each call.
for name in ("zebrahub_list_datasets", "zebrahub_list_celltypes", "zebrahub_de_genes"):
    patch.object(zebrahub_tools, name, autospec=True, side_effect=getattr(Boundary(), name)).start()


if __name__ == "__main__":
    run_server(sys.argv[1])
