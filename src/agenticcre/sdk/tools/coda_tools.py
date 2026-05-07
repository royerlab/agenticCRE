"""
DEPRECATED as of 2026-04-23: use `grelu_predict` / `grelu_optimize` /
`grelu_list_celltypes` from `agenticcre.sdk.tools.grelu_tools` with
`model="mpra-gosai"` instead. This module is kept on disk for benchmark
reproducibility; it is NOT registered in MCP servers or the default registry
(`register_all_tools()` skips it). See `docs/reference/grelu-doc.md`.

---

CODA Tool Wrappers for Claude Agent SDK Integration.

This module provides simple Python function wrappers around CODATools.
These wrappers are designed to work with the Anthropic API tool calling feature.

Key components:
1. Tool functions: coda_predict, coda_list_celltypes, coda_optimize
2. Tool schemas: CODA_TOOL_SCHEMAS for Anthropic API
3. Tool dispatcher: handle_tool_call() for routing tool calls

CODA/Malinois Model Reference:
    Gosai, S.J., Castro, R.I., Fuentes, N. et al.
    "Machine-guided design of cell-type-targeting cis-regulatory elements."
    Nature 634, 1211-1220 (2024).

Usage:
    from agenticcre.sdk.tools.coda_tools import (
        coda_predict,
        coda_optimize,
        CODA_TOOL_SCHEMAS,
        handle_tool_call
    )

    # Direct function call
    result = coda_predict("ATCGATCG..." * 25)  # 200bp sequence

    # Via dispatcher (for API integration)
    result = handle_tool_call("coda_predict", {"sequence": "ATCGATCG..."})

    # Get schemas for Anthropic API
    tools = CODA_TOOL_SCHEMAS
"""

import os
import random
from datetime import datetime
from typing import Any, Dict, List, Optional

# Lazy import to avoid loading heavy dependencies at module import
_tools_instance: Optional[Any] = None


def generate_random_sequence(length: int = 200) -> str:
    """
    Generate random DNA sequence with balanced nucleotide distribution.

    Args:
        length: Length of sequence to generate (default: 200)

    Returns:
        Random DNA sequence string
    """
    bases = ['A', 'T', 'G', 'C']
    return ''.join(random.choices(bases, k=length))


def get_coda_tools_instance(
    artifact_path: Optional[str] = None,
    device: str = "cuda",
    **kwargs
) -> Any:
    """
    Get or create CODATools singleton instance.

    Args:
        artifact_path: Path to Malinois model artifacts.
                      Defaults to CODA_ARTIFACT_PATH env var.
        device: Device to use ('cuda' or 'cpu')

    Returns:
        CODATools instance
    """
    global _tools_instance

    if _tools_instance is None:
        from agenticcre.tools.coda_tools import CODATools

        # Get artifact path from env var if not provided
        if artifact_path is None:
            artifact_path = os.environ.get(
                "CODA_ARTIFACT_PATH",
                "/hpc/scratch/group.data.science/yang-joon.kim/coda/malinois_artifacts__20211113_021200__287348.tar.gz"
            )

        _tools_instance = CODATools(
            artifact_path=artifact_path,
            device=device,
            **kwargs
        )

    return _tools_instance


def reset_coda_tools_instance():
    """Reset the tools instance (useful for testing)."""
    global _tools_instance
    _tools_instance = None


# =============================================================================
# TOOL FUNCTIONS
# =============================================================================

def coda_predict(
    sequence: str,
    reverse_complement: bool = True
) -> Dict[str, Any]:
    """
    Predict regulatory activity across K562, HepG2, SKNSH human cell types.

    This wraps CODATools.predict_activity() with a clean interface
    suitable for API tool calling.

    The CODA/Malinois model predicts MPRA activity (log2 fold change) for
    200bp regulatory elements in three human cell lines.

    Args:
        sequence: DNA sequence (200bp). If shorter/longer, will be padded/cropped.
        reverse_complement: If True, average forward and RC predictions for
                          more robust results (default: True).

    Returns:
        Dict with:
            - K562: Activity in K562 cells (erythroleukemia)
            - HepG2: Activity in HepG2 cells (liver)
            - SKNSH: Activity in SKNSH cells (neural)
            - mean: Mean activity across all cell types
            - max: Maximum activity
            - min: Minimum activity
            - std: Standard deviation
            - specificity: max - mean_of_others
            - most_active_celltype: Cell type with highest activity

    Example:
        >>> result = coda_predict("ATCG" * 50)
        >>> print(f"K562: {result['K562']:.3f}")
        >>> print(f"Most active: {result['most_active_celltype']}")
    """
    tools = get_coda_tools_instance()
    result = tools.predict_activity(
        sequence=sequence,
        reverse_complement=reverse_complement,
        return_dict=True
    )
    return result


def coda_list_celltypes() -> Dict[str, Any]:
    """
    List all available cell types for CODA predictions.

    The CODA/Malinois model predicts activity in three human cell lines
    from MPRA data.

    Returns:
        Dict with:
            - celltypes: List of cell type names ['K562', 'HepG2', 'SKNSH']
            - count: Number of cell types (3)
            - descriptions: Dict mapping cell type to description
            - model: Model name (Malinois)
            - species: Species (human)
            - data_source: Data source (MPRA)

    Example:
        >>> result = coda_list_celltypes()
        >>> print(f"Available: {result['celltypes']}")
        >>> print(f"HepG2: {result['descriptions']['HepG2']}")
    """
    tools = get_coda_tools_instance()
    return tools.list_celltypes()


def coda_optimize(
    target_celltype: str,
    start_sequence: Optional[str] = None,
    element_length: int = 200,
    n_steps: int = 100,
    learning_rate: float = 0.1,
    lambda_specificity: float = 1.0,
    verbose: bool = True,
    output_csv: Optional[str] = None
) -> Dict[str, Any]:
    """
    Optimize DNA sequence for target cell type specificity.

    Uses gradient-based optimization (FastSeqProp + MinGapEnergy) to
    iteratively improve the sequence for specificity to the target cell type
    while minimizing activity in off-target cell types.

    Args:
        target_celltype: Target cell type ('K562', 'HepG2', or 'SKNSH')
        start_sequence: Starting DNA sequence. If not provided, generates
                       random sequence of element_length bp.
        element_length: Length of sequence to generate if no start_sequence
                       provided (default: 200)
        n_steps: Number of optimization steps (default: 100)
        learning_rate: Learning rate for optimizer (default: 0.1)
        lambda_specificity: Weight for specificity term in loss (default: 1.0)
        verbose: Print progress during optimization
        output_csv: Optional path to save optimization history

    Returns:
        Dict with:
            - best_sequence: Optimized DNA sequence
            - best_score: Best loss value
            - target_celltype: Target cell type
            - target_activity: Activity in target cell type
            - off_target_max: Maximum off-target activity
            - specificity_gap: target_activity - off_target_max
            - num_steps: Number of steps run
            - best_step: Step at which best result was found
            - history: List of per-step results (if verbose)
            - output_csv: Path where history was saved

    Example:
        >>> # Optimize for HepG2 (liver) specificity
        >>> result = coda_optimize(
        ...     target_celltype="HepG2",
        ...     n_steps=100
        ... )
        >>> print(f"Best sequence: {result['best_sequence'][:50]}...")
        >>> print(f"Specificity gap: {result['specificity_gap']:.3f}")
        >>>
        >>> # Start from a specific sequence
        >>> result = coda_optimize(
        ...     target_celltype="K562",
        ...     start_sequence="ATCG" * 50,
        ...     n_steps=50
        ... )
    """
    tools = get_coda_tools_instance()

    # Generate random sequence if not provided
    if start_sequence is None:
        start_sequence = generate_random_sequence(element_length)
        if verbose:
            print(f"Generated random starting sequence: {len(start_sequence)}bp")

    # Auto-generate output_csv path if not provided. Prefix with the
    # coordinator's scratch dir (AGENTICCRE_SLURM_OUTPUT_DIR) when set so
    # the trajectory CSV lands next to the rest of the run's artifacts.
    if output_csv is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = (
            f"optimization_history_coda_{target_celltype}_{timestamp}.csv"
        )
        out_dir = os.environ.get("AGENTICCRE_SLURM_OUTPUT_DIR")
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
            output_csv = os.path.join(out_dir, filename)
        else:
            output_csv = filename
        if verbose:
            print(f"Saving optimization history to: {output_csv}")

    result = tools.optimize_sequence(
        target_celltype=target_celltype,
        start_sequence=start_sequence,
        n_steps=n_steps,
        learning_rate=learning_rate,
        lambda_specificity=lambda_specificity,
        verbose=verbose,
        output_csv=output_csv
    )

    # Convert history to JSON-serializable format (remove numpy types)
    if result.get("history"):
        result["history"] = [
            {k: (float(v) if isinstance(v, (int, float)) else v)
             for k, v in entry.items()}
            for entry in result["history"]
        ]

    return result


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

CODA_TOOL_SCHEMAS = [
    {
        "name": "coda_predict",
        "description": (
            "Predict regulatory activity of a DNA sequence across K562, HepG2, "
            "and SKNSH human cell types using the CODA/Malinois MPRA-trained model. "
            "Returns activity scores (log2 fold change) and specificity metrics."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sequence": {
                    "type": "string",
                    "description": (
                        "DNA sequence to predict (200bp). Must contain only "
                        "A, T, C, G characters. Shorter sequences will be padded, "
                        "longer will be center-cropped."
                    )
                },
                "reverse_complement": {
                    "type": "boolean",
                    "description": (
                        "If true, average forward and reverse complement predictions "
                        "for more robust results (default: true)"
                    ),
                    "default": True
                }
            },
            "required": ["sequence"]
        }
    },
    {
        "name": "coda_list_celltypes",
        "description": (
            "List all available cell types for CODA predictions. Returns K562 "
            "(blood/myeloid), HepG2 (liver), and SKNSH (neural) human cell lines "
            "with descriptions."
        ),
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "coda_optimize",
        "description": (
            "Optimize a DNA sequence for target cell type specificity using "
            "gradient-based optimization (FastSeqProp + MinGapEnergy). Maximizes "
            "activity in target cell type while minimizing off-target activity. "
            "If no start_sequence provided, generates a random sequence."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "target_celltype": {
                    "type": "string",
                    "enum": ["K562", "HepG2", "SKNSH"],
                    "description": "Target cell type to optimize for"
                },
                "start_sequence": {
                    "type": "string",
                    "description": (
                        "Starting DNA sequence (200bp). If not provided, "
                        "generates random sequence of element_length bp."
                    )
                },
                "element_length": {
                    "type": "integer",
                    "description": (
                        "Length of sequence to generate if no start_sequence "
                        "provided (default: 200)"
                    ),
                    "default": 200
                },
                "n_steps": {
                    "type": "integer",
                    "description": "Number of optimization steps (default: 100)",
                    "default": 100
                },
                "learning_rate": {
                    "type": "number",
                    "description": "Learning rate for optimizer (default: 0.1)",
                    "default": 0.1
                },
                "lambda_specificity": {
                    "type": "number",
                    "description": (
                        "Weight for specificity term in loss function (default: 1.0)"
                    ),
                    "default": 1.0
                },
                "output_csv": {
                    "type": "string",
                    "description": (
                        "Path to save optimization history CSV. If not provided, "
                        "saves to 'optimization_history_coda_{celltype}_{timestamp}.csv'"
                    )
                }
            },
            "required": ["target_celltype"]
        }
    }
]


# =============================================================================
# TOOL DISPATCHER
# =============================================================================

TOOL_FUNCTIONS = {
    "coda_predict": coda_predict,
    "coda_list_celltypes": coda_list_celltypes,
    "coda_optimize": coda_optimize,
}


def handle_tool_call(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """
    Dispatch a tool call to the appropriate function.

    This is the main entry point for handling tool calls from the Anthropic API.

    Args:
        tool_name: Name of the tool to call
        tool_input: Dictionary of tool input parameters

    Returns:
        Tool result as a dictionary

    Example:
        >>> result = handle_tool_call("coda_predict", {"sequence": "ATCG" * 50})
        >>> print(result["K562"])
    """
    if tool_name not in TOOL_FUNCTIONS:
        return {
            "error": f"Unknown tool: {tool_name}. "
                    f"Available tools: {list(TOOL_FUNCTIONS.keys())}",
            "tool_name": tool_name,
        }

    try:
        return TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }


def get_tool_schemas() -> List[Dict[str, Any]]:
    """Get all CODA tool schemas for Anthropic API."""
    return CODA_TOOL_SCHEMAS


def get_available_tool_names() -> List[str]:
    """Get list of available CODA tool names."""
    return list(TOOL_FUNCTIONS.keys())
