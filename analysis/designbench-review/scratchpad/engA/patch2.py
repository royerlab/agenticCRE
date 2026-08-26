# -*- coding: utf-8 -*-
"""Patch 2: split each HTML builder into a spec-2 data builder plus a renderer."""
import io, re

P = "make_review_v2.py"
src = io.open(P, encoding="utf-8").read()

BOUND = re.compile(r"\n(?=(?:def |class |#|[A-Z][A-Z_0-9]*\s*=|@))")


def repl_func(name, new):
    global src
    m = re.search(r"\ndef %s\(" % re.escape(name), src)
    assert m, "no def %s" % name
    start = m.start() + 1
    b = BOUND.search(src, m.end())
    assert b, "no boundary after %s" % name
    end = b.start() + 1
    src = src[:start] + new + src[end:]


# =============================================================================
repl_func("plan_card", '''def plan_data(plan, ct_re):
    """Spec 2 runs[].plan: one entry per stated block, in the fixed family order, plus a
    body-null entry for every core family the run never stated. The spine is the point --
    an absence is only visible if it keeps the position it belongs in. Verified 33-36/37.
    """
    blocks = parse_plan(plan)
    if not blocks:
        return []
    by_fam = OrderedDict()
    for (fam, label), lines in blocks.items():
        by_fam.setdefault(fam, []).append((label, "\\n".join(lines)))
    out = []
    for key, disp, _pat in FAMILIES:
        if key in by_fam:
            for lab, txt in by_fam.pop(key):
                out.append({"family": disp, "label": lab, "body": md(txt, ct_re)})
        else:
            out.append({"family": disp, "label": None, "body": None})
    for _fam, items in by_fam.items():
        for lab, txt in items:
            out.append({"family": "Other", "label": lab, "body": md(txt, ct_re)})
    return out


def plan_card(items):
    """Render spec 2 runs[].plan. Consecutive entries of one family share one block."""
    if not items:
        return '<p class="none">No plan was recorded for this run.</p>'
    rows, i = [], 0
    while i < len(items):
        fam, j, body = items[i]["family"], i, []
        while j < len(items) and items[j]["family"] == fam:
            e = items[j]
            if e["body"] is None:
                body.append('<p class="none">not stated</p>')
            else:
                if e.get("label"):
                    body.append('<div class="pb-lab">%s</div>' % esc(e["label"]))
                body.append(tokens_to_html(e["body"]))
            j += 1
        miss = " miss" if all(items[k]["body"] is None for k in range(i, j)) else ""
        rows.append('<div class="pblock%s"><div class="pb-fam">%s</div>'
                    '<div class="pb-body">%s</div></div>'
                    % (miss, esc(fam), "".join(body)))
        i = j
    return "".join(rows)
''')

# =============================================================================
repl_func("workflow_view", '''def timeline_data(tc_recs):
    """Spec 2 runs[].timeline.

    `own_work` is the interval UNION of a lane's calls with every `Agent` span removed.
    Both halves of that are load-bearing. A union because P4's 258 calls sum to 61996 s
    inside a 6717 s union -- durations here must never be added. And `Agent` removed
    because an `Agent` call's span CONTAINS its sub-agent's entire run, so counting it
    would report the orchestrator as busy for the whole wall clock when it was waiting.
    """
    sp = spans(tc_recs)
    lanes = OrderedDict()
    for _tid, s in sp.items():
        a = parse_ts(s["t0"])
        if not a:
            continue
        b = parse_ts(s["t1"]) or a
        lanes.setdefault((s["role"] or "", s["aid"] or ""), []).append(
            (a, b, short(s["tool"]), s["err"]))
    if not lanes:
        return {"wall": None, "wall_s": 0.0, "tool_pct": 0, "bar_floor": None,
                "sub_agents": 0, "lanes": []}
    for v in lanes.values():
        v.sort(key=lambda x: x[0])
    ordered = sorted(lanes.items(), key=lambda kv: min(x[0] for x in kv[1]))
    t0 = min(x[0] for v in lanes.values() for x in v)
    t1 = max(x[1] for v in lanes.values() for x in v)
    wall = max(1e-6, (t1 - t0).total_seconds())

    # Two lanes can carry the same role label: 5 of the 36 runs have one, and they were
    # separable only by a truncated toolu_ id. Number the repeats.
    per_role = Counter(r for (r, _a) in lanes)
    nth = Counter()
    out = []
    for (role, aid), calls in ordered:
        off = [((a - t0).total_seconds(), (b - t0).total_seconds())
               for a, b, _t, _e in calls]
        own_iv = [iv for iv, c in zip(off, calls) if c[2] != "Agent"]
        n_del = sum(1 for c in calls if c[2] == "Agent")
        ls, le = min(s for s, _ in off), max(e for _, e in off)
        bars = []
        for (bs, be), (_a, _b, tool, err) in zip(off, calls):
            bar = {"tool": tool, "dur": fmt_dur(be - bs),
                   "left": round(100.0 * bs / wall, 3),
                   "width": round(max(0.35, 100.0 * (be - bs) / wall), 3)}
            if err:
                bar["err"] = True
            bars.append(bar)
        nth[role] += 1
        label = ROLE_LABEL.get(role, role)
        if per_role[role] > 1:
            label += " (%d of %d)" % (nth[role], per_role[role])
        out.append({
            "role": label, "kind": ROLE_CLASS.get(role, "orc"), "calls": len(calls),
            "own_work": fmt_dur(union_seconds(own_iv)), "span": fmt_dur(le - ls),
            "deleg": n_del, "agent_id": (aid[:14] or None),
            "bars": bars,
            "tally": ", ".join("%d\\u00d7%s" % (c, t) for t, c in
                               Counter(t for _a, _b, t, _e in calls).most_common(4)),
        })
    allv = [((a - t0).total_seconds(), (b - t0).total_seconds())
            for v in lanes.values() for a, b, _t, _e in v]
    return {"wall": fmt_dur(wall), "wall_s": round(wall, 3),
            "tool_pct": int(round(100.0 * union_seconds(allv) / wall)),
            # Bars are clamped to a 0.35% minimum so a short call stays visible. On P2
            # that floor is 22 s and 43 of the 54 bars in the top lane sit on it. The
            # page has to say so rather than let the track imply otherwise.
            "bar_floor": fmt_dur(0.0035 * wall),
            "sub_agents": sum(1 for (r, _a) in lanes if r),
            "lanes": out}


def workflow_view(tl):
    """Render spec 2 runs[].timeline."""
    if not tl["lanes"]:
        return '<p class="none">No execution log for this run.</p>'
    rows = []
    for ln in tl["lanes"]:
        bars = "".join(
            '<span class="bar%s%s" title="%s &mdash; %s%s" '
            'style="left:%.3f%%;width:%.3f%%"></span>'
            % (" err" if b.get("err") else "",
               " deleg" if b["tool"] == "Agent" else "",
               esc(b["tool"]), esc(b["dur"]),
               " (delegated; contains a sub-agent)" if b["tool"] == "Agent" else "",
               b["left"], b["width"])
            for b in ln["bars"])
        deleg_txt = (" &middot; " + str(ln["deleg"]) + " delegated") if ln["deleg"] else ""
        aid_txt = (" &middot; " + esc(ln["agent_id"])) if ln["agent_id"] else ""
        # Every lane opens. The old rule collapsed the orchestrator only when a sub-agent
        # existed, which hid the one lane that holds the delegations, on 6 runs in 36.
        # The track also sits outside <summary>: a click anywhere in a summary toggles the
        # disclosure, so clicking a 3.7 px bar to read its tooltip collapsed the lane.
        rows.append("""
<details class="lane l-%s" open>
  <summary>
    <span class="ln-role">%s</span>
    <span class="ln-meta">%d calls &middot; own work %s%s &middot;
      span %s%s</span>
  </summary>
  <div class="ln-body">
    <div class="ln-track">%s</div>
    <p class="ln-tally">%s</p>
  </div>
</details>""" % (ln["kind"], esc(ln["role"]), ln["calls"], esc(ln["own_work"]),
                 deleg_txt, esc(ln["span"]), aid_txt, bars, esc(ln["tally"])))

    note = ('<p class="wf-note">Wall clock <b>%s</b>. '
            'Tool calls occupy <b>%d%%</b> of it \\u2014 the rest is the model thinking '
            'between calls. Lanes overlap, so these are concurrent tracks, not a sequence: '
            'durations are interval unions and must never be added together. A dashed bar '
            'is a <em>delegation</em> \\u2014 its span contains a sub-agent\\'s entire run, so '
            'it is excluded from the caller\\'s own-work total. '
            'Gridlines mark the quarters of the wall clock and every lane shares that '
            'scale. Any call shorter than <b>%s</b> is drawn at the same minimum width, so '
            'the shortest bars are not to scale against each other \\u2014 hover one for its '
            'real duration.</p>' % (esc(tl["wall"]), tl["tool_pct"], esc(tl["bar_floor"])))
    return note + "".join(rows)
''')

# =============================================================================
repl_func("reasoning_rows", '''def decisions_data(obs, trace_calls, ct_re, plan=""):
    """Spec 2 runs[].decisions -- one entry per recorded call, not per decision.

    `is_decision` is `observation_log.reasoning` being non-empty, which holds for about
    53% of calls. `trace.reasoning_trace` is not an alternative: it is 339 empty strings
    across the 37 traces, which is why it renders as absent rather than as an empty
    section.

    `asked_for` and `returned` are the one exception to "every string here is escaped
    HTML". They are verbatim tool I/O, they carry recorded Python whose `[[` must survive
    byte-exact, and they are never highlighted -- so they ship raw and the renderer must
    set them with textContent. The trim counts say how much was cut; `... trimmed` alone
    did not tell a reviewer whether one word or 40 KB of query conditions was missing.
    """
    out = []
    seen_first = False
    for o in obs:
        r = (o.get("reasoning") or "").strip()
        dup = False
        if r and not seen_first:
            seen_first = True
            dup = _repeats_plan(r, plan)
        step = o.get("step")
        full = {}
        if isinstance(step, int) and 1 <= step <= len(trace_calls):
            full = trace_calls[step - 1] or {}
        args = full.get("full_args")
        args_s = (json.dumps(args, ensure_ascii=False) if args not in (None, {})
                  else str(o.get("args_summary") or ""))
        res_s = str(o.get("result_summary") or "")
        dur = o.get("duration_s")
        out.append({
            "role": ROLE_CLASS.get(o.get("agent_role") or "", "orc"),
            "tool": short(o.get("tool")),
            "step": step,
            "dur": fmt_dur(dur) if isinstance(dur, (int, float)) else None,
            "is_decision": bool(r),
            "why_html": md(r, ct_re) if r else None,
            # 31 of 36 runs paste plan_pre_execution verbatim into the reasoning field of
            # the first call. Block 1 already renders it, so the reviewer read the same
            # ~250 words twice, two screens apart, at the freshest point of the session.
            "dup": dup,
            "ok": o.get("success") is not False,
            "asked_for": args_s[:ARG_CAP],
            "asked_for_trim": max(0, len(args_s) - ARG_CAP),
            "returned": res_s[:RES_CAP],
            "returned_trim": max(0, len(res_s) - RES_CAP),
        })
    return out


def reasoning_rows(decs):
    """Render spec 2 runs[].decisions."""
    def io_cell(txt, trim):
        s = esc(txt)
        if trim:
            s += ('<i class="trim"> \\u2026 %s more characters, trimmed</i>'
                  % format(trim, ","))
        return s

    out = []
    for d in decs:
        dur_txt = ("&middot; " + esc(d["dur"])) if d["dur"] else ""
        fail_txt = ' &middot; <b class="bad">failed</b>' if not d["ok"] else ""
        if not d["is_decision"]:
            why = '<p class="rr-nowhy">No reason recorded for this call.</p>'
        elif d["dup"]:
            why = ('<details class="rr-dup"><summary>This is the plan from block 1, '
                   'repeated word for word. Collapsed so you do not read it twice.'
                   '</summary><div class="rr-why">%s</div></details>'
                   % tokens_to_html(d["why_html"]))
        else:
            why = '<div class="rr-why">%s</div>' % tokens_to_html(d["why_html"])
        out.append("""
<div class="rrow" data-hasr="%d" data-role="%s" data-ok="%d">
  <div class="rr-head">
    <span class="rr-who r-%s">%s</span>
    <span class="rr-tool">%s</span>
    <span class="rr-meta">step %s
      %s%s</span>
  </div>
  %s
  <details class="rr-io"><summary>arguments &amp; result</summary>
    <div class="io"><span class="io-k">asked for</span><code>%s</code></div>
    <div class="io"><span class="io-k">came back</span><code>%s</code></div>
  </details>
</div>""" % (1 if d["is_decision"] else 0, d["role"], 1 if d["ok"] else 0,
             d["role"], esc(ROLE_LABEL_BY_KIND.get(d["role"], d["role"])),
             esc(d["tool"]), esc(str(d["step"])), dur_txt, fail_txt, why,
             io_cell(d["asked_for"], d["asked_for_trim"]),
             io_cell(d["returned"], d["returned_trim"])))
    return "".join(out)
''')

io.open(P, "w", encoding="utf-8").write(src)
print("patch2 applied")
