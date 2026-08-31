#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build DEMO-all-tasks.html: a one-page briefing on all 36 CRE-DesignBench tasks.

Reads ../runs.json. Writes DEMO-all-tasks.html beside this script.
Self-contained: no network, no sibling files.

Rule: runs.json carries a `tier` field. It leaks the task's intent and MUST NOT
reach the output. It is used here only to order rows, never printed. The final
assert checks that.

Python 3.6 compatible (HPC login node).
"""
from __future__ import print_function

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, os.pardir, "runs.json")
OUT = os.path.join(HERE, "DEMO-all-tasks.html")

CAVEAT_EXPECTED = set("F1 F3 L5 N1 N2 P3 P5 S3 T2 T3".split())


def esc(s):
    """Escape a value for HTML text. Non-strings never reach innerHTML as objects."""
    if s is None:
        return ""
    if not isinstance(s, str):
        s = str(s)
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))


ANN = re.compile(r"\[\[([a-zA-Z_]+):([^\]]*)\]\]")


def clean_ann(s):
    """Strip the [[role:text]] annotation markup used by the review build.

    The conclusion strings in runs.json are already HTML-escaped, so the result
    is emitted as-is. Any stray angle bracket is escaped defensively first.
    """
    if not isinstance(s, str):
        return ""
    if "<" in s or ">" in s:
        s = s.replace("<", "&lt;").replace(">", "&gt;")
    return ANN.sub(lambda m: '<span class="ann">' + m.group(2) + "</span>", s)


def wall_minutes(w):
    """'33.1 min' / '3.75 h' / '81.3 s' -> float minutes, for sorting."""
    if not isinstance(w, str):
        return 0.0
    m = re.match(r"\s*([0-9.]+)\s*(h|min|s)\s*$", w)
    if not m:
        return 0.0
    n = float(m.group(1))
    unit = m.group(2)
    if unit == "h":
        return n * 60.0
    if unit == "s":
        return n / 60.0
    return n


def main():
    with open(DATA) as fh:
        d = json.load(fh)

    build = d.get("build", "")
    rubric = d.get("rubric", [])
    runs = d.get("runs", [])

    # Order: species (zebrafish first, the reviewers' domain), then run id.
    sp_rank = {"zebrafish": 0, "human": 1, "mouse": 2}
    runs = sorted(runs, key=lambda r: (sp_rank.get(r.get("species"), 9), r.get("id", "")))

    n_total = len(runs)
    by_species = {}
    by_verdict = {}
    caveat_ids = []
    groups = {}
    for r in runs:
        by_species[r["species"]] = by_species.get(r["species"], 0) + 1
        v = r["conclusion"]["verdict"]
        by_verdict[v] = by_verdict.get(v, 0) + 1
        oc = r.get("oracle_caveat")
        if oc:
            caveat_ids.append(r["id"])
            g = oc.get("group")
            groups.setdefault(g, {"means": oc.get("group_means", ""), "ids": []})
            groups[g]["ids"].append(r["id"])

    got = set(caveat_ids)
    if got != CAVEAT_EXPECTED:
        sys.exit("caveat set mismatch: %s" % sorted(got ^ CAVEAT_EXPECTED))

    tool_calls = [r["meta"]["tool_calls"] for r in runs]
    walls = [wall_minutes(r["meta"]["wall"]) for r in runs]

    # ---------------------------------------------------------------- header
    parts = []
    A = parts.append

    A('<title>CRE-DesignBench: all 36 tasks</title>')
    A(STYLE)

    A('<header class="head"><div class="chrome">')
    A('<div class="brand">CRE-DesignBench<span>Build %s &middot; reviewer briefing</span></div>'
      % esc(build))
    A('<div class="spacer"></div>')
    A('<nav class="links">')
    A('<a class="tb" href="A2-rail-answers.html">Review interface (A2)</a>')
    A('<a class="tb" href="../designbench-review-v2.html">Full build, 36 traces</a>')
    A('</nav>')
    A('</div>')
    A('<div class="prompt"><div>')
    A('<p class="pr-lab">What this page is</p>')
    A('<h1 class="pr-q">The %d design tasks an agent was asked to solve, '
      'and what each run produced.</h1>' % n_total)
    A('<p class="pr-meta">Reviewers grade the reasoning behind each run against the '
      'prompt it was given. This page is the task set, not the review tool.</p>')
    A('</div></div></header>')

    A('<main class="wrap">')

    # ------------------------------------------------------------ stat tiles
    A('<section id="shape"><h2 class="sec">The shape of the set</h2>')
    A('<div class="tiles">')

    def tile(big, lab, sub=""):
        A('<div class="tile"><div class="t-big">%s</div><div class="t-lab">%s</div>'
          '<div class="t-sub">%s</div></div>' % (esc(big), esc(lab), esc(sub)))

    tile(n_total, "runs", "one prompt each")
    tile("%d / %d / %d" % (by_species.get("zebrafish", 0), by_species.get("human", 0),
                           by_species.get("mouse", 0)),
         "zebrafish / human / mouse", "species of the design target")
    tile("%d–%d" % (min(tool_calls), max(tool_calls)), "tool calls per run",
         "median %d" % sorted(tool_calls)[len(tool_calls) // 2])
    tile(fmt_dur(min(walls)) + "–" + fmt_dur(max(walls)), "wall time per run",
         "median %s" % fmt_dur(sorted(walls)[len(walls) // 2]))
    tile(len(caveat_ids), "runs carry an oracle caveat",
         "%d of %d carry none" % (n_total - len(caveat_ids), n_total))
    tile(len(rubric), "rubric items", "asked of every run")
    A('</div>')

    # verdict spread
    A('<div class="split">')
    A('<div class="panel"><h3 class="ph">Verdicts</h3><table class="mini">')
    for v, c in sorted(by_verdict.items(), key=lambda kv: (-kv[1], kv[0])):
        A('<tr><td><span class="vd vd-%s">%s</span></td><td class="num">%d</td>'
          '<td class="barcell"><span class="minibar" style="width:%.1f%%"></span></td></tr>'
          % (esc(v), esc(v), c, 100.0 * c / n_total))
    A('</table><p class="fine">The verdict is the run\'s own claim about the task. '
      'A reviewer may disagree with it; that is part of what is being graded.</p></div>')

    A('<div class="panel"><h3 class="ph">Oracle caveats</h3>')
    for g in sorted(groups):
        A('<div class="cavg"><p class="cg-h">Group %s <span class="cg-n">%d runs</span></p>'
          % (esc(g), len(groups[g]["ids"])))
        A('<p class="cg-m">%s</p>' % esc(groups[g]["means"]))
        A('<p class="cg-ids">%s</p></div>'
          % " ".join('<a class="chip" href="#t-%s">%s</a>' % (esc(i), esc(i))
                     for i in sorted(groups[g]["ids"])))
    A('<p class="fine">Both groups trace to defect '
      '<span class="mono">%s</span>. The wording above is the defect record\'s own, '
      'not a summary of it.</p>'
      % esc(sorted(set(r["oracle_caveat"]["id"] for r in runs
                       if r.get("oracle_caveat")))[0]))
    A('</div></div></section>')

    # ------------------------------------------------------------- the table
    A('<section id="table"><h2 class="sec">All %d runs</h2>' % n_total)
    A('<p class="lead">Click a column head to sort. Click a run id to jump to its '
      'full prompt below.</p>')
    A('<div class="filters"><span class="k">Show</span>')
    A('<button class="tb f" data-f="all" aria-pressed="true">All %d</button>' % n_total)
    for s in ("zebrafish", "human", "mouse"):
        if by_species.get(s):
            A('<button class="tb f" data-f="%s" aria-pressed="false">%s %d</button>'
              % (esc(s), esc(s), by_species[s]))
    A('<button class="tb f" data-f="caveat" aria-pressed="false">caveat %d</button>'
      % len(caveat_ids))
    A('<span class="shown" id="shown"></span></div>')

    A('<div class="tscroll"><table class="runs" id="runs"><thead><tr>')
    for key, lab, cls in (
            ("id", "Run", ""), ("species", "Species", ""), ("task", "Prompt", "wide"),
            ("tc", "Tools", "num"), ("sa", "Sub-agents", "num"),
            ("rd", "Decisions", "num"), ("wall", "Wall", "num"),
            ("verdict", "Verdict", ""), ("cav", "Caveat", "")):
        A('<th class="%s" data-k="%s" tabindex="0">%s</th>' % (cls, key, esc(lab)))
    A('</tr></thead><tbody>')
    for r in runs:
        m = r["meta"]
        oc = r.get("oracle_caveat")
        wm = wall_minutes(m["wall"])
        A('<tr data-species="%s" data-cav="%s">' % (esc(r["species"]), "1" if oc else "0"))
        A('<td data-s="%s"><a class="rid" href="#t-%s">%s</a></td>'
          % (esc(r["id"]), esc(r["id"]), esc(r["id"])))
        A('<td data-s="%s"><span class="sp sp-%s">%s</span></td>'
          % (esc(r["species"]), esc(r["species"]), esc(r["species"])))
        A('<td class="wide" data-s="%s"><span class="tsk">%s</span></td>'
          % (esc(r["task"][:80]), esc(r["task"])))
        A('<td class="num" data-s="%d">%d</td>' % (m["tool_calls"], m["tool_calls"]))
        A('<td class="num" data-s="%d">%d</td>' % (m["sub_agents"], m["sub_agents"]))
        A('<td class="num" data-s="%d">%d</td>'
          % (m["recorded_decisions"], m["recorded_decisions"]))
        A('<td class="num mono" data-s="%.3f">%s</td>' % (wm, esc(m["wall"])))
        A('<td data-s="%s"><span class="vd vd-%s">%s</span></td>'
          % (esc(r["conclusion"]["verdict"]), esc(r["conclusion"]["verdict"]),
             esc(r["conclusion"]["verdict"])))
        if oc:
            A('<td data-s="1"><span class="flag cav">group %s</span></td>'
              % esc(oc.get("group")))
        else:
            A('<td data-s="0" class="dash">&mdash;</td>')
        A('</tr>')
    A('</tbody></table></div></section>')

    # ------------------------------------------------------------- the cards
    A('<section id="tasks"><h2 class="sec">The prompts, verbatim</h2>')
    A('<p class="lead">Every prompt below is the exact text the agent was given. '
      'A reviewer judges the run against this wording and nothing else.</p>')
    for r in runs:
        m = r["meta"]
        oc = r.get("oracle_caveat")
        c = r["conclusion"]
        A('<article class="task" id="t-%s">' % esc(r["id"]))
        A('<div class="tk-h"><span class="tk-id">%s</span>' % esc(r["id"]))
        A('<span class="sp sp-%s">%s</span>' % (esc(r["species"]), esc(r["species"])))
        A('<span class="vd vd-%s">%s</span>' % (esc(c["verdict"]), esc(c["verdict"])))
        if oc:
            A('<span class="flag cav">oracle caveat &middot; group %s</span>'
              % esc(oc.get("group")))
        A('<span class="spacer"></span>')
        A('<span class="tk-meta mono">%d tools &middot; %d sub-agents &middot; '
          '%d decisions &middot; %s</span>'
          % (m["tool_calls"], m["sub_agents"], m["recorded_decisions"], esc(m["wall"])))
        A('</div>')
        A('<blockquote class="tk-q">%s</blockquote>' % esc(r["task"]))

        why = c.get("why")
        if not isinstance(why, str) or not why.strip():
            why = c.get("rationale")
        if isinstance(why, str) and why.strip():
            A('<details class="tk-d"><summary>What the run concluded</summary>')
            A('<div class="tk-why">%s</div></details>' % clean_ann(why))

        if oc:
            A('<div class="cav-box">')
            A('<p class="cb-h">Oracle caveat &mdash; group %s</p>' % esc(oc.get("group")))
            A('<p class="cb-m">%s</p>' % esc(oc.get("group_means", "")))
            bo = oc.get("bears_on")
            if isinstance(bo, list) and bo:
                A('<p class="cb-r">Bears on %s</p>'
                  % " ".join('<span class="chip">%s</span>' % esc(x) for x in bo
                             if isinstance(x, str)))
            A('<p class="fine">Defect record <span class="mono">%s</span>. '
              'The full record is on this run\'s page in the review build.</p>'
              % esc(oc.get("id", "")))
            A('</div>')
        A('</article>')
    A('</section>')

    # ------------------------------------------------------------ the rubric
    A('<section id="rubric"><h2 class="sec">What reviewers are asked, on every run</h2>')
    A('<p class="lead">%d items. Each is answered Yes, No, or Not applicable, '
      'against the prompt above it.</p>' % len(rubric))
    A('<div class="rub">')
    for it in rubric:
        A('<div class="ri"><span class="ri-c mono">%s</span><div>' % esc(it.get("code")))
        A('<p class="ri-l">%s</p>' % esc(it.get("label")))
        if isinstance(it.get("hint"), str) and it["hint"].strip():
            A('<p class="ri-h">%s</p>' % esc(it["hint"]))
        A('</div></div>')
    A('</div></section>')

    A('<footer class="foot"><p>Build <span class="mono">%s</span> &middot; '
      '%d runs &middot; generated from <span class="mono">runs.json</span> by '
      '<span class="mono">make_demo_all_tasks.py</span>.</p>'
      '<p>Live prototypes: <a href="A2-rail-answers.html">A2 review interface</a> '
      '&middot; <a href="../designbench-review-v2.html">full build with all %d traces</a>.'
      '</p></footer>' % (esc(build), n_total, n_total))
    A('</main>')
    A(SCRIPT)

    html = "\n".join(parts)

    # ------------------------------------------------------------- self-check
    assert "[object Object]" not in html, "object leaked into markup"
    for r in runs:
        assert r["task"] in html.replace("&#x27;", "'") or esc(r["task"]) in html, \
            "prompt missing for %s" % r["id"]
    for r in runs:
        assert 'id="t-%s"' % r["id"] in html, "card missing for %s" % r["id"]
    # The intent field must not appear, by name or by any distinctive value.
    # Single-letter values are not checkable (they are also run-id prefixes), so
    # the guard is: the field name never appears, and no multi-character value does.
    assert "tier" not in html.lower(), "intent field name leaked"
    for r in d["runs"]:
        t = r["tier"]
        if len(t) > 1:
            assert t not in html, "intent value %s leaked" % t

    with open(OUT, "w") as fh:
        fh.write(html)
    print("wrote %s  (%d bytes)" % (OUT, len(html)))
    print("runs=%d cards=%d caveats=%d rubric=%d"
          % (n_total, html.count('class="task" id="t-'), len(caveat_ids), len(rubric)))


def fmt_dur(mins):
    if mins < 1:
        return "%.0f s" % (mins * 60)
    if mins < 60:
        return "%.0f min" % mins
    return "%.1f h" % (mins / 60.0)


STYLE = """<style>
:root{
  --paper:#F6F8F7;--card:#FFFFFF;--sunk:#EDF1F0;--ink:#12212B;--ink-soft:#425559;
  --ink-faint:#5B6E74;--rule:#D2DBD9;--rule-soft:#E5EBEA;
  --accent:#0E6E7D;--accent-ink:#08505C;--accent-wash:#E0EEF0;
  --yes:#2C6E49;--yes-wash:#DBEBE1;--no:#9E3A28;--no-wash:#F3E0DC;
  --na:#5F7178;--na-wash:#E4EAEC;
  --warn:#8A5A12;--warn-wash:#F9EFDA;--warn-rule:#DFC083;
  --vio:#5B4B8A;--vio-wash:#E9E5F3;--vio-rule:#B5A9DA;
  --display:"Spectral",Georgia,serif;
  --body:"Source Sans 3",-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;
  --mono:"JetBrains Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  --pad:clamp(.8rem,3vw,2rem);
}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  --paper:#0F191D;--card:#16232A;--sunk:#1C2B32;--ink:#E9EFED;--ink-soft:#AEBFC3;
  --ink-faint:#84979C;--rule:#2B3C43;--rule-soft:#213036;
  --accent:#58BECC;--accent-ink:#93DBE5;--accent-wash:#153138;
  --yes:#74C598;--yes-wash:#16301F;--no:#E28B74;--no-wash:#331B16;
  --na:#93A5AD;--na-wash:#1E2B31;
  --warn:#E2B96C;--warn-wash:#2D2314;--warn-rule:#584520;
  --vio:#AFA0DC;--vio-wash:#241E36;--vio-rule:#4A3E74;
}}
:root[data-theme="dark"]{
  --paper:#0F191D;--card:#16232A;--sunk:#1C2B32;--ink:#E9EFED;--ink-soft:#AEBFC3;
  --ink-faint:#84979C;--rule:#2B3C43;--rule-soft:#213036;
  --accent:#58BECC;--accent-ink:#93DBE5;--accent-wash:#153138;
  --yes:#74C598;--yes-wash:#16301F;--no:#E28B74;--no-wash:#331B16;
  --na:#93A5AD;--na-wash:#1E2B31;
  --warn:#E2B96C;--warn-wash:#2D2314;--warn-rule:#584520;
  --vio:#AFA0DC;--vio-wash:#241E36;--vio-rule:#4A3E74;
}
*,*::before,*::after{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:11rem}
body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--body);
  font-size:17px;line-height:1.6;-webkit-font-smoothing:antialiased}
a{color:var(--accent-ink)}
.mono{font-family:var(--mono)}
.spacer{flex:1 1 auto}

.head{position:sticky;top:0;z-index:40;background:var(--card);
  border-bottom:1px solid var(--rule)}
.chrome{display:flex;align-items:center;gap:.5rem 1rem;flex-wrap:wrap;
  padding:.4rem var(--pad)}
.brand{font-family:var(--display);font-weight:700;font-size:1.05rem;line-height:1.15}
.brand span{display:block;font-family:var(--mono);font-size:.6rem;font-weight:400;
  color:var(--ink-faint);letter-spacing:.1em;text-transform:uppercase}
.links{display:flex;gap:.35rem;flex-wrap:wrap}
.tb{font-family:var(--body);font-size:.8rem;cursor:pointer;border:1px solid var(--rule);
  background:var(--paper);color:var(--ink-soft);border-radius:3px;padding:.24rem .55rem;
  text-decoration:none;display:inline-block}
.tb:hover{border-color:var(--accent);color:var(--accent-ink)}
.tb[aria-pressed="true"]{background:var(--accent-wash);border-color:var(--accent);
  color:var(--accent-ink);font-weight:600}
.prompt{padding:.6rem var(--pad) .7rem;background:var(--accent-wash);
  border-top:1px solid var(--rule)}
.pr-lab{font-family:var(--mono);font-size:.58rem;letter-spacing:.13em;
  text-transform:uppercase;color:var(--accent-ink);opacity:.85;margin:0 0 .1rem}
.pr-q{font-family:var(--display);font-size:1.34rem;font-weight:600;line-height:1.24;
  margin:0;max-width:60ch;text-wrap:balance}
.pr-meta{font-size:.86rem;color:var(--accent-ink);opacity:.9;margin:.25rem 0 0;
  max-width:78ch}
@media (max-height:820px){.pr-q{font-size:1.16rem}}

.wrap{padding:1.3rem var(--pad) 4rem;max-width:82rem}
h2.sec{font-family:var(--display);font-size:1.25rem;font-weight:700;
  margin:2.2rem 0 .5rem;padding-bottom:.3rem;border-bottom:2px solid var(--rule)}
section:first-child h2.sec{margin-top:0}
p.lead{font-size:.95rem;color:var(--ink-soft);margin:.2rem 0 .9rem;max-width:80ch}
p.fine{font-size:.8rem;color:var(--ink-faint);margin:.5rem 0 0;max-width:74ch}

.tiles{display:grid;gap:.6rem;grid-template-columns:repeat(auto-fit,minmax(11rem,1fr));
  margin-bottom:1rem}
.tile{background:var(--card);border:1px solid var(--rule);border-radius:3px;
  padding:.6rem .75rem}
.t-big{font-family:var(--display);font-size:1.7rem;font-weight:700;line-height:1.05;
  color:var(--accent-ink)}
.t-lab{font-size:.86rem;font-weight:600;margin-top:.15rem}
.t-sub{font-family:var(--mono);font-size:.66rem;color:var(--ink-faint);margin-top:.1rem}

.split{display:grid;gap:.7rem;grid-template-columns:repeat(auto-fit,minmax(20rem,1fr))}
.panel{background:var(--card);border:1px solid var(--rule);border-radius:3px;
  padding:.65rem .8rem}
h3.ph{font-size:.72rem;font-family:var(--mono);letter-spacing:.1em;text-transform:uppercase;
  color:var(--ink-faint);margin:0 0 .5rem}
table.mini{width:100%;border-collapse:collapse}
table.mini td{padding:.16rem .3rem;border-bottom:1px solid var(--rule-soft);
  font-size:.88rem;vertical-align:middle}
table.mini td.num{font-family:var(--mono);text-align:right;width:2.6rem}
td.barcell{width:40%}
.minibar{display:block;height:9px;background:var(--accent);opacity:.6;border-radius:1px;
  min-width:3px}
.cavg{border-left:3px solid var(--vio-rule);padding:.1rem 0 .35rem .6rem;
  margin-bottom:.55rem}
.cg-h{font-size:.9rem;font-weight:700;margin:0}
.cg-n{font-family:var(--mono);font-size:.68rem;font-weight:400;color:var(--ink-faint)}
.cg-m{font-size:.88rem;color:var(--ink-soft);margin:.15rem 0 .3rem;max-width:72ch}
.cg-ids{margin:0;display:flex;gap:.25rem;flex-wrap:wrap}

.chip{font-family:var(--mono);font-size:.68rem;font-weight:700;padding:.1rem .34rem;
  border-radius:3px;background:var(--sunk);color:var(--ink-soft);
  border:1px solid var(--rule);text-decoration:none;display:inline-block}
a.chip:hover{border-color:var(--accent);color:var(--accent-ink)}

.filters{display:flex;gap:.3rem;align-items:center;flex-wrap:wrap;margin-bottom:.5rem}
.filters .k{font-family:var(--mono);font-size:.6rem;letter-spacing:.09em;
  text-transform:uppercase;color:var(--ink-faint);font-weight:700}
.shown{font-family:var(--mono);font-size:.7rem;color:var(--ink-faint);margin-left:.4rem}

.tscroll{overflow-x:auto;border:1px solid var(--rule);border-radius:3px;
  background:var(--card)}
table.runs{width:100%;border-collapse:collapse;font-size:.86rem;min-width:60rem}
/* Not sticky: the page header is sticky and its height varies with wrapping,
   so a fixed offset here parks the header row in the middle of the table. */
table.runs th{background:var(--sunk);
  font-family:var(--mono);font-size:.62rem;letter-spacing:.08em;text-transform:uppercase;
  color:var(--ink-faint);text-align:left;padding:.4rem .5rem;cursor:pointer;
  border-bottom:1px solid var(--rule);white-space:nowrap;user-select:none}
table.runs th:hover{color:var(--accent-ink)}
table.runs th.num{text-align:right}
table.runs th[data-dir]::after{content:" \\2191";color:var(--accent)}
table.runs th[data-dir="desc"]::after{content:" \\2193";color:var(--accent)}
table.runs td{padding:.34rem .5rem;border-bottom:1px solid var(--rule-soft);
  vertical-align:top}
table.runs td.num{font-family:var(--mono);text-align:right;white-space:nowrap}
table.runs tbody tr:hover{background:var(--sunk)}
table.runs td.wide{max-width:34rem}
.tsk{display:block;overflow:hidden;text-overflow:ellipsis;display:-webkit-box;
  -webkit-line-clamp:2;-webkit-box-orient:vertical;color:var(--ink-soft)}
a.rid{font-family:var(--mono);font-weight:700;text-decoration:none;color:var(--accent-ink)}
a.rid:hover{text-decoration:underline}
td.dash{color:var(--ink-faint);text-align:center}

.sp{font-family:var(--mono);font-size:.66rem;font-weight:700;padding:.08rem .34rem;
  border-radius:3px;white-space:nowrap;border:1px solid transparent}
.sp-zebrafish{background:var(--accent-wash);color:var(--accent-ink);border-color:var(--accent)}
.sp-human{background:var(--yes-wash);color:var(--yes);border-color:var(--yes)}
.sp-mouse{background:var(--warn-wash);color:var(--warn);border-color:var(--warn-rule)}

.vd{font-family:var(--mono);font-size:.66rem;font-weight:700;padding:.08rem .34rem;
  border-radius:3px;white-space:nowrap;background:var(--na-wash);color:var(--na);
  border:1px solid var(--rule)}
.vd-feasible{background:var(--yes-wash);color:var(--yes);border-color:var(--yes)}
.vd-resolution_limited{background:var(--warn-wash);color:var(--warn);
  border-color:var(--warn-rule)}
.vd-biology_impossible{background:var(--no-wash);color:var(--no);border-color:var(--no)}
.vd-data_absent{background:var(--no-wash);color:var(--no);border-color:var(--no)}
.vd-label_unresolved{background:var(--sunk);color:var(--ink-soft);border-color:var(--rule)}

.flag{font-family:var(--mono);font-size:.64rem;font-weight:700;letter-spacing:.04em;
  text-transform:uppercase;padding:.1rem .38rem;border-radius:3px;white-space:nowrap;
  border:1px solid transparent}
.flag.cav{background:var(--vio-wash);color:var(--vio);border-color:var(--vio-rule)}

.task{background:var(--card);border:1px solid var(--rule);border-radius:3px;
  padding:.6rem .8rem .7rem;margin-bottom:.6rem}
.task:target{border-color:var(--accent);box-shadow:0 0 0 2px var(--accent-wash)}
.tk-h{display:flex;align-items:center;gap:.4rem;flex-wrap:wrap;margin-bottom:.4rem}
.tk-id{font-family:var(--mono);font-size:1.05rem;font-weight:700;color:var(--accent-ink)}
.tk-meta{font-size:.68rem;color:var(--ink-faint);white-space:nowrap}
.tk-q{font-family:var(--display);font-size:1.02rem;line-height:1.4;margin:0;
  padding:.4rem 0 .4rem .7rem;border-left:3px solid var(--accent);max-width:88ch}
.tk-d{margin-top:.45rem}
.tk-d summary{font-family:var(--mono);font-size:.68rem;letter-spacing:.07em;
  text-transform:uppercase;color:var(--ink-faint);cursor:pointer;font-weight:700}
.tk-d summary:hover{color:var(--accent-ink)}
.tk-why{font-size:.9rem;color:var(--ink-soft);background:var(--sunk);border-radius:3px;
  padding:.5rem .65rem;margin-top:.35rem;max-width:88ch}
.ann{font-weight:600;color:var(--ink)}
.cav-box{margin-top:.5rem;background:var(--vio-wash);border:1px solid var(--vio-rule);
  border-radius:3px;padding:.5rem .65rem}
.cb-h{font-family:var(--mono);font-size:.66rem;letter-spacing:.08em;text-transform:uppercase;
  font-weight:700;color:var(--vio);margin:0 0 .2rem}
.cb-m{font-size:.9rem;margin:0;max-width:80ch}
.cb-r{font-size:.8rem;margin:.35rem 0 0;display:flex;gap:.25rem;flex-wrap:wrap;
  align-items:center;color:var(--ink-faint)}

.rub{display:grid;gap:.4rem;grid-template-columns:repeat(auto-fit,minmax(24rem,1fr))}
.ri{display:grid;grid-template-columns:4.4rem 1fr;gap:.5rem;background:var(--card);
  border:1px solid var(--rule);border-radius:3px;padding:.45rem .6rem}
.ri-c{font-size:.72rem;font-weight:700;color:var(--accent-ink);padding-top:.12rem}
.ri-l{font-size:.9rem;font-weight:600;margin:0}
.ri-h{font-size:.82rem;color:var(--ink-faint);margin:.15rem 0 0}

.foot{margin-top:2.5rem;padding-top:.7rem;border-top:1px solid var(--rule);
  font-size:.82rem;color:var(--ink-faint)}
.foot p{margin:.2rem 0}
</style>"""


SCRIPT = """<script>
(function(){
  var tbl=document.getElementById('runs');
  if(!tbl) return;
  var tb=tbl.tBodies[0];
  var rows=[].slice.call(tb.rows);
  var shown=document.getElementById('shown');

  function num(td){var v=parseFloat(td.getAttribute('data-s'));return isNaN(v)?null:v;}
  [].slice.call(tbl.tHead.rows[0].cells).forEach(function(th,i){
    function sort(){
      var dir=th.getAttribute('data-dir')==='asc'?'desc':'asc';
      [].slice.call(tbl.tHead.rows[0].cells).forEach(function(o){o.removeAttribute('data-dir');});
      th.setAttribute('data-dir',dir);
      var s=rows.slice().sort(function(a,b){
        var A=a.cells[i], B=b.cells[i];
        var na=num(A), nb=num(B), c;
        if(na!==null&&nb!==null){c=na-nb;}
        else{c=String(A.getAttribute('data-s')||'').localeCompare(
               String(B.getAttribute('data-s')||''));}
        return dir==='asc'?c:-c;
      });
      s.forEach(function(r){tb.appendChild(r);});
    }
    th.addEventListener('click',sort);
    th.addEventListener('keydown',function(e){
      if(e.key==='Enter'||e.key===' '){e.preventDefault();sort();}
    });
  });

  var btns=[].slice.call(document.querySelectorAll('.tb.f'));
  function apply(f){
    var n=0;
    rows.forEach(function(r){
      var ok = f==='all' || (f==='caveat' ? r.getAttribute('data-cav')==='1'
                                          : r.getAttribute('data-species')===f);
      r.style.display = ok?'':'none';
      if(ok) n++;
    });
    if(shown) shown.textContent = n+' of '+rows.length+' rows';
    btns.forEach(function(b){
      b.setAttribute('aria-pressed', b.getAttribute('data-f')===f?'true':'false');
    });
  }
  btns.forEach(function(b){
    b.addEventListener('click',function(){apply(b.getAttribute('data-f'));});
  });
  apply('all');
})();
</script>"""


if __name__ == "__main__":
    main()
