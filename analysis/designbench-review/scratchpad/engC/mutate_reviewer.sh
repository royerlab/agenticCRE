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
PASS=0; MISS=0; INERT=0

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
$(cat)
io.open(p, 'w', encoding='utf-8').write(src)
PYEOF
  if [ $? -ne 0 ]; then
    echo "  ERR  $name: patch failed"; sed 's/^/       /' "$D/.r.log"
    MISS=$((MISS+1)); rm -f "$g" "$gd" "$dt"; return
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
assert src.count(old) == 1
src = src.replace(old, '"2dpf", "3dpf", "5dpf", "10dpf", "18hpf"}')
MUT

run drop_a_stage gen 'FAIL  generator REAL_TP has 10 entries' <<'MUT'
old = '"2dpf", "3dpf", "5dpf", "10dpf"}'
assert src.count(old) == 1
src = src.replace(old, '"2dpf", "3dpf", "5dpf"}')
MUT

run vocab_not_ten gen 'FAIL  TP_VOCAB says "ten"' <<'MUT'
old = 'TP_VOCAB = "the ten Zebrahub Decima stage heads"'
assert src.count(old) == 1
src = src.replace(old, 'TP_VOCAB = "the Zebrahub Decima stage heads"')
MUT

run wrong_checkpoint gen 'FAIL  TP_VOCAB names the Zebrahub checkpoint' <<'MUT'
old = 'TP_VOCAB = "the ten Zebrahub Decima stage heads"'
assert src.count(old) == 1
src = src.replace(old, 'TP_VOCAB = "the ten DanioCell Decima stage heads"')
MUT

run guide_stage_order guide 'FAIL  guide stage list matches' <<'MUT'
old = '10hpf   12hpf   14hpf   16hpf   19hpf   24hpf   2dpf   3dpf   5dpf   10dpf'
assert src.count(old) == 1
src = src.replace(old, '10hpf   12hpf   14hpf   18hpf   19hpf   24hpf   2dpf   3dpf   5dpf   10dpf')
MUT

echo "=== head and label totals ==="

run guide_head_counts guide 'FAIL  guide per-stage heads match' <<'MUT'
old = '| 12 | 23 | 25 | 25 | 27 | 32 | 41 | 36 | 38 | 45 |'
assert src.count(old) == 1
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
assert src.count(old) == 1
src = src.replace(old, '"DanioCell",')
MUT

echo "=== hardcoded counts (spec 9 H7) ==="

run hardcode_nruns gen 'FAIL  the run count is derived' <<'MUT'
old = "setText('nruns', String(n));"
assert src.count(old) == 1
src = src.replace(old, "setText('nruns', '36');")
MUT

echo "=== the FINDING direction: a fix must not pass silently ==="

run footnote_fixed gen 'FIXED reasoning_trace footnote' <<'MUT'
old = '% (rt_total, len(ITEMS) + 1, rt_empty))'
assert src.count(old) == 1
src = src.replace(old, '% (rt_total, len(ITEMS), rt_empty))')
MUT

rm -f "$D/.r.log"
echo
echo "caught $PASS · missed $MISS · inert $INERT"
[ $MISS -eq 0 ] && [ $INERT -eq 0 ]
