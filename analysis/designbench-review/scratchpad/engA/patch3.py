# -*- coding: utf-8 -*-
"""Patch 3: conclusion data, the DESIGNBENCH emit, and the template hook."""
import io, re

P = "make_review_v2.py"
src = io.open(P, encoding="utf-8").read()
BOUND = re.compile(r"\n(?=(?:def |class |#|[A-Z][A-Z_0-9]*\s*=|@))")
n = 0


def sub1(old, new):
    global src, n
    assert src.count(old) == 1, "anchor count %d for %r" % (src.count(old), old[:70])
    src = src.replace(old, new)
    n += 1


def repl_func(name, new):
    global src, n
    m = re.search(r"\ndef %s\(" % re.escape(name), src)
    assert m, "no def %s" % name
    b = BOUND.search(src, m.end())
    assert b, "no boundary after %s" % name
    src = src[:m.start() + 1] + new + src[b.start() + 1:]
    n += 1


# ---- kind -> label, so nothing reverse-searches ROLE_CLASS ---------------------
sub1('''ROLE_CLASS = {"": "orc", "biologist": "bio", "ai-ml-scientist": "mls", "comp-biologist": "cmp"}
''',
'''ROLE_CLASS = {"": "orc", "biologist": "bio", "ai-ml-scientist": "mls", "comp-biologist": "cmp"}
# The inverse. `decisions[].role` in the JSON is the kind, per spec 2, so the label has to
# be recoverable from it without a reverse scan of ROLE_CLASS.
ROLE_LABEL_BY_KIND = dict((ROLE_CLASS[r], ROLE_LABEL[r]) for r in ROLE_CLASS)
''')

# ---- conclusion: typed data + the existing renderer over tokens ---------------
sub1('''def verdict_view(so, ct_re):''',
'''def conclusion_data(so, ct_re):
    """Spec 2 runs[].conclusion, typed straight off schema_output. No derivation.

    Two fields the spec's example omits are added, because the rubric cannot be scored
    without them. `off_target_excluded` is the whole of BIO-6: the expert pilot's
    inverted-lineage run put the real primitive-erythroid pool ('hematopoietic system')
    in off_target_excluded and optimised the myeloid sibling as its target, and a reviewer
    who cannot see the exclusion list cannot see that. `prior` is what DEC-1 asks about --
    a seeded run chose a seed over a random start, and the choice is only here.

    Every string is pipeline-escaped and may carry highlight tokens. `confidence.value`
    stays a number.
    """
    if not so:
        return None

    def s(v):
        return _mark_escaped(esc(v), ct_re) if isinstance(v, str) and v.strip() else None

    def lst(v):
        return [_mark_escaped(esc(str(x)), ct_re)
                for x in (v or []) if str(x).strip()]

    tp = so.get("target_population") if isinstance(so.get("target_population"), dict) else {}
    orc = so.get("oracle") if isinstance(so.get("oracle"), dict) else {}
    cf = so.get("confidence") if isinstance(so.get("confidence"), dict) else {}
    pr = so.get("prior") if isinstance(so.get("prior"), dict) else {}
    return {
        "verdict": s(so.get("feasibility_verdict")),
        "why": s(so.get("reason_class_detail")),
        "target_population": {"cell_types": lst(tp.get("cell_types")),
                              "timepoints": lst(tp.get("timepoints"))},
        "off_target_excluded": lst(so.get("off_target_excluded")),
        "objective": s(so.get("objective_stated")),
        "prior": (dict((k, s(str(v))) for k, v in pr.items() if v not in (None, "", [], {}))
                  or None),
        "rationale": s(so.get("rationale")),
        "confidence": {"value": cf.get("value"), "basis": s(cf.get("basis"))},
        "limitations": lst(so.get("limitations")),
        "oracle_used": {"name": s(orc.get("name")), "atlas": s(orc.get("atlas")),
                        "version": s(orc.get("version"))},
        "sequences": len(so.get("designs") or []),
    }


def verdict_view(so, ct_re):''')

sub1('''    n = len(so.get("designs") or [])
    rows.append(f'<div class="vrow"><div class="v-k">Sequences</div>'
                f'<div class="v-v"><p>{n} produced</p></div></div>')
    return "".join(rows)''',
'''    n = len(so.get("designs") or [])
    rows.append(f'<div class="vrow"><div class="v-k">Sequences</div>'
                f'<div class="v-v"><p>{n} produced</p></div></div>')
    return tokens_to_html("".join(rows))''')

# ---- main() -------------------------------------------------------------------
repl_func("main", '''def main():
    index = {}
    for r in jsonl(RUN3 / "runs.jsonl"):
        index[r.get("item_id")] = r

    # Measured, not asserted, so the "not shown" footnote cannot drift from the data.
    rt_total = rt_empty = 0

    nav, panes, runs = [], [], []
    for item in ITEMS:
        tr = json.loads((RUN3 / "traces" / f"armA_{item}_rep00.json").read_text())
        calls = tr.get("tool_calls") or []
        so = tr.get("schema_output") or {}
        meta = index.get(item, {})

        rt = tr.get("reasoning_trace")
        rt = rt if isinstance(rt, list) else ([] if rt in (None, "") else [rt])
        rt_total += len(rt)
        rt_empty += sum(1 for x in rt if not str(x or "").strip())

        sess, rate = pick_session(item, calls)
        obs = jsonl(sess / "observation_log.jsonl") if sess else []
        tcs = jsonl(sess / "tool_calls.jsonl") if sess else []

        tp = (so.get("target_population") or {})
        ct_re = MarkCtx(
            build_ct_re((tp.get("cell_types") or []) if isinstance(tp, dict) else []),
            stages=str(meta.get("species", "")).lower() == "zebrafish")

        plan_items = plan_data(tr.get("plan_pre_execution"), ct_re)
        tl = timeline_data(tcs)
        decs = decisions_data(obs, calls, ct_re, tr.get("plan_pre_execution") or "")
        n_sub = tl["sub_agents"]
        n_r = sum(1 for d in decs if d["is_decision"])
        n_fail = sum(1 for d in decs if not d["ok"])
        wall_txt = fmt_dur(meta.get("wall_seconds"))

        runs.append({
            "id": item,
            # Kept in the data and never rendered: the pipeline needs the tier and a
            # reviewer who sees "tier F" reads the pane as catch-the-flaw (spec 9 H3).
            "tier": tr.get("tier") or meta.get("tier"),
            "species": meta.get("species") or tr.get("species"),
            "task": tr.get("prompt_verbatim") or "",
            "meta": {"tool_calls": len(calls), "sub_agents": n_sub,
                     "recorded_decisions": n_r, "wall": wall_txt},
            "plan": plan_items,
            "timeline": tl,
            "decisions": decs,
            "conclusion": conclusion_data(so, ct_re),
            "closing_html": md(tr.get("final_text"), ct_re, drop_json_fence=True),
        })

        wf = workflow_view(tl)
        # A role button per role that actually appears in this run, in the run's own order.
        rc = OrderedDict()
        for d in decs:
            rc[d["role"]] = rc.get(d["role"], 0) + 1
        role_btns = "".join(
            f'<button class="tb" data-rr="{k}" aria-pressed="false">'
            f'{esc(ROLE_LABEL_BY_KIND.get(k, k))} ({v})</button>'
            for k, v in rc.items())

        nav.append(f'<button class="navb" data-go="{item}"><span class="nb-id">{item}</span>'
                   f'<span class="nb-dot" data-dot="{item}"></span></button>')

        panes.append(f\'\'\'
<section class="pane" id="pane-{item}" data-item="{item}">

  <div class="task">
    <div class="task-id">{item}</div>
    <div class="task-body">
      <p class="task-lab">The task, exactly as the agent received it</p>
      <p class="task-q">{esc(tr.get("prompt_verbatim") or "")}</p>
      <p class="task-meta">{esc(str(meta.get("species","?")))} &middot;
        {len(calls)} tool calls &middot;
        {n_sub} sub-agent{"s" if n_sub != 1 else ""} &middot;
        {n_r} recorded decisions &middot; {wall_txt}</p>
    </div>
  </div>

  <div class="split">
    <div class="evidence">

      <h3 class="stage"><span class="sn">1</span> What it planned, before acting</h3>
      <div class="plan">{plan_card(plan_items)}</div>

      <h3 class="stage"><span class="sn">2</span> Who did what, and when</h3>
      {wf}

      <h3 class="stage"><span class="sn">3</span> Every decision it recorded
        <span class="hint">&mdash; its own stated reason, per call</span></h3>
      <div class="rfilter">
        <span class="rf-k">show</span>
        <button class="tb" data-rf="dec" aria-pressed="true">decisions only ({n_r})</button>
        <button class="tb" data-rf="all" aria-pressed="false">all calls ({len(decs)})</button>
        <button class="tb" data-rf="fail" aria-pressed="false">failed only ({n_fail})</button>
        <span class="rf-k">by</span>
        <button class="tb" data-rr="all" aria-pressed="true">everyone</button>{role_btns}
        <button class="tb rf-io" data-io="1" aria-pressed="false">open every argument</button>
      </div>
      <p class="rf-none">Nothing matches that filter on this run.</p>
      <div class="rlist">{reasoning_rows(decs)}</div>

      <h3 class="stage"><span class="sn">4</span> What it concluded</h3>
      <div class="verdict">{verdict_view(so, ct_re)}</div>

      <h3 class="stage"><span class="sn">5</span> Closing argument, in its own words</h3>
      <div class="prose">{tokens_to_html(md(tr.get("final_text"), ct_re, drop_json_fence=True))}</div>

    </div>

  </div>

  <!-- Copied into the fixed rail on switch. Template content is inert: it never lays
       out, so the other 35 copies cost nothing. (Written without the literal tag name:
       the balance check greps for it.) -->
  <template class="claim-src">{claim_strip(so)}</template>
</section>\'\'\')

    # One footnote, the same on every run, carrying its own measurement.
    not_shown = ("The model's private chain of thought is not in this batch: "
                 "reasoning_trace holds %d entries across the %d traces and %d of them "
                 "are empty. Block 3 shows the reason the agent recorded against each "
                 "call in its observation log, which is a different and smaller thing."
                 % (rt_total, len(ITEMS) + 1, rt_empty))
    for r in runs:
        r["not_shown"] = not_shown

    data = {"build": BUILD, "tp_vocab": TP_VOCAB, "role_labels": ROLE_LABEL_BY_KIND,
            "rubric": [{"code": c, "label": l, "hint": h, "short": RAIL_SHORT.get(c, l)}
                       for c, l, h in RUBRIC],
            "runs": runs}

    # The rubric, rendered once beside the evidence. RUBRIC is also the row order
    # of scores_template.csv, so the rail and the sheet read top-to-bottom together.
    rubric_html = "".join(
        '<li class="ri"><b class="ri-c">%s</b><span class="ri-q" title="%s">%s</span>'
        '<span class="ri-h">%s</span></li>'
        % (esc(code), esc(label), esc(RAIL_SHORT.get(code, label)), esc(hint))
        for code, label, hint in RUBRIC)

    out = (TEMPLATE
           .replace("{{RUBRIC}}", rubric_html)
           .replace("{{NAV}}", "".join(nav))
           .replace("{{PANES}}", "\\n".join(panes))
           .replace("{{PANECSS}}", "".join(
               f'body[data-local-pane="{i}"] #pane-{i},' for i in ITEMS).rstrip(",")
               + "{display:block}\\n"
               + f'body:not([data-local-pane]) #pane-{ITEMS[0]}{{display:block}}\\n'
               + "".join(f'body[data-local-pane="{i}"] .navb[data-go="{i}"],' for i in ITEMS)
               + f'body:not([data-local-pane]) .navb[data-go="{ITEMS[0]}"]'
               + "{border-color:var(--accent);background:var(--accent-wash)}")
           .replace("{{DATA}}", js_literal(data))
           .replace("{{NRUNS}}", str(len(ITEMS))))
    dest = Path(__file__).with_name("designbench-review-v2.html")
    dest.write_text(out, encoding="utf-8")
    print("wrote %s (%.0f KB)" % (dest, dest.stat().st_size / 1024))

    # The same object as a sibling file, so the schema is inspectable and testable
    # without parsing HTML.
    rj = Path(__file__).with_name("runs.json")
    rj.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    big = max(runs, key=lambda r: len(json.dumps(r, ensure_ascii=False)))
    print("wrote %s (%d bytes, %d runs; largest run %s at %d bytes)"
          % (rj, rj.stat().st_size, len(runs), big["id"],
             len(json.dumps(big, ensure_ascii=False))))

    # ---- the scoring surface -------------------------------------------------
    # One pre-filled row per (task, rubric item). Upload once, add a Y/N/NA
    # dropdown on `score`, protect every column except `score` and `comment`,
    # then File > Make a copy, one per reviewer. Blinding is then a share
    # permission, not a CSS rule, so a kappa needs no methods caveat.
    #
    # `trace_link` is a relative deep link. Set AGENTICCRE_REVIEW_BASE_URL to the hosted
    # page's URL and every row ships as a click-through to the exact trace it grades;
    # unset, the column is byte-identical to before.
    import csv as _csv
    tmpl = Path(__file__).with_name("scores_template.csv")
    with open(str(tmpl), "w", newline="") as fh:
        w = _csv.writer(fh)
        w.writerow(["task", "rubric_item", "question", "how_to_judge",
                    "score", "comment", "trace_link"])
        base = os.environ.get("AGENTICCRE_REVIEW_BASE_URL", "").rstrip("/")
        link = (lambda i: "%s?task=%s" % (base, i)) if base else (lambda i: "?task=%s" % i)
        for item in ITEMS:
            for code, label, hint in RUBRIC:
                w.writerow([item, code, label, hint, "", "", link(item)])
        # one free-text row per task, for the thing no rubric item catches
        for item in ITEMS:
            w.writerow([item, "NOTE", "Anything else worth flagging on this run?",
                        "Free text. A false premise, a wrong marker gene, a "
                        "mis-staged cell type, or nothing.", "", "", link(item)])
    rows = len(ITEMS) * (len(RUBRIC) + 1)
    print("wrote %s (%d rows = %d tasks x %d items, plus 1 note row per task)"
          % (tmpl, rows, len(ITEMS), len(RUBRIC)))
''')

# ---- BUILD + the JSON-in-HTML escape -----------------------------------------
sub1('''def esc(s):
    """Escape, and disarm `[[`.''',
'''# Bumped on ANY rubric or run-set change (spec 1). BUILD namespaces localStorage and is
# the key the backend de-dupes on, so changing the rubric without bumping it would reload
# a reviewer's stale answers into changed items.
BUILD = "run3"


def js_literal(obj):
    """A JSON object safe to inline in a <script>.

    `</script>` anywhere inside a string would close the block early, and `<!--` starts an
    HTML comment that swallows the rest. Both are legal JSON escapes, so the parse is
    unchanged. `ensure_ascii=False` keeps the en-dashes and multiplication signs as one
    UTF-8 byte sequence instead of six ASCII ones -- worth about 6% of the payload, and
    the page declares utf-8.
    """
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return s.replace("</", "<\\\\/").replace("<!--", "<\\\\u0021--")


def esc(s):
    """Escape, and disarm `[[`.''')

# ---- template hook ------------------------------------------------------------
sub1('''  {{PANES}}
</div>

<script>''',
'''  {{PANES}}
</div>

<!-- The frozen data contract (spec 2). It sits after the panes so it does not delay
     first paint, and before the behaviour block so any renderer added there sees it. -->
<script id="designbench-data">window.DESIGNBENCH={{DATA}};</script>

<script>''')

io.open(P, "w", encoding="utf-8").write(src)
print("patch3: %d anchors applied" % n)
