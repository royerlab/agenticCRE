"""Responsive terminal frames for recorded playback. No agent or model calls."""

from __future__ import annotations

import time
from typing import Sequence

from rich.console import Console, Group
from rich.live import Live
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

from . import dashboard
from .ism_viewer import ISMRound
from .theme import THEME


def _scores(rounds: Sequence[ISMRound], width: int) -> Text:
    """Show recorded values verbatim. Scale both bars together if either exceeds 1."""
    row = rounds[-1]
    scale = max(1.0, row.target_mean, row.background_mean)
    bars = min(22, max(4, width - 24))
    body = Text()
    for label, value, style in (
        ("Target", row.target_mean, "agcre.ok"),
        ("Background", row.background_mean, "agcre.bad"),
    ):
        body.append(f"{label:<12}", style="agcre.dim")
        body.append_text(dashboard.bar(value / scale, width=bars, style=style))
        body.append(f" {value:.3f}\n", style=style)
    body.append("Specificity ", style="agcre.dim")
    body.append(f"{row.specificity:.4f} ", style="agcre.accent2")
    count = max(1, min(50, width - 24))
    body.append_text(dashboard.sparkline([r.specificity for r in rounds[-count:]]))
    return body


def _recent(rounds: Sequence[ISMRound]) -> Text:
    log = Text()
    for i, r in enumerate(reversed(rounds[-3:])):
        if i:
            log.append("\n")
        log.append(f"R{r.round_num:>3}   pos {r.position:>3}   ", style="agcre.dim")
        log.append(f"{r.old_base} → {r.base}")
        if len(rounds) > i + 1:
            style = "agcre.ok" if r.delta_specificity >= 0 else "agcre.bad"
            log.append(f"   {r.delta_specificity:+.4f}", style=style)
    return log


def recorded_panels(rounds: Sequence[ISMRound], *, width: int, layout: str) -> Group:
    """Only show panels backed by the recording. Never fill gaps with simulated events."""
    wide = layout in {"auto", "dashboard"} and width >= dashboard.NARROW_THRESHOLD
    scores = dashboard.panel(_scores(rounds, width // 2 if wide else width), "SCORES", ok=True)
    if layout == "calm" or width < 44:
        return Group(scores)
    row = rounds[-1]
    sequence = dashboard.render_sequence(
        row.sequence,
        mutated_positions={r.position for r in rounds},
        current_pos=row.position,
        per_line=min(100, width - 4),
    )
    trajectory = dashboard.panel(sequence, "ISM OPTIMIZATION", accent=True)
    if not wide:
        return Group(scores, trajectory)
    grid = Table.grid(expand=True, padding=(0, 1))
    grid.add_column(ratio=3)
    grid.add_column(ratio=2)
    grid.add_row(scores, dashboard.panel(_recent(rounds), "MUTATION LOG"))
    return Group(grid, trajectory)


def playback_frame(
    rounds: Sequence[ISMRound],
    total: int,
    label: str,
    *,
    width: int,
    layout: str,
) -> Group:
    """An inline frame that remains readable in the terminal after playback."""
    header = Text.assemble(
        ("agenticcre ❯ ", "agcre.accent"),
        ("replay  ", "agcre.ok"),
        label,
    )
    done = len(rounds) == total
    status = Text(
        "● done" if done else "● replay",
        style="agcre.foot.done" if done else "agcre.foot.live",
    )
    status.append("   rounds ", style="agcre.dim")
    status.append(f"{len(rounds)}/{total}")
    if width >= 52:
        status.append("   ")
        status.append_text(
            dashboard.bar(len(rounds) / total, width=min(28, width - 44), style="agcre.accent")
        )
    status.append("   offline", style="agcre.dim")
    return Group(
        header,
        recorded_panels(rounds, width=width, layout=layout),
        Rule(style="agcre.border"),
        status,
    )


def play_recording(
    console: Console,
    rounds: list[ISMRound],
    label: str,
    *,
    seconds: float,
    layout: str,
) -> None:
    """Bound refreshes to 12 Hz. A pipe gets one final frame with no delays."""
    if not rounds:
        raise ValueError("No recorded rounds to replay.")
    total = len(rounds)

    def frame(count: int) -> Group:
        mode = "calm" if console.height < 15 else layout
        return playback_frame(rounds[:count], total, label, width=console.width, layout=mode)

    # Library callers may supply a plain Rich console without the CLI theme.
    with console.use_theme(THEME):
        if not console.is_interactive or total == 1:
            console.print(frame(total))
            return
        frames = min(total - 1, max(1, int(min(seconds, total) * 12)))
        with Live(frame(1), console=console, auto_refresh=False) as live:
            start = time.monotonic()
            for i in range(1, frames + 1):
                time.sleep(max(0.0, start + seconds * i / frames - time.monotonic()))
                live.update(frame(1 + (total - 1) * i // frames), refresh=True)
