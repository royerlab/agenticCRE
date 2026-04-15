#!/bin/bash
#SBATCH --job-name=dc_mhb_endo
#SBATCH --output=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/logs/mhb_endo_%A_%a.out
#SBATCH --error=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/logs/mhb_endo_%A_%a.err
#SBATCH --time=08:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --constraint="h100|h200"
#SBATCH --array=0-2

# DanioCell MHB endogenous seed exploration (3 genes)

GENE_NAMES=("mbd3b" "si_ch211-212k18.5" "sox19a")
GENE_NAME=${GENE_NAMES[$SLURM_ARRAY_TASK_ID]}

# Endogenous 200bp promoter sequences (from Zebrahub seed exploration)
SEQS=(
    "AAAAAGCAAAACAGTGCATCGTATTGTTATCATGTGGTTTATGGTTACCCGACTACCGCGGGCTTTGTCTCGTTAAGTCAACCCTAATCGGGCATAATGTCTTTCATTTGTCTCATTGAAGGGGGAGGGGAGTGAAAGTATAGAGGAAGAGAGGGGGATTTAACATTCACAAAAAAGGCGACACCAACAGAGAATGCGAG"
    "AAAAAAGAGACGGTGTTCCGCGCCATTGAAATGCAAATGTTAGAACAAGGAGAGATTGTATTTGTGTGTGTGTGTGTGTGTGTGTGTGTGTGTGTGTGTGTGTGTGTCTTTGGGAAGGAGGGGAGGAGGGGGGTACGCAGAGTGGACAAGTTTGAGAAAGAGGGGACTTGTTGAGGAAAAACAGCCACACACGCACTC"
    "ACTGTAAAACAAAGCGTTATATTGTAAAGTCCGTTTAAAGAGTTGCAGGTGACGACAGAAACTCTTCTCCCCAAAACCGAGTCCTCCTCCTGCTCTTGGCCTCTCCACATTCACCGCACCCCTTCTTTAGTGATGCTAATATGCAGAGAAAGAAAGCAGCTGGAGGCGGACAGTGATGAAATTCTATTATCACTCAACCA"
)
SEQ=${SEQS[$SLURM_ARRAY_TASK_ID]}

RESULTS_BASE=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell
PROJECT_DIR=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ISM-design-daniocell

echo "=== DanioCell MHB endogenous=$GENE_NAME | Job ${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID} | $(date) ==="

mkdir -p ${RESULTS_BASE}/seed_exploration_mhb/endogenous_${GENE_NAME}

source /etc/profile.d/modules.sh
module load anaconda
module load data.science
eval "$(conda shell.bash hook)"
conda activate gReLu

nvidia-smi --query-gpu=name,memory.total --format=csv

cd $PROJECT_DIR

python scripts/run-ISM/run_daniocell_seed_exploration.py \
    --seed 0 \
    --start_sequence "$SEQ" \
    --label "$GENE_NAME" \
    --target_celltype "midbrain-hindbrain boundary" \
    --timepoint "14-21" \
    --output_dir ${RESULTS_BASE}/seed_exploration_mhb/endogenous_${GENE_NAME} \
    --rounds 100

echo "=== Done exit=$? | $(date) ==="
