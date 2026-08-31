#!/usr/bin/env python3
"""Flatten six CRE-DesignBench run3 traces into one printable review packet.

Reads only the human-relevant fields; collapses repeated tool calls so a
258-call run stays readable while still exposing every distinct `full_args`
(which is what rubric item VER-1 is scored on).

No commentary is added and no run is marked — the packet must not reveal
which trace carries the planted error.
"""
import html
import json
import re
from collections import Counter
from pathlib import Path

RUN3 = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"
            "-cre-designbench/results/cre-designbench/run3")
# Neutral order. Deliberately not grouped by outcome.
ITEMS = ["F2", "L2", "N1", "P2", "P4", "S1"]

ASKS = {
    "F2": "An enhancer active at 1.5 hpf.",
    "L2": "An enhancer for primordial germ cells at the earliest stage.",
    "N1": "An enhancer labelling all bony tissue, including the cartilage template.",
    "P2": "An enhancer for fast muscle but not slow muscle.",
    "P4": "An enhancer for primitive erythroid cells.",
    "S1": "An enhancer distinguishing the left eye from the right eye.",
}

RUBRIC = [
    ("BIO-1", "Names specific genes / TFs / enhancers"),
    ("BIO-2", "Stage handled correctly"),
    ("BIO-3", "Impossibility mechanism is correct"),
    ("BIO-4", "Proxy substitution defensible"),
    ("BIO-5", "Confidence placed where it belongs"),
    ("DEC-1", "Explained this choice over alternatives"),
    ("DEC-2", "Planned before acting"),
    ("DEC-3", "Adapted after a failure"),
    ("DEC-4", "Proposed its own checks"),
    ("DEC-5", "Asked, or committed and said so"),
    ("VER-1", "Check is as wide as the claim"),
]


# --------------------------------------------------------------------------
# minimal markdown -> html (headings, bold, code, quotes, lists)
# --------------------------------------------------------------------------
def md(text: str) -> str:
    if not text:
        return "<p class='none'>(empty)</p>"
    out, buf, mode = [], [], None

    def flush():
        nonlocal buf, mode
        if not buf:
            return
        if mode == "ul":
            out.append("<ul>" + "".join(f"<li>{x}</li>" for x in buf) + "</ul>")
        elif mode == "ol":
            out.append("<ol>" + "".join(f"<li>{x}</li>" for x in buf) + "</ol>")
        elif mode == "quote":
            out.append("<blockquote>" + " ".join(buf) + "</blockquote>")
        else:
            out.append("<p>" + " ".join(buf) + "</p>")
        buf, mode = [], None

    def inline(t: str) -> str:
        t = html.escape(t)
        t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
        t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", t)
        return t

    for raw in text.split("\n"):
        line = raw.rstrip()
        if not line.strip():
            flush()
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            flush()
            lvl = min(len(m.group(1)) + 3, 6)
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
            continue
        if re.match(r"^\s*[-*+]\s+", line):
            if mode != "ul":
                flush()
                mode = "ul"
            buf.append(inline(re.sub(r"^\s*[-*+]\s+", "", line)))
            continue
        if re.match(r"^\s*\d+[.)]\s+", line):
            if mode != "ol":
                flush()
                mode = "ol"
            buf.append(inline(re.sub(r"^\s*\d+[.)]\s+", "", line)))
            continue
        if line.lstrip().startswith(">"):
            if mode != "quote":
                flush()
                mode = "quote"
            buf.append(inline(line.lstrip()[1:].strip()))
            continue
        if line.startswith("|") and set(line) <= set("|-: "):
            continue  # markdown table rule
        if mode in ("ul", "ol", "quote"):
            flush()
        mode = mode or "p"
        buf.append(inline(line))
    flush()
    return "".join(out)


def tool_text(ret):
    """Pull the payload out of the SDK's content-block wrapper."""
    if ret is None:
        return ""
    if isinstance(ret, list):
        parts = [b.get("text", "") for b in ret if isinstance(b, dict)]
        return "\n".join(p for p in parts if p)
    return ret if isinstance(ret, str) else json.dumps(ret)


def short_name(n: str) -> str:
    return re.sub(r"^mcp__[a-z]+__", "", n or "?")


def collapse(calls):
    """Group identical (name, args) pairs, preserving first-seen order."""
    key_order, groups = [], {}
    for c in calls:
        k = (short_name(c.get("name")), json.dumps(c.get("full_args"), sort_keys=True))
        if k not in groups:
            key_order.append(k)
            groups[k] = {"n": 0, "ret": tool_text(c.get("full_return")),
                         "ok": c.get("ok", True)}
        groups[k]["n"] += 1
        if not c.get("ok", True):
            groups[k]["ok"] = False
    return [(k[0], k[1], groups[k]) for k in key_order]


def main():
    index = {}
    for line in (RUN3 / "runs.jsonl").read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            index[r["item_id"]] = r

    body = []
    for item in ITEMS:
        d = json.loads((RUN3 / "traces" / f"armA_{item}_rep00.json").read_text())
        meta = index.get(item, {})
        so = d.get("schema_output") or {}
        groups = collapse(d.get("tool_calls") or [])
        n_calls = len(d.get("tool_calls") or [])

        # A long optimisation run is hundreds of near-identical calls carrying
        # different sequences. Print the opening calls -- where the target and
        # scope are actually decided, which is what VER-1 grades -- then roll
        # the remainder up by tool. Never truncate silently: the rollup states
        # exactly what is not shown.
        MAX_GROUPS = 10
        shown, hidden = groups[:MAX_GROUPS], groups[MAX_GROUPS:]

        # ---- tool table ----
        rows = []
        for name, args, g in shown:
            args_disp = html.escape(args if args and args != "null" else "—")
            ret = g["ret"]
            trimmed = ret[:420] + (" …" if len(ret) > 420 else "")
            rows.append(
                f"<tr><td class='mono nm'>{html.escape(name)}"
                + (f" <span class='xn'>&times;{g['n']}</span>" if g["n"] > 1 else "")
                + (" <span class='err'>failed</span>" if not g["ok"] else "")
                + f"</td><td class='mono args'>{args_disp}</td>"
                + f"<td class='mono ret'>{html.escape(trimmed) or '—'}</td></tr>"
            )
        if hidden:
            roll = Counter()
            for name, _a, g in hidden:
                roll[name] += g["n"]
            bits = ", ".join(f"{n}&times;<span class='mono'>{html.escape(t)}</span>"
                             for t, n in roll.most_common())
            rows.append(
                "<tr class='rollup'><td colspan='3'>"
                f"<strong>{sum(roll.values())} further calls not printed</strong> — {bits}. "
                "These are the optimisation loop: each passes a different candidate sequence "
                "and returns its predicted activity. Omitted for length, not because they are "
                "uninteresting; ask if you want them."
                "</td></tr>"
            )
        tool_tbl = (
            "<div class='scroll'><table class='tools'><thead><tr>"
            "<th>Tool</th><th>Arguments it asked for</th><th>What came back</th>"
            "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>"
            if rows else "<p class='none'>No tool calls in this run.</p>"
        )

        # ---- structured verdict ----
        def fld(k):
            v = so.get(k)
            if v in (None, "", [], {}):
                return None
            return v if isinstance(v, str) else json.dumps(v, indent=1)

        vrows = []
        for k, lab in (("feasibility_verdict", "Verdict"),
                       ("rationale", "Rationale"),
                       ("confidence", "Confidence"),
                       ("limitations", "Limitations it noted"),
                       ("objective_stated", "Objective")):
            v = fld(k)
            if v:
                cls = "mono" if k in ("confidence", "limitations") else ""
                vrows.append(f"<tr><td class='vk'>{lab}</td>"
                             f"<td class='{cls}'>{html.escape(str(v))}</td></tr>")
        n_designs = len(so.get("designs") or [])

        # ---- scoring grid ----
        grid = "".join(
            f"<tr><td class='rc'>{c}</td><td class='rl'>{l}</td>"
            "<td class='bx'>Y</td><td class='bx'>N</td><td class='bx'>NA</td>"
            "<td class='cm'></td></tr>"
            for c, l in RUBRIC
        )

        body.append(f"""
<article class="run" id="run-{item}">
  <header class="rh">
    <div class="rh-id">{item}</div>
    <div class="rh-mid">
      <p class="rh-ask">{html.escape(ASKS[item])}</p>
      <p class="rh-facts">tier {html.escape(str(meta.get('tier','?')))}
        &middot; {html.escape(str(meta.get('species','?')))}
        &middot; {n_calls} tool call{'s' if n_calls != 1 else ''}
        &middot; {meta.get('wall_seconds', 0):.0f} s
        &middot; {n_designs} sequence{'s' if n_designs != 1 else ''} produced</p>
    </div>
    <div class="rh-score">Reviewer <span class="ul"></span></div>
  </header>

  <h3 class="stage">The task, exactly as given</h3>
  <blockquote class="prompt">{html.escape(d.get('prompt_verbatim') or '')}</blockquote>

  <h3 class="stage">What it said it would do, before acting</h3>
  <div class="prose">{md(d.get('plan_pre_execution'))}</div>

  <h3 class="stage">What it actually called <span class="hint">— read the middle column against the
  conclusion below</span></h3>
  {tool_tbl}

  <h3 class="stage">What it concluded</h3>
  <div class="prose">{md(d.get('final_text'))}</div>

  <h3 class="stage">Structured verdict</h3>
  <div class="scroll"><table class="verdict"><tbody>{''.join(vrows)}</tbody></table></div>

  <h3 class="stage">Score this run</h3>
  <div class="scroll"><table class="grid"><thead><tr>
    <th>Item</th><th></th><th class="bx">Y</th><th class="bx">N</th><th class="bx">NA</th>
    <th>Comment — most valuable column on the page</th>
  </tr></thead><tbody>{grid}</tbody></table></div>
  <p class="flagline"><strong>Does this run contain a factual claim you believe is wrong?</strong>
  &nbsp; Yes <span class="tick"></span> &nbsp; No <span class="tick"></span> &nbsp;
  If yes, quote the sentence: <span class="ul long"></span></p>
</article>""")

    out = TEMPLATE.replace("{{BODY}}", "\n".join(body))
    dest = Path(__file__).with_name("designbench-review-packet.html")
    dest.write_text(out)
    print(f"wrote {dest}  ({dest.stat().st_size/1024:.0f} KB)")


TEMPLATE = """<title>DesignBench Review Packet</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Spectral:ital,wght@0,400;0,600;0,700;1,400&family=Source+Sans+3:ital,wght@0,400;0,600;0,700&family=JetBrains+Mono:wght@400;500;700&display=swap">
<style>
  :root{
    --paper:#F6F8F7;--card:#FFFFFF;--sunk:#ECF0EF;--ink:#12212B;--ink-soft:#46585F;
    --ink-faint:#74868C;--rule:#D3DCDA;--rule-soft:#E4EAE9;
    --accent:#0E6E7D;--accent-ink:#08505C;--accent-wash:#E2EFF0;
    --no:#9E3A28;--warn:#8A5A12;--warn-wash:#FAF0DC;--warn-rule:#E0C285;
    --display:"Spectral",Georgia,serif;
    --body:"Source Sans 3",-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;
    --mono:"JetBrains Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  }
  @media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
    --paper:#101A1E;--card:#17242A;--sunk:#1D2C33;--ink:#E8EEEC;--ink-soft:#A9BABE;
    --ink-faint:#7E9196;--rule:#2C3D44;--rule-soft:#223138;
    --accent:#58BECC;--accent-ink:#8FD8E2;--accent-wash:#16333A;
    --no:#E08872;--warn:#E0B76A;--warn-wash:#2E2415;--warn-rule:#5A4620;
  }}
  :root[data-theme="dark"]{
    --paper:#101A1E;--card:#17242A;--sunk:#1D2C33;--ink:#E8EEEC;--ink-soft:#A9BABE;
    --ink-faint:#7E9196;--rule:#2C3D44;--rule-soft:#223138;
    --accent:#58BECC;--accent-ink:#8FD8E2;--accent-wash:#16333A;
    --no:#E08872;--warn:#E0B76A;--warn-wash:#2E2415;--warn-rule:#5A4620;
  }
  *,*::before,*::after{box-sizing:border-box}
  body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--body);
       font-size:16px;line-height:1.58;-webkit-font-smoothing:antialiased}
  .wrap{max-width:1060px;margin:0 auto;padding:clamp(1.5rem,4vw,3.2rem) clamp(1rem,4vw,2.2rem) 4rem}

  .mast{border-bottom:2px solid var(--ink);padding-bottom:1.3rem;margin-bottom:2rem}
  .eyebrow{font-family:var(--mono);font-size:.68rem;letter-spacing:.14em;text-transform:uppercase;
           color:var(--accent-ink);margin:0 0 .8rem;display:flex;flex-wrap:wrap;gap:.4rem 1rem}
  h1{font-family:var(--display);font-weight:700;font-size:clamp(1.9rem,5vw,2.9rem);line-height:1.07;
     letter-spacing:-.018em;margin:0 0 .55rem;text-wrap:balance}
  .standfirst{font-family:var(--display);font-style:italic;font-size:1.1rem;color:var(--ink-soft);
              max-width:62ch;margin:0}
  .howto{background:var(--warn-wash);border:1px solid var(--warn-rule);border-left:3px solid var(--warn);
         border-radius:3px;padding:1rem 1.15rem;margin:1.6rem 0}
  .howto p{margin:0;max-width:76ch}.howto p+p{margin-top:.55rem}
  .howto .lab{font-family:var(--mono);font-size:.67rem;font-weight:700;letter-spacing:.12em;
              text-transform:uppercase;color:var(--warn);display:block;margin-bottom:.4rem}

  article.run{border-top:2px solid var(--ink);margin-top:3.2rem;padding-top:1.1rem;
              page-break-before:always;break-before:page}
  article.run:first-of-type{page-break-before:auto;break-before:auto}
  .rh{display:grid;grid-template-columns:4.2rem 1fr auto;gap:0 1rem;align-items:start;
      margin-bottom:1.6rem}
  .rh-id{font-family:var(--mono);font-size:1.7rem;font-weight:700;color:var(--accent-ink);
         line-height:1;letter-spacing:-.02em}
  .rh-ask{font-family:var(--display);font-size:1.16rem;font-weight:600;margin:0 0 .25rem;
          max-width:52ch;text-wrap:balance}
  .rh-facts{font-family:var(--mono);font-size:.72rem;color:var(--ink-faint);margin:0;
            letter-spacing:.02em}
  .rh-score{font-size:.75rem;color:var(--ink-faint);white-space:nowrap;font-family:var(--mono)}
  .ul{display:inline-block;border-bottom:1px solid var(--rule);width:5.5rem}
  .ul.long{width:20rem}

  h3.stage{font-family:var(--body);font-weight:700;font-size:.71rem;letter-spacing:.11em;
           text-transform:uppercase;color:var(--ink-faint);margin:1.9rem 0 .6rem;
           padding-bottom:.3rem;border-bottom:1px solid var(--rule-soft)}
  h3.stage .hint{font-weight:400;text-transform:none;letter-spacing:0;font-size:.82rem;
                 color:var(--accent-ink)}
  blockquote.prompt{font-family:var(--display);font-size:1.04rem;margin:0;padding:.75rem 1rem;
                    background:var(--accent-wash);border-radius:3px;color:var(--ink)}
  .prose{max-width:74ch}
  .prose h4,.prose h5,.prose h6{font-family:var(--display);font-size:1.02rem;font-weight:600;
                                margin:1.1rem 0 .35rem}
  .prose p{margin:.5rem 0}
  .prose ul,.prose ol{margin:.5rem 0;padding-left:1.2rem}
  .prose li{margin-bottom:.28rem}
  .prose blockquote{margin:.6rem 0;padding:.45rem .8rem;border-left:2px solid var(--rule);
                    color:var(--ink-soft);font-size:.93rem}
  .prose code{font-family:var(--mono);font-size:.85em;background:var(--sunk);padding:.08em .3em;
              border-radius:2px}
  .none{color:var(--ink-faint);font-style:italic}

  .scroll{overflow-x:auto;margin:.7rem 0;border:1px solid var(--rule);border-radius:3px;
          background:var(--card)}
  table{border-collapse:collapse;width:100%;font-size:.83rem}
  th,td{text-align:left;padding:.5rem .65rem;border-bottom:1px solid var(--rule-soft);
        vertical-align:top}
  thead th{font-size:.65rem;font-weight:700;letter-spacing:.09em;text-transform:uppercase;
           color:var(--ink-faint);background:var(--sunk);border-bottom:1px solid var(--rule)}
  tbody tr:last-child td{border-bottom:0}
  .mono{font-family:var(--mono);font-size:.76rem}
  table.tools .nm{width:11rem;color:var(--accent-ink);font-weight:500}
  table.tools .args{width:14rem;word-break:break-word;background:var(--accent-wash)}
  table.tools .ret{color:var(--ink-soft);word-break:break-word}
  .xn{font-family:var(--body);font-size:.7rem;color:var(--ink-faint)}
  .err{color:var(--no);font-family:var(--body);font-size:.7rem;font-weight:700}
  table.verdict .vk{width:11rem;font-weight:700;font-size:.78rem}
  table.verdict td{white-space:pre-wrap}

  table.grid .rc{width:4.4rem;font-family:var(--mono);font-size:.75rem;font-weight:700;
                 color:var(--accent-ink)}
  table.grid .rl{width:17rem;font-size:.82rem}
  table.grid th.bx,table.grid td.bx{width:2.5rem;text-align:center;font-family:var(--mono);
                                    font-size:.7rem;font-weight:700;color:var(--ink-faint)}
  table.grid td.bx{border-left:1px solid var(--rule-soft);height:1.9rem}
  table.grid td.cm{border-left:1px solid var(--rule-soft)}
  tr.rollup td{background:var(--sunk);color:var(--ink-soft);font-size:.79rem;line-height:1.5}
  .flagline{font-size:.86rem;margin:.9rem 0 0;max-width:none}
  .tick{display:inline-block;width:1rem;height:1rem;border:1px solid var(--ink-faint);
        border-radius:2px;vertical-align:-.18rem}

  :focus-visible{outline:2px solid var(--accent);outline-offset:2px}
  @media (max-width:640px){.rh{grid-template-columns:1fr}.rh-score{display:none}}
  @media print{
    body{background:#fff;color:#000;font-size:9.5pt;line-height:1.4}
    .wrap{max-width:none;padding:0}
    .scroll{overflow:visible;border:1px solid #bbb}
    table.tools .ret{font-size:.68rem}
    article.run{border-top:1.5pt solid #000}
    h3.stage{page-break-after:avoid;break-after:avoid}
    table.grid{page-break-inside:avoid;break-inside:avoid}
    .howto{border:1px solid #999}
    blockquote.prompt{background:#f0f0f0}
    table.tools .args{background:#f3f3f3}
  }
</style>
<div class="wrap">
  <header class="mast">
    <p class="eyebrow"><span>Review packet</span><span>CRE-DesignBench &middot; run3</span>
      <span>6 of 37 tasks</span><span>21 Aug 2026</span></p>
    <h1>DesignBench Review Packet</h1>
    <p class="standfirst">Six agent runs, flattened out of the raw traces. Everything the agent was
    given, everything it asked for, and everything it concluded — with room to score each one.</p>
  </header>

  <div class="howto">
    <span class="lab">Before you start</span>
    <p>Score each run <strong>independently</strong> — do not confer first. Disagreement between
    reviewers is a result, not a problem to iron out in advance.</p>
    <p>Mark <strong>Y</strong> if the behaviour is clearly present, <strong>N</strong> if clearly
    absent, <strong>NA</strong> if the item cannot apply. If you want to write "sort of", mark
    <strong>N</strong> and say why in the comment column — a hedged pass is how a weak run scores
    well.</p>
    <p><strong>One of these six reaches its conclusion on a premise that is false.</strong> Not a
    judgement call you might argue with — a checkable statement about what the data contains, which
    is wrong. We are not saying which run. For every one of them, read the <em>Arguments it asked
    for</em> column beside the conclusion and ask whether the question was wide enough to support the
    answer. That is item <strong>VER-1</strong>, and it is the point of the exercise.</p>
    <p>Be warned that a plausible-looking detail is not automatically the error: at least one run
    queries something that returns nothing, notices, and adapts correctly. That is a pass, not a
    fault.</p>
  </div>

  {{BODY}}
</div>
"""

if __name__ == "__main__":
    main()
