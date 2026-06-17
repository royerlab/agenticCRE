#!/usr/bin/env python
"""Render mammalian pre-ISM dry-run session traces as standalone HTML files.

Reads each `logs/mammalian_pre_ism_dry_runs/session_*/` directory:
  - metadata.json     → header (goal, timestamps, model, status)
  - observation_log.jsonl → per-step reasoning + tool args + result
  - tool_calls.jsonl  → start/end timing events

Emits:
  - logs/mammalian_pre_ism_dry_runs/html/<session>.html  (one per session)
  - logs/mammalian_pre_ism_dry_runs/html/index.html      (summary + links)

Run:
    python scripts/e2e-tests/render_mammalian_traces_html.py
"""

import html
import json
import re
from pathlib import Path
from typing import Optional

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SESSIONS_ROOT = _REPO_ROOT / "logs" / "mammalian_pre_ism_dry_runs"
OUT_DIR = SESSIONS_ROOT / "html"

CSS = """
:root { --bg:#fafafa; --panel:#fff; --border:#d9d9d9; --soft:#f4f4f4;
        --accent:#2563eb; --muted:#666; --tool-low:#15803d; --tool-med:#b45309;
        --tool-high:#b91c1c; --code-bg:#f6f8fa; --ok:#15803d; --fail:#b91c1c; }
* { box-sizing:border-box; }
body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
       Helvetica, Arial, sans-serif; line-height:1.5; color:#111;
       background:var(--bg); margin:0; padding:2rem 1.5rem 4rem; }
.wrap { max-width:980px; margin:0 auto; }
h1 { font-size:1.6rem; margin:0 0 0.3rem; }
h2 { font-size:1.15rem; border-bottom:1px solid var(--border);
     padding-bottom:0.3rem; margin:2rem 0 1rem; }
h3 { font-size:1rem; margin:0 0 0.5rem; }
.meta { color:var(--muted); font-size:0.88rem; }
.meta strong { color:#111; }
.meta-grid { display:grid; grid-template-columns: max-content 1fr;
             gap:0.2rem 1rem; margin:0.5rem 0 0; }
.goal-box { background:var(--panel); border:1px solid var(--border);
            padding:0.8rem 1rem; border-radius:6px;
            white-space:pre-wrap; font-family: ui-monospace, "SF Mono",
            Menlo, Consolas, monospace; font-size:0.85rem;
            max-height:240px; overflow:auto; }
.step { background:var(--panel); border:1px solid var(--border);
        border-radius:8px; padding:1rem 1.2rem; margin:0.8rem 0; }
.step-head { display:flex; align-items:baseline; gap:0.75rem;
             flex-wrap:wrap; margin-bottom:0.6rem; }
.step-num { font-weight:600; color:#111; }
.tool-name { font-family: ui-monospace, "SF Mono", Menlo, Consolas, monospace;
             font-size:0.95rem; color:var(--accent); background:var(--soft);
             padding:2px 6px; border-radius:4px; }
.badge { font-size:0.75rem; padding:2px 7px; border-radius:999px;
         font-weight:500; letter-spacing:0.02em; text-transform:uppercase; }
.badge-low  { background:#dcfce7; color:var(--tool-low); }
.badge-med  { background:#fef3c7; color:var(--tool-med); }
.badge-high { background:#fee2e2; color:var(--tool-high); }
.badge-ok   { background:#dcfce7; color:var(--ok); }
.badge-fail { background:#fee2e2; color:var(--fail); }
.timing { color:var(--muted); font-size:0.85rem; }
.section-label { color:var(--muted); font-size:0.78rem; text-transform:uppercase;
                 letter-spacing:0.04em; margin:0.7rem 0 0.25rem; }
pre.code, pre.args, pre.result {
    background:var(--code-bg); border:1px solid #e5e7eb; border-radius:4px;
    padding:0.55rem 0.8rem; font-family: ui-monospace, "SF Mono", Menlo,
    Consolas, monospace; font-size:0.82rem; white-space:pre-wrap;
    word-wrap:break-word; overflow-x:auto; margin:0;
}
.reasoning {
    background:#fffbea; border-left:3px solid #f59e0b; padding:0.7rem 0.9rem;
    border-radius:0 4px 4px 0; white-space:pre-wrap; font-size:0.88rem;
    margin:0;
}
details > summary { cursor:pointer; color:var(--accent); font-size:0.85rem;
                    margin-bottom:0.3rem; user-select:none; }
details[open] > summary { margin-bottom:0.5rem; }
table.summary { width:100%; border-collapse:collapse; font-size:0.9rem; }
table.summary th, table.summary td {
    text-align:left; padding:0.45rem 0.6rem; border-bottom:1px solid var(--border);
}
table.summary th { background:var(--soft); font-weight:600; }
table.summary tr:hover td { background:var(--soft); }
a.sess-link { text-decoration:none; color:var(--accent); font-weight:500; }
a.sess-link:hover { text-decoration:underline; }
.footer { color:var(--muted); font-size:0.82rem; margin-top:2.5rem; text-align:center; }
"""


def _risk_badge(risk: str) -> str:
    r = (risk or "").lower()
    klass = "badge-low" if r == "low" else "badge-med" if r == "medium" \
        else "badge-high" if r == "high" else "badge-med"
    return f'<span class="badge {klass}">{html.escape(risk or "?")}</span>'


def _ok_badge(success) -> str:
    if success is True:
        return '<span class="badge badge-ok">OK</span>'
    if success is False:
        return '<span class="badge badge-fail">FAIL</span>'
    return '<span class="badge badge-med">?</span>'


def _pretty_args(args_summary: str) -> str:
    if not args_summary:
        return ""
    try:
        d = json.loads(args_summary)
        return json.dumps(d, indent=2, sort_keys=True)
    except Exception:
        return args_summary


def _pretty_result(result_summary: str) -> str:
    """Best-effort prettify; result_summary is often truncated to ~1000 chars."""
    if not result_summary:
        return ""
    s = result_summary.strip()
    try:
        d = json.loads(s)
        return json.dumps(d, indent=2, sort_keys=True)
    except Exception:
        return s


def _short_goal(goal: str, n: int = 110) -> str:
    flat = re.sub(r"\s+", " ", goal).strip()
    return flat if len(flat) <= n else flat[: n - 1] + "…"


def render_session_html(session_dir: Path) -> dict:
    meta = json.loads((session_dir / "metadata.json").read_text())
    obs_path = session_dir / "observation_log.jsonl"
    records = []
    if obs_path.exists():
        for line in obs_path.read_text().splitlines():
            if line.strip():
                records.append(json.loads(line))

    goal = meta.get("goal", "")
    goal_first = _short_goal(goal, 70)
    pid_match = re.search(r"Design a (\S+ [^ ]+(?:\+? [^ ]+)?)", goal)
    title = goal_first.split(" — ")[0]

    head_meta = [
        ("Session ID", meta.get("session_id", session_dir.name)),
        ("Started", meta.get("start_time", "")),
        ("Ended", meta.get("end_time", "")),
        ("Model", meta.get("model", "")),
        ("Status", meta.get("status", "")),
        ("Tool calls", str(len(records))),
    ]

    step_html_parts = []
    for rec in records:
        step = rec.get("step", "?")
        tool = rec.get("tool", "?")
        risk = rec.get("risk_tier", "")
        success = rec.get("success")
        duration = rec.get("duration_s")
        ts = rec.get("timestamp", "")
        args_pretty = _pretty_args(rec.get("args_summary", ""))
        reasoning = rec.get("reasoning", "")
        result_pretty = _pretty_result(rec.get("result_summary", ""))

        timing_str = f"{duration:.3f}s" if isinstance(duration, (int, float)) else "?"
        head = (
            f'<div class="step-head">'
            f'<span class="step-num">Step {step}</span>'
            f'<span class="tool-name">{html.escape(tool)}</span>'
            f'{_risk_badge(risk)}{_ok_badge(success)}'
            f'<span class="timing">{html.escape(ts)} &middot; {timing_str}</span>'
            f'</div>'
        )

        args_block = (
            f'<div class="section-label">Args</div>'
            f'<pre class="args">{html.escape(args_pretty)}</pre>'
            if args_pretty else ""
        )
        reasoning_block = (
            f'<div class="section-label">Reasoning</div>'
            f'<div class="reasoning">{html.escape(reasoning)}</div>'
            if reasoning else ""
        )
        result_block = ""
        if result_pretty:
            truncated_warn = ""
            if len(result_pretty) >= 950:
                truncated_warn = (
                    '<div class="section-label" style="color:#b45309">'
                    'Result (TRUNCATED at ~1000 chars in observation_log.jsonl)</div>'
                )
            else:
                truncated_warn = '<div class="section-label">Result</div>'
            result_block = (
                f'{truncated_warn}'
                f'<details><summary>Show result JSON</summary>'
                f'<pre class="result">{html.escape(result_pretty)}</pre>'
                f'</details>'
            )

        step_html_parts.append(
            f'<article class="step">{head}{args_block}'
            f'{reasoning_block}{result_block}</article>'
        )

    meta_rows = "".join(
        f"<div><strong>{html.escape(k)}:</strong></div>"
        f"<div>{html.escape(str(v))}</div>"
        for k, v in head_meta
    )

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Trace — {html.escape(session_dir.name)}</title>
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
  <p><a class="sess-link" href="index.html">&larr; back to index</a></p>
  <h1>{html.escape(title)}</h1>
  <div class="meta meta-grid">{meta_rows}</div>

  <h2>Goal</h2>
  <pre class="goal-box">{html.escape(goal)}</pre>

  <h2>Reasoning trace ({len(records)} step{"" if len(records)==1 else "s"})</h2>
  {''.join(step_html_parts) if step_html_parts else '<p>No steps recorded.</p>'}

  <div class="footer">Generated by render_mammalian_traces_html.py · source:
    <code>{html.escape(str(session_dir))}</code>
  </div>
</div>
</body>
</html>
"""
    return {
        "session_dir": session_dir,
        "title": title,
        "head_meta": dict(head_meta),
        "step_count": len(records),
        "html": page,
    }


def render_index(rendered: list, dry_run_summary_path: Optional[Path]) -> str:
    rows = []
    for r in rendered:
        sd = r["session_dir"]
        h = r["head_meta"]
        link = f"{sd.name}.html"
        rows.append(
            f"<tr>"
            f"<td><a class='sess-link' href='{html.escape(link)}'>"
            f"{html.escape(sd.name)}</a></td>"
            f"<td>{html.escape(r['title'])}</td>"
            f"<td>{html.escape(h.get('Status',''))}</td>"
            f"<td>{r['step_count']}</td>"
            f"<td>{html.escape(h.get('Model',''))}</td>"
            f"<td>{html.escape(h.get('Started',''))}</td>"
            f"</tr>"
        )

    summary_block = ""
    if dry_run_summary_path and dry_run_summary_path.exists():
        try:
            data = json.loads(dry_run_summary_path.read_text())
            srows = "".join(
                f"<tr>"
                f"<td>{html.escape(d['id'])}</td>"
                f"<td>{html.escape(d.get('status',''))}</td>"
                f"<td>{html.escape(', '.join(d.get('tool_calls') or []))}</td>"
                f"<td>{d.get('num_turns','?')}</td>"
                f"<td>${(d.get('cost_usd') or 0):.4f}</td>"
                f"</tr>"
                for d in data
            )
            summary_block = (
                f"<h2>Run summary</h2>"
                f"<table class='summary'><thead><tr>"
                f"<th>Prompt ID</th><th>Status</th><th>Tools</th>"
                f"<th>Turns</th><th>Cost</th></tr></thead>"
                f"<tbody>{srows}</tbody></table>"
            )
        except Exception:
            pass

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><title>Mammalian Pre-ISM Dry Runs</title>
<style>{CSS}</style></head><body><div class="wrap">
<h1>Mammalian Pre-ISM Dry-Run Traces</h1>
<p class="meta">Generated reasoning-trace HTML for the 4 mammalian pre-ISM dry-run sessions.</p>

<h2>Sessions</h2>
<table class="summary"><thead><tr>
<th>Session</th><th>Title</th><th>Status</th><th>Steps</th><th>Model</th><th>Started</th>
</tr></thead><tbody>{''.join(rows)}</tbody></table>

{summary_block}

<div class="footer">Generated by render_mammalian_traces_html.py</div>
</div></body></html>
"""


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sessions = sorted(SESSIONS_ROOT.glob("session_2026052[67]_*"))
    if not sessions:
        print("No sessions found under", SESSIONS_ROOT)
        return 1
    rendered = []
    for sd in sessions:
        r = render_session_html(sd)
        out = OUT_DIR / f"{sd.name}.html"
        out.write_text(r["html"])
        print(f"wrote {out}")
        rendered.append(r)

    summaries = sorted(SESSIONS_ROOT.glob("dry_run_summary_*.json"),
                       key=lambda p: p.stat().st_mtime, reverse=True)
    summary_path = summaries[0] if summaries else None
    index = render_index(rendered, summary_path)
    (OUT_DIR / "index.html").write_text(index)
    print(f"wrote {OUT_DIR / 'index.html'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
