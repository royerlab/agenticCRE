#!/usr/bin/env python3
"""Live view of a Claude Code subagent fleet, in the agenticCRE terminal style.

Watches the newest (or a named) workflow run and shows, per agent: its label,
phase, state, tool count, elapsed time and what it is doing right now — plus the
narration it has emitted and the heartbeat lines agents append to status/.

One honest limitation, stated in the UI rather than hidden: the transcripts
record `thinking` blocks whose text is withheld (in the run this was built
against, 29 thinking blocks, 0 with any text). So this cannot show reasoning.
What it shows is the visible narration and the tool calls, which is what the
log actually contains.

Usage:
    python fleet_watch.py                 # newest workflow run
    python fleet_watch.py --run wf_28457c57-cb7
    python fleet_watch.py --once          # print one frame and exit
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

PROJECT = Path.home() / ".claude/projects/-Users-yang-joon-kim-Documents-Github-agenticCRE"
STATUS_DIR = Path("/private/tmp/claude-503/s/281747041293/scratchpad/status")

STATE_STYLE = {"running": "bold yellow", "done": "bold green", "failed": "bold red", "queued": "dim"}


def newest_run(explicit: str | None) -> Path:
    roots = sorted(PROJECT.glob("*/subagents/workflows/wf_*"), key=lambda p: p.stat().st_mtime)
    if explicit:
        for r in roots:
            if r.name == explicit or explicit in r.name:
                return r
        raise SystemExit(f"no workflow run matching {explicit!r}")
    if not roots:
        raise SystemExit("no workflow runs found")
    return roots[-1]


def tail_lines(path: Path, limit: int = 4000) -> list[dict]:
    """Read the last `limit` JSONL records, tolerating a file being appended to."""
    out: list[dict] = []
    try:
        with path.open("rb") as fh:
            data = fh.read()
    except OSError:
        return out
    for raw in data.splitlines()[-limit:]:
        if not raw.strip():
            continue
        try:
            out.append(json.loads(raw))
        except ValueError:
            continue
    return out


def describe_tool(block: dict) -> str:
    """One line naming what a tool call is doing, preferring a human description."""
    name = block.get("name", "?")
    args = block.get("input") or {}
    if not isinstance(args, dict):
        return name
    for key in ("description", "prompt", "command", "pattern", "file_path", "path", "query"):
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            flat = " ".join(val.split())
            return f"{name}  {flat[:110]}"
    return name


def read_agent(jsonl: Path) -> dict:
    meta_path = jsonl.with_suffix("").with_suffix(".meta.json")
    if not meta_path.exists():
        meta_path = Path(str(jsonl)[:-6] + ".meta.json")
    meta = {}
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text())
        except ValueError:
            meta = {}

    rows = tail_lines(jsonl)
    tools = 0
    last_action = ""
    narration: list[str] = []
    first_ts = last_ts = None
    for row in rows:
        ts = row.get("timestamp")
        if ts:
            first_ts = first_ts or ts
            last_ts = ts
        if row.get("type") != "assistant":
            continue
        for block in (row.get("message") or {}).get("content") or []:
            kind = block.get("type")
            if kind == "tool_use":
                tools += 1
                last_action = describe_tool(block)
            elif kind == "text":
                text = " ".join((block.get("text") or "").split())
                if text:
                    narration.append(text)
    return {
        "id": jsonl.stem.replace("agent-", ""),
        "label": meta.get("description") or jsonl.stem[-8:],
        "phase": meta.get("workflowPhase") or "",
        "model": (meta.get("model") or "").replace("claude-", ""),
        "tools": tools,
        "last_action": last_action,
        "narration": narration,
        "first_ts": first_ts,
        "last_ts": last_ts,
        "mtime": jsonl.stat().st_mtime,
    }


def iso_to_epoch(stamp: str | None) -> float | None:
    if not stamp:
        return None
    try:
        import datetime as dt

        return dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def clock(seconds: float | None) -> str:
    if seconds is None:
        return "-"
    seconds = int(seconds)
    return f"{seconds // 60:d}m{seconds % 60:02d}s"


def build_frame(run: Path, now: float) -> Group:
    journal = {r.get("type"): r for r in tail_lines(run / "journal.jsonl")}
    events = tail_lines(run / "journal.jsonl")
    results = {}
    for ev in events:
        if ev.get("type") == "result":
            val = ev.get("value")
            key = None
            if isinstance(val, dict):
                key = val.get("pr") or val.get("issue")
            results[key if key is not None else len(results)] = val

    agents = [read_agent(p) for p in sorted(run.glob("agent-*.jsonl"))]
    agents.sort(key=lambda a: (a["phase"], a["label"]))

    done = sum(1 for ev in events if ev.get("type") == "result")
    started = sum(1 for ev in events if ev.get("type") == "started")

    table = Table(expand=True, header_style="bold", box=None, pad_edge=False)
    table.add_column("agent", style="bold cyan", no_wrap=True)
    table.add_column("phase", style="magenta", no_wrap=True)
    table.add_column("state", no_wrap=True)
    table.add_column("tools", justify="right", no_wrap=True)
    table.add_column("elapsed", justify="right", no_wrap=True)
    table.add_column("doing now", overflow="ellipsis", no_wrap=True)

    for a in agents:
        idle = now - a["mtime"]
        state = "running" if idle < 90 else "done"
        start = iso_to_epoch(a["first_ts"])
        end = iso_to_epoch(a["last_ts"])
        elapsed = (end - start) if (start and end) else None
        table.add_row(
            a["label"],
            a["phase"],
            Text(state, style=STATE_STYLE.get(state, "")),
            str(a["tools"]),
            clock(elapsed),
            Text(a["last_action"] or "-", style="dim" if state != "running" else ""),
        )

    recent: list[Text] = []
    for a in sorted(agents, key=lambda x: -x["mtime"])[:6]:
        if a["narration"]:
            recent.append(Text.assemble((f"{a['label']}  ", "bold cyan"), (a["narration"][-1][:150], "")))
    narration_panel = Panel(
        Group(*recent) if recent else Text("no narration emitted yet", style="dim"),
        title="narration  ·  visible text only — thinking text is not recorded in these logs",
        title_align="left",
        border_style="dim",
    )

    beats: list[Text] = []
    if STATUS_DIR.is_dir():
        for f in sorted(STATUS_DIR.glob("*.md")):
            try:
                lines = [ln for ln in f.read_text().splitlines() if ln.strip()]
            except OSError:
                continue
            if lines:
                beats.append(Text.assemble((f"{f.stem}  ", "bold green"), (lines[-1][:140], "")))
    heartbeat_panel = Panel(
        Group(*beats) if beats else Text("no status/*.md heartbeats yet", style="dim"),
        title="heartbeats",
        title_align="left",
        border_style="dim",
    )

    header = Text.assemble(
        ("agenticCRE fleet  ", "bold"),
        (run.name, "cyan"),
        ("   agents ", "dim"),
        (f"{done}/{started}", "bold"),
        (" done", "dim"),
    )
    return Group(Panel(header, border_style="cyan"), table, narration_panel, heartbeat_panel)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", help="workflow run id, e.g. wf_28457c57-cb7; default: newest")
    ap.add_argument("--once", action="store_true", help="print one frame and exit")
    ap.add_argument("--interval", type=float, default=2.0)
    args = ap.parse_args()

    run = newest_run(args.run)
    console = Console()

    if args.once:
        console.print(build_frame(run, time.time()))
        return

    with Live(build_frame(run, time.time()), console=console, refresh_per_second=4, screen=False) as live:
        while True:
            time.sleep(args.interval)
            live.update(build_frame(run, time.time()))


if __name__ == "__main__":
    main()
