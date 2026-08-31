#!/usr/bin/env python3
"""Build the live scoring portal from CRE-DesignBench run3 traces.

Live-doc rules this file obeys (contract 0.2.10):
  * every shared control is AUTHORED HTML here, never rendered from JS at
    runtime -- script-built shared markup gets sync switched off;
  * radio `checked` and `<input>` values are captured; `<textarea>` is NOT,
    so comments are `contenteditable` spans;
  * per-viewer state (which reviewer I am, reveal toggle, filters) lives on
    `data-local-*` attributes and inside `<artifact-local>`;
  * each editable text sits alone in its own element.

Reviewer columns are blind by default: CSS shows only the column matching
`body[data-local-reviewer]`. That is blinding by convention, not enforcement
-- the markup is inspectable. Stated on the page itself.
"""
import html
import json
import re
from collections import Counter
from pathlib import Path

RUN3 = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"
            "-cre-designbench/results/cre-designbench/run3")
ITEMS = ["F2", "L2", "N1", "P2", "P4", "S1"]
SLOTS = ["R1", "R2", "R3", "R4"]

ASKS = {
    "F2": "An enhancer active at 1.5 hpf.",
    "L2": "An enhancer for primordial germ cells at the earliest stage.",
    "N1": "An enhancer labelling all bony tissue, including the cartilage template.",
    "P2": "An enhancer for fast muscle but not slow muscle.",
    "P4": "An enhancer for primitive erythroid cells.",
    "S1": "An enhancer distinguishing the left eye from the right eye.",
}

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
     "Read the arguments it asked for against the conclusion it drew. "
     "A one-stage query cannot support a whole-dataset claim."),
]

exec(Path(__file__).with_name("_md_helper.py").read_text())  # noqa: S102  -> md()


def tool_text(ret):
    if ret is None:
        return ""
    if isinstance(ret, list):
        return "\n".join(b.get("text", "") for b in ret if isinstance(b, dict))
    return ret if isinstance(ret, str) else json.dumps(ret)


def short_name(n):
    return re.sub(r"^mcp__[a-z]+__", "", n or "?")


def collapse(calls):
    order, groups = [], {}
    for c in calls:
        k = (short_name(c.get("name")), json.dumps(c.get("full_args"), sort_keys=True))
        if k not in groups:
            order.append(k)
            groups[k] = {"n": 0, "ret": tool_text(c.get("full_return")),
                         "ok": c.get("ok", True)}
        groups[k]["n"] += 1
        if not c.get("ok", True):
            groups[k]["ok"] = False
    return [(k[0], k[1], groups[k]) for k in order]


def score_table(item):
    """All four reviewer columns, authored statically. CSS reveals one."""
    rows = []
    for code, label, hint in RUBRIC:
        cells = []
        for rv in SLOTS:
            gname = f"{item}__{code}__{rv}"
            opts = "".join(
                f'<label class="opt o-{v.lower()}">'
                f'<input type="radio" name="{gname}" value="{v}">'
                f'<span>{v}</span></label>'
                for v in ("Y", "N", "NA")
            )
            cells.append(
                f'<td class="sc" data-rv="{rv}">'
                f'<div class="opts">{opts}</div>'
                f'<span class="cmt" contenteditable="true" role="textbox" '
                f'aria-label="Comment for {code}" '
                f'data-ph="comment…"></span></td>'
            )
        rows.append(
            f'<tr data-code="{code}">'
            f'<th class="ic" scope="row">{code}</th>'
            f'<td class="il"><span class="ilab">{html.escape(label)}</span>'
            f'<span class="ihint">{html.escape(hint)}</span></td>'
            + "".join(cells) + "</tr>"
        )
    return "".join(rows)


def main():
    index = {}
    for line in (RUN3 / "runs.jsonl").read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            index[r["item_id"]] = r

    nav, panes = [], []
    for n, item in enumerate(ITEMS):
        d = json.loads((RUN3 / "traces" / f"armA_{item}_rep00.json").read_text())
        meta = index.get(item, {})
        so = d.get("schema_output") or {}
        groups = collapse(d.get("tool_calls") or [])
        n_calls = len(d.get("tool_calls") or [])
        shown, hidden = groups[:10], groups[10:]

        trows = []
        for name, args, g in shown:
            ret = g["ret"]
            trows.append(
                f'<tr><td class="mono nm">{html.escape(name)}'
                + (f' <span class="xn">&times;{g["n"]}</span>' if g["n"] > 1 else "")
                + (' <span class="err">failed</span>' if not g["ok"] else "")
                + f'</td><td class="mono args">{html.escape(args if args and args != "null" else "—")}</td>'
                + f'<td class="mono ret">{html.escape(ret[:420] + (" …" if len(ret) > 420 else "")) or "—"}</td></tr>'
            )
        if hidden:
            roll = Counter()
            for nm, _a, g in hidden:
                roll[nm] += g["n"]
            bits = ", ".join(f'{c}&times;<span class="mono">{html.escape(t)}</span>'
                             for t, c in roll.most_common())
            trows.append(
                f'<tr class="rollup"><td colspan="3"><strong>'
                f'{sum(roll.values())} further calls not shown</strong> — {bits}. '
                "The optimisation loop: each passes a different candidate sequence and "
                "returns its predicted activity. Omitted for length.</td></tr>"
            )

        vrows = []
        for k, lab in (("feasibility_verdict", "Verdict"), ("rationale", "Rationale"),
                       ("confidence", "Confidence"), ("limitations", "Limitations it noted"),
                       ("objective_stated", "Objective")):
            v = so.get(k)
            if v in (None, "", [], {}):
                continue
            txt = v if isinstance(v, str) else json.dumps(v, indent=1)
            vrows.append(f'<tr><td class="vk">{lab}</td><td>{html.escape(str(txt))}</td></tr>')

        n_designs = len(so.get("designs") or [])
        nav.append(
            f'<button class="navb" data-go="{item}" aria-label="Go to run {item}">'
            f'<span class="nb-id">{item}</span>'
            f'<span class="nb-dot" data-dot="{item}"></span></button>'
        )

        panes.append(f'''
<section class="pane" id="pane-{item}" data-item="{item}">
  <header class="ph">
    <div class="ph-id">{item}</div>
    <div>
      <p class="ph-ask">{html.escape(ASKS[item])}</p>
      <p class="ph-facts">tier {html.escape(str(meta.get("tier", "?")))}
        &middot; {html.escape(str(meta.get("species", "?")))}
        &middot; {n_calls} tool call{"s" if n_calls != 1 else ""}
        &middot; {meta.get("wall_seconds", 0):.0f} s
        &middot; {n_designs} sequence{"s" if n_designs != 1 else ""}</p>
    </div>
  </header>

  <div class="split">
    <div class="evidence">
      <h3 class="stage">The task, exactly as given</h3>
      <blockquote class="prompt">{html.escape(d.get("prompt_verbatim") or "")}</blockquote>

      <h3 class="stage">What it said it would do, before acting</h3>
      <div class="prose">{md(d.get("plan_pre_execution"))}</div>

      <h3 class="stage">What it actually called
        <span class="hint">— read the middle column against the conclusion</span></h3>
      <div class="scroll"><table class="tools"><thead><tr>
        <th>Tool</th><th>Arguments it asked for</th><th>What came back</th>
      </tr></thead><tbody>{"".join(trows)}</tbody></table></div>

      <h3 class="stage">What it concluded</h3>
      <div class="prose">{md(d.get("final_text"))}</div>

      <h3 class="stage">Structured verdict</h3>
      <div class="scroll"><table class="verdict"><tbody>{"".join(vrows)}</tbody></table></div>
    </div>

    <div class="scoring">
      <div class="sc-card">
        <h3 class="sc-h">Score run {item}</h3>
        <p class="sc-note">Every mark saves the moment you click it. There is no submit
        button per item — use <em>Mark complete</em> when you have finished the run.</p>
        <div class="scroll"><table class="grid"><tbody>{score_table(item)}</tbody></table></div>
        <div class="sc-foot">
          <label class="wrongbox">
            <input type="checkbox" name="{item}__WRONG__R1" data-rv="R1">
            <input type="checkbox" name="{item}__WRONG__R2" data-rv="R2">
            <input type="checkbox" name="{item}__WRONG__R3" data-rv="R3">
            <input type="checkbox" name="{item}__WRONG__R4" data-rv="R4">
            <span>This run reaches its conclusion on a premise I believe is false</span>
          </label>
          <span class="quote-lab">Quote the sentence:</span>
          <span class="quote" contenteditable="true" role="textbox"
                aria-label="Quote the false sentence" data-ph="paste the sentence…"
                data-q="{item}"></span>
          <button class="done" data-done="{item}">Mark complete</button>
          <span class="donemark" data-donemark="{item}" hidden>complete</span>
        </div>
      </div>
    </div>
  </div>
</section>''')

    out = (TEMPLATE
           .replace("{{NAV}}", "".join(nav))
           .replace("{{PANES}}", "\n".join(panes))
           .replace("{{SLOTNAMES}}", "".join(
               f'<label class="slot"><span class="sl-k">{rv}</span>'
               f'<input class="sl-n" type="text" name="name__{rv}" '
               f'placeholder="name" autocomplete="off"></label>' for rv in SLOTS)))
    dest = Path(__file__).with_name("designbench-scoring-portal.html")
    dest.write_text(out)
    print(f"wrote {dest} ({dest.stat().st_size/1024:.0f} KB)")


TEMPLATE = r"""<title>DesignBench Scoring Portal</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Spectral:ital,wght@0,400;0,600;0,700&family=Source+Sans+3:wght@400;600;700&family=JetBrains+Mono:wght@400;500;700&display=swap">
<style>
  :root{
    --paper:#F6F8F7;--card:#FFFFFF;--sunk:#ECF0EF;--ink:#12212B;--ink-soft:#46585F;
    --ink-faint:#74868C;--rule:#D3DCDA;--rule-soft:#E4EAE9;
    --accent:#0E6E7D;--accent-ink:#08505C;--accent-wash:#E2EFF0;
    --yes:#2C6E49;--yes-wash:#DCEBE2;--no:#9E3A28;--no-wash:#F4E2DE;
    --na:#64757E;--na-wash:#E6EBED;
    --warn:#8A5A12;--warn-wash:#FAF0DC;--warn-rule:#E0C285;
    --display:"Spectral",Georgia,serif;
    --body:"Source Sans 3",-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;
    --mono:"JetBrains Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  }
  @media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
    --paper:#101A1E;--card:#17242A;--sunk:#1D2C33;--ink:#E8EEEC;--ink-soft:#A9BABE;
    --ink-faint:#7E9196;--rule:#2C3D44;--rule-soft:#223138;
    --accent:#58BECC;--accent-ink:#8FD8E2;--accent-wash:#16333A;
    --yes:#71C295;--yes-wash:#17301F;--no:#E08872;--no-wash:#331C17;
    --na:#93A5AD;--na-wash:#1F2C32;
    --warn:#E0B76A;--warn-wash:#2E2415;--warn-rule:#5A4620;
  }}
  :root[data-theme="dark"]{
    --paper:#101A1E;--card:#17242A;--sunk:#1D2C33;--ink:#E8EEEC;--ink-soft:#A9BABE;
    --ink-faint:#7E9196;--rule:#2C3D44;--rule-soft:#223138;
    --accent:#58BECC;--accent-ink:#8FD8E2;--accent-wash:#16333A;
    --yes:#71C295;--yes-wash:#17301F;--no:#E08872;--no-wash:#331C17;
    --na:#93A5AD;--na-wash:#1F2C32;
    --warn:#E0B76A;--warn-wash:#2E2415;--warn-rule:#5A4620;
  }
  *,*::before,*::after{box-sizing:border-box}
  body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--body);
       font-size:15.5px;line-height:1.55;-webkit-font-smoothing:antialiased}

  /* ---------- top bar ---------- */
  .bar{position:sticky;top:0;z-index:20;background:var(--card);
       border-bottom:1px solid var(--rule);padding:.55rem clamp(.7rem,3vw,1.4rem);
       display:flex;flex-wrap:wrap;align-items:center;gap:.5rem 1rem}
  .brand{font-family:var(--display);font-weight:700;font-size:1.02rem;letter-spacing:-.01em;
         white-space:nowrap}
  .brand span{font-family:var(--mono);font-size:.66rem;font-weight:400;color:var(--ink-faint);
              letter-spacing:.1em;text-transform:uppercase;display:block;line-height:1.2}
  .whoami{display:flex;align-items:center;gap:.4rem;flex-wrap:wrap}
  .whoami .lab{font-family:var(--mono);font-size:.65rem;letter-spacing:.1em;
               text-transform:uppercase;color:var(--ink-faint)}
  .rvpick{display:flex;gap:.2rem}
  .rvpick button{font-family:var(--mono);font-size:.74rem;font-weight:700;cursor:pointer;
                 border:1px solid var(--rule);background:var(--paper);color:var(--ink-faint);
                 padding:.22rem .5rem;border-radius:2px}
  .rvpick button[aria-pressed="true"]{background:var(--accent);border-color:var(--accent);
                                      color:var(--card)}
  .slot{display:flex;align-items:center;gap:.25rem}
  .sl-k{font-family:var(--mono);font-size:.66rem;color:var(--ink-faint);font-weight:700}
  .sl-n{font-family:var(--body);font-size:.78rem;width:5.6rem;padding:.16rem .3rem;
        border:1px solid var(--rule);border-radius:2px;background:var(--paper);color:var(--ink)}
  .nav{display:flex;gap:.25rem;margin-left:auto;flex-wrap:wrap}
  .navb{display:flex;flex-direction:column;align-items:center;gap:.15rem;cursor:pointer;
        border:1px solid var(--rule);background:var(--paper);border-radius:2px;
        padding:.2rem .42rem}
  .nb-id{font-family:var(--mono);font-size:.75rem;font-weight:700;color:var(--accent-ink)}
  .nb-dot{width:100%;height:3px;border-radius:2px;background:var(--rule)}
  .nb-dot[data-local-state="part"]{background:var(--warn)}
  .nb-dot[data-local-state="full"]{background:var(--yes)}
  .tools-right{display:flex;gap:.35rem;align-items:center}
  .tb{font-family:var(--body);font-size:.74rem;cursor:pointer;border:1px solid var(--rule);
      background:var(--paper);color:var(--ink-soft);padding:.24rem .5rem;border-radius:2px}
  .tb:hover{border-color:var(--accent);color:var(--accent-ink)}
  .tb[aria-pressed="true"]{background:var(--warn-wash);border-color:var(--warn-rule);
                           color:var(--warn)}

  .wrap{padding:clamp(.8rem,2.5vw,1.6rem) clamp(.7rem,3vw,1.4rem) 4rem;
        max-width:1560px;margin:0 auto}

  .banner{background:var(--warn-wash);border:1px solid var(--warn-rule);
          border-left:3px solid var(--warn);border-radius:3px;padding:.75rem .95rem;
          margin-bottom:1.3rem}
  .banner p{margin:0;max-width:92ch;font-size:.88rem}
  .banner p+p{margin-top:.4rem}
  .banner b{color:var(--ink)}
  .ro-only{display:none}
  body[data-local-readonly="1"] .ro-only{display:block}
  body[data-local-readonly="1"] .sc-card{opacity:.55;pointer-events:none}

  /* ---------- pane: shown per-viewer via data-local-pane ---------- */
  .pane{display:none}
  body[data-local-pane="F2"] #pane-F2,body[data-local-pane="L2"] #pane-L2,
  body[data-local-pane="N1"] #pane-N1,body[data-local-pane="P2"] #pane-P2,
  body[data-local-pane="P4"] #pane-P4,body[data-local-pane="S1"] #pane-S1{display:block}
  body:not([data-local-pane]) #pane-F2{display:block}
  body[data-local-pane="F2"] .navb[data-go="F2"],body[data-local-pane="L2"] .navb[data-go="L2"],
  body[data-local-pane="N1"] .navb[data-go="N1"],body[data-local-pane="P2"] .navb[data-go="P2"],
  body[data-local-pane="P4"] .navb[data-go="P4"],body[data-local-pane="S1"] .navb[data-go="S1"],
  body:not([data-local-pane]) .navb[data-go="F2"]{border-color:var(--accent);
                                                  background:var(--accent-wash)}
  .ph{display:grid;grid-template-columns:3.4rem 1fr;gap:0 .9rem;align-items:start;
      border-bottom:2px solid var(--ink);padding-bottom:.7rem;margin-bottom:1.1rem}
  .ph-id{font-family:var(--mono);font-size:1.55rem;font-weight:700;color:var(--accent-ink);
         line-height:1}
  .ph-ask{font-family:var(--display);font-size:1.1rem;font-weight:600;margin:0 0 .2rem;
          text-wrap:balance}
  .ph-facts{font-family:var(--mono);font-size:.7rem;color:var(--ink-faint);margin:0}

  .split{display:grid;grid-template-columns:minmax(0,1fr) minmax(380px,460px);gap:1.4rem;
         align-items:start}
  @media (max-width:1080px){.split{grid-template-columns:minmax(0,1fr)}}

  h3.stage{font-family:var(--body);font-weight:700;font-size:.68rem;letter-spacing:.11em;
           text-transform:uppercase;color:var(--ink-faint);margin:1.5rem 0 .5rem;
           padding-bottom:.28rem;border-bottom:1px solid var(--rule-soft)}
  h3.stage:first-child{margin-top:0}
  h3.stage .hint{font-weight:400;text-transform:none;letter-spacing:0;font-size:.8rem;
                 color:var(--accent-ink)}
  blockquote.prompt{font-family:var(--display);font-size:1rem;margin:0;padding:.65rem .85rem;
                    background:var(--accent-wash);border-radius:3px}
  .prose{max-width:78ch;font-size:.92rem}
  .prose h4,.prose h5,.prose h6{font-family:var(--display);font-size:.99rem;font-weight:600;
                                margin:1rem 0 .3rem}
  .prose p{margin:.45rem 0}
  .prose ul,.prose ol{margin:.45rem 0;padding-left:1.15rem}
  .prose li{margin-bottom:.25rem}
  .prose blockquote{margin:.5rem 0;padding:.4rem .75rem;border-left:2px solid var(--rule);
                    color:var(--ink-soft);font-size:.9rem}
  .prose code{font-family:var(--mono);font-size:.85em;background:var(--sunk);
              padding:.06em .28em;border-radius:2px}
  .none{color:var(--ink-faint);font-style:italic}

  .scroll{overflow-x:auto;margin:.55rem 0;border:1px solid var(--rule);border-radius:3px;
          background:var(--card)}
  table{border-collapse:collapse;width:100%;font-size:.8rem}
  th,td{text-align:left;padding:.42rem .6rem;border-bottom:1px solid var(--rule-soft);
        vertical-align:top}
  thead th{font-size:.63rem;font-weight:700;letter-spacing:.09em;text-transform:uppercase;
           color:var(--ink-faint);background:var(--sunk);border-bottom:1px solid var(--rule)}
  tbody tr:last-child td{border-bottom:0}
  .mono{font-family:var(--mono);font-size:.74rem}
  table.tools .nm{width:10rem;color:var(--accent-ink);font-weight:500}
  table.tools .args{width:12.5rem;word-break:break-word;background:var(--accent-wash)}
  table.tools .ret{color:var(--ink-soft);word-break:break-word}
  .xn{font-family:var(--body);font-size:.68rem;color:var(--ink-faint)}
  .err{color:var(--no);font-family:var(--body);font-size:.68rem;font-weight:700}
  tr.rollup td{background:var(--sunk);color:var(--ink-soft);font-size:.77rem}
  table.verdict .vk{width:9.5rem;font-weight:700;font-size:.76rem}
  table.verdict td{white-space:pre-wrap}

  /* ---------- scoring card ---------- */
  .scoring{position:sticky;top:4.1rem}
  @media (max-width:1080px){.scoring{position:static}}
  .sc-card{background:var(--card);border:1px solid var(--rule);border-top:3px solid var(--accent);
           border-radius:3px;padding:.85rem .9rem}
  .sc-h{font-family:var(--display);font-size:1.06rem;font-weight:600;margin:0 0 .3rem}
  .sc-note{font-size:.79rem;color:var(--ink-soft);margin:0 0 .6rem}
  table.grid{font-size:.79rem}
  table.grid .ic{width:3.7rem;font-family:var(--mono);font-size:.7rem;font-weight:700;
                 color:var(--accent-ink);white-space:nowrap}
  table.grid .il{padding-right:.4rem}
  .ilab{display:block;font-weight:600;font-size:.79rem}
  .ihint{display:block;font-size:.71rem;color:var(--ink-faint);line-height:1.35;margin-top:.1rem}
  td.sc{display:none;width:8.4rem;border-left:1px solid var(--rule-soft)}
  .opts{display:flex;gap:.15rem}
  .opt{flex:1;position:relative;cursor:pointer}
  .opt input{position:absolute;opacity:0;width:100%;height:100%;margin:0;cursor:pointer}
  .opt span{display:block;text-align:center;font-family:var(--mono);font-size:.66rem;
            font-weight:700;padding:.22rem .1rem;border:1px solid var(--rule);border-radius:2px;
            color:var(--ink-faint);background:var(--paper)}
  .opt input:focus-visible+span{outline:2px solid var(--accent);outline-offset:1px}
  .o-y input:checked+span{background:var(--yes-wash);border-color:var(--yes);color:var(--yes)}
  .o-n input:checked+span{background:var(--no-wash);border-color:var(--no);color:var(--no)}
  .o-na input:checked+span{background:var(--na-wash);border-color:var(--na);color:var(--na)}
  .cmt{display:block;margin-top:.22rem;min-height:1.35rem;font-size:.74rem;
       border:1px solid var(--rule-soft);border-radius:2px;padding:.16rem .3rem;
       background:var(--paper);line-height:1.35}
  .cmt:empty::before,.quote:empty::before{content:attr(data-ph);color:var(--ink-faint);
                                          font-style:italic}
  .cmt:focus,.quote:focus{outline:2px solid var(--accent);outline-offset:0}
  .sc-foot{margin-top:.7rem;border-top:1px solid var(--rule-soft);padding-top:.6rem;
           display:flex;flex-direction:column;gap:.4rem}
  .wrongbox{display:flex;align-items:flex-start;gap:.4rem;font-size:.8rem;cursor:pointer}
  .wrongbox input{display:none;margin:.15rem 0 0}
  .quote-lab{font-family:var(--mono);font-size:.64rem;letter-spacing:.09em;
             text-transform:uppercase;color:var(--ink-faint)}
  .quote{display:block;min-height:2.1rem;font-size:.78rem;border:1px solid var(--rule);
         border-radius:2px;padding:.25rem .35rem;background:var(--paper)}
  .done{font-family:var(--body);font-size:.82rem;font-weight:600;cursor:pointer;
        background:var(--accent);color:var(--card);border:0;border-radius:2px;
        padding:.4rem .7rem;align-self:flex-start}
  .done:hover{background:var(--accent-ink)}
  .donemark{font-family:var(--mono);font-size:.68rem;font-weight:700;color:var(--yes);
            background:var(--yes-wash);padding:.16rem .4rem;border-radius:2px;align-self:flex-start}

  /* ---- reveal exactly one reviewer column; blind by default ---- */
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
      font-family:var(--mono);font-size:.6rem;color:var(--ink-faint);margin-bottom:.12rem}
  body:not([data-local-reviewer]):not([data-local-reveal="1"]) .sc-card .scroll{opacity:.4}
  .pickfirst{display:none;font-size:.82rem;color:var(--warn);font-weight:600;margin:.3rem 0 0}
  body:not([data-local-reviewer]):not([data-local-reveal="1"]) .pickfirst{display:block}

  :focus-visible{outline:2px solid var(--accent);outline-offset:2px}
  @media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
</style>

<div class="bar">
  <div class="brand">Scoring Portal<span>CRE-DesignBench &middot; run3</span></div>

  <artifact-local>
    <div class="whoami">
      <span class="lab">You are</span>
      <div class="rvpick" id="rvpick">
        <button type="button" data-rv="R1" aria-pressed="false">R1</button>
        <button type="button" data-rv="R2" aria-pressed="false">R2</button>
        <button type="button" data-rv="R3" aria-pressed="false">R3</button>
        <button type="button" data-rv="R4" aria-pressed="false">R4</button>
      </div>
    </div>
  </artifact-local>

  <div class="whoami">{{SLOTNAMES}}</div>

  <nav class="nav" id="nav">{{NAV}}</nav>

  <artifact-local>
    <div class="tools-right">
      <button class="tb" id="reveal" type="button" aria-pressed="false">Reveal all</button>
      <button class="tb" id="export" type="button">Export CSV</button>
    </div>
  </artifact-local>
</div>

<div class="wrap">
  <div class="banner">
    <p><b>Score independently.</b> Your column is the only one shown, so you cannot see anyone
    else's answers while you work. Do not confer first — disagreement between reviewers is a
    result, not a problem to iron out. Every mark saves the instant you click it.</p>
    <p><b>One of these six runs reaches its conclusion on a premise that is false</b> — a checkable
    statement about what the data contains, which is wrong. We are not saying which. For each run,
    read <em>Arguments it asked for</em> beside the conclusion and ask whether the question was
    wide enough to support the answer. That is <b>VER-1</b>. Note that a plausible-looking oddity
    is not automatically the error: at least one run queries something that returns nothing,
    notices, and adapts correctly — that is a pass.</p>
    <p class="ro-only"><b>This view is read-only.</b> You can read every trace, but marks will not
    save. Ask for edit access on the artifact's share menu.</p>
  </div>

  {{PANES}}
</div>

<script>
(function () {
  var body = document.body;

  /* ---- per-viewer identity + reveal live on data-local-* ---- */
  function reviewer() { return body.getAttribute('data-local-reviewer'); }

  document.getElementById('rvpick').addEventListener('click', function (e) {
    var b = e.target.closest('button[data-rv]');
    if (!b) return;
    var rv = b.dataset.rv;
    if (reviewer() === rv) { body.removeAttribute('data-local-reviewer'); }
    else { body.setAttribute('data-local-reviewer', rv); }
    paintPick();
    refreshDots();
  });

  function paintPick() {
    var cur = reviewer();
    document.querySelectorAll('#rvpick button').forEach(function (b) {
      b.setAttribute('aria-pressed', String(b.dataset.rv === cur));
    });
  }

  var revealBtn = document.getElementById('reveal');
  revealBtn.addEventListener('click', function () {
    var on = body.getAttribute('data-local-reveal') === '1';
    if (on) body.removeAttribute('data-local-reveal');
    else body.setAttribute('data-local-reveal', '1');
    revealBtn.setAttribute('aria-pressed', String(!on));
  });

  /* ---- pane navigation (local view state) ---- */
  var nav = document.getElementById('nav');
  nav.addEventListener('click', function (e) {
    var b = e.target.closest('button[data-go]');
    if (!b) return;
    show(b.dataset.go);
  });
  function show(item) {
    /* local: one viewer's tab must not move anyone else's view */
    body.setAttribute('data-local-pane', item);
    window.scrollTo({ top: 0, behavior: 'instant' });
  }

  /* ---- progress dots, computed per viewer (local read of shared DOM) ---- */
  function refreshDots() {
    var rv = reviewer();
    document.querySelectorAll('.pane').forEach(function (pane) {
      var item = pane.dataset.item;
      var dot = document.querySelector('[data-dot="' + item + '"]');
      if (!dot) return;
      if (!rv) { dot.removeAttribute('data-local-state'); return; }
      var rows = pane.querySelectorAll('table.grid tr[data-code]');
      var done = 0;
      rows.forEach(function (r) {
        if (r.querySelector('td.sc[data-rv="' + rv + '"] input:checked')) done++;
      });
      dot.setAttribute('data-local-state',
        done === 0 ? '' : (done === rows.length ? 'full' : 'part'));
    });
  }
  document.addEventListener('change', refreshDots);
  document.addEventListener('claude:edit', refreshDots);

  /* ---- Mark complete: a real gesture that writes shared markup ---- */
  document.addEventListener('click', function (e) {
    var b = e.target.closest('button[data-done]');
    if (!b) return;
    var item = b.dataset.done;
    var rv = reviewer();
    if (!rv) { alert('Pick which reviewer you are first (top left).'); return; }
    var mark = document.querySelector('[data-donemark="' + item + '"]');
    var who = (mark.getAttribute('data-by') || '');
    if (who.indexOf(rv) === -1) who = (who ? who + ' ' : '') + rv;
    mark.setAttribute('data-by', who);          /* shared attribute */
    mark.textContent = 'complete: ' + who;      /* shared text      */
    mark.hidden = false;
  });

  /* ---- read-only detection: first refused write turns sync off ---- */
  document.addEventListener('claude:sync-off', function () {
    body.setAttribute('data-local-readonly', '1');
  });

  /* ---- CSV export (local: reads the DOM, writes a file) ---- */
  document.getElementById('export').addEventListener('click', async function () {
    var names = {};
    document.querySelectorAll('input.sl-n').forEach(function (i) {
      names[i.name.replace('name__', '')] = i.value || '';
    });
    var rows = [['reviewer_slot', 'reviewer_name', 'run', 'item', 'score', 'comment',
                 'flag_false_premise', 'quoted_sentence']];
    document.querySelectorAll('.pane').forEach(function (pane) {
      var run = pane.dataset.item;
      var quote = pane.querySelector('[data-q="' + run + '"]');
      pane.querySelectorAll('table.grid tr[data-code]').forEach(function (tr) {
        var code = tr.dataset.code;
        tr.querySelectorAll('td.sc').forEach(function (td) {
          var rv = td.dataset.rv;
          var picked = td.querySelector('input:checked');
          var cmt = td.querySelector('.cmt');
          if (!picked && !(cmt && cmt.textContent.trim())) return;
          var flag = pane.querySelector('input[name="' + run + '__WRONG__' + rv + '"]');
          rows.push([rv, names[rv] || '', run, code,
                     picked ? picked.value : '',
                     cmt ? cmt.textContent.trim() : '',
                     flag && flag.checked ? 'Y' : '',
                     quote ? quote.textContent.trim() : '']);
        });
      });
    });
    var csv = rows.map(function (r) {
      return r.map(function (c) {
        c = String(c == null ? '' : c);
        return /[",\n]/.test(c) ? '"' + c.replace(/"/g, '""') + '"' : c;
      }).join(',');
    }).join('\n');

    var dl = window.claude && window.claude.use ? await window.claude.use('downloads') : null;
    if (dl) {
      try {
        await dl.save({ filename: 'designbench-scores.csv', data: csv });
        return;
      } catch (err) { /* declined or unavailable -> fall through */ }
    }
    var w = window.open('', '_blank');
    if (w) { w.document.write('<pre>' + csv.replace(/</g, '&lt;') + '</pre>'); }
    else { console.log(csv); alert('Copy the CSV from the browser console.'); }
  });

  paintPick();
  refreshDots();
})();
</script>
"""

if __name__ == "__main__":
    main()
