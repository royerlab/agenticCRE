#!/bin/bash
#SBATCH --job-name=test_design
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/directed_evo_celltypes_16hpf/logs/test_job.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/directed_evo_celltypes_16hpf/logs/test_job.err
#SBATCH --time=02:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:h100:1
#SBATCH --mem=32G
#SBATCH --cpus-per-task=4

echo "========================================================================"
echo "TEST SINGLE DESIGN (SLURM JOB)"
echo "========================================================================"
echo ""
echo "Job ID:       ${SLURM_JOB_ID}"
echo "Node:         ${SLURM_NODELIST}"
echo "Start Time:   $(date)"
echo ""

# Load modules
module purge
module load anaconda/25.3.1
module load cuda/12.1

# Activate conda environment
conda activate /hpc/mydata/yang-joon.kim/.conda/envs/gReLu

# Navigate to repo
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# Verify GPU
echo "GPU check:"
nvidia-smi --query-gpu=name,memory.total --format=csv
echo ""

# Run design
python scripts/design/design_all_celltypes.py \
    --celltype myotome \
    --approach simple \
    --job-id ${SLURM_JOB_ID}

EXIT_CODE=$?

echo ""
echo "========================================================================"
echo "Job completed: $(date)"
echo "Exit code: ${EXIT_CODE}"
echo "========================================================================"

exit ${EXIT_CODE}
