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
# The inverse. `decisions[].role` in the JSON is the kind, per spec 2, so the label has to
# be recoverable from it without a reverse scan of ROLE_CLASS.
ROLE_LABEL_BY_KIND = dict((ROLE_CLASS[r], ROLE_LABEL[r]) for r in ROLE_CLASS)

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


# Bumped on ANY rubric or run-set change (spec 1). BUILD namespaces localStorage and is
# the key the backend de-dupes on, so changing the rubric without bumping it would reload
# a reviewer's stale answers into changed items.
BUILD = "run3"

# Reviewer slots R1..R7. The page generates a column, a name input and a blinding
# CSS rule per slot; ?rv=R3 locks a reviewer to one of them.
SLOTS = 7

# Apps Script /exec URL. While it is the placeholder the page disables Submit and
# leaves Export CSV working, so the instrument is usable before a backend exists.
ENDPOINT = "__ENDPOINT__"


def js_literal(obj):
    """A JSON object safe to inline in a <script>.

    `</script>` anywhere inside a string would close the block early, and `<!--` starts an
    HTML comment that swallows the rest. Both are legal JSON escapes, so the parse is
    unchanged. `ensure_ascii=False` keeps the en-dashes and multiplication signs as one
    UTF-8 byte sequence instead of six ASCII ones -- worth about 6% of the payload, and
    the page declares utf-8.
    """
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return s.replace("</", "<\\/").replace("<!--", "<\\u0021--")


def esc(s):
    """Escape, and disarm `[[`.

    Highlighting is authored as [[real:...]] / [[ct:...]] tokens (spec 2), so a `[[` that
    is already in the source could forge one. `&#91;` renders as `[` and cannot open a
    token. This is the one gate every source string on an HTML path passes through.

    EXPECT THIS GUARD TO FIRE ZERO TIMES, AND DO NOT DELETE IT FOR THAT REASON. On run3
    every `[[` in runs.json decomposes, with nothing left over:

        2,971  well-formed pipeline tokens   (orc 1128, real 919, ct 708, off 216)
           14  inside decisions[].asked_for / .returned, byte-exact and correct
        -----
        2,985  total `[[` in runs.json, and 0 `[&#91;`

    The zero is routing, not luck. All 28 source `[[` sit in the four fields that ship RAW
    -- tool_calls.full_args (14), full_return (9), observation_log.result_summary (4),
    args_summary (1) -- all of it list-of-lists inside recorded Python. The five fields
    that reach an HTML path carry zero: plan_pre_execution, final_text, schema_output,
    prompt_verbatim, observation_log.reasoning.

    So the guard is live with nothing to catch in this batch. Four of those five fields are
    free prose, and one run already writes `[[TARGET]]` in a code block, so a later batch
    whose agent writes a bracket in its reasoning or its plan WILL reach here. What it
    prevents is silent: a forged token renders as a highlight the pipeline never authored,
    which looks like working highlighting and misleads a reviewer about what was
    emphasised. check_schema.py enforces the invariant rather than trusting this comment.
    """
    return html.escape(s or "").replace("[[", "[&#91;")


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


# Everything a lexicon pass must step over: a tag, and a token an earlier pass authored.
_SKIP_RE = re.compile(r"<[^>]*>|\[\[(?:real|off|orc|ct):[^\[\]<>]*\]\]")


def _sub_outside_tags(rx, repl, t):
    """Apply rx only to text that is in neither a tag nor an already-authored token.

    The three lexicons run in sequence over the same string, so pass 2 sees pass 1's
    output. That was harmless until the stage tooltip started naming the checkpoint:
    TP_RE wrote title="... Zebrahub Decima stage heads", ORACLE_RE then matched inside
    that attribute and wrote a <mark> into it, whose class quote closed the title early.
    2,218 nested marks, caught by the tag-balance count.

    Authoring tokens removes that mechanism at the root -- a token carries no attribute,
    so there is no attribute text for a later pass to match inside. The skip stays as the
    second line of defence, and now also covers token payloads: without it ORACLE_RE
    would happily rewrite the inside of [[ct:...]].
    """
    out, i = [], 0
    for m in _SKIP_RE.finditer(t):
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
        return "[[%s:%s]]" % ("real" if tok in REAL_TP else "off", m.group(0))

    if ct_re is None or ct_re.stages:
        t = _sub_outside_tags(TP_RE, tp, t)
    t = _sub_outside_tags(ORACLE_RE, lambda m: "[[orc:%s]]" % m.group(0), t)
    if ct_re is not None and ct_re.ct_re is not None:
        t = _sub_outside_tags(ct_re.ct_re, lambda m: "[[ct:%s]]" % m.group(0), t)
    return t


def build_ct_re(item_labels):
    """Per-item celltype lexicon: precise, and immune to the `fin` problem."""
    labs = [l for l in {str(x).strip() for x in item_labels}
            if l and l.lower() not in CT_STOP and len(l) > 3
            and not re.search(r"[<>&\"\[\]]", l)]
    if not labs:
        return None
    labs.sort(key=len, reverse=True)
    pat = "|".join(re.escape(l).replace(r"\ ", r"[ \-_]") for l in labs)
    return re.compile(r"(?<![A-Za-z])(" + pat + r")(?![A-Za-z])", re.I)


# ---- authored tokens -> markup ----------------------------------------------
# Spec 2: the pipeline authors [[real:16 hpf]] / [[off:48 hpf]] / [[orc:DanioDecima]] /
# [[ct:notochord]] into the content strings; the renderer converts them. The JSON keeps
# the tokens; the built HTML page converts them here so its panes are unchanged.
TOKEN_RE = re.compile(r"\[\[(real|off|orc|ct):([^\[\]<>]*)\]\]")


def tokens_to_html(t):
    def one(m):
        kind, txt = m.group(1), m.group(2)
        if kind in ("real", "off"):
            title = ("one of " if kind == "real" else "not one of ") + TP_VOCAB
            return '<mark class="%s" title="%s">%s</mark>' % (
                "tp-real" if kind == "real" else "tp-off", title, txt)
        return '<mark class="%s">%s</mark>' % ("orc-n" if kind == "orc" else "ct", txt)
    return TOKEN_RE.sub(one, t or "")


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
    ("ORACLE", "Oracle & objective", r"oracle|objective"),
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
def plan_data(plan, ct_re):
    """Spec 2 runs[].plan: one entry per stated block, in the fixed family order, plus a
    body-null entry for every core family the run never stated. The spine is the point --
    an absence is only visible if it keeps the position it belongs in. Verified 33-36/37.
    """
    blocks = parse_plan(plan)
    if not blocks:
        return []
    by_fam = OrderedDict()
    for (fam, label), lines in blocks.items():
        by_fam.setdefault(fam, []).append((label, "\n".join(lines)))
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
def lane_key(role, aid):
    return f"{role or 'orchestrator'}::{aid or '-'}"


def timeline_data(tc_recs):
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
            "tally": ", ".join("%d\u00d7%s" % (c, t) for t, c in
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
            'Tool calls occupy <b>%d%%</b> of it \u2014 the rest is the model thinking '
            'between calls. Lanes overlap, so these are concurrent tracks, not a sequence: '
            'durations are interval unions and must never be added together. A dashed bar '
            'is a <em>delegation</em> \u2014 its span contains a sub-agent\'s entire run, so '
            'it is excluded from the caller\'s own-work total. '
            'Gridlines mark the quarters of the wall clock and every lane shares that '
            'scale. Any call shorter than <b>%s</b> is drawn at the same minimum width, so '
            'the shortest bars are not to scale against each other \u2014 hover one for its '
            'real duration.</p>' % (esc(tl["wall"]), tl["tool_pct"], esc(tl["bar_floor"])))
    return note + "".join(rows)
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


def decisions_data(obs, trace_calls, ct_re, plan=""):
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
            s += ('<i class="trim"> \u2026 %s more characters, trimmed</i>'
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


def conclusion_data(so, ct_re):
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
    return tokens_to_html("".join(rows))



def main():
    index = {}
    for r in jsonl(RUN3 / "runs.jsonl"):
        index[r.get("item_id")] = r

    # Measured, not asserted, so the "not shown" footnote cannot drift from the data.
    rt_total = rt_empty = 0

    runs = []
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

        # A role entry per role that actually appears in this run, in the run's own order.
        rc = OrderedDict()
        for d in decs:
            rc[d["role"]] = rc.get(d["role"], 0) + 1

        runs.append({
            "id": item,
            # Kept in the data and never rendered: the pipeline needs the tier and a
            # reviewer who sees "tier F" reads the pane as catch-the-flaw (spec 9 H3).
            "tier": tr.get("tier") or meta.get("tier"),
            "species": meta.get("species") or tr.get("species"),
            "task": tr.get("prompt_verbatim") or "",
            "meta": {"tool_calls": len(calls), "sub_agents": n_sub,
                     "recorded_decisions": n_r, "wall": wall_txt},
            "counts": {"recorded": n_r, "all": len(decs), "failed": n_fail},
            "roles": [{"cls": k, "label": ROLE_LABEL_BY_KIND.get(k, k), "n": v}
                      for k, v in rc.items()],
            "plan": plan_items,
            "timeline": tl,
            "decisions": decs,
            "conclusion": conclusion_data(so, ct_re),
            "closing_html": md(tr.get("final_text"), ct_re, drop_json_fence=True),
            # The four facts every claim in block 3 is checked against, kept on screen.
            # No tokens: claim_strip escapes and does not highlight.
            "claim_html": claim_strip(so),
        })

        # Panes, the nav, the rubric list and the pane-visibility CSS are all
        # built by the renderer in the page, in one loop over DESIGNBENCH.runs.
        # Adding a run to the data therefore adds a pane with no other change --
        # which is the point, and is not true of a build-time loop.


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

    for ph in ("{{DATA}}", "{{CONFIG}}", "{{CSS}}", "{{RENDERER}}",
               "{{TRANSPORT}}", "{{GLUE}}"):
        if ph not in TEMPLATE:
            raise SystemExit(
                "TEMPLATE has no %s placeholder. str.replace on a missing placeholder is a "
                "silent no-op, so this would have shipped a page with that section empty "
                "and exited 0." % ph)

    # SLOTS is the number of reviewer columns the page generates. BUILD namespaces
    # localStorage and is the key the backend de-dupes on, so any change to the
    # rubric or the run set must bump it: reloading a saved blob into a changed
    # rubric would silently attach old answers to different questions.
    config = {"SLOTS": SLOTS, "BUILD": BUILD, "ENDPOINT": ENDPOINT}
    out = (TEMPLATE
           .replace("{{DATA}}", js_literal(data))
           .replace("{{CONFIG}}", js_literal(config))
           .replace("{{CSS}}", SCORING_CSS)
           .replace("{{RENDERER}}", RENDERER_JS)
           .replace("{{TRANSPORT}}", TRANSPORT_JS)
           .replace("{{GLUE}}", GLUE_JS))
    if "{{" in out:
        raise SystemExit("unfilled placeholder survived into the build: %r"
                         % out[out.find("{{"):out.find("{{") + 60])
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

  /* Pane visibility is generated by the renderer from the run ids, so adding a
     run needs no CSS edit here. */
  .pane{display:none}
  tr[data-flash] th.ic{box-shadow:inset 3px 0 0 var(--accent)}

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

{{CSS}}

  :focus-visible{outline:2px solid var(--accent);outline-offset:2px}
  @media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
</style>
</head>
<body>

<div class="topbar">
  <div class="brand">Agent Decision Review<span>CRE-DesignBench &middot; run3</span></div>
  <div class="where">
    <button class="step" id="prev" title="Previous task (left arrow)" aria-label="Previous task">&#8592;</button>
    <div class="wh-t"><b id="curid">&mdash;</b><span id="curn">of &mdash;</span></div>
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
  <!-- Filled by the renderer from SLOTS: the picker, one name input per slot, and
       the two data controls. Only the active reviewer's name input lays out. -->
  <div class="whoami" id="whoami"></div>
  <nav class="nav" id="nav" aria-label="Tasks"></nav>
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
    <p>There are <b id="nruns">&mdash;</b> runs here and <b id="nitems">&mdash;</b> items to
    answer on each. Score in block 6 of each pane; your answers save in this browser as you
    go, and nothing you enter is visible to another reviewer.</p>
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

  <!-- Carries its own measurement, taken at build time from the traces, so the
       footnote cannot drift from the data the way a hand-written count does. -->
  <p class="absent" id="absent"></p>

  <noscript><p class="nojs"><b>This page needs JavaScript.</b> The runs, the evidence
  and the scoring grid are all built in the browser from one data object, so with
  scripting off you get this notice and nothing else. No network access is needed:
  everything except the Submit button works offline.</p></noscript>

  <aside class="rail" id="rail" aria-label="Rubric for the task on screen">
    <div class="rail-h">Scoring <b id="railid">&mdash;</b>
      <span><b id="nitems2">&mdash;</b> items &middot; click one to jump to its row</span>
      <button class="tb rh-t" id="hints" aria-pressed="false"
              title="Show the how-to-judge note for each item.">how to judge</button></div>
    <ol class="rail-l"></ol>
    <p class="rail-f" id="railprog"></p>
    <details class="claim"><summary class="cs-h">What this run says it did &middot; block 4</summary>
      <div id="claim"></div></details>
  </aside>

  <div id="panes"></div>
</div>

<!-- The frozen data contract (spec 2). It sits after the panes so it does not delay
     first paint, and before the behaviour block so any renderer added there sees it. -->
<script id="designbench-data">window.DESIGNBENCH={{DATA}};</script>
<script id="designbench-config">window.DBCONFIG={{CONFIG}};</script>

<script id="designbench-renderer">
{{RENDERER}}
</script>

<script id="designbench-transport">
{{TRANSPORT}}
</script>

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
    var src = document.querySelector('#pane-' + CSS.escape(id) +
                                     ' template.claim-src');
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
    var btn = document.querySelector('.navb[data-go="' + CSS.escape(id) + '"]');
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
      var nb = document.querySelector('.navb[data-go="' +
        CSS.escape(body.getAttribute('data-local-pane') || '') + '"]');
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

{{GLUE}}
})();
</script>

</body>
</html>
"""

# ---- payloads injected into TEMPLATE ---------------------------------------
# Kept as raw strings so a backslash in the JavaScript survives verbatim, and
# appended after TEMPLATE so the document reads top to bottom in one file.

SCORING_CSS = r"""  /* ---- reviewer bar, in the topbar --------------------------------------
     The rail's height budget is 100vh minus the topbar, so anything added here
     is taken out of the rail. Seven visible 6rem name inputs cost a whole row,
     which is why only the active reviewer's input lays out: .slot is
     display:none here and the generated per-slot rule turns one of them on. */
  .whoami{display:flex;align-items:center;gap:.4rem;flex-wrap:wrap}
  .whoami .lab{font-family:var(--mono);font-size:.66rem;letter-spacing:.1em;
               text-transform:uppercase;color:var(--ink-faint)}
  .rvpick{display:flex;gap:.18rem}
  .rvpick button{font-family:var(--mono);font-size:.78rem;font-weight:700;cursor:pointer;
                 border:1px solid var(--rule);background:var(--paper);color:var(--ink-faint);
                 padding:.2rem .44rem;border-radius:3px}
  .rvpick button[aria-pressed="true"]{background:var(--accent);border-color:var(--accent);
                                      color:var(--card)}
  .rvpick button:disabled{opacity:.32;pointer-events:none}
  .slot{display:none;align-items:center;gap:.25rem}
  .sl-k{font-family:var(--mono);font-size:.68rem;color:var(--ink-faint);font-weight:700}
  .sl-n{font-size:.84rem;width:7rem;padding:.18rem .35rem;border:1px solid var(--rule);
        border-radius:3px;background:var(--paper);color:var(--ink);font-family:var(--body)}
  #submitbtn:disabled{opacity:.45;cursor:not-allowed}
  /* Reviewers never get Reveal: it is an organiser control and the ?rv= lock hides
     it outright. Hidden until a reviewer is chosen so it cannot be clicked first. */
  #reveal{display:none}
  body[data-local-reviewer] #reveal,body[data-local-reveal="1"] #reveal{display:inline-block}

  /* ---- block 6: the scoring panel -------------------------------------- */
  .sc-stage{margin-top:2.4rem}
  .scoring{max-width:1100px}
  .sc-card{background:var(--card);border:1px solid var(--rule);
           border-top:3px solid var(--accent);border-radius:4px;padding:.9rem 1.1rem}
  .sc-h{font-family:var(--display);font-size:1.18rem;font-weight:600;margin:0 0 .25rem}
  .sc-note{font-size:.89rem;color:var(--ink-soft);margin:0 0 .55rem;max-width:92ch}
  .pickfirst{display:none;font-size:.92rem;color:var(--warn);font-weight:600;
             margin:.2rem 0 .5rem}
  body:not([data-local-reviewer]):not([data-local-reveal="1"]) .pickfirst{display:block}
  body:not([data-local-reviewer]):not([data-local-reveal="1"]) .grid{opacity:.4}
  .scroll{overflow-x:auto;border:1px solid var(--rule);border-radius:3px}
  table.grid{border-collapse:collapse;width:100%;font-size:.9rem}
  table.grid th,table.grid td{padding:.42rem .55rem;
                              border-bottom:1px solid var(--rule-soft);
                              vertical-align:top;text-align:left}
  table.grid tr:last-child td,table.grid tr:last-child th{border-bottom:0}
  .ic{width:4.4rem;font-family:var(--mono);font-size:.78rem;font-weight:700;
      color:var(--accent-ink);white-space:nowrap}
  .il{width:20rem}
  .ilab{display:block;font-weight:600;font-size:.9rem}
  .ihint{display:block;font-size:.79rem;color:var(--ink-faint);line-height:1.4;
         margin-top:.12rem}
  /* Every slot's column is in the DOM and empty; the generated rule shows exactly
     one. The page is static and no column is ever populated at build time, so the
     hidden columns carry nothing to leak. */
  td.sc{display:none;width:15.5rem;border-left:1px solid var(--rule-soft)}
  .opts{display:flex;gap:.18rem}
  .opts-b{margin-top:.18rem}
  .opt{flex:1;position:relative;cursor:pointer}
  .opt input{position:absolute;opacity:0;width:100%;height:100%;margin:0;cursor:pointer}
  .opt span{display:block;text-align:center;font-family:var(--mono);font-size:.74rem;
            font-weight:700;padding:.26rem .1rem;border:1px solid var(--rule);
            border-radius:3px;color:var(--ink-faint);background:var(--paper);
            white-space:nowrap}
  .opts-b .opt span{font-size:.65rem;font-weight:600;padding:.2rem .1rem}
  .opt input:focus-visible+span{outline:2px solid var(--accent);outline-offset:1px}
  .o-y input:checked+span{background:var(--yes-wash);border-color:var(--yes);color:var(--yes)}
  .o-n input:checked+span{background:var(--no-wash);border-color:var(--no);color:var(--no)}
  /* The two n/a values must not look like one control with a suffix: NA-agent is
     counted as No by the analysis and NA-item is not, so they are read differently.
     NA-agent therefore borrows the No family's hue, and abstain sits apart. */
  .o-nai input:checked+span{background:var(--na-wash);border-color:var(--na);color:var(--na)}
  .o-naa input:checked+span{background:var(--no-wash);border-color:var(--no);
                            color:var(--no);border-style:dashed}
  .o-ab input:checked+span{background:var(--vio-wash);border-color:var(--vio);color:var(--vio)}
  .cmt{display:block;margin-top:.25rem;min-height:1.5rem;font-size:.82rem;
       border:1px solid var(--rule-soft);border-radius:3px;padding:.2rem .35rem;
       background:var(--paper);line-height:1.4}
  .cmt:empty::before,.quote:empty::before{content:attr(data-ph);color:var(--ink-faint);
                                          font-style:italic}
  .cmt:focus,.quote:focus{outline:2px solid var(--accent)}
  /* Spec 9 H6. The mark is set by the transport layer, which also blocks
     Mark-complete while any required note is missing. */
  td.sc[data-needcmt="1"] .cmt{border-color:var(--warn);background:var(--warn-wash)}
  td.sc[data-needcmt="1"] .cmt:empty::before{content:"why? — required for this answer";
                                             color:var(--warn);font-style:normal;
                                             font-weight:600}

  .sc-key{margin-top:.7rem;padding:.55rem .7rem;background:var(--sunk);border-radius:3px;
          font-size:.8rem;color:var(--ink-soft);display:grid;gap:.2rem;max-width:96ch}
  .sc-key>b{font-family:var(--mono);font-size:.64rem;letter-spacing:.09em;
            text-transform:uppercase;color:var(--ink-faint);font-weight:700}
  .sc-key span b{font-family:var(--mono);font-size:.74rem;padding:.05em .3em;
                 border-radius:2px;margin-right:.3rem}
  .k-y{background:var(--yes-wash);color:var(--yes)}
  .k-n{background:var(--no-wash);color:var(--no)}
  .k-nai{background:var(--na-wash);color:var(--na)}
  .k-naa{background:var(--no-wash);color:var(--no)}
  .k-ab{background:var(--vio-wash);color:var(--vio)}
  .sc-key-n{border-top:1px solid var(--rule);padding-top:.28rem;margin-top:.12rem}

  .sc-foot{margin-top:.8rem;border-top:1px solid var(--rule-soft);padding-top:.65rem;
           display:flex;flex-direction:column;gap:.45rem;max-width:96ch}
  .wrongbox{display:flex;align-items:flex-start;gap:.45rem;font-size:.88rem;cursor:pointer}
  .wrongbox input{display:none;margin:.2rem 0 0}
  .quote-lab{font-family:var(--mono);font-size:.66rem;letter-spacing:.09em;
             text-transform:uppercase;color:var(--ink-faint)}
  .quote{display:block;min-height:2.3rem;font-size:.86rem;border:1px solid var(--rule);
         border-radius:3px;padding:.3rem .4rem;background:var(--paper)}
  .done-row{display:flex;align-items:center;gap:.55rem}
  .done{font-size:.9rem;font-weight:600;cursor:pointer;background:var(--accent);
         color:var(--card);border:0;border-radius:3px;padding:.45rem .8rem;
         font-family:var(--body)}
  .donemark{font-family:var(--mono);font-size:.72rem;font-weight:700;color:var(--yes);
            background:var(--yes-wash);padding:.2rem .45rem;border-radius:3px}

  /* Organiser view only. Reviewers never reach it: ?rv= hides the control. */
  body[data-local-reveal="1"] td.sc{display:table-cell}
  body[data-local-reveal="1"] .wrongbox input{display:inline-block}
  body[data-local-reveal="1"] .slot{display:flex}
  body[data-local-reveal="1"] td.sc::before{content:attr(data-rv);display:block;
    font-family:var(--mono);font-size:.62rem;color:var(--ink-faint);margin-bottom:.14rem}

  /* ---- rail: per-item progress, and a click that goes to the row --------
     One 6px dot inside the existing line, so the rail's measured height does not
     change. A rail item is a jump to the grid row it names. */
  .ri{position:relative}
  .ri-c{cursor:pointer}
  .ri[data-scored]>.ri-c::after{content:"";position:absolute;left:-.5rem;top:.42em;
    width:.36rem;height:.36rem;border-radius:50%;background:var(--yes)}
  .ri[data-scored="need"]>.ri-c::after{background:var(--warn)}
  .rail-f b{font-family:var(--mono);font-weight:700;color:var(--accent-ink)}

  /* The save-state pill and the persistent storage warning, both owned by the
     transport layer. The warning is not a flash: if this browser cannot save,
     the reviewer's only route out is Export, and they have to be told so. */
  #dbt-pill{position:fixed;right:14px;bottom:14px;z-index:9999;padding:.4rem .8rem;
            border-radius:999px;font:600 .78rem/1.2 var(--body);color:#fff;
            background:var(--accent-ink);box-shadow:0 2px 10px rgba(0,0,0,.18);
            transition:opacity .4s;pointer-events:none}
  #dbt-warn{position:fixed;left:50%;transform:translateX(-50%);bottom:14px;z-index:10000;
            max-width:min(46rem,92vw);padding:.6rem .9rem;border-radius:4px;
            background:var(--no-wash);border:1px solid var(--no);
            border-left:4px solid var(--no);color:var(--ink);font-size:.86rem;
            box-shadow:0 4px 18px rgba(0,0,0,.22)}

  .nojs{margin:0 0 1.1rem;padding:.8rem 1rem;background:var(--warn-wash);
        border:1px solid var(--warn-rule);border-left:3px solid var(--warn);
        border-radius:3px;font-size:.93rem;max-width:96ch}"""

# The renderer. Builds every pane, the nav, the rubric rail, the reviewer bar and
# the generated CSS from DESIGNBENCH.runs.
RENDERER_JS = r"""/* ============================================================================
   Renderer. Everything on screen below the topbar is built here, in a loop over
   window.DESIGNBENCH.runs. Adding a run to the data adds a pane, a nav button, a
   pane-visibility CSS rule and a scoring panel, with no other change.

   Ported from the Python builders it replaces (plan_card / workflow_view /
   reasoning_rows / verdict_view in make_review_v2.py). Class names, markup shape
   and the highlight palette are unchanged on purpose: the CSS and the two UX
   rounds behind it are the part that was measured.

   Two rules the data model imposes, both load-bearing:
     * every string except `asked_for` and `returned` is pipeline-escaped HTML
       and may carry [[real:...]] tokens -> tokensToHtml, then innerHTML.
     * `asked_for` and `returned` are verbatim tool I/O, shipped RAW so recorded
       Python survives byte-exact -> textContent, never innerHTML.
   ============================================================================ */
(function () {
  'use strict';

  var DB = window.DESIGNBENCH || { runs: [], rubric: [] };
  var RUNS = DB.runs || [];
  var RUBRIC = DB.rubric || [];
  var CFG = window.DBCONFIG || { SLOTS: 7, BUILD: 'run3', ENDPOINT: '__ENDPOINT__' };
  var SLOTS = CFG.SLOTS;
  var body = document.body;

  /* ---- highlight tokens -> marks -----------------------------------------
     The token grammar excludes < and > inside the payload, so a token can never
     straddle a tag and this substitution cannot nest a mark inside an attribute.
     That was a real bug once: a lexicon that matched inside a title= attribute
     wrote 2,218 nested marks. The pipeline escapes any literal [[ to &#91;&#91;
     so a run that talks about brackets does not become markup here. */
  var TOKEN_RE = /\[\[(real|off|orc|ct):([^\[\]<>]*)\]\]/g;
  var TP_VOCAB = DB.tp_vocab || 'the stage vocabulary';

  function tokensToHtml(t) {
    if (!t) return '';
    return String(t).replace(TOKEN_RE, function (_m, kind, txt) {
      if (kind === 'real' || kind === 'off') {
        return '<mark class="' + (kind === 'real' ? 'tp-real' : 'tp-off') +
               '" title="' + (kind === 'real' ? 'one of ' : 'not one of ') + TP_VOCAB +
               '">' + txt + '</mark>';
      }
      return '<mark class="' + (kind === 'orc' ? 'orc-n' : 'ct') + '">' + txt + '</mark>';
    });
  }

  /* Attribute-safe escape, for the few places a data string becomes an
     attribute value rather than element content. */
  function att(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }
  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  function el(tag, cls, htmlOrNull) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (htmlOrNull != null) n.innerHTML = htmlOrNull;
    return n;
  }

  /* ---- block 1: the plan spine -------------------------------------------
     Consecutive entries of one family share one block, and a family whose every
     entry has a null body gets the `miss` treatment. The absence is the point:
     it is only visible if it keeps the position it belongs in. */
  function renderPlan(items) {
    if (!items || !items.length) {
      return '<p class="none">No plan was recorded for this run.</p>';
    }
    var out = [], i = 0;
    while (i < items.length) {
      var fam = items[i].family, j = i, parts = [], allMiss = true;
      while (j < items.length && items[j].family === fam) {
        var e = items[j];
        if (e.body == null) {
          parts.push('<p class="none">not stated</p>');
        } else {
          allMiss = false;
          if (e.label) parts.push('<div class="pb-lab">' + esc(e.label) + '</div>');
          parts.push(tokensToHtml(e.body));
        }
        j++;
      }
      out.push('<div class="pblock' + (allMiss ? ' miss' : '') + '">' +
               '<div class="pb-fam">' + esc(fam) + '</div>' +
               '<div class="pb-body">' + parts.join('') + '</div></div>');
      i = j;
    }
    return out.join('');
  }

  /* ---- block 2: who did what, and when ----------------------------------- */
  function renderTimeline(tl) {
    if (!tl || !tl.lanes || !tl.lanes.length) {
      return '<p class="none">No execution log for this run.</p>';
    }
    var note = '<p class="wf-note">Wall clock <b>' + esc(tl.wall) + '</b>. ' +
      'Tool calls occupy <b>' + tl.tool_pct + '%</b> of it — the rest is the model ' +
      'thinking between calls. Lanes overlap, so these are concurrent tracks, not a ' +
      'sequence: durations are interval unions and must never be added together. A ' +
      'dashed bar is a <em>delegation</em> — its span contains a sub-agent\'s entire ' +
      'run, so it is excluded from the caller\'s own-work total. Gridlines mark the ' +
      'quarters of the wall clock and every lane shares that scale. Any call shorter ' +
      'than <b>' + esc(tl.bar_floor) + '</b> is drawn at the same minimum width, so the ' +
      'shortest bars are not to scale against each other — hover one for its real ' +
      'duration.</p>';
    var rows = tl.lanes.map(function (ln) {
      var bars = (ln.bars || []).map(function (b) {
        var deleg = b.tool === 'Agent';
        return '<span class="bar' + (b.err ? ' err' : '') + (deleg ? ' deleg' : '') +
               '" title="' + att(b.tool) + ' &mdash; ' + att(b.dur) +
               (deleg ? ' (delegated; contains a sub-agent)' : '') +
               '" style="left:' + b.left + '%;width:' + b.width + '%"></span>';
      }).join('');
      var delegTxt = ln.deleg ? ' &middot; ' + ln.deleg + ' delegated' : '';
      var aidTxt = ln.agent_id ? ' &middot; ' + esc(ln.agent_id) : '';
      return '<details class="lane l-' + esc(ln.kind) + '" open><summary>' +
             '<span class="ln-role">' + esc(ln.role) + '</span>' +
             '<span class="ln-meta">' + ln.calls + ' calls &middot; own work ' +
             esc(ln.own_work) + delegTxt + ' &middot; span ' + esc(ln.span) + aidTxt +
             '</span></summary><div class="ln-body"><div class="ln-track">' + bars +
             '</div><p class="ln-tally">' + esc(ln.tally) + '</p></div></details>';
    }).join('');
    return note + rows;
  }

  /* ---- block 3: every decision it recorded -------------------------------
     `asked_for` and `returned` are set with textContent by the caller, so the
     two <code> elements are emitted empty and filled afterwards. */
  function renderDecisions(pane, decs) {
    var list = pane.querySelector('.rlist');
    if (!decs || !decs.length) {
      list.innerHTML = '<p class="none">No calls were recorded for this run.</p>';
      return;
    }
    var frag = document.createDocumentFragment();
    decs.forEach(function (d) {
      var durTxt = d.dur ? '&middot; ' + esc(d.dur) : '';
      var failTxt = d.ok ? '' : ' &middot; <b class="bad">failed</b>';
      var why;
      if (!d.is_decision) {
        why = '<p class="rr-nowhy">No reason recorded for this call.</p>';
      } else if (d.dup) {
        /* 31 of 36 runs paste the plan verbatim into the first call's reasoning
           field. Block 1 already renders it; collapsed so it is not read twice. */
        why = '<details class="rr-dup"><summary>This is the plan from block 1, repeated ' +
              'word for word. Collapsed so you do not read it twice.</summary>' +
              '<div class="rr-why">' + tokensToHtml(d.why_html) + '</div></details>';
      } else {
        why = '<div class="rr-why">' + tokensToHtml(d.why_html) + '</div>';
      }
      var row = el('div', 'rrow',
        '<div class="rr-head">' +
        '<span class="rr-who r-' + esc(d.role) + '">' +
        esc((DB.role_labels || {})[d.role] || d.role) + '</span>' +
        '<span class="rr-tool">' + esc(d.tool) + '</span>' +
        '<span class="rr-meta">step ' + esc(String(d.step)) + ' ' + durTxt + failTxt +
        '</span></div>' + why +
        '<details class="rr-io"><summary>arguments &amp; result</summary>' +
        '<div class="io"><span class="io-k">asked for</span><code></code></div>' +
        '<div class="io"><span class="io-k">came back</span><code></code></div>' +
        '</details>');
      row.setAttribute('data-hasr', d.is_decision ? '1' : '0');
      row.setAttribute('data-role', d.role);
      row.setAttribute('data-ok', d.ok ? '1' : '0');
      var codes = row.querySelectorAll('.rr-io code');
      fillIO(codes[0], d.asked_for, d.asked_for_trim);
      fillIO(codes[1], d.returned, d.returned_trim);
      frag.appendChild(row);
    });
    list.innerHTML = '';
    list.appendChild(frag);
  }

  function fillIO(code, text, trim) {
    code.textContent = text == null ? '' : String(text);
    if (trim) {
      var i = el('i', 'trim');
      i.textContent = ' … ' + Number(trim).toLocaleString('en-US') +
                      ' more characters, trimmed';
      code.appendChild(i);
    }
  }

  /* ---- block 4: what it concluded ----------------------------------------
     Typed off runs[].conclusion, which carries two fields the old raw-schema
     renderer dropped. `off_target_excluded` is the whole of BIO-6 -- the pilot's
     inverted-lineage run put the real target population in the exclusion list --
     and `prior` is what DEC-1 asks about. A reviewer who cannot see them cannot
     score those two items. */
  function renderVerdict(c) {
    if (!c) return '<p class="none">No structured verdict.</p>';
    var rows = [];
    function row(lab, bodyHtml, head) {
      if (!bodyHtml) return;
      rows.push('<div class="vrow' + (head ? ' vd-head' : '') + '">' +
                '<div class="v-k">' + lab + '</div>' +
                '<div class="v-v">' + bodyHtml + '</div></div>');
    }
    function p(v) { return v ? '<p>' + v + '</p>' : ''; }
    function ul(a) {
      if (!a || !a.length) return '';
      return '<ul class="v-list">' + a.map(function (x) {
        return '<li>' + x + '</li>';
      }).join('') + '</ul>';
    }
    function kv(k, vHtml) {
      return '<div class="v-kv"><span class="v-kk">' + esc(k) + '</span>' +
             '<div class="v-kv-v">' + vHtml + '</div></div>';
    }

    row('Verdict', p(c.verdict), true);
    row('Why', p(c.why));

    var tp = c.target_population || {};
    var tpParts = [];
    if ((tp.cell_types || []).length) tpParts.push(kv('cell types', ul(tp.cell_types)));
    if ((tp.timepoints || []).length) tpParts.push(kv('timepoints', ul(tp.timepoints)));
    row('Target population', tpParts.join(''));

    row('Off-target excluded', ul(c.off_target_excluded));
    row('Objective', p(c.objective));

    if (c.prior) {
      var pk = Object.keys(c.prior).filter(function (k) { return c.prior[k]; });
      if (pk.length) {
        row('Prior / seed', pk.map(function (k) {
          return kv(String(k).replace(/_/g, ' '), p(c.prior[k]));
        }).join(''));
      }
    }

    row('Rationale', p(c.rationale));

    var cf = c.confidence || {};
    var cfParts = [];
    if (cf.value != null) cfParts.push('<p class="v-num">' + esc(String(cf.value)) + '</p>');
    if (cf.basis) cfParts.push(p(cf.basis));
    row('Confidence', cfParts.join(''));

    row('Limitations it noted', ul(c.limitations));

    var o = c.oracle_used || {};
    var ok2 = ['name', 'atlas', 'version'].filter(function (k) { return o[k]; });
    if (ok2.length) {
      row('Oracle used', ok2.map(function (k) { return kv(k, p(o[k])); }).join(''));
    }
    row('Sequences', '<p>' + (c.sequences || 0) + ' produced</p>');
    return tokensToHtml(rows.join(''));
  }

  /* ---- the scoring panel -------------------------------------------------
     DOM contract, spec 4. The analysis pipeline and the persistence layer both
     key off these exact names and attributes, so they are not cosmetic:
       input[name="{RUN}__{CODE}__{RV}"]   radios
       input[name="{RUN}__WRONG__{RV}"]    false-premise flag
       td.sc[data-rv]                      the reviewer column
       [data-q] [data-done] [data-donemark]

     Every slot's column ships in the DOM and empty, hidden by CSS. That is sound
     here and not the weak blinding it would be in a shared live document: the
     page is static, no column is ever populated at build time, marks live only
     in that browser's localStorage, and ?rv= locks the reviewer. No reviewer's
     answers ever exist in another's copy.

     Five score values, not three (spec 9 H1 + H2):
       Y | N | NA-item | NA-agent | ABSTAIN
     NA-item is inapplicable by item design. NA-agent is "the agent never created
     the opportunity" and the pipeline counts it as No, so attempting less cannot
     raise a score. ABSTAIN is missing data -- outside the reviewer's expertise --
     and is not a judgement at all. */
  var OPTS_A = [
    ['Y', 'Y', 'o-y', 'Yes.'],
    ['N', 'N', 'o-n', 'No.']
  ];
  var OPTS_B = [
    ['NA-item', 'n/a item', 'o-nai', 'Not applicable by the item\'s own design — this ' +
      'item cannot apply to this run (e.g. BIO-3 when the run makes no impossibility ' +
      'claim). A substantive judgement.'],
    ['NA-agent', 'n/a agent', 'o-naa', 'The agent never created the opportunity ' +
      '(e.g. DEC-3 when nothing failed). Counted as No by the analysis, and its rate ' +
      'reported separately, so a run cannot score higher by attempting less.'],
    ['ABSTAIN', 'abstain', 'o-ab', 'Outside my expertise. Missing data, not a judgement, ' +
      'and different from either n/a. Analysed as absent, never as No.']
  ];

  /* The five values are new and two of them are new distinctions, so the page has
     to say what they mean where the reviewer answers -- not only in a tooltip. */
  var SC_KEY =
    '<div class="sc-key"><b>What the five answers mean</b>' +
    '<span><b class="k-y">Y</b> yes</span>' +
    '<span><b class="k-n">N</b> no</span>' +
    '<span><b class="k-nai">n/a item</b> the item cannot apply to this run, by its own ' +
    'design. A judgement.</span>' +
    '<span><b class="k-naa">n/a agent</b> the agent never created the opportunity. ' +
    'The analysis counts this as <b>No</b> and reports its rate, so a run cannot score ' +
    'higher by attempting less.</span>' +
    '<span><b class="k-ab">abstain</b> outside your expertise. Missing data, not a ' +
    'judgement — analysed as absent, never as No.</span>' +
    '<span class="sc-key-n">A <b>why?</b> note is required on N, n/a item and n/a ' +
    'agent, and optional on Y and abstain.</span></div>';

  function renderScoring(run) {
    var wrap = el('div', 'scoring');
    var card = el('div', 'sc-card');
    card.appendChild(el('h3', 'sc-h', 'Score ' + esc(run.id)));
    card.appendChild(el('p', 'sc-note',
      'Every mark saves in this browser as you click. A <b>why?</b> note is required ' +
      'whenever you answer No or either n/a — those are the marks the analysis has ' +
      'to be able to read back. Use <em>Mark complete</em> when you are done with this run.'));
    card.appendChild(el('p', 'pickfirst', 'Pick which reviewer you are, top left.'));

    var scroll = el('div', 'scroll');
    var tbl = document.createElement('table');
    tbl.className = 'grid';
    var tb = document.createElement('tbody');

    RUBRIC.forEach(function (it) {
      var tr = document.createElement('tr');
      tr.setAttribute('data-code', it.code);
      var th = el('th', 'ic', esc(it.code));
      th.setAttribute('scope', 'row');
      tr.appendChild(th);
      tr.appendChild(el('td', 'il',
        '<span class="ilab">' + esc(it.label) + '</span>' +
        '<span class="ihint">' + esc(it.hint) + '</span>'));
      for (var s = 1; s <= SLOTS; s++) {
        var rv = 'R' + s;
        var nm = run.id + '__' + it.code + '__' + rv;
        function optHtml(o) {
          return '<label class="opt ' + o[2] + '" title="' + att(o[3]) + '">' +
                 '<input type="radio" name="' + att(nm) + '" value="' + o[0] + '">' +
                 '<span>' + o[1] + '</span></label>';
        }
        var td = el('td', 'sc',
          '<div class="opts">' + OPTS_A.map(optHtml).join('') + '</div>' +
          '<div class="opts opts-b">' + OPTS_B.map(optHtml).join('') + '</div>' +
          '<span class="cmt" contenteditable="true" role="textbox" data-ph="why?" ' +
          'aria-label="Comment for ' + att(it.code) + '"></span>');
        td.setAttribute('data-rv', rv);
        tr.appendChild(td);
      }
      tb.appendChild(tr);
    });
    tbl.appendChild(tb);
    scroll.appendChild(tbl);
    card.appendChild(scroll);
    card.insertAdjacentHTML('beforeend', SC_KEY);

    var foot = el('div', 'sc-foot');
    var wb = el('label', 'wrongbox');
    var boxes = '';
    for (var k = 1; k <= SLOTS; k++) {
      boxes += '<input type="checkbox" name="' + att(run.id) + '__WRONG__R' + k +
               '" data-rv="R' + k + '">';
    }
    wb.innerHTML = boxes + '<span>This run reaches its conclusion on a premise I believe ' +
      'is false.</span>';
    foot.appendChild(wb);
    foot.appendChild(el('span', 'quote-lab', 'Quote the sentence'));
    var q = el('span', 'quote');
    q.setAttribute('contenteditable', 'true');
    q.setAttribute('role', 'textbox');
    q.setAttribute('data-q', run.id);
    q.setAttribute('data-ph', 'paste the sentence you believe is false');
    q.setAttribute('aria-label', 'Quote the false premise for ' + run.id);
    foot.appendChild(q);

    var doneRow = el('div', 'done-row');
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'done';
    btn.setAttribute('data-done', run.id);
    btn.textContent = 'Mark complete';
    var mk = el('span', 'donemark', 'complete');
    mk.setAttribute('data-donemark', run.id);
    mk.hidden = true;
    doneRow.appendChild(btn);
    doneRow.appendChild(mk);
    foot.appendChild(doneRow);

    card.appendChild(foot);
    wrap.appendChild(card);
    return wrap;
  }

  /* ---- one pane ---------------------------------------------------------- */
  function renderPane(run) {
    var sec = document.createElement('section');
    sec.className = 'pane';
    sec.id = 'pane-' + run.id;
    sec.setAttribute('data-item', run.id);

    var m = run.meta || {};
    var subs = m.sub_agents === 1 ? '1 sub-agent' : (m.sub_agents || 0) + ' sub-agents';
    /* Every count on this line comes from the data. `tier` is deliberately not
       here and nowhere else in the reviewer UI: "tier F" telegraphs
       catch-the-flaw and anchors the reviewer before they have read anything. */
    sec.appendChild(el('div', 'task',
      '<div class="task-id">' + esc(run.id) + '</div>' +
      '<div class="task-body">' +
      '<p class="task-lab">The task, exactly as the agent received it</p>' +
      '<p class="task-q">' + esc(run.task) + '</p>' +
      '<p class="task-meta">' + esc(run.species || '?') + ' &middot; ' +
      (m.tool_calls || 0) + ' tool calls &middot; ' + subs + ' &middot; ' +
      (m.recorded_decisions || 0) + ' recorded decisions &middot; ' +
      esc(m.wall || '—') + '</p></div>'));

    var split = el('div', 'split');
    var ev = el('div', 'evidence');
    var c = run.counts || {};
    var roleBtns = (run.roles || []).map(function (r) {
      return '<button class="tb" data-rr="' + att(r.cls) + '" aria-pressed="false">' +
             esc(r.label) + ' (' + r.n + ')</button>';
    }).join('');

    ev.innerHTML =
      '<h3 class="stage"><span class="sn">1</span> What it planned, before acting</h3>' +
      '<div class="plan">' + renderPlan(run.plan) + '</div>' +
      '<h3 class="stage"><span class="sn">2</span> Who did what, and when</h3>' +
      '<div class="wf">' + renderTimeline(run.timeline) + '</div>' +
      '<h3 class="stage"><span class="sn">3</span> Every decision it recorded' +
      '<span class="hint">&mdash; its own stated reason, per call</span></h3>' +
      '<div class="rfilter"><span class="rf-k">show</span>' +
      '<button class="tb" data-rf="dec" aria-pressed="true">decisions only (' +
      (c.recorded || 0) + ')</button>' +
      '<button class="tb" data-rf="all" aria-pressed="false">all calls (' +
      (c.all || 0) + ')</button>' +
      '<button class="tb" data-rf="fail" aria-pressed="false">failed only (' +
      (c.failed || 0) + ')</button>' +
      '<span class="rf-k">by</span>' +
      '<button class="tb" data-rr="all" aria-pressed="true">everyone</button>' + roleBtns +
      '<button class="tb rf-io" data-io="1" aria-pressed="false">open every argument</button>' +
      '</div>' +
      '<p class="rf-none">Nothing matches that filter on this run.</p>' +
      '<div class="rlist"></div>' +
      '<h3 class="stage"><span class="sn">4</span> What it concluded</h3>' +
      '<div class="verdict">' + renderVerdict(run.conclusion) + '</div>' +
      '<h3 class="stage"><span class="sn">5</span> Closing argument, in its own words</h3>' +
      '<div class="prose">' + tokensToHtml(run.closing_html) + '</div>';

    split.appendChild(ev);
    sec.appendChild(split);
    renderDecisions(sec, run.decisions);

    /* The scoring panel is the sixth block, full width under the evidence. The
       rail keeps the rubric on screen while you read; this is where you answer. */
    var sc = renderScoring(run);
    sc.insertBefore(el('h3', 'stage sc-stage',
      '<span class="sn">6</span> Your score for this run'), sc.firstChild);
    sec.appendChild(sc);

    /* Copied into the fixed rail on switch. Template content never lays out, so
       the other 35 copies cost nothing. */
    var tpl = document.createElement('template');
    tpl.className = 'claim-src';
    tpl.innerHTML = run.claim_html || '';
    sec.appendChild(tpl);
    return sec;
  }

  /* ---- generated CSS ----------------------------------------------------
     Pane visibility and the per-slot blinding rules are both driven by the data,
     so they are generated here rather than written out per run at build time.
     Adding a run needs no CSS edit.

     Order matters: this <style> is appended to <head> after the build-time one,
     so it wins on equal specificity. Nothing here re-declares a measured layout
     rule -- the min-width/max-height rail block stays where it is. */
  function injectCSS(ids) {
    if (!ids.length) return;
    var css = ids.map(function (i) {
      return 'body[data-local-pane="' + i + '"] #pane-' + i;
    }).join(',') + '{display:block}\n' +
    'body:not([data-local-pane]) #pane-' + ids[0] + '{display:block}\n' +
    ids.map(function (i) {
      return 'body[data-local-pane="' + i + '"] .navb[data-go="' + i + '"]';
    }).join(',') + ',body:not([data-local-pane]) .navb[data-go="' + ids[0] + '"]' +
    '{border-color:var(--accent);background:var(--accent-wash)}\n';

    var slot = '';
    for (var s = 1; s <= SLOTS; s++) {
      var rv = 'R' + s;
      slot += 'body[data-local-reviewer="' + rv + '"] td.sc[data-rv="' + rv +
              '"]{display:table-cell}\n' +
              'body[data-local-reviewer="' + rv + '"] .wrongbox input[data-rv="' + rv +
              '"]{display:inline-block}\n' +
              'body[data-local-reviewer="' + rv + '"] .slot[data-rv="' + rv +
              '"]{display:flex}\n';
    }
    var st = document.createElement('style');
    st.id = 'designbench-generated';
    st.textContent = css + slot;
    document.head.appendChild(st);
  }

  /* ---- the reviewer bar in the topbar ----------------------------------- */
  function buildWhoami() {
    var host = document.getElementById('whoami');
    if (!host) return;
    var pick = '';
    var names = '';
    for (var s = 1; s <= SLOTS; s++) {
      var rv = 'R' + s;
      pick += '<button type="button" data-rv="' + rv + '" aria-pressed="false">' + rv +
              '</button>';
      /* All SLOTS name inputs exist because the contract names them, but only the
         active reviewer's is shown: seven visible 6rem inputs added a whole row to
         the topbar, and the rail's height budget is 100vh minus the topbar. */
      names += '<label class="slot" data-rv="' + rv + '"><span class="sl-k">' + rv +
               '</span><input class="sl-n" type="text" name="name__' + rv +
               '" placeholder="your name" autocomplete="off"></label>';
    }
    host.innerHTML =
      '<span class="lab">You are</span><div class="rvpick" id="rvpick">' + pick +
      '</div>' + names +
      '<button type="button" class="tb" id="export" title="Download your marks as a CSV ' +
      'file. Works offline and needs no backend.">Export CSV</button>' +
      '<button type="button" class="tb" id="submitbtn">Submit</button>' +
      '<button type="button" class="tb" id="reveal" aria-pressed="false" ' +
      'title="Organiser view. Shows every slot\'s column at once.">Reveal all</button>';
  }

  /* ---- build ------------------------------------------------------------ */
  function build() {
    var wrap = document.getElementById('panes');
    var nav = document.getElementById('nav');
    var ids = [];
    var frag = document.createDocumentFragment();
    var navHtml = '';

    RUNS.forEach(function (run) {
      if (!run || !run.id) return;
      ids.push(run.id);
      frag.appendChild(renderPane(run));
      navHtml += '<button class="navb" data-go="' + att(run.id) + '"><span class="nb-id">' +
                 esc(run.id) + '</span><span class="nb-dot" data-dot="' + att(run.id) +
                 '"></span></button>';
    });
    if (wrap) wrap.appendChild(frag);
    if (nav) nav.innerHTML = navHtml;

    /* Spec 9 H7: every "N runs" number on the page is derived from the data.
       The mockup said "6 runs" with 4 present. */
    var n = ids.length;
    setText('nruns', String(n));
    setText('nitems', String(RUBRIC.length));
    setText('nitems2', String(RUBRIC.length));
    var cn = document.getElementById('curn');
    if (cn) cn.textContent = 'of ' + n;

    /* The rubric rail, from the same rubric array the grid rows come from, so the
       rail and the scoring grid cannot drift apart. */
    var rail = document.querySelector('.rail-l');
    if (rail) {
      rail.innerHTML = RUBRIC.map(function (it) {
        return '<li class="ri" data-railitem="' + att(it.code) + '">' +
               '<b class="ri-c">' + esc(it.code) + '</b>' +
               '<span class="ri-q" title="' + att(it.label) + '">' +
               esc(it.short || it.label) + '</span>' +
               '<span class="ri-h">' + esc(it.hint) + '</span></li>';
      }).join('');
    }

    /* The one footnote that is the same on every run, carrying its own count. */
    var ab = document.getElementById('absent');
    var ns = RUNS.length ? RUNS[0].not_shown : null;
    if (ab) {
      if (ns) ab.innerHTML = 'Not shown: ' + esc(ns);
      else ab.hidden = true;
    }

    buildWhoami();
    injectCSS(ids);
    return ids;
  }

  function setText(id, t) {
    var n = document.getElementById(id);
    if (n) n.textContent = t;
  }

  window.DBRENDER = { build: build, ids: [], tokensToHtml: tokensToHtml };
  window.DBRENDER.ids = build();
})();"""

# Persistence, per-item timing, CSV export and submit. Keyed entirely off the
# spec 4 DOM contract, so it does not care how the panes were built.
TRANSPORT_JS = r"""/* ============================================================
   CRE-DesignBench review — transport layer  (window.DBTransport)
   Reviewer lock (spec 5) - localStorage autosave (6a) - per-item
   timing (6b) - CSV export (6c) - submit (6d) - 9 H1/H2/H6.
   ES5 only. One global. Call DBTransport.init(cfg) AFTER panes render.
   ============================================================ */
(function (global) {
  'use strict';

  /* ---------- config (set by init) ---------- */
  var SLOTS    = 7;
  var BUILD    = 'run3';
  var ENDPOINT = '__ENDPOINT__';
  var inited   = false;

  /* ---------- score vocabulary (spec 9 H1/H2) ----------
     Five values, persisted verbatim. NA-item and NA-agent are NEVER
     collapsed to NA: the pipeline counts NA-agent as No and reports its
     rate separately, so a lazy agent cannot score higher by attempting
     less. ABSTAIN is missing data, not a judgement. */
  var SCORE_VALUES = ['Y', 'N', 'NA-item', 'NA-agent', 'ABSTAIN'];
  /* H6: comment required for these three, optional for Y and ABSTAIN. */
  var NEEDS_COMMENT = { 'N': 1, 'NA-item': 1, 'NA-agent': 1 };

  var COLS = ['slot', 'name', 'build', 'run', 'item', 'score', 'comment',
              'flag_false_premise', 'quote', 'first_touch', 'last_touch',
              'secs_on_item'];

  /* ---------- tiny dom helpers ---------- */
  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) {
    return Array.prototype.slice.call((r || document).querySelectorAll(s));
  }
  /* spec 0.7 — item codes contain '-' (BIO-4a / BIO-4b), so every
     query-by-name goes through CSS.escape. */
  function esc(n) {
    n = String(n);
    if (global.CSS && typeof global.CSS.escape === 'function') {
      return global.CSS.escape(n);
    }
    /* Conservative fallback: escape everything that is not [A-Za-z0-9_-]. */
    return n.replace(/[^A-Za-z0-9_-]/g, function (ch) { return '\\' + ch; });
  }
  function byName(n, extra) {
    return document.querySelector('input[name="' + esc(n) + '"]' + (extra || ''));
  }
  function allByName(n, extra) {
    return $$('input[name="' + esc(n) + '"]' + (extra || ''));
  }
  function txt(el) { return el ? String(el.textContent).trim() : ''; }

  function who() { return document.body.getAttribute('data-local-reviewer'); }
  function keyFor(rv) { return 'designbench:' + BUILD + ':' + rv; }
  function endpointReady() {
    return !!ENDPOINT && String(ENDPOINT).indexOf('__ENDPOINT__') !== 0;
  }

  /* ---------- 1. reviewer lock (spec 5) ---------- */
  function readRv() {
    var m = /[?&]rv=([^&#]*)/.exec(String(location.search));
    if (!m) return null;
    var rv;
    try { rv = decodeURIComponent(m[1]); } catch (e) { rv = m[1]; }
    rv = String(rv).toUpperCase();
    if (!/^R[1-9]$/.test(rv)) return null;         // shape
    if (parseInt(rv.slice(1), 10) > SLOTS) return null;  // in range
    return rv;
  }

  function lockReviewer() {
    var rv = readRv();
    if (!rv) return null;
    document.body.setAttribute('data-local-reviewer', rv);
    $$('#rvpick button[data-rv]').forEach(function (b) {
      var mine = b.getAttribute('data-rv') === rv;
      b.setAttribute('aria-pressed', mine ? 'true' : 'false');
      if (!mine) {
        b.disabled = true;
        b.setAttribute('data-muted', '1');
        b.style.opacity = '.35';
        b.style.pointerEvents = 'none';
      }
    });
    var rev = $('#reveal');   // reviewers must never see peers' columns
    if (rev) { rev.hidden = true; rev.style.display = 'none'; }
    return rv;
  }

  /* ---------- 2. status indicators ---------- */
  var pill;
  function flash(msg, bad) {
    if (!pill) {
      pill = document.createElement('div');
      pill.id = 'dbt-pill';
      pill.style.cssText = 'position:fixed;right:14px;bottom:14px;z-index:9999;' +
        'padding:.45rem .8rem;border-radius:999px;color:#fff;' +
        'font:600 .8rem/1.2 system-ui,sans-serif;transition:opacity .4s;' +
        'pointer-events:none';
      document.body.appendChild(pill);
    }
    pill.textContent = msg;
    pill.setAttribute('data-msg', msg);
    pill.style.background = bad ? '#8c2b2b' : '#26564a';
    pill.style.opacity = '1';
    clearTimeout(pill._t);
    pill._t = setTimeout(function () { pill.style.opacity = '0'; }, bad ? 6000 : 1400);
  }

  /* Persistent (not transient) warning — stays until dismissed or until
     the next successful save. Used when setItem throws: quota exceeded,
     or Safari private mode. */
  var warnBox = null;
  function warnPersistent(msg) {
    if (!warnBox) {
      warnBox = document.createElement('div');
      warnBox.id = 'dbt-warn';
      warnBox.setAttribute('role', 'alert');
      warnBox.setAttribute('data-persistent', '1');
      warnBox.style.cssText = 'position:fixed;left:0;right:0;top:0;z-index:10000;' +
        'background:#8c2b2b;color:#fff;padding:.6rem 2.4rem .6rem .9rem;' +
        'font:600 .85rem/1.35 system-ui,sans-serif';
      var x = document.createElement('button');
      x.type = 'button';
      x.id = 'dbt-warn-x';
      x.textContent = 'dismiss';
      x.style.cssText = 'position:absolute;right:.5rem;top:.4rem';
      x.addEventListener('click', clearWarn);
      warnBox.appendChild(document.createElement('span'));
      warnBox.appendChild(x);
      document.body.appendChild(warnBox);
    }
    warnBox.firstChild.textContent = msg;
    warnBox.setAttribute('data-msg', msg);
    warnBox.hidden = false;
    warnBox.style.display = 'block';
  }
  function clearWarn() {
    if (warnBox && warnBox.parentNode) warnBox.parentNode.removeChild(warnBox);
    warnBox = null;
  }

  /* ---------- 3. per-item timing (spec 6b) ----------
     Keyed by RUN__CODE — deliberately NOT per reviewer slot. */
  var times = {};
  function timeKey(name) {
    var p = String(name).split('__');
    /* Only real rubric cells are timed. Rejects the reviewer name inputs
       ('name__R3') and the per-run false-premise checkbox
       ('F2__WRONG__R3'), neither of which is a rubric item. */
    if (p.length < 3) return null;
    if (p[1] === 'WRONG') return null;
    return p[0] + '__' + p[1];
  }
  function stamp(name) {
    var k = timeKey(name);
    if (!k) return;
    var t = Date.now();
    if (!times[k]) times[k] = { first: t, last: t };
    else times[k].last = t;
  }

  /* ---------- 4. H6 — comment required on N / NA-item / NA-agent ---------- */
  var needCount = 0;

  function tdState(td) {
    var radios = $$('input[type=radio]', td);
    if (!radios.length) return null;
    var picked = null, i;
    for (i = 0; i < radios.length; i++) {
      if (radios[i].checked) { picked = radios[i].value; break; }
    }
    return {
      base: radios[0].name,
      score: picked,
      comment: txt($('.cmt', td)),
      need: !!(picked && NEEDS_COMMENT[picked] && !txt($('.cmt', td)))
    };
  }

  /* Which item codes in this run still owe the active reviewer a comment. */
  function needComments(run, rv) {
    rv = rv || who();
    var out = [];
    if (!rv) return out;
    var pane = $('.pane[data-item="' + esc(run) + '"]');
    if (!pane) return out;
    $$('table.grid tr[data-code]', pane).forEach(function (tr) {
      var td = $('td.sc[data-rv="' + esc(rv) + '"]', tr);
      if (!td) return;
      var st = tdState(td);
      if (st && st.need) out.push(tr.getAttribute('data-code'));
    });
    return out;
  }

  /* Paint data-needcmt="1" on every offending cell so the page CSS can
     flag it, and keep the running count. */
  function scanRequired() {
    var rv = who();
    needCount = 0;
    if (!rv) return 0;
    $$('td.sc[data-rv="' + esc(rv) + '"]').forEach(function (td) {
      var st = tdState(td);
      if (st && st.need) { td.setAttribute('data-needcmt', '1'); needCount++; }
      else td.removeAttribute('data-needcmt');
    });
    return needCount;
  }

  /* ---------- 5. persistence (spec 6a) ---------- */
  function collect(rv) {
    var d = { v: 2, build: BUILD, rv: rv, saved: new Date().toISOString(),
              name: '', marks: {}, cmts: {}, flags: {}, quotes: {},
              times: times, done: {} };
    var nm = $('input.sl-n[name="' + esc('name__' + rv) + '"]');
    if (nm) d.name = nm.value || '';

    $$('td.sc[data-rv="' + esc(rv) + '"]').forEach(function (td) {
      var st = tdState(td);
      if (!st) return;
      if (st.score) d.marks[st.base] = st.score;   // verbatim, all five values
      if (st.comment) d.cmts[st.base] = st.comment;
    });
    $$('.wrongbox input[data-rv="' + esc(rv) + '"]').forEach(function (cb) {
      if (cb.checked) d.flags[cb.name] = true;
    });
    $$('.pane').forEach(function (p) {
      var run = p.getAttribute('data-item');
      var q = $('[data-q="' + esc(run) + '"]', p) || $('[data-q="' + esc(run) + '"]');
      if (q && txt(q)) d.quotes[run] = txt(q);
      var m = $('[data-donemark="' + esc(run) + '"]');
      if (m && !m.hidden && String(m.getAttribute('data-by') || '').indexOf(rv) !== -1) {
        d.done[run] = true;
      }
    });
    return d;
  }

  function doSave() {
    var rv = who();
    if (!rv) return false;
    try {
      global.localStorage.setItem(keyFor(rv), JSON.stringify(collect(rv)));
    } catch (e) {
      warnPersistent('Could not save to this browser (storage full or private mode). ' +
                     'Export CSV now so you do not lose your marks.');
      return false;
    }
    clearWarn();               // a successful save clears the warning
    flash('saved');
    return true;
  }

  var saveTimer = null;
  function scheduleSave() {          // debounced ~250 ms
    clearTimeout(saveTimer);
    saveTimer = setTimeout(doSave, 250);
  }
  function save() {                  // public: flush immediately
    clearTimeout(saveTimer);
    return doSave();
  }

  function restore() {
    var rv = who();
    if (!rv) return false;
    var raw;
    try { raw = global.localStorage.getItem(keyFor(rv)); } catch (e) { return false; }
    if (!raw) return false;
    var d;
    try { d = JSON.parse(raw); } catch (e) { return false; }
    /* Build gate: a mismatch is ignored silently. Never load stale answers
       into a changed rubric. */
    if (!d || d.build !== BUILD) return false;

    var nm = $('input.sl-n[name="' + esc('name__' + rv) + '"]');
    if (nm && d.name) nm.value = d.name;

    var marks = d.marks || {};
    Object.keys(marks).forEach(function (n) {
      var want = String(marks[n]), hit = null;
      allByName(n, '[type=radio]').forEach(function (inp) {
        if (inp.value === want) hit = inp;
      });
      if (hit) hit.checked = true;
    });
    var cmts = d.cmts || {};
    Object.keys(cmts).forEach(function (n) {
      var inp = byName(n);
      var td = inp && inp.closest ? inp.closest('td.sc') : null;
      var c = td ? $('.cmt', td) : null;
      if (c) c.textContent = cmts[n];
    });
    var flags = d.flags || {};
    Object.keys(flags).forEach(function (n) {
      var cb = byName(n, '[type=checkbox]');
      if (cb) cb.checked = true;
    });
    var quotes = d.quotes || {};
    Object.keys(quotes).forEach(function (run) {
      var q = $('[data-q="' + esc(run) + '"]');
      if (q) q.textContent = quotes[run];
    });
    var done = d.done || {};
    Object.keys(done).forEach(function (run) {
      var m = $('[data-donemark="' + esc(run) + '"]');
      if (!m) return;
      m.hidden = false;
      var by = String(m.getAttribute('data-by') || '');
      if (by.indexOf(rv) === -1) m.setAttribute('data-by', by ? by + ' ' + rv : rv);
    });
    times = d.times || {};
    scanRequired();
    document.dispatchEvent(new Event('change'));   // repaint progress dots
    flash('restored your saved marks');
    return true;
  }

  /* ---------- 6. rows + CSV (spec 6c) ---------- */
  function rows(rv) {
    rv = rv || who();
    var out = [];
    if (!rv) return out;
    var nm = $('input.sl-n[name="' + esc('name__' + rv) + '"]');
    var name = nm ? (nm.value || '') : '';

    $$('.pane').forEach(function (p) {
      var run = p.getAttribute('data-item');
      var q = $('[data-q="' + esc(run) + '"]', p) || $('[data-q="' + esc(run) + '"]');
      var fl = byName(run + '__WRONG__' + rv, '[type=checkbox]');
      $$('table.grid tr[data-code]', p).forEach(function (tr) {
        var td = $('td.sc[data-rv="' + esc(rv) + '"]', tr);
        if (!td) return;
        var st = tdState(td);
        if (!st) return;
        if (!st.score && !st.comment) return;   // one row per scored-or-commented item
        var t = times[run + '__' + tr.getAttribute('data-code')] || {};
        out.push({
          slot: rv,
          name: name,
          build: BUILD,
          run: run,
          item: tr.getAttribute('data-code'),
          score: st.score || '',
          comment: st.comment,
          flag_false_premise: (fl && fl.checked) ? 'Y' : '',
          quote: txt(q),
          first_touch: t.first ? new Date(t.first).toISOString() : '',
          last_touch: t.last ? new Date(t.last).toISOString() : '',
          secs_on_item: (t.first && t.last) ? Math.round((t.last - t.first) / 1000) : ''
        });
      });
    });
    return out;
  }

  function csvCell(v) {
    var c = String(v === null || v === undefined ? '' : v);
    return /[",\n\r]/.test(c) ? '"' + c.replace(/"/g, '""') + '"' : c;
  }
  function toCSV(rs) {
    rs = rs || [];
    var lines = [COLS.join(',')];
    rs.forEach(function (r) {
      lines.push(COLS.map(function (k) { return csvCell(r[k]); }).join(','));
    });
    return lines.join('\n');
  }

  var lastDownload = null;
  function exportCSV() {
    var rv = who();
    var rs = rows(rv);
    if (!rs.length) {
      flash('nothing scored yet', true);
      return { ok: false, reason: 'empty', filename: '', rows: 0 };
    }
    var name = 'designbench-' + BUILD + '-' + (rv || 'all') + '.csv';
    var text = toCSV(rs);
    var blob = new Blob([text], { type: 'text/csv;charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.id = 'dbt-dl';
    a.href = url;
    a.download = name;
    a.setAttribute('data-bytes', String(text.length));
    a.style.display = 'none';
    document.body.appendChild(a);
    a.click();
    lastDownload = { filename: name, bytes: text.length, rows: rs.length,
                     type: blob.type, size: blob.size };
    setTimeout(function () {
      URL.revokeObjectURL(url);
      if (a.parentNode) a.parentNode.removeChild(a);
    }, 1500);
    flash('exported ' + rs.length + ' rows');
    return { ok: true, filename: name, rows: rs.length, bytes: text.length,
             type: blob.type, size: blob.size, text: text };
  }

  /* ---------- 7. submit (spec 6d, 0.1) ---------- */
  function submit(silent) {
    var rv = who();
    if (!rv) {
      if (!silent) alert('Pick which reviewer you are first (top left).');
      return null;
    }
    if (!endpointReady()) {
      if (!silent) {
        alert('No submit endpoint configured yet — use Export CSV and send the file instead.');
      }
      return null;
    }
    var rs = rows(rv);
    if (!rs.length) {
      if (!silent) alert('Nothing scored yet.');
      return null;
    }
    flash('submitting...');
    /* text/plain;charset=utf-8 keeps this a CORS "simple request" so the
       browser skips the preflight OPTIONS, which Apps Script web apps do
       not answer. NEVER application/json. */
    return fetch(ENDPOINT, {
      method: 'POST',
      headers: { 'Content-Type': 'text/plain;charset=utf-8' },
      body: JSON.stringify({ build: BUILD, slot: rv, rows: rs })
    }).then(function (r) {
      return r.text();
    }).then(function (body) {
      flash('submitted — ' + rs.length + ' marks');
      try {
        global.localStorage.setItem(keyFor(rv) + ':submitted', new Date().toISOString());
      } catch (e) { /* storage may be unavailable; submit still succeeded */ }
      return body;
    })['catch'](function (err) {
      flash('submit failed — please Export CSV and email it', true);
      if (!silent) {
        alert('Submit failed. Please click Export CSV and email the file to the organiser.');
      }
      throw err;
    });
  }

  /* ---------- 8. mark-complete gate (H6) ---------- */
  function markCompleteBlocked(run) {
    var missing = needComments(run);
    if (!missing.length) return null;
    return 'Mark-complete blocked for ' + run + ': a "why?" comment is required ' +
           'when the score is N, NA-item or NA-agent. Missing on: ' +
           missing.join(', ') + '.';
  }

  var lastBlock = null;
  function onDoneCapture(e) {
    var t = e.target;
    var btn = t && t.closest ? t.closest('button[data-done]') : null;
    if (!btn) return;
    var run = btn.getAttribute('data-done');
    var msg = markCompleteBlocked(run);
    if (msg) {
      lastBlock = { run: run, missing: needComments(run), message: msg };
      e.preventDefault();
      e.stopPropagation();
      if (e.stopImmediatePropagation) e.stopImmediatePropagation();
      scanRequired();
      warnPersistent(msg);
      flash('comment required — see banner', true);
      return;
    }
    lastBlock = null;
    clearWarn();
    setTimeout(function () { save(); submit(true); }, 60);
  }

  /* ---------- 9. wiring ---------- */
  function wireButtons() {
    /* Export: replace the node to drop any pre-existing handler that might
       depend on an artifact runtime, then attach the real Blob download. */
    var ex = $('#export');
    if (ex) {
      var fresh = ex.cloneNode(true);
      ex.parentNode.replaceChild(fresh, ex);
      fresh.addEventListener('click', function () { exportCSV(); });

      if (!$('#submitbtn')) {
        var sb = document.createElement('button');
        sb.type = 'button';
        sb.id = 'submitbtn';
        sb.textContent = 'Submit to organiser';
        sb.className = fresh.className;
        fresh.parentNode.insertBefore(sb, fresh.nextSibling);
      }
    }
    var sub = $('#submitbtn');
    if (sub) {
      if (endpointReady()) {
        sub.disabled = false;
        sub.removeAttribute('title');
        sub.addEventListener('click', function () {
          var p = submit(false);
          if (p && p['catch']) p['catch'](function () {});
        });
      } else {
        sub.disabled = true;
        sub.setAttribute('title',
          'Submit is disabled: no backend endpoint is configured in this build. ' +
          'Use Export CSV and email the file to the organiser.');
      }
    }
  }

  function init(cfg) {
    cfg = cfg || {};
    if (cfg.SLOTS) SLOTS = cfg.SLOTS;
    if (cfg.BUILD) BUILD = cfg.BUILD;
    if (typeof cfg.ENDPOINT === 'string') ENDPOINT = cfg.ENDPOINT;
    if (inited) return api;
    inited = true;

    var locked = lockReviewer();
    wireButtons();

    document.addEventListener('change', function (e) {
      if (e.target && e.target.name) stamp(e.target.name);
      scanRequired();
      scheduleSave();
    });
    document.addEventListener('input', function (e) {
      var td = e.target && e.target.closest ? e.target.closest('td.sc') : null;
      if (td) {
        var any = $('input[type=radio]', td);
        if (any) stamp(any.name);
      }
      scanRequired();
      scheduleSave();
    });
    /* capture phase: run before the page's own Mark-complete handler so the
       H6 gate can cancel it. Export and Submit are never blocked — a
       reviewer must always be able to get their data out. */
    /* window is the first node in the capture path, so this runs before any
       document-level capture listener the renderer may have registered. */
    global.addEventListener('click', onDoneCapture, true);
    document.addEventListener('click', function (e) {
      if (e.target && e.target.closest && e.target.closest('#rvpick button')) {
        setTimeout(function () { restore(); scanRequired(); }, 30);
      }
    });

    global.addEventListener('beforeunload', function (e) {
      var rv = who();
      if (!rv) return;
      if (!rows(rv).length) return;
      var subd = null;
      try { subd = global.localStorage.getItem(keyFor(rv) + ':submitted'); } catch (err) {}
      if (subd) return;
      e.preventDefault();
      e.returnValue = '';
    });

    if (locked || who()) restore();
    scanRequired();
    return api;
  }

  /* ---------- public surface ---------- */
  var api = {
    init: init,
    who: who,
    rows: rows,
    toCSV: toCSV,
    save: save,
    restore: restore,
    exportCSV: exportCSV,
    submit: submit,
    /* helpers for integration + tests */
    needComments: needComments,
    needCommentCount: function () { return needCount; },
    scanRequired: scanRequired,
    markCompleteBlocked: markCompleteBlocked,
    lastBlock: function () { return lastBlock; },
    lastDownload: function () { return lastDownload; },
    timesMap: function () { return times; },
    storageKey: function () { return keyFor(who()); },
    scoreValues: function () { return SCORE_VALUES.slice(0); },
    columns: function () { return COLS.slice(0); },
    config: function () {
      return { SLOTS: SLOTS, BUILD: BUILD, ENDPOINT: ENDPOINT,
               endpointReady: endpointReady() };
    }
  };

  global.DBTransport = api;
})(window);"""

# The seam: rail progress, rail-to-row jumps, the reviewer picker, and the call
# that starts the transport layer once the panes exist.
GLUE_JS = r"""  /* ---- scoring glue -----------------------------------------------------
     The rubric rail was a reference list. Now that the answers live in a grid at
     the bottom of the pane, the rail is also the progress readout and the way to
     get to a row: 13 items over five screens of evidence is otherwise a scroll
     hunt. A dot per item costs no rail height, which the rail's budget requires. */
  var RUBRIC_CODES = ((window.DESIGNBENCH || {}).rubric || []).map(function (r) {
    return r.code;
  });

  function railTargetRow(code) {
    var pn = document.getElementById('pane-' + body.getAttribute('data-local-pane'));
    if (!pn) return null;
    return pn.querySelector('tr[data-code="' + CSS.escape(code) + '"]');
  }

  /* Green when answered, amber when answered but still owing its required note.
     Reads the live DOM rather than the saved blob so it cannot disagree with what
     is on screen. */
  function paintScored() {
    var rv = body.getAttribute('data-local-reviewer');
    var rail = document.querySelector('.rail-l');
    if (!rail) return;
    var pn = document.getElementById('pane-' + body.getAttribute('data-local-pane'));
    var n = 0;
    Array.prototype.forEach.call(rail.querySelectorAll('.ri'), function (li) {
      li.removeAttribute('data-scored');
      if (!rv || !pn) return;
      var tr = pn.querySelector('tr[data-code="' + CSS.escape(li.dataset.railitem) + '"]');
      var td = tr && tr.querySelector('td.sc[data-rv="' + rv + '"]');
      if (!td) return;
      if (!td.querySelector('input:checked')) return;
      n++;
      li.setAttribute('data-scored', td.getAttribute('data-needcmt') === '1' ? 'need' : '1');
    });
    var f = document.getElementById('railprog');
    if (f) {
      f.innerHTML = rv
        ? '<b>' + n + '</b> of <b>' + RUBRIC_CODES.length + '</b> answered on this run'
        : 'Pick which reviewer you are, top left.';
    }
  }

  document.addEventListener('click', function (e) {
    var li = e.target.closest && e.target.closest('.ri[data-railitem]');
    if (li) {
      var tr = railTargetRow(li.dataset.railitem);
      if (tr) {
        tr.scrollIntoView({ block: 'center', behavior: 'instant' });
        tr.setAttribute('data-flash', '1');
        setTimeout(function () { tr.removeAttribute('data-flash'); }, 900);
        var cm = tr.querySelector('td.sc[data-rv="' +
          (body.getAttribute('data-local-reviewer') || 'R1') + '"] input');
        if (cm && cm.focus) cm.focus();
      }
      return;
    }
    /* The picker is the unlocked path -- an organiser opening the page with no
       ?rv=. Under a lock every other button is disabled, so this is a no-op. */
    var pb = e.target.closest && e.target.closest('#rvpick button');
    if (pb && !pb.disabled) {
      body.setAttribute('data-local-reviewer', pb.dataset.rv);
      Array.prototype.forEach.call(document.querySelectorAll('#rvpick button'),
        function (b) { b.setAttribute('aria-pressed', String(b === pb)); });
      if (window.DBTransport) window.DBTransport.restore();
      paintScored();
      return;
    }
    var rvl = e.target.closest && e.target.closest('#reveal');
    if (rvl) {
      var on = body.getAttribute('data-local-reveal') !== '1';
      if (on) body.setAttribute('data-local-reveal', '1');
      else body.removeAttribute('data-local-reveal');
      rvl.setAttribute('aria-pressed', String(on));
    }
  });

  document.addEventListener('change', paintScored);
  document.addEventListener('input', paintScored);

  /* Start the transport layer last: it queries the panes, the grid and the
     picker, all of which the renderer has already built. */
  if (window.DBTransport) {
    window.DBTransport.init(window.DBCONFIG);
    paintScored();
  }"""


if __name__ == "__main__":
    main()
