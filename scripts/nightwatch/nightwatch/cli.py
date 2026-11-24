"""nightwatch — one board over every Claude Code agent building agenticCRE."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from . import board as board_mod
from . import pipeline as pipeline_mod
from . import render as render_mod
from . import rules
from .model import ALARM_LANES

LANE_COLOR = {"NEEDS YOU": "\033[38;5;208m", "STALLED": "\033[38;5;178m",
              "WORKING": "\033[38;5;39m",
              "ON COMPUTE": "\033[38;5;141m", "IDLE": "\033[38;5;42m",
              "PARKED": "\033[38;5;245m", "GONE": "\033[38;5;196m"}
DIM, RESET, BOLD = "\033[2m", "\033[0m", "\033[1m"


def _ago(s: float) -> str:
    s = int(max(0, s))
    if s < 60:
        return f"{s}s"
    if s < 3600:
        return f"{s // 60}m"
    if s < 86400:
        return f"{s // 3600}h{(s % 3600) // 60:02d}"
    return f"{s // 86400}d{(s % 86400) // 3600:02d}"


def print_board(data: dict, color: bool = True) -> None:
    def c(code: str, text: str) -> str:
        return f"{code}{text}{RESET}" if color else text

    alarm = data.get("alarm", 0)
    head = f"night watch · {len(data.get('sessions', []))} sessions · {data.get('host','?')}"
    if alarm:
        word = "agent is" if alarm == 1 else "agents are"
        head += c(LANE_COLOR["NEEDS YOU"], f"  ▲ {alarm} {word} waiting on you")
    print(c(BOLD, head))
    print(c(DIM, "─" * min(96, max(40, len(head)))))

    for lane in data.get("lanes", []):
        rows = [s for s in data.get("sessions", []) if s["lane"] == lane]
        if not rows:
            continue
        print(c(LANE_COLOR.get(lane, ""), f"\n{lane}  ({len(rows)})"))
        for s in rows:
            print(f"  {c(BOLD, s['name']):<48} {c(DIM, _ago(s['status_age_s']))}")
            for ask in (s.get("open_asks") or [])[:2]:
                if ask.get("question"):
                    print(f"    {c(LANE_COLOR['NEEDS YOU'], '?')} {ask['question'][:88]}")
            if not s.get("open_asks") and s.get("pane_question"):
                print(f"    {c(LANE_COLOR['NEEDS YOU'], '?')} {s['pane_question'][:88]}")
                print(f"    {c(DIM, '      ')} {c(DIM, 'asked in prose - reply in the pane')}")
            if s.get("lane") == "STALLED":
                who = f" from {s['peer_from']}" if s.get("peer_from") else ""
                print(f"    {c(DIM, 'stall ')} {s.get('peer_queued', 0)} peer message(s)"
                      f"{who} enqueued, never consumed")
            if s.get("task"):
                print(f"    {c(DIM, 'asked ')}{s['task'][:88]}")
            if s.get("activity"):
                print(f"    {c(DIM, 'screen')} {c(DIM, s['activity'][:88])}")
            if s.get("badges"):
                print(f"    {c(DIM, 'state ')} {c(DIM, ' · '.join(s['badges']))}")
            repo = s.get("repo") or {}
            where = [x for x in (repo.get("branch"),
                                 (s.get("cwd") or "").rsplit("/", 1)[-1],
                                 (s.get("tmux") or "").split(":")[0]) if x]
            if where:
                print(f"    {c(DIM, 'where ')} {c(DIM, ' · '.join(where))}")
            print(f"    {c(DIM, s['attach'])}")
    err = data.get("collector_error")
    if err:
        print(c(LANE_COLOR["NEEDS YOU"], f"\ncollector FAILING: {err[:120]}"))
    print(c(DIM, f"\nswept in {data.get('sweep_seconds', 0)}s"))


def cmd_board(args) -> int:
    data = board_mod.sweep(with_pr=args.pr, with_panes=not args.no_panes)
    if args.json:
        print(render_mod.render_json(data))
    elif args.html:
        out = Path(args.html)
        out.write_text(render_mod.render(data, refresh=args.interval, live=False))
        print(f"wrote {out}")
    else:
        print_board(data, color=sys.stdout.isatty() and not args.no_color)
    return 1 if (args.fail_on_alarm and data.get("alarm")) else 0


STAGE_COLOR = {"NEEDS REVIEW": "\033[38;5;208m", "IN FLIGHT": "\033[38;5;39m",
               "CLAIMED": "\033[38;5;141m", "QUEUED": "\033[38;5;245m",
               "LANDED": "\033[38;5;42m", "DROPPED": "\033[38;5;240m"}


def print_pipeline(data: dict, color: bool = True) -> None:
    def c(code, text):
        return f"{code}{text}{RESET}" if color else text

    cov = data.get("coverage") or {}
    print(c(BOLD, f"work items · {data.get('repo')}"))
    print(c(DIM, "-" * 64))
    for st in data.get("stages", []):
        rows = [w for w in data.get("items", []) if w["stage"] == st]
        if not rows:
            continue
        print(c(STAGE_COLOR.get(st, ""), f"\n{st}  ({len(rows)})"))
        for w in rows[:12]:
            head = w["key"]
            if w.get("issue") and w.get("pr"):
                head = f"pr#{w['pr']} -> issue#{w['issue']}"
            print(f"  {c(BOLD, head):<34} {w['title'][:56]}")
            chk = w.get("checks") or ""
            if chk == "FAILING" and w.get("failing_check"):
                chk = f"FAILING: {w['failing_check'][:30]}"
            bits = [b for b in (w.get("agent"), w.get("review"), chk,
                                ",".join(w.get("labels") or [])[:34]) if b]
            if bits:
                print(f"    {c(DIM, ' · '.join(bits))}")
            if w.get("on_hold"):
                print(f"    {c(STAGE_COLOR['NEEDS REVIEW'], 'HUMAN HOLD')}")

    # The emptiness of a column is only meaningful next to these three numbers.
    print(c(DIM, "\n" + "-" * 64))
    print(c(BOLD, "loop coverage"))
    rng = cov.get("sample_pr_range") or []
    win = f" (#{rng[0]}-#{rng[1]}, the newest)" if len(rng) == 2 else ""
    print(f"  of {cov.get('prs_sampled', 0)} PRs sampled{win}:")
    print(f"    declare a closing issue   {cov.get('declare_closing_issue', 0):>4}"
          f"  ({cov.get('declare_closing_issue_pct', 0)}%)"
          f"   {c(DIM, 'luxar: ' + str(cov.get('reference_luxar_declare_pct')) + '%')}")
    print(f"    carry a review            {cov.get('carry_a_review', 0):>4}"
          f"  ({cov.get('carry_a_review_pct', 0)}%)")
    pr_rng = cov.get("prlink_pr_range") or []
    note = (f"   {c(DIM, 'pr-link covers #%d-#%d, %d PRs total'
                    % (pr_rng[0], pr_rng[1], cov.get('prlink_total', 0)))}"
            if len(pr_rng) == 2 else "")
    print(f"    attributed to a session   {cov.get('attributed_to_a_session', 0):>4}"
          f"  ({cov.get('attributed_to_a_session_pct', 0)}%){note}")
    if cov.get("declare_closing_issue_pct", 0) < 20:
        print(c(STAGE_COLOR["NEEDS REVIEW"],
                "\n  The issue->PR link barely exists here, so QUEUED and CLAIMED"))
        print(c(STAGE_COLOR["NEEDS REVIEW"],
                "  read empty because nothing declares one, not because there is no work."))

    teams = data.get("teams") or []
    if teams:
        print(c(BOLD, f"\nagent teams ({len(teams)})"))
        for t in teams[-4:]:
            unread = sum(m.get("unread", 0) for m in t.get("members", []))
            flag = c(STAGE_COLOR["NEEDS REVIEW"], f"  {unread} unread") if unread else ""
            print(f"  {t['team']}  {c(DIM, str(len(t.get('members', []))) + ' members')}{flag}")
            for m in t.get("members", []):
                u = f"  {m['unread']} unread" if m.get("unread") else ""
                print(f"    {m['name']:<22} {c(DIM, m.get('agent_type', ''))}"
                      f" {c(DIM, m.get('backend', ''))}{c(STAGE_COLOR['NEEDS REVIEW'], u)}")


def cmd_pipeline(args) -> int:
    sessions = []
    if not args.no_sessions:
        sessions = board_mod.sweep(with_panes=False).get("sessions", [])
    data = pipeline_mod.collect(args.repo, limit=args.limit, sessions=sessions)
    if args.json:
        print(json.dumps(data, indent=1))
    else:
        print_pipeline(data, color=sys.stdout.isatty() and not args.no_color)
    return 0


def cmd_watch(args) -> int:
    try:
        while True:
            data = board_mod.sweep(with_pr=args.pr, with_panes=not args.no_panes)
            sys.stdout.write("\033[H\033[J")
            print_board(data, color=not args.no_color)
            time.sleep(max(3, args.interval))
    except KeyboardInterrupt:
        return 0


def cmd_serve(args) -> int:
    from . import serve as serve_mod
    serve_mod.serve(port=args.port, interval=args.interval, with_pr=args.pr,
                    preferred_client=args.attach_client,
                    allow_attach=not args.no_attach, token=args.token)
    return 0


def cmd_attach(args) -> int:
    data = board_mod.sweep(with_panes=False)
    row = next((s for s in data["sessions"] if s["name"] == args.name), None)
    if row is None:
        names = ", ".join(s["name"] for s in data["sessions"])
        print(f"no session named {args.name!r}. live: {names}", file=sys.stderr)
        return 2
    cmd = row["attach"]
    if args.print_only:
        print(cmd)
        return 0
    print(f"$ {cmd}", file=sys.stderr)
    return subprocess.call(cmd, shell=True)


HOOK_SNIPPET = {
    "PreToolUse": [{"matcher": "AskUserQuestion",
                    "hooks": [{"type": "command", "command": "__CMD__",
                               "timeout": 5, "async": True}]}],
    "PostToolUse": [{"matcher": "AskUserQuestion",
                     "hooks": [{"type": "command", "command": "__CMD__",
                                "timeout": 5, "async": True}]}],
    # ESC on a dialog fires PostToolUseFailure, NOT PostToolUse. Without this
    # matcher a cancelled question is never cleared from the spine and pins the
    # session in NEEDS YOU forever. Verified against the 2.1.243 binary, whose
    # tool-event set is {PreToolUse, PostToolUse, PostToolUseFailure,
    # PermissionRequest, PermissionDenied}.
    "PostToolUseFailure": [{"matcher": "AskUserQuestion",
                            "hooks": [{"type": "command", "command": "__CMD__",
                                       "timeout": 5, "async": True}]}],
}


def cmd_install(args) -> int:
    """Print (or write) the hook wiring for ~/.claude/settings.json.

    Writing another tool's settings file behind your back is the wrong default,
    so this prints the snippet and only merges it when you pass --write.
    """
    here = Path(__file__).resolve().parent.parent
    cmd = f'{sys.executable} -m nightwatch.hook'
    env = f'cd {here} && ' if not args.installed else ''
    full = f'{env}{cmd}'
    snippet = json.loads(json.dumps(HOOK_SNIPPET).replace("__CMD__", full))

    settings = Path(os.environ.get("CLAUDE_CONFIG_DIR",
                                   Path.home() / ".claude")) / "settings.json"
    if not args.write:
        print(f"# merge into {settings} under \"hooks\":")
        print(json.dumps(snippet, indent=2))
        print("\n# then re-run with --write to have it merged for you")
        return 0

    data = json.loads(settings.read_text()) if settings.exists() else {}
    hooks = data.setdefault("hooks", {})
    added = 0
    for event, entries in snippet.items():
        bucket = hooks.setdefault(event, [])
        for entry in entries:
            if entry in bucket:
                continue
            bucket.append(entry)
            added += 1
    backup = settings.with_suffix(f".json.bak-{int(time.time())}")
    if settings.exists():
        backup.write_text(settings.read_text())
    settings.write_text(json.dumps(data, indent=2))
    print(f"merged {added} hook entries into {settings}")
    if settings.exists():
        print(f"backup: {backup}")
    return 0


def cmd_doctor(args) -> int:
    """Report which signals are actually available, and which have ever fired."""
    from . import collect
    ok = True

    def check(label: str, good: bool, detail: str) -> None:
        nonlocal ok
        ok = ok and good
        print(f"  [{'ok ' if good else 'MISS'}] {label:<26} {detail}")

    print("night watch doctor")
    sessions = collect.read_registry()
    check("session registry", bool(sessions),
          f"{len(sessions)} record(s) in {collect.SESSIONS_DIR}")
    waiting = [s for s in sessions if s.status == "waiting"]
    check("waiting detector", True,
          f"{len(waiting)} session(s) report status=waiting right now")
    alive = sum(1 for s in sessions if s.alive)
    check("pid liveness", alive == len(sessions) or not sessions,
          f"{alive}/{len(sessions)} pids alive (status never expires; this is the check)")
    panes = sum(1 for s in sessions if s.tmux)
    check("tmux panes", panes > 0, f"{panes}/{len(sessions)} sessions carry a pane id")
    import shutil
    check("tmux binary", shutil.which("tmux") is not None, shutil.which("tmux") or "absent")
    spine = collect.SPINE / "asks.jsonl"
    asks = collect.read_open_asks()
    stalled = [s for s in sessions if s.status == "waiting"]
    for s in stalled:
        collect.read_peer_queue(s)
    check("peer-stall guard", True,
          f"{sum(1 for s in stalled if s.peer_queued)}/{len(stalled)} waiting "
          f"session(s) are wedged on a peer message, not on you")
    check("hook spine", spine.exists(),
          f"{spine} — {len(asks)} open ask(s)" if spine.exists()
          else f"{spine} absent; run `nightwatch install` (registry-only until then)")
    jobs = collect.read_slurm()
    check("squeue", True, f"{len(jobs)} job(s) in your queue")
    hist = collect.HISTORY
    check("prompt history", hist.exists(), str(hist))
    for s in sessions:
        collect.read_pane(s)
    check("prose-question scan", any(s.tmux for s in sessions),
          f"{sum(1 for s in sessions if s.pane_question)} session(s) have a "
          f"question on screen with no dialog behind it")
    print("\n  Signals this build deliberately does NOT use:")
    print("    transcript scan for a pending AskUserQuestion — measured 111 calls,")
    print("    0 unmatched, against a dialog on screen. The transcript is written")
    print("    when the question is answered, not when it is asked.")
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="nightwatch", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--pr", action="store_true",
                        help="also query gh for the PR on each branch (slower)")
        sp.add_argument("--no-panes", action="store_true",
                        help="skip tmux capture-pane")
        sp.add_argument("--no-color", action="store_true")
        return sp

    b = common(sub.add_parser("board", help="print the board once"))
    b.add_argument("--json", action="store_true")
    b.add_argument("--html", metavar="PATH", help="write a static HTML page")
    b.add_argument("--interval", type=int, default=10)
    b.add_argument("--fail-on-alarm", action="store_true",
                   help="exit 1 if any agent is waiting on you")
    b.set_defaults(func=cmd_board)

    w = common(sub.add_parser("watch", help="repaint the board in this terminal"))
    w.add_argument("--interval", type=int, default=15)
    w.set_defaults(func=cmd_watch)

    s = sub.add_parser("serve", help="serve the board on 127.0.0.1 for a port-forward")
    s.add_argument("--port", type=int, default=8787)
    s.add_argument("--interval", type=float, default=10.0)
    s.add_argument("--pr", action="store_true")
    s.add_argument("--attach-client", default="",
                   help="tmux client tty to redirect on 'jump in' (default: least active)")
    s.add_argument("--no-attach", action="store_true",
                   help="serve read-only; the button copies the command instead")
    s.add_argument("--token", default=None,
                   help="path token (default: a fresh random one each start). "
                        "Pass '' to disable -- unsafe on a shared login node.")
    s.set_defaults(func=cmd_serve)

    a = sub.add_parser("attach", help="jump into one agent's tmux pane")
    a.add_argument("name")
    a.add_argument("--print-only", action="store_true")
    a.set_defaults(func=cmd_attach)

    i = sub.add_parser("install", help="wire the AskUserQuestion hook")
    i.add_argument("--write", action="store_true", help="merge into settings.json")
    i.add_argument("--installed", action="store_true",
                   help="the package is importable without a cd")
    i.set_defaults(func=cmd_install)

    pl = sub.add_parser("pipeline",
                        help="the issue -> PR -> review board, joined to sessions")
    pl.add_argument("--repo", default="royerlab/agenticCRE")
    pl.add_argument("--limit", type=int, default=60)
    pl.add_argument("--json", action="store_true")
    pl.add_argument("--no-sessions", action="store_true",
                    help="skip the registry sweep (no agent column)")
    pl.add_argument("--no-color", action="store_true")
    pl.set_defaults(func=cmd_pipeline)

    d = sub.add_parser("doctor", help="report which signals are live")
    d.set_defaults(func=cmd_doctor)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
