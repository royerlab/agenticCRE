"""
Mock tool responses for dry-run/demo mode.

These provide realistic fake responses that allow testing the full
orchestration flow without loading heavy models or making real computations.
"""

import random
import string
from typing import Any, Dict

# Realistic mock responses for each tool
MOCK_RESPONSES: Dict[str, Dict[str, Any]] = {
    "decima_list_celltypes": {
        "celltypes": [
            "optic_cup", "lens", "retina", "brain", "spinal_cord",
            "heart", "somite", "notochord", "epidermis", "blood",
            "endothelium", "neural_crest", "otic_vesicle", "hatching_gland",
            "pronephros", "liver", "pancreas", "intestine", "pharynx"
        ],
        "timepoint": "24hpf",
        "count": 19
    },

    "decima_filter_tasks": {
        "target_tasks": ["optic_cup_24hpf_rep1", "optic_cup_24hpf_rep2"],
        "target_count": 2,
        "background_tasks": [
            "brain_24hpf_rep1", "heart_24hpf_rep1", "somite_24hpf_rep1",
            "spinal_cord_24hpf_rep1", "epidermis_24hpf_rep1"
        ],
        "background_count": 45,
        "timepoint": "24hpf"
    },

    "decima_predict": {
        "predictions": {
            "optic_cup": 0.82,
            "lens": 0.45,
            "retina": 0.71,
            "brain": 0.23,
            "heart": 0.12,
            "somite": 0.08
        },
        "mean": 0.402,
        "max": 0.82,
        "min": 0.08,
        "sequence_length": 2048
    },

    "decima_optimize": {
        "best_sequence": None,  # Will be generated
        "best_score": 0.847,
        "start_score": 0.312,
        "improvement": 0.535,
        "target_celltype": "optic_cup",
        "timepoint": "24hpf",
        "target_mean": 0.89,
        "background_mean": 0.11,
        "iterations_run": 50,
        "convergence": True
    },

    "multi_init_optimize": {
        "best_sequence": None,  # Will be generated
        "best_score": 0.872,
        "best_init_index": 7,
        "n_initializations": 10,
        "all_scores": [0.823, 0.801, 0.856, 0.789, 0.834, 0.812, 0.872, 0.845, 0.798, 0.867],
        "target_celltype": "optic_cup",
        "timepoint": "24hpf"
    },

    "similarity_optimize": {
        "best_sequence": None,  # Will be generated
        "best_score": 0.831,
        "start_score": 0.298,
        "improvement": 0.533,
        "similarity": 0.72,
        "target_celltype": "optic_cup",
        "timepoint": "24hpf"
    },

    "jaspar_scan": {
        "motifs": [
            {"name": "PAX6", "score": 0.92, "start": 145, "end": 158, "strand": "+"},
            {"name": "OTX2", "score": 0.88, "start": 312, "end": 325, "strand": "+"},
            {"name": "SOX2", "score": 0.85, "start": 567, "end": 580, "strand": "-"},
            {"name": "RAX", "score": 0.84, "start": 789, "end": 802, "strand": "+"},
            {"name": "SIX3", "score": 0.81, "start": 1023, "end": 1036, "strand": "+"},
            {"name": "LHX2", "score": 0.79, "start": 1234, "end": 1247, "strand": "-"},
        ],
        "n_motifs": 6,
        "sequence_length": 2048,
        "threshold": 0.8
    },

    "polygraph_score": {
        "scores": [
            {
                "sequence_id": "designed_seq",
                "naturalness": 0.87,
                "gc_content": 0.42,
                "complexity": 0.91,
                "repeat_score": 0.05
            }
        ],
        "model": "polygraph_v1"
    },

    "validate_motifs": {
        "validated_motifs": [
            {"name": "PAX6", "known_role": "eye development master regulator"},
            {"name": "OTX2", "known_role": "retinal specification"},
            {"name": "SOX2", "known_role": "neural/eye progenitor maintenance"},
        ],
        "unexpected_motifs": [
            {"name": "GATA3", "note": "typically associated with other lineages"}
        ],
        "missing_expected": [],
        "validation_source": "ZFIN"
    },

    "tfmodisco_query": {
        "patterns": [
            {"pattern_id": "pattern_0", "similarity": 0.89, "tf_annotation": "PAX-like"},
            {"pattern_id": "pattern_1", "similarity": 0.82, "tf_annotation": "Homeobox"},
        ],
        "n_patterns": 2
    },

    "atlas_list_datasets": {
        "datasets": [
            {"name": "zebrahub_24hpf", "celltypes": 19, "cells": 45000},
            {"name": "zebrahub_16hpf", "celltypes": 15, "cells": 38000},
        ],
        "count": 2
    },

    "de_find_markers": {
        "markers": [
            {"gene": "pax6a", "log2fc": 3.2, "pval": 1e-45},
            {"gene": "rx3", "log2fc": 2.8, "pval": 1e-38},
            {"gene": "six3a", "log2fc": 2.5, "pval": 1e-32},
        ],
        "celltype": "optic_cup",
        "n_markers": 3
    },

    "extract_promoters": {
        "sequence": None,  # Will be generated
        "gene": "pax6a",
        "chromosome": "chr7",
        "start": 12345678,
        "end": 12347726,
        "strand": "+",
        "length": 2048
    },
}


def generate_random_sequence(length: int = 2048) -> str:
    """Generate a random DNA sequence."""
    return ''.join(random.choices('ACGT', k=length))


def get_mock_response(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """
    Get a mock response for a tool call.

    Args:
        tool_name: Name of the tool
        tool_input: Input parameters (used to customize response)

    Returns:
        Mock response dictionary
    """
    # Get base response
    if tool_name in MOCK_RESPONSES:
        response = MOCK_RESPONSES[tool_name].copy()
    else:
        # Unknown tool - return generic response
        return {
            "status": "mock",
            "tool_name": tool_name,
            "message": f"Mock response for {tool_name}",
            "input_received": tool_input
        }

    # Customize based on input
    if tool_name == "decima_list_celltypes":
        timepoint = tool_input.get("timepoint", "24hpf")
        response["timepoint"] = timepoint

    elif tool_name == "decima_filter_tasks":
        target = tool_input.get("target_celltype", "optic_cup")
        timepoint = tool_input.get("timepoint", "24hpf")
        response["target_tasks"] = [f"{target}_{timepoint}_rep1", f"{target}_{timepoint}_rep2"]
        response["timepoint"] = timepoint

    elif tool_name == "decima_predict":
        seq_length = len(tool_input.get("sequence", "")) or 2048
        response["sequence_length"] = seq_length

    elif tool_name in ("decima_optimize", "multi_init_optimize", "similarity_optimize"):
        target = tool_input.get("target_celltype", "optic_cup")
        timepoint = tool_input.get("timepoint", "24hpf")
        response["target_celltype"] = target
        response["timepoint"] = timepoint
        # Generate a "designed" sequence
        start_seq = tool_input.get("start_sequence", "")
        if start_seq:
            # Mutate a few positions to simulate optimization
            seq_list = list(start_seq)
            n_mutations = min(50, len(seq_list) // 20)
            for _ in range(n_mutations):
                pos = random.randint(0, len(seq_list) - 1)
                seq_list[pos] = random.choice('ACGT')
            response["best_sequence"] = ''.join(seq_list)
        else:
            response["best_sequence"] = generate_random_sequence(2048)

    elif tool_name == "jaspar_scan":
        threshold = tool_input.get("threshold", 0.8)
        response["threshold"] = threshold

    elif tool_name == "extract_promoters":
        gene = tool_input.get("gene_name", "pax6a")
        length = tool_input.get("length", 2048)
        response["gene"] = gene
        response["length"] = length
        response["sequence"] = generate_random_sequence(length)

    # Add mock indicator
    response["_mock"] = True
    response["_note"] = "This is a simulated response for demo/dry-run mode"

    return response


class MockToolHandler:
    """
    Handler that returns mock responses instead of real tool calls.

    Use this for dry-run mode to test the orchestration flow without
    executing expensive computations.
    """

    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.call_history: list = []

    def handle_tool_call(self, tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
        """Handle a tool call with mock response."""
        if self.verbose:
            print(f"  [MOCK] {tool_name} called")

        response = get_mock_response(tool_name, tool_input)

        # Track call history
        self.call_history.append({
            "tool_name": tool_name,
            "tool_input": tool_input,
            "response": response
        })

        return response

    def get_call_summary(self) -> str:
        """Get a summary of all mock calls made."""
        lines = ["Mock Tool Call Summary:", "=" * 40]
        for i, call in enumerate(self.call_history, 1):
            lines.append(f"{i}. {call['tool_name']}")
            if call['tool_input']:
                for k, v in list(call['tool_input'].items())[:3]:
                    lines.append(f"   {k}: {v}")
        return "\n".join(lines)
