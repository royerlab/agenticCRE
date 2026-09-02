#!/usr/bin/env python3.12
"""Render the Run4 board JSON to a self-contained HTML page."""
import argparse, html, json

STATE = {"done": ("ok", "complete"), "running": ("work", "in flight"),
         "failed": ("bad", "failed"), "queued": ("idle", "queued")}
TIERS = {"C": "Cross-species", "L": "Locus", "T": "Temporal", "S": "Specificity",
         "F": "Feasibility", "N": "Negative", "P": "Panel", "X": "Cross-tier", "Z": "Stress"}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True); ap.add_argument("--html", required=True)
    a = ap.parse_args()
    d = json.load(open(a.json)); rows = d["rows"]
    n = {k: sum(1 for r in rows if r["state"] == k) for k in STATE}
    maxev = max([r["events"] for r in rows] + [1])

    def cell(r):
        klass, label = STATE[r["state"]]
        ev = r["events"]; pct = int(100 * ev / maxev) if ev else 0
        age = "—" if r["age_min"] is None else f"{r['age_min']}m"
        cost = "—" if r["cost"] is None else f"${r['cost']:.2f}"
        wall = "—" if r["wall"] is None else f"{r['wall'] / 60:.1f}m"
        seqs = f"{r['seqs']}" if r["seqs"] else "—"
        v = html.escape(r["verdict"][:150]) if r["verdict"] else ""
        return f"""<tr class="r {klass}">
<td class="id">{r['id']}</td>
<td><span class="pill {klass}">{label}</span></td>
<td class="num">{ev or '—'}</td>
<td class="bar"><i style="width:{pct}%"></i></td>
<td class="num">{age}</td>
<td class="num">{wall}</td>
<td class="num">{cost}</td>
<td class="num seq">{seqs}</td>
<td class="v">{v}</td></tr>"""

    order = {"running": 0, "queued": 1, "failed": 2, "done": 3}
    rows_sorted = sorted(rows, key=lambda r: (order[r["state"]], -r["events"], r["id"]))
    body = "\n".join(cell(r) for r in rows_sorted)
    tiers = " ".join(
        f'<span class="t"><b>{k}</b>{html.escape(v)} '
        f'{sum(1 for r in rows if r["tier"] == k and r["state"] == "done")}/'
        f'{sum(1 for r in rows if r["tier"] == k)}</span>'
        for k, v in TIERS.items() if any(r["tier"] == k for r in rows))

    open(a.html, "w").write(f"""<title>Run4 Ledidi Board</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;600&family=IBM+Plex+Mono:wght@400;600&display=swap">
<style>
:root{{--bg:#f7f8fa;--panel:#fff;--ink:#16191f;--dim:#5c6472;--line:#e2e6ec;
--ok:#1f7a4d;--okbg:#e6f4ec;--work:#1f5f9e;--workbg:#e7f0f9;
--bad:#a32a2a;--badbg:#fbeaea;--idle:#6b7280;--idlebg:#eef0f3;--accent:#1f5f9e;}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{
--bg:#0f1216;--panel:#161a20;--ink:#e6e9ee;--dim:#98a1b0;--line:#262c35;
--ok:#5cc98d;--okbg:#14301f;--work:#6aa9e8;--workbg:#132234;
--bad:#e88b8b;--badbg:#301616;--idle:#8b93a1;--idlebg:#1c2129;--accent:#6aa9e8;}}}}
:root[data-theme=dark]{{--bg:#0f1216;--panel:#161a20;--ink:#e6e9ee;--dim:#98a1b0;--line:#262c35;
--ok:#5cc98d;--okbg:#14301f;--work:#6aa9e8;--workbg:#132234;
--bad:#e88b8b;--badbg:#301616;--idle:#8b93a1;--idlebg:#1c2129;--accent:#6aa9e8;}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);
font:15px/1.5 "IBM Plex Sans",system-ui,sans-serif;padding:28px 20px 60px}}
.w{{max-width:1120px;margin:0 auto;display:flex;flex-direction:column;gap:20px}}
h1{{font-size:22px;font-weight:600;margin:0;letter-spacing:-.01em}}
.sub{{color:var(--dim);font-size:13px;margin:0}}
.k{{display:flex;gap:10px;flex-wrap:wrap}}
.kc{{background:var(--panel);border:1px solid var(--line);border-radius:8px;
padding:12px 16px;flex:1;min-width:120px}}
.kc b{{display:block;font:600 26px/1.1 "IBM Plex Mono",monospace;
font-variant-numeric:tabular-nums}}
.kc span{{font-size:12px;color:var(--dim);text-transform:uppercase;letter-spacing:.06em}}
.tiers{{display:flex;gap:8px;flex-wrap:wrap;font-size:12px;color:var(--dim)}}
.t{{background:var(--panel);border:1px solid var(--line);border-radius:5px;padding:4px 8px}}
.t b{{color:var(--accent);font-family:"IBM Plex Mono",monospace;margin-right:5px}}
.tw{{overflow-x:auto;background:var(--panel);border:1px solid var(--line);border-radius:8px}}
table{{border-collapse:collapse;width:100%;font-size:13px}}
th{{text-align:left;font-size:11px;text-transform:uppercase;letter-spacing:.06em;
color:var(--dim);font-weight:600;padding:10px 12px;border-bottom:1px solid var(--line);
white-space:nowrap}}
td{{padding:9px 12px;border-bottom:1px solid var(--line)}}
tr:last-child td{{border-bottom:0}}
.id{{font:600 13px "IBM Plex Mono",monospace;color:var(--accent)}}
.num{{font-family:"IBM Plex Mono",monospace;font-variant-numeric:tabular-nums;
text-align:right;white-space:nowrap}}
.seq{{font-weight:600}}
.pill{{font-size:11px;padding:2px 8px;border-radius:20px;white-space:nowrap;font-weight:600}}
.pill.ok{{background:var(--okbg);color:var(--ok)}}
.pill.work{{background:var(--workbg);color:var(--work)}}
.pill.bad{{background:var(--badbg);color:var(--bad)}}
.pill.idle{{background:var(--idlebg);color:var(--idle)}}
.bar{{width:110px}}
.bar i{{display:block;height:5px;border-radius:3px;background:var(--accent);opacity:.75}}
.v{{color:var(--dim);font-size:12px;max-width:330px}}
.note{{background:var(--panel);border:1px solid var(--line);border-left:3px solid var(--accent);
border-radius:6px;padding:14px 16px;font-size:13px;color:var(--dim)}}
.note b{{color:var(--ink)}}
code{{font-family:"IBM Plex Mono",monospace;font-size:12px}}
</style>
<div class="w">
<div>
<h1>CRE-DesignBench Run4 &mdash; Ledidi</h1>
<p class="sub">Generated {d['generated']} &middot; {d['n_live']} live SLURM jobs &middot; <code>{html.escape(d['out'])}</code></p>
</div>
<div class="k">
<div class="kc"><b>{n['done']}</b><span>Complete</span></div>
<div class="kc"><b>{n['running']}</b><span>In flight</span></div>
<div class="kc"><b>{n['queued']}</b><span>Queued</span></div>
<div class="kc"><b>{n['failed']}</b><span>Failed</span></div>
<div class="kc"><b>${d['cost']:.2f}</b><span>Cost</span></div>
<div class="kc"><b>{sum(r['seqs'] for r in rows)}</b><span>Sequences</span></div>
</div>
<div class="tiers">{tiers}</div>
<div class="note"><b>Progress comes from each cell's own artifacts, not its SLURM log.</b>
The harness buffered its <code>[run]</code> line, so a working cell's log stalls at the bash
banner &mdash; that signature was misread as 20 stuck cells. Event counts below are
<code>tool_start</code> records in <code>session_*/tool_calls.jsonl</code>; Age is how long ago
that file was last written. The auto-kill has been removed: six healthy cells were cancelled
against one real hang, so a wall timeout is now the only thing that stops a cell.</div>
<div class="tw"><table>
<thead><tr><th>Task</th><th>State</th><th>Events</th><th>Activity</th><th>Age</th>
<th>Wall</th><th>Cost</th><th>Seqs</th><th>Latest verdict / output</th></tr></thead>
<tbody>
{body}
</tbody></table></div>
</div>""")
    print(f"  wrote {a.html}")

main()
