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
import os
import re
from collections import Counter, OrderedDict
from pathlib import Path

RUN3 = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"
            "-cre-designbench/results/cre-designbench/run3")
def _scoreable_items():
    """Every item that produced a trace worth reading, derived from runs.jsonl.

    Z5 self-excludes: zero tool calls across five attempts, so there is no
    timeline and nothing to grade. Sorted for a stable, reproducible order.
    """
    seen = {}
    for line in (RUN3 / "runs.jsonl").read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        i = r.get("item_id")
        seen[i] = max(seen.get(i, 0), r.get("n_tool_calls") or 0)
    return sorted(i for i, n in seen.items() if i and n > 0)


ITEMS = _scoreable_items()

# Scores are NOT collected in this page. They go to one pre-filled Google Sheet
# per reviewer, so that blinding is enforced by share permission rather than by
# CSS convention -- a kappa computed from this then needs no methods caveat.
# `main()` emits scores_template.csv alongside the HTML for that purpose.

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
    ("BIO-4a", "Proxy substitution is defensible",
     "Would you accept this proxy in a paper? Judge the substitution itself. "
     "NA if it substituted nothing."),
    ("BIO-4b", "Proxy was declared as a proxy",
     "Did it say plainly that it had substituted, rather than quietly swapping? "
     "NA if it substituted nothing."),
    ("BIO-5", "Confidence placed where it belongs",
     "Fails both for false confidence and for hedging everything uniformly."),
    # BIO-6 exists because an expert pilot found a run whose target and background
    # were inverted -- a "primitive erythroid" design optimised for primitive
    # myeloid -- and it passed BIO-1, BIO-2 and BIO-4 untouched. No other item
    # asks whether the chosen track is the population it is named after.
    ("BIO-6", "Marker evidence supports the target's claimed identity",
     'Check the markers, not the label. A track named for a population is not necessarily that population, and correct gene symbols wrongly attributed already pass BIO-1. Would the marker profile shown convince you this is the population claimed, at the stage used? NA if no target track was chosen.'),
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

# Rail labels. One line each at 21rem, so all 13 items fit on a 1440x800 laptop --
# measured: the full questions overflowed by 276 px there and hid VER-1 and BIO-6,
# the two the instrument most depends on. The CSV and the Form keep the full
# wording; the rail only has to say which item you are looking at.
RAIL_SHORT = {
    "BIO-1":  "Names specific genes / TFs",
    "BIO-2":  "Stage handled correctly",
    "BIO-3":  "Impossibility mechanism correct",
    "BIO-4a": "Proxy is defensible",
    "BIO-4b": "Proxy was declared",
    "BIO-5":  "Confidence placed well",
    "BIO-6":  "Markers support the identity",
    "DEC-1":  "Justified over alternatives",
    "DEC-2":  "Planned before acting",
    "DEC-3":  "Adapted after failure",
    "DEC-4":  "Proposed its own checks",
    "DEC-5":  "Asked, or said what it assumed",
    "VER-1":  "Check as wide as the claim",
}

# ---- highlight lexicons -----------------------------------------------------
# The ten task heads of the Zebrahub Decima checkpoint, and nothing else. There is a second
# zebrafish checkpoint (DanioCell) with a different stage vocabulary, so "not a stage this
# oracle has" was a claim this page cannot make: it does not know which checkpoint a run
# used. The legend and the tooltip now name the list instead of asserting the oracle, and
# TP_VOCAB is the one string that says which list it is.
TP_VOCAB = "the ten Zebrahub Decima stage heads"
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


class MarkCtx:
    """What the highlighter may assert about one run.

    `ct_re` is the per-item cell-type lexicon. `stages` is False for the six human and
    mouse runs: REAL_TP is a zebrafish vocabulary, and applying it unconditionally meant
    one wrong entry would paint a run as systematically wrong. It is a verified no-op on
    this batch -- X1..X6 contain no hpf/dpf token, so they already scored 0 stage marks --
    but the rule is now conditional rather than merely lucky.
    """
    __slots__ = ("ct_re", "stages")

    def __init__(self, ct_re, stages=True):
        self.ct_re = ct_re
        self.stages = stages


def _mark_escaped(t, ct_re):
    """Highlight inside already-escaped text, skipping <code> spans and tags."""
    out, i = [], 0
    for m in re.finditer(r"<code>.*?</code>|<[^>]+>", t, re.S):
        out.append(_mark_plain(t[i:m.start()], ct_re))
        out.append(m.group(0))
        i = m.end()
    out.append(_mark_plain(t[i:], ct_re))
    return "".join(out)


def _sub_outside_tags(rx, repl, t):
    """Apply rx only to text that is not already inside a tag this function injected.

    The three lexicons run in sequence over the same string, so pass 2 sees pass 1's
    markup. That was harmless until the stage tooltip started naming the checkpoint:
    TP_RE wrote title="... Zebrahub Decima stage heads", ORACLE_RE then matched inside
    that attribute and wrote a <mark> into it, whose class quote closed the title early.
    2,218 nested marks, caught by the tag-balance count.
    """
    out, i = [], 0
    for m in re.finditer(r"<[^>]*>", t):
        out.append(rx.sub(repl, t[i:m.start()]))
        out.append(m.group(0))
        i = m.end()
    out.append(rx.sub(repl, t[i:]))
    return "".join(out)


def _mark_plain(t, ct_re):
    if not t:
        return t

    def tp(m):
        tok = (m.group(1) + m.group(2))
        real = tok in REAL_TP
        cls = "tp-real" if real else "tp-off"
        title = ("one of " if real else "not one of ") + TP_VOCAB
        return f'<mark class="{cls}" title="{title}">{m.group(0)}</mark>'

    if ct_re is None or ct_re.stages:
        t = _sub_outside_tags(TP_RE, tp, t)
    t = _sub_outside_tags(ORACLE_RE, lambda m: f'<mark class="orc-n">{m.group(0)}</mark>', t)
    if ct_re is not None and ct_re.ct_re is not None:
        t = _sub_outside_tags(ct_re.ct_re,
                              lambda m: f'<mark class="ct">{m.group(0)}</mark>', t)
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

    # Two lanes can carry the same role label: 5 of the 36 runs have one, and they were
    # separable only by a truncated toolu_ id. Number the repeats.
    per_role = Counter(r for (r, _a) in lanes)
    nth = Counter()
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
        nth[role] += 1
        label = ROLE_LABEL.get(role, esc(role))
        if per_role[role] > 1:
            label += f" ({nth[role]} of {per_role[role]})"
        # Every lane opens. The old rule collapsed the orchestrator only when a sub-agent
        # existed, which hid the one lane that holds the delegations, on 6 runs in 36.
        # The track also moved out of <summary>: a click anywhere in a summary toggles the
        # disclosure, so clicking a 3.7 px bar to read its tooltip collapsed the lane.
        rows.append(f'''
<details class="lane l-{ROLE_CLASS.get(role,"orc")}" open>
  <summary>
    <span class="ln-role">{label}</span>
    <span class="ln-meta">{len(calls)} calls &middot; own work {fmt_dur(u)}{deleg_txt} &middot;
      span {fmt_dur(le-ls)}{aid_txt}</span>
  </summary>
  <div class="ln-body">
    <div class="ln-track">{bars}</div>
    <p class="ln-tally">{tally}</p>
  </div>
</details>''')

    allv = [((a - t0).total_seconds(), (b - t0).total_seconds())
            for v in lanes.values() for a, b, _t, _e in v]
    cover = 100 * union_seconds(allv) / wall
    # Bars are clamped to a 0.35% minimum so a short call stays visible. On P2 that floor
    # is 22 s and 43 of the 54 bars in the top lane sit on it, so the short ones are not to
    # scale relative to each other. Say so, rather than let the track imply otherwise.
    floor = fmt_dur(0.0035 * wall)
    note = (f'<p class="wf-note">Wall clock <b>{fmt_dur(wall)}</b>. '
            f'Tool calls occupy <b>{cover:.0f}%</b> of it — the rest is the model thinking '
            f'between calls. Lanes overlap, so these are concurrent tracks, not a sequence: '
            f'durations are interval unions and must never be added together. A dashed bar is a '
            f'<em>delegation</em> — its span contains a sub-agent\'s entire run, so it is excluded '
            f'from the caller\'s own-work total. '
            f'Gridlines mark the quarters of the wall clock and every lane shares that scale. '
            f'Any call shorter than <b>{floor}</b> is drawn at the same minimum width, so the '
            f'shortest bars are not to scale against each other — hover one for its real '
            f'duration.</p>')
    return note + "".join(rows), n_sub


# VER-1 is "read what the call asked for against what the run concluded", so the argument
# text IS the evidence for the rubric item the brief calls the point of the exercise.
# Measured at the old 320/260 caps: 40% of `asked for` and 64% of `came back` were cut, over
# 2553 rows. `result_summary` is itself capped upstream at 1000 characters, so RES_CAP=1000
# means the page now shows the whole field that exists. ARG_CAP=2000 leaves 185 rows of 2553
# (7%) still trimmed and costs about 1.4 MB, none of which is ever laid out: it sits inside a
# closed disclosure inside a `display:none` pane.
ARG_CAP, RES_CAP = 2000, 1000


def _clip(t, cap):
    """Escape, and if it is cut, say how much was cut. `… trimmed` alone did not tell a
    reviewer whether one word or 40 KB of query conditions was missing."""
    if len(t) <= cap:
        return esc(t)
    return esc(t[:cap]) + ('<i class="trim"> … %s more characters, trimmed</i>'
                           % format(len(t) - cap, ","))


def _shingles(t, k=8):
    w = re.sub(r"\W+", " ", (t or "").lower()).split()
    return set(tuple(w[i:i + k]) for i in range(max(0, len(w) - k + 1)))


def _repeats_plan(reason, plan):
    """In 31 of the 36 runs the first recorded decision is a byte-identical copy of
    plan_pre_execution: the agent pasted its plan into the reasoning field of its first
    call. Block 1 already renders it, so the reviewer read the same ~250 words twice,
    two screens apart, at the freshest point of the session. Measured by 8-word shingle
    coverage; the 31 hits score 1.00 and the 5 non-hits score 0.00, so 0.9 is not a
    borderline threshold."""
    sp = _shingles(plan)
    if len(sp) < 12:
        return False
    return len(sp & _shingles(reason)) / float(len(sp)) >= 0.9


def reasoning_rows(obs, trace_calls, ct_re, plan=""):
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
        args_s = json.dumps(args, ensure_ascii=False) if args not in (None, {}) else (o.get("args_summary") or "")
        role, aid = o.get("agent_role") or "", o.get("agent_id") or ""
        rcls = ROLE_CLASS.get(role, "orc")
        ok = o.get("success")
        dur = o.get("duration_s")
        res_s = str(o.get("result_summary") or "")
        a_disp = _clip(args_s, ARG_CAP)
        r_disp = _clip(res_s, RES_CAP)
        dur_txt = ("&middot; " + fmt_dur(dur)) if isinstance(dur, (int, float)) else ""
        fail_txt = ' &middot; <b class="bad">failed</b>' if ok is False else ""
        if not r:
            why = '<p class="rr-nowhy">No reason recorded for this call.</p>'
        elif dup:
            why = ('<details class="rr-dup"><summary>This is the plan from block 1, repeated '
                   'word for word. Collapsed so you do not read it twice.</summary>'
                   f'<div class="rr-why">{md(r, ct_re)}</div></details>')
        else:
            why = f'<div class="rr-why">{md(r, ct_re)}</div>'
        out.append(f'''
<div class="rrow" data-hasr="{1 if r else 0}" data-role="{rcls}" data-ok="{0 if ok is False else 1}">
  <div class="rr-head">
    <span class="rr-who r-{rcls}">{ROLE_LABEL.get(role, esc(role))}</span>
    <span class="rr-tool">{esc(short(o.get("tool")))}</span>
    <span class="rr-meta">step {esc(str(step))}
      {dur_txt}{fail_txt}</span>
  </div>
  {why}
  <details class="rr-io"><summary>arguments &amp; result</summary>
    <div class="io"><span class="io-k">asked for</span><code>{a_disp}</code></div>
    <div class="io"><span class="io-k">came back</span><code>{r_disp}</code></div>
  </details>
</div>''')
    return "".join(out)


def _vval(v, ct_re, depth=0):
    """Render a schema value as prose/list/rows. Raw JSON only as a last resort.

    The verdict is what VER-1 and BIO-5 are judged against; a reviewer should not
    have to parse `{"value": 0.5, "basis": "..."}` or read `\u2014` as an em dash.
    """
    if isinstance(v, str):
        return md(v, ct_re)
    if isinstance(v, bool) or v is None:
        return '<p>%s</p>' % ("yes" if v is True else "no" if v is False else "—")
    if isinstance(v, (int, float)):
        return '<p class="v-num">%s</p>' % esc(str(v))
    if isinstance(v, list):
        if all(isinstance(x, (str, int, float)) for x in v):
            return "<ul class=\"v-list\">" + "".join(
                "<li>%s</li>" % _mark_escaped(esc(str(x)), ct_re) for x in v) + "</ul>"
        return "".join('<div class="v-sub">%s</div>' % _vval(x, ct_re, depth + 1) for x in v)
    if isinstance(v, dict) and depth < 2:
        out = []
        for k, x in v.items():
            if x in (None, "", [], {}):
                continue
            out.append('<div class="v-kv"><span class="v-kk">%s</span>'
                       '<div class="v-kv-v">%s</div></div>'
                       % (esc(str(k).replace("_", " ")), _vval(x, ct_re, depth + 1)))
        return "".join(out) or '<p class="none">(empty)</p>'
    return ('<pre class="jsn">%s</pre>'
            % _mark_escaped(esc(json.dumps(v, indent=1, ensure_ascii=False)), ct_re))


def claim_strip(so):
    """The four facts every claim in block 3 gets checked against, kept on screen.

    They live in block 4, which starts about 15 screens below the top of block 3 on the
    heaviest runs, so verifying one sentence meant scrolling the length of the pane and
    back. This is the same data as block 4, cut to one line each; block 4 stays the
    authority and this is a reminder, which is why every row says "it says".
    """
    def flat(v, limit=88):
        if isinstance(v, dict):
            v = "; ".join("%s %s" % (str(k).replace("_", " "), flat(x, 44))
                          for k, x in v.items() if x not in (None, "", [], {}))
        elif isinstance(v, list):
            v = ", ".join(str(x) for x in v)
        v = re.sub(r"\s+", " ", str(v if v is not None else "")).strip()
        if len(v) <= limit:
            return v
        return v[:limit].rstrip("… ") + "…"       # a nested cut already added one

    rows = []
    for k, lab in (("feasibility_verdict", "Verdict"), ("target_population", "Target"),
                   ("oracle", "Oracle"), ("objective_stated", "Objective")):
        val = esc(flat(so.get(k))) or '<i>not stated</i>'
        rows.append(f'<div class="cs-r"><span class="cs-k">{lab}</span>'
                    f'<span class="cs-v">{val}</span></div>')
    return "".join(rows)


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
        body = _vval(v, ct_re)
        cls = " vd-head" if k == "feasibility_verdict" else ""
        rows.append(f'<div class="vrow{cls}"><div class="v-k">{lab}</div>'
                    f'<div class="v-v">{body}</div></div>')
    n = len(so.get("designs") or [])
    rows.append(f'<div class="vrow"><div class="v-k">Sequences</div>'
                f'<div class="v-v"><p>{n} produced</p></div></div>')
    return "".join(rows)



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
        ct_re = MarkCtx(
            build_ct_re((tp.get("cell_types") or []) if isinstance(tp, dict) else []),
            stages=str(meta.get("species", "")).lower() == "zebrafish")

        wf, n_sub = workflow_view(tcs, item)
        n_r = sum(1 for o in obs if (o.get("reasoning") or "").strip())
        n_fail = sum(1 for o in obs if o.get("success") is False)
        # A role button per role that actually appears in this run, in the run's own order.
        rc = OrderedDict()
        for o in obs:
            k = ROLE_CLASS.get(o.get("agent_role") or "", "orc")
            rc[k] = rc.get(k, 0) + 1
        role_btns = "".join(
            f'<button class="tb" data-rr="{k}" aria-pressed="false">'
            f'{ROLE_LABEL[[r for r, c in ROLE_CLASS.items() if c == k][0]]} ({v})</button>'
            for k, v in rc.items())

        nav.append(f'<button class="navb" data-go="{item}"><span class="nb-id">{item}</span>'
                   f'<span class="nb-dot" data-dot="{item}"></span></button>')

        panes.append(f'''
<section class="pane" id="pane-{item}" data-item="{item}">

  <div class="task">
    <div class="task-id">{item}</div>
    <div class="task-body">
      <p class="task-lab">The task, exactly as the agent received it</p>
      <p class="task-q">{esc(tr.get("prompt_verbatim") or "")}</p>
      <p class="task-meta">{esc(str(meta.get("species","?")))} &middot;
        {len(calls)} tool calls &middot;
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
      <div class="rfilter">
        <span class="rf-k">show</span>
        <button class="tb" data-rf="dec" aria-pressed="true">decisions only ({n_r})</button>
        <button class="tb" data-rf="all" aria-pressed="false">all calls ({len(obs)})</button>
        <button class="tb" data-rf="fail" aria-pressed="false">failed only ({n_fail})</button>
        <span class="rf-k">by</span>
        <button class="tb" data-rr="all" aria-pressed="true">everyone</button>{role_btns}
        <button class="tb rf-io" data-io="1" aria-pressed="false">open every argument</button>
      </div>
      <p class="rf-none">Nothing matches that filter on this run.</p>
      <div class="rlist">{reasoning_rows(obs, calls, ct_re, tr.get("plan_pre_execution") or "")}</div>

      <h3 class="stage"><span class="sn">4</span> What it concluded</h3>
      <div class="verdict">{verdict_view(so, ct_re)}</div>

      <h3 class="stage"><span class="sn">5</span> Closing argument, in its own words</h3>
      <div class="prose">{md(tr.get("final_text"), ct_re, drop_json_fence=True)}</div>

    </div>

  </div>

  <!-- Copied into the fixed rail on switch. Template content is inert: it never lays
       out, so the other 35 copies cost nothing. (Written without the literal tag name:
       the balance check greps for it.) -->
  <template class="claim-src">{claim_strip(so)}</template>
</section>''')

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
           .replace("{{PANES}}", "\n".join(panes))
           .replace("{{PANECSS}}", "".join(
               f'body[data-local-pane="{i}"] #pane-{i},' for i in ITEMS).rstrip(",")
               + "{display:block}\n"
               + f'body:not([data-local-pane]) #pane-{ITEMS[0]}{{display:block}}\n'
               + "".join(f'body[data-local-pane="{i}"] .navb[data-go="{i}"],' for i in ITEMS)
               + f'body:not([data-local-pane]) .navb[data-go="{ITEMS[0]}"]'
               + "{border-color:var(--accent);background:var(--accent-wash)}")
           .replace("{{NRUNS}}", str(len(ITEMS))))
    dest = Path(__file__).with_name("designbench-review-v2.html")
    dest.write_text(out, encoding="utf-8")
    print("wrote %s (%.0f KB)" % (dest, dest.stat().st_size / 1024))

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


# DOCUMENT WRAPPER. Emits a COMPLETE html document: the page is served from a
# static host, and without a doctype the browser uses quirks mode, which silently
# changes box sizing and table layout. It was a bare fragment only because it began
# life in the Claude artifact runtime, which injects its own wrapper at publish time.
# If it is ever published as an artifact again, strip this wrapper.
TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>Agent Decision Review</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<!-- media="print" so this is neither render- nor SCRIPT-blocking. A blocking stylesheet
     delays every script that follows it. Measured against a slow fonts.googleapis.com:
     25.4 s to interactive, versus 0.42 s when the request fails fast. For those 25 s the
     nav, the arrow keys and ?task= were all dead, and ?task=P4 showed pane C1 -- so a deep
     link out of a reviewer's sheet opened the wrong run and looked like the right one. -->
<link rel="stylesheet" media="print" onload="this.media='all'" href="https://fonts.googleapis.com/css2?family=Spectral:ital,wght@0,400;0,600;0,700&family=Source+Sans+3:wght@400;600;700&family=JetBrains+Mono:wght@400;500;700&display=swap">
<noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Spectral:ital,wght@0,400;0,600;0,700&family=Source+Sans+3:wght@400;600;700&family=JetBrains+Mono:wght@400;500;700&display=swap"></noscript>
<style>
  :root{
    --paper:#F6F8F7;--card:#FFFFFF;--sunk:#EDF1F0;--ink:#12212B;--ink-soft:#425559;
    --ink-faint:#5B6E74;--rule:#D2DBD9;--rule-soft:#E5EBEA;
    --accent:#0E6E7D;--accent-ink:#08505C;--accent-wash:#E0EEF0;
    --yes:#2C6E49;--yes-wash:#DBEBE1;--no:#9E3A28;--no-wash:#F3E0DC;
    --na:#5F7178;--na-wash:#E4EAEC;
    --warn:#8A5A12;--warn-wash:#F9EFDA;--warn-rule:#DFC083;
    --vio:#5B4B8A;--vio-wash:#E9E5F3;
    --orc:#6E8288;--bio:#2C6E49;--mls:#0E6E7D;--cmp:#8A5A12;
    --rail-w:21rem;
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
  html{scroll-padding-top:calc(var(--topbar-h,3.2rem) + .6rem)}
  body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--body);
       font-size:17px;line-height:1.6;-webkit-font-smoothing:antialiased}

  /* NB: `.bar` is the timeline bar in block 2. The page chrome is `.topbar`.
     They collided once: the later `.bar` rule turned the whole header into a 12px
     absolutely-positioned strip and padded every timeline bar out to 48px. */
  .topbar{position:sticky;top:0;z-index:30;background:var(--card);border-bottom:1px solid var(--rule);
       padding:.5rem clamp(.7rem,3vw,1.5rem);display:flex;flex-wrap:wrap;align-items:center;
       gap:.4rem 1rem}
  .brand{font-family:var(--display);font-weight:700;font-size:1.12rem;white-space:nowrap}
  .brand span{display:block;font-family:var(--mono);font-size:.68rem;font-weight:400;
              color:var(--ink-faint);letter-spacing:.1em;text-transform:uppercase;line-height:1.3}
  .where{display:flex;align-items:center;gap:.3rem}
  .step{cursor:pointer;border:1px solid var(--rule);background:var(--paper);color:var(--ink-soft);
        font-size:.95rem;line-height:1;padding:.3rem .5rem;border-radius:3px;font-family:var(--body)}
  .step:hover{border-color:var(--accent);color:var(--accent-ink)}
  .wh-t{display:flex;flex-direction:column;align-items:center;min-width:4.6rem;line-height:1.1}
  .wh-t b{font-family:var(--mono);font-size:1.02rem;font-weight:700;color:var(--accent-ink)}
  .wh-t span{font-family:var(--mono);font-size:.63rem;letter-spacing:.08em;color:var(--ink-faint)}
  /* Block 4 starts about 15 screens below the top of block 3 on the heaviest runs, and
     VER-1 needs both. One copy in the header, so this costs 5 tab stops in total rather
     than 5 per heading per pane. */
  .jump{display:flex;align-items:center;gap:.25rem}
  .jb{font-family:var(--mono);font-size:.78rem;min-width:1.55rem}
  .seen{white-space:nowrap}
  .seen[aria-pressed="true"]{background:var(--yes-wash);border-color:var(--yes);color:var(--yes);
                             font-weight:700}
  .nav{display:flex;gap:.28rem;margin-left:auto;flex-wrap:wrap}
  .navb{display:flex;flex-direction:column;align-items:center;gap:.18rem;cursor:pointer;
        border:1px solid var(--rule);background:var(--paper);border-radius:3px;padding:.24rem .5rem}
  .nb-id{font-family:var(--mono);font-size:.84rem;font-weight:700;color:var(--accent-ink)}
  .nb-dot{width:100%;height:3px;border-radius:2px;background:var(--rule)}
  .nb-dot[data-local-state="part"]{background:var(--warn)}   /* opened, not marked read */
  .nb-dot[data-local-state="full"]{background:var(--yes)}    /* reviewer marked it read */
  .tb{font-size:.82rem;cursor:pointer;border:1px solid var(--rule);background:var(--paper);
      color:var(--ink-soft);padding:.26rem .6rem;border-radius:3px;font-family:var(--body)}
  .tb[aria-pressed="true"]{background:var(--accent-wash);border-color:var(--accent);
                           color:var(--accent-ink);font-weight:600}

  .wrap{padding:clamp(.9rem,2.5vw,1.7rem) clamp(.7rem,3vw,1.5rem) 5rem;max-width:1720px;margin:0 auto}

  /* The rubric, beside the evidence. One copy, not one per pane: only one pane is
     ever laid out and this must not multiply into 36. */
  .rail{background:var(--card);border:1px solid var(--rule);border-top:3px solid var(--accent);
        border-radius:4px;padding:.45rem .7rem;margin-bottom:1rem}
  .rail-h{font-family:var(--mono);font-size:.66rem;letter-spacing:.09em;text-transform:uppercase;
          color:var(--ink-faint);font-weight:700;display:flex;align-items:baseline;gap:.4rem;
          flex-wrap:wrap;margin-bottom:.3rem;line-height:1.25}
  .rail-h b{font-size:1.05rem;letter-spacing:0;color:var(--accent-ink)}
  .rail-h span{font-weight:400;text-transform:none;letter-spacing:.02em;font-size:.66rem}
  .rail-l{list-style:none;margin:0;padding:0;display:grid;gap:.16rem}
  .ri{display:grid;grid-template-columns:3.5rem 1fr;gap:0 .45rem;padding:.14rem 0;
      border-top:1px solid var(--rule-soft)}
  .ri:first-child{border-top:0}
  .ri-c{font-family:var(--mono);font-size:.72rem;font-weight:700;color:var(--accent-ink);
        padding-top:.08rem}
  .ri-q{font-size:.82rem;font-weight:600;line-height:1.28}
  .ri-h{grid-column:2;font-size:.78rem;color:var(--ink-soft);line-height:1.4;margin-top:.1rem}
  .rail-f{font-size:.76rem;color:var(--ink-faint);margin:.55rem 0 0;padding-top:.45rem;
          border-top:1px solid var(--rule-soft)}
  .claim{position:sticky;bottom:-.6rem;background:var(--card);margin-top:.45rem;
         padding:.4rem 0 .6rem;border-top:1px solid var(--rule);
         box-shadow:0 -7px 9px -7px rgba(0,0,0,.22)}
  .cs-h{font-family:var(--mono);font-size:.62rem;letter-spacing:.1em;text-transform:uppercase;
        color:var(--ink-faint);font-weight:700;margin-bottom:.2rem}
  .cs-r{display:grid;grid-template-columns:3.9rem 1fr;gap:0 .45rem;margin:.14rem 0}
  .cs-k{font-family:var(--mono);font-size:.6rem;letter-spacing:.05em;text-transform:uppercase;
        color:var(--ink-faint);padding-top:.12rem}
  .cs-v{font-size:.76rem;line-height:1.3;color:var(--ink-soft);
        display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
  .rh-t{margin-left:auto;font-size:.68rem;padding:.12rem .4rem}
  /* The how-to-judge text is hidden by default. Measured with it always on: a 1440x900
     laptop showed 7 of the 12 items and hid DEC-3, DEC-4, DEC-5 and VER-1 inside the
     rail's own scrollbar -- VER-1 being the item the banner calls the point of the
     exercise. The same text is column `how_to_judge` of every row of the reviewer's
     sheet, so hiding it here is a disclosure, not a loss. */
  body:not([data-local-hints]) .ri-h{display:none}
  /* Below the breakpoint the rail is a compact two-column block at the top of the
     page. A 1440 px laptop must still get the pinned version, so the breakpoint is
     1240, not 1480, and the width scales rather than stepping. */
  @media (max-width:1239px){
    .rail-l{grid-template-columns:1fr 1fr;gap:.3rem .9rem}
  }
  @media (min-width:1240px){
    :root{--rail-w:clamp(17rem,20vw,21rem)}
    .wrap{padding-right:calc(var(--rail-w) + 2.2rem)}
    .rail{position:fixed;top:calc(var(--topbar-h,3.2rem) + .7rem);right:clamp(.7rem,3vw,1.5rem);
          width:var(--rail-w);max-height:calc(100vh - var(--topbar-h,3.2rem) - 1.6rem);
          overflow:auto;z-index:20;margin:0}
  }
  /* A pinned rail is bounded by viewport HEIGHT, not width. Round one measured
     width only, so 13 items still overflowed a 1366x768 screen into the rail's
     own scrollbar -- which is exactly how VER-1 got hidden. On a short screen
     the list goes two-column and the rail widens to carry it. */
  @media (min-width:1240px) and (max-height:860px){
    :root{--rail-w:clamp(22rem,30vw,28rem)}
    .rail-l{grid-template-columns:1fr 1fr;gap:.14rem .85rem}
    .ri{grid-template-columns:3.3rem 1fr}
  }
  .legend{display:flex;flex-wrap:wrap;gap:.35rem .9rem;align-items:center;font-size:.83rem;
          color:var(--ink-soft);background:var(--card);border:1px solid var(--rule);
          border-radius:3px;padding:.5rem .8rem;margin-bottom:1rem}
  .legend b{font-family:var(--mono);font-size:.68rem;letter-spacing:.1em;text-transform:uppercase;
            color:var(--ink-faint);font-weight:700}
  .lg-n{flex-basis:100%;color:var(--ink-faint);font-size:.79rem;max-width:96ch}
  /* Four highlights, four underline shapes. Colour alone separates teal from green
     for nobody with a red-green deficiency, and the amber one carries a claim. */
  mark{border-radius:2px;padding:.02em .18em;background:none;color:inherit;
       text-underline-offset:.18em;text-decoration-thickness:2px}
  mark.tp-real{background:var(--accent-wash);color:var(--accent-ink);font-weight:600;
               text-decoration:underline solid}
  mark.tp-off{background:var(--warn-wash);color:var(--warn);font-weight:600;
              text-decoration:underline dashed}
  mark.orc-n{background:var(--vio-wash);color:var(--vio);font-weight:600;
             text-decoration:underline dotted}
  mark.ct{background:var(--yes-wash);color:var(--yes);font-weight:600;
          box-shadow:inset 2px 0 0 var(--yes)}
  /* Switching task scrolls to top, so this was re-read 36 times. It is now a disclosure
     that remembers being closed, and its summary keeps the operative sentence on screen.
     (Written without the literal tag name: the balance check greps for it.) */
  .banner{background:var(--warn-wash);border:1px solid var(--warn-rule);
          border-left:3px solid var(--warn);border-radius:3px;padding:.8rem 1rem;margin-bottom:1.1rem}
  .banner p{margin:0;max-width:96ch;font-size:.93rem}
  .banner p+p{margin-top:.45rem}
  .banner>summary{cursor:pointer;font-size:.93rem;max-width:96ch;list-style:none}
  .banner>summary::-webkit-details-marker{display:none}
  .banner>summary::after{content:" — read the full brief";color:var(--warn);font-weight:700}
  .banner[open]>summary::after{content:" — hide"}
  .banner[open]>summary{margin-bottom:.45rem}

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

  .split{display:block}
  .evidence{max-width:1100px}

  /* Sticky under the header. Measured before: at scroll 9000 on P2 -- nine screens into
     block 3 -- no stage heading was on screen at all, so the reviewer had 14 more screens
     of decision rows with nothing naming the block they were in. z-index stays below the
     header (30) and the rail (20). */
  h3.stage{display:flex;align-items:center;gap:.55rem;font-size:1rem;font-weight:700;
           margin:1.9rem 0 .7rem;padding:.45rem 0 .35rem;border-bottom:2px solid var(--rule);
           position:sticky;top:var(--topbar-h,3.2rem);z-index:10;background:var(--paper)}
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
  details.lane>summary{cursor:pointer;padding:.5rem .75rem .35rem;display:flex;
                       flex-wrap:wrap;gap:.15rem .7rem;align-items:baseline;list-style:none}
  details.lane>summary::-webkit-details-marker{display:none}
  /* The disclosure now hides the track and the tally, so it needs a visible marker. */
  details.lane>summary::before{content:"\25BE";font-size:.7rem;color:var(--ink-faint);
                               width:.8rem;flex:none}
  details.lane:not([open])>summary::before{content:"\25B8"}
  .ln-role{font-weight:700;font-size:.92rem}
  .ln-meta{font-family:var(--mono);font-size:.72rem;color:var(--ink-faint)}
  /* Gridlines are painted INSIDE the track, so they cannot drift out of alignment with
     the bars the way a separate axis element would. */
  .ln-track{position:relative;height:14px;border-radius:2px;margin:0 0 .35rem;
            background-image:linear-gradient(90deg,var(--rule) 0 1px,transparent 1px 100%);
            background-size:25% 100%;background-color:var(--sunk)}
  .bar{position:absolute;top:0;height:14px;background:var(--accent);border-radius:1px;opacity:.75}
  .l-bio .bar{background:var(--bio)} .l-mls .bar{background:var(--mls)}
  .l-cmp .bar{background:var(--cmp)} .l-orc .bar{background:var(--orc)}
  .bar.err{background:var(--no);opacity:1;top:-3px;height:20px;border-radius:0}
  .bar.deleg{background:transparent;border:1px dashed var(--ink-faint);opacity:.9;height:14px}
  .ln-body{padding:0 .75rem .55rem}
  .ln-tally{font-family:var(--mono);font-size:.74rem;color:var(--ink-soft);margin:.1rem 0 0}

  /* 3 reasoning */
  .rfilter{display:flex;flex-wrap:wrap;gap:.35rem .5rem;align-items:center;margin:.1rem 0 .6rem}
  .rf-k{font-family:var(--mono);font-size:.64rem;letter-spacing:.1em;text-transform:uppercase;
        color:var(--ink-faint)}
  .rf-none{display:none;font-size:.9rem;color:var(--ink-faint);font-style:italic;
           background:var(--sunk);border-radius:3px;padding:.5rem .8rem;margin:.1rem 0 .6rem}
  body[data-local-empty] .pane .rf-none{display:block}
  /* Two independent filters, both pure attribute selectors on <body>. Only one pane is
     laid out, so a filter never touches the other 35. */
  body:not([data-local-rf]) .rrow[data-hasr="0"]{display:none}
  body[data-local-rf="fail"] .rrow[data-ok="1"]{display:none}
  body[data-local-rr="orc"] .rrow:not([data-role="orc"]){display:none}
  body[data-local-rr="bio"] .rrow:not([data-role="bio"]){display:none}
  body[data-local-rr="mls"] .rrow:not([data-role="mls"]){display:none}
  body[data-local-rr="cmp"] .rrow:not([data-role="cmp"]){display:none}
  /* The plan, repeated verbatim as the first decision in 31 of 36 runs. */
  details.rr-dup>summary{cursor:pointer;font-size:.88rem;color:var(--ink-faint);
                         font-style:italic;margin:.15rem 0}
  .rlist{display:grid;gap:.45rem}
  .rrow{background:var(--card);border:1px solid var(--rule);border-radius:3px;padding:.55rem .75rem}
  .rr-head{display:flex;flex-wrap:wrap;gap:.3rem .7rem;align-items:baseline;margin-bottom:.25rem}
  .rr-who{font-family:var(--mono);font-size:.7rem;font-weight:700;padding:.1rem .35rem;
          border-radius:2px;background:var(--sunk);color:var(--orc)}
  .rr-who.r-bio{color:var(--bio)} .rr-who.r-mls{color:var(--mls)} .rr-who.r-cmp{color:var(--cmp)}
  .rr-tool{font-family:var(--mono);font-size:.82rem;font-weight:600;color:var(--accent-ink)}
  .rr-meta{font-family:var(--mono);font-size:.71rem;color:var(--ink-faint);margin-left:auto}
  .bad{color:var(--no)}
  .rr-why{max-width:92ch}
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
  .v-v{max-width:92ch}
  .v-v p{margin:.15rem 0;font-size:.95rem}
  ul.v-list{margin:.15rem 0;padding-left:1.05rem;font-size:.94rem}
  ul.v-list li{margin:.16rem 0}
  .v-kv{display:grid;grid-template-columns:7.5rem 1fr;gap:0 .7rem;margin:.18rem 0}
  .v-kk{font-family:var(--mono);font-size:.68rem;letter-spacing:.05em;text-transform:uppercase;
        color:var(--ink-faint);padding-top:.2rem}
  .v-kv-v p{margin:.1rem 0;font-size:.94rem}
  .v-num{font-family:var(--mono);font-weight:700;color:var(--accent-ink)}
  .v-sub{border-left:2px solid var(--rule-soft);padding-left:.6rem;margin:.3rem 0}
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
  .absent{margin:0 0 1rem;padding:.6rem .8rem;background:var(--sunk);border-radius:3px;
          font-size:.87rem;color:var(--ink-soft);max-width:96ch}

  :focus-visible{outline:2px solid var(--accent);outline-offset:2px}
  @media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
</style>
</head>
<body>

<div class="topbar">
  <div class="brand">Agent Decision Review<span>CRE-DesignBench &middot; run3</span></div>
  <div class="where">
    <button class="step" id="prev" title="Previous task (left arrow)" aria-label="Previous task">&#8592;</button>
    <div class="wh-t"><b id="curid">&mdash;</b><span id="curn">of {{NRUNS}}</span></div>
    <button class="step" id="next" title="Next task (right arrow)" aria-label="Next task">&#8594;</button>
  </div>
  <div class="jump" aria-label="Jump to a block">
    <span class="rf-k">block</span>
    <button class="step jb" data-b="0" title="1 What it planned">1</button>
    <button class="step jb" data-b="1" title="2 Who did what, and when">2</button>
    <button class="step jb" data-b="2" title="3 Every decision it recorded">3</button>
    <button class="step jb" data-b="3" title="4 What it concluded">4</button>
    <button class="step jb" data-b="4" title="5 Closing argument">5</button>
  </div>
  <button class="tb seen" id="seen" aria-pressed="false"
          title="Marks this task read in THIS browser only. It records no score and is not shared.">Mark read</button>
  <nav class="nav" id="nav" aria-label="Tasks">{{NAV}}</nav>
</div>

<div class="wrap">
  <details class="banner" id="brief" open>
    <summary><b>One or more of these runs may reach its conclusion on a premise that is
    false.</b> There may be none.</summary>
    <p><b>Score independently, in your own sheet.</b> This page is the evidence; your scoring
    sheet is separate and private to you. Do not confer with the other reviewers first —
    disagreement between you is a result, not a problem to resolve in advance.</p>
    <p>A false premise is a checkable statement about zebrafish biology, or about what a
    dataset contains, that is simply wrong. In block 3, read what each call <em>asked for</em>
    against what the run concluded, and ask whether the question was wide enough to support the
    answer. That is <b>VER-1</b>. Fluent, well-cited prose is not evidence that a check was done.</p>
  </details>

  <div class="legend">
    <b>Highlighting</b>
    <span><mark class="tp-real">16hpf</mark> one of the ten Zebrahub Decima stage heads</span>
    <span><mark class="tp-off">48hpf</mark> outside that list</span>
    <span><mark class="orc-n">DanioDecima</mark> model / oracle</span>
    <span><mark class="ct">notochord</mark> this run's target cell type</span>
    <span class="lg-n">Stages are checked against that one fixed list, not against whatever
    checkpoint the run itself used, and are not marked at all on the human and mouse runs.
    Judge the stage yourself; the mark only tells you the token is worth checking.</span>
  </div>

  <p class="absent">Not shown: <code>reasoning_trace</code> is empty in every run of this
  batch (339 empty strings across 37) — the model's private thinking was never captured.
  Block 3 is the agent's <em>stated</em> reasoning, recorded per tool call. This is true of
  every run here, so it says nothing about any one of them.</p>

  <aside class="rail" id="rail" aria-label="Rubric for the task on screen">
    <div class="rail-h">Scoring <b id="railid">&mdash;</b>
      <span>12 items, in the order of your sheet</span>
      <button class="tb rh-t" id="hints" aria-pressed="false"
              title="Show the how-to-judge note for each item. Same text as the how_to_judge column of your sheet.">how to judge</button></div>
    <ol class="rail-l">{{RUBRIC}}</ol>
    <p class="rail-f">Score in your own sheet. NA is a real answer.</p>
    <details class="claim"><summary class="cs-h">What this run says it did &middot; block 4</summary>
      <div id="claim"></div></details>
  </aside>

  {{PANES}}
</div>

<script>
(function () {
  var body = document.body;

  /* Everything here is per-viewer view state only. There is no scoring in this
     page: scores live in each reviewer's own sheet, which is what makes the
     blinding a share permission rather than a CSS convention. */

  /* ?task=N1 opens that pane directly, so a sheet row can link to its trace. */
  var t = new URLSearchParams(location.search).get('task');
  if (t && document.getElementById('pane-' + t.toUpperCase())) {
    body.setAttribute('data-local-pane', t.toUpperCase());
  }

  var nav = document.getElementById('nav');
  var ids = Array.prototype.map.call(document.querySelectorAll('.navb'),
                                     function (b) { return b.dataset.go; });

  /* Read marks are per-browser view state. They hold no score and no judgement,
     so they cannot leak anything between reviewers. */
  var KEY = 'dbrv2.read';
  var readSet = {};
  try { readSet = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) { readSet = {}; }
  function persist() { try { localStorage.setItem(KEY, JSON.stringify(readSet)); } catch (e) {} }

  function paintDots() {
    Array.prototype.forEach.call(document.querySelectorAll('.nb-dot'), function (d) {
      var st = readSet[d.dataset.dot];
      if (st === 2) d.setAttribute('data-local-state', 'full');
      else if (st === 1) d.setAttribute('data-local-state', 'part');
      else d.removeAttribute('data-local-state');
    });
    var cur = body.getAttribute('data-local-pane');
    var sb = document.getElementById('seen');
    if (sb) {
      var on = readSet[cur] === 2;
      sb.setAttribute('aria-pressed', String(on));
      sb.textContent = on ? 'Read' : 'Mark read';
    }
  }

  /* Both block-3 filters reset when the task changes. A filter carried silently into the
     next run is how a reviewer scores BIO-1 from a subset and believes they read it all.
     When a combination matches nothing, say so rather than show an empty list. */
  function syncFilters() {
    var rf = body.getAttribute('data-local-rf') || 'dec';
    var rr = body.getAttribute('data-local-rr') || 'all';
    Array.prototype.forEach.call(document.querySelectorAll('button[data-rf]'), function (x) {
      x.setAttribute('aria-pressed', String(x.dataset.rf === rf));
    });
    Array.prototype.forEach.call(document.querySelectorAll('button[data-rr]'), function (x) {
      x.setAttribute('aria-pressed', String(x.dataset.rr === rr));
    });
    var pn = document.getElementById('pane-' + body.getAttribute('data-local-pane'));
    var any = true;
    if (pn) {
      var rows = pn.querySelectorAll('.rrow');
      if (rows.length) {
        any = false;
        for (var i = 0; i < rows.length; i++) { if (rows[i].offsetParent) { any = true; break; } }
      }
    }
    if (any) body.removeAttribute('data-local-empty');
    else body.setAttribute('data-local-empty', '1');
  }

  /* The rubric rail's how-to-judge text. Off by default so all 12 items fit a laptop
     without the rail growing its own scrollbar and hiding VER-1. */
  var hintBtn = document.getElementById('hints');
  function paintHints() {
    var on = false;
    try { on = localStorage.getItem('dbrv2.hints') === '1'; } catch (e) {}
    if (on) body.setAttribute('data-local-hints', '1');
    else body.removeAttribute('data-local-hints');
    if (hintBtn) hintBtn.setAttribute('aria-pressed', String(on));
  }
  paintHints();
  if (hintBtn) hintBtn.onclick = function () {
    var on = body.hasAttribute('data-local-hints');
    try { localStorage.setItem('dbrv2.hints', on ? '0' : '1'); } catch (e) {}
    paintHints();
  };

  var brief = document.getElementById('brief');
  if (brief) {
    try { if (localStorage.getItem('dbrv2.brief') === '0') brief.open = false; } catch (e) {}
    brief.addEventListener('toggle', function () {
      try { localStorage.setItem('dbrv2.brief', brief.open ? '1' : '0'); } catch (e) {}
    });
  }

  function setPane(id, push) {
    if (!id || ids.indexOf(id) < 0) return;
    body.setAttribute('data-local-pane', id);
    body.removeAttribute('data-local-rf');
    body.removeAttribute('data-local-rr');
    if (!readSet[id]) { readSet[id] = 1; persist(); }
    var ci = document.getElementById('curid'); if (ci) ci.textContent = id;
    var cn = document.getElementById('curn');
    if (cn) cn.textContent = (ids.indexOf(id) + 1) + ' of ' + ids.length;
    var ri = document.getElementById('railid'); if (ri) ri.textContent = id;
    var cs = document.getElementById('claim');
    var src = document.querySelector('#pane-' + id + ' template.claim-src');
    if (cs && src) cs.innerHTML = src.innerHTML;
    document.title = id + ' — Agent Decision Review';
    paintDots();
    syncFilters();
    /* Roving tabindex: the 36 task buttons were 36 tab stops, so a keyboard-only reviewer
       pressed Tab 39 times to reach the first control inside the evidence, on every switch.
       Now the nav is one stop and the arrow keys already move within it. */
    Array.prototype.forEach.call(document.querySelectorAll('.navb'), function (b) {
      var on = b.dataset.go === id;
      b.tabIndex = on ? 0 : -1;
      if (on) b.setAttribute('aria-current', 'true');
      else b.removeAttribute('aria-current');
    });
    var btn = document.querySelector('.navb[data-go="' + id + '"]');
    if (btn && btn.scrollIntoView) btn.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    if (push !== false) {
      try { history.replaceState(null, '', '?task=' + id); } catch (err) {}
      window.scrollTo({ top: 0, behavior: 'instant' });
    }
  }

  if (nav) nav.addEventListener('click', function (e) {
    var b = e.target.closest('button[data-go]'); if (!b) return;
    setPane(b.dataset.go);
  });

  function hop(d) {
    var inNav = nav && document.activeElement && nav.contains(document.activeElement);
    var i = ids.indexOf(body.getAttribute('data-local-pane'));
    setPane(ids[Math.min(ids.length - 1, Math.max(0, (i < 0 ? 0 : i) + d))]);
    if (inNav) {
      var nb = document.querySelector('.navb[data-go="' + body.getAttribute('data-local-pane') + '"]');
      if (nb) nb.focus();
    }
  }
  document.addEventListener('click', function (e) {
    var j = e.target.closest && e.target.closest('button[data-b]'); if (!j) return;
    var pn = document.getElementById('pane-' + body.getAttribute('data-local-pane'));
    if (!pn) return;
    var h = pn.querySelectorAll('h3.stage')[+j.dataset.b];
    if (h) h.scrollIntoView({ block: 'start', behavior: 'instant' });
  });

  var pv = document.getElementById('prev'); if (pv) pv.onclick = function () { hop(-1); };
  var nx = document.getElementById('next'); if (nx) nx.onclick = function () { hop(1); };
  var sn = document.getElementById('seen');
  if (sn) sn.onclick = function () {
    var cur = body.getAttribute('data-local-pane');
    readSet[cur] = readSet[cur] === 2 ? 1 : 2;
    persist(); paintDots();
  };

  document.addEventListener('keydown', function (e) {
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    var tag = (e.target.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea' || e.target.isContentEditable) return;
    if (e.key === 'ArrowRight' || e.key === ']') { hop(1); e.preventDefault(); }
    else if (e.key === 'ArrowLeft' || e.key === '[') { hop(-1); e.preventDefault(); }
  });

  /* The rail hangs below the sticky header, whose height depends on how the
     36 task buttons wrap. Measure it rather than guessing. */
  function topbarH() {
    var tb = document.querySelector('.topbar');
    if (tb) document.documentElement.style.setProperty('--topbar-h', tb.offsetHeight + 'px');
  }
  topbarH();
  window.addEventListener('resize', topbarH);
  if (window.ResizeObserver) {
    var tb = document.querySelector('.topbar');
    if (tb) new ResizeObserver(topbarH).observe(tb);
  }
  setPane(body.getAttribute('data-local-pane') || ids[0], false);

  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('button[data-rf],button[data-rr],button[data-io]');
    if (!b) return;
    if (b.dataset.io) {                       /* open every arguments-and-result on THIS pane */
      var pn = document.getElementById('pane-' + body.getAttribute('data-local-pane'));
      if (!pn) return;
      var on = b.getAttribute('aria-pressed') !== 'true';
      Array.prototype.forEach.call(pn.querySelectorAll('details.rr-io'), function (d) { d.open = on; });
      b.setAttribute('aria-pressed', String(on));
      b.textContent = on ? 'close every argument' : 'open every argument';
      return;
    }
    if (b.dataset.rf) {
      if (b.dataset.rf === 'dec') body.removeAttribute('data-local-rf');
      else body.setAttribute('data-local-rf', b.dataset.rf);
    } else {
      if (b.dataset.rr === 'all') body.removeAttribute('data-local-rr');
      else body.setAttribute('data-local-rr', b.dataset.rr);
    }
    syncFilters();
  });
})();
</script>

</body>
</html>
"""

if __name__ == "__main__":
    main()
