#!/bin/bash
# Block until every task of an array reaches a terminal state, then print the
# per-state tally from sacct.
#
# An empty `squeue | grep <prefix>` does NOT mean done, so the exit condition is
# checked with `squeue -j <jobid>` on the array id AND confirmed against sacct.
# No `set -o pipefail`: piping into head/grep -q under pipefail raises SIGPIPE.
set -eu
JOB="${1:?usage: wait_for_array.sh <arrayjobid> [poll_seconds] [max_seconds]}"
POLL="${2:-300}"
MAX="${3:-72000}"
START=$(date +%s)
while true; do
  ACTIVE=$(squeue -h -j "$JOB" -t PD,R,CG,S,RS 2>/dev/null | wc -l)
  NOW=$(date +%s)
  if [[ "$ACTIVE" -eq 0 ]]; then
    echo "no active tasks for $JOB after $(( NOW - START ))s"
    break
  fi
  if (( NOW - START > MAX )); then
    echo "TIMEOUT after $(( NOW - START ))s with $ACTIVE tasks still active"
    break
  fi
  sleep "$POLL"
done
echo "=== sacct state tally for $JOB ==="
sacct -j "$JOB" --format=JobID,State -n -X 2>/dev/null | awk '{print $2}' | sort | uniq -c
echo "=== non-COMPLETED tasks ==="
sacct -j "$JOB" --format=JobID,State,Elapsed,ExitCode,NodeList -n -X 2>/dev/null \
  | grep -v COMPLETED || echo "(none)"
