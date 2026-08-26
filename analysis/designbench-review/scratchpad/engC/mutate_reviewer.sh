#!/bin/bash
# Mutation test for check_reviewer_claims.py. Break a reviewer-facing fact, and
# confirm the check goes red on the expected line. A check that cannot fail is
# not evidence.
#
# Also tests the FINDING direction: fixing the footnote bug must flip the open
# finding to FIXED rather than pass silently.
set -u
D=$(cd "$(dirname "$0")" && pwd)
R="$D/../.."
cd "$D" || exit 1
PASS=0; MISS=0; INERT=0; STALE=0

if ! python3 check_reviewer_claims.py >/dev/null 2>&1; then
  echo "  ERR  baseline is already failing; fix that first"; exit 2
fi
echo "  baseline: clean"

run() {  # name, which(gen|guide|data), expected-substring, python-on-stdin
  local name="$1" which="$2" want="$3"
  local g="$D/.r_$name.py" gd="$D/.r_$name.md" dt="$D/.r_$name.json"
  cp "$R/make_review_v2.py" "$g"; cp "$R/REVIEWER-GUIDE.md" "$gd"
  cp "$R/runs.json" "$dt"
  local target
  case "$which" in
    gen)   target="$g" ;;
    guide) target="$gd" ;;
    data)  target="$dt" ;;
  esac
  python3 - "$target" > "$D/.r.log" 2>&1 <<PYEOF
import io, json, sys
p = sys.argv[1]
src = io.open(p, encoding='utf-8').read()

def need(pat, n=1):
    """Assert a patch target exists, and say so usefully when it does not."""
    c = src.count(pat)
    if c != n:
        sys.stderr.write('STALE_TARGET found %d occurrence(s), expected %d, of: %r\n'
                         % (c, n, pat[:110]))
        sys.exit(3)
$(cat)
io.open(p, 'w', encoding='utf-8').write(src)
PYEOF
  rc=$?
  if [ $rc -eq 3 ]; then
    echo "  STALE $name: the patch target no longer exists in the file"
    grep -h "STALE_TARGET" "$D/.r.log" 2>/dev/null | sed 's/^/         /'
    echo "         This mutation cannot be applied, so the guard it covers is UNTESTED."
    echo "         Re-point it at the current text."
    STALE=$((STALE+1)); rm -f "$g" "$gd" "$dt" 2>/dev/null || true; return
  fi
  if [ $rc -ne 0 ]; then
    echo "  ERR  $name: patch failed"
    sed 's/^/       /' "$D/.r.log"
    MISS=$((MISS+1)); rm -f "$g" "$gd" "$dt" 2>/dev/null || true; return
  fi
  local out
  out=$(AUDIT_GEN="$g" AUDIT_GUIDE="$gd" AUDIT_DATA="$dt" \
        python3 check_reviewer_claims.py 2>&1)
  local rc=$?
  if echo "$out" | grep -q "$want"; then
    echo "  OK   $name -> $(echo "$out" | grep -m1 "$want" | sed 's/^ *//' | cut -c1-78)"
    PASS=$((PASS+1))
  elif [ $rc -eq 0 ]; then
    echo "  INERT $name: check PASSED against a broken fact"
    INERT=$((INERT+1))
  else
    echo "  ??   $name: went red, but not on '$want'"
    echo "$out" | grep -m3 FAIL | sed 's/^/       /'
    MISS=$((MISS+1))
  fi
  rm -f "$g" "$gd" "$dt"
}

echo "=== stage vocabulary ==="

run add_18hpf gen 'FAIL  generator REAL_TP' <<'MUT'
old = '"2dpf", "3dpf", "5dpf", "10dpf"}'
need(old)
src = src.replace(old, '"2dpf", "3dpf", "5dpf", "10dpf", "18hpf"}')
MUT

run drop_a_stage gen 'FAIL  generator REAL_TP has 10 entries' <<'MUT'
old = '"2dpf", "3dpf", "5dpf", "10dpf"}'
need(old)
src = src.replace(old, '"2dpf", "3dpf", "5dpf"}')
MUT

run vocab_not_ten gen 'FAIL  TP_VOCAB says "ten"' <<'MUT'
old = 'TP_VOCAB = "the ten Zebrahub Decima stage heads"'
need(old)
src = src.replace(old, 'TP_VOCAB = "the Zebrahub Decima stage heads"')
MUT

run wrong_checkpoint gen 'FAIL  TP_VOCAB names the Zebrahub checkpoint' <<'MUT'
old = 'TP_VOCAB = "the ten Zebrahub Decima stage heads"'
need(old)
src = src.replace(old, 'TP_VOCAB = "the ten DanioCell Decima stage heads"')
MUT

run guide_stage_order guide 'FAIL  guide stage list matches' <<'MUT'
old = '10hpf   12hpf   14hpf   16hpf   19hpf   24hpf   2dpf   3dpf   5dpf   10dpf'
need(old)
src = src.replace(old, '10hpf   12hpf   14hpf   18hpf   19hpf   24hpf   2dpf   3dpf   5dpf   10dpf')
MUT

echo "=== head and label totals ==="

run guide_head_counts guide 'FAIL  guide per-stage heads match' <<'MUT'
old = '| 12 | 23 | 25 | 25 | 27 | 32 | 41 | 36 | 38 | 45 |'
need(old)
# Keep the sum at 304 so only the per-stage check can catch it.
src = src.replace(old, '| 13 | 22 | 25 | 25 | 27 | 32 | 41 | 36 | 38 | 45 |')
MUT

run guide_label_total guide 'FAIL  guide states the 154 label total' <<'MUT'
src = src.replace('154', '155')
MUT

run guide_occupancy guide 'FAIL  guide states the 19.7% occupancy' <<'MUT'
src = src.replace('19.7', '19.8')
MUT

echo "=== run set and rubric ==="

run z5_leaks_in data 'FAIL  Z5 .* is not in the page data' <<'MUT'
d = json.loads(src)
r = dict(d['runs'][0]); r['id'] = 'Z5'
d['runs'].append(r)
src = json.dumps(d)
MUT

run rubric_reordered data 'FAIL  page rubric is the 13 agreed codes' <<'MUT'
d = json.loads(src)
d['rubric'][0], d['rubric'][1] = d['rubric'][1], d['rubric'][0]
src = json.dumps(d)
MUT

echo "=== legend ==="

run stage_mark_on_human data 'FAIL  no stage mark on any human or mouse run' <<'MUT'
d = json.loads(src)
for r in d['runs']:
    if str(r.get('species','')).lower() != 'zebrafish':
        r['task'] = (r.get('task') or '') + ' [[real:16hpf]]'
        break
src = json.dumps(d)
MUT

run oracle_example_wrong gen 'FAIL  legend oracle example is in ORACLES' <<'MUT'
old = '"DanioDecima", "DanioCell",'
need(old)
src = src.replace(old, '"DanioCell",')
MUT

echo "=== hardcoded counts (spec 9 H7) ==="

run hardcode_nruns gen 'FAIL  the run count is derived' <<'MUT'
old = "setText('nruns', String(n));"
need(old)
src = src.replace(old, "setText('nruns', '36');")
MUT

echo "=== regression guards on the corrected footnote ==="

# The original defect: `+ 1` on the denominator, which put Z5 back into a
# reviewer-facing count while the numerator excluded it. Fixed 2026-08-26.
# This mutation reintroduces it and must be caught.
run footnote_denominator data 'FAIL  footnote denominator is the scoreable trace count' <<'MUT'
d = json.loads(src)
for r in d['runs']:
    r['not_shown'] = r['not_shown'].replace('the 36 traces', 'the 37 traces')
src = json.dumps(d)
MUT

# The mechanism guard, independent of the rendered output.
run footnote_mechanism gen 'FAIL  the generator does not pad the footnote denominator' <<'MUT'
old = '% (rt_total, len(ITEMS), rt_empty))'
need(old)
src = src.replace(old, '% (rt_total, len(ITEMS) + 1, rt_empty))')
MUT

# A wrong numerator must fail even if the denominator is right.
run footnote_numerator data 'FAIL  footnote numerator matches the traces' <<'MUT'
d = json.loads(src)
for r in d['runs']:
    r['not_shown'] = r['not_shown'].replace('338 entries', '999 entries')
src = json.dumps(d)
MUT

# 339 is correct for the 37-file denominator; stating it without that is not.
run bare_339 gen 'FAIL  every mention of 339 names its 37-file denominator' <<'MUT'
old = """  * trace.reasoning_trace is empty in every trace -> rendered ABSENT. 339 empty
    entries across all 37 files; 338 across the 36 scoreable ones, which is what
    the page states, because Z5 is not rendered anywhere."""
need(old)
src = src.replace(old, """  * trace.reasoning_trace is empty in every trace -> rendered ABSENT. 339 empty
    entries, which is what the page states.""")
MUT

echo "=== self-test: the STALE path must name itself, not throw ==="

# Points at text that cannot exist. A correct harness reports STALE with the
# pattern quoted and exits non-zero; this self-test PASSES when that happens.
selftest_stale() {
  local g="$D/.st.py" gd="$D/.st.md" dt="$D/.st.json"
  cp "$R/make_review_v2.py" "$g"; cp "$R/REVIEWER-GUIDE.md" "$gd"
  cp "$R/runs.json" "$dt"
  local out
  out=$(python3 - "$g" 2>&1 <<'PYST'
import io, sys
src = io.open(sys.argv[1], encoding='utf-8').read()

def need(pat, n=1):
    c = src.count(pat)
    if c != n:
        sys.stderr.write('STALE_TARGET found %d occurrence(s), expected %d, of: %r\n'
                         % (c, n, pat[:110]))
        sys.exit(3)

need('THIS_STRING_IS_NOT_IN_THE_GENERATOR_AND_NEVER_WILL_BE')
PYST
)
  local rc=$?
  rm -f "$g" "$gd" "$dt"
  if [ $rc -ne 3 ]; then
    echo "  FAIL  stale self-test: expected exit 3, got $rc"; MISS=$((MISS+1)); return
  fi
  if ! echo "$out" | grep -q 'STALE_TARGET found 0 occurrence'; then
    echo "  FAIL  stale self-test: no useful STALE_TARGET line"; MISS=$((MISS+1)); return
  fi
  if echo "$out" | grep -q 'Traceback'; then
    echo "  FAIL  stale self-test: threw a traceback instead of naming itself"
    MISS=$((MISS+1)); return
  fi
  echo "  OK   stale self-test -> exit 3, named, no traceback"
  PASS=$((PASS+1))
}
selftest_stale

rm -f "$D/.r.log"
echo
echo "caught $PASS · missed $MISS · inert $INERT · stale $STALE"
[ $MISS -eq 0 ] && [ $INERT -eq 0 ] && [ $STALE -eq 0 ]
