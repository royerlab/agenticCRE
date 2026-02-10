"""
Ledidi Tool Wrappers for Claude Agent SDK Integration.

This module provides gradient-based sequence editing using Ledidi.
Ledidi is significantly faster than ISM (in silico mutagenesis) because
it uses gradients to make multiple edits simultaneously rather than
testing each mutation individually.

Key components:
1. Tool functions: ledidi_edit, ledidi_optimize
2. Tool schemas: LEDIDI_TOOL_SCHEMAS for Anthropic API
3. Tool dispatcher: handle_tool_call() for routing tool calls

How Ledidi works:
- Optimizes a continuous weight matrix W via gradient descent
- Uses Gumbel-Softmax reparameterization to sample discrete sequences
- Loss = output_loss (prediction vs target) + input_loss (edit count penalty)
- ~10x faster than greedy ISM since multiple edits happen per gradient step

Usage:
    from agenticcre.sdk.tools.ledidi_tools import (
        ledidi_edit,
        ledidi_optimize,
        LEDIDI_TOOL_SCHEMAS,
        handle_tool_call
    )

    # Direct function call
    result = ledidi_edit(
        sequence="ATCGATCG...",
        target_celltype="myotome",
        timepoint="16hpf"
    )

    # Via dispatcher (for API integration)
    result = handle_tool_call("ledidi_edit", {"sequence": "ATCGATCG..."})

References:
- Schreiber J, Lu Y, Noble W. "Ledidi: Designing genomic edits that induce
  functional activity" (2020). https://github.com/jmschrei/ledidi
"""

import json
import os
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np

# Path to local ledidi installation
LEDIDI_PATH = "/hpc/projects/data.science/yangjoon.kim/github_repos/ledidi"

# Lazy imports to avoid loading heavy dependencies at module import
_ledidi_available: Optional[bool] = None
_decima_model: Optional[Any] = None


def _check_ledidi_available() -> bool:
    """Check if ledidi package is available (installed or local)."""
    global _ledidi_available
    if _ledidi_available is None:
        try:
            import ledidi
            _ledidi_available = True
        except ImportError:
            # Try adding local path
            if LEDIDI_PATH not in sys.path:
                sys.path.insert(0, LEDIDI_PATH)
            try:
                import ledidi
                _ledidi_available = True
            except ImportError:
                _ledidi_available = False
    return _ledidi_available


def _get_decima_model():
    """Get the Decima model for use with Ledidi."""
    global _decima_model
    if _decima_model is None:
        from agenticcre.sdk.tools.decima_tools import get_tools_instance
        tools = get_tools_instance()
        tools._load_model()
        _decima_model = tools.model
    return _decima_model


def _sequence_to_onehot(sequence: str) -> "np.ndarray":
    """
    Convert DNA sequence to one-hot encoding.

    Args:
        sequence: DNA sequence string (A, T, C, G)

    Returns:
        One-hot encoded array of shape (1, 4, len(sequence))
    """
    import numpy as np

    mapping = {'A': 0, 'T': 1, 'C': 2, 'G': 3}
    seq_len = len(sequence)
    onehot = np.zeros((1, 4, seq_len), dtype=np.float32)

    for i, base in enumerate(sequence.upper()):
        if base in mapping:
            onehot[0, mapping[base], i] = 1.0
        else:
            # For ambiguous bases (N), use uniform distribution
            onehot[0, :, i] = 0.25

    return onehot


def _onehot_to_sequence(onehot: "np.ndarray") -> str:
    """
    Convert one-hot encoding back to DNA sequence.

    Args:
        onehot: One-hot encoded array of shape (1, 4, seq_len) or (4, seq_len)

    Returns:
        DNA sequence string
    """
    import numpy as np

    bases = ['A', 'T', 'C', 'G']

    # Handle different input shapes
    if len(onehot.shape) == 3:
        onehot = onehot[0]  # Remove batch dimension

    # Get argmax at each position
    indices = np.argmax(onehot, axis=0)
    return ''.join(bases[i] for i in indices)


def _count_edits(original: str, edited: str) -> int:
    """Count number of positions that differ between two sequences."""
    return sum(1 for a, b in zip(original, edited) if a != b)


# =============================================================================
# TOOL FUNCTIONS
# =============================================================================

def ledidi_edit(
    sequence: str,
    target_celltype: str,
    timepoint: str = "16hpf",
    target_activity: Optional[float] = None,
    max_edits: Optional[int] = None,
    max_iter: int = 500,
    learning_rate: float = 1.0,
    tau: float = 1.0,
    l: float = 0.1,
    batch_size: int = 16,
    early_stopping_iter: int = 100,
    verbose: bool = True,
    output_csv: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Edit a DNA sequence using gradient-based optimization (Ledidi).

    Ledidi uses the Gumbel-Softmax trick to make discrete sequence editing
    differentiable. This enables gradient descent to find optimal edits
    much faster than exhaustive search methods like ISM.

    Args:
        sequence: Starting DNA sequence to edit
        target_celltype: Target cell type to optimize for (e.g., 'myotome')
        timepoint: Developmental timepoint (e.g., '16hpf')
        target_activity: Target activity level. If None, maximizes target - background.
        max_edits: Maximum number of edits allowed. If None, no limit.
        max_iter: Maximum gradient descent iterations (default: 500)
        learning_rate: Gradient descent learning rate (default: 1.0)
        tau: Gumbel-Softmax temperature. Higher = sharper/more discrete (default: 1.0)
        l: Edit penalty weight (lambda). Smaller = prioritize output over fewer edits (default: 0.1)
        batch_size: Number of sequences to sample per iteration (default: 16)
        early_stopping_iter: Stop if no improvement for this many iterations (default: 100)
        verbose: Print progress during optimization
        output_csv: Optional path to save optimization history

    Returns:
        Dict with:
            - edited_sequence: The optimized DNA sequence
            - original_sequence: The input sequence
            - num_edits: Number of positions changed
            - edit_positions: List of {position, original, edited} dicts
            - start_score: Initial specificity score
            - final_score: Final specificity score
            - improvement: Score improvement
            - target_activity: Final mean activity in target cells
            - background_activity: Final mean activity in background cells
            - iterations: Number of iterations run
            - history: Per-iteration optimization history (if output_csv provided)

    Example:
        >>> result = ledidi_edit(
        ...     sequence="ATCG" * 50,
        ...     target_celltype="myotome",
        ...     timepoint="16hpf",
        ...     max_iter=200
        ... )
        >>> print(f"Made {result['num_edits']} edits")
        >>> print(f"Score improved: {result['improvement']:.4f}")
    """
    import torch
    import numpy as np

    # Check if ledidi is available
    if not _check_ledidi_available():
        return {
            "error": f"Ledidi package not found. Expected at: {LEDIDI_PATH}",
            "fallback_suggestion": "Use decima_optimize (ISM-based) instead"
        }

    from ledidi import ledidi, Ledidi

    # Get Decima model and task info
    from agenticcre.sdk.tools.decima_tools import get_tools_instance
    tools = get_tools_instance()
    tools._load_model()

    # Filter tasks for target and background
    target_tasks, background_tasks = tools.filter_celltypes(
        target_celltype=target_celltype,
        timepoint=timepoint
    )

    if len(target_tasks) == 0:
        return {
            "error": f"No tasks found for {target_celltype} at {timepoint}",
            "edited_sequence": sequence,
            "num_edits": 0,
        }

    target_indices = target_tasks.index.values
    background_indices = background_tasks.index.values

    # Determine device
    device = 'cuda' if torch.cuda.is_available() else 'cpu'

    # Convert sequence to one-hot encoding
    X = _sequence_to_onehot(sequence)
    X_tensor = torch.tensor(X, dtype=torch.float32).to(device)

    # Get initial predictions
    with torch.no_grad():
        initial_pred = tools.predict_activity(sequence)
        start_target = float(initial_pred[target_indices].mean())
        start_background = float(initial_pred[background_indices].mean())
        start_score = start_target - start_background

    if verbose:
        print(f"Initial score: {start_score:.4f} (target: {start_target:.4f}, bg: {start_background:.4f})")

    # Create a wrapper model that returns negative specificity score
    # (Ledidi minimizes, so we negate specificity to maximize it)
    class SpecificityWrapper(torch.nn.Module):
        def __init__(self, model, target_idx, bg_idx):
            super().__init__()
            self.model = model
            self.register_buffer('target_idx', torch.tensor(target_idx, dtype=torch.long))
            self.register_buffer('bg_idx', torch.tensor(bg_idx, dtype=torch.long))

        def forward(self, x):
            # Model expects (batch, 4, seq_len)
            pred = self.model(x)
            # Return negative specificity (ledidi minimizes MSE to y_bar)
            target_mean = pred[:, self.target_idx].mean(dim=1, keepdim=True)
            bg_mean = pred[:, self.bg_idx].mean(dim=1, keepdim=True)
            # Return negative so minimizing this maximizes specificity
            return -(target_mean - bg_mean)

    wrapped_model = SpecificityWrapper(
        tools.model,
        target_indices,
        background_indices
    ).to(device)

    # Target: we want output to be as negative as possible (high specificity)
    # Setting y_bar to a large negative value encourages high specificity
    y_bar = torch.tensor([[-10.0]], dtype=torch.float32).to(device)

    # Run Ledidi optimization
    history = None
    try:
        result = ledidi(
            wrapped_model,
            X_tensor,
            y_bar,
            device=device,
            return_history=output_csv is not None,
            # Ledidi class parameters via **kwargs
            tau=tau,
            l=l,
            batch_size=batch_size,
            max_iter=max_iter,
            early_stopping_iter=early_stopping_iter,
            lr=learning_rate,
            verbose=verbose,
        )

        # Handle return value (may include history)
        if output_csv is not None and isinstance(result, tuple):
            X_edited, history = result
        else:
            X_edited = result
            history = None

    except Exception as e:
        import traceback
        return {
            "error": f"Ledidi optimization failed: {str(e)}",
            "traceback": traceback.format_exc(),
            "edited_sequence": sequence,
            "num_edits": 0,
        }

    # Convert back to sequence - take first sample from batch
    X_edited_np = X_edited.cpu().numpy() if hasattr(X_edited, 'cpu') else X_edited
    if len(X_edited_np.shape) == 3:
        X_edited_np = X_edited_np[0]  # Take first from batch
    edited_sequence = _onehot_to_sequence(X_edited_np)

    # Count and identify edits
    num_edits = _count_edits(sequence, edited_sequence)
    edit_positions = []
    for i, (orig, new) in enumerate(zip(sequence, edited_sequence)):
        if orig != new:
            edit_positions.append({
                "position": i,
                "original": orig,
                "edited": new
            })

    # Enforce max_edits constraint if specified
    if max_edits is not None and num_edits > max_edits:
        # Keep only the first max_edits (ideally would rank by impact)
        edited_list = list(edited_sequence)
        kept_positions = set(ep["position"] for ep in edit_positions[:max_edits])
        for i, orig in enumerate(sequence):
            if i not in kept_positions:
                edited_list[i] = orig
        edited_sequence = ''.join(edited_list)
        num_edits = max_edits
        edit_positions = edit_positions[:max_edits]

    # Get final predictions
    with torch.no_grad():
        final_pred = tools.predict_activity(edited_sequence)
        final_target = float(final_pred[target_indices].mean())
        final_background = float(final_pred[background_indices].mean())
        final_score = final_target - final_background

    if verbose:
        print(f"Final score: {final_score:.4f} (target: {final_target:.4f}, bg: {final_background:.4f})")
        print(f"Made {num_edits} edits, improvement: {final_score - start_score:.4f}")

    # Save history if requested
    history_records = None
    if output_csv and history:
        import pandas as pd
        # History is a dict with lists
        history_df = pd.DataFrame({
            'iteration': range(len(history.get('total_loss', []))),
            'input_loss': history.get('input_loss', []),
            'output_loss': history.get('output_loss', []),
            'total_loss': history.get('total_loss', []),
        })
        history_df.to_csv(output_csv, index=False)
        history_records = history_df.to_dict('records')
        if verbose:
            print(f"Saved optimization history to: {output_csv}")

    return {
        "edited_sequence": edited_sequence,
        "original_sequence": sequence,
        "num_edits": num_edits,
        "edit_positions": edit_positions,
        "start_score": start_score,
        "final_score": final_score,
        "improvement": final_score - start_score,
        "target_activity": final_target,
        "background_activity": final_background,
        "target_celltype": target_celltype,
        "timepoint": timepoint,
        "max_iter": max_iter,
        "history": history_records,
        "output_csv": output_csv,
    }


def ledidi_optimize(
    target_celltype: str,
    start_sequence: Optional[str] = None,
    timepoint: str = "16hpf",
    element_length: int = 200,
    max_iter: int = 500,
    learning_rate: float = 1.0,
    tau: float = 1.0,
    l: float = 0.1,
    batch_size: int = 16,
    n_restarts: int = 1,
    verbose: bool = True,
    output_csv: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Optimize a DNA sequence for cell-type specificity using Ledidi.

    This is a higher-level wrapper around ledidi_edit that:
    - Generates random starting sequence if not provided
    - Supports multiple restarts to escape local minima
    - Returns the best result across restarts

    Args:
        target_celltype: Target cell type to optimize for (e.g., 'myotome')
        start_sequence: Starting DNA sequence. If None, generates random sequence.
        timepoint: Developmental timepoint (e.g., '16hpf')
        element_length: Length of random sequence if start_sequence not provided
        max_iter: Maximum gradient descent iterations per restart
        learning_rate: Gradient descent learning rate
        tau: Gumbel-Softmax temperature (default: 1.0)
        l: Edit penalty weight (lambda) (default: 0.1)
        batch_size: Number of sequences to sample per iteration
        n_restarts: Number of random restarts (default: 1)
        verbose: Print progress
        output_csv: Optional path to save optimization history

    Returns:
        Dict with:
            - best_sequence: Best optimized sequence across restarts
            - best_score: Best specificity score achieved
            - start_score: Initial score (of best restart)
            - improvement: Score improvement
            - num_edits: Number of edits from starting sequence
            - target_mean: Final target cell type activity
            - background_mean: Final background activity
            - all_results: Results from all restarts (if n_restarts > 1)

    Example:
        >>> result = ledidi_optimize(
        ...     target_celltype="myotome",
        ...     timepoint="16hpf",
        ...     max_iter=300,
        ...     n_restarts=3
        ... )
        >>> print(f"Best score: {result['best_score']:.4f}")
    """
    from agenticcre.sdk.tools.decima_tools import generate_random_sequence

    # Generate starting sequence if not provided
    if start_sequence is None:
        start_sequence = generate_random_sequence(element_length)
        if verbose:
            print(f"Generated random starting sequence: {len(start_sequence)} bp")

    all_results = []
    best_result = None
    best_score = float('-inf')

    for restart in range(n_restarts):
        if verbose and n_restarts > 1:
            print(f"\n--- Restart {restart + 1}/{n_restarts} ---")

        # Use different random initialization for each restart
        if restart > 0:
            current_sequence = generate_random_sequence(len(start_sequence))
        else:
            current_sequence = start_sequence

        # Generate unique output path for this restart
        restart_csv = None
        if output_csv:
            base, ext = os.path.splitext(output_csv)
            restart_csv = f"{base}_restart{restart}{ext}"

        result = ledidi_edit(
            sequence=current_sequence,
            target_celltype=target_celltype,
            timepoint=timepoint,
            max_iter=max_iter,
            learning_rate=learning_rate,
            tau=tau,
            l=l,
            batch_size=batch_size,
            verbose=verbose,
            output_csv=restart_csv,
        )

        all_results.append(result)

        if "error" not in result and result["final_score"] > best_score:
            best_score = result["final_score"]
            best_result = result

    if best_result is None:
        return {
            "error": "All restarts failed",
            "all_results": all_results
        }

    # Auto-generate output_csv if not provided
    if output_csv is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_csv = f"optimization_history_ledidi_{target_celltype}_{timepoint}_{timestamp}.csv"

    return {
        "best_sequence": best_result["edited_sequence"],
        "best_score": best_result["final_score"],
        "start_score": best_result["start_score"],
        "improvement": best_result["improvement"],
        "num_edits": best_result["num_edits"],
        "edit_positions": best_result["edit_positions"],
        "target_mean": best_result["target_activity"],
        "background_mean": best_result["background_activity"],
        "target_celltype": target_celltype,
        "timepoint": timepoint,
        "max_iter": max_iter,
        "n_restarts": n_restarts,
        "all_results": all_results if n_restarts > 1 else None,
        "output_csv": output_csv,
    }


def ledidi_compare_to_ism(
    sequence: str,
    target_celltype: str,
    timepoint: str = "16hpf",
    max_iter_ledidi: int = 200,
    max_iterations_ism: int = 50,
    verbose: bool = True,
) -> Dict[str, Any]:
    """
    Compare Ledidi gradient-based editing to ISM greedy optimization.

    This runs both methods on the same starting sequence and compares:
    - Final scores achieved
    - Number of mutations made
    - Time taken

    Args:
        sequence: Starting DNA sequence
        target_celltype: Target cell type
        timepoint: Developmental timepoint
        max_iter_ledidi: Max iterations for Ledidi (default: 200)
        max_iterations_ism: Iterations for ISM/decima_optimize (default: 50)
        verbose: Print progress

    Returns:
        Dict with comparison results for both methods
    """
    import time
    from agenticcre.sdk.tools.decima_tools import decima_optimize

    results = {}

    # Run Ledidi
    if verbose:
        print("=== Running Ledidi (gradient-based) ===")
    start_time = time.time()
    ledidi_result = ledidi_edit(
        sequence=sequence,
        target_celltype=target_celltype,
        timepoint=timepoint,
        max_iter=max_iter_ledidi,
        verbose=verbose,
    )
    ledidi_time = time.time() - start_time

    results["ledidi"] = {
        "final_score": ledidi_result.get("final_score"),
        "num_edits": ledidi_result.get("num_edits"),
        "improvement": ledidi_result.get("improvement"),
        "time_seconds": ledidi_time,
        "error": ledidi_result.get("error"),
    }

    # Run ISM
    if verbose:
        print("\n=== Running ISM (greedy) ===")
    start_time = time.time()
    ism_result = decima_optimize(
        target_celltype=target_celltype,
        start_sequence=sequence,
        timepoint=timepoint,
        max_iterations=max_iterations_ism,
        verbose=verbose,
    )
    ism_time = time.time() - start_time

    # Count ISM edits
    ism_edits = _count_edits(sequence, ism_result.get("best_sequence", sequence))

    results["ism"] = {
        "final_score": ism_result.get("best_score"),
        "num_edits": ism_edits,
        "improvement": ism_result.get("improvement"),
        "time_seconds": ism_time,
        "error": ism_result.get("error"),
    }

    # Summary comparison
    if verbose:
        ledidi_score = results['ledidi']['final_score']
        ism_score = results['ism']['final_score']
        print("\n=== Comparison Summary ===")
        if ledidi_score is not None:
            print(f"Ledidi: score={ledidi_score:.4f}, "
                  f"edits={results['ledidi']['num_edits']}, "
                  f"time={ledidi_time:.1f}s")
        else:
            print(f"Ledidi: FAILED - {results['ledidi']['error']}")
        if ism_score is not None:
            print(f"ISM:    score={ism_score:.4f}, "
                  f"edits={results['ism']['num_edits']}, "
                  f"time={ism_time:.1f}s")
        else:
            print(f"ISM:    FAILED - {results['ism']['error']}")

    results["comparison"] = {
        "ledidi_faster": ledidi_time < ism_time,
        "speedup": ism_time / ledidi_time if ledidi_time > 0 else float('inf'),
        "ledidi_better_score": (results["ledidi"]["final_score"] or 0) > (results["ism"]["final_score"] or 0),
        "ledidi_fewer_edits": (results["ledidi"]["num_edits"] or 0) < (results["ism"]["num_edits"] or 0),
    }

    return results


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

LEDIDI_TOOL_SCHEMAS = [
    {
        "name": "ledidi_edit",
        "description": (
            "Edit a DNA sequence using gradient-based optimization (Ledidi). "
            "Ledidi uses the Gumbel-Softmax trick to make discrete sequence editing "
            "differentiable, enabling faster optimization than ISM. It finds minimal "
            "edits needed to achieve desired cell-type specificity. "
            "Use this when you want to REFINE an existing sequence with targeted edits."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sequence": {
                    "type": "string",
                    "description": "Starting DNA sequence to edit. Must contain only A, T, C, G characters."
                },
                "target_celltype": {
                    "type": "string",
                    "description": "Target cell type to optimize for (e.g., 'myotome', 'neural_crest')"
                },
                "timepoint": {
                    "type": "string",
                    "description": "Developmental timepoint (e.g., '16hpf', '24hpf')",
                    "default": "16hpf"
                },
                "max_edits": {
                    "type": "integer",
                    "description": "Maximum number of edits allowed. If not set, no limit."
                },
                "max_iter": {
                    "type": "integer",
                    "description": "Maximum gradient descent iterations (default: 500)",
                    "default": 500
                },
                "learning_rate": {
                    "type": "number",
                    "description": "Gradient descent learning rate (default: 1.0)",
                    "default": 1.0
                },
                "tau": {
                    "type": "number",
                    "description": "Gumbel-Softmax temperature. Higher = sharper/more discrete (default: 1.0)",
                    "default": 1.0
                },
                "l": {
                    "type": "number",
                    "description": "Edit penalty weight (lambda). Smaller = prioritize output over fewer edits (default: 0.1)",
                    "default": 0.1
                },
                "batch_size": {
                    "type": "integer",
                    "description": "Number of sequences to sample per iteration (default: 16)",
                    "default": 16
                },
                "output_csv": {
                    "type": "string",
                    "description": "Path to save optimization history CSV"
                }
            },
            "required": ["sequence", "target_celltype"]
        }
    },
    {
        "name": "ledidi_optimize",
        "description": (
            "Optimize a DNA sequence for cell-type specificity using Ledidi gradient descent. "
            "This is a higher-level function that can generate random starting sequences "
            "and run multiple restarts. Faster than ISM (decima_optimize) for making many edits. "
            "Use this for DE NOVO sequence design when you don't have a starting sequence."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "target_celltype": {
                    "type": "string",
                    "description": "Target cell type to optimize for (e.g., 'myotome')"
                },
                "start_sequence": {
                    "type": "string",
                    "description": "Starting DNA sequence. If not provided, generates random sequence."
                },
                "timepoint": {
                    "type": "string",
                    "description": "Developmental timepoint",
                    "default": "16hpf"
                },
                "element_length": {
                    "type": "integer",
                    "description": "Length of random sequence if start_sequence not provided",
                    "default": 200
                },
                "max_iter": {
                    "type": "integer",
                    "description": "Maximum gradient descent iterations per restart",
                    "default": 500
                },
                "l": {
                    "type": "number",
                    "description": "Edit penalty weight (lambda). Smaller = more edits allowed (default: 0.1)",
                    "default": 0.1
                },
                "n_restarts": {
                    "type": "integer",
                    "description": "Number of random restarts to escape local minima",
                    "default": 1
                },
                "output_csv": {
                    "type": "string",
                    "description": "Path to save optimization history"
                }
            },
            "required": ["target_celltype"]
        }
    },
    {
        "name": "ledidi_compare_to_ism",
        "description": (
            "Compare Ledidi gradient-based editing to ISM greedy optimization. "
            "Runs both methods on the same starting sequence and compares scores, "
            "edit counts, and timing. Useful for understanding which method works "
            "better for a specific sequence/target combination."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sequence": {
                    "type": "string",
                    "description": "Starting DNA sequence to optimize"
                },
                "target_celltype": {
                    "type": "string",
                    "description": "Target cell type"
                },
                "timepoint": {
                    "type": "string",
                    "description": "Developmental timepoint",
                    "default": "16hpf"
                },
                "max_iter_ledidi": {
                    "type": "integer",
                    "description": "Max iterations for Ledidi",
                    "default": 200
                },
                "max_iterations_ism": {
                    "type": "integer",
                    "description": "Iterations for ISM/decima_optimize",
                    "default": 50
                }
            },
            "required": ["sequence", "target_celltype"]
        }
    }
]


# =============================================================================
# TOOL DISPATCHER
# =============================================================================

LEDIDI_TOOL_FUNCTIONS = {
    "ledidi_edit": ledidi_edit,
    "ledidi_optimize": ledidi_optimize,
    "ledidi_compare_to_ism": ledidi_compare_to_ism,
}


def handle_tool_call(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """
    Dispatch a tool call to the appropriate function.

    Args:
        tool_name: Name of the tool to call
        tool_input: Dictionary of tool input parameters

    Returns:
        Tool result as a dictionary

    Raises:
        ValueError: If tool_name is not recognized
    """
    if tool_name not in LEDIDI_TOOL_FUNCTIONS:
        raise ValueError(
            f"Unknown tool: {tool_name}. "
            f"Available tools: {list(LEDIDI_TOOL_FUNCTIONS.keys())}"
        )

    try:
        return LEDIDI_TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }


def get_tool_schemas() -> List[Dict[str, Any]]:
    """Get all Ledidi tool schemas for Anthropic API."""
    return LEDIDI_TOOL_SCHEMAS


def get_available_tool_names() -> List[str]:
    """Get list of available tool names."""
    return list(LEDIDI_TOOL_FUNCTIONS.keys())
