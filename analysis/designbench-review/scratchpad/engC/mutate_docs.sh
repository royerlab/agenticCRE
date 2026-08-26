#!/bin/bash
# Mutation test for check_doc_sync.js. Break the doc, or break the code so the
# doc no longer matches it, and confirm the check goes red each time.
set -u
D=$(cd "$(dirname "$0")" && pwd)
GS="$D/../../designbench-prototype/apps-script-endpoint.gs"
MD="$D/../../designbench-prototype/HOSTING-SETUP.md"
cd "$D" || exit 1
PASS=0; MISS=0; INERT=0

# Baseline must be clean, or nothing below means anything.
if ! node check_doc_sync.js "$GS" "$MD" >/dev/null 2>&1; then
  echo "  ERR  baseline is already failing; fix that first"; exit 2
fi
echo "  baseline: clean"

run() {  # name, which-file(gs|md), expected-failing-substring, python on stdin
  local name="$1" which="$2" want="$3"
  local mgs="$D/.d_$name.gs" mmd="$D/.d_$name.md"
  cp "$GS" "$mgs"; cp "$MD" "$mmd"
  local target
  if [ "$which" = gs ]; then target="$mgs"; else target="$mmd"; fi
  python3 - "$target" > "$D/.d.log" 2>&1 <<PYEOF
import io, sys
p = sys.argv[1]
src = io.open(p, encoding='utf-8').read()
$(cat)
io.open(p, 'w', encoding='utf-8').write(src)
PYEOF
  if [ $? -ne 0 ]; then
    echo "  ERR  $name: patch failed"; sed 's/^/       /' "$D/.d.log"
    MISS=$((MISS+1)); rm -f "$mgs" "$mmd"; return
  fi
  local out
  out=$(node check_doc_sync.js "$mgs" "$mmd" 2>&1)
  if [ $? -eq 0 ]; then
    echo "  INERT $name: check PASSED against drifted files"
    INERT=$((INERT+1))
  elif echo "$out" | grep -q "FAIL.*$want"; then
    echo "  OK   $name -> $(echo "$out" | grep -m1 "FAIL.*$want" | sed 's/^ *//' | cut -c1-80)"
    PASS=$((PASS+1))
  else
    echo "  ??   $name: went red, but not on '$want'"
    echo "$out" | grep -m3 FAIL | sed 's/^/       /'
    MISS=$((MISS+1))
  fi
  rm -f "$mgs" "$mmd"
}

# A troubleshooting row is deleted from the doc.
run drop_error_row md 'error code bad_score' <<'MUT'
src = src.replace('bad_score', 'REMOVED_TOKEN')
MUT

# The code gains a score value nobody documented.
run undocumented_score gs 'score value MAYBE' <<'MUT'
old = "var SCORE_VOCAB = ['', 'Y', 'N', 'NA', 'NA-item', 'NA-agent', 'ABSTAIN'];"
assert src.count(old) == 1
src = src.replace(old, "var SCORE_VOCAB = ['', 'Y', 'N', 'NA', 'NA-item', 'NA-agent', 'ABSTAIN', 'MAYBE'];")
MUT

# The doc loses the scores-tab row-count expectation (the original D2).
run drop_log_rowcount md 'scores expectation' <<'MUT'
src = src.replace('60,606', 'some number')
MUT

# A column is renamed in code but not in the doc.
run renamed_column gs 'audit column client_saved_at2' <<'MUT'
src = src.replace("'client_saved_at'", "'client_saved_at2'")
MUT

# The rebuild ceiling is shrunk below the study's floor case (the original F3).
run shrunk_ceiling gs 'clears the 60,606 floor case' <<'MUT'
old = "var MAX_REBUILD_CELLS = 1500000;"
assert src.count(old) == 1
src = src.replace(old, "var MAX_REBUILD_CELLS = 500000;")
MUT

# The doc stops pointing at the Executions log (the D3 affordance).
run drop_executions md 'Executions log' <<'MUT'
src = src.replace('Executions', 'that other place')
MUT

rm -f "$D/.d.log"
echo
echo "caught $PASS · missed $MISS · inert $INERT"
[ $MISS -eq 0 ] && [ $INERT -eq 0 ]
