"""
Reasoning-only test: Design an adaxial cell enhancer at 16hpf.

Runs the full AgenticCREClient.design() loop with Claude Opus 4 for reasoning,
but intercepts all tool calls with mock responses. This lets us observe:
- How Claude selects tools via the decision tree
- The [REASONING] / [TOOL SELECTION] / [EXPECTED] blocks
- Deviation detection and confidence levels
- The full ReasoningTrace output

Usage:
    python run_reasoning_test.py
"""

import json
import sys
import time
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_root / "src"))

from agenticcre.sdk.client import AgenticCREClient, ToolCallHooks, ReasoningStep

# ============================================================================
# Mock tool responses - realistic but synthetic
#
# Covers all 40 registered tools across 14 modules. Custom responses are
# provided for tools likely to be called in the adaxial-cell design workflow;
# remaining tools get reasonable module-level defaults.
# ============================================================================

# --- Custom (biologically realistic) mocks for adaxial-cell workflow --------

CUSTOM_MOCKS = {
    # ── Decima core (4 tools) ──────────────────────────────────────────────
    "decima_list_celltypes": {
        "celltypes": [
            "adaxial_cell", "blood_progenitors", "cns_neuron", "endoderm",
            "epidermis", "erythrocyte", "eye", "hatching_gland",
            "heart", "hepatocyte", "ionocyte", "lateral_line",
            "macrophage", "muscle", "myotome", "neural_crest",
            "neuromast", "notochord", "olfactory", "optic_cup",
            "otic", "pancreas", "periderm", "pharyngeal_arch",
            "pigment_cell", "pronephros", "somite", "spinal_cord",
            "tailbud", "telencephalon",
        ],
        "total_celltypes": 30,
        "organism": "zebrafish",
        "model": "DanioDecima v1 (tissue-level)",
    },
    "decima_filter_tasks": {
        "matched_tasks": [
            {"task_id": "adaxial_cell_16hpf", "celltype": "adaxial_cell", "timepoint": "16hpf", "score_index": 42},
            {"task_id": "adaxial_cell_18hpf", "celltype": "adaxial_cell", "timepoint": "18hpf", "score_index": 43},
            {"task_id": "adaxial_cell_24hpf", "celltype": "adaxial_cell", "timepoint": "24hpf", "score_index": 44},
        ],
        "total_matched": 3,
        "query": {"celltype": "adaxial_cell"},
    },
    "decima_predict": {
        "predictions": {
            "adaxial_cell_16hpf": 0.72,
            "myotome_16hpf": 0.45,
            "somite_16hpf": 0.38,
            "cns_neuron_16hpf": 0.05,
            "heart_16hpf": 0.03,
            "blood_progenitors_16hpf": 0.02,
        },
        "top_celltype": "adaxial_cell_16hpf",
        "top_score": 0.72,
        "sequence_length": 512,
    },
    "decima_optimize": {
        "optimized_sequence": "ATCGATCG" * 64,  # 512bp placeholder
        "initial_score": 0.72,
        "final_score": 0.91,
        "target_celltype": "adaxial_cell",
        "target_timepoint": "16hpf",
        "iterations_completed": 50,
        "max_iterations": 50,
        "specificity_gap": 0.48,
        "optimization_history": [
            {"iteration": 0, "target_score": 0.72, "background_mean": 0.15},
            {"iteration": 25, "target_score": 0.83, "background_mean": 0.12},
            {"iteration": 50, "target_score": 0.91, "background_mean": 0.10},
        ],
    },

    # ── DE analysis (2 tools) ──────────────────────────────────────────────
    "de_analysis": {
        "top_genes": [
            {"gene": "myod1", "log2fc": 4.2, "pval_adj": 1.2e-45, "cluster": "adaxial_cell"},
            {"gene": "myf5", "log2fc": 3.8, "pval_adj": 3.4e-38, "cluster": "adaxial_cell"},
            {"gene": "smyhc1", "log2fc": 5.1, "pval_adj": 8.7e-52, "cluster": "adaxial_cell"},
            {"gene": "eng2a", "log2fc": 3.1, "pval_adj": 2.1e-28, "cluster": "adaxial_cell"},
            {"gene": "prox1a", "log2fc": 2.9, "pval_adj": 5.5e-25, "cluster": "adaxial_cell"},
        ],
        "total_de_genes": 312,
        "celltype": "adaxial_cell",
    },
    "list_available_celltypes": {
        "celltypes": [
            "adaxial_cell", "blood_progenitors", "cns_neuron", "endoderm",
            "epidermis", "erythrocyte", "eye", "hatching_gland",
            "heart", "hepatocyte", "ionocyte", "lateral_line",
            "macrophage", "muscle", "myotome", "neural_crest",
            "neuromast", "notochord", "olfactory", "optic_cup",
            "otic", "pancreas", "periderm", "pharyngeal_arch",
            "pigment_cell", "pronephros", "somite", "spinal_cord",
            "tailbud", "telencephalon",
        ],
        "total": 30,
        "source": "zebrahub scRNA-seq atlas",
    },

    # ── Promoter tools (2 tools) ──────────────────────────────────────────
    "extract_promoters": {
        "promoters": [
            {
                "gene": "myod1",
                "sequence": "ATCG" * 128,  # 512bp placeholder
                "chrom": "chr1",
                "start": 12345678,
                "end": 12346190,
                "strand": "+",
            },
            {
                "gene": "smyhc1",
                "sequence": "GCTA" * 128,
                "chrom": "chr5",
                "start": 45678901,
                "end": 45679413,
                "strand": "-",
            },
        ],
        "total_extracted": 2,
        "genome": "GRCz11",
    },
    "get_tss_coordinates": {
        "coordinates": [
            {"gene": "myod1", "chrom": "chr1", "tss": 12345678, "strand": "+"},
            {"gene": "smyhc1", "chrom": "chr5", "tss": 45679413, "strand": "-"},
        ],
        "genome": "GRCz11",
        "total": 2,
    },

    # ── Similarity optimization (2 tools) ──────────────────────────────────
    "similarity_optimize": {
        "optimized_sequence": "GCTAGCTA" * 64,
        "initial_score": 0.72,
        "final_score": 0.88,
        "similarity_to_reference": 0.85,
        "target_celltype": "adaxial_cell",
        "iterations_completed": 50,
    },
    "get_similarity_weights": {
        "weights": {
            "adaxial_cell_16hpf": 1.0,
            "myotome_16hpf": 0.7,
            "somite_16hpf": 0.5,
            "cns_neuron_16hpf": 0.1,
        },
        "method": "cosine_similarity",
        "note": "Tissue similarity weights based on transcriptomic profiles",
    },

    # ── Multi-init optimization (3 tools) ──────────────────────────────────
    "multi_init_optimize": {
        "best_sequence": "TACGTACG" * 64,
        "best_score": 0.93,
        "all_results": [
            {"init_idx": 0, "final_score": 0.88, "gene": "myod1"},
            {"init_idx": 1, "final_score": 0.93, "gene": "smyhc1"},
        ],
        "target_celltype": "adaxial_cell",
    },
    "compare_candidates": {
        "comparison": [
            {"candidate": 0, "score": 0.88, "gene": "myod1", "specificity_gap": 0.42},
            {"candidate": 1, "score": 0.93, "gene": "smyhc1", "specificity_gap": 0.51},
        ],
        "best_candidate": 1,
        "metric": "specificity_gap",
    },
    "rank_candidates": {
        "ranked": [
            {"rank": 1, "candidate": 1, "score": 0.93, "gene": "smyhc1"},
            {"rank": 2, "candidate": 0, "score": 0.88, "gene": "myod1"},
        ],
        "ranking_criteria": "target_score",
    },

    # ── JASPAR motif scanning (3 tools) ────────────────────────────────────
    "jaspar_scan": {
        "motifs_found": [
            {"motif": "MYOD1", "score": 12.3, "position": 45, "strand": "+", "pvalue": 1.2e-5},
            {"motif": "MYF5", "score": 10.8, "position": 123, "strand": "+", "pvalue": 3.4e-4},
            {"motif": "MEF2A", "score": 9.5, "position": 234, "strand": "-", "pvalue": 8.7e-4},
            {"motif": "E2F1", "score": 8.2, "position": 67, "strand": "+", "pvalue": 2.1e-3},
        ],
        "total_motifs": 4,
        "sequence_length": 512,
    },
    "get_jaspar_motif_info": {
        "motif_id": "MA0499.2",
        "name": "MYOD1",
        "family": "bHLH",
        "species": "Vertebrates",
        "consensus": "CANNTG",
        "information_content": 12.3,
    },
    "summarize_motif_hits": {
        "summary": {
            "total_hits": 4,
            "unique_motifs": 4,
            "top_family": "bHLH",
            "families": {"bHLH": 2, "MADS": 1, "E2F": 1},
        },
        "biological_interpretation": "Strong enrichment for muscle-specific bHLH factors",
    },

    # ── TFmodisco discovery (2 tools) ──────────────────────────────────────
    "tfmodisco_discover": {
        "motifs_discovered": 3,
        "top_motifs": [
            {"pattern": "CANNTG", "importance": 0.95, "annotation": "E-box (bHLH binding)"},
            {"pattern": "YTAWWWWTAR", "importance": 0.72, "annotation": "MEF2 binding site"},
        ],
    },
    "interpret_tfmodisco_results": {
        "interpretation": {
            "dominant_motif": "E-box (CANNTG)",
            "supporting_motifs": ["MEF2 binding site"],
            "biological_context": "E-box motifs are bound by myogenic bHLH factors (MyoD, Myf5). "
                                  "MEF2 co-binding is a hallmark of muscle-specific enhancers.",
        },
        "confidence": "HIGH",
    },

    # ── Motif validation (3 tools) ─────────────────────────────────────────
    "validate_motifs": {
        "validated_motifs": ["MYOD1", "MYF5", "MEF2A"],
        "unexpected_motifs": ["E2F1"],
        "missing_expected": ["MYOG"],
        "validation_score": 0.75,
        "celltype": "adaxial_cell",
    },
    "get_known_markers": {
        "markers": {
            "adaxial_cell": {
                "transcription_factors": ["myod1", "myf5", "myog", "mef2a", "pax3a"],
                "surface_markers": ["eng2a", "prox1a"],
                "source": "ZFIN + literature",
            },
        },
        "organism": "zebrafish",
    },
    "compare_to_literature": {
        "matches": [
            {"motif": "MYOD1", "literature_support": "strong", "pmid": "12345678"},
            {"motif": "MYF5", "literature_support": "strong", "pmid": "23456789"},
            {"motif": "MEF2A", "literature_support": "moderate", "pmid": "34567890"},
        ],
        "novel_motifs": ["E2F1"],
        "literature_concordance": 0.75,
    },

    # ── Polygraph naturalness (3 tools) ────────────────────────────────────
    "polygraph_score": {
        "naturalness_score": 0.82,
        "gc_content": 0.42,
        "dinucleotide_score": 0.88,
        "kmer_score": 0.79,
        "overall_assessment": "Sequence appears natural - suitable for synthesis",
    },
    "compare_naturalness": {
        "sequences_compared": 2,
        "scores": [
            {"label": "optimized", "naturalness": 0.82, "gc_content": 0.42},
            {"label": "reference", "naturalness": 0.90, "gc_content": 0.45},
        ],
        "delta": -0.08,
    },
    "compute_sequence_embedding": {
        "embedding_dim": 256,
        "embedding": [0.1] * 256,  # Placeholder
        "method": "kmer_frequency",
    },

    # ── Atlas tools (5 tools) ──────────────────────────────────────────────
    "atlas_search": {
        "results": [
            {"atlas": "zebrahub", "dataset": "whole_embryo_16hpf", "celltypes": ["adaxial_cell"]},
        ],
        "total_results": 1,
    },
    "atlas_info": {
        "atlas": "zebrahub",
        "species": "zebrafish",
        "timepoints": ["10hpf", "12hpf", "14hpf", "16hpf", "18hpf", "24hpf"],
        "total_cells": 250000,
        "celltypes": 30,
    },
    "atlas_check_local": {
        "available": True,
        "path": "/hpc/data/zebrahub/whole_embryo_16hpf.h5ad",
        "size_mb": 1200,
    },
    "atlas_download": {
        "status": "already_available",
        "path": "/hpc/data/zebrahub/whole_embryo_16hpf.h5ad",
    },
    "list_available_species": {
        "species": ["zebrafish", "human", "mouse"],
        "atlases_per_species": {"zebrafish": 1, "human": 3, "mouse": 2},
    },

    # ── ATAC-seq tools (3 tools) ──────────────────────────────────────────
    "atac_check_availability": {
        "available": True,
        "datasets": [
            {"timepoint": "16hpf", "format": "bigwig", "celltypes": ["adaxial_cell", "myotome"]},
        ],
    },
    "atac_peaks_near_tss": {
        "peaks": [
            {"chrom": "chr1", "start": 12345500, "end": 12346200, "score": 8.5, "gene": "myod1"},
        ],
        "total_peaks": 1,
        "window": 2000,
    },
    "refine_promoter_boundaries": {
        "refined_promoters": [
            {"gene": "myod1", "original_start": 12345178, "original_end": 12346190,
             "refined_start": 12345500, "refined_end": 12346200, "method": "ATAC-overlap"},
        ],
    },

    # ── Ledidi gradient editing (3 tools) ──────────────────────────────────
    "ledidi_edit": {
        "edited_sequence": "TAGCTAGC" * 64,
        "original_score": 0.72,
        "edited_score": 0.85,
        "n_edits": 15,
        "edit_positions": [23, 45, 67, 89, 112, 134, 156, 178, 201, 223, 245, 267, 289, 312, 334],
        "target_celltype": "adaxial_cell",
        "method": "gradient-guided",
    },
    "ledidi_optimize": {
        "optimized_sequence": "TAGCTAGC" * 64,
        "initial_score": 0.72,
        "final_score": 0.89,
        "iterations": 30,
        "target_celltype": "adaxial_cell",
        "method": "ledidi_gradient_descent",
    },
    "ledidi_compare_to_ism": {
        "comparison": {
            "ledidi_edits": 15,
            "ism_edits": 22,
            "overlap_fraction": 0.60,
            "ledidi_score": 0.85,
            "ism_score": 0.83,
        },
        "recommendation": "Ledidi edits are more efficient (fewer mutations, higher score)",
    },

    # ── Motif tools (2 tools) ─────────────────────────────────────────────
    "motif_scan": {
        "motifs_found": [
            {"motif": "MYOD1", "score": 11.5, "position": 45, "strand": "+"},
            {"motif": "MEF2A", "score": 9.2, "position": 234, "strand": "-"},
        ],
        "total_motifs": 2,
        "method": "PWM scan",
    },
    "motif_interpret": {
        "interpretation": "Sequence contains muscle-lineage TF binding sites (MYOD1, MEF2A). "
                         "E-box at position 45 is consistent with adaxial cell identity.",
        "key_motifs": ["MYOD1", "MEF2A"],
        "confidence": "HIGH",
    },

    # ── CODA/Malinois human MPRA (3 tools) ─────────────────────────────────
    "coda_predict": {
        "K562": 0.15,
        "HepG2": 0.08,
        "SKNSH": 0.12,
        "most_active_celltype": "K562",
        "note": "Low activity in human cell lines (expected for zebrafish enhancer)",
    },
    "coda_list_celltypes": {
        "celltypes": ["K562", "HepG2", "SKNSH"],
        "descriptions": {
            "K562": "Chronic myelogenous leukemia (blood)",
            "HepG2": "Hepatocellular carcinoma (liver)",
            "SKNSH": "Neuroblastoma (neural)",
        },
    },
    "coda_optimize": {
        "best_sequence": "ACGTACGT" * 25,  # 200bp for CODA
        "initial_score": 0.15,
        "final_score": 0.78,
        "target_celltype": "K562",
        "specificity_gap": 0.55,
        "iterations": 100,
    },
}


def mock_execute_tool(self, tool_name: str, tool_input: dict) -> dict:
    """Mock tool execution that returns realistic synthetic results.

    Uses CUSTOM_MOCKS for all 40 registered tools. Every tool call should
    get a meaningful response — no "Unknown tool" errors.
    """
    # Small delay to simulate tool execution
    time.sleep(0.1)

    if tool_name in CUSTOM_MOCKS:
        response = CUSTOM_MOCKS[tool_name].copy()
        # Inject actual input params into response for traceability
        response["_mock"] = True
        response["_tool_input"] = tool_input
        return response
    else:
        # Fallback for truly unknown tools (not in registry)
        return {
            "error": f"Unknown tool: {tool_name}. This tool is not registered.",
            "_mock": True,
            "_tool_input": tool_input,
        }


# ============================================================================
# Hook callbacks for real-time monitoring
# ============================================================================

def on_pre_tool(tool_name, tool_input, reasoning_step):
    """Print reasoning before each tool call."""
    if reasoning_step:
        print(f"\n{'─' * 60}")
        print(f"  REASONING STEP #{reasoning_step.step_number}")
        print(f"  Category:    {reasoning_step.task_category.value}")
        print(f"  Goal:        {reasoning_step.specific_goal}")
        print(f"  Tool:        {reasoning_step.chosen_tool}")
        print(f"  Confidence:  {reasoning_step.confidence.value}")
        if reasoning_step.alternatives_considered:
            print(f"  Alternatives:")
            for alt in reasoning_step.alternatives_considered:
                print(f"    - {alt.tool_name}: {alt.reason_not_chosen}")
        if reasoning_step.is_deviation:
            print(f"  ⚠ DEVIATION: {reasoning_step.deviation.justification}")
        print(f"{'─' * 60}")


def on_post_tool(tool_name, tool_output, success, duration):
    """Print tool result summary."""
    status = "✓" if success else "✗"
    print(f"  {status} {tool_name} completed in {duration*1000:.0f}ms (mock)")


# ============================================================================
# Main
# ============================================================================

def main():
    output_dir = project_root / "results" / "reasoning_test_adaxial_16hpf_Feb2026"
    output_dir.mkdir(parents=True, exist_ok=True)
    log_dir = output_dir / "logs"

    print("=" * 70)
    print("REASONING TEST: Adaxial Cell Enhancer at 16hpf")
    print("=" * 70)
    print(f"Model: claude-opus-4-6")
    print(f"Mode: Reasoning-only (tools mocked)")
    print(f"Output: {output_dir}")
    print()

    # Initialize client with hooks
    client = AgenticCREClient(
        organism="zebrafish",
        model="claude-opus-4-6",
        verbose=True,
        hooks=ToolCallHooks(
            pre_tool_use=on_pre_tool,
            post_tool_use=on_post_tool,
        ),
        log_dir=log_dir,
        execution_mode="direct",
    )

    # Monkeypatch tool execution to use mocks
    import types
    client._execute_tool = types.MethodType(mock_execute_tool, client)

    print("\nStarting design session with mocked tools...\n")

    # Run the design
    goal = (
        "Design an adaxial cell-specific enhancer at 16hpf. "
        "The enhancer should be highly specific to adaxial cells "
        "with minimal off-target activity in other cell types like "
        "muscle, heart, or neural tissues."
    )

    result = client.design(goal=goal, max_turns=15)

    # ========================================================================
    # Save results
    # ========================================================================

    print("\n" + "=" * 70)
    print("SAVING RESULTS")
    print("=" * 70)

    # 1. Reasoning trace JSON
    if result.reasoning:
        trace_path = output_dir / "reasoning_trace.json"
        result.reasoning.save(trace_path)
        print(f"  Saved: {trace_path}")

        # 2. Summary
        summary_path = output_dir / "reasoning_summary.txt"
        summary_path.write_text(result.reasoning.summary())
        print(f"  Saved: {summary_path}")

        # 3. Methods section (publication-ready)
        methods_path = output_dir / "methods_summary.md"
        methods_path.write_text(result.reasoning.generate_methods_summary())
        print(f"  Saved: {methods_path}")

        # 4. Full transcript
        transcript_path = output_dir / "transcript.md"
        transcript_path.write_text(result.reasoning.to_transcript_markdown())
        print(f"  Saved: {transcript_path}")

        # 5. Steps detail
        steps_path = output_dir / "reasoning_steps.json"
        steps_data = [step.to_dict() for step in result.reasoning.steps]
        steps_path.write_text(json.dumps(steps_data, indent=2))
        print(f"  Saved: {steps_path}")

    # 6. Full result metadata
    result_path = output_dir / "design_result.json"
    result_dict = {
        "status": result.status,
        "success": result.success,
        "designed_sequence": result.designed_sequence[:50] + "..." if result.designed_sequence else None,
        "specificity_score": result.specificity_score,
        "error_message": result.error_message,
        "num_tool_calls": len(result.tool_calls),
        "tool_calls_summary": [
            {
                "tool": tc.get("tool_name", "unknown"),
                "success": tc.get("success", False),
                "duration_ms": tc.get("duration_ms", 0),
            }
            for tc in result.tool_calls
        ],
        "reasoning_steps": len(result.reasoning.steps) if result.reasoning else 0,
    }
    result_path.write_text(json.dumps(result_dict, indent=2))
    print(f"  Saved: {result_path}")

    # Print summary
    print("\n" + "=" * 70)
    print("REASONING SUMMARY")
    print("=" * 70)
    if result.reasoning:
        print(result.reasoning.summary())
    else:
        print("No reasoning trace captured.")

    print(f"\nStatus: {result.status}")
    print(f"Tool calls: {len(result.tool_calls)}")
    print(f"Reasoning steps: {len(result.reasoning.steps) if result.reasoning else 0}")


if __name__ == "__main__":
    main()
