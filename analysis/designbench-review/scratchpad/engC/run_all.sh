#!/bin/bash
# Full evidence run for the CRE-DesignBench score endpoint (workstream C).
#
#   ./run_all.sh
#
# Needs only `node` (v22 tested) and `python3` (3.6 tested). No network.
# Exits non-zero if anything fails, so it is usable as a gate.
#
# WHAT IS AND IS NOT MEASURED HERE
#
#   MEASURED  — everything below executes the real apps-script-endpoint.gs under
#               a stubbed Apps Script runtime (harness.js), or executes the purge
#               loops directly. Row-level outcomes and API-call counts are
#               properties of the shipped file.
#   MODELLED  — sim_lock.py's contention probabilities are a Monte Carlo model,
#               not observations. Per-call latency, real quota behaviour and the
#               6-minute execution limit are NOT measured anywhere: there is no
#               network to Google from this host, so no Apps Script ever ran.
set -u
D=$(cd "$(dirname "$0")" && pwd)
cd "$D" || exit 1
GS="$D/../../designbench-prototype/apps-script-endpoint.gs"
FAIL=0

hr() { printf '\n%s\n%s\n%s\n' "======================================================================" "$1" "======================================================================"; }
step() { printf '\n--- %s ---\n' "$1"; }

hr "0. Environment and file integrity"
printf 'node    : %s\n' "$(node -v 2>/dev/null || echo MISSING)"
printf 'python3 : %s\n' "$(python3 -V 2>&1 || echo MISSING)"
printf 'endpoint: %s\n' "$GS"
if [ ! -f "$GS" ]; then echo "MISSING ENDPOINT"; exit 2; fi

# A raw NUL byte silently makes the file binary: `file` reports "data", grep goes
# quiet and reports zero matches on a working file, and the paste into the Apps
# Script editor is not trustworthy. node --check does NOT catch it. This bit me
# once, so it is checked first.
step "NUL / control-byte scan (node --check does not catch these)"
python3 - "$GS" <<'PY'
import io, sys
b = io.open(sys.argv[1], 'rb').read()
nul = b.count(b'\x00')
ctl = [(i, x) for i, x in enumerate(b) if x < 9 or (13 < x < 32)]
b.decode('utf-8')
print('bytes           : %d' % len(b))
print('valid UTF-8     : yes')
print('NUL bytes       : %d' % nul)
print('control bytes   : %d' % len(ctl))
raise SystemExit(1 if (nul or ctl) else 0)
PY
[ $? -ne 0 ] && { echo "FAIL: non-text bytes in the endpoint"; FAIL=1; } || echo "PASS"

step "node --check (copied to .js; node rejects the .gs extension)"
cp "$GS" "$D/endpoint_check.js"
node --check "$D/endpoint_check.js" && echo "PASS" || { echo FAIL; FAIL=1; }

step "duplicate function definitions (Python-style silent-override check)"
dups=$(grep -n '^function ' "$GS" | awk '{print $2}' | sed 's/(.*//' | sort | uniq -d)
if [ -n "$dups" ]; then echo "FAIL duplicates: $dups"; FAIL=1; else
  echo "PASS ($(grep -c '^function ' "$GS") functions, none duplicated)"; fi

hr "1. Behaviour suite against the real endpoint (MEASURED)"
node harness.js || FAIL=1

hr "2. Mutation testing: every guard must go red when broken (MEASURED)"
./mutate.sh || FAIL=1

hr "3. The disputed _purge finding (MEASURED)"
echo "Runs the ORIGINAL reference _purge, transcribed verbatim, against a"
echo "3,276-row sheet. NOTE: designbench-prototype/ is untracked in git and the"
echo "original file was overwritten in place, so this transcription is the only"
echo "surviving copy of that loop and cannot be diffed against a committed"
echo "baseline. Treat it as such."
node orig_purge_test.js || FAIL=1

hr "4. Purge readings and API-call counts (MEASURED)"
python3 sim_purge.py || FAIL=1

hr "5. Fragmentation and lock contention (fragmentation MEASURED, lock MODELLED)"
python3 sim_lock.py || FAIL=1

rm -f "$D/endpoint_check.js"
hr "SUMMARY"
if [ $FAIL -eq 0 ]; then echo "ALL SECTIONS PASSED"; else echo "FAILURES ABOVE"; fi
exit $FAIL
