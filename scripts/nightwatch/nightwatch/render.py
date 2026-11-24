"""Render a board snapshot as one self-contained HTML page.

No script tags from a CDN, no external stylesheet, no remote font. The page
carries its own CSS and a few lines of inline JS for click-to-attach, so it
works over an SSH port-forward with no network beyond the tunnel.
"""

from __future__ import annotations

import html
import json
import time

LANE_STYLE = {
    "NEEDS YOU": ("alarm", "Blocked on you. Nothing moves until you answer."),
    "STALLED": ("stall", "Wedged on a message from another agent, not on you."),
    "WORKING": ("work", "Claude is mid-turn right now."),
    "ON COMPUTE": ("compute", "Idle at the prompt, but a SLURM job it launched is still on the cluster."),
    "IDLE": ("idle", "Finished its turn recently. Yours to pick up."),
    "PARKED": ("parked", "Alive, but nobody has spoken to it in over an hour."),
    "GONE": ("gone", "The process is dead. Resume it or close the window."),
}


def _ago(seconds: float) -> str:
    s = int(max(0, seconds))
    if s < 60:
        return f"{s}s"
    if s < 3600:
        return f"{s // 60}m"
    if s < 86400:
        return f"{s // 3600}h {(s % 3600) // 60}m"
    return f"{s // 86400}d {(s % 86400) // 3600}h"


def _clip(text, n: int) -> str:
    """Truncate, THEN escape. Escaping first and slicing after can cut a
    character entity in half and emit `&amp` or `&#3`."""
    text = str(text or "")
    if len(text) > n:
        text = text[: n - 1].rstrip() + "\u2026"
    return html.escape(text)


def _card(s: dict) -> str:
    e = html.escape
    lane_class = LANE_STYLE.get(s["lane"], ("idle", ""))[0]
    bits = []
    bits.append(f'<article class="card {lane_class}" data-name="{e(s["name"])}">')
    bits.append('<header>')
    bits.append(f'<h3>{e(s["name"])}</h3>')
    bits.append(f'<span class="age" title="status last written {_ago(s["status_age_s"])} ago">'
                f'{_ago(s["status_age_s"])}</span>')
    bits.append('</header>')

    asks = s.get("open_asks") or []
    if asks:
        if len(asks) > 1:
            bits.append(f'<p class="askcount">{len(asks)} open questions'
                        f' \u2014 newest first</p>')
        for ask in asks[:2]:
            q = ask.get("question") or "waiting on an answer"
            who = ask.get("agent_type")
            tag = f'<span class="who">{e(str(who))}</span> ' if who else ""
            bits.append(f'<p class="ask">{tag}\u201c{_clip(q, 400)}\u201d</p>')
            opts = ask.get("options") or []
            if opts:
                bits.append('<ul class="opts">'
                            + "".join(f"<li>{_clip(o, 80)}</li>" for o in opts[:4])
                            + "</ul>")
    elif s.get("pane_question"):
        # No tool call fired: the agent asked in prose and then stopped.
        bits.append(f'<p class="ask">{_clip(s["pane_question"], 220)}</p>')
        bits.append('<p class="askwhy">asked in prose, so there is no dialog to'
                    ' answer \u2014 reply in the pane</p>')
    elif s.get("lane") == "NEEDS YOU":
        # The registry says waiting but nothing told us what about. Say so,
        # rather than raising an alarm with no subject.
        wf = e(str(s.get("waiting_for") or "input"))
        bits.append(f'<p class="askwhy">the harness reports it is waiting for'
                    f' {wf}; no question text was captured</p>')
    if s.get("lane") == "STALLED":
        who = s.get("peer_from")
        frm = f" from {e(str(who))}" if who else ""
        bits.append(f'<p class="askwhy">{s.get("peer_queued", 0)} cross-session'
                    f' message(s){frm} enqueued and never consumed. It is stuck,'
                    f' but it is not asking you anything.</p>')

    if s.get("task"):
        bits.append(f'<p class="task"><span class="lbl">asked</span>{_clip(s["task"], 200)}</p>')
    if s.get("activity"):
        bits.append(f'<p class="act"><span class="lbl">screen</span>{_clip(s["activity"], 200)}</p>')

    if s.get("badges"):
        bits.append('<p class="badges">' +
                    "".join(f'<span class="badge">{e(b)}</span>' for b in s["badges"]) +
                    '</p>')

    for j in s.get("jobs") or []:
        bits.append(
            f'<p class="job"><span class="lbl">slurm</span>{e(j["job_id"])} '
            f'{e(j["state"].lower())} · {e(j["name"])[:40]} · {e(j["time_left"])} left</p>')

    repo = s.get("repo") or {}
    meta = []
    if repo.get("branch"):
        meta.append(e(repo["branch"]))
    if s.get("cwd"):
        meta.append(e(s["cwd"].rsplit("/", 1)[-1]))
    if s.get("tmux"):
        meta.append("tmux " + e(s["tmux"].split(":")[0]))
    meta.append(f'pid {s["pid"]}')
    bits.append('<p class="meta">' + " · ".join(meta) + "</p>")

    if repo.get("pr_url"):
        bits.append(f'<p class="meta"><a href="{e(repo["pr_url"])}" target="_blank" '
                    f'rel="noopener">PR #{repo.get("pr_number")}</a></p>')

    bits.append(f'<button class="attach" data-cmd="{e(s["attach"])}" '
                f'data-session="{e(s["name"])}">jump in</button>')
    bits.append(f'<code class="cmd">{e(s["attach"])}</code>')
    bits.append("</article>")
    return "".join(bits)


CSS = """
:root{--bg:#f7f7f5;--fg:#1a1a18;--dim:#6b6b66;--line:#e0e0dc;--card:#fff;
--alarm:#b03a08;--on-alarm:#fff;--stall:#a16207;--work:#0369a1;--compute:#7c3aed;
--idle:#16803d;--parked:#78716c;--gone:#991b1b;--warn:#92400e;--warnbg:#fef3c7}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#16161a;--fg:#e8e8e4;
--dim:#8a8a84;--line:#2c2c30;--card:#1e1e22;--alarm:#fb923c;--work:#38bdf8;--compute:#a78bfa;
--idle:#4ade80;--parked:#a8a29e;--gone:#f87171;
/* #fff on #fb923c is 2.26:1 and fails AA. Near-black on amber is 8.9:1. */
--on-alarm:#1a1a18;--stall:#fbbf24;--warn:#fcd34d;--warnbg:#3a2e10}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);
font:14px/1.5 ui-sans-serif,-apple-system,"Segoe UI",Roboto,sans-serif}
header.top{display:flex;align-items:baseline;gap:16px;flex-wrap:wrap;
padding:16px 20px;border-bottom:1px solid var(--line)}
header.top h1{margin:0;font-size:17px;letter-spacing:-.01em}
header.top .stamp{color:var(--dim);font-size:12px;margin-left:auto}
.alarmbar{background:var(--alarm);color:var(--on-alarm);padding:9px 20px;font-weight:650}
.stalebar{background:var(--warnbg);color:var(--warn);padding:9px 20px;font-weight:650}
main{display:grid;gap:18px;padding:18px 16px;
/* 320px minima overflow a 360px viewport once padding is counted. */
grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))}
p.empty{padding:24px 4px;color:var(--dim)}
section.lane{min-width:0}
section.lane h2{font-size:11px;letter-spacing:.10em;text-transform:uppercase;
margin:0 0 4px;color:var(--dim)}
section.lane p.hint{margin:0 0 10px;font-size:11.5px;color:var(--dim);min-height:2.4em}
section.lane h2 .n,summary .n{color:var(--fg);font-weight:700;margin-left:6px}
summary{cursor:pointer;font-size:11px;letter-spacing:.10em;text-transform:uppercase;color:var(--dim);margin-bottom:10px}
summary .sumlane{color:var(--dim)}
details[open] summary{margin-bottom:4px}
.card{background:var(--card);border:1px solid var(--line);border-left:3px solid var(--parked);
border-radius:7px;padding:11px 13px;margin-bottom:11px}
.card.alarm{border-left-color:var(--alarm)}
.card.stall{border-left-color:var(--stall)}
.card.work{border-left-color:var(--work)}
.card.compute{border-left-color:var(--compute)}
.card.idle{border-left-color:var(--idle)}
.card.gone{border-left-color:var(--gone);opacity:.65}
.card header{display:flex;align-items:baseline;gap:8px;margin-bottom:7px}
.card h3{margin:0;font-size:14px;font-weight:650;overflow-wrap:anywhere}
.card .age{margin-left:auto;color:var(--dim);font-size:11.5px;white-space:nowrap}
.ask{margin:0 0 8px;padding:8px 10px;background:color-mix(in srgb,var(--alarm) 12%,transparent);
border-radius:5px;font-size:13px}
.opts{margin:0 0 8px;padding-left:18px;font-size:12px;color:var(--dim)}
.askcount{margin:0 0 5px;font-size:11px;font-weight:650;color:var(--alarm)}
.askwhy{margin:0 0 8px;font-size:11.5px;color:var(--dim);font-style:italic}
.who{font-size:10.5px;text-transform:uppercase;letter-spacing:.06em;color:var(--dim);margin-right:5px}
.task,.act,.job,.meta{margin:0 0 5px;font-size:12.5px;overflow-wrap:anywhere}
.act{color:var(--dim)}
.meta{color:var(--dim);font-size:11.5px}
.lbl{display:inline-block;min-width:48px;color:var(--dim);font-size:10.5px;
text-transform:uppercase;letter-spacing:.06em}
.badges{margin:6px 0 5px;display:flex;gap:5px;flex-wrap:wrap}
.badge{font-size:10.5px;padding:1px 7px;border:1px solid var(--line);border-radius:99px;color:var(--dim)}
button.attach{margin-top:7px;font:inherit;font-size:12px;padding:4px 11px;cursor:pointer;
background:transparent;color:var(--fg);border:1px solid var(--line);border-radius:5px}
button.attach:hover{border-color:var(--fg)}
button.attach.ok{border-color:var(--idle);color:var(--idle)}
code.cmd{display:block;margin-top:6px;font-size:11px;color:var(--dim);
overflow-x:auto;white-space:pre;-webkit-user-select:all;user-select:all;
padding:4px 0;max-width:100%}
a{color:var(--work)}
footer{padding:12px 20px;border-top:1px solid var(--line);color:var(--dim);font-size:11.5px}
"""

JS = """
document.addEventListener('click', (e) => {
  const b = e.target.closest('button.attach');
  if (!b) return;
  const done = (msg, ok) => { b.textContent = msg; b.classList.toggle('ok', ok);
    setTimeout(() => { b.textContent = 'jump in'; b.classList.remove('ok'); }, 2400); };

  // Copy FIRST, synchronously inside the click handler. iOS Safari drops the
  // user-gesture grant across an await, so a clipboard write attempted after
  // the fetch resolves is refused and the button has no fallback at all.
  let copied = false;
  try { navigator.clipboard.writeText(b.dataset.cmd); copied = true; } catch (_) {}

  const base = document.body.dataset.base || '';
  fetch(base + '/attach', {method:'POST',
      headers:{'content-type':'application/json'},
      body: JSON.stringify({session: b.dataset.session})})
    .then(r => r.json())
    .then(j => { if (j.ok) return done('switched \\u2713', true); throw new Error(); })
    .catch(() => done(copied ? 'command copied' : 'copy it below', copied));
});
"""


def render(board: dict, refresh: int = 10, live: bool = True,
           base: str = "") -> str:
    e = html.escape
    now = time.time()
    gen = board.get("generated_at") or 0
    stamp = time.strftime("%H:%M:%S", time.localtime(gen)) if gen else "never"
    alarm = board.get("alarm", 0)
    title = f"({alarm}) night watch" if alarm else "night watch"

    lanes_html = []
    for lane in board.get("lanes", []):
        rows = [s for s in board.get("sessions", []) if s["lane"] == lane]
        if not rows:
            continue
        cls, hint = LANE_STYLE.get(lane, ("idle", ""))
        # PARKED is usually the largest lane and never the one you came for.
        # Collapse it so it cannot crowd out the alarm, but keep it one click
        # away rather than hiding it.
        collapsed = lane in ("PARKED", "GONE") and len(rows) > 2
        body = "".join(_card(s) for s in rows)
        if collapsed:
            lanes_html.append(
                f'<section class="lane"><details><summary>'
                f'<span class="sumlane">{e(lane)}</span>'
                f'<span class="n">{len(rows)}</span></summary>'
                f'<p class="hint">{e(hint)}</p>{body}</details></section>')
        else:
            lanes_html.append(
                f'<section class="lane"><h2>{e(lane)}<span class="n">{len(rows)}'
                f'</span></h2><p class="hint">{e(hint)}</p>{body}</section>')

    bars = []
    if alarm:
        word = "agent is" if alarm == 1 else "agents are"
        bars.append(f'<div class="alarmbar">{alarm} {word} waiting on you.</div>')

    # A status board that goes stale silently is worse than no board: a dropped
    # tunnel and a quiet night look identical. Say so on the page itself.
    err = board.get("collector_error")
    last_ok = board.get("collector_last_ok") or gen
    age = now - last_ok if last_ok else None
    if err:
        bars.append(f'<div class="stalebar">collector failing — last good sweep '
                    f'{_ago(age) if age is not None else "never"} ago. '
                    f'{_clip(err, 200)}</div>')
    elif age is not None and age > max(60, refresh * 4):
        bars.append(f'<div class="stalebar">this page is {_ago(age)} stale — '
                    f'the collector has not swept since {e(stamp)}.</div>')

    unattr = board.get("unattributed_jobs") or []
    n_sessions = len(board.get("sessions", []))
    foot = (f'swept in {board.get("sweep_seconds", "?")}s on '
            f'{e(str(board.get("host", "?")))} · {n_sessions} sessions')
    if unattr:
        foot += (f' · {len(unattr)} SLURM job(s) not attributed to a session')

    if n_sessions:
        main = "".join(lanes_html)
    elif err or not gen:
        main = ('<p class="empty">The collector has not produced a board. '
                'This is a failure, not an all-clear.</p>')
    else:
        main = ('<p class="empty">No live Claude Code sessions. '
                f'Checked {e(stamp)}; the collector is healthy.</p>')

    meta_refresh = (f'<meta http-equiv="refresh" content="{refresh}">'
                    if live and refresh else "")
    icon = "%F0%9F%94%B4" if alarm else "%E2%97%8B"
    favicon = ('<link rel="icon" href="data:image/svg+xml,'
               '<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 16 16%22>'
               f'<text y=%2213%22 font-size=%2213%22>{icon}</text></svg>">')
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{meta_refresh}<title>{e(title)}</title>{favicon}<style>{CSS}</style></head>
<body data-base="{e(base)}">
<header class="top"><h1>agenticCRE night watch</h1>
<span class="stamp">{e(stamp)} · refresh {refresh}s</span></header>
{"".join(bars)}
<main>{main}</main>
<footer>{foot}</footer>
<script>{JS}</script>
</body></html>"""


def render_json(board: dict) -> str:
    return json.dumps(board, indent=1, default=str)
