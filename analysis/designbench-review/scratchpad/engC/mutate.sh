#!/bin/bash
# Mutation test: break the backend on purpose, one defect at a time, and confirm
# the suite goes red on the expected check. A check that cannot fail is not
# evidence, so every guard in the endpoint has a mutation here.
#
# Usage: ./mutate.sh          (run all)
#        ./mutate.sh f4       (run one, by name)
set -u
D=$(cd "$(dirname "$0")" && pwd)
SRC="$D/../../designbench-prototype/apps-script-endpoint.gs"
cd "$D" || exit 1
ONLY="${1:-}"
PASS=0; MISS=0; INERT=0; STALE=0

mutate() {  # name, expected-failing-check-substring, python-patch-on-stdin
  local name="$1" want="$2" f="$D/mut_$1.js"
  if [ -n "$ONLY" ] && [ "$ONLY" != "$name" ]; then cat > /dev/null; return 0; fi
  python3 - "$SRC" "$f" > "$D/.mut.log" 2>&1 <<PYEOF
import io, sys
src = io.open(sys.argv[1], encoding='utf-8').read()

def need(pat, n=1):
    """Assert a patch target exists, and say so usefully when it does not."""
    c = src.count(pat)
    if c != n:
        sys.stderr.write('STALE_TARGET found %d occurrence(s), expected %d, of: %r\n'
                         % (c, n, pat[:110]))
        sys.exit(3)
$(cat)
io.open(sys.argv[2], 'w', encoding='utf-8').write(src)
PYEOF
  rc=$?
  if [ $rc -eq 3 ]; then
    echo "  STALE $name: the patch target no longer exists in the file"
    grep -h "STALE_TARGET" "$D/.mut.log" 2>/dev/null | sed 's/^/         /'
    echo "         This mutation cannot be applied, so the guard it covers is UNTESTED."
    echo "         Re-point it at the current text."
    STALE=$((STALE+1)); rm -f "$f" 2>/dev/null || true; return
  fi
  if [ $rc -ne 0 ]; then
    echo "  ERR  $name: patch failed"
    sed 's/^/       /' "$D/.mut.log"
    MISS=$((MISS+1)); rm -f "$f" 2>/dev/null || true; return
  fi
  # A mutant may be caught by the static scan rather than the behaviour suite.
  if ! node check_globals.js "$f" >/dev/null 2>&1; then
    echo "  OK   $name -> caught by check_globals.js (undeclared identifier)"
    PASS=$((PASS+1)); rm -f "$f"; return
  fi
  local out rc
  out=$(node harness.js "$f" 2>&1); rc=$?
  if [ $rc -eq 0 ]; then
    echo "  INERT $name: suite PASSED against broken code -- the guard is untested"
    INERT=$((INERT+1))
  elif echo "$out" | grep -q "FAIL.*$want"; then
    echo "  OK   $name -> $(echo "$out" | grep -m1 "FAIL.*$want" | sed 's/^ *//' | cut -c1-84)"
    PASS=$((PASS+1))
  else
    echo "  ??   $name: went red, but not on '$want'"
    echo "$out" | grep -m3 FAIL | sed 's/^/       /'
    MISS=$((MISS+1))
  fi
  rm -f "$f"
}

echo "=== original findings (storage model) ==="

mutate noheader 'header_mismatch refused' <<'PY'
src = src.replace("""    var hdr = _checkHeader(log, LOG_COLS);
    if (!hdr.ok) {""", """    var hdr = { ok: True_, detail: '' };
    if (False_) {""").replace('True_', 'true').replace('False_', 'false')
PY

mutate trustclient 'forged slot ignored' <<'PY'
src = src.replace("""        if (c === 'build')         return build;
        if (c === 'slot')          return slot;
""", "")
PY

mutate firstwins 'NEWEST score only' <<'PY'
src = src.replace("""    if (!(k in best)) { order.push(k); best[k] = cand; }
    else if (_isNewer(cand, best[k])) { best[k] = cand; }""",
"""    if (!(k in best)) { order.push(k); best[k] = cand; }""")
PY

mutate forwardpurge 'other reviewers untouched' <<'PY'
src = src.replace("""    var firstRow = log.getLastRow() + 1;""",
"""    _purgeForward(log, build, slot);
    var firstRow = log.getLastRow() + 1;""")
src = src.replace("""function _logSheet() {""",
"""function _purgeForward(sh, build, slot) {
  var last = sh.getLastRow();
  if (last < 2) return;
  var vals = sh.getRange(2, 1, last - 1, LOG_COLS.length).getValues();
  var bi = LOG_COLS.indexOf('build'), si = LOG_COLS.indexOf('slot');
  for (var i = 0; i < vals.length; i++) {
    if (String(vals[i][bi]) === String(build) && String(vals[i][si]) === String(slot)) {
      sh.deleteRow(i + 2);
    }
  }
}

function _logSheet() {""")
PY

echo "=== review findings F3-F8 ==="

# F4: resolve last-wins by position only, ignoring seq.
mutate f4_positional 'newest N STILL wins' <<'PY'
src = src.replace("""  if (a.csa && b.csa && a.csa !== b.csa) return a.csa > b.csa;
  if (a.seq !== b.seq) return a.seq > b.seq;
  return a.pos > b.pos;""", """  return a.pos > b.pos;""")
PY

# F5: clear the body before writing survivors (the non-atomic window).
mutate f5_clearfirst 'latest is NOT empty' <<'PY'
old = """  // 1. Header. Idempotent, and self-healing if someone edited it.
  lat.getRange(1, 1, 1, nCols).setValues([LOG_COLS]);"""
new = """  if (oldLast > 1) {
    lat.getRange(2, 1, oldLast - 1, Math.max(lat.getLastColumn(), nCols))
       .clearContents();
  }
  lat.getRange(1, 1, 1, nCols).setValues([LOG_COLS]);"""
need(old)
src = src.replace(old, new)
PY

# F6: do not re-seed seq from the log after a properties reset.
mutate f6_seqreset 'seq strictly increases' <<'PY'
old = """  if (raw === null || raw === '' || isNaN(n)) {
    n = _maxSeqInLog(log);
  }"""
need(old)
src = src.replace(old, """  if (raw === null || raw === '' || isNaN(n)) {
    n = 0;
  }""")
PY

# F7: read the whole log on the health check, with no guard.
mutate f7_census 'census skipped' <<'PY'
old = """      if (info.log_rows > MAX_LOG_ROWS_FOR_CENSUS) {
        info.submissions_by_slot = null;
        info.census_skipped = 'log has ' + info.log_rows + ' rows, over the ' +
                              MAX_LOG_ROWS_FOR_CENSUS + ' row census budget';
      } else {
        info.submissions_by_slot = _submissionCensus(log);
      }"""
need(old)
src = src.replace(old, """      info.submissions_by_slot = _submissionCensus(log);""")
PY

# F8: ignore client_saved_at, so a stale tab's resend wins on arrival order.
mutate f8_staletab 'stale resend does NOT win' <<'PY'
old = """  if (a.csa && b.csa && a.csa !== b.csa) return a.csa > b.csa;
"""
need(old)
src = src.replace(old, "")
PY

# F3: size the rebuild budget so one full study pass does not fit.
mutate f3_budget 'one full pass fits' <<'PY'
old = "var MAX_REBUILD_CELLS = 1500000;"
need(old)
src = src.replace(old, "var MAX_REBUILD_CELLS = 960000;")
PY

# Staleness must outlive the response.
mutate stale_marker 'doGet now reports stale' <<'PY'
src = src.replace("""        _markStale('rebuild threw: ' + String(lerr));
""", "")
PY

echo "=== review round 2 (D4) + gate regressions ==="

# D4: accept any score verbatim, with no vocabulary check.
mutate d4_novalidate 'bad_score' <<'MUT'
old = """    var bad = _badScores(rows);
    if (bad.length) {"""
need(old)
src = src.replace(old, """    var bad = [];
    if (false) {""")
MUT

# D4: store the score untrimmed, so an analyst filter silently misses it.
mutate d4_notrim 'stored trimmed' <<'MUT'
old = "        if (c === 'score')            return _normScore(r[c]);\n"
need(old)
src = src.replace(old, "")
MUT

# The 463b9dc class: an identifier used but declared nowhere. node --check passes
# on this, so the warnings backstop and check_globals.js have to be what catch it.
mutate undeclared_ident 'happy path emits NO warnings' <<'MUT'
old = "var KEY_SEP = String.fromCharCode(0);"
need(old)
src = src.replace(old, "// declaration removed, reproducing commit 463b9dc")
MUT

rm -f "$D/.mut.log"
echo
echo "caught $PASS · missed $MISS · inert $INERT · stale $STALE"
[ $MISS -eq 0 ] && [ $INERT -eq 0 ] && [ $STALE -eq 0 ]
