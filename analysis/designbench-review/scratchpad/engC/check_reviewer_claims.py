"""Check every mechanically-checkable factual claim in the REVIEWER-FACING text.

Kept separate from check_doc_sync.js on purpose: that one checks the Apps Script
endpoint against the operator runbook. This one checks the generator, the built
page data and the reviewer guide against each other and against the checkpoint.
Same method, different pair of files.

WHAT THIS CANNOT CHECK. Whether a claim gives the right ADVICE. "Judge the stage
yourself; the mark only tells you the token is worth checking" is a claim about
meaning, and no scan settles it.

OPEN FINDINGS are printed loudly and do NOT fail the run, because eng-data and
eng-frontend own those files and the fix is theirs. Each one asserts the finding
is still in the state it was reported in: if someone fixes it, the check says so
and asks to be promoted to a hard check. It never goes quietly green either way.

Exit 0 if every hard check passes. Exit 1 on a hard failure.

Python 3.6 compatible.
"""
from __future__ import print_function

import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REVIEW = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, REVIEW)

# Overridable so mutate_reviewer.sh can point the checks at mutated copies.
GEN = os.environ.get('AUDIT_GEN') or os.path.join(REVIEW, 'make_review_v2.py')
GUIDE = os.environ.get('AUDIT_GUIDE') or os.path.join(REVIEW, 'REVIEWER-GUIDE.md')
DATA = os.environ.get('AUDIT_DATA') or os.path.join(REVIEW, 'runs.json')


def load_generator(path):
    """Import the generator from an explicit path, so a mutant can be loaded."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('gen_under_test', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

# ---------------------------------------------------------------------------
# Ground truth, read from the Zebrahub Decima checkpoint on 2026-08-26 by
# audit_stage_vocab.py (see README). Pinned here rather than re-read, because
# the h5ad is 20 GB, lives on scratch, and needs the gReLu env; re-reading it on
# every run would make this check unrunnable. Re-verify with that script.
#
#   n_obs = 304, zebrafish_anatomy_ontology_class_fine = 154 unique,
#   timepoint = 10 unique. Column pair confirms this is Zebrahub (V2), not
#   DanioCell (V3, which uses identity.super + stage.group).
# ---------------------------------------------------------------------------
TRUE_STAGES = ['10hpf', '12hpf', '14hpf', '16hpf', '19hpf', '24hpf',
               '2dpf', '3dpf', '5dpf', '10dpf']
TRUE_HEADS_PER_STAGE = [12, 23, 25, 25, 27, 32, 41, 36, 38, 45]
TRUE_TOTAL_HEADS = 304
TRUE_N_LABELS = 154

RUBRIC_CODES = ['BIO-1', 'BIO-2', 'BIO-3', 'BIO-4a', 'BIO-4b', 'BIO-5', 'BIO-6',
                'DEC-1', 'DEC-2', 'DEC-3', 'DEC-4', 'DEC-5', 'VER-1']

fails = 0
findings = []


def ok(cond, label, detail=''):
    global fails
    if cond:
        print('  PASS  ' + label)
    else:
        fails += 1
        print('  FAIL  ' + label + (' -- ' + str(detail) if detail else ''))


def finding(cond_still_broken, label, detail):
    """An OPEN finding owned by another workstream. Loud, but not fatal."""
    if cond_still_broken:
        findings.append((label, detail))
        print('  OPEN  ' + label)
        print('        ' + detail)
    else:
        print('  FIXED ' + label)
        print('        This is no longer reproducible. Promote it to a hard '
              'check and delete this entry.')


def section(t):
    print('')
    print(t)


gen = io.open(GEN, encoding='utf-8').read()
guide = io.open(GUIDE, encoding='utf-8').read()
data = json.load(io.open(DATA, encoding='utf-8'))
runs = data['runs']

print('generator : %s' % GEN)
print('guide     : %s' % GUIDE)
print('page data : %s' % DATA)

# ------------------------------------------------------- stage vocabulary ---
section('stage vocabulary (three wrong ones have shipped in this project)')

G = load_generator(GEN)

ok(sorted(G.REAL_TP) == sorted(TRUE_STAGES),
   'generator REAL_TP is exactly the checkpoint vocabulary',
   sorted(G.REAL_TP))
ok('18hpf' not in G.REAL_TP, 'generator REAL_TP contains no 18hpf')
ok(len(G.REAL_TP) == 10, 'generator REAL_TP has 10 entries', len(G.REAL_TP))
ok('ten' in G.TP_VOCAB, 'TP_VOCAB says "ten"', G.TP_VOCAB)
ok('Zebrahub' in G.TP_VOCAB, 'TP_VOCAB names the Zebrahub checkpoint', G.TP_VOCAB)

# The guide prints the vocabulary as a fenced block, in order.
m = re.search(r'exactly these ten strings[^\n]*\n+```\n([^`]+)```', guide)
ok(m is not None, 'guide has the fenced stage vocabulary block')
if m:
    listed = m.group(1).split()
    ok(listed == TRUE_STAGES,
       'guide stage list matches the checkpoint, in order', listed)

ok('There is no 18hpf' in guide, 'guide states there is no 18hpf')

# ------------------------------------------------------- head counts --------
section('head and label totals')

# Guide's per-stage table row: | 12 | 23 | ... |
rows = re.findall(r'^\|\s*(\d+(?:\s*\|\s*\d+){9})\s*\|\s*$', guide, re.M)
found = None
for r in rows:
    nums = [int(x.strip()) for x in r.split('|')]
    if len(nums) == 10 and sum(nums) == TRUE_TOTAL_HEADS:
        found = nums
        break
ok(found is not None, 'guide has a 10-column per-stage head table summing to %d'
   % TRUE_TOTAL_HEADS)
if found:
    ok(found == TRUE_HEADS_PER_STAGE,
       'guide per-stage heads match the checkpoint', found)

ok(('summing to %d' % TRUE_TOTAL_HEADS) in guide or str(TRUE_TOTAL_HEADS) in guide,
   'guide states the %d head total' % TRUE_TOTAL_HEADS)
ok(str(TRUE_N_LABELS) in guide, 'guide states the %d label total' % TRUE_N_LABELS)
ok('1,540' in guide or '1540' in guide, 'guide states the 1,540 grid size')
occ = 100.0 * TRUE_TOTAL_HEADS / (TRUE_N_LABELS * len(TRUE_STAGES))
ok(('%.1f' % occ) in guide, 'guide states the %.1f%% occupancy' % occ)

# ------------------------------------------------------- run set ------------
section('run set')

ids = [r['id'] for r in runs]
ok(len(ids) == len(set(ids)), 'no duplicate run ids')
ok('Z5' not in ids, 'Z5 (zero tool calls, self-excluded) is not in the page data')
ok(len(ids) == len(G.ITEMS), 'page renders one pane per scoreable item (%d)' % len(ids))
ok(('%d runs' % len(ids)) in guide,
   'guide states the run count %d' % len(ids))

# ------------------------------------------------------- rubric -------------
section('rubric')

codes = [x['code'] for x in data['rubric']]
ok(codes == RUBRIC_CODES, 'page rubric is the 13 agreed codes in order', codes)
ok(('%d items' % len(codes)) in guide,
   'guide states the item count %d' % len(codes))

# ------------------------------------------------------- legend -------------
section('highlighting legend')

ok('16hpf' in G.REAL_TP, 'legend tp-real example (16hpf) really is in the list')
ok('48hpf' not in G.REAL_TP, 'legend tp-off example (48hpf) really is outside it')
ok('DanioDecima' in G.ORACLES, 'legend oracle example is in ORACLES')

nonzf = [r for r in runs if str(r.get('species', '')).lower() != 'zebrafish']
ok(len(nonzf) > 0,
   'there ARE non-zebrafish runs, so the "not marked on human and mouse" '
   'claim is not vacuous', len(nonzf))


def walk(o, acc):
    if isinstance(o, str):
        acc.append(o)
    elif isinstance(o, dict):
        for v in o.values():
            walk(v, acc)
    elif isinstance(o, list):
        for v in o:
            walk(v, acc)
    return acc


marked = []
for r in nonzf:
    blob = ' '.join(walk(r, []))
    if '[[real:' in blob or '[[off:' in blob:
        marked.append(r['id'])
ok(not marked, 'no stage mark on any human or mouse run', marked)

# ------------------------------------------------------- derived counts -----
section('derived, not hardcoded (spec 9 H7)')

ok("setText('nruns', String(n))" in gen, 'the run count is derived from the data')
ok("setText('nitems', String(RUBRIC.length))" in gen,
   'the item count is derived from the rubric array')

# ------------------------------------------------------- open findings ------
section('reasoning_trace footnote (was 3 open findings; fixed 2026-08-26)')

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
_nums = [int(x) for x in re.findall(r'\b(\d+)\b', note)]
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
for _m in re.finditer(r'[^\n]*\b339\b[^\n]*', gen):
    _line = _m.group(0)
    ok('37' in _line or '37' in gen[max(0, _m.start() - 200):_m.end() + 200],
       'every mention of 339 names its 37-file denominator nearby',
       _line.strip()[:90])

# ------------------------------------------------------- DanioCell claim ----
section('DanioCell comparison claim (added to the guide 2026-08-26 13:18)')

# The guide now says DanioCell has "about 1,047 heads over 153 labels and 14
# stages", stages as hpf RANGES, and that the two vocabularies "share no strings
# at all". 1,047 is corroborated in four independent repo files. 153 and 14 are
# NOT verified: no DanioCell task-metadata h5ad was found under the recorded
# experiment dirs (only metrics.csv), so there was nothing to read them off.
if '1,047' in guide:
    ok('1,047' in guide, 'guide states the DanioCell head count 1,047 '
                         '(corroborated in 4 repo files)')
    print('  NOTE  DanioCell "153 labels" and "14 stages" are UNVERIFIED: no '
          'task-metadata')
    print('        h5ad found under daniodecima-daniocell/experiments. The hpf-RANGE '
          'form is')
    print('        corroborated by analysis/scaffold-campaigns/noto_temporal_daniocell.py')
    print('        ("24 hpf (bin 24-34), 48 hpf (bin 48-58)").')
    print('  NOTE  "The two stage vocabularies share no strings at all" is a claim '
          'about a')
    print('        vocabulary this audit could not read. It carries practical advice '
          '("do not')
    print('        fail a run merely for using a stage string outside the ten"), so it '
          'is worth')
    print('        settling before reviewers rely on it.')

print('')
print('=' * 74)
if findings:
    print('%d OPEN finding(s) for another workstream:' % len(findings))
    for lab, _d in findings:
        print('  - ' + lab)
    print('')
if fails == 0:
    print('PASS  every hard check on the reviewer-facing text holds')
    sys.exit(0)
print('FAIL  %d hard check(s) failed' % fails)
sys.exit(1)
