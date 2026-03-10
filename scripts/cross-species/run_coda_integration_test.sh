#!/bin/bash
#SBATCH --job-name=coda-integration-test
#SBATCH --output=coda_integration_test_%j.out
#SBATCH --error=coda_integration_test_%j.err
#SBATCH --time=1:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --mem=32G
#SBATCH --cpus-per-task=4

# CODA/Malinois Integration Test
# This script tests the CODA tools with actual GPU model inference

echo "=========================================="
echo "CODA/Malinois Integration Test"
echo "=========================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $SLURM_NODELIST"
echo "Start time: $(date)"
echo ""

# Load modules
module load anaconda
module load data.science

# Activate environment
conda activate gReLu

# Set environment variables
export CODA_ARTIFACT_PATH="/hpc/scratch/group.data.science/yang-joon.kim/coda/malinois_artifacts__20211113_021200__287348.tar.gz"
export BODA_PATH="/hpc/scratch/group.data.science/yang-joon.kim/boda2"
export PYTHONPATH="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-CODA-model/src:${BODA_PATH}:${PYTHONPATH}"

cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-CODA-model

echo "Environment:"
echo "  CODA_ARTIFACT_PATH: $CODA_ARTIFACT_PATH"
echo "  BODA_PATH: $BODA_PATH"
echo "  PYTHONPATH: $PYTHONPATH"
echo ""

# Check GPU
echo "GPU Info:"
nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv
echo ""

# Test 1: Basic imports and list_celltypes
echo "=========================================="
echo "Test 1: Basic imports and coda_list_celltypes"
echo "=========================================="
python -c "
from agenticcre.sdk.tools.coda_tools import coda_list_celltypes
result = coda_list_celltypes()
print(f'Available cell types: {result[\"celltypes\"]}')
print(f'Model: {result[\"model\"]}')
print(f'Species: {result[\"species\"]}')
print('Test 1 PASSED')
"

# Test 2: coda_predict with a simple sequence
echo ""
echo "=========================================="
echo "Test 2: coda_predict"
echo "=========================================="
python -c "
from agenticcre.sdk.tools.coda_tools import coda_predict

# Generate a random sequence
import random
seq = ''.join(random.choices('ATGC', k=200))
print(f'Testing sequence: {seq[:50]}...')

result = coda_predict(seq)
print(f'K562: {result[\"K562\"]:.3f}')
print(f'HepG2: {result[\"HepG2\"]:.3f}')
print(f'SKNSH: {result[\"SKNSH\"]:.3f}')
print(f'Most active: {result[\"most_active_celltype\"]}')
print(f'Specificity: {result[\"specificity\"]:.3f}')
print('Test 2 PASSED')
"

# Test 3: Quick optimization (10 steps)
echo ""
echo "=========================================="
echo "Test 3: coda_optimize (10 steps)"
echo "=========================================="
python -c "
from agenticcre.sdk.tools.coda_tools import coda_optimize

result = coda_optimize(
    target_celltype='HepG2',
    n_steps=10,
    verbose=True,
    output_csv='test_optimization_history.csv'
)

print(f'Best sequence: {result[\"best_sequence\"][:50]}...')
print(f'Target activity: {result[\"target_activity\"]:.3f}')
print(f'Off-target max: {result[\"off_target_max\"]:.3f}')
print(f'Specificity gap: {result[\"specificity_gap\"]:.3f}')
print(f'Output CSV: {result[\"output_csv\"]}')
print('Test 3 PASSED')
"

# Test 4: Cross-species transfer (quick mode)
echo ""
echo "=========================================="
echo "Test 4: Cross-species transfer test (quick)"
echo "=========================================="
python scripts/test_cross_species_transfer.py --celltype HepG2 --quick --output cross_species_results

echo ""
echo "=========================================="
echo "All integration tests completed!"
echo "End time: $(date)"
echo "=========================================="
