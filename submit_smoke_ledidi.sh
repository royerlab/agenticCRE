#!/bin/bash
#SBATCH --job-name=noto19-ledidi-smoke
#SBATCH --partition=gpu
#SBATCH --gpus=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:20:00
#SBATCH --exclude=gpu-i-1
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-19hpf/logs/ledidi_smoke_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-19hpf/logs/ledidi_smoke_%j.err
set -o pipefail
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-notochord-19hpf
source scripts/activate_grelu.sh
export AGENTICCRE_EXECUTION_MODE=direct
python -c "import agenticcre; print('[setup] agenticcre from', agenticcre.__file__)"
PYTHONUNBUFFERED=1 python smoke_ledidi.py || true
echo "[done] $(date)"
