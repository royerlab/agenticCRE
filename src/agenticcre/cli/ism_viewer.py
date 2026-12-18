"""
ISM (In Silico Mutagenesis) optimization viewer.

Polls an ISM optimization CSV file and renders a live terminal display
showing the 200bp DNA sequence evolving base-by-base with color-coded
mutations, specificity trends, and convergence indicators.

Usage (standalone):
    python -m agenticcre.cli watch results/optimization_history.csv

Usage (programmatic):
    viewer = ISMViewer("path/to/optimization.csv")
    viewer.run_standalone()
"""

import csv
import io
import math
import os
import time
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.rule import Rule

from agenticcre.cli.theme import make_console

#: Epsilon of the log_gap this viewer draws. Equal to
#: ``agenticcre.sdk.tools.decima_tools.LOG_GAP_EPSILON``, which is what
#: ``optimize_sequence`` maximises. Asserted equal by
#: tests/regression/test_log_gap_canonical.py, so the two cannot drift apart.
#: Not imported, to keep the terminal UI free of the tool-layer import.
LOG_GAP_EPSILON = 0.1

#: Epsilon of the "ratio" metric, which is a different quantity and keeps its
#: own value. Named so the two are not read as one setting.
RATIO_EPSILON = 0.01


# DNA base colors (red/green/amber/blue).
# Kept in sync with agcre.{A,T,G,C} in cli/theme.py for sequence legibility.
BASE_COLORS = {
    "A": "#ef5a60",  # red
    "T": "#57c873",  # green
    "G": "#e6a94b",  # amber
    "C": "#5b8def",  # blue
}

# Highlighted mutation style: violet highlight (agcre.mut intent)
MUTATION_STYLE = "bold #0c0a12 on #9d7bff"

# Trend-arrow color map — single source shared by render_metrics + render_compact
TREND_STYLES = {
    "↑": "agcre.ok",
    "↓": "agcre.bad",
    "→": "agcre.warn",
    "—": "agcre.dim",
}

# Supported metric modes
METRIC_MODES = ("simple", "log_gap", "ratio")


@dataclass
class ISMRound:
    """A single round of ISM optimization."""
    round_num: int
    position: int
    base: str  # New base at this position
    old_base: str  # Previous base at this position
    specificity: float
    target_mean: float
    background_mean: float
    sequence: str  # Full 200bp element after mutation
    time_elapsed: str
    convergence_status: str
    delta_specificity: float = 0.0  # Change from previous round


@dataclass
class ISMState:
    """Accumulated ISM optimization state."""
    rounds: List[ISMRound] = field(default_factory=list)
    initial_sequence: Optional[str] = None
    # Set of positions that have been mutated across all rounds so far
    mutated_positions: set = field(default_factory=set)

    @property
    def current_sequence(self) -> Optional[str]:
        if self.rounds:
            return self.rounds[-1].sequence
        return self.initial_sequence

    @property
    def current_round(self) -> int:
        return len(self.rounds)

    @property
    def latest_specificity(self) -> float:
        if self.rounds:
            return self.rounds[-1].specificity
        return 0.0

    @property
    def specificity_trend(self) -> str:
        """Compute trend over last 5 rounds."""
        if len(self.rounds) < 2:
            return "—"
        window = self.rounds[-5:]
        if len(window) < 2:
            return "—"
        first = window[0].specificity
        last = window[-1].specificity
        diff = last - first
        if diff > 0.001:
            return "↑"
        elif diff < -0.001:
            return "↓"
        return "→"

    @property
    def is_converged(self) -> bool:
        """Check if optimization appears converged."""
        if len(self.rounds) < 10:
            return False
        last_10 = [r.specificity for r in self.rounds[-10:]]
        spread = max(last_10) - min(last_10)
        return spread < 0.005


class ISMViewer:
    """
    Live terminal viewer for ISM optimization CSV files.

    Polls the CSV file and renders a Rich display with:
    - Color-coded 200bp DNA sequence with mutation highlights
    - Per-round mutation annotations
    - Specificity/target/background metrics with trend indicators
    """

    def __init__(
        self,
        csv_path: str,
        poll_interval: float = 1.5,
        console: Optional[Console] = None,
        metric: str = "simple",
        label: str = "",
        compact: bool = False,
        initial_timeout: float = 300.0,
        stale_timeout: float = 60.0,
    ):
        self.csv_path = csv_path
        self.poll_interval = poll_interval
        self.console = console or make_console()
        self.state = ISMState()
        self._last_byte_offset = 0
        self._header_parsed = False
        self._done = False

        if metric not in METRIC_MODES:
            raise ValueError(f"Unknown metric {metric!r}; choose from {METRIC_MODES}")
        self.metric = metric

        # Multi-viewer support
        self.label = label
        self.compact = compact
        # Timeout (seconds): initial wait before any data, then stale timeout after first round
        self.initial_timeout = initial_timeout
        self.stale_timeout = stale_timeout

    # Column name mapping: lowercase CSV → PascalCase expected by viewer
    _COLUMN_MAP = {
        "round": "Round",
        "position": "Position",
        "base": "Base",
        "specificity": "Specificity",
        "target_mean": "Target_Mean",
        "background_mean": "Background_Mean",
        "sequence": "Current_Element",
        "time_elapsed": "Time_Elapsed",
        "converged": "Convergence_Status",
    }

    # Canonical PascalCase header for incremental reads
    _CANONICAL_HEADER = "Round,Position,Base,Specificity,Target_Mean,Background_Mean,Current_Element,Time_Elapsed,Convergence_Status"

    @staticmethod
    def _normalize_row(row: dict) -> dict:
        """Normalize a CSV row to PascalCase column names."""
        normalized = {}
        for key, value in row.items():
            mapped = ISMViewer._COLUMN_MAP.get(key, key)
            normalized[mapped] = value
        # Normalize converged column: "True"/"False" → "converged"/"continuing"
        conv = normalized.get("Convergence_Status", "continuing")
        if conv in ("True", "true", "TRUE"):
            normalized["Convergence_Status"] = "converged"
        elif conv in ("False", "false", "FALSE"):
            normalized["Convergence_Status"] = "continuing"
        return normalized

    def _compute_metric(self, target: float, bg: float) -> float:
        """Compute specificity metric from target and background values.

        This viewer recomputes the metric from the trajectory CSV's target and
        background columns; it does not read the run's own score. So the
        epsilon here has to be the one the run is maximising, or the curve on
        screen can rank rounds differently from the optimizer that is producing
        them.
        """
        if self.metric == "log_gap":
            return (
                math.log(target + LOG_GAP_EPSILON)
                - math.log(bg + LOG_GAP_EPSILON)
            )
        elif self.metric == "ratio":
            return target / (bg + RATIO_EPSILON)
        else:  # simple
            return target - bg

    @property
    def _metric_label(self) -> str:
        """Human-readable label for the current metric.

        The label carries the epsilon, so the reader can see which epsilon
        the number on screen uses.
        """
        if self.metric == "simple":
            return "Specificity"
        if self.metric == "log_gap":
            return f"Specificity (log_gap, eps={LOG_GAP_EPSILON:g})"
        if self.metric == "ratio":
            return f"Specificity (ratio, eps={RATIO_EPSILON:g})"
        return f"Specificity ({self.metric})"

    def poll_once(self) -> List[ISMRound]:
        """Read new rows from the CSV since last poll. Returns new rounds."""
        if not os.path.exists(self.csv_path):
            return []

        new_rounds = []

        try:
            file_size = os.path.getsize(self.csv_path)
            if file_size <= self._last_byte_offset:
                return []

            with open(self.csv_path, "r") as f:
                if self._last_byte_offset == 0:
                    # First read: parse everything
                    reader = csv.DictReader(f)
                    raw_rows = list(reader)
                    # Detect if we need to store the actual header for incremental
                    if raw_rows and any(k in raw_rows[0] for k in self._COLUMN_MAP):
                        self._needs_normalization = True
                        # Store actual header from file for incremental reads
                        f.seek(0)
                        self._actual_header = f.readline().strip()
                    else:
                        self._needs_normalization = False
                        self._actual_header = self._CANONICAL_HEADER
                    rows = [self._normalize_row(r) if self._needs_normalization else r for r in raw_rows]
                    self._last_byte_offset = f.tell()
                    self._header_parsed = True
                else:
                    # Incremental: seek to last position, read new lines
                    f.seek(self._last_byte_offset)
                    new_text = f.read()
                    self._last_byte_offset = f.tell()

                    if not new_text.strip():
                        return []

                    # Parse new lines with the header detected on first read
                    header = getattr(self, '_actual_header', self._CANONICAL_HEADER)
                    reader = csv.DictReader(
                        io.StringIO(header + "\n" + new_text)
                    )
                    raw_rows = list(reader)
                    needs_norm = getattr(self, '_needs_normalization', False)
                    rows = [self._normalize_row(r) if needs_norm else r for r in raw_rows]

                for row in rows:
                    try:
                        round_num = int(row["Round"])
                        position = int(row["Position"])
                        base = row["Base"]
                        specificity = float(row["Specificity"])
                        target_mean = float(row["Target_Mean"])
                        background_mean = float(row["Background_Mean"])
                        sequence = row["Current_Element"]
                        time_elapsed = row["Time_Elapsed"]
                        convergence_status = row.get("Convergence_Status", "continuing")

                        # Derive old_base from previous round's sequence
                        if self.state.rounds:
                            prev_seq = self.state.rounds[-1].sequence
                            old_base = prev_seq[position] if position < len(prev_seq) else "N"
                            prev_spec = self.state.rounds[-1].specificity
                        elif self.state.initial_sequence:
                            old_base = self.state.initial_sequence[position] if position < len(self.state.initial_sequence) else "N"
                            prev_spec = 0.0
                        else:
                            # First round: we don't have the pre-mutation sequence
                            # but we know the new base replaced something at this position
                            old_base = "N"
                            prev_spec = 0.0

                        delta = specificity - prev_spec

                        ism_round = ISMRound(
                            round_num=round_num,
                            position=position,
                            base=base,
                            old_base=old_base,
                            specificity=specificity,
                            target_mean=target_mean,
                            background_mean=background_mean,
                            sequence=sequence,
                            time_elapsed=time_elapsed,
                            convergence_status=convergence_status,
                            delta_specificity=delta,
                        )
                        # Derive initial_sequence from round 1 by reverting its mutation
                        if round_num == 1 and self.state.initial_sequence is None and old_base == "N":
                            # We don't know the original base, but we can infer it:
                            # the sequence already has the new base applied. We'll
                            # just store the pre-round-1 sequence as unknown at that pos.
                            # For display, the seed shows all white; after round 1,
                            # position gets colored.
                            self.state.initial_sequence = sequence  # close enough

                        self.state.rounds.append(ism_round)
                        self.state.mutated_positions.add(position)
                        new_rounds.append(ism_round)

                        # Check for completion
                        if convergence_status != "continuing":
                            self._done = True

                    except (ValueError, KeyError):
                        continue

        except (IOError, OSError):
            pass

        return new_rounds

    def render_sequence(
        self,
        sequence: str,
        highlight_pos: Optional[int] = None,
        old_base: Optional[str] = None,
        new_base: Optional[str] = None,
        mutated_positions: Optional[set] = None,
    ) -> Text:
        """
        Render a DNA sequence with selective base coloring.

        Unmutated bases are shown in faint secondary text.
        Bases at positions that have been mutated in any prior round are
        shown in their nucleotide color (A=#ef5a60 red, T=#57c873 green,
        G=#e6a94b amber, C=#5b8def blue). The current round's mutation is
        additionally highlighted with the violet mutation style.

        Displays as 4 lines of 50bp with a position ruler above each line.
        """
        if mutated_positions is None:
            mutated_positions = set()

        result = Text()
        bp_per_line = 50
        seq_len = len(sequence)

        for line_idx in range(0, seq_len, bp_per_line):
            chunk = sequence[line_idx : line_idx + bp_per_line]
            chunk_end = min(line_idx + bp_per_line, seq_len)

            # Position ruler
            ruler = Text()
            ruler_str = ""
            for i in range(0, len(chunk), 10):
                pos = line_idx + i
                label = str(pos)
                ruler_str += label + " " * (10 - len(label))
            ruler.append(ruler_str[:len(chunk)], style="agcre.dim")
            result.append_text(ruler)
            result.append("\n")

            # DNA bases
            for i, base in enumerate(chunk):
                abs_pos = line_idx + i

                if highlight_pos is not None and abs_pos == highlight_pos:
                    # Current round's mutation: violet highlight
                    style = MUTATION_STYLE
                elif abs_pos in mutated_positions:
                    # Previously mutated position: nucleotide color
                    style = BASE_COLORS.get(base.upper(), "agcre.txt")
                else:
                    # Unmutated: dim secondary text
                    style = "agcre.base.untouched"

                result.append(base, style=style)

            result.append("\n")

            # Mutation marker line (carets under mutated position)
            if highlight_pos is not None and line_idx <= highlight_pos < chunk_end:
                marker_offset = highlight_pos - line_idx
                marker_line = " " * marker_offset + "▲"
                if old_base and new_base:
                    marker_line += f" {old_base}→{new_base}"
                result.append(marker_line, style="agcre.accent2")
                result.append("\n")

            result.append("\n")

        return result

    def render_metrics(self) -> Panel:
        """Render specificity, target, and background metrics with trend."""
        if not self.state.rounds:
            return Panel("[agcre.dim]Waiting for data...[/agcre.dim]", title="[agcre.title]Metrics[/agcre.title]")

        latest = self.state.rounds[-1]
        trend = self.state.specificity_trend
        trend_color = TREND_STYLES.get(trend, "agcre.dim")

        lines = []

        # Round info — format elapsed time nicely
        try:
            elapsed_sec = float(latest.time_elapsed)
            if elapsed_sec < 60:
                elapsed_str = f"{elapsed_sec:.0f}s"
            elif elapsed_sec < 3600:
                elapsed_str = f"{int(elapsed_sec // 60)}m {int(elapsed_sec % 60)}s"
            else:
                elapsed_str = f"{int(elapsed_sec // 3600)}h {int((elapsed_sec % 3600) // 60)}m"
        except (ValueError, TypeError):
            elapsed_str = str(latest.time_elapsed)
        lines.append(Text(f"Round {latest.round_num}  ({elapsed_str})", style="agcre.txt"))
        lines.append(Text(""))

        # Target vs Background bars
        max_val = max(latest.target_mean, latest.background_mean, 0.01)
        bar_width = 30

        target_filled = int(bar_width * latest.target_mean / (max_val * 1.2))
        bg_filled = int(bar_width * latest.background_mean / (max_val * 1.2))

        target_text = Text()
        target_text.append("Target:     ", style="agcre.txt")
        target_text.append("█" * target_filled, style="agcre.bar.target")
        target_text.append("░" * (bar_width - target_filled), style="agcre.bar.empty")
        target_text.append(f" {latest.target_mean:.3f}", style="agcre.bar.target")
        lines.append(target_text)

        bg_text = Text()
        bg_text.append("Background: ", style="agcre.txt")
        bg_text.append("█" * bg_filled, style="agcre.bar.bg")
        bg_text.append("░" * (bar_width - bg_filled), style="agcre.bar.empty")
        bg_text.append(f" {latest.background_mean:.3f}", style="agcre.bar.bg")
        lines.append(bg_text)

        lines.append(Text(""))

        # Gap with trend arrow (recomputed using selected metric)
        metric_val = self._compute_metric(latest.target_mean, latest.background_mean)
        gap_text = Text()
        gap_text.append(f"{self._metric_label}: ", style="agcre.txt")
        gap_color = "agcre.ok" if metric_val > 0 else "agcre.bad"
        gap_text.append(f"{metric_val:.4f} ", style=gap_color)
        gap_text.append(trend, style=trend_color)
        lines.append(gap_text)

        # Sparkline below the gap
        sparkline = self.render_specificity_sparkline()
        if sparkline.plain:
            lines.append(Text(""))
            lines.append(sparkline)

        # Convergence assessment
        if self.state.is_converged:
            lines.append(Text(""))
            lines.append(Text("Status: converged (plateau)", style="agcre.warn"))
        elif latest.convergence_status != "continuing":
            lines.append(Text(""))
            lines.append(Text(f"Status: {latest.convergence_status}", style="agcre.ok"))

        return Panel(
            Group(*lines),
            title="[agcre.title]Metrics[/agcre.title]",
            border_style="agcre.border",
            padding=(0, 1),
        )

    def render_round_log(self, max_entries: int = 8) -> Panel:
        """Render a scrolling log of recent mutations."""
        if not self.state.rounds:
            return Panel("[agcre.dim]No rounds yet...[/agcre.dim]", title="[agcre.title]Mutation Log[/agcre.title]")

        recent = self.state.rounds[-max_entries:]

        table = Table.grid(padding=(0, 2))
        table.add_column("round", width=8, justify="right")
        table.add_column("mutation", width=18)
        table.add_column("delta", width=14)
        table.add_column("specificity", width=10)

        for r in recent:
            # Round number
            round_str = f"R{r.round_num:3d}"

            # Mutation description
            old_color = BASE_COLORS.get(r.old_base.upper(), "agcre.txt")
            new_color = BASE_COLORS.get(r.base.upper(), "agcre.txt")
            mutation = Text()
            mutation.append(f"pos {r.position:3d} ", style="agcre.dim")
            mutation.append(r.old_base, style=old_color)
            mutation.append("→", style="agcre.txt")
            mutation.append(r.base, style=new_color)

            # Delta in the selected metric
            metric_val = self._compute_metric(r.target_mean, r.background_mean)
            idx = self.state.rounds.index(r)
            if idx > 0:
                prev = self.state.rounds[idx - 1]
                prev_metric = self._compute_metric(prev.target_mean, prev.background_mean)
                delta_metric = metric_val - prev_metric
            else:
                delta_metric = metric_val

            delta = Text()
            if delta_metric >= 0:
                delta.append(f"+{delta_metric:.4f}", style="agcre.ok")
            else:
                delta.append(f"{delta_metric:.4f}", style="agcre.bad")

            # Specificity value in selected metric
            spec = Text(f"{metric_val:.4f}", style="agcre.accent2")

            table.add_row(round_str, mutation, delta, spec)

        return Panel(
            table,
            title="[agcre.title]Mutation Log[/agcre.title]",
            border_style="agcre.border",
            padding=(0, 1),
        )

    def render_specificity_sparkline(self, width: int = 50) -> Text:
        """Render a mini sparkline of specificity over all rounds."""
        if len(self.state.rounds) < 2:
            return Text("")

        specs = [
            self._compute_metric(r.target_mean, r.background_mean)
            for r in self.state.rounds
        ]
        min_s = min(specs)
        max_s = max(specs)
        spread = max_s - min_s if max_s > min_s else 1.0

        # Sparkline characters (8 levels)
        chars = "▁▂▃▄▅▆▇█"

        # Sample or compress to fit width
        if len(specs) <= width:
            sampled = specs
        else:
            step = len(specs) / width
            sampled = [specs[int(i * step)] for i in range(width)]

        spark = Text()
        spark.append(f"{self._metric_label}: ", style="agcre.dim")
        for val in sampled:
            level = int((val - min_s) / spread * 7)
            level = max(0, min(7, level))
            spark.append(chars[level], style="agcre.spark")

        spark.append(f" ({min_s:.3f}→{max_s:.3f})", style="agcre.dim")
        return spark

    def render_compact(self) -> Panel:
        """
        Render a compact single-panel summary (~3 lines).

        Shows: label, round, current specificity, trend arrow, sparkline.
        Used when N seeds are displayed simultaneously and only the lead seed
        gets the full render.
        """
        title_parts = []
        if self.label:
            title_parts.append(f"[agcre.title]{self.label}[/agcre.title]")
        else:
            title_parts.append("[agcre.title]ISM[/agcre.title]")

        if not self.state.rounds:
            return Panel(
                Text("Waiting for data...", style="agcre.dim"),
                title=" ".join(title_parts),
                border_style="agcre.border",
                padding=(0, 1),
            )

        latest = self.state.rounds[-1]
        metric_val = self._compute_metric(latest.target_mean, latest.background_mean)
        trend = self.state.specificity_trend
        trend_color = TREND_STYLES.get(trend, "agcre.dim")

        title_parts.append(f"  R{latest.round_num}")
        if self._done:
            title_parts.append("  [agcre.foot.done]✓ done[/agcre.foot.done]")

        body = Text()
        gap_color = "agcre.ok" if metric_val > 0 else "agcre.bad"
        body.append(f"{self._metric_label}: ", style="agcre.txt")
        body.append(f"{metric_val:.4f} ", style=gap_color)
        body.append(trend, style=trend_color)
        body.append(f"  T:{latest.target_mean:.3f} B:{latest.background_mean:.3f}", style="agcre.dim")

        sparkline = self.render_specificity_sparkline(width=40)
        if sparkline.plain:
            body.append("\n")
            body.append_text(sparkline)

        return Panel(
            body,
            title=" ".join(title_parts),
            border_style="agcre.border" if not self._done else "agcre.border.ok",
            padding=(0, 1),
        )

    def render(self) -> Group:
        """Render the complete ISM visualization."""
        components = []

        # Header
        header = Text()
        if self.label:
            header.append(f"{self.label} — ", style="agcre.accent")
        header.append("ISM Optimization Viewer", style="agcre.accent")
        header.append(f"  {self.csv_path}", style="agcre.dim")
        if self.metric != "simple":
            header.append(f"  metric: {self.metric}", style="agcre.reason")
        components.append(Panel(header, border_style="agcre.border.accent", padding=(0, 1)))

        if not self.state.rounds:
            components.append(Panel("[agcre.dim]Waiting for optimization data...[/agcre.dim]", border_style="agcre.border"))
            return Group(*components)

        latest = self.state.rounds[-1]

        # DNA Sequence with mutation highlight
        seq_panel = Panel(
            self.render_sequence(
                latest.sequence,
                highlight_pos=latest.position,
                old_base=latest.old_base,
                new_base=latest.base,
                mutated_positions=self.state.mutated_positions,
            ),
            title=f"[agcre.title]Sequence (200bp) — Round {latest.round_num}[/agcre.title]",
            border_style="agcre.border.accent",
            padding=(0, 1),
        )
        components.append(seq_panel)

        # Metrics panel (includes sparkline inside)
        metrics = self.render_metrics()
        mutation_log = self.render_round_log()
        components.append(metrics)
        components.append(mutation_log)

        # Completion notice
        if self._done:
            final = self.state.rounds[-1]
            final_metric = self._compute_metric(final.target_mean, final.background_mean)
            components.append(
                Panel(
                    Text(
                        f"Optimization complete! Final {self._metric_label.lower()}: {final_metric:.4f} "
                        f"(Target: {final.target_mean:.3f}, Background: {final.background_mean:.3f})",
                        style="agcre.ok",
                    ),
                    border_style="agcre.border.ok",
                    padding=(0, 1),
                )
            )

        return Group(*components)

    def run_standalone(self) -> bool:
        """Run the ISM viewer as a standalone Rich Live display.

        Return True if the viewer read at least one round, or False if it
        stopped without reading any rounds.
        """
        self.console.print(f"[agcre.accent]Watching:[/agcre.accent] {self.csv_path}")
        self.console.print(f"[agcre.dim]Poll interval: {self.poll_interval}s — Press Ctrl+C to stop[/agcre.dim]")
        self.console.print()

        # Do an initial poll
        self.poll_once()

        no_change_count = 0
        # Two-phase timeout: initial_timeout before any data (SLURM queue wait),
        # then stale_timeout after the first round arrives.
        _initial_polls = int(self.initial_timeout / self.poll_interval)
        _stale_polls = int(self.stale_timeout / self.poll_interval)
        _got_first_round = bool(self.state.rounds)

        with Live(
            self.render(),
            console=self.console,
            refresh_per_second=4,
            transient=False,
        ) as live:
            try:
                while not self._done:
                    time.sleep(self.poll_interval)
                    new_rounds = self.poll_once()

                    if new_rounds:
                        no_change_count = 0
                        _got_first_round = True
                        live.update(self.render())
                    else:
                        no_change_count += 1
                        max_no_change = _stale_polls if _got_first_round else _initial_polls
                        if no_change_count >= max_no_change:
                            self._done = True
                            live.update(self.render())

                # Final render
                live.update(self.render())

            except KeyboardInterrupt:
                self.console.print("\n[agcre.warn]Viewer stopped.[/agcre.warn]")

        # Print final summary
        if self.state.rounds:
            self._print_summary()

        return _got_first_round

    def _print_summary(self):
        """Print a final summary after optimization completes."""
        if not self.state.rounds:
            return

        first = self.state.rounds[0]
        last = self.state.rounds[-1]

        first_metric = self._compute_metric(first.target_mean, first.background_mean)
        last_metric = self._compute_metric(last.target_mean, last.background_mean)

        self.console.print()
        self.console.print(Rule("[agcre.title]Optimization Summary[/agcre.title]", style="agcre.border.accent"))
        self.console.print(f"  Rounds:      {len(self.state.rounds)}")
        self.console.print(f"  {self._metric_label}: {first_metric:.4f} → [agcre.accent2]{last_metric:.4f}[/agcre.accent2]")
        self.console.print(f"  Target:      {first.target_mean:.4f} → [agcre.ok]{last.target_mean:.4f}[/agcre.ok]")
        self.console.print(f"  Background:  {first.background_mean:.4f} → [agcre.bad]{last.background_mean:.4f}[/agcre.bad]")
        self.console.print(f"  Time:        {last.time_elapsed}")
        self.console.print()

        # Final sequence
        self.console.print("[agcre.title]Final optimized sequence:[/agcre.title]")
        if self.console.is_terminal:
            self.console.print(Text(last.sequence, overflow="fold"))
            self.console.print(Text(f"{len(last.sequence)} bp", style="agcre.dim"))
        else:
            self.console.print_json(data={"sequence": last.sequence, "length": len(last.sequence)})
        self.console.print()
