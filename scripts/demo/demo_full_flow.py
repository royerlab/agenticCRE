#!/usr/bin/env python3
"""
Full-flow conference demo for AgenticCRE.

Orchestrates a scripted replay of the complete CRE design workflow:
  Phase 1: Environment setup (srun, conda, agent launch)
  Phase 2: Agent reasoning (chain-of-thought with animated reveal)
  Phase 3: ISM optimization visualization (replay from trajectory CSV)
  Phase 4: Results summary

Usage:
    python scripts/demo/demo_full_flow.py --celltype mhb --speed 3
    python scripts/demo/demo_full_flow.py --celltype adaxial --speed 5
"""

import argparse
import csv
import os
import sys
import time
from pathlib import Path

from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.rule import Rule
from rich.text import Text

# Add project root to path so we can import from the package
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agenticcre.cli.display import (
    AgenticCREDisplay,
    ReasoningDisplay,
    TaskStatus,
)
from agenticcre.cli.ism_viewer import ISMViewer


# ---------------------------------------------------------------------------
# Cell-type-specific demo configuration
# ---------------------------------------------------------------------------

CELLTYPE_CONFIG = {
    "mhb": {
        "full_name": "midbrain-hindbrain boundary",
        "short_name": "MHB",
        "timepoint": "16hpf",
        "csv_path": "demo_data/mhb/trajectory.csv",
        "tfs": "pax2a, en2a, wnt1",
        "biology": "brain boundary patterning at the isthmus organizer",
        "n_target_tasks": 3,
        "n_background_tasks": 22,
        "reasoning_steps": [
            {
                "step_number": 1,
                "phase": "GOAL PARSING",
                "tool_name": "decima_list_celltypes",
                "tools_considered": ["decima_list_celltypes", "atlas_query"],
                "decision_factors": [
                    "User specified 'midbrain-hindbrain boundary' — a zebrafish cell type",
                    "Need to resolve exact Decima task name before optimization",
                    "atlas_query useful for discovery, but cell type is already known",
                ],
                "rationale": "Resolve MHB to Decima task IDs; pax2a/en2a/wnt1 TF signature expected",
                "confidence": "HIGH",
            },
            {
                "step_number": 2,
                "phase": "TASK FILTERING",
                "tool_name": "decima_filter_tasks",
                "tools_considered": ["decima_filter_tasks", "decima_predict"],
                "decision_factors": [
                    "Need target vs. background task partition for specificity optimization",
                    "16hpf timepoint narrows to 25 cell types in Decima model",
                    "MHB maps to 3 target tasks, 22 background tasks",
                ],
                "rationale": "Partition 25 tasks: 3 target (MHB) vs 22 background for log_gap objective",
                "confidence": "HIGH",
            },
            {
                "step_number": 3,
                "phase": "SEQUENCE OPTIMIZATION",
                "tool_name": "decima_optimize",
                "tools_considered": [
                    "decima_optimize",
                    "coda_optimize",
                    "decima_predict",
                ],
                "decision_factors": [
                    "Zebrafish model required — coda_optimize is human-only",
                    "log_gap objective: best for lightsheet imaging (low off-target)",
                    "ISM greedy search: 100 rounds, scanning all 200 positions per round",
                    "GPU compute needed — routing to SLURM H200 partition",
                ],
                "rationale": "ISM with log_gap objective on H200 GPU; ~10 min for 100 rounds",
                "confidence": "HIGH",
            },
        ],
    },
    "adaxial": {
        "full_name": "adaxial cells",
        "short_name": "Adaxial",
        "timepoint": "16hpf",
        "csv_path": "demo_data/adaxial/trajectory.csv",
        "tfs": "myoD, tbx6, pax3a",
        "biology": "slow muscle progenitors flanking the notochord",
        "n_target_tasks": 2,
        "n_background_tasks": 23,
        "reasoning_steps": [
            {
                "step_number": 1,
                "phase": "GOAL PARSING",
                "tool_name": "decima_list_celltypes",
                "tools_considered": ["decima_list_celltypes", "atlas_query"],
                "decision_factors": [
                    "User specified 'adaxial cells' — a zebrafish somite cell type",
                    "Need to resolve exact Decima task name before optimization",
                    "atlas_query useful for discovery, but cell type is already known",
                ],
                "rationale": "Resolve adaxial to Decima task IDs; myoD/tbx6/pax3a TF signature expected",
                "confidence": "HIGH",
            },
            {
                "step_number": 2,
                "phase": "TASK FILTERING",
                "tool_name": "decima_filter_tasks",
                "tools_considered": ["decima_filter_tasks", "decima_predict"],
                "decision_factors": [
                    "Need target vs. background task partition for specificity optimization",
                    "16hpf timepoint narrows to 25 cell types in Decima model",
                    "Adaxial maps to 2 target tasks, 23 background tasks",
                ],
                "rationale": "Partition 25 tasks: 2 target (adaxial) vs 23 background for log_gap objective",
                "confidence": "HIGH",
            },
            {
                "step_number": 3,
                "phase": "SEQUENCE OPTIMIZATION",
                "tool_name": "decima_optimize",
                "tools_considered": [
                    "decima_optimize",
                    "coda_optimize",
                    "decima_predict",
                ],
                "decision_factors": [
                    "Zebrafish model required — coda_optimize is human-only",
                    "log_gap objective: best for lightsheet imaging (low off-target)",
                    "ISM greedy search: 100 rounds, scanning all 200 positions per round",
                    "GPU compute needed — routing to SLURM H200 partition",
                ],
                "rationale": "ISM with log_gap objective on H200 GPU; ~10 min for 100 rounds",
                "confidence": "HIGH",
            },
        ],
    },
}


# ---------------------------------------------------------------------------
# Typewriter printing helpers
# ---------------------------------------------------------------------------


def typewriter(console: Console, text: str, style: str = "", delay: float = 0.02):
    """Print text character by character with typewriter effect."""
    for ch in text:
        console.print(ch, end="", style=style, highlight=False)
        time.sleep(delay)
    console.print()  # newline


def typewriter_lines(console: Console, lines: list[str], style: str = "", line_delay: float = 0.3, char_delay: float = 0.015):
    """Print multiple lines with typewriter effect."""
    for line in lines:
        typewriter(console, line, style=style, delay=char_delay)
        time.sleep(line_delay)


# ---------------------------------------------------------------------------
# Phase 1: Environment Setup
# ---------------------------------------------------------------------------


def phase_env_setup(console: Console, config: dict, speed: float):
    """Simulate srun allocation and agent launch."""
    char_delay = 0.015 / speed
    line_delay = 0.4 / speed
    pause = 1.0 / speed

    console.print()
    console.print(Rule("[bold cyan]Phase 1: Environment Setup[/bold cyan]", style="cyan"))
    console.print()

    # Prompt
    console.print("[bold green]$[/bold green] ", end="")
    typewriter(
        console,
        "srun --partition=interactive --cpus-per-task=4 --mem=16G --time=2:00:00 --pty bash",
        style="white",
        delay=char_delay,
    )
    time.sleep(pause)

    # SLURM allocation output
    slurm_output = [
        "srun: job 9847231 queued and waiting for resources",
        "srun: job 9847231 has been allocated resources",
        "srun: Granted job allocation 9847231",
        "srun: Nodes gpu-h200-03 are ready for job",
    ]
    for line in slurm_output:
        console.print(f"[dim]{line}[/dim]")
        time.sleep(line_delay * 0.5)
    time.sleep(pause * 0.5)

    # Conda
    console.print("[bold green]$[/bold green] ", end="")
    typewriter(console, "module load anaconda && module load data.science && conda activate gReLu", style="white", delay=char_delay)
    time.sleep(pause * 0.5)
    console.print("[dim](gReLu)[/dim]", end=" ")

    # Agent launch
    console.print("[bold green]$[/bold green] ", end="")
    goal = f"Design a 200bp synthetic promoter for {config['full_name']} at {config['timepoint']}"
    typewriter(
        console,
        f'agenticcre stream "{goal}"',
        style="bold white",
        delay=char_delay,
    )
    time.sleep(pause)
    console.print()


# ---------------------------------------------------------------------------
# Phase 2: Agent Reasoning
# ---------------------------------------------------------------------------


def phase_reasoning(console: Console, config: dict, speed: float):
    """Show animated chain-of-thought reasoning."""
    console.print(Rule("[bold cyan]Phase 2: Agent Reasoning[/bold cyan]", style="cyan"))
    console.print()

    display = AgenticCREDisplay(console=console)
    goal = f"Design a 200bp synthetic promoter for {config['full_name']} at {config['timepoint']}"
    display.set_goal(goal)

    # Add tasks
    task_names = [
        f"Parse design goal — identify {config['short_name']} cell type",
        "Filter Decima model tasks for target vs background",
        "Run ISM optimization with log_gap objective",
    ]
    for t in task_names:
        display.add_task(t)

    with display.live_context() as live:
        for i, step_cfg in enumerate(config["reasoning_steps"]):
            # Mark current task in progress
            display.update_task(i, TaskStatus.IN_PROGRESS)
            time.sleep(0.3 / speed)

            # Animate reasoning
            step = ReasoningDisplay(
                step_number=step_cfg["step_number"],
                tool_name=step_cfg["tool_name"],
                rationale=step_cfg["rationale"],
                confidence=step_cfg["confidence"],
                tools_considered=step_cfg["tools_considered"],
                decision_factors=step_cfg["decision_factors"],
                phase=step_cfg["phase"],
            )
            display.animate_reasoning(step, speed_multiplier=speed)

            # Mark task complete with result
            if i == 0:
                result = f"Resolved: {config['short_name']} — {config['tfs']} TFs"
            elif i == 1:
                result = f"Found {config['n_target_tasks']} target, {config['n_background_tasks']} background tasks"
            else:
                result = None
            display.update_task(i, TaskStatus.COMPLETED, result=result)
            time.sleep(0.5 / speed)

        # Show SLURM submission
        display.set_slurm_status("9847231", "decima_optimize", "submitted")
        time.sleep(0.8 / speed)
        display.set_slurm_status("9847231", "decima_optimize", "pending")
        time.sleep(1.0 / speed)
        display.set_slurm_status("9847231", "decima_optimize", "running", elapsed_seconds=2.0)
        time.sleep(1.0 / speed)

    console.print()


# ---------------------------------------------------------------------------
# Phase 3: ISM Visualization
# ---------------------------------------------------------------------------


def _render_compact(viewer: ISMViewer, terminal_rows: int = 38) -> Group:
    """Render ISM viewer with compact mutation log to fit terminal height.

    The full render is ~41 lines; we trim the mutation log to 5 entries
    to keep it within the terminal height for clean asciinema capture.
    """
    from rich.console import Group as RichGroup

    components = []

    # Header
    header = Text()
    header.append("ISM Optimization Viewer", style="bold cyan")
    header.append(f"  {viewer.csv_path}", style="dim")
    if viewer.metric != "simple":
        header.append(f"  metric: {viewer.metric}", style="dim italic")
    components.append(Panel(header, border_style="cyan", padding=(0, 1)))

    if not viewer.state.rounds:
        components.append(Panel("[dim]Waiting for optimization data...[/dim]", border_style="dim"))
        return RichGroup(*components)

    latest = viewer.state.rounds[-1]

    # Sequence panel
    seq_panel = Panel(
        viewer.render_sequence(
            latest.sequence,
            highlight_pos=latest.position,
            old_base=latest.old_base,
            new_base=latest.base,
            mutated_positions=viewer.state.mutated_positions,
        ),
        title=f"[bold]Sequence (200bp) — Round {latest.round_num}[/bold]",
        border_style="green",
        padding=(0, 1),
    )
    components.append(seq_panel)

    # Metrics (includes sparkline)
    components.append(viewer.render_metrics())

    # Compact mutation log (5 entries instead of 8 to fit terminal)
    components.append(viewer.render_round_log(max_entries=5))

    # Completion notice
    if viewer._done:
        import math
        final = viewer.state.rounds[-1]
        final_metric = viewer._compute_metric(final.target_mean, final.background_mean)
        components.append(
            Panel(
                Text(
                    f"Optimization complete! Final {viewer._metric_label.lower()}: {final_metric:.4f} "
                    f"(Target: {final.target_mean:.3f}, Background: {final.background_mean:.3f})",
                    style="bold green",
                ),
                border_style="green",
                padding=(0, 1),
            )
        )

    return RichGroup(*components)


def phase_ism(console: Console, config: dict, speed: float):
    """Replay ISM optimization from trajectory CSV.

    Uses ANSI cursor-home + full reprint for clean asciinema/pyte capture.
    Rich Live's cursor tricks produce incomplete buffers in terminal emulators.
    """
    csv_path = os.path.join(PROJECT_ROOT, config["csv_path"])
    if not os.path.exists(csv_path):
        console.print(f"[red]ERROR: Trajectory CSV not found: {csv_path}[/red]")
        return

    viewer = ISMViewer(csv_path, console=console, metric="log_gap")

    # Pre-load all rows so we can replay at controlled speed
    viewer.poll_once()
    total_rounds = len(viewer.state.rounds)

    if total_rounds == 0:
        console.print("[red]ERROR: No rounds parsed from CSV[/red]")
        return

    # Reset state and replay round by round
    all_rounds = list(viewer.state.rounds)
    viewer.state.rounds = []
    viewer.state.mutated_positions = set()
    viewer.state.initial_sequence = all_rounds[0].sequence

    # Replay delay
    base_delay = 0.7  # seconds per round at speed=1
    round_delay = base_delay / speed

    for rnd in all_rounds:
        viewer.state.rounds.append(rnd)
        viewer.state.mutated_positions.add(rnd.position)

        if rnd.convergence_status not in ("continuing", "False", "false"):
            viewer._done = True

        # Cursor to home position, then print compact render.
        # Use \033[H (home) + \033[J (erase below) to redraw full screen.
        console.file.write("\033[H")
        console.file.flush()
        console.print(_render_compact(viewer))
        # Erase any leftover lines below our content
        console.file.write("\033[J")
        console.file.flush()
        time.sleep(round_delay)

    # Final frame
    viewer._done = True
    console.file.write("\033[H")
    console.file.flush()
    console.print(_render_compact(viewer))
    console.file.write("\033[J")
    console.file.flush()
    time.sleep(1.0 / speed)


# ---------------------------------------------------------------------------
# Phase 4: Results Summary
# ---------------------------------------------------------------------------


def phase_results(console: Console, config: dict, speed: float):
    """Print final optimization results."""
    console.print(Rule("[bold cyan]Phase 4: Results Summary[/bold cyan]", style="cyan"))
    console.print()

    # Read the CSV to get final stats
    csv_path = os.path.join(PROJECT_ROOT, config["csv_path"])
    with open(csv_path) as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if not rows:
        console.print("[red]No data[/red]")
        return

    first = rows[0]
    last = rows[-1]

    # Normalize column names
    def get(row, *keys):
        for k in keys:
            if k in row:
                return row[k]
        return "N/A"

    n_rounds = len(rows)
    spec_start = float(get(first, "specificity", "Specificity"))
    spec_end = float(get(last, "specificity", "Specificity"))
    target_end = float(get(last, "target_mean", "Target_Mean"))
    bg_end = float(get(last, "background_mean", "Background_Mean"))
    final_seq = get(last, "sequence", "Current_Element")

    pause = 0.5 / speed

    summary_lines = [
        f"Cell type:       {config['short_name']} ({config['full_name']})",
        f"Timepoint:       {config['timepoint']}",
        f"Objective:       log_gap",
        f"Rounds:          {n_rounds}",
        f"Specificity:     {spec_start:.4f} -> {spec_end:.4f}",
        f"Target mean:     {target_end:.4f}",
        f"Background mean: {bg_end:.4f}",
        f"Gap:             {target_end - bg_end:.4f}",
    ]

    summary_text = "\n".join(summary_lines)
    console.print(Panel(
        summary_text,
        title="[bold green]Optimization Complete[/bold green]",
        border_style="green",
        padding=(1, 2),
    ))
    time.sleep(pause)

    # Final sequence
    seq_display = "\n".join(
        final_seq[i : i + 50] for i in range(0, len(final_seq), 50)
    )
    console.print(Panel(
        seq_display,
        title=f"[bold cyan]Final Optimized Sequence ({len(final_seq)} bp)[/bold cyan]",
        border_style="cyan",
        padding=(1, 2),
    ))
    time.sleep(pause)

    console.print()
    console.print("[bold green]Ready for experimental validation.[/bold green]")
    console.print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(description="AgenticCRE conference demo")
    parser.add_argument(
        "--celltype",
        choices=["mhb", "adaxial"],
        required=True,
        help="Cell type to demo",
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=3.0,
        help="Speed multiplier (1=real-time, 3=3x faster, default=3)",
    )
    parser.add_argument(
        "--skip-env",
        action="store_true",
        help="Skip Phase 1 (env setup)",
    )
    parser.add_argument(
        "--skip-reasoning",
        action="store_true",
        help="Skip Phase 2 (agent reasoning)",
    )
    parser.add_argument(
        "--skip-ism",
        action="store_true",
        help="Skip Phase 3 (ISM visualization)",
    )
    args = parser.parse_args()

    config = CELLTYPE_CONFIG[args.celltype]
    console = Console(width=150)

    # Title
    console.print()
    console.print(
        Panel(
            f"[bold cyan]AgenticCRE Demo: {config['short_name']} Promoter Design[/bold cyan]\n"
            f"[dim]{config['biology']}[/dim]",
            border_style="bold cyan",
            padding=(1, 2),
        )
    )

    if not args.skip_env:
        phase_env_setup(console, config, args.speed)

    if not args.skip_reasoning:
        phase_reasoning(console, config, args.speed)

    if not args.skip_ism:
        phase_ism(console, config, args.speed)

    phase_results(console, config, args.speed)


if __name__ == "__main__":
    main()
