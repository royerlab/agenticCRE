#!/bin/bash
#SBATCH --job-name=credb-wd
#SBATCH --partition=cpu
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=3-00:00:00
#SBATCH --output=logs/credb_watchdog_%j.out
#
# CRE-DesignBench watchdog. Runs unattended for the weekend so monitoring does
# not depend on an interactive session staying alive.
#
# Every INTERVAL it: reconciles the results tree against squeue, requeues
# transient failures, recomputes cost attribution, and emails a threaded
# report. Exits once every cell is terminal (or the wall runs out).
#
#   sbatch --export=ALL,ARRAY_JOB=<array job id>,OUT=<results dir>,\
#     TASKS=scripts/cre-designbench/tasks/tasks.jsonl,REPS=1 \
#     scripts/cre-designbench/watchdog.slurm
set -uo pipefail   # NOT -e: a failed probe must never kill the watchdog

REPO_ROOT="${SLURM_SUBMIT_DIR:-$PWD}"
cd "$REPO_ROOT"
mkdir -p logs

OUT="${OUT:-results/cre-designbench/run1}"
TASKS="${TASKS:-scripts/cre-designbench/tasks/tasks.jsonl}"
REPS="${REPS:-1}"
ARRAY_JOB="${ARRAY_JOB:-}"
INTERVAL="${INTERVAL:-14400}"        # 4h
# Mail is optional: set MAILTO and AGENTICCRE_REPORT_SENDER to enable it.
MAILTO="${MAILTO:-}"
SUBJECT="${SUBJECT:-CRE-DesignBench weekend run}"
SENDER="${AGENTICCRE_REPORT_SENDER:-}"

source "$REPO_ROOT/scripts/activate_grelu.sh" "$REPO_ROOT" >/dev/null 2>&1

TOTAL=$(( $(grep -cve '^\s*$' -e '^\s*#' "$TASKS") * REPS ))
echo "watchdog up: array=$ARRAY_JOB out=$OUT total=$TOTAL interval=${INTERVAL}s"

cycle=0
while true; do
  cycle=$((cycle + 1))
  STAMP=$(date '+%Y-%m-%d %H:%M')
  BODY="$(mktemp)"; REPORT="$(mktemp)"; COST="$(mktemp)"

  # --requeue resubmits ONLY transient failures with attempts left; cells
  # holding a DONE sentinel are never re-run.
  python scripts/cre-designbench/monitor_bench.py \
    --out "$OUT" --tasks "$TASKS" --reps "$REPS" \
    ${ARRAY_JOB:+--array-job-id "$ARRAY_JOB"} \
    --requeue --markdown "$REPORT" > /dev/null 2>&1
  mon_rc=$?

  python scripts/cre-designbench/cost_report.py \
    --out "$OUT" --markdown "$COST" > /dev/null 2>&1
  cost_rc=$?

  DONE_N=$(find "$OUT" -name DONE 2>/dev/null | wc -l)

  {
    echo "Cycle $cycle at $STAMP — $DONE_N/$TOTAL cells complete."
    echo
    if [ "$cost_rc" -ne 0 ]; then
      echo "*** AN ITEM EXCEEDED THE \$100/TASK CEILING — see cost section. ***"
      echo
    fi
    cat "$REPORT" 2>/dev/null
    echo; echo "----------------------------------------"; echo
    cat "$COST" 2>/dev/null
    echo
    echo "Artifacts: $REPO_ROOT/$OUT   (traces/, runs.jsonl)"
  } > "$BODY"

  if [ -n "$MAILTO" ] && [ -f "$SENDER" ]; then
    python3 "$SENDER" --to "$MAILTO" --subject "$SUBJECT" \
      --stage "$DONE_N/$TOTAL cells" --body-file "$BODY" \
      --thread-file .email-report-thread --lenient >> logs/credb_watchdog_mail.log 2>&1
  fi

  echo "[cycle $cycle] done=$DONE_N/$TOTAL monitor_rc=$mon_rc cost_rc=$cost_rc"
  rm -f "$BODY" "$REPORT" "$COST"

  # Stop once nothing is queued/running AND every cell is terminal.
  live=""
  [ -n "$ARRAY_JOB" ] && live=$(squeue -j "$ARRAY_JOB" -h -o %i 2>/dev/null)
  TERM_N=$(( $(find "$OUT" -name DONE 2>/dev/null | wc -l) + $(find "$OUT" -name FAILED 2>/dev/null | wc -l) ))
  if [ -z "$live" ] && [ "$TERM_N" -ge "$TOTAL" ]; then
    echo "all $TOTAL cells terminal — watchdog exiting"
    break
  fi
  sleep "$INTERVAL"
done
