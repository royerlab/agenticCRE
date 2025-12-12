#!/usr/bin/env python3
"""
Batch Evaluation of Evolved Regulatory Sequences

Processes all evolved sequences from the design phase and evaluates them using
the TF motif scanning pipeline. Generates motif annotations, ISM-weighted
importance scores, quality scores, and visualizations for each sequence.

Usage:
    # Evaluate all 50 sequences (25 celltypes × 2 approaches)
    python scripts/evaluation/batch_evaluate_designs.py

    # Evaluate specific celltypes
    python scripts/evaluation/batch_evaluate_designs.py \
        --celltypes "brain,neural_crest,myotome"

    # Evaluate specific approach
    python scripts/evaluation/batch_evaluate_designs.py \
        --approaches "simple"

    # Dry run (show what would be evaluated)
    python scripts/evaluation/batch_evaluate_designs.py --dry_run

Author: Yang-Joon Kim
Date: December 9, 2025
"""

import sys
from pathlib import Path
import argparse
from typing import List, Dict, Optional
import warnings
warnings.filterwarnings('ignore')

# Add parent directory to path to import evaluate_sequence
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent.parent))  # repo root

import pandas as pd
import json
from datetime import datetime

# Import evaluation module
from evaluation.evaluate_sequence import evaluate_sequence

# ==============================================================================
# Constants
# ==============================================================================

REPO_ROOT = Path(__file__).parent.parent.parent

# All 25 celltypes at 16hpf
CELLTYPES_16HPF = [
    "adaxial cell",
    "brain",
    "common myeloid progenitor",
    "ectodermal cell",
    "floor plate",
    "hatching gland cell",
    "head mesenchyme",
    "heart",
    "hematopoietic system",
    "lateral mesoderm",
    "lens placode",
    "midbrain hindbrain boundary",
    "myotome",
    "neural crest",
    "neural tube",
    "notochord",
    "optic vesicle",
    "otic placode",
    "paraxial mesoderm",
    "periderm",
    "pronephros",
    "somite",
    "spinal cord neural tube",
    "telencephalon",
    "trigeminal placode",
]

APPROACHES = ["simple", "weighted"]

# Paths
DESIGNS_DIR = REPO_ROOT / "results" / "directed_evo_celltypes_16hpf" / "designs"
EVALUATIONS_DIR = REPO_ROOT / "results" / "directed_evo_celltypes_16hpf" / "evaluations"

# Evaluation parameters
DEFAULT_MOTIF_PVAL = 0.0001
DEFAULT_MOTIF_TOP_N = 50
TIMEPOINT = "16hpf"

# ==============================================================================
# Helper Functions
# ==============================================================================

def sanitize_celltype_name(celltype: str) -> str:
    """Convert celltype name to filename-safe format."""
    return celltype.replace(" ", "_").replace("/", "_")


def load_sequence_from_design(celltype: str, approach: str) -> Optional[str]:
    """
    Load evolved sequence from design outputs.

    Parameters
    ----------
    celltype : str
        Celltype name
    approach : str
        Approach name ("simple" or "weighted")

    Returns
    -------
    str or None
        DNA sequence if found, None otherwise
    """
    celltype_safe = sanitize_celltype_name(celltype)
    design_dir = DESIGNS_DIR / f"{celltype_safe}_{approach}"
    seq_file = design_dir / "optimized_sequence.txt"

    if not seq_file.exists():
        return None

    with open(seq_file, 'r') as f:
        sequence = f.read().strip()

    # Validate sequence
    if not sequence or len(sequence) == 0:
        return None

    if not all(base in 'ATCGNatcgn' for base in sequence):
        print(f"  ⚠ Warning: Sequence contains invalid characters: {celltype} ({approach})")
        return None

    return sequence.upper()


def get_evaluation_output_dir(celltype: str, approach: str) -> Path:
    """Get output directory for evaluation results."""
    celltype_safe = sanitize_celltype_name(celltype)
    output_dir = EVALUATIONS_DIR / f"{celltype_safe}_{approach}"
    return output_dir


def check_if_already_evaluated(celltype: str, approach: str) -> bool:
    """Check if a celltype/approach pair has already been evaluated."""
    output_dir = get_evaluation_output_dir(celltype, approach)
    motifs_file = output_dir / "motifs.csv"
    score_file = output_dir / "evaluation_score.json"

    return motifs_file.exists() and score_file.exists()


# ==============================================================================
# Core Evaluation Function
# ==============================================================================

def evaluate_single_sequence(
    celltype: str,
    approach: str,
    force: bool = False,
    motif_pval_threshold: float = DEFAULT_MOTIF_PVAL,
    motif_top_n: int = DEFAULT_MOTIF_TOP_N,
    generate_plots: bool = True
) -> Dict:
    """
    Evaluate a single evolved sequence.

    Parameters
    ----------
    celltype : str
        Target celltype
    approach : str
        Approach name ("simple" or "weighted")
    force : bool
        If True, overwrite existing evaluations
    motif_pval_threshold : float
        Motif p-value threshold
    motif_top_n : int
        Number of top motifs to analyze
    generate_plots : bool
        Generate visualization plots

    Returns
    -------
    dict
        Evaluation results with status, score, and metadata
    """

    # Check if already evaluated
    if not force and check_if_already_evaluated(celltype, approach):
        return {
            'status': 'skipped',
            'reason': 'already_evaluated',
            'celltype': celltype,
            'approach': approach
        }

    # Load sequence
    sequence = load_sequence_from_design(celltype, approach)

    if sequence is None:
        return {
            'status': 'failed',
            'reason': 'sequence_not_found',
            'celltype': celltype,
            'approach': approach
        }

    # Get output directory
    output_dir = get_evaluation_output_dir(celltype, approach)

    # Run evaluation
    try:
        results = evaluate_sequence(
            sequence=sequence,
            ism_scores=None,  # ISM scores not available yet
            celltype=celltype,
            timepoint=TIMEPOINT,
            output_dir=output_dir,
            motif_pval_threshold=motif_pval_threshold,
            motif_top_n=motif_top_n,
            generate_plots=generate_plots
        )

        return {
            'status': 'success',
            'celltype': celltype,
            'approach': approach,
            'sequence_length': len(sequence),
            'num_motifs': len(results['motifs_df']),
            'total_score': results['score']['total_score'],
            'motif_diversity': results['score']['motif_diversity'],
            'mean_ism_weight': results['score']['mean_ism_weight'],
            'interpretation': results['score']['interpretation'],
            'output_dir': str(output_dir)
        }

    except Exception as e:
        return {
            'status': 'failed',
            'reason': f'evaluation_error: {str(e)}',
            'celltype': celltype,
            'approach': approach
        }


# ==============================================================================
# Batch Processing
# ==============================================================================

def batch_evaluate(
    celltypes: Optional[List[str]] = None,
    approaches: Optional[List[str]] = None,
    force: bool = False,
    motif_pval_threshold: float = DEFAULT_MOTIF_PVAL,
    motif_top_n: int = DEFAULT_MOTIF_TOP_N,
    generate_plots: bool = True,
    save_summary: bool = True
) -> pd.DataFrame:
    """
    Batch evaluate multiple sequences.

    Parameters
    ----------
    celltypes : list of str, optional
        List of celltypes to evaluate. If None, evaluates all 25 celltypes.
    approaches : list of str, optional
        List of approaches to evaluate. If None, evaluates both simple and weighted.
    force : bool
        If True, re-evaluate even if results already exist
    motif_pval_threshold : float
        Motif p-value threshold
    motif_top_n : int
        Number of top motifs to analyze
    generate_plots : bool
        Generate visualization plots
    save_summary : bool
        Save summary CSV

    Returns
    -------
    pd.DataFrame
        Summary of evaluation results
    """

    # Use defaults if not specified
    if celltypes is None:
        celltypes = CELLTYPES_16HPF
    if approaches is None:
        approaches = APPROACHES

    # Calculate total number of sequences
    total = len(celltypes) * len(approaches)

    print("="*70)
    print("BATCH EVALUATION OF EVOLVED SEQUENCES")
    print("="*70)
    print(f"Celltypes: {len(celltypes)}")
    print(f"Approaches: {len(approaches)}")
    print(f"Total sequences: {total}")
    print(f"Force re-evaluation: {force}")
    print(f"Motif p-value threshold: {motif_pval_threshold}")
    print("="*70)
    print()

    # Track results
    results_list = []
    success_count = 0
    skipped_count = 0
    failed_count = 0

    # Evaluate each sequence
    for i, celltype in enumerate(celltypes, 1):
        for j, approach in enumerate(approaches, 1):
            seq_num = (i - 1) * len(approaches) + j

            print(f"[{seq_num}/{total}] Evaluating: {celltype} ({approach})")

            result = evaluate_single_sequence(
                celltype=celltype,
                approach=approach,
                force=force,
                motif_pval_threshold=motif_pval_threshold,
                motif_top_n=motif_top_n,
                generate_plots=generate_plots
            )

            results_list.append(result)

            # Update counters
            if result['status'] == 'success':
                success_count += 1
                print(f"  ✓ Success: Score={result['total_score']:.1f}/100, "
                      f"Motifs={result['num_motifs']}, "
                      f"Diversity={result['motif_diversity']}")
            elif result['status'] == 'skipped':
                skipped_count += 1
                print(f"  ○ Skipped: {result['reason']}")
            else:  # failed
                failed_count += 1
                print(f"  ✗ Failed: {result['reason']}")

            print()

    # Summary
    print("="*70)
    print("BATCH EVALUATION COMPLETE")
    print("="*70)
    print(f"Total: {total}")
    print(f"Success: {success_count}")
    print(f"Skipped: {skipped_count}")
    print(f"Failed: {failed_count}")
    print("="*70)
    print()

    # Create summary dataframe
    summary_df = pd.DataFrame(results_list)

    # Save summary if requested
    if save_summary:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        summary_file = EVALUATIONS_DIR / f"batch_evaluation_summary_{timestamp}.csv"
        summary_df.to_csv(summary_file, index=False)
        print(f"✓ Summary saved: {summary_file}")

        # Also save latest summary
        latest_file = EVALUATIONS_DIR / "batch_evaluation_summary_latest.csv"
        summary_df.to_csv(latest_file, index=False)
        print(f"✓ Latest summary: {latest_file}")

    return summary_df


# ==============================================================================
# Command-Line Interface
# ==============================================================================

def main():
    """CLI for batch evaluation."""

    parser = argparse.ArgumentParser(
        description='Batch evaluate evolved sequences with TF motif scanning',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Evaluate all 50 sequences
  python scripts/evaluation/batch_evaluate_designs.py

  # Evaluate specific celltypes
  python scripts/evaluation/batch_evaluate_designs.py --celltypes "brain,myotome"

  # Evaluate only simple approach
  python scripts/evaluation/batch_evaluate_designs.py --approaches "simple"

  # Force re-evaluation
  python scripts/evaluation/batch_evaluate_designs.py --force

  # Dry run (check what would be evaluated)
  python scripts/evaluation/batch_evaluate_designs.py --dry_run
        """
    )

    parser.add_argument('--celltypes', type=str,
                       help='Comma-separated list of celltypes (default: all 25)')
    parser.add_argument('--approaches', type=str,
                       help='Comma-separated list of approaches (default: simple,weighted)')
    parser.add_argument('--force', action='store_true',
                       help='Force re-evaluation even if results exist')
    parser.add_argument('--motif_pval_threshold', type=float, default=DEFAULT_MOTIF_PVAL,
                       help=f'Motif p-value threshold (default: {DEFAULT_MOTIF_PVAL})')
    parser.add_argument('--motif_top_n', type=int, default=DEFAULT_MOTIF_TOP_N,
                       help=f'Number of top motifs to analyze (default: {DEFAULT_MOTIF_TOP_N})')
    parser.add_argument('--no_plots', action='store_true',
                       help='Skip visualization generation')
    parser.add_argument('--no_summary', action='store_true',
                       help='Do not save summary CSV')
    parser.add_argument('--dry_run', action='store_true',
                       help='Show what would be evaluated without running')

    args = parser.parse_args()

    # Parse celltypes
    if args.celltypes:
        celltypes = [ct.strip() for ct in args.celltypes.split(',')]
        # Validate celltypes
        invalid = [ct for ct in celltypes if ct not in CELLTYPES_16HPF]
        if invalid:
            print(f"Error: Invalid celltypes: {invalid}")
            print(f"Valid celltypes: {', '.join(CELLTYPES_16HPF)}")
            sys.exit(1)
    else:
        celltypes = None  # Will use all celltypes

    # Parse approaches
    if args.approaches:
        approaches = [ap.strip() for ap in args.approaches.split(',')]
        # Validate approaches
        invalid = [ap for ap in approaches if ap not in APPROACHES]
        if invalid:
            print(f"Error: Invalid approaches: {invalid}")
            print(f"Valid approaches: {', '.join(APPROACHES)}")
            sys.exit(1)
    else:
        approaches = None  # Will use all approaches

    # Dry run
    if args.dry_run:
        use_celltypes = celltypes if celltypes else CELLTYPES_16HPF
        use_approaches = approaches if approaches else APPROACHES

        print("="*70)
        print("DRY RUN: What would be evaluated")
        print("="*70)
        print(f"Celltypes ({len(use_celltypes)}): {', '.join(use_celltypes[:5])}...")
        print(f"Approaches ({len(use_approaches)}): {', '.join(use_approaches)}")
        print(f"Total sequences: {len(use_celltypes) * len(use_approaches)}")
        print()

        # Check which sequences exist
        print("Checking for existing sequences...")
        found_count = 0
        for ct in use_celltypes:
            for ap in use_approaches:
                seq = load_sequence_from_design(ct, ap)
                if seq:
                    found_count += 1
                    status = "EXISTS"
                    if check_if_already_evaluated(ct, ap) and not args.force:
                        status += " (already evaluated)"
                else:
                    status = "MISSING"

                print(f"  {ct} ({ap}): {status}")

        print()
        print(f"Found {found_count} / {len(use_celltypes) * len(use_approaches)} sequences")
        print("="*70)
        return

    # Run batch evaluation
    summary_df = batch_evaluate(
        celltypes=celltypes,
        approaches=approaches,
        force=args.force,
        motif_pval_threshold=args.motif_pval_threshold,
        motif_top_n=args.motif_top_n,
        generate_plots=not args.no_plots,
        save_summary=not args.no_summary
    )

    # Print summary statistics
    if len(summary_df) > 0:
        print("\nSummary Statistics:")
        print("-" * 70)

        # Count by status
        status_counts = summary_df['status'].value_counts()
        for status, count in status_counts.items():
            print(f"  {status.capitalize()}: {count}")

        # Success rate
        if 'success' in status_counts:
            success_rate = 100 * status_counts['success'] / len(summary_df)
            print(f"\nSuccess rate: {success_rate:.1f}%")

        # Score statistics (for successful evaluations)
        successful = summary_df[summary_df['status'] == 'success']
        if len(successful) > 0 and 'total_score' in successful.columns:
            print(f"\nScore Statistics:")
            print(f"  Mean: {successful['total_score'].mean():.1f}")
            print(f"  Median: {successful['total_score'].median():.1f}")
            print(f"  Min: {successful['total_score'].min():.1f}")
            print(f"  Max: {successful['total_score'].max():.1f}")

            # Motif statistics
            print(f"\nMotif Statistics:")
            print(f"  Mean motifs: {successful['num_motifs'].mean():.1f}")
            print(f"  Mean diversity: {successful['motif_diversity'].mean():.1f}")


if __name__ == '__main__':
    main()
