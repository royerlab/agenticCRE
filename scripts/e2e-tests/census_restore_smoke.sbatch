#!/usr/bin/env bash
#SBATCH --job-name=census-smoke
#SBATCH --partition=cpu
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=results/census_smoke/census_smoke_%j.out
#SBATCH --error=results/census_smoke/census_smoke_%j.out
#
# Live smoke test of the restored Census tools against CZ CELLxGENE Census.
#
# --mem=32G is deliberately a hard cap rather than a generous allocation: the
# point of this job is to prove de_genes stays bounded. Before the two-stage
# fetch landed, a max_cells=4000 human-heart request reached 95 GB RSS, so an
# OOM here is a meaningful failure signal, not a provisioning mistake.

set -uo pipefail

REPO_ROOT="${SLURM_SUBMIT_DIR:-$(pwd)}"
cd "$REPO_ROOT" || exit 1
mkdir -p results/census_smoke

# shellcheck disable=SC1091
source scripts/activate_grelu.sh "$REPO_ROOT"

echo "host=$(hostname) job=${SLURM_JOB_ID:-none}"
echo "python=$(which python)"
python -c "import agenticcre; print('agenticcre ->', agenticcre.__file__)"
echo "---------------------------------------------------------------"

/usr/bin/time -v python scripts/e2e-tests/census_restore_smoke.py
rc=$?
echo "---------------------------------------------------------------"
echo "exit_code=$rc"
exit $rc
