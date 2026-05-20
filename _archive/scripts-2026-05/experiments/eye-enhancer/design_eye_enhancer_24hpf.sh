#!/bin/bash
#SBATCH --job-name=eye_enh_24hpf
#SBATCH --partition=gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --gpus=1
#SBATCH --mem=32G
#SBATCH --time=3:00:00
#SBATCH --output=logs/eye_enhancer_24hpf_%j.out
#SBATCH --error=logs/eye_enhancer_24hpf_%j.err

# ============================================================================
# Design Eye-Specific Enhancer at 24hpf
# Target: optic cup
# ============================================================================

echo "=============================================="
echo "Eye-Specific Enhancer Design"
echo "=============================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $SLURM_NODELIST"
echo "Target: optic cup at 24hpf"
echo "Timestamp: $(date)"
echo "=============================================="

# Load modules
module purge
module load anaconda/25.3.1
module load cuda/12.1

# Activate conda environment
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate /hpc/mydata/yang-joon.kim/.conda/envs/gReLu

# Navigate to repo
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# Set temporary cache directory to avoid diskcache issues
export XDG_CACHE_HOME=/tmp/cache_$SLURM_JOB_ID
mkdir -p $XDG_CACHE_HOME

# Show environment info
echo ""
echo "Environment check:"
python --version
which python
echo ""

# Create output directory
OUTPUT_DIR="results/eye_enhancer_24hpf"
mkdir -p "$OUTPUT_DIR"

# Run design
echo "Starting optimization for optic cup at 24hpf..."
echo ""

python3 << 'EOF'
import sys
from pathlib import Path

# Add src to path
repo_root = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE")
sys.path.insert(0, str(repo_root / "src"))

import json
import numpy as np
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# Configuration
CHECKPOINT_DIR = "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
OUTPUT_DIR = Path("results/eye_enhancer_24hpf")
TIMEPOINT = "24hpf"
TARGET_CELLTYPE = "optic cup"

# Design parameters
SEQUENCE_LENGTH = 200
SEED = 42
MAX_ITERATIONS = 50
EARLY_STOPPING_PATIENCE = 10

# EBFP cargo sequence
EBFP_seq = (
    'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAACGGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCTGCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAGCCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGCACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGAACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTTCAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACAATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTGCTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGTCCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG'
)

print(f"Initializing tools...")
tools = ZebrafishDecimaTools(checkpoint_dir=CHECKPOINT_DIR)

print(f"Target celltype: {TARGET_CELLTYPE}")
print(f"Timepoint: {TIMEPOINT}")
print()

# Generate random starting sequence
np.random.seed(SEED)
bases = ['A', 'C', 'G', 'T']
start_sequence = ''.join(np.random.choice(bases, SEQUENCE_LENGTH))

print(f"Starting sequence length: {len(start_sequence)}")
print()

# Run optimization using the built-in optimize_sequence method
print("="*60)
print("Starting directed evolution optimization...")
print("="*60)
print()

result = tools.optimize_sequence(
    start_sequence=start_sequence,
    target_celltype=TARGET_CELLTYPE,
    timepoint=TIMEPOINT,
    cargo_seq=EBFP_seq,
    max_iterations=MAX_ITERATIONS,
    early_stopping_patience=EARLY_STOPPING_PATIENCE,
    verbose=True,
    output_csv=str(OUTPUT_DIR / 'optimization_history.csv')
)

# Extract results
best_sequence = result['best_sequence']
specificity_score = result['best_score']
target_mean = result['target_mean']
background_mean = result['background_mean']
num_iterations = result['num_iterations']

print()
print("="*60)
print("RESULTS")
print("="*60)
print()
print(f"Target cell type: {TARGET_CELLTYPE} at {TIMEPOINT}")
print()
print(f"Designed sequence ({len(best_sequence)}bp):")
print(best_sequence)
print()
print(f"Final specificity:        {specificity_score:.4f}")
print(f"Target mean activity:     {target_mean:.4f}")
print(f"Background mean activity: {background_mean:.4f}")
print()
print(f"Iterations: {num_iterations}")
print()

# Save results
results = {
    'target_celltype': TARGET_CELLTYPE,
    'timepoint': TIMEPOINT,
    'designed_sequence': best_sequence,
    'starting_sequence': start_sequence,
    'specificity_score': float(specificity_score),
    'target_mean': float(target_mean),
    'background_mean': float(background_mean),
    'num_iterations': num_iterations,
    'seed': SEED,
}

with open(OUTPUT_DIR / 'design_result.json', 'w') as f:
    json.dump(results, f, indent=2)

with open(OUTPUT_DIR / 'designed_sequence.txt', 'w') as f:
    f.write(best_sequence)

print(f"Results saved to {OUTPUT_DIR}/")
print("  - design_result.json")
print("  - designed_sequence.txt")
print("  - optimization_history.csv")
print()
print("Design complete!")
EOF

echo ""
echo "=============================================="
echo "Job Completed: $(date)"
echo "=============================================="
