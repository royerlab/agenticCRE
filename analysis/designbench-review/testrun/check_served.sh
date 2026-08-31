#!/usr/bin/env bash
# Is the page a reviewer would open the same page we just built?
#
# Three copies of the instrument exist and nothing keeps them in sync: the build
# output, the bundle in dist/, and whatever a server is serving. A measurement
# taken against the wrong one is still a correct measurement -- of the wrong file.
# That has happened to this team more than once, so the check names the artifact.
#
#   ./check_served.sh [url]     default http://localhost:8903/designbench-review-v2.html
# exit 0 in sync | 1 drifted | 2 usage (nothing was compared)
set -u
cd "$(dirname "$0")/.."
SRC=designbench-review-v2.html
DIST=testrun/dist/designbench-review-v2.html
URL="${1:-http://localhost:8903/designbench-review-v2.html}"

[ -f "$SRC" ] || { echo "USAGE ERROR: no $SRC — run make_review_v2.py first." >&2; exit 2; }
s=$(md5sum "$SRC" | cut -d' ' -f1)
echo "  source  $s  $SRC"

rc=0
if [ -f "$DIST" ]; then
  d=$(md5sum "$DIST" | cut -d' ' -f1)
  echo "  bundle  $d  $DIST"
  [ "$d" = "$s" ] || { echo "  DRIFTED: the bundle is not this build. Run ./testrun/build_bundle.sh" >&2; rc=1; }
else
  echo "  bundle  (absent — run ./testrun/build_bundle.sh before sending anything out)"
fi

v=$(curl -fs --max-time 20 "$URL" 2>/dev/null | md5sum | cut -d' ' -f1)
if [ -z "$v" ] || [ "$v" = "d41d8cd98f00b204e9800998ecf8427e" ]; then
  echo "  served  (not reachable at $URL — NOTHING WAS COMPARED)" >&2
  # Exit 2, not 0. A server we cannot reach is an unanswered question, and an
  # unanswered question must not read as a green check -- that is the exact
  # failure this file was written to stop.
  [ $rc -eq 0 ] && rc=2
else
  echo "  served  $v  $URL"
  [ "$v" = "$s" ] || { echo "  DRIFTED: the served page is not this build. Whoever is testing sees an older instrument." >&2; rc=1; }
fi
[ $rc -eq 0 ] && echo "  in sync."
exit $rc
