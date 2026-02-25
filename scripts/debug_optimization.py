#!/usr/bin/env python
"""
Standalone script for debugging sequence optimization.

This script runs ISM optimization directly without the agent layer,
allowing easy parameter tuning and debugging.

Usage:
    # Basic run
    python scripts/debug_optimization.py

    # With custom parameters
    python scripts/debug_optimization.py --celltype endoderm --iterations 30

    # Quick test (5 iterations)
    python scripts/debug_optimization.py --quick

    # SLURM submission
    sbatch scripts/submit_debug_optimization.sh
"""
import os
import sys
import argparse
import random
import string
from datetime import datetime
from pathlib import Path

# ============================================================================
# ENVIRONMENT SETUP - Must happen before other imports
# ============================================================================

# Create unique cache directory to avoid corruption
RUN_ID = datetime.now().strftime("%Y%m%d_%H%M%S")
CACHE_DIR = f"/hpc/mydata/yang-joon.kim/cache/genomepy/debug_{RUN_ID}"
os.makedirs(CACHE_DIR, exist_ok=True)
os.environ["XDG_CACHE_HOME"] = CACHE_DIR
os.environ["GENOMEPY_CACHE_DIR"] = CACHE_DIR

# Add project to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

# ============================================================================
# CONFIGURATION - Edit these for debugging
# ============================================================================

# Model checkpoint options:
# V1 tissue-level (94 tasks, 10 cell types × timepoints)
CHECKPOINT_V1_TISSUE = "/hpc/scratch/group.data.science/yang-joon.kim/zebrahub-decima/checkpoints/daniodecima-v1-tissue/"

# V2 fine-grained (304 tasks) - original
CHECKPOINT_V2 = "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

# Default checkpoint to use
DEFAULT_CHECKPOINT = CHECKPOINT_V1_TISSUE

# Default optimization parameters
DEFAULT_CONFIG = {
    "target_celltype": "central_nervous_system",
    "timepoint": "16hpf",
    "element_length": 200,
    "max_iterations": 50,
    "early_stopping_patience": 10,
    "min_improvement": 0.001,
}

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def generate_random_sequence(length: int) -> str:
    """Generate a random DNA sequence."""
    return ''.join(random.choices(['A', 'C', 'G', 'T'], k=length))


def print_config(config: dict, checkpoint: str):
    """Print current configuration."""
    print("=" * 70)
    print("OPTIMIZATION CONFIGURATION")
    print("=" * 70)
    print(f"Checkpoint: {checkpoint}")
    print(f"Target: {config['target_celltype']} at {config['timepoint']}")
    print(f"Element length: {config['element_length']} bp")
    print(f"Max iterations: {config['max_iterations']}")
    print(f"Early stopping patience: {config['early_stopping_patience']}")
    print(f"Min improvement: {config['min_improvement']}")
    print(f"Cache directory: {CACHE_DIR}")
    print("=" * 70)


def analyze_result(result: dict, config: dict):
    """Analyze and print optimization results."""
    print("\n" + "=" * 70)
    print("OPTIMIZATION RESULTS")
    print("=" * 70)

    print(f"\nFinal Score: {result['best_score']:.4f}")
    print(f"Target Mean: {result['target_mean']:.4f}")
    print(f"Background Mean: {result['background_mean']:.4f}")
    print(f"Iterations: {result['num_iterations']}")

    print(f"\nBest Sequence ({len(result['best_sequence'])} bp):")
    print(result['best_sequence'])

    # Analyze trajectory
    history = result['history']
    print(f"\n--- Trajectory Analysis ---")
    print(f"Start specificity: {history.iloc[0]['specificity']:.4f}")
    print(f"Final specificity: {history.iloc[-1]['specificity']:.4f}")
    print(f"Improvement: {history.iloc[-1]['specificity'] - history.iloc[0]['specificity']:.4f}")

    # Check for local minima (low target_mean)
    final_target = history.iloc[-1]['target_mean']
    if final_target < 0.1:
        print(f"\n⚠️  WARNING: Low target_mean ({final_target:.4f}) - likely stuck in local minimum!")
        print("    Consider restarting with a different random seed.")
    elif final_target < 1.0:
        print(f"\n⚠️  WARNING: Moderate target_mean ({final_target:.4f}) - may not be optimal.")
    else:
        print(f"\n✓ Good target_mean ({final_target:.4f})")

    # Check specificity sign
    if result['best_score'] < 0:
        print(f"\n⚠️  WARNING: Negative specificity ({result['best_score']:.4f})")
        print("    Target activity is LOWER than background!")

    return history


# ============================================================================
# MAIN OPTIMIZATION FUNCTION
# ============================================================================

def run_optimization(
    checkpoint_dir: str = DEFAULT_CHECKPOINT,
    target_celltype: str = DEFAULT_CONFIG["target_celltype"],
    timepoint: str = DEFAULT_CONFIG["timepoint"],
    element_length: int = DEFAULT_CONFIG["element_length"],
    max_iterations: int = DEFAULT_CONFIG["max_iterations"],
    early_stopping_patience: int = DEFAULT_CONFIG["early_stopping_patience"],
    min_improvement: float = DEFAULT_CONFIG["min_improvement"],
    start_sequence: str = None,
    random_seed: int = None,
    output_dir: str = None,
):
    """
    Run a single optimization and return results.

    Args:
        checkpoint_dir: Path to model checkpoint
        target_celltype: Cell type to optimize for
        timepoint: Developmental timepoint
        element_length: Length of sequence to optimize
        max_iterations: Maximum ISM iterations
        early_stopping_patience: Patience for early stopping
        min_improvement: Minimum improvement threshold
        start_sequence: Starting sequence (random if None)
        random_seed: Random seed for reproducibility
        output_dir: Directory to save results

    Returns:
        Dict with optimization results
    """
    # Set random seed if provided
    if random_seed is not None:
        random.seed(random_seed)
        print(f"Random seed: {random_seed}")

    # Generate or use provided start sequence
    if start_sequence is None:
        start_sequence = generate_random_sequence(element_length)
        print(f"Generated random starting sequence")
    else:
        print(f"Using provided starting sequence")

    print(f"Start sequence: {start_sequence[:50]}...")

    # Build config for logging
    config = {
        "target_celltype": target_celltype,
        "timepoint": timepoint,
        "element_length": element_length,
        "max_iterations": max_iterations,
        "early_stopping_patience": early_stopping_patience,
        "min_improvement": min_improvement,
    }
    print_config(config, checkpoint_dir)

    # Import and initialize tools
    print("\nLoading model...")
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    tools = ZebrafishDecimaTools(
        checkpoint_dir=checkpoint_dir,
        genome='GRCz11',
        tss_location=('4', 29480218),
        window_size=524288,
        tss_offset=163840,
        device='cuda'  # Use 'cpu' if no GPU
    )

    # Trigger model loading (task_df is populated in _load_model)
    tools._load_model()

    # List available cell types
    print(f"\nAvailable cell types at {timepoint}:")
    task_df = tools.task_df

    # Support both V1 and V2 column names
    if 'cell_type' in task_df.columns:
        celltype_col = 'cell_type'
    else:
        celltype_col = 'zebrafish_anatomy_ontology_class_fine'

    timepoint_tasks = task_df[task_df['timepoint'] == timepoint]
    celltypes = sorted(timepoint_tasks[celltype_col].unique())
    for ct in celltypes:
        marker = " <-- TARGET" if ct == target_celltype else ""
        print(f"  - {ct}{marker}")

    # Verify target exists
    if target_celltype not in celltypes:
        print(f"\n❌ ERROR: Target '{target_celltype}' not found at {timepoint}!")
        print(f"Available: {celltypes}")
        return None

    # Setup output
    if output_dir is None:
        output_dir = PROJECT_ROOT / "results" / "debug_optimization"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    output_csv = output_dir / f"optimization_{target_celltype}_{timepoint}_{RUN_ID}.csv"

    # Run optimization
    print(f"\n{'=' * 70}")
    print("STARTING OPTIMIZATION")
    print(f"{'=' * 70}\n")

    result = tools.optimize_sequence(
        start_sequence=start_sequence,
        target_celltype=target_celltype,
        timepoint=timepoint,
        cargo_seq='',
        max_iterations=max_iterations,
        early_stopping_patience=early_stopping_patience,
        min_improvement=min_improvement,
        verbose=True,
        output_csv=str(output_csv),
    )

    # Analyze results
    history = analyze_result(result, config)

    # Save summary
    summary_file = output_dir / f"summary_{target_celltype}_{timepoint}_{RUN_ID}.txt"
    with open(summary_file, 'w') as f:
        f.write(f"Optimization Summary\n")
        f.write(f"{'=' * 50}\n")
        f.write(f"Run ID: {RUN_ID}\n")
        f.write(f"Target: {target_celltype} at {timepoint}\n")
        f.write(f"Checkpoint: {checkpoint_dir}\n")
        f.write(f"\nResults:\n")
        f.write(f"  Best Score: {result['best_score']:.4f}\n")
        f.write(f"  Target Mean: {result['target_mean']:.4f}\n")
        f.write(f"  Background Mean: {result['background_mean']:.4f}\n")
        f.write(f"  Iterations: {result['num_iterations']}\n")
        f.write(f"\nBest Sequence:\n{result['best_sequence']}\n")

    print(f"\n✓ Results saved to:")
    print(f"  CSV: {output_csv}")
    print(f"  Summary: {summary_file}")

    return result


# ============================================================================
# CLI INTERFACE
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Debug sequence optimization",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic run with defaults
  python scripts/debug_optimization.py

  # Target a different cell type
  python scripts/debug_optimization.py --celltype endoderm

  # Quick test (5 iterations)
  python scripts/debug_optimization.py --quick

  # Full run with custom parameters
  python scripts/debug_optimization.py --celltype neural_crest --iterations 100 --seed 42

  # Use V2 checkpoint
  python scripts/debug_optimization.py --checkpoint v2
        """
    )

    parser.add_argument(
        "--celltype", "-c",
        default=DEFAULT_CONFIG["target_celltype"],
        help=f"Target cell type (default: {DEFAULT_CONFIG['target_celltype']})"
    )
    parser.add_argument(
        "--timepoint", "-t",
        default=DEFAULT_CONFIG["timepoint"],
        help=f"Developmental timepoint (default: {DEFAULT_CONFIG['timepoint']})"
    )
    parser.add_argument(
        "--iterations", "-i",
        type=int,
        default=DEFAULT_CONFIG["max_iterations"],
        help=f"Max iterations (default: {DEFAULT_CONFIG['max_iterations']})"
    )
    parser.add_argument(
        "--length", "-l",
        type=int,
        default=DEFAULT_CONFIG["element_length"],
        help=f"Element length in bp (default: {DEFAULT_CONFIG['element_length']})"
    )
    parser.add_argument(
        "--seed", "-s",
        type=int,
        default=None,
        help="Random seed for reproducibility"
    )
    parser.add_argument(
        "--checkpoint",
        choices=["v1", "v2"],
        default="v1",
        help="Model checkpoint version (default: v1)"
    )
    parser.add_argument(
        "--quick", "-q",
        action="store_true",
        help="Quick test mode (5 iterations)"
    )
    parser.add_argument(
        "--output-dir", "-o",
        default=None,
        help="Output directory for results"
    )

    args = parser.parse_args()

    # Select checkpoint
    checkpoint = CHECKPOINT_V1_TISSUE if args.checkpoint == "v1" else CHECKPOINT_V2

    # Quick mode overrides
    iterations = 5 if args.quick else args.iterations

    # Run optimization
    result = run_optimization(
        checkpoint_dir=checkpoint,
        target_celltype=args.celltype,
        timepoint=args.timepoint,
        element_length=args.length,
        max_iterations=iterations,
        random_seed=args.seed,
        output_dir=args.output_dir,
    )

    if result is None:
        sys.exit(1)

    # Exit with error code if optimization failed
    if result['best_score'] < 0:
        print("\n⚠️  Optimization resulted in negative specificity")
        sys.exit(2)

    print("\n✓ Optimization completed successfully")


if __name__ == "__main__":
    main()
