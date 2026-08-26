#!/bin/bash
# Mutation test: break the backend on purpose, confirm the harness goes red.
# A check that cannot fail is not evidence.
set -u
D=$(cd "$(dirname "$0")" && pwd)
SRC="$D/../../designbench-prototype/apps-script-endpoint.gs"
cd "$D" || exit 1

run() {  # name, expected-to-fail check substring
  local name="$1" want="$2" f="$D/mut_$1.js"
  local out rc
  out=$(node harness.js "$f" 2>&1); rc=$?
  if [ $rc -eq 0 ]; then
    echo "  !! $name: harness PASSED against broken code — the check is inert"
    return 1
  fi
  if echo "$out" | grep -q "FAIL.*$want"; then
    echo "  OK $name -> caught by: $(echo "$out" | grep -m1 "FAIL.*$want" | sed 's/^ *//' | cut -c1-88)"
  else
    echo "  ?? $name: failed, but not on the expected check ($want)"
    echo "$out" | grep -m3 FAIL | sed 's/^/       /'
  fi
  return 0
}

echo "=== Mutation 1: drop the header check ==="
python3 - "$SRC" "$D/mut_noheader.js" <<'PY'
import io,sys
s=io.open(sys.argv[1],encoding='utf-8').read()
s=s.replace("""    var hdr = _checkHeader(log, LOG_COLS);
    if (!hdr.ok) {""","""    var hdr = { ok: true, detail: '' };
    if (false) {""")
io.open(sys.argv[2],'w',encoding='utf-8').write(s)
PY
run noheader 'header_mismatch refused'

echo "=== Mutation 2: trust the client's build/slot on each row ==="
python3 - "$SRC" "$D/mut_trustclient.js" <<'PY'
import io,sys
s=io.open(sys.argv[1],encoding='utf-8').read()
s=s.replace("""        if (c === 'build')         return build;
        if (c === 'slot')          return slot;""","")
io.open(sys.argv[2],'w',encoding='utf-8').write(s)
PY
run trustclient 'forged slot ignored'

echo "=== Mutation 3: de-dupe keeps the FIRST occurrence, not the last ==="
python3 - "$SRC" "$D/mut_firstwins.js" <<'PY'
import io,sys
s=io.open(sys.argv[1],encoding='utf-8').read()
s=s.replace("""    if (!(k in byKey)) order.push(k);
    byKey[k] = row.slice(0, nSpec);""","""    if (!(k in byKey)) { order.push(k); byKey[k] = row.slice(0, nSpec); }""")
io.open(sys.argv[2],'w',encoding='utf-8').write(s)
PY
run firstwins 'NEWEST score only'

echo "=== Mutation 4: reinstate the forward cached-snapshot purge, drop append-only ==="
python3 - "$SRC" "$D/mut_forwardpurge.js" <<'PY'
import io,sys
s=io.open(sys.argv[1],encoding='utf-8').read()
# Insert the classic broken purge and call it before the append.
s=s.replace("""    var firstRow = log.getLastRow() + 1;""",
"""    _purgeForward(log, build, slot);
    var firstRow = log.getLastRow() + 1;""")
s=s.replace("""function _logSheet() {""",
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
io.open(sys.argv[2],'w',encoding='utf-8').write(s)
PY
run forwardpurge 'other reviewers untouched'

echo
echo "Cleaning up mutants."
rm -f "$D"/mut_*.js
