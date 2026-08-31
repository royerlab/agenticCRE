#!/usr/bin/env bash
# Serve the review page and print one link per reviewer slot.
set -u
PORT="${1:-8903}"
cd "$(dirname "$0")/.."
HOST="$(hostname -f 2>/dev/null || hostname)"
python3 -m http.server "$PORT" >/dev/null 2>&1 &
echo "Serving on port $PORT (pid $!). Links, one per reviewer:"
for r in R1 R2 R3 R4 R5 R6 R7; do
  echo "  $r  http://$HOST:$PORT/designbench-review-v2.html?rv=$r"
done
echo
echo "?rv= locks the slot and hides the reviewer picker, so nobody grades as someone else."
