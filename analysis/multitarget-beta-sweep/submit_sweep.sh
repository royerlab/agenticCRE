#!/bin/bash
# Submit the multi-target beta sweep array.
#
# PRINTS the sbatch command and exits. Pass --submit to actually queue it.
#
#   ./submit_sweep.sh --rounds 20                     # show
#   ./submit_sweep.sh --rounds 20 --submit            # queue all 31 arms
#   ./submit_sweep.sh --rounds 20 --submit --only 15  # queue one arm
#   ./submit_sweep.sh --rounds 20 --submit --only 1-21 --concurrent 8
#
# --rounds is REQUIRED and must come from probe.sbatch's measured s/round. The
# wall-clock request is derived from it with a 2.5x margin over the probe's
# projection, because the same array can land on an H200 or an A6000 and the
# per-round cost differs by ~2.5x between them.
set -euo pipefail

SWEEP="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WT="$(cd "$SWEEP/../.." && pwd)"
ARMS="$SWEEP/arms.tsv"

ROUNDS=""
SUBMIT=0
ONLY=""
CONCURRENT=10
SEC_PER_ROUND=200      # fallback; override with --sec-per-round from probe.json

while [[ $# -gt 0 ]]; do
  case "$1" in
    --rounds)        ROUNDS="$2"; shift 2 ;;
    --submit)        SUBMIT=1; shift ;;
    --only)          ONLY="$2"; shift 2 ;;
    --concurrent)    CONCURRENT="$2"; shift 2 ;;
    --sec-per-round) SEC_PER_ROUND="$2"; shift 2 ;;
    *) echo "unknown flag: $1" >&2; exit 2 ;;
  esac
done

[[ -n "$ROUNDS" ]] || { echo "--rounds is required (see probe.json)" >&2; exit 2; }
[[ -f "$ARMS" ]] || { echo "missing $ARMS (run make_arms.py)" >&2; exit 2; }

N_ARMS=$(( $(wc -l < "$ARMS") - 1 ))
RANGE="${ONLY:-1-$N_ARMS}"

# 2.5x margin on the projection, plus 12 min for the model load and the
# post-run per-round rescoring pass.
BUDGET_S=$(python - "$ROUNDS" "$SEC_PER_ROUND" <<'PY'
import math, sys
rounds, spr = int(sys.argv[1]), float(sys.argv[2])
total = rounds * spr * 2.5 + 12 * 60
h = int(total // 3600); m = int((total % 3600) // 60) + 1
print(f"{h:02d}:{m:02d}:00")
PY
)

CMD=(sbatch
  --array="${RANGE}%${CONCURRENT}"
  --time="$BUDGET_S"
  --export="ALL,BETA_SWEEP_ROUNDS=$ROUNDS"
  "$SWEEP/sweep.sbatch")

echo "arms in table : $N_ARMS"
echo "array range   : ${RANGE}%${CONCURRENT}"
echo "rounds/arm    : $ROUNDS  (${SEC_PER_ROUND}s/round projected)"
echo "time request  : $BUDGET_S"
echo
echo "${CMD[*]}"

if [[ "$SUBMIT" == "1" ]]; then
  cd "$WT"
  "${CMD[@]}"
else
  echo
  echo "(dry run -- pass --submit to queue)"
fi
