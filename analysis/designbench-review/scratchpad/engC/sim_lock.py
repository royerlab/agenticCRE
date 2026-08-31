#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Two secondary checks:

  1. FIX 1 (deleteRows on contiguous blocks) claims 5 API calls. That depends on
     each reviewer's rows being ONE contiguous block. Test the fragmented case.
  2. Lock-contention MODEL (not a measurement): how often do two submissions
     overlap, as a function of critical-section length? This is what shrinks when
     the critical section goes from ~472 API calls to ~2.

Python 3.6 compatible.
"""
from __future__ import print_function
import random

import sim_purge as S


# ---------------------------------------------------------------- 1. fragmentation
def fragmented_sheet(build, slot, n_frags):
    """Interleave the target reviewer's rows into n_frags chunks between others."""
    target = S.reviewer_block(build, slot)
    others = [s for s in S.SLOTS if s != slot]
    per = len(target) // n_frags
    rows = []
    for f in range(n_frags):
        rows.extend(S.reviewer_block(build, others[f % len(others)]))
        lo = f * per
        hi = (f + 1) * per if f < n_frags - 1 else len(target)
        rows.extend(target[lo:hi])
    return rows


def frag_check():
    print('=' * 74)
    print('1. FIX 1 API calls vs how fragmented the target rows are')
    print('=' * 74)
    print('%-14s %-12s %-12s %s' % ('fragments', 'FIX1 calls', 'FIX2 calls', 'per-row calls'))
    for nf in (1, 2, 4, 8, 36, 468):
        rows = fragmented_sheet('run3', 'R4', nf) if nf > 1 else S.initial_sheet('run3')
        res = {}
        for nm, fn in (('FIX1', S.purge_fixed_block),
                       ('FIX2', S.purge_fixed_rewrite),
                       ('perrow', S.purge_cached_reverse)):
            sh = S.Sheet(rows)
            sh.calls = 0
            fn(sh, 'run3', 'R4')
            assert sh.count('run3', 'R4') == 0, nm
            res[nm] = sh.calls
        print('%-14d %-12d %-12d %d' % (nf, res['FIX1'], res['FIX2'], res['perrow']))
    print('')
    print('Steady state is 1 fragment: purge deletes the old block, append puts the')
    print('new one at the end, so a reviewer always occupies one contiguous run.')
    print('FIX 1 degrades to one deleteRows per fragment; FIX 2 is flat regardless.')
    print('')


# ---------------------------------------------------------------- 2. lock model
def overlap_prob(n_submits, crit_secs, window_secs, clustered, trials=20000):
    hits = 0
    for _ in range(trials):
        if clustered:
            # everyone piles into the last 10% of the window (deadline behaviour)
            lo = window_secs * 0.9
            t = sorted(random.uniform(lo, window_secs) for _ in range(n_submits))
        else:
            t = sorted(random.uniform(0, window_secs) for _ in range(n_submits))
        if any(t[i + 1] - t[i] < crit_secs for i in range(len(t) - 1)):
            hits += 1
    return hits / float(trials)


def lock_check():
    print('=' * 74)
    print('2. MODEL: P(at least two submissions overlap) over an 8 h day')
    print('=' * 74)
    print('Critical section length drives this. 472 Sheets calls at ~60-200 ms')
    print('each is roughly 30-95 s; an append-only write is ~2 calls, well under 1 s.')
    print('')
    day = 8 * 3600
    print('%-10s %-24s %s' % ('submits', 'uniform over 8 h', 'clustered in last 48 min'))
    for n in (14, 21, 40):
        row = []
        for crit in (60.0, 1.0):
            u = overlap_prob(n, crit, day, False)
            c = overlap_prob(n, crit, day, True)
            row.append((crit, u, c))
        print('%-10d %s' % (n, '   '.join(
            'crit=%4.0fs u=%.3f c=%.3f' % (cr, u, c) for cr, u, c in row)))
    print('')
    print('Read: the lock is required in every case (it is already present in the')
    print('reference file). Shortening the critical section is what turns a near-')
    print('certain queue into a rare one, and keeps waitLock(30 s) from expiring.')
    print('')


if __name__ == '__main__':
    random.seed(42)
    frag_check()
    lock_check()
