#!/usr/bin/env bash
# Read every returned scorecard in inbox/ and print the report.
# Usage: ./collect.sh            (all files in inbox/)
#        ./collect.sh testrun/inbox/a.csv testrun/inbox/b.csv
# Paths are relative to analysis/designbench-review, not to inbox/.
set -u
cd "$(dirname "$0")/.."
files=("$@")
if [ ${#files[@]} -eq 0 ]; then
  shopt -s nullglob; files=(testrun/inbox/*.csv)
fi
if [ ${#files[@]} -eq 0 ]; then
  echo "No scorecards in testrun/inbox/. Drop the reviewers' .csv files there." >&2
  exit 2                      # usage, not failure: nothing was evaluated
fi
echo "Reading ${#files[@]} scorecard(s):"; printf '  %s\n' "${files[@]}"; echo
exec python3 score_report.py "${files[@]}"
