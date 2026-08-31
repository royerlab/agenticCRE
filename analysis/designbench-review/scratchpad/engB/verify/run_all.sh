#!/usr/bin/env bash
# run_all.sh <page.html> [extra args passed to nothing]
#
# Runs the three checks in order against one built page and prints a PASS/FAIL
# summary. Exits non-zero if any check failed.
#
#   1. check_static.py     no browser, ~3 s
#   2. check_sticky.py      no browser, ~1 s   the pinned rail and its clip warning
#   3. check_one_writer.py  no browser, ~1 s   one mark per (run, item, slot)
#   4. check_flag_rows.py   no browser, ~2 s   needs score_report.py beside the page
#   5. check_pure.js        node, ~5 s         needs runs.json beside the page
#   6. check_rail.py        4 Chrome runs, ~2 min
#   7. check_deeplink.py    3 Chrome runs, ~1 min
#   8. check_scoring.py     11 Chrome runs over localhost, ~6 min
#
# 1-5 are the static gate and run anywhere. 6-8 need a browser and are the only
# checks that can answer a geometry question; on a loaded login node they time
# out, and a timeout is NOT a pass.
#
# check_static.py reporting "panes: 0" is CORRECT on this page: the renderer builds
# the panes in the browser, so nothing in the served markup is a pane. Every count
# of runs, rows and columns comes from check_scoring.py.
#
# NOT `set -e`: every check must run even after one fails, so one report covers
# the whole page. NOT `set -o pipefail` with a piped `head`/`grep -q` anywhere
# either - that pattern SIGPIPEs silently on this repo's filesystem.
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ "$#" -lt 1 ]; then
  echo "usage: run_all.sh <page.html>" >&2
  exit 2
fi
PAGE="$1"
if [ ! -f "$PAGE" ]; then
  echo "no such file: $PAGE" >&2
  exit 2
fi

PY=python3
NAMES=()
CODES=()

run_check () {
  local label="$1"; shift
  echo ""
  echo "################################################################################"
  echo "# $label"
  echo "################################################################################"
  "$@"
  local rc=$?
  NAMES+=("$label")
  CODES+=("$rc")
  return 0
}

echo "run_all.sh"
echo "page : $PAGE"
echo "size : $(wc -c < "$PAGE") bytes"
echo "md5  : $(md5sum "$PAGE" | cut -d' ' -f1)"
echo "when : $(date -u '+%Y-%m-%dT%H:%M:%SZ')"

DIR="$(cd "$(dirname "$PAGE")" && pwd)"

run_check "check_static.py"     "$PY" "$HERE/check_static.py"     "$PAGE"
run_check "check_sticky.py"     "$PY" "$HERE/check_sticky.py"     "$PAGE"
run_check "check_vocab.py"      "$PY" "$HERE/check_vocab.py"      "$PAGE"
run_check "check_one_writer.py" "$PY" "$HERE/check_one_writer.py" "$PAGE"
run_check "check_flag_rows.py"  "$PY" "$HERE/check_flag_rows.py"  "$PAGE" "$DIR/score_report.py"
run_check "check_pure.js"       node  "$HERE/check_pure.js"       "$PAGE" "$DIR/runs.json"
run_check "check_terms.js"      node  "$HERE/check_terms.js"      "$PAGE" "$DIR/runs.json"
run_check "check_rail.py"     "$PY" "$HERE/check_rail.py"     "$PAGE"
run_check "check_deeplink.py" "$PY" "$HERE/check_deeplink.py" "$PAGE"
run_check "check_scoring.py"  "$PY" "$HERE/check_scoring.py"  "$PAGE"

echo ""
echo "################################################################################"
echo "# SUMMARY"
echo "################################################################################"
FAILED=0
i=0
while [ "$i" -lt "${#NAMES[@]}" ]; do
  rc="${CODES[$i]}"
  if [ "$rc" -eq 0 ]; then
    printf '  %-22s PASS\n' "${NAMES[$i]}"
  else
    if [ "$rc" -eq 2 ]; then
      printf '  %-22s DID NOT RUN (exit 2 = usage; not a failure, but not a pass)\n' "${NAMES[$i]}"
    else
      printf '  %-22s FAIL (exit %s)\n' "${NAMES[$i]}" "$rc"
    fi
    FAILED=$((FAILED + 1))
  fi
  i=$((i + 1))
done
echo ""
if [ "$FAILED" -eq 0 ]; then
  echo "RESULT: PASS - ${#NAMES[@]}/${#NAMES[@]} checks green"
  exit 0
fi
echo "RESULT: FAIL - $FAILED of ${#NAMES[@]} checks failed"
exit 1
