set -euo pipefail
echo "reached the dispatcher call"
set +e
echo "--index ${SLURM_ARRAY_TASK_ID}"
rc=$?
set -e
echo "exit=$rc"
exit $rc
