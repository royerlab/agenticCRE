"""Promote the three footnote findings to hard checks now that they are fixed.

The checks recompute 338 and 36 from the artifacts and compare against the three
integers in the rendered sentence. Deliberately NOT a token match on the prose:
a test that pins a phrase blocks its own retraction later, which is the mirror of
a check that cannot fail. The wording may change freely; the numbers must be
right and must agree with the denominator they are measured over.
"""
import io
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else 'check_reviewer_claims.py'
src = io.open(PATH, encoding='utf-8').read()

if 'footnote numerator' in src:
    print('already patched; nothing to do')
    raise SystemExit(0)

start = src.index("section('OPEN findings (owned by eng-data / eng-frontend)')")
end = src.index("# ------------------------------------------------------- DanioCell claim ----")

NEW = '''section('reasoning_trace footnote (was 3 open findings; fixed 2026-08-26)')

# Recompute the footnote's own numbers from the traces, then read the three
# integers back out of the rendered sentence and compare. This is measured, not
# a match on the wording: the phrasing can change, the arithmetic cannot.
import json as _json
import os as _os

_rt_total = _rt_empty = 0
for _item in G.ITEMS:
    _p = _os.path.join(str(G.RUN3), 'traces', 'armA_%s_rep00.json' % _item)
    _tr = _json.loads(io.open(_p, encoding='utf-8').read())
    _rt = _tr.get('reasoning_trace')
    _rt = _rt if isinstance(_rt, list) else ([] if _rt in (None, '') else [_rt])
    _rt_total += len(_rt)
    _rt_empty += sum(1 for _x in _rt if not str(_x or '').strip())
_n_traces = len(G.ITEMS)

note = runs[0].get('not_shown', '') if runs else ''
_nums = [int(x) for x in re.findall(r'\\b(\\d+)\\b', note)]
ok(len(_nums) >= 3, 'the rendered footnote carries three numbers', _nums)
if len(_nums) >= 3:
    _tot, _den, _emp = _nums[0], _nums[1], _nums[2]
    ok(_tot == _rt_total,
       'footnote numerator matches the traces it is measured over (%d)' % _rt_total,
       _tot)
    ok(_den == _n_traces,
       'footnote denominator is the scoreable trace count (%d), not the file '
       'count' % _n_traces, _den)
    ok(_emp == _rt_empty,
       'footnote empty count matches (%d)' % _rt_empty, _emp)

# The `+ 1` was the defect: it reintroduced Z5 into a reviewer-facing count while
# the numerator excluded it. Guard the mechanism, not only the output.
ok('len(ITEMS) + 1' not in gen,
   'the generator does not pad the footnote denominator with `+ 1`')

# 339 and 37 are the correct pair for the all-files denominator, so the comments
# may use them. What must never happen is 339 stated without its 37.
for _m in re.finditer(r'[^\\n]*\\b339\\b[^\\n]*', gen):
    _line = _m.group(0)
    ok('37' in _line or '37' in gen[max(0, _m.start() - 200):_m.end() + 200],
       'every mention of 339 names its 37-file denominator nearby',
       _line.strip()[:90])

'''

io.open(PATH, 'w', encoding='utf-8').write(src[:start] + NEW + src[end:])
print('promoted 3 findings to hard checks')
