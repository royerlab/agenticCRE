#!/usr/bin/env python
"""Capture the Phase-2 mission-control dashboard for UI inspection + replay.

Renders the REAL production dashboard (agenticcre.cli.dashboard.render_dashboard)
built from a REAL StreamingUI snapshot. A Rich `Live` TUI does not animate to a
headless SLURM stdout, so we render into recording consoles and export artifacts:

  * static frames : text + SVG at a matrix of terminal widths (overlap/scaling)
  * replay        : (--record) a sequence of ANSI frames captured across the run,
                    written as an asciinema v2 `.cast` (post-process with
                    `agg replay.cast replay.gif`) + per-frame text.

Modes: synthetic | live | both  (+ --record to capture the live progression).
"""
import argparse
import asyncio
import io
import json
import os
import sys
import time
import traceback

ISM_TOOLS = {
    "decima_optimize", "decima_optimize_seeds", "optimize_sequence",
    "multi_init_optimize", "grelu_optimize", "mammalian_optimize",
}
REPLAY_W = 140
REPLAY_H = 42


def _rec_console(width, height=45):
    from rich.console import Console
    from agenticcre.cli.theme import THEME
    return Console(record=True, force_terminal=True, width=width, height=height, theme=THEME)


def _ansi_frame(snapshot, width, height):
    """Render the dashboard to an ANSI string (for the asciinema cast)."""
    from rich.console import Console
    from agenticcre.cli.theme import THEME
    from agenticcre.cli import dashboard as D
    buf = io.StringIO()
    c = Console(file=buf, force_terminal=True, width=width, height=height, theme=THEME)
    c.print(D.render_dashboard(snapshot, width=width))
    return buf.getvalue()


def dump(snapshot, outdir, widths, tag):
    from agenticcre.cli import dashboard as D
    os.makedirs(outdir, exist_ok=True)
    for w in widths:
        c = _rec_console(w)
        c.print(D.render_dashboard(snapshot, width=w))
        with open(os.path.join(outdir, f"{tag}_w{w}.txt"), "w") as f:
            f.write(c.export_text())
        try:
            with open(os.path.join(outdir, f"{tag}_w{w}.svg"), "w") as f:
                f.write(c.export_svg(title=f"AgenticCRE dashboard — {tag} @ {w} cols"))
        except Exception as e:  # noqa: BLE001
            print(f"[warn] svg export failed {tag}_w{w}: {e}", flush=True)
    print(f"[ok] dumped {tag} at widths {widths}", flush=True)


def write_cast(frames, path, width=REPLAY_W, height=REPLAY_H, per_frame=0.9, tail_hold=3.0):
    """Write an asciinema v2 cast from a list of ANSI frame strings."""
    clear = "[2J[3J[H"
    with open(path, "w") as f:
        header = {"version": 2, "width": width, "height": height,
                  "timestamp": int(time.time()),
                  "env": {"TERM": "xterm-256color", "SHELL": "/bin/bash"}}
        f.write(json.dumps(header) + "\n")
        t = 0.0
        for ansi in frames:
            f.write(json.dumps([round(t, 3), "o", clear + ansi]) + "\n")
            t += per_frame
        # hold the final frame
        f.write(json.dumps([round(t + tail_hold, 3), "o", " "]) + "\n")
    print(f"[ok] wrote cast {path} ({len(frames)} frames) — post-process: agg {os.path.basename(path)} replay.gif", flush=True)


def synthetic_snapshot():
    from agenticcre.cli.dashboard import RunState
    return RunState(
        status="gathering evidence · decima_optimize",
        reasoning=(
            "Target: the midbrain-hindbrain boundary (MHB) at 16 hpf. First I confirmed "
            "the MHB cell type exists in the Decima zebrafish atlas and pulled its marker "
            "panel - pax2a, en2a, fgf8a, wnt1 - to anchor specificity. I built a background "
            "panel over the other 303 cell types. Now I optimize a 200 bp element to maximize "
            "MHB activity while suppressing background; decima_optimize is GPU-heavy so it "
            "routes through SLURM."
        ),
        tools=[
            {"name": "decima_list_celltypes", "risk": "low", "state": "done", "detail": "304 cell types @ 16hpf", "duration": "0.4s"},
            {"name": "atlas_search", "risk": "low", "state": "done", "detail": "midbrain_hindbrain_boundary", "duration": "0.6s"},
            {"name": "get_known_markers", "risk": "low", "state": "done", "detail": "pax2a · en2a · fgf8a · wnt1", "duration": "0.5s"},
            {"name": "de_analysis", "risk": "med", "state": "done", "detail": "214 DE genes (MHB vs background)", "duration": "1.5s"},
            {"name": "decima_optimize", "risk": "high", "state": "running", "detail": "200 bp · MHB · maximize specificity gap", "duration": "..."},
        ],
        tasks=[
            {"label": "Resolve MHB cell type + marker panel", "state": "done"},
            {"label": "Build background panel (303 cell types)", "state": "done"},
            {"label": "Optimize 200 bp element (ISM)", "state": "running"},
            {"label": "Motif + naturalness QC", "state": "pending"},
            {"label": "Report sequence + methods", "state": "pending"},
        ],
        slurm={"job_id": "25381638", "partition": "gpu:1", "status": "submitted", "elapsed": "0m12s"},
        target=None, background=None, gap_history=[],
        sequence="", mutated_positions=set(), current_pos=None, mutation_log=[],
        turns=6, tokens="28k", cost="$0.19", model="claude-sonnet-4-5", done=False,
    )


def _hit_ism(ui):
    return any(getattr(te, "bare_name", "") in ISM_TOOLS for te in getattr(ui, "_tool_events", []))


async def run_live(goal, outdir, widths, model, max_turns, record=False):
    from agenticcre.agent import AgenticCREAgent
    from agenticcre.cli.stream import StreamingUI
    from claude_agent_sdk import ClaudeSDKClient

    ui = StreamingUI(console=_rec_console(140), layout="dashboard")
    agent = AgenticCREAgent(organism="zebrafish", model=model, verbose=False,
                            max_turns=max_turns, interactive=False)
    options = agent._build_options(goal)
    print(f"[live] starting agent for goal: {goal!r} (record={record})", flush=True)

    frames = []       # ANSI frames for the cast
    last_ansi = None

    def capture():
        nonlocal last_ansi
        if not record:
            return
        try:
            snap = ui._dashboard_snapshot()
            ansi = _ansi_frame(snap, REPLAY_W, REPLAY_H)
            if ansi != last_ansi:
                frames.append(ansi)
                last_ansi = ansi
        except Exception as e:  # noqa: BLE001
            print(f"[warn] frame capture failed: {e}", flush=True)

    def finish(tag):
        snap = ui._dashboard_snapshot()
        dump(snap, outdir, widths, tag)
        if record and frames:
            capture()  # final frame
            write_cast(frames, os.path.join(outdir, "replay.cast"))
            # also save the last frame's plain text per width for inspection
            for i, ansi in enumerate(frames):
                pass  # frames are ANSI; text frames captured via dump() per width already
        return snap

    async with ClaudeSDKClient(options=options) as client:
        await client.query(goal)
        capture()  # initial (empty) frame
        for _turn in range(max_turns + 5):
            async for msg in client.receive_response():
                agent._messages.append(msg)
                agent._process_message(msg)
                ui._process_ui_message(msg)
                ui._check_for_ism_csv(msg)
                capture()
                if _hit_ism(ui):
                    print("[live] ISM tool invoked — capturing pre-ISM frame and stopping.", flush=True)
                    finish("live_preISM")
                    return
            if getattr(ui, "_done", False):
                break
        print("[live] ended without ISM tool — capturing final frame.", flush=True)
        finish("live_final")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--goal", default="Design an MHB-specific synthetic enhancer at 16hpf")
    ap.add_argument("--widths", default="100,120,140,160,200")
    ap.add_argument("--mode", default="both", choices=["both", "synthetic", "live"])
    ap.add_argument("--model", default="claude-sonnet-4-5")
    ap.add_argument("--max-turns", type=int, default=30)
    ap.add_argument("--record", action="store_true", help="capture a frame sequence -> replay.cast")
    args = ap.parse_args()
    widths = [int(w) for w in args.widths.split(",")]

    print(f"agenticcre from: {__import__('agenticcre').__file__}", flush=True)

    if args.mode in ("both", "synthetic"):
        print("=== synthetic canonical snapshot ===", flush=True)
        try:
            dump(synthetic_snapshot(), args.out, widths, "synthetic")
        except Exception:
            traceback.print_exc()

    if args.mode in ("both", "live"):
        print("=== live agent run (stop before ISM) ===", flush=True)
        try:
            asyncio.run(run_live(args.goal, args.out, widths, args.model, args.max_turns, record=args.record))
        except Exception:
            traceback.print_exc()
            print("[live] failed — synthetic/other captures above still available.", flush=True)

    print("DONE", flush=True)


if __name__ == "__main__":
    sys.exit(main())
