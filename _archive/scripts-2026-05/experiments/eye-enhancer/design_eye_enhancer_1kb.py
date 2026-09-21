#!/usr/bin/env python3
"""
Design 1000bp Eye-Specific Enhancer at 24hpf

This script designs a 1000bp enhancer targeting optic cup at 24hpf
using ISM-based optimization with early stopping.

Key parameters:
- SEQUENCE_LENGTH = 1000 bp (5x longer than previous 200bp design)
- MAX_ITERATIONS = 200 (4x more iterations)
- EARLY_STOPPING_PATIENCE = 10 (stops when improvement plateaus)
- MIN_IMPROVEMENT = 0.001 (threshold for convergence)

Expected runtime: 12-20 hours with early stopping (24h limit set)
"""

import sys
from pathlib import Path
import json
import numpy as np
from datetime import datetime

# Add src to path
REPO_ROOT = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE")
sys.path.insert(0, str(REPO_ROOT / "src"))

from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# =============================================================================
# Configuration
# =============================================================================

# Model paths
CHECKPOINT_DIR = "/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

# Output directory
OUTPUT_DIR = Path("results/eye_enhancer_24hpf_1kb")

# Target specification
TIMEPOINT = "24hpf"
TARGET_CELLTYPE = "optic cup"

# Design parameters - key changes for 1kb design
SEQUENCE_LENGTH = 1000           # 5x longer than previous 200bp
SEED = 42
MAX_ITERATIONS = 100             # Reduced for initial testing
EARLY_STOPPING_PATIENCE = 10     # Monitor last 10 iterations for convergence
MIN_IMPROVEMENT = 0.001          # Stop if improvement below threshold

# EBFP cargo sequence for experimental validation
EBFP_SEQ = (
    'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAACGGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCTGCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAGCCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGCACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGAACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTTCAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACAATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTGCTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGTCCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG'
)


def main():
    """Run the 1kb eye enhancer design optimization."""

    print("=" * 70)
    print("1000bp Eye-Specific Enhancer Design")
    print("=" * 70)
    print()
    print(f"Start time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    print("Configuration:")
    print(f"  Target:              {TARGET_CELLTYPE} at {TIMEPOINT}")
    print(f"  Sequence length:     {SEQUENCE_LENGTH} bp")
    print(f"  Max iterations:      {MAX_ITERATIONS}")
    print(f"  Early stopping:      patience={EARLY_STOPPING_PATIENCE}, min_improvement={MIN_IMPROVEMENT}")
    print(f"  Random seed:         {SEED}")
    print(f"  Output directory:    {OUTPUT_DIR}")
    print()

    # Initialize tools
    print("Initializing Zebrafish Decima tools...")
    tools = ZebrafishDecimaTools(checkpoint_dir=CHECKPOINT_DIR)
    print()

    # Generate random starting sequence
    print(f"Generating random starting sequence ({SEQUENCE_LENGTH} bp)...")
    np.random.seed(SEED)
    bases = ['A', 'C', 'G', 'T']
    start_sequence = ''.join(np.random.choice(bases, SEQUENCE_LENGTH))
    print(f"Starting sequence (first 100bp): {start_sequence[:100]}...")
    print()

    # Run optimization
    print("=" * 70)
    print("Starting ISM optimization with early stopping...")
    print("=" * 70)
    print()
    print("Note: Optimization will stop early if specificity improvement")
    print(f"      falls below {MIN_IMPROVEMENT} over {EARLY_STOPPING_PATIENCE} iterations.")
    print()

    result = tools.optimize_sequence(
        start_sequence=start_sequence,
        target_celltype=TARGET_CELLTYPE,
        timepoint=TIMEPOINT,
        cargo_seq=EBFP_SEQ,
        max_iterations=MAX_ITERATIONS,
        early_stopping_patience=EARLY_STOPPING_PATIENCE,
        min_improvement=MIN_IMPROVEMENT,
        verbose=True,
        output_csv=str(OUTPUT_DIR / 'optimization_history.csv')
    )

    # Extract results
    best_sequence = result['best_sequence']
    specificity_score = result['best_score']
    target_mean = result['target_mean']
    background_mean = result['background_mean']
    num_iterations = result['num_iterations']

    # Print results
    print()
    print("=" * 70)
    print("RESULTS")
    print("=" * 70)
    print()
    print(f"Target cell type: {TARGET_CELLTYPE} at {TIMEPOINT}")
    print()
    print(f"Designed sequence ({len(best_sequence)} bp):")
    # Print in chunks of 100bp for readability
    for i in range(0, len(best_sequence), 100):
        chunk = best_sequence[i:i+100]
        print(f"  {i+1:4d}-{i+len(chunk):4d}: {chunk}")
    print()
    print(f"Final specificity score:  {specificity_score:.4f}")
    print(f"Target mean activity:     {target_mean:.4f}")
    print(f"Background mean activity: {background_mean:.4f}")
    print()
    print(f"Total iterations:         {num_iterations}")
    if num_iterations < MAX_ITERATIONS:
        print(f"  (Early stopping triggered - converged before max iterations)")
    print()

    # Save results
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Save full results as JSON
    results_dict = {
        'target_celltype': TARGET_CELLTYPE,
        'timepoint': TIMEPOINT,
        'designed_sequence': best_sequence,
        'starting_sequence': start_sequence,
        'specificity_score': float(specificity_score),
        'target_mean': float(target_mean),
        'background_mean': float(background_mean),
        'num_iterations': num_iterations,
        'max_iterations': MAX_ITERATIONS,
        'early_stopping_patience': EARLY_STOPPING_PATIENCE,
        'min_improvement': MIN_IMPROVEMENT,
        'sequence_length': SEQUENCE_LENGTH,
        'seed': SEED,
        'timestamp': datetime.now().isoformat(),
    }

    with open(OUTPUT_DIR / 'design_result.json', 'w') as f:
        json.dump(results_dict, f, indent=2)

    # Save designed sequence as plain text
    with open(OUTPUT_DIR / 'designed_sequence.txt', 'w') as f:
        f.write(best_sequence)

    # Create design log/documentation
    log_content = f"""# 1000bp Eye Enhancer Design Log

## Design Parameters
- **Target**: {TARGET_CELLTYPE} at {TIMEPOINT}
- **Sequence length**: {SEQUENCE_LENGTH} bp
- **Max iterations**: {MAX_ITERATIONS}
- **Early stopping**: patience={EARLY_STOPPING_PATIENCE}, min_improvement={MIN_IMPROVEMENT}
- **Seed**: {SEED}

## Results
- **Final specificity**: {specificity_score:.4f}
- **Target mean activity**: {target_mean:.4f}
- **Background mean activity**: {background_mean:.4f}
- **Iterations completed**: {num_iterations} / {MAX_ITERATIONS}
- **Early stopping**: {'Yes' if num_iterations < MAX_ITERATIONS else 'No'}

## Output Files
- `design_result.json` - Full results with all parameters
- `designed_sequence.txt` - Final 1000bp sequence
- `optimization_history.csv` - Per-iteration optimization data

## Timestamp
{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""

    with open(OUTPUT_DIR / 'design_log.md', 'w') as f:
        f.write(log_content)

    print(f"Results saved to {OUTPUT_DIR}/")
    print("  - design_result.json")
    print("  - designed_sequence.txt")
    print("  - optimization_history.csv")
    print("  - design_log.md")
    print()
    print(f"End time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    print("Design complete!")


if __name__ == "__main__":
    main()
