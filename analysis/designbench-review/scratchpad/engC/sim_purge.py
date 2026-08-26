#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Simulate Google Apps Script Sheet row semantics to desk-check _purge.

Question under test: the build brief asserts the reference _purge "corrupts data on
every submission, in both plausible readings of the loop". Test all four readings
against a synthetic sheet and report row-level outcomes plus API-call counts.

Python 3.6 compatible (no f-string '=', no datetime.fromisoformat).
"""
from __future__ import print_function

COLS = ['received_at', 'build', 'slot', 'name', 'run', 'item', 'score', 'comment',
        'flag_false_premise', 'quote', 'first_touch', 'last_touch', 'secs_on_item']
BI = COLS.index('build')
SI = COLS.index('slot')

N_RUNS = 36
N_ITEMS = 13
ROWS_PER_REVIEWER = N_RUNS * N_ITEMS          # 468
SLOTS = ['R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7']


class Sheet(object):
    """1-indexed rows. Row 1 is the frozen header. Counts API round trips."""

    def __init__(self, data_rows):
        self._rows = [list(COLS)] + [list(r) for r in data_rows]
        self.calls = 0

    # --- API surface (each method = one round trip, as in Apps Script) ---
    def getLastRow(self):
        self.calls += 1
        return len(self._rows)

    def getValues(self, start_row, n_rows):
        self.calls += 1
        return [list(r) for r in self._rows[start_row - 1:start_row - 1 + n_rows]]

    def deleteRow(self, row):
        self.calls += 1
        if row - 1 >= len(self._rows):
            # Apps Script would target a blank grid row here (sheets default to
            # 1000 rows) or throw once past maxRows. Either way it deletes none
            # of our data; count it so the damage tally stays honest.
            self.out_of_range = getattr(self, 'out_of_range', 0) + 1
            return
        del self._rows[row - 1]

    def deleteRows(self, start, count):
        self.calls += 1
        del self._rows[start - 1:start - 1 + count]

    def clearContents(self, start_row, n_rows):
        self.calls += 1
        for i in range(start_row - 1, min(start_row - 1 + n_rows, len(self._rows))):
            self._rows[i] = [''] * len(COLS)

    def setValues(self, start_row, values):
        self.calls += 1
        need = start_row - 1 + len(values)
        while len(self._rows) < need:
            self._rows.append([''] * len(COLS))
        for k, v in enumerate(values):
            self._rows[start_row - 1 + k] = list(v)

    def truncate_to(self, last_row):
        self.calls += 1
        del self._rows[last_row:]

    # --- inspection (free, not an API call) ---
    def data(self):
        return self._rows[1:]

    def count(self, build, slot):
        return sum(1 for r in self.data()
                   if str(r[BI]) == str(build) and str(r[SI]) == str(slot))

    def census(self):
        c = {}
        for r in self.data():
            if not str(r[BI]) and not str(r[SI]):
                c['<blank>'] = c.get('<blank>', 0) + 1
            else:
                k = (str(r[BI]), str(r[SI]))
                c[k] = c.get(k, 0) + 1
        return c


def make_row(build, slot, run_i, item_i):
    r = [''] * len(COLS)
    r[0] = '2026-08-26T00:00:00Z'
    r[BI] = build
    r[SI] = slot
    r[COLS.index('name')] = 'reviewer-' + slot
    r[COLS.index('run')] = 'RUN%02d' % run_i
    r[COLS.index('item')] = 'ITEM%02d' % item_i
    r[COLS.index('score')] = 'Y'
    return r


def reviewer_block(build, slot):
    return [make_row(build, slot, ri, ii)
            for ri in range(N_RUNS) for ii in range(N_ITEMS)]


def initial_sheet(build='run3', submitted=SLOTS):
    """All seven reviewers have submitted once. Rows sit in per-reviewer blocks."""
    rows = []
    for s in submitted:
        rows.extend(reviewer_block(build, s))
    return rows


# ----------------------------------------------------------------------------
# Purge variants
# ----------------------------------------------------------------------------

def purge_live_forward(sh, build, slot):
    """Reading A: re-read live length, walk forward, deleteRow on match."""
    last = sh.getLastRow()
    if last < 2:
        return
    i = 2
    while i <= sh.getLastRow():
        vals = sh.getValues(i, 1)
        r = vals[0]
        if str(r[BI]) == str(build) and str(r[SI]) == str(slot):
            sh.deleteRow(i)
            i += 1            # the bug: index advances past the row that shifted up
        else:
            i += 1


def purge_cached_forward(sh, build, slot):
    """Reading B: cached snapshot, walk FORWARD, deleteRow(k+1)."""
    last = sh.getLastRow()
    if last < 2:
        return
    vals = sh.getValues(2, last - 1)
    for i in range(len(vals)):
        if str(vals[i][BI]) == str(build) and str(vals[i][SI]) == str(slot):
            sh.deleteRow(i + 2)   # indices go stale as rows shift up


def purge_cached_reverse(sh, build, slot):
    """Reading C: EXACTLY what apps-script-endpoint.gs implements."""
    last = sh.getLastRow()
    if last < 2:
        return
    vals = sh.getValues(2, last - 1)
    for i in range(len(vals) - 1, -1, -1):
        if str(vals[i][BI]) == str(build) and str(vals[i][SI]) == str(slot):
            sh.deleteRow(i + 2)


def purge_fixed_block(sh, build, slot):
    """Fix 1: collapse contiguous matching runs into deleteRows(start,count), reverse."""
    last = sh.getLastRow()
    if last < 2:
        return
    vals = sh.getValues(2, last - 1)
    keep = [(str(r[BI]) != str(build) or str(r[SI]) != str(slot)) for r in vals]
    i = len(keep) - 1
    while i >= 0:
        if not keep[i]:
            end = i
            while i >= 0 and not keep[i]:
                i -= 1
            start_row = (i + 1) + 2
            sh.deleteRows(start_row, end - i)
        else:
            i -= 1


def purge_fixed_rewrite(sh, build, slot):
    """Fix 2: read -> filter -> clearContents -> setValues survivors."""
    last = sh.getLastRow()
    if last < 2:
        return
    vals = sh.getValues(2, last - 1)
    keep = [r for r in vals
            if str(r[BI]) != str(build) or str(r[SI]) != str(slot)]
    if len(keep) == len(vals):
        return
    sh.clearContents(2, last - 1)
    if keep:
        sh.setValues(2, keep)
    sh.truncate_to(1 + len(keep))


# ----------------------------------------------------------------------------
# Harness
# ----------------------------------------------------------------------------

def run_case(name, purge, build='run3', slot='R4', n_submits=1, verbose=True):
    sh = Sheet(initial_sheet(build))
    baseline_others = {k: v for k, v in sh.census().items()
                       if k != (build, slot)}
    total_rows_before = len(sh.data())
    new_block = reviewer_block(build, slot)

    per_submit = []
    for _ in range(n_submits):
        sh.calls = 0
        purge(sh, build, slot)
        # append, as doPost does
        last = sh.getLastRow()
        sh.setValues(last + 1, new_block)
        per_submit.append(sh.calls)

    target_now = sh.count(build, slot)
    others_now = {k: v for k, v in sh.census().items() if k != (build, slot)}
    others_lost = 0
    for k, v in baseline_others.items():
        others_lost += max(0, v - others_now.get(k, 0))
    blanks = sh.census().get('<blank>', 0)

    stale = target_now - ROWS_PER_REVIEWER

    if verbose:
        print('--- %s ---' % name)
        print('  submits                : %d' % n_submits)
        print('  target rows (want %d) : %d   -> stale/extra %+d'
              % (ROWS_PER_REVIEWER, target_now, stale))
        print('  OTHER reviewers lost   : %d rows (of %d)'
              % (others_lost, total_rows_before - ROWS_PER_REVIEWER))
        print('  blank rows introduced  : %d' % blanks)
        print('  API calls per submit   : %s' % per_submit)
        verdict = 'CORRECT' if (stale == 0 and others_lost == 0 and blanks == 0) else 'CORRUPT'
        print('  verdict                : %s' % verdict)
        print('')
    return dict(name=name, stale=stale, others_lost=others_lost,
                target=target_now, calls=per_submit, blanks=blanks)


def main():
    print('=' * 74)
    print('Synthetic sheet: 7 reviewers x %d runs x %d items = %d data rows'
          % (N_RUNS, N_ITEMS, 7 * ROWS_PER_REVIEWER))
    print('Re-submitting reviewer R4 (%d rows). Correct outcome: R4 has exactly'
          % ROWS_PER_REVIEWER)
    print('%d rows afterwards, and no other reviewer loses a single row.'
          % ROWS_PER_REVIEWER)
    print('=' * 74)
    print('')

    variants = [
        ('Reading A: live-index forward (brief claim #1)', purge_live_forward),
        ('Reading B: cached snapshot, FORWARD (brief claim #2)', purge_cached_forward),
        ('Reading C: cached snapshot, REVERSE  <-- the actual .gs file', purge_cached_reverse),
        ('FIX 1: deleteRows on contiguous block, reverse', purge_fixed_block),
        ('FIX 2: read -> filter -> clear -> setValues', purge_fixed_rewrite),
    ]

    res = {}
    for nm, fn in variants:
        res[nm] = run_case(nm, fn, n_submits=1)

    print('=' * 74)
    print('Compounding across repeated re-submissions (target rows present after N)')
    print('=' * 74)
    hdr = '%-52s %s' % ('variant', '  '.join('N=%d' % n for n in (1, 2, 3, 4)))
    print(hdr)
    for nm, fn in variants:
        counts = []
        for n in (1, 2, 3, 4):
            r = run_case(nm, fn, n_submits=n, verbose=False)
            counts.append(r['target'])
        print('%-52s %s' % (nm[:52], '  '.join('%4d' % c for c in counts)))
    print('')
    print('(correct value at every N is %d)' % ROWS_PER_REVIEWER)
    print('')

    print('=' * 74)
    print('API round trips to purge one reviewer of %d rows' % ROWS_PER_REVIEWER)
    print('=' * 74)
    for nm, fn in variants:
        r = run_case(nm, fn, n_submits=1, verbose=False)
        print('%-52s %5d calls' % (nm[:52], r['calls'][0]))


if __name__ == '__main__':
    main()
