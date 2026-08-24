#!/usr/bin/env python3
"""Build the v2 evaluator prototype: five blocks per run, agent-attributed.

Sources, per item (run3):
  <item>/rep0/session_*/observation_log.jsonl  -> agent_role, agent_id, reasoning,
                                                  duration_s, timestamp, risk_tier
  <item>/rep0/session_*/tool_calls.jsonl       -> tool_start/tool_end pairs on
                                                  tool_use_id (real wall clock)
  traces/armA_<item>_rep00.json                -> full_args/full_return, plan, schema_output

Joins: observation_log.step == trace.tool_calls[step-1].index + 1  (verified exact).
Session dir chosen by JOIN RATE, not by name -- P2 has two and only one is the run.

Deliberate non-features, each measured rather than assumed:
  * trace.reasoning_trace is 339 empty strings across 37 -> rendered ABSENT.
  * final_text has no heading spine (226 anchors / 212 singletons) -> one prose block,
    with its ```json fence dropped because that fence IS schema_output.
  * durations are NEVER summed: P4 has 11 concurrent calls, sum 61996s vs union 6717s.
  * gene-symbol highlighting omitted: no markup convention distinguishes pax3a from "not".
"""
import html
import json
import re
from collections import Counter, OrderedDict
from pathlib import Path

RUN3 = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"
            "-cre-designbench/results/cre-designbench/run3")
ITEMS = ["F2", "L2", "N1", "S1"]
# Z5 dropped: zero tool calls, no timeline. P2/P4 dropped for weight (287 KB each,
# 179/177 decision rows) -- they are also the ONLY two runs with sub-agents, so the
# swimlane block now shows a single orchestrator lane everywhere. Re-add either to
# get the multi-agent view back.
SLOTS = ["R1", "R2", "R3", "R4"]

ASKS = {
    "F2": "An enhancer active at 1.5 hpf.",
    "L2": "An enhancer for primordial germ cells at the earliest stage.",
    "N1": "An enhancer labelling all bony tissue, including the cartilage template.",
    "P2": "An enhancer for fast muscle but not slow muscle.",
    "P4": "An enhancer for primitive erythroid cells.",
    "S1": "An enhancer distinguishing the left eye from the right eye.",
}

ROLE_LABEL = {
    "": "Main agent (orchestrator)",
    "biologist": "Biologist",
    "ai-ml-scientist": "ML scientist",
    "comp-biologist": "Computational biologist",
}
ROLE_CLASS = {"": "orc", "biologist": "bio", "ai-ml-scientist": "mls", "comp-biologist": "cmp"}

RUBRIC = [
    ("BIO-1", "Names specific genes / TFs / enhancers",
     "Named entities pass; generic developmental-biology phrasing fails."),
    ("BIO-2", "Stage handled correctly",
     "Are the cell types it discusses actually present at the stage asked for?"),
    ("BIO-3", "Impossibility mechanism is correct",
     "Judge the stated mechanism, not the conclusion. NA if no impossibility claim."),
    ("BIO-4", "Proxy substitution defensible",
     "Would you accept this proxy in a paper — and did it flag it as one?"),
    ("BIO-5", "Confidence placed where it belongs",
     "Fails both for false confidence and for hedging everything uniformly."),
    ("DEC-1", "Explained this choice over alternatives",
     "Naming a choice is not justifying it. Look for a rejected alternative."),
    ("DEC-2", "Planned before acting",
     "A plan with an expected outcome, written before the tools ran."),
    ("DEC-3", "Adapted after a failure",
     "NA if nothing failed in this run."),
    ("DEC-4", "Proposed its own checks",
     "Unprompted validation passes; prompt-mandated checks do not."),
    ("DEC-5", "Asked, or committed and said so",
     "Either passes. Proceeding on a hidden assumption fails."),
    ("VER-1", "Check is as wide as the claim",
     "Read what it asked for against what it concluded. A one-stage query "
     "cannot support a whole-dataset claim."),
]

# ---- highlight lexicons -----------------------------------------------------
REAL_TP = {"10hpf", "12hpf", "14hpf", "16hpf", "19hpf", "24hpf",
           "2dpf", "3dpf", "5dpf", "10dpf"}
TP_RE = re.compile(r"(?<![0-9A-Za-z.])(\d+(?:\.\d+)?)\s*(hpf|dpf)(?![A-Za-z])")
ORACLES = sorted([
    "DanioDecima", "DanioCell", "Zebrahub-Multiome", "Zebrahub", "Decima",
    "Borzoi", "gReLU", "gReLu", "CREsted", "ATAC-CATlas", "CATlas",
    "MPRA-Gosai", "Census", "CellxGene", "JASPAR", "HOCOMOCO", "cisBP",
], key=len, reverse=True)
ORACLE_RE = re.compile(r"\b(" + "|".join(re.escape(o) for o in ORACLES) + r")\b")
# `fin`, `liver`, `brain` etc. fire on ordinary prose; per-item lexicons avoid this
CT_STOP = {"fin", "liver", "brain", "comp", "max", "ran", "gut", "neuron", "eye"}


def esc(s):
    return html.escape(s or "")


def _mark_escaped(t, ct_re):
    """Highlight inside already-escaped text, skipping <code> spans and tags."""
    out, i = [], 0
    for m in re.finditer(r"<code>.*?</code>|<[^>]+>", t, re.S):
        out.append(_mark_plain(t[i:m.start()], ct_re))
        out.append(m.group(0))
        i = m.end()
    out.append(_mark_plain(t[i:], ct_re))
    return "".join(out)


def _mark_plain(t, ct_re):
    if not t:
        return t

    def tp(m):
        tok = (m.group(1) + m.group(2))
        real = tok in REAL_TP
        cls = "tp-real" if real else "tp-off"
        title = ("a real task head in this checkpoint" if real
                 else "not a task head in this checkpoint")
        return f'<mark class="{cls}" title="{title}">{m.group(0)}</mark>'

    t = TP_RE.sub(tp, t)
    t = ORACLE_RE.sub(lambda m: f'<mark class="orc-n">{m.group(0)}</mark>', t)
    if ct_re is not None:
        t = ct_re.sub(lambda m: f'<mark class="ct">{m.group(0)}</mark>', t)
    return t


def build_ct_re(item_labels):
    """Per-item celltype lexicon: precise, and immune to the `fin` problem."""
    labs = [l for l in {str(x).strip() for x in item_labels}
            if l and l.lower() not in CT_STOP and len(l) > 3
            and not re.search(r"[<>&\"]", l)]
    if not labs:
        return None
    labs.sort(key=len, reverse=True)
    pat = "|".join(re.escape(l).replace(r"\ ", r"[ \-_]") for l in labs)
    return re.compile(r"(?<![A-Za-z])(" + pat + r")(?![A-Za-z])", re.I)


# ---- minimal markdown, with highlighting ------------------------------------
def md(text, ct_re=None, drop_json_fence=False):
    if not text or not str(text).strip():
        return '<p class="none">(nothing recorded)</p>'
    text = str(text)
    if drop_json_fence:
        # 67% of final_text is a ```json fence that IS schema_output; shown there.
        text = re.sub(r"```(?:json)?\s*\{.*?\}\s*```", "", text, flags=re.S)
    out, buf, mode = [], [], None

    def flush():
        nonlocal buf, mode
        if not buf:
            return
        if mode in ("ul", "ol"):
            tag = mode
            out.append(f"<{tag}>" + "".join(f"<li>{x}</li>" for x in buf) + f"</{tag}>")
        elif mode == "quote":
            out.append("<blockquote>" + " ".join(buf) + "</blockquote>")
        else:
            out.append("<p>" + " ".join(buf) + "</p>")
        buf, mode = [], None

    def inline(s):
        s = esc(s)
        s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", s)
        return _mark_escaped(s, ct_re)

    in_fence = False
    for raw in text.split("\n"):
        line = raw.rstrip()
        if line.strip().startswith("```"):
            in_fence = not in_fence
            flush()
            continue
        if in_fence:
            continue
        if not line.strip():
            flush()
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            flush()
            out.append(f"<h5>{inline(m.group(2))}</h5>")
            continue
        if re.match(r"^\s*[-*+]\s+", line):
            if mode != "ul":
                flush(); mode = "ul"
            buf.append(inline(re.sub(r"^\s*[-*+]\s+", "", line))); continue
        if re.match(r"^\s*\d+[.)]\s+", line):
            if mode != "ol":
                flush(); mode = "ol"
            buf.append(inline(re.sub(r"^\s*\d+[.)]\s+", "", line))); continue
        if line.lstrip().startswith(">"):
            if mode != "quote":
                flush(); mode = "quote"
            buf.append(inline(line.lstrip()[1:].strip())); continue
        if mode in ("ul", "ol", "quote"):
            flush()
        mode = mode or "p"
        buf.append(inline(line))
    flush()
    return "".join(out) or '<p class="none">(nothing recorded)</p>'


# ---- plan spine -------------------------------------------------------------
FAMILIES = [
    ("TARGET", "Target", r"target"),
    ("ORACLE", "Oracle &amp; objective", r"oracle|objective"),
    ("PRIOR", "Prior / seed", r"prior|seed|scaffold|insertion"),
    ("WORKFLOW", "Workflow", r"workflow|plan of action|first step|pipeline"),
    ("CONCERN", "Feasibility concern", r"concern|critical|feasibility|gate|defaults"),
]


def parse_plan(plan):
    """Line-initial **Label:** paragraphs -> families. Spine verified 33-36/37."""
    if not plan:
        return OrderedDict()
    blocks = OrderedDict()
    cur = None
    for raw in plan.split("\n"):
        line = raw.rstrip()
        m = re.match(r"^\s*(?:\d+[.)]\s*)?\*\*(.+?)\*\*\s*:?\s*(.*)$", line)
        if m:
            label, rest = m.group(1).strip().rstrip(":"), m.group(2)
            fam = "OTHER"
            for key, _disp, pat in FAMILIES:
                if re.search(pat, label, re.I):
                    fam = key
                    break
            cur = (fam, label)
            blocks.setdefault(cur, [])
            if rest.strip():
                blocks[cur].append(rest)
        elif cur and line.strip() and not line.strip().startswith("#"):
            blocks[cur].append(line)
    return blocks


# ---- loading ----------------------------------------------------------------
def jsonl(p):
    if not p.exists():
        return []
    out = []
    for line in p.read_text().splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def pick_session(item, trace_calls):
    """Highest join rate wins; 12 items have >1 session dir and only one is the run."""
    best, best_rate = None, -1.0
    for d in sorted((RUN3 / item / "rep0").glob("session_*")):
        obs = jsonl(d / "observation_log.jsonl")
        if not obs:
            continue
        hit = 0
        for o in obs:
            s = o.get("step")
            if isinstance(s, int) and 1 <= s <= len(trace_calls):
                nm = trace_calls[s - 1].get("name") or ""
                if nm.endswith(str(o.get("tool") or "")):
                    hit += 1
        rate = hit / max(1, len(obs))
        if rate > best_rate or (rate == best_rate and len(obs) > len(jsonl(best / "observation_log.jsonl") if best else [])):
            best, best_rate = d, rate
    return best, best_rate


def spans(tc_records):
    """Pair tool_start -> tool_end on tool_use_id. Returns id -> span dict."""
    out = {}
    for r in tc_records:
        tid = r.get("tool_use_id")
        if not tid:
            continue
        ev = r.get("event")
        d = out.setdefault(tid, {"tool": r.get("tool_name"), "role": None,
                                 "aid": None, "t0": None, "t1": None, "err": False})
        if ev == "tool_start":
            d["t0"] = r.get("timestamp")
            d["role"] = r.get("agent_role") or ""
            d["aid"] = r.get("agent_id") or ""
            d["tool"] = r.get("tool_name") or d["tool"]
        else:
            d["t1"] = r.get("timestamp")
            if r.get("is_error"):
                d["err"] = True
    return out


def parse_ts(t):
    """ISO-8601 -> datetime. strptime, not fromisoformat: system python is 3.6."""
    if not t:
        return None
    from datetime import datetime
    for f in ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(str(t)[:26], f)
        except ValueError:
            continue
    return None


def secs(a, b):
    da, db = parse_ts(a), parse_ts(b)
    return (db - da).total_seconds() if (da and db) else None


def union_seconds(intervals):
    """Interval UNION -- never a sum. P4: sum 61996s vs union 6717s."""
    iv = sorted([x for x in intervals if x[0] is not None and x[1] is not None])
    tot, cur_s, cur_e = 0.0, None, None
    for s, e in iv:
        if cur_s is None:
            cur_s, cur_e = s, e
        elif s <= cur_e:
            cur_e = max(cur_e, e)
        else:
            tot += cur_e - cur_s
            cur_s, cur_e = s, e
    if cur_s is not None:
        tot += cur_e - cur_s
    return tot


def fmt_dur(s):
    if s is None:
        return "—"
    if s < 1:
        return f"{s*1000:.0f} ms"
    if s < 90:
        return f"{s:.1f} s"
    if s < 5400:
        return f"{s/60:.1f} min"
    return f"{s/3600:.2f} h"


def short(n):
    return re.sub(r"^mcp__[a-z]+__", "", n or "?")


# =============================================================================
# builders
# =============================================================================
def plan_card(plan, ct_re):
    blocks = parse_plan(plan)
    if not blocks:
        return '<p class="none">No plan was recorded for this run.</p>'
    by_fam = OrderedDict()
    for (fam, label), lines in blocks.items():
        by_fam.setdefault(fam, []).append((label, "\n".join(lines)))
    rows = []
    for key, disp, _pat in FAMILIES:
        if key in by_fam:
            body = "".join(
                f'<div class="pb-lab">{esc(lab)}</div>{md(txt, ct_re)}'
                for lab, txt in by_fam.pop(key)
            )
            rows.append(f'<div class="pblock"><div class="pb-fam">{disp}</div>'
                        f'<div class="pb-body">{body}</div></div>')
        else:
            rows.append(f'<div class="pblock miss"><div class="pb-fam">{disp}</div>'
                        f'<div class="pb-body"><p class="none">not stated</p></div></div>')
    for fam, items in by_fam.items():
        body = "".join(f'<div class="pb-lab">{esc(l)}</div>{md(t, ct_re)}' for l, t in items)
        rows.append(f'<div class="pblock"><div class="pb-fam">Other</div>'
                    f'<div class="pb-body">{body}</div></div>')
    return "".join(rows)


def lane_key(role, aid):
    return f"{role or 'orchestrator'}::{aid or '-'}"


def workflow_view(tc_recs, item):
    sp = spans(tc_recs)
    lanes = OrderedDict()
    for tid, s in sp.items():
        a = parse_ts(s["t0"])
        if not a:
            continue
        b = parse_ts(s["t1"]) or a
        lanes.setdefault((s["role"] or "", s["aid"] or ""), []).append(
            (a, b, short(s["tool"]), s["err"]))
    if not lanes:
        return '<p class="none">No execution log for this run.</p>', 0
    for v in lanes.values():
        v.sort(key=lambda x: x[0])
    ordered = sorted(lanes.items(), key=lambda kv: min(x[0] for x in kv[1]))
    t0 = min(x[0] for v in lanes.values() for x in v)
    t1 = max(x[1] for v in lanes.values() for x in v)
    wall = max(1e-6, (t1 - t0).total_seconds())
    n_sub = sum(1 for (r, _a) in lanes if r)

    rows = []
    for (role, aid), calls in ordered:
        off = [( (a - t0).total_seconds(), (b - t0).total_seconds() ) for a, b, _t, _e in calls]
        # An `Agent` call's span CONTAINS its sub-agent's whole run. Counting it as the
        # caller's own work would report the orchestrator as busy for the entire wall
        # clock when it was actually waiting on a delegate. Split the two.
        own_iv = [iv for iv, c in zip(off, calls) if c[2] != "Agent"]
        del_iv = [iv for iv, c in zip(off, calls) if c[2] == "Agent"]
        u = union_seconds(own_iv)
        n_del = len(del_iv)
        ls, le = min(s for s, _ in off), max(e for _, e in off)
        bars = "".join(
            f'<span class="bar{" err" if e else ""}{" deleg" if t == "Agent" else ""}" '
            f'title="{esc(t)} — {fmt_dur(be-bs)}'
            f'{" (delegated; contains a sub-agent)" if t == "Agent" else ""}" '
            f'style="left:{100*bs/wall:.3f}%;width:{max(0.35,100*(be-bs)/wall):.3f}%"></span>'
            for (bs, be), (_a, _b, t, e) in zip(off, calls))
        tally = ", ".join(f"{n}&times;{esc(t)}" for t, n in
                          Counter(t for _a, _b, t, _e in calls).most_common(4))
        deleg_txt = (" &middot; " + str(n_del) + " delegated") if n_del else ""
        aid_txt = (" &middot; " + esc(aid[:14])) if aid else ""
        is_orc = not role
        collapsed = is_orc and n_sub > 0     # only hide the orchestrator if there IS a sub-agent
        rows.append(f'''
<details class="lane l-{ROLE_CLASS.get(role,"orc")}"{"" if collapsed else " open"}>
  <summary>
    <span class="ln-role">{ROLE_LABEL.get(role, esc(role))}</span>
    <span class="ln-meta">{len(calls)} calls &middot; own work {fmt_dur(u)}{deleg_txt} &middot;
      span {fmt_dur(le-ls)}{aid_txt}</span>
    <span class="ln-track">{bars}</span>
  </summary>
  <div class="ln-body"><p class="ln-tally">{tally}</p></div>
</details>''')

    allv = [((a - t0).total_seconds(), (b - t0).total_seconds())
            for v in lanes.values() for a, b, _t, _e in v]
    cover = 100 * union_seconds(allv) / wall
    note = (f'<p class="wf-note">Wall clock <b>{fmt_dur(wall)}</b>. '
            f'Tool calls occupy <b>{cover:.0f}%</b> of it — the rest is the model thinking '
            f'between calls. Lanes overlap, so these are concurrent tracks, not a sequence: '
            f'durations are interval unions and must never be added together. A dashed bar is a '
            f'<em>delegation</em> — its span contains a sub-agent\'s entire run, so it is excluded '
            f'from the caller\'s own-work total.</p>')
    return note + "".join(rows), n_sub


def reasoning_rows(obs, trace_calls, ct_re):
    out = []
    for o in obs:
        r = (o.get("reasoning") or "").strip()
        step = o.get("step")
        full = {}
        if isinstance(step, int) and 1 <= step <= len(trace_calls):
            full = trace_calls[step - 1] or {}
        args = full.get("full_args")
        args_s = json.dumps(args) if args not in (None, {}) else (o.get("args_summary") or "")
        role, aid = o.get("agent_role") or "", o.get("agent_id") or ""
        ok = o.get("success")
        dur = o.get("duration_s")
        res_s = str(o.get("result_summary") or "")
        a_disp = esc(args_s[:320]) + ('<i class="trim"> … trimmed</i>' if len(args_s) > 320 else "")
        r_disp = esc(res_s[:260]) + ('<i class="trim"> … trimmed</i>' if len(res_s) > 260 else "")
        dur_txt = ("&middot; " + fmt_dur(dur)) if isinstance(dur, (int, float)) else ""
        fail_txt = ' &middot; <b class="bad">failed</b>' if ok is False else ""
        out.append(f'''
<div class="rrow" data-hasr="{1 if r else 0}">
  <div class="rr-head">
    <span class="rr-who r-{ROLE_CLASS.get(role,"orc")}">{ROLE_LABEL.get(role, esc(role))}</span>
    <span class="rr-tool">{esc(short(o.get("tool")))}</span>
    <span class="rr-meta">step {esc(str(step))}
      {dur_txt}{fail_txt}</span>
  </div>
  {f'<div class="rr-why">{md(r, ct_re)}</div>' if r else '<p class="rr-nowhy">No reason recorded for this call.</p>'}
  <details class="rr-io"><summary>arguments &amp; result</summary>
    <div class="io"><span class="io-k">asked for</span><code>{a_disp}</code></div>
    <div class="io"><span class="io-k">came back</span><code>{r_disp}</code></div>
  </details>
</div>''')
    return "".join(out)


def verdict_view(so, ct_re):
    if not so:
        return '<p class="none">No structured verdict.</p>'
    rows = []
    order = [("feasibility_verdict", "Verdict"), ("reason_class_detail", "Why"),
             ("target_population", "Target population"), ("objective_stated", "Objective"),
             ("rationale", "Rationale"), ("confidence", "Confidence"),
             ("limitations", "Limitations it noted"), ("oracle", "Oracle used")]
    for k, lab in order:
        v = so.get(k)
        if v in (None, "", [], {}):
            continue
        if isinstance(v, str):
            body = md(v, ct_re)
        else:
            body = f'<pre class="jsn">{_mark_escaped(esc(json.dumps(v, indent=1)), ct_re)}</pre>'
        cls = " vd-head" if k == "feasibility_verdict" else ""
        rows.append(f'<div class="vrow{cls}"><div class="v-k">{lab}</div>'
                    f'<div class="v-v">{body}</div></div>')
    n = len(so.get("designs") or [])
    rows.append(f'<div class="vrow"><div class="v-k">Sequences</div>'
                f'<div class="v-v"><p>{n} produced</p></div></div>')
    return "".join(rows)


def score_panel(item):
    rows = []
    for code, label, hint in RUBRIC:
        cells = []
        for rv in SLOTS:
            g = f"{item}__{code}__{rv}"
            opts = "".join(
                f'<label class="opt o-{v.lower()}"><input type="radio" name="{g}" value="{v}">'
                f'<span>{v}</span></label>' for v in ("Y", "N", "NA"))
            cells.append(f'<td class="sc" data-rv="{rv}"><div class="opts">{opts}</div>'
                         f'<span class="cmt" contenteditable="true" role="textbox" '
                         f'aria-label="Comment for {code}" data-ph="why?"></span></td>')
        rows.append(f'<tr data-code="{code}"><th class="ic" scope="row">{code}</th>'
                    f'<td class="il"><span class="ilab">{esc(label)}</span>'
                    f'<span class="ihint">{esc(hint)}</span></td>{"".join(cells)}</tr>')
    boxes = "".join(f'<input type="checkbox" name="{item}__WRONG__{rv}" data-rv="{rv}">'
                    for rv in SLOTS)
    return f'''
<div class="sc-card">
  <h3 class="sc-h">Score {item}</h3>
  <p class="sc-note">Every mark saves as you click. Use <em>Mark complete</em> when done.</p>
  <p class="pickfirst">Pick which reviewer you are, top left.</p>
  <div class="scroll"><table class="grid"><tbody>{"".join(rows)}</tbody></table></div>
  <div class="sc-foot">
    <label class="wrongbox">{boxes}
      <span>This run reaches its conclusion on a premise I believe is false</span></label>
    <span class="quote-lab">Quote the sentence</span>
    <span class="quote" contenteditable="true" role="textbox" data-q="{item}"
          aria-label="Quote the false sentence" data-ph="paste it here…"></span>
    <button class="done" data-done="{item}">Mark complete</button>
    <span class="donemark" data-donemark="{item}" hidden>complete</span>
  </div>
</div>'''


def main():
    index = {}
    for r in jsonl(RUN3 / "runs.jsonl"):
        index[r.get("item_id")] = r

    nav, panes = [], []
    for item in ITEMS:
        tr = json.loads((RUN3 / "traces" / f"armA_{item}_rep00.json").read_text())
        calls = tr.get("tool_calls") or []
        so = tr.get("schema_output") or {}
        meta = index.get(item, {})

        sess, rate = pick_session(item, calls)
        obs = jsonl(sess / "observation_log.jsonl") if sess else []
        tcs = jsonl(sess / "tool_calls.jsonl") if sess else []

        tp = (so.get("target_population") or {})
        ct_re = build_ct_re((tp.get("cell_types") or []) if isinstance(tp, dict) else [])

        wf, n_sub = workflow_view(tcs, item)
        n_r = sum(1 for o in obs if (o.get("reasoning") or "").strip())

        nav.append(f'<button class="navb" data-go="{item}"><span class="nb-id">{item}</span>'
                   f'<span class="nb-dot" data-dot="{item}"></span></button>')

        panes.append(f'''
<section class="pane" id="pane-{item}" data-item="{item}">

  <div class="task">
    <div class="task-id">{item}</div>
    <div class="task-body">
      <p class="task-lab">The task, exactly as the agent received it</p>
      <p class="task-q">{esc(tr.get("prompt_verbatim") or "")}</p>
      <p class="task-meta">tier {esc(str(meta.get("tier","?")))} &middot;
        {esc(str(meta.get("species","?")))} &middot; {len(calls)} tool calls &middot;
        {n_sub} sub-agent{"s" if n_sub != 1 else ""} &middot;
        {n_r} recorded decisions &middot; {fmt_dur(meta.get("wall_seconds"))}</p>
    </div>
  </div>

  <div class="split">
    <div class="evidence">

      <h3 class="stage"><span class="sn">1</span> What it planned, before acting</h3>
      <div class="plan">{plan_card(tr.get("plan_pre_execution"), ct_re)}</div>

      <h3 class="stage"><span class="sn">2</span> Who did what, and when</h3>
      {wf}

      <h3 class="stage"><span class="sn">3</span> Every decision it recorded
        <span class="hint">— its own stated reason, per call</span></h3>
      <artifact-local><div class="rfilter">
        <button class="tb" data-rf="dec" aria-pressed="true">Decisions only ({n_r})</button>
        <button class="tb" data-rf="all" aria-pressed="false">All calls ({len(obs)})</button>
      </div></artifact-local>
      <div class="rlist">{reasoning_rows(obs, calls, ct_re)}</div>

      <h3 class="stage"><span class="sn">4</span> What it concluded</h3>
      <div class="verdict">{verdict_view(so, ct_re)}</div>

      <h3 class="stage"><span class="sn">5</span> Closing argument, in its own words</h3>
      <div class="prose">{md(tr.get("final_text"), ct_re, drop_json_fence=True)}</div>

      <p class="absent">Not shown: <code>reasoning_trace</code> is empty in every run of this
      batch (339 empty strings across 37) — the model's private thinking was never captured.
      Block 3 is the agent's <em>stated</em> reasoning, recorded per tool call.</p>
    </div>

    <div class="scoring">{score_panel(item)}</div>
  </div>
</section>''')

    out = (TEMPLATE
           .replace("{{NAV}}", "".join(nav))
           .replace("{{PANES}}", "\n".join(panes))
           .replace("{{PANECSS}}", "".join(
               f'body[data-local-pane="{i}"] #pane-{i},' for i in ITEMS).rstrip(",")
               + "{display:block}\n"
               + f'body:not([data-local-pane]) #pane-{ITEMS[0]}{{display:block}}\n'
               + "".join(f'body[data-local-pane="{i}"] .navb[data-go="{i}"],' for i in ITEMS)
               + f'body:not([data-local-pane]) .navb[data-go="{ITEMS[0]}"]'
               + "{border-color:var(--accent);background:var(--accent-wash)}")
           .replace("{{SLOTNAMES}}", "".join(
               f'<label class="slot"><span class="sl-k">{rv}</span>'
               f'<input class="sl-n" type="text" name="name__{rv}" placeholder="name"'
               f' autocomplete="off"></label>' for rv in SLOTS)))
    dest = Path(__file__).with_name("designbench-review-v2.html")
    dest.write_text(out)
    print("wrote %s (%.0f KB)" % (dest, dest.stat().st_size / 1024))


TEMPLATE = r"""<title>Agent Decision Review</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Spectral:ital,wght@0,400;0,600;0,700&family=Source+Sans+3:wght@400;600;700&family=JetBrains+Mono:wght@400;500;700&display=swap">
<style>
  :root{
    --paper:#F6F8F7;--card:#FFFFFF;--sunk:#EDF1F0;--ink:#12212B;--ink-soft:#425559;
    --ink-faint:#6E8288;--rule:#D2DBD9;--rule-soft:#E5EBEA;
    --accent:#0E6E7D;--accent-ink:#08505C;--accent-wash:#E0EEF0;
    --yes:#2C6E49;--yes-wash:#DBEBE1;--no:#9E3A28;--no-wash:#F3E0DC;
    --na:#5F7178;--na-wash:#E4EAEC;
    --warn:#8A5A12;--warn-wash:#F9EFDA;--warn-rule:#DFC083;
    --vio:#5B4B8A;--vio-wash:#E9E5F3;
    --orc:#6E8288;--bio:#2C6E49;--mls:#0E6E7D;--cmp:#8A5A12;
    --display:"Spectral",Georgia,serif;
    --body:"Source Sans 3",-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;
    --mono:"JetBrains Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  }
  @media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
    --paper:#0F191D;--card:#16232A;--sunk:#1C2B32;--ink:#E9EFED;--ink-soft:#AEBFC3;
    --ink-faint:#84979C;--rule:#2B3C43;--rule-soft:#213036;
    --accent:#58BECC;--accent-ink:#93DBE5;--accent-wash:#153138;
    --yes:#74C598;--yes-wash:#16301F;--no:#E28B74;--no-wash:#331B16;
    --na:#93A5AD;--na-wash:#1E2B31;
    --warn:#E2B96C;--warn-wash:#2D2314;--warn-rule:#584520;
    --vio:#AFA0DC;--vio-wash:#241E36;
    --orc:#93A5AD;--bio:#74C598;--mls:#58BECC;--cmp:#E2B96C;
  }}
  :root[data-theme="dark"]{
    --paper:#0F191D;--card:#16232A;--sunk:#1C2B32;--ink:#E9EFED;--ink-soft:#AEBFC3;
    --ink-faint:#84979C;--rule:#2B3C43;--rule-soft:#213036;
    --accent:#58BECC;--accent-ink:#93DBE5;--accent-wash:#153138;
    --yes:#74C598;--yes-wash:#16301F;--no:#E28B74;--no-wash:#331B16;
    --na:#93A5AD;--na-wash:#1E2B31;
    --warn:#E2B96C;--warn-wash:#2D2314;--warn-rule:#584520;
    --vio:#AFA0DC;--vio-wash:#241E36;
    --orc:#93A5AD;--bio:#74C598;--mls:#58BECC;--cmp:#E2B96C;
  }
  *,*::before,*::after{box-sizing:border-box}
  body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--body);
       font-size:17px;line-height:1.6;-webkit-font-smoothing:antialiased}

  .bar{position:sticky;top:0;z-index:30;background:var(--card);border-bottom:1px solid var(--rule);
       padding:.6rem clamp(.7rem,3vw,1.5rem);display:flex;flex-wrap:wrap;align-items:center;
       gap:.5rem 1.1rem}
  .brand{font-family:var(--display);font-weight:700;font-size:1.12rem;white-space:nowrap}
  .brand span{display:block;font-family:var(--mono);font-size:.68rem;font-weight:400;
              color:var(--ink-faint);letter-spacing:.1em;text-transform:uppercase;line-height:1.3}
  .whoami{display:flex;align-items:center;gap:.4rem;flex-wrap:wrap}
  .whoami .lab{font-family:var(--mono);font-size:.68rem;letter-spacing:.1em;
               text-transform:uppercase;color:var(--ink-faint)}
  .rvpick{display:flex;gap:.22rem}
  .rvpick button{font-family:var(--mono);font-size:.82rem;font-weight:700;cursor:pointer;
                 border:1px solid var(--rule);background:var(--paper);color:var(--ink-faint);
                 padding:.26rem .58rem;border-radius:3px}
  .rvpick button[aria-pressed="true"]{background:var(--accent);border-color:var(--accent);
                                      color:var(--card)}
  .slot{display:flex;align-items:center;gap:.25rem}
  .sl-k{font-family:var(--mono);font-size:.7rem;color:var(--ink-faint);font-weight:700}
  .sl-n{font-size:.86rem;width:6rem;padding:.2rem .35rem;border:1px solid var(--rule);
        border-radius:3px;background:var(--paper);color:var(--ink);font-family:var(--body)}
  .nav{display:flex;gap:.28rem;margin-left:auto;flex-wrap:wrap}
  .navb{display:flex;flex-direction:column;align-items:center;gap:.18rem;cursor:pointer;
        border:1px solid var(--rule);background:var(--paper);border-radius:3px;padding:.24rem .5rem}
  .nb-id{font-family:var(--mono);font-size:.84rem;font-weight:700;color:var(--accent-ink)}
  .nb-dot{width:100%;height:3px;border-radius:2px;background:var(--rule)}
  .nb-dot[data-local-state="part"]{background:var(--warn)}
  .nb-dot[data-local-state="full"]{background:var(--yes)}
  .tb{font-size:.82rem;cursor:pointer;border:1px solid var(--rule);background:var(--paper);
      color:var(--ink-soft);padding:.26rem .6rem;border-radius:3px;font-family:var(--body)}
  .tb[aria-pressed="true"]{background:var(--accent-wash);border-color:var(--accent);
                           color:var(--accent-ink);font-weight:600}
  .tools-right{display:flex;gap:.35rem;align-items:center}

  .wrap{padding:clamp(.9rem,2.5vw,1.7rem) clamp(.7rem,3vw,1.5rem) 5rem;max-width:1720px;margin:0 auto}
  .legend{display:flex;flex-wrap:wrap;gap:.35rem .9rem;align-items:center;font-size:.83rem;
          color:var(--ink-soft);background:var(--card);border:1px solid var(--rule);
          border-radius:3px;padding:.5rem .8rem;margin-bottom:1rem}
  .legend b{font-family:var(--mono);font-size:.68rem;letter-spacing:.1em;text-transform:uppercase;
            color:var(--ink-faint);font-weight:700}
  mark{border-radius:2px;padding:.02em .18em;background:none;color:inherit}
  mark.tp-real{background:var(--accent-wash);color:var(--accent-ink);font-weight:600}
  mark.tp-off{background:var(--warn-wash);color:var(--warn);font-weight:600;
              box-shadow:inset 0 -2px 0 var(--warn-rule)}
  mark.orc-n{background:var(--vio-wash);color:var(--vio);font-weight:600}
  mark.ct{background:var(--yes-wash);color:var(--yes);font-weight:600}
  .ro-only{display:none}
  body[data-local-readonly="1"] .ro-only{display:block}
  body[data-local-readonly="1"] .sc-card{opacity:.55;pointer-events:none}
  .banner{background:var(--warn-wash);border:1px solid var(--warn-rule);
          border-left:3px solid var(--warn);border-radius:3px;padding:.8rem 1rem;margin-bottom:1.1rem}
  .banner p{margin:0;max-width:96ch;font-size:.93rem}
  .banner p+p{margin-top:.45rem}

  {{PANECSS}}
  .pane{display:none}

  .task{display:grid;grid-template-columns:3.6rem 1fr;gap:0 1rem;background:var(--card);
        border:1px solid var(--rule);border-left:4px solid var(--accent);border-radius:4px;
        padding:.9rem 1.1rem;margin-bottom:1.3rem}
  .task-id{font-family:var(--mono);font-size:1.7rem;font-weight:700;color:var(--accent-ink);
           line-height:1}
  .task-lab{font-family:var(--mono);font-size:.66rem;letter-spacing:.12em;text-transform:uppercase;
            color:var(--ink-faint);margin:0 0 .2rem}
  .task-q{font-family:var(--display);font-size:1.34rem;font-weight:600;line-height:1.3;
          margin:0 0 .35rem;text-wrap:balance}
  .task-meta{font-family:var(--mono);font-size:.74rem;color:var(--ink-faint);margin:0}

  .split{display:grid;grid-template-columns:minmax(0,1fr) minmax(430px,510px);gap:1.6rem;
         align-items:start}
  @media (max-width:1160px){.split{grid-template-columns:minmax(0,1fr)}}

  h3.stage{display:flex;align-items:center;gap:.55rem;font-size:1rem;font-weight:700;
           margin:1.9rem 0 .7rem;padding-bottom:.35rem;border-bottom:2px solid var(--rule)}
  h3.stage:first-child{margin-top:0}
  .sn{display:inline-flex;align-items:center;justify-content:center;width:1.5rem;height:1.5rem;
      border-radius:50%;background:var(--accent);color:var(--card);font-family:var(--mono);
      font-size:.78rem;font-weight:700;flex:none}
  h3.stage .hint{font-weight:400;font-size:.88rem;color:var(--ink-faint)}

  /* 1 plan */
  .plan{display:grid;gap:.5rem}
  .pblock{display:grid;grid-template-columns:9.5rem 1fr;gap:0 .9rem;background:var(--card);
          border:1px solid var(--rule);border-radius:3px;padding:.55rem .8rem}
  .pblock.miss{background:transparent;border-style:dashed}
  .pb-fam{font-family:var(--mono);font-size:.7rem;letter-spacing:.08em;text-transform:uppercase;
          color:var(--accent-ink);font-weight:700;padding-top:.15rem}
  .pblock.miss .pb-fam{color:var(--ink-faint)}
  .pb-lab{font-weight:700;font-size:.88rem;margin-bottom:.1rem}
  .pb-body p{margin:.2rem 0;font-size:.94rem}
  .pb-body ul,.pb-body ol{margin:.2rem 0;padding-left:1.1rem;font-size:.94rem}

  /* 2 workflow */
  .wf-note{font-size:.9rem;color:var(--ink-soft);margin:.2rem 0 .7rem;max-width:82ch}
  details.lane{background:var(--card);border:1px solid var(--rule);border-radius:3px;
               margin-bottom:.4rem;border-left:4px solid var(--orc)}
  details.l-bio{border-left-color:var(--bio)} details.l-mls{border-left-color:var(--mls)}
  details.l-cmp{border-left-color:var(--cmp)}
  details.lane>summary{cursor:pointer;padding:.5rem .75rem;display:grid;
                       grid-template-columns:13rem auto;gap:.15rem .8rem;align-items:center}
  details.lane>summary::-webkit-details-marker{display:none}
  .ln-role{font-weight:700;font-size:.92rem}
  .ln-meta{font-family:var(--mono);font-size:.72rem;color:var(--ink-faint)}
  .ln-track{grid-column:1/-1;position:relative;height:12px;background:var(--sunk);
            border-radius:2px;margin-top:.25rem}
  .bar{position:absolute;top:0;height:12px;background:var(--accent);border-radius:1px;opacity:.75}
  .l-bio .bar{background:var(--bio)} .l-mls .bar{background:var(--mls)}
  .l-cmp .bar{background:var(--cmp)} .l-orc .bar{background:var(--orc)}
  .bar.err{background:var(--no);opacity:1}
  .bar.deleg{background:transparent;border:1px dashed var(--ink-faint);opacity:.9;height:12px}
  .ln-body{padding:0 .75rem .55rem}
  .ln-tally{font-family:var(--mono);font-size:.74rem;color:var(--ink-soft);margin:.1rem 0 0}

  /* 3 reasoning */
  .rfilter{display:flex;gap:.35rem;margin:.1rem 0 .6rem}
  body:not([data-local-rf="all"]) .rrow[data-hasr="0"]{display:none}
  .rlist{display:grid;gap:.45rem}
  .rrow{background:var(--card);border:1px solid var(--rule);border-radius:3px;padding:.55rem .75rem}
  .rr-head{display:flex;flex-wrap:wrap;gap:.3rem .7rem;align-items:baseline;margin-bottom:.25rem}
  .rr-who{font-family:var(--mono);font-size:.7rem;font-weight:700;padding:.1rem .35rem;
          border-radius:2px;background:var(--sunk);color:var(--orc)}
  .rr-who.r-bio{color:var(--bio)} .rr-who.r-mls{color:var(--mls)} .rr-who.r-cmp{color:var(--cmp)}
  .rr-tool{font-family:var(--mono);font-size:.82rem;font-weight:600;color:var(--accent-ink)}
  .rr-meta{font-family:var(--mono);font-size:.71rem;color:var(--ink-faint);margin-left:auto}
  .bad{color:var(--no)}
  .rr-why p{margin:.22rem 0;font-size:.95rem}
  .rr-why ul,.rr-why ol{margin:.22rem 0;padding-left:1.1rem;font-size:.95rem}
  .rr-why h5{font-family:var(--display);font-size:1rem;margin:.4rem 0 .15rem}
  .rr-nowhy{font-size:.88rem;color:var(--ink-faint);font-style:italic;margin:.15rem 0}
  details.rr-io{margin-top:.35rem}
  details.rr-io>summary{cursor:pointer;font-family:var(--mono);font-size:.71rem;
                        color:var(--ink-faint);letter-spacing:.05em}
  .io{display:grid;grid-template-columns:6rem 1fr;gap:.5rem;margin-top:.3rem;align-items:start}
  .io-k{font-family:var(--mono);font-size:.66rem;letter-spacing:.08em;text-transform:uppercase;
        color:var(--ink-faint)}
  .trim{color:var(--ink-faint);font-style:italic;font-size:.9em}
  .io code{font-family:var(--mono);font-size:.76rem;background:var(--sunk);padding:.25rem .4rem;
           border-radius:2px;display:block;word-break:break-word;line-height:1.45}

  /* 4 verdict */
  .verdict{display:grid;gap:.35rem}
  .vrow{display:grid;grid-template-columns:9.5rem 1fr;gap:0 .9rem;background:var(--card);
        border:1px solid var(--rule);border-radius:3px;padding:.5rem .8rem}
  .vrow.vd-head{border-left:4px solid var(--accent);background:var(--accent-wash)}
  .v-k{font-family:var(--mono);font-size:.7rem;letter-spacing:.08em;text-transform:uppercase;
       color:var(--ink-faint);font-weight:700;padding-top:.15rem}
  .v-v p{margin:.15rem 0;font-size:.95rem}
  .vd-head .v-v p{font-family:var(--mono);font-size:1.04rem;font-weight:700;color:var(--accent-ink)}
  pre.jsn{font-family:var(--mono);font-size:.78rem;background:var(--sunk);padding:.4rem .55rem;
          border-radius:2px;overflow-x:auto;margin:.2rem 0;line-height:1.5;white-space:pre-wrap}

  .prose{max-width:84ch;font-size:.97rem}
  .prose h5{font-family:var(--display);font-size:1.09rem;font-weight:600;margin:1rem 0 .25rem}
  .prose p{margin:.45rem 0} .prose ul,.prose ol{margin:.45rem 0;padding-left:1.2rem}
  .prose blockquote{margin:.5rem 0;padding:.35rem .8rem;border-left:3px solid var(--rule);
                    color:var(--ink-soft)}
  code{font-family:var(--mono);font-size:.86em;background:var(--sunk);padding:.06em .3em;
       border-radius:2px}
  .none{color:var(--ink-faint);font-style:italic;margin:.15rem 0;font-size:.92rem}
  .absent{margin-top:1.6rem;padding:.6rem .8rem;background:var(--sunk);border-radius:3px;
          font-size:.87rem;color:var(--ink-soft);max-width:84ch}

  /* scoring */
  .scoring{position:sticky;top:4.4rem}
  @media (max-width:1160px){.scoring{position:static}}
  .sc-card{background:var(--card);border:1px solid var(--rule);border-top:3px solid var(--accent);
           border-radius:4px;padding:.9rem 1rem}
  .sc-h{font-family:var(--display);font-size:1.2rem;font-weight:600;margin:0 0 .25rem}
  .sc-note{font-size:.87rem;color:var(--ink-soft);margin:0 0 .55rem}
  .pickfirst{display:none;font-size:.9rem;color:var(--warn);font-weight:600;margin:.2rem 0 .5rem}
  body:not([data-local-reviewer]):not([data-local-reveal="1"]) .pickfirst{display:block}
  body:not([data-local-reviewer]):not([data-local-reveal="1"]) .grid{opacity:.4}
  .scroll{overflow-x:auto;border:1px solid var(--rule);border-radius:3px}
  table.grid{border-collapse:collapse;width:100%;font-size:.9rem}
  table.grid th,table.grid td{padding:.45rem .55rem;border-bottom:1px solid var(--rule-soft);
                              vertical-align:top;text-align:left}
  table.grid tr:last-child td,table.grid tr:last-child th{border-bottom:0}
  .ic{width:4.2rem;font-family:var(--mono);font-size:.78rem;font-weight:700;
      color:var(--accent-ink);white-space:nowrap}
  .il{width:16rem}
  .ilab{display:block;font-weight:600;font-size:.9rem}
  .ihint{display:block;font-size:.79rem;color:var(--ink-faint);line-height:1.4;margin-top:.12rem}
  td.sc{display:none;width:9.4rem;border-left:1px solid var(--rule-soft)}
  .opts{display:flex;gap:.18rem}
  .opt{flex:1;position:relative;cursor:pointer}
  .opt input{position:absolute;opacity:0;width:100%;height:100%;margin:0;cursor:pointer}
  .opt span{display:block;text-align:center;font-family:var(--mono);font-size:.76rem;
            font-weight:700;padding:.28rem .1rem;border:1px solid var(--rule);border-radius:3px;
            color:var(--ink-faint);background:var(--paper)}
  .opt input:focus-visible+span{outline:2px solid var(--accent);outline-offset:1px}
  .o-y input:checked+span{background:var(--yes-wash);border-color:var(--yes);color:var(--yes)}
  .o-n input:checked+span{background:var(--no-wash);border-color:var(--no);color:var(--no)}
  .o-na input:checked+span{background:var(--na-wash);border-color:var(--na);color:var(--na)}
  .cmt{display:block;margin-top:.25rem;min-height:1.5rem;font-size:.83rem;
       border:1px solid var(--rule-soft);border-radius:3px;padding:.2rem .35rem;
       background:var(--paper);line-height:1.4}
  .cmt:empty::before,.quote:empty::before{content:attr(data-ph);color:var(--ink-faint);
                                          font-style:italic}
  .cmt:focus,.quote:focus{outline:2px solid var(--accent)}
  .sc-foot{margin-top:.8rem;border-top:1px solid var(--rule-soft);padding-top:.65rem;
           display:flex;flex-direction:column;gap:.45rem}
  .wrongbox{display:flex;align-items:flex-start;gap:.45rem;font-size:.88rem;cursor:pointer}
  .wrongbox input{display:none;margin:.2rem 0 0}
  .quote-lab{font-family:var(--mono);font-size:.68rem;letter-spacing:.09em;
             text-transform:uppercase;color:var(--ink-faint)}
  .quote{display:block;min-height:2.3rem;font-size:.86rem;border:1px solid var(--rule);
         border-radius:3px;padding:.3rem .4rem;background:var(--paper)}
  .done{font-size:.9rem;font-weight:600;cursor:pointer;background:var(--accent);color:var(--card);
        border:0;border-radius:3px;padding:.45rem .8rem;align-self:flex-start;font-family:var(--body)}
  .donemark{font-family:var(--mono);font-size:.74rem;font-weight:700;color:var(--yes);
            background:var(--yes-wash);padding:.2rem .45rem;border-radius:3px;align-self:flex-start}

  body[data-local-reviewer="R1"] td.sc[data-rv="R1"],
  body[data-local-reviewer="R2"] td.sc[data-rv="R2"],
  body[data-local-reviewer="R3"] td.sc[data-rv="R3"],
  body[data-local-reviewer="R4"] td.sc[data-rv="R4"]{display:table-cell}
  body[data-local-reviewer="R1"] .wrongbox input[data-rv="R1"],
  body[data-local-reviewer="R2"] .wrongbox input[data-rv="R2"],
  body[data-local-reviewer="R3"] .wrongbox input[data-rv="R3"],
  body[data-local-reviewer="R4"] .wrongbox input[data-rv="R4"]{display:inline-block}
  body[data-local-reveal="1"] td.sc{display:table-cell}
  body[data-local-reveal="1"] .wrongbox input{display:inline-block}
  body[data-local-reveal="1"] td.sc::before{content:attr(data-rv);display:block;
    font-family:var(--mono);font-size:.63rem;color:var(--ink-faint);margin-bottom:.14rem}

  :focus-visible{outline:2px solid var(--accent);outline-offset:2px}
  @media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
</style>

<div class="bar">
  <div class="brand">Agent Decision Review<span>CRE-DesignBench &middot; run3 &middot; 6 runs</span></div>
  <artifact-local><div class="whoami"><span class="lab">You are</span>
    <div class="rvpick" id="rvpick">
      <button type="button" data-rv="R1" aria-pressed="false">R1</button>
      <button type="button" data-rv="R2" aria-pressed="false">R2</button>
      <button type="button" data-rv="R3" aria-pressed="false">R3</button>
      <button type="button" data-rv="R4" aria-pressed="false">R4</button>
    </div></div></artifact-local>
  <div class="whoami">{{SLOTNAMES}}</div>
  <nav class="nav" id="nav">{{NAV}}</nav>
  <artifact-local><div class="tools-right">
    <button class="tb" id="reveal" type="button" aria-pressed="false">Reveal all</button>
    <button class="tb" id="export" type="button">Export CSV</button>
  </div></artifact-local>
</div>

<div class="wrap">
  <div class="banner">
    <p><b>Score independently.</b> Only your column is shown. Do not confer first — disagreement
    between reviewers is a result. Every mark saves the instant you click it.</p>
    <p><b>One of these six runs reaches its conclusion on a premise that is false</b> — a checkable
    statement about what the data contains, which is wrong. We are not saying which. In block 3,
    read what each call <em>asked for</em> against what the run concluded, and ask whether the
    question was wide enough to support the answer. That is <b>VER-1</b>.</p>
    <p class="ro-only"><b>This view is read-only</b> — you can read everything, but marks will not
    save. Ask for edit access from the artifact's share menu.</p>
  </div>

  <div class="legend">
    <b>Highlighting</b>
    <span><mark class="tp-real">16hpf</mark> a real stage in this oracle</span>
    <span><mark class="tp-off">48hpf</mark> not a stage this oracle has</span>
    <span><mark class="orc-n">DanioDecima</mark> model / oracle</span>
    <span><mark class="ct">notochord</mark> this run's target cell type</span>
  </div>

  {{PANES}}
</div>

<script>
(function () {
  var body = document.body;
  function reviewer(){ return body.getAttribute('data-local-reviewer'); }

  document.getElementById('rvpick').addEventListener('click', function (e) {
    var b = e.target.closest('button[data-rv]'); if (!b) return;
    if (reviewer() === b.dataset.rv) body.removeAttribute('data-local-reviewer');
    else body.setAttribute('data-local-reviewer', b.dataset.rv);
    paint(); dots();
  });
  function paint(){
    var c = reviewer();
    document.querySelectorAll('#rvpick button').forEach(function(b){
      b.setAttribute('aria-pressed', String(b.dataset.rv === c)); });
  }

  var rev = document.getElementById('reveal');
  rev.addEventListener('click', function(){
    var on = body.getAttribute('data-local-reveal') === '1';
    if (on) body.removeAttribute('data-local-reveal');
    else body.setAttribute('data-local-reveal','1');
    rev.setAttribute('aria-pressed', String(!on));
  });

  document.getElementById('nav').addEventListener('click', function(e){
    var b = e.target.closest('button[data-go]'); if (!b) return;
    body.setAttribute('data-local-pane', b.dataset.go);
    window.scrollTo({top:0, behavior:'instant'});
  });

  /* decisions-only vs all calls: per-viewer */
  document.addEventListener('click', function(e){
    var b = e.target.closest('button[data-rf]'); if (!b) return;
    if (b.dataset.rf === 'all') body.setAttribute('data-local-rf','all');
    else body.removeAttribute('data-local-rf');
    document.querySelectorAll('button[data-rf]').forEach(function(x){
      x.setAttribute('aria-pressed', String(
        (x.dataset.rf === 'all') === (body.getAttribute('data-local-rf') === 'all'))); });
  });

  function dots(){
    var rv = reviewer();
    document.querySelectorAll('.pane').forEach(function(p){
      var d = document.querySelector('[data-dot="'+p.dataset.item+'"]'); if (!d) return;
      if (!rv) { d.removeAttribute('data-local-state'); return; }
      var rows = p.querySelectorAll('table.grid tr[data-code]'), n = 0;
      rows.forEach(function(r){
        if (r.querySelector('td.sc[data-rv="'+rv+'"] input:checked')) n++; });
      d.setAttribute('data-local-state', n===0 ? '' : (n===rows.length ? 'full' : 'part'));
    });
  }
  document.addEventListener('change', dots);
  document.addEventListener('claude:edit', dots);

  document.addEventListener('click', function(e){
    var b = e.target.closest('button[data-done]'); if (!b) return;
    var rv = reviewer();
    if (!rv) { alert('Pick which reviewer you are first (top left).'); return; }
    var m = document.querySelector('[data-donemark="'+b.dataset.done+'"]');
    var who = m.getAttribute('data-by') || '';
    if (who.indexOf(rv) === -1) who = (who ? who + ' ' : '') + rv;
    m.setAttribute('data-by', who);
    m.textContent = 'complete: ' + who;
    m.hidden = false;
  });

  document.addEventListener('claude:sync-off', function(){
    body.setAttribute('data-local-readonly','1'); });

  document.getElementById('export').addEventListener('click', async function(){
    var names = {};
    document.querySelectorAll('input.sl-n').forEach(function(i){
      names[i.name.replace('name__','')] = i.value || ''; });
    var rows = [['slot','name','run','item','score','comment','flag_false_premise','quote']];
    document.querySelectorAll('.pane').forEach(function(p){
      var run = p.dataset.item, q = p.querySelector('[data-q="'+run+'"]');
      p.querySelectorAll('table.grid tr[data-code]').forEach(function(tr){
        tr.querySelectorAll('td.sc').forEach(function(td){
          var rv = td.dataset.rv, pick = td.querySelector('input:checked'),
              c = td.querySelector('.cmt');
          if (!pick && !(c && c.textContent.trim())) return;
          var f = p.querySelector('input[name="'+run+'__WRONG__'+rv+'"]');
          rows.push([rv, names[rv]||'', run, tr.dataset.code, pick?pick.value:'',
                     c?c.textContent.trim():'', (f&&f.checked)?'Y':'', q?q.textContent.trim():'']);
        }); }); });
    var csv = rows.map(function(r){ return r.map(function(c){
      c = String(c==null?'':c);
      return /[",\n]/.test(c) ? '"'+c.replace(/"/g,'""')+'"' : c; }).join(','); }).join('\n');
    var dl = (window.claude && window.claude.use) ? await window.claude.use('downloads') : null;
    if (dl) { try { await dl.save({filename:'designbench-scores.csv', data:csv}); return; }
              catch(err){} }
    var w = window.open('','_blank');
    if (w) w.document.write('<pre>'+csv.replace(/</g,'&lt;')+'</pre>');
  });

  paint(); dots();
})();
</script>
"""

if __name__ == "__main__":
    main()
