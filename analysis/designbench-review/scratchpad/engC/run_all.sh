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

# node --check passes on an identifier that is used but declared nowhere,
# because that is valid syntax failing at runtime. Commit 463b9dc shipped exactly
# that (KEY_SEP), and _rebuildLatest threw on every submission behind ok:true.
step "undeclared identifiers (node --check CANNOT catch these)"
node check_globals.js "$GS" || { echo "FAIL"; FAIL=1; }

step "duplicate function definitions (Python-style silent-override check)"
dups=$(grep -n '^function ' "$GS" | awk '{print $2}' | sed 's/(.*//' | sort | uniq -d)
if [ -n "$dups" ]; then echo "FAIL duplicates: $dups"; FAIL=1; else
  echo "PASS ($(grep -c '^function ' "$GS") functions, none duplicated)"; fi

hr "1. Behaviour suite against the real endpoint (MEASURED)"
node harness.js || FAIL=1

hr "2. Runbook vs code (the OPERATOR-RUNBOOK-DELTA class) (MEASURED)"
node check_doc_sync.js || FAIL=1

hr "2b. Reviewer-facing factual claims (MEASURED)"
echo "Stage vocabulary, head/label totals, run set, rubric, legend, derived counts."
echo "Stage constants were verified against the checkpoint h5ad by"
echo "audit_stage_vocab.py; that script is NOT run here (20 GB, gReLu env)."
python3 check_reviewer_claims.py || FAIL=1

hr "2c. Per-run header figures recomputed from raw artifacts (MEASURED)"
echo "tool_calls, sub_agents, recorded_decisions for all 36 runs, plus which"
echo "duration definition each printed wall matches (union vs span vs SUM)."
python3 audit_run_headers.py > "$D/.headers.log" 2>&1
hrc=$?
grep -E 'mismatches:|naive SUM|sums are not being printed|differ by more than 2x|exceeds the timeline' "$D/.headers.log"
[ $hrc -eq 0 ] || FAIL=1
rm -f "$D/.headers.log"

hr "3. Mutation testing: every guard must go red when broken (MEASURED)"
echo "--- endpoint behaviour ---"
./mutate.sh || FAIL=1
echo
echo "--- doc/code sync ---"
./mutate_docs.sh || FAIL=1
echo
echo "--- reviewer-facing claims ---"
./mutate_reviewer.sh || FAIL=1

hr "4. Gate regression: the 463b9dc failure must stay caught (MEASURED)"
echo "Commit 463b9dc shipped with KEY_SEP undeclared. It passed node --check."
if git -C "$D" cat-file -e 463b9dc 2>/dev/null; then
  git -C "$D" show 463b9dc:analysis/designbench-review/designbench-prototype/apps-script-endpoint.gs \
    > "$D/.broken463.js" 2>/dev/null
  if [ -s "$D/.broken463.js" ]; then
    node --check "$D/.broken463.js" && echo "  node --check : PASS  <- why it shipped"
    if node check_globals.js "$D/.broken463.js" >/dev/null 2>&1; then
      echo "  check_globals: PASS  <- REGRESSION, it should fail"; FAIL=1
    else
      echo "  check_globals: FAIL  <- correct, the gate still catches it"
    fi
    rm -f "$D/.broken463.js"
  else
    echo "  SKIP: could not extract the file from 463b9dc"
  fi
else
  echo "  SKIP: commit 463b9dc not present in this checkout"
fi

hr "5. The disputed _purge finding (MEASURED)"
echo "Runs the ORIGINAL reference _purge, transcribed verbatim, against a"
echo "3,276-row sheet. NOTE: designbench-prototype/ is untracked in git and the"
echo "original file was overwritten in place, so this transcription is the only"
echo "surviving copy of that loop and cannot be diffed against a committed"
echo "baseline. Treat it as such."
node orig_purge_test.js || FAIL=1

hr "6. Purge readings and API-call counts (MEASURED)"
python3 sim_purge.py || FAIL=1

hr "7. Fragmentation and lock contention (fragmentation MEASURED, lock MODELLED)"
python3 sim_lock.py || FAIL=1

rm -f "$D/endpoint_check.js"
hr "SUMMARY"
if [ $FAIL -eq 0 ]; then echo "ALL SECTIONS PASSED"; else echo "FAILURES ABOVE"; fi
exit $FAIL
