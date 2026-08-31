"""Add mutations for D4 and for the 463b9dc undeclared-identifier class."""
import io
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else 'mutate.sh'
src = io.open(PATH, encoding='utf-8').read()

if 'd4_novalidate' in src:
    print('already patched; nothing to do')
    raise SystemExit(0)

ANCHOR = 'rm -f "$D/.mut.log"'
assert src.count(ANCHOR) == 1, src.count(ANCHOR)

# Inner heredocs use the sentinel MUT so they cannot collide with an outer PY.
NEW = '''echo "=== review round 2 (D4) + gate regressions ==="

# D4: accept any score verbatim, with no vocabulary check.
mutate d4_novalidate 'bad_score' <<'MUT'
old = """    var bad = _badScores(rows);
    if (bad.length) {"""
assert src.count(old) == 1
src = src.replace(old, """    var bad = [];
    if (false) {""")
MUT

# D4: store the score untrimmed, so an analyst filter silently misses it.
mutate d4_notrim 'stored trimmed' <<'MUT'
old = "        if (c === 'score')            return _normScore(r[c]);\\n"
assert src.count(old) == 1
src = src.replace(old, "")
MUT

# The 463b9dc class: an identifier used but declared nowhere. node --check passes
# on this, so the warnings backstop and check_globals.js have to be what catch it.
mutate undeclared_ident 'happy path emits NO warnings' <<'MUT'
old = "var KEY_SEP = String.fromCharCode(0);"
assert src.count(old) == 1
src = src.replace(old, "// declaration removed, reproducing commit 463b9dc")
MUT

rm -f "$D/.mut.log"'''

src = src.replace(ANCHOR, NEW)

# The mutate() helper must also run the static scan, so a mutant that only
# check_globals.js can see is still reported rather than silently passing.
old_check = '''  if ! node --check "$f" 2>/dev/null; then
    echo "  ERR  $name: mutant is not valid JS"; MISS=$((MISS+1)); rm -f "$f"; return
  fi'''
new_check = '''  if ! node --check "$f" 2>/dev/null; then
    echo "  ERR  $name: mutant is not valid JS"; MISS=$((MISS+1)); rm -f "$f"; return
  fi
  # A mutant may be caught by the static scan rather than the behaviour suite.
  if ! node check_globals.js "$f" >/dev/null 2>&1; then
    echo "  OK   $name -> caught by check_globals.js (undeclared identifier)"
    PASS=$((PASS+1)); rm -f "$f"; return
  fi'''
assert src.count(old_check) == 1
src = src.replace(old_check, new_check)

io.open(PATH, 'w', encoding='utf-8').write(src)
print('added 3 mutations and the static-scan branch')
