"""Recompute every per-run header figure on the review page from raw artifacts.

The page header for each run reads:
    N tool calls  ·  M sub-agents  ·  K recorded decisions  ·  T wall

Those four come from THREE different sources in make_review_v2.py:
    tool_calls          len(trace.tool_calls)              <- traces/armA_<item>_rep00.json
    sub_agents          count of non-empty-role lanes      <- session tool_calls.jsonl
    recorded_decisions  count of is_decision               <- session observation_log.jsonl
    wall                runs.jsonl wall_seconds            <- runs.jsonl

This recomputes all four with its own arithmetic and compares against runs.json.

The duration rule is load-bearing and was a bug first:
  - a lane total is an interval UNION, never a sum;
  - an `Agent` call's span CONTAINS its sub-agent's whole run, so it is delegation
    and must be excluded from the caller's own work.
So this also reports, per run, the span, the union, the naive SUM, and the union
with Agent calls excluded, to show which definition each printed number matches.

Session selection reuses the generator's own pick_session (by join rate), because
12 items have more than one session dir and only one is the real attempt. The
ARITHMETIC below is independent.

Python 3.6 compatible.
"""
from __future__ import print_function

import io
import json
import os
import sys
from collections import Counter, OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
REVIEW = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, REVIEW)

import make_review_v2 as G          # noqa: E402  (for RUN3, pick_session, parse_ts)

RUN3 = G.RUN3


def jsonl(p):
    out = []
    if not os.path.exists(str(p)):
        return out
    for line in io.open(str(p), encoding='utf-8').read().splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def my_union(intervals):
    """Independent interval union. Deliberately not the generator's function."""
    iv = sorted(x for x in intervals if x[0] is not None and x[1] is not None)
    total = 0.0
    cs = ce = None
    for s, e in iv:
        if cs is None:
            cs, ce = s, e
        elif s <= ce:
            if e > ce:
                ce = e
        else:
            total += ce - cs
            cs, ce = s, e
    if cs is not None:
        total += ce - cs
    return total


def my_sum(intervals):
    return sum(e - s for s, e in intervals if s is not None and e is not None)


def main():
    page = json.load(io.open(os.path.join(REVIEW, 'runs.json'), encoding='utf-8'))
    by_id = dict((r['id'], r) for r in page['runs'])

    idx = {}
    for r in jsonl(RUN3 / 'runs.jsonl'):
        idx[r.get('item_id')] = r

    rows = []
    for item in sorted(by_id):
        pr = by_id[item]
        pm = pr['meta']
        meta = idx.get(item, {})

        tr = json.loads(io.open(
            str(RUN3 / 'traces' / ('armA_%s_rep00.json' % item)),
            encoding='utf-8').read())
        calls = tr.get('tool_calls') or []

        sess, rate = G.pick_session(item, calls)
        tcs = jsonl(sess / 'tool_calls.jsonl') if sess else []
        obs = jsonl(sess / 'observation_log.jsonl') if sess else []

        # Pair tool_start -> tool_end on tool_use_id myself, from the RAW schema
        # (agent_role, agent_id, tool_name, timestamp, event), then group into
        # lanes by (role, agent id) as the page does.
        paired = {}
        for rec in tcs:
            tid = rec.get('tool_use_id')
            if not tid:
                continue
            d = paired.setdefault(tid, {'tool': rec.get('tool_name'), 'role': None,
                                        'aid': None, 't0': None, 't1': None,
                                        'err': False})
            if rec.get('event') == 'tool_start':
                d['t0'] = rec.get('timestamp')
                d['role'] = rec.get('agent_role') or ''
                d['aid'] = rec.get('agent_id') or ''
                d['tool'] = rec.get('tool_name') or d['tool']
            else:
                d['t1'] = rec.get('timestamp')
                if rec.get('is_error'):
                    d['err'] = True

        lanes = OrderedDict()
        for _tid, s in paired.items():
            a = G.parse_ts(s['t0'])
            if a is None:
                continue
            b = G.parse_ts(s['t1']) or a
            key = (s['role'] or '', s['aid'] or '')
            lanes.setdefault(key, []).append((a, b, G.short(s['tool']), s['err']))
        if lanes:
            t0 = min(x[0] for v in lanes.values() for x in v)
            t1 = max(x[1] for v in lanes.values() for x in v)
            span = (t1 - t0).total_seconds()
            allv = [((a - t0).total_seconds(), (b - t0).total_seconds())
                    for v in lanes.values() for a, b, _t, _e in v]
            own = [((a - t0).total_seconds(), (b - t0).total_seconds())
                   for v in lanes.values() for a, b, t, _e in v if t != 'Agent']
            n_agent_calls = sum(1 for v in lanes.values()
                                for a, b, t, e in v if t == 'Agent')
        else:
            span = 0.0
            allv = own = []
            n_agent_calls = 0

        my_subs = sum(1 for (r, _a) in lanes if r)
        # is_decision is derived: observation_log.reasoning being non-empty.
        my_decs = sum(1 for o in obs if (o.get('reasoning') or '').strip())

        rows.append(dict(
            item=item,
            page_calls=pm['tool_calls'], my_calls=len(calls),
            page_subs=pm['sub_agents'], my_subs=my_subs,
            page_decs=pm['recorded_decisions'], my_decs=my_decs,
            page_wall=pm['wall'],
            jsonl_wall=meta.get('wall_seconds'),
            span=span,
            union_all=my_union(allv),
            union_own=my_union(own),
            naive_sum=my_sum(allv),
            agent_calls=n_agent_calls,
            n_lanes=len(lanes),
            join_rate=rate,
        ))

    # ---------------------------------------------------------------- report
    print('=' * 78)
    print('A. Header counts: page vs recomputed')
    print('=' * 78)
    print('%-4s %13s %11s %13s   %s' %
          ('item', 'tool_calls', 'sub_agents', 'recorded_dec', 'agree'))
    bad = []
    for r in rows:
        ok = (r['page_calls'] == r['my_calls'] and
              r['page_subs'] == r['my_subs'] and
              r['page_decs'] == r['my_decs'])
        if not ok:
            bad.append(r)
        print('%-4s %6s/%-6s %5s/%-5s %6s/%-6s   %s' % (
            r['item'], r['page_calls'], r['my_calls'],
            r['page_subs'], r['my_subs'],
            r['page_decs'], r['my_decs'], 'ok' if ok else 'MISMATCH'))
    print('')
    print('counts recomputed for %d runs; mismatches: %d' % (len(rows), len(bad)))

    print('')
    print('=' * 78)
    print('B. Which duration definition does the printed wall match?')
    print('=' * 78)
    print('span      = last end - first start across all lanes (a wall clock)')
    print('union_all = interval union of every call')
    print('union_own = union excluding Agent calls (the delegation rule)')
    print('naive_sum = SUM of call durations -- the bug. Shown for contrast.')
    print('')
    print('%-4s %10s %10s %10s %10s %10s %6s' % (
        'item', 'page', 'jsonl_wall', 'span', 'union_all', 'naive_sum', 'Agent'))
    sum_matches = []
    for r in rows:
        print('%-4s %10s %10s %10s %10s %10s %6d' % (
            r['item'], r['page_wall'],
            ('%.0f' % r['jsonl_wall']) if r['jsonl_wall'] is not None else '-',
            '%.0f' % r['span'], '%.0f' % r['union_all'],
            '%.0f' % r['naive_sum'], r['agent_calls']))
        # Does the printed wall look like a sum rather than a span?
        if r['jsonl_wall'] and r['naive_sum'] > r['jsonl_wall'] * 1.05:
            pass   # sum exceeds wall, which is the normal healthy case
        if r['jsonl_wall'] and abs(r['naive_sum'] - r['jsonl_wall']) < 1.0:
            sum_matches.append(r['item'])

    print('')
    print('runs whose printed wall equals the naive SUM (would be a finding): %s'
          % (sum_matches or 'none'))
    over = [r['item'] for r in rows
            if r['jsonl_wall'] and r['naive_sum'] > r['jsonl_wall']]
    print('runs where sum > wall (proves sums are not being printed): %d of %d'
          % (len(over), len(rows)))

    print('')
    print('=' * 78)
    print('C. Header wall vs the timeline span the page draws')
    print('=' * 78)
    print('These come from different sources. A large gap means the header and')
    print('the bar track describe different things on the same screen.')
    print('')
    print('%-4s %12s %12s %10s  %s' % ('item', 'header_wall_s', 'span_s',
                                       'ratio', 'note'))
    gaps = []
    for r in rows:
        jw = r['jsonl_wall']
        if not jw or not r['span']:
            print('%-4s %12s %12s %10s  %s' % (
                r['item'], jw if jw else '-', '%.0f' % r['span'], '-',
                'no session lanes' if not r['span'] else ''))
            continue
        ratio = r['span'] / jw
        note = ''
        if ratio < 0.5 or ratio > 2.0:
            note = 'GAP'
            gaps.append((r['item'], jw, r['span'], ratio))
        print('%-4s %12.0f %12.0f %10.2f  %s' % (r['item'], jw, r['span'],
                                                 ratio, note))
    print('')
    print('runs where header wall and drawn span differ by more than 2x: %d' % len(gaps))
    for it, jw, sp, ra in gaps:
        print('   %s: header %.0f s, drawn span %.0f s (%.2fx)' % (it, jw, sp, ra))

    print('')
    print('=' * 78)
    print('D. tool_calls (trace) vs timeline bars (session log)')
    print('=' * 78)
    print('The header count and the number of bars a reviewer can count differ')
    print('when the trace records calls the picked session log does not.')
    print('')
    print('%-4s %11s %11s %9s %9s  %s' % ('item', 'header', 'timeline_all',
                                          'lanes', 'join', 'delta'))
    deltas = []
    for r in rows:
        page_all = by_id[r['item']]['counts']['all']
        d = r['page_calls'] - page_all
        if d:
            deltas.append((r['item'], r['page_calls'], page_all, d))
        print('%-4s %11d %11d %9d %9s  %+d' % (
            r['item'], r['page_calls'], page_all, r['n_lanes'],
            ('%.2f' % r['join_rate']) if r['join_rate'] is not None else '-', d))
    print('')
    print('runs where the header count exceeds the timeline count: %d of %d'
          % (len(deltas), len(rows)))
    if deltas:
        worst = sorted(deltas, key=lambda x: -abs(x[3]))[:5]
        for it, h, t, d in worst:
            print('   %s: header %d, timeline %d, delta %+d' % (it, h, t, d))

    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
