"""
AgenticCRE — Dashboard streaming layout (Variation B).

"Mission control": reasoning, tool stream, task plan, SLURM compute status,
scores, and the live ISM optimizer all visible at once, driven by
``rich.live.Live`` + ``rich.layout.Layout``.

This module defines the *display* contract for the SDK-native ``stream`` path:

* :class:`RunState` — the plain-data display state the panels read. ``StreamingUI``
  owns one instance and populates it from SDK events (Phase 2 wiring).
* :func:`build_dashboard` — the region tree (spec §4.4). Region names are
  load-bearing (tests + ``StreamingUI`` address regions by name).
* :func:`panel` — the shared themed :class:`~rich.panel.Panel` factory.
* :func:`bar` — horizontal fill bar (extracted from the ISM viewer's inline bar).
* :func:`render_dashboard` — build the layout and populate every region from a
  :class:`RunState`. Every panel is *empty-safe*: a partially-filled ``RunState``
  renders a dim placeholder instead of raising.

All styling uses named ``agcre.*`` styles from :mod:`agenticcre.cli.theme`.
Never use ``"bold agcre.x"`` — Rich cannot parse a named style with an inline
attribute prefix; the ``agcre.*`` styles are already bold where intended.
"""
from dataclasses import dataclass, field
from typing import List, Optional

from rich.layout import Layout
from rich.panel import Panel
from rich.text import Text
from rich import box

try:  # package import (normal runtime)
    from .theme import THEME, C, make_console
except ImportError:  # pragma: no cover - direct-script fallback (__main__ demo)
    from theme import THEME, C, make_console


# ---------------------------------------------------------------------------
# Responsive threshold: >= NARROW_THRESHOLD cols -> dashboard Layout;
# below it, StreamingUI collapses to the adaptive single-column view. The
# caller only invokes render_dashboard() when width >= NARROW_THRESHOLD.
# ---------------------------------------------------------------------------
NARROW_THRESHOLD = 100

SPARK = "▁▂▃▄▅▆▇█"


# ---------------------------------------------------------------------------
# Display state
# ---------------------------------------------------------------------------
@dataclass
class RunState:
    """Plain display state the dashboard reads. Populated by ``StreamingUI``."""

    goal: str = ""                            # the design prompt — pinned at the very top, whole run
    status: str = ""                          # status-bar breadcrumb (live/phase)
    reasoning: str = ""                       # streamed thinking (caller caps ~12 lines)
    tools: List[dict] = field(default_factory=list)
    # each tool: dict(name, risk in {high,med,low}, state in {pending,running,done},
    #                 detail="", duration="")
    tasks: List[dict] = field(default_factory=list)
    # each task: dict(label, state in {pending,running,done})
    slurm: Optional[dict] = None              # dict(job_id, partition, status, elapsed) or None
    target: Optional[float] = None
    background: Optional[float] = None
    gap: Optional[float] = None               # explicit objective/specificity; falls back to target-background
    gap_history: List[float] = field(default_factory=list)
    sequence: str = ""
    mutated_positions: set = field(default_factory=set)
    current_pos: Optional[int] = None
    mutation_log: List[dict] = field(default_factory=list)
    # each entry: dict(round, pos, old, new, delta)
    turns: int = 0
    tokens: str = ""
    cost: str = ""
    model: str = ""
    done: bool = False


# ---------------------------------------------------------------------------
# Layout tree (spec §4.4). Region names are part of the shared contract.
# ---------------------------------------------------------------------------
def build_dashboard() -> Layout:
    """Return the dashboard region tree.

    ::

        root
        ├─ goal     (size 1)   the pinned prompt — always visible
        ├─ status   (size 1)
        ├─ body     (ratio 1)  → left (ratio 2) + right (ratio 1)
        │  ├─ left  → reasoning (ratio 1) + tools (ratio 1)
        │  └─ right → tasks (ratio 2) + slurm (size 5) + scores (ratio 2)
        ├─ ism      (size 12)  → seq (ratio 2) + mutlog (ratio 1)
        └─ footer   (size 1)
    """
    root = Layout(name="root")
    root.split_column(
        Layout(name="goal", size=1),
        Layout(name="status", size=1),
        Layout(name="body", ratio=1),
        Layout(name="ism", size=12),
        Layout(name="footer", size=1),
    )
    root["body"].split_row(
        Layout(name="left", ratio=2),
        Layout(name="right", ratio=1),
    )
    root["left"].split_column(
        Layout(name="reasoning", ratio=1),
        Layout(name="tools", ratio=1),
    )
    root["right"].split_column(
        Layout(name="tasks", ratio=2),
        Layout(name="slurm", size=5),
        Layout(name="scores", ratio=2),
    )
    root["ism"].split_row(
        Layout(name="seq", ratio=2),
        Layout(name="mutlog", ratio=1),
    )
    return root


# ---------------------------------------------------------------------------
# Panel factory
# ---------------------------------------------------------------------------
def panel(renderable, title: str, *, accent: bool = False, ok: bool = False) -> Panel:
    """Themed :class:`~rich.panel.Panel`.

    Border is ``agcre.border.ok`` when ``ok``, else ``agcre.border.accent`` when
    ``accent``, else the inert ``agcre.border``. Title is left-aligned in
    ``agcre.title``.
    """
    border = "agcre.border.ok" if ok else "agcre.border.accent" if accent else "agcre.border"
    return Panel(
        renderable,
        title=f"[agcre.title]{title}[/]",
        title_align="left",
        border_style=border,
        box=box.ROUNDED,
        padding=(0, 1),
    )


# ---------------------------------------------------------------------------
# Small render helpers (ported from snippets/render_helpers.py)
# ---------------------------------------------------------------------------
def bar(value: float, *, width: int = 22, style: str = "agcre.bar.target") -> Text:
    """Horizontal fill bar. ``value`` in ``[0, 1]``; fill clamps to ``[0, width]``."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        v = 0.0
    fill = max(0, min(width, round(v * width)))
    t = Text()
    t.append("█" * fill, style=style)
    t.append("░" * (width - fill), style="agcre.bar.empty")
    return t


def sparkline(values: List[float]) -> Text:
    """8-level sparkline; empty Text for < 2 points."""
    if not values or len(values) < 2:
        return Text("")
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0
    s = "".join(SPARK[max(0, min(7, round((v - lo) / span * 7)))] for v in values)
    return Text(s, style="agcre.spark")


_RISK = {
    "high": ("HIGH", "agcre.risk.high"),
    "med": ("MED", "agcre.risk.med"),
    "low": ("LOW", "agcre.risk.low"),
}


def risk_pill(level: str) -> Text:
    """Colored risk label. Unknown levels fall back to LOW styling."""
    label, style = _RISK.get((level or "low").lower(), _RISK["low"])
    return Text(label, style=style)


_TOOL_ICON = {
    "done": ("✓", "agcre.ok"),
    "running": ("⠿", "agcre.accent"),
    "pending": ("·", "agcre.faint"),
}


def tool_row(name: str, level: str, *, state: str = "running",
             detail: str = "", duration: str = "") -> Text:
    """One tool-call row: icon-by-state, name, risk pill, duration, dim detail sub-line."""
    icon, icon_style = _TOOL_ICON.get(state, _TOOL_ICON["running"])
    t = Text()
    t.append(f"{icon} ", style=icon_style)
    t.append(name or "?", style="agcre.txt")
    t.append("  ")
    t.append_text(risk_pill(level))
    if duration:
        t.append(f"  {duration}", style="agcre.dim")
    if detail:
        t.append(f"\n   {detail}", style="agcre.dim")
    return t


def render_sequence(seq: str, *, mutated_positions: Optional[set] = None,
                    current_pos: Optional[int] = None, per_line: int = 60) -> Text:
    """Colorize each base by identity.

    Positions the optimizer changed are shown full-color (``agcre.{base}``);
    untouched positions are dimmed (``agcre.base.untouched``); the just-mutated
    position gets the violet highlight block (``agcre.mut``). Wraps at
    ``per_line``. Unknown bases fall back to the untouched style.
    """
    mutated_positions = mutated_positions or set()
    t = Text()
    for i, base in enumerate(seq or ""):
        if i and i % per_line == 0:
            t.append("\n")
        if i == current_pos:
            t.append(base, style="agcre.mut")
        elif i in mutated_positions:
            style = f"agcre.{base}" if base in ("A", "T", "G", "C") else "agcre.base.untouched"
            t.append(base, style=style)
        else:
            t.append(base, style="agcre.base.untouched")
    return t


def scores_block(target: Optional[float], background: Optional[float],
                 gap_history: List[float], gap: Optional[float] = None) -> Text:
    """Target/background bars + specificity gap + gap sparkline.

    ``gap`` is the headline objective value. When ``None`` it falls back to
    ``target - background``; pass it explicitly for objectives that are not a
    simple difference (e.g. log_gap). Empty-safe: returns a dim placeholder when
    target, background, and gap are all ``None``.
    """
    if target is None and background is None and gap is None:
        return Text("no scores yet", style="agcre.faint")
    tval = 0.0 if target is None else float(target)
    bval = 0.0 if background is None else float(background)
    gap = (tval - bval) if gap is None else float(gap)
    # Compact layout: the Scores panel lives in the narrow right column
    # (~30-36 cols at 100-140 total width), so use a short bar + short labels
    # (matches the handoff mock "Target ████░ .88") so the value never truncates.
    t = Text()
    t.append("Target ", style="agcre.dim")
    t.append_text(bar(tval, width=8, style="agcre.bar.target"))
    t.append(f" {tval:.3f}\n", style="agcre.ok")
    t.append("Backgr ", style="agcre.dim")
    t.append_text(bar(bval, width=8, style="agcre.bar.bg"))
    t.append(f" {bval:.3f}\n", style="agcre.bad")
    t.append("gap ", style="agcre.txt")
    t.append(f"{'+' if gap >= 0 else ''}{gap:.3f}", style="agcre.accent2")
    if gap_history and len(gap_history) > 1:
        t.append(" ", style="agcre.dim")
        t.append_text(sparkline(gap_history))
    return t


# ---------------------------------------------------------------------------
# Per-region population (each empty-safe)
# ---------------------------------------------------------------------------
_TASK_ICON = {
    "done": ("✓", "agcre.dim"),
    "running": ("⠿", "agcre.accent"),
    "pending": ("○", "agcre.faint"),
}


def _goal_text(state: RunState) -> Text:
    """The pinned prompt line at the very top — always visible so the audience
    sees what was asked for the whole run. Truncates with an ellipsis if long."""
    t = Text(overflow="ellipsis", no_wrap=True)
    t.append("⌬ ", style="agcre.accent")
    t.append("agenticCRE", style="agcre.title")
    if state.goal:
        t.append("  ▸  ", style="agcre.faint")
        t.append(f'"{state.goal}"', style="agcre.accent2")
    return t


def _status_text(state: RunState) -> Text:
    if state.done:
        prefix, style = "● done · ", "agcre.foot.done"
    else:
        prefix, style = "⠿ live · ", "agcre.foot.live"
    return Text(f"{prefix}{state.status}", style=style)


def _reasoning_panel(state: RunState) -> Panel:
    if state.reasoning:
        body = Text(state.reasoning, style="agcre.reason")
    else:
        body = Text("…waiting for reasoning…", style="agcre.faint")
    return panel(body, "Reasoning", accent=True)


def _tools_panel(state: RunState) -> Panel:
    if not state.tools:
        return panel(Text("no tool calls yet", style="agcre.faint"), "Tool calls")
    body = Text()
    for i, tool in enumerate(state.tools):
        if i:
            body.append("\n")
        body.append_text(tool_row(
            tool.get("name", "?"),
            tool.get("risk", "low"),
            state=tool.get("state", "running"),
            detail=tool.get("detail", ""),
            duration=tool.get("duration", ""),
        ))
    return panel(body, "Tool calls")


def _tasks_panel(state: RunState) -> Panel:
    if not state.tasks:
        return panel(Text("no task plan yet", style="agcre.faint"), "Task plan")
    body = Text()
    for i, task in enumerate(state.tasks):
        if i:
            body.append("\n")
        icon, style = _TASK_ICON.get(task.get("state", "pending"), _TASK_ICON["pending"])
        body.append(f"{icon} ", style=style)
        body.append(task.get("label", "?"), style=style)
    return panel(body, "Task plan")


def _slurm_panel(state: RunState) -> Panel:
    s = state.slurm
    if not s:
        return panel(Text("no compute job", style="agcre.faint"), "Compute")
    status = str(s.get("status", "") or "").lower()
    if status in ("running", "run"):
        glyph, gstyle = "⠿", "agcre.info"
    elif status in ("pending", "queued", "pd"):
        glyph, gstyle = "◔", "agcre.warn"
    elif status in ("completed", "done", "complete"):
        glyph, gstyle = "✓", "agcre.ok"
    elif status in ("failed", "error", "cancelled", "timeout"):
        glyph, gstyle = "✗", "agcre.bad"
    else:
        glyph, gstyle = "·", "agcre.dim"
    body = Text()
    job_id = s.get("job_id")
    body.append("job ", style="agcre.dim")
    body.append(f"{job_id if job_id is not None else '—'}\n", style="agcre.txt")
    partition = s.get("partition")
    body.append("res  ", style="agcre.dim")
    body.append(f"{partition if partition else '—'}\n", style="agcre.txt")
    body.append(f"{glyph} ", style=gstyle)
    body.append(f"{s.get('status', '—') or '—'}", style=gstyle)
    elapsed = s.get("elapsed")
    if elapsed:
        body.append(f"  {elapsed}", style="agcre.dim")
    return panel(body, "Compute")


def _scores_panel(state: RunState) -> Panel:
    body = scores_block(state.target, state.background, state.gap_history, gap=state.gap)
    if state.gap is not None:
        gap = float(state.gap)
    elif state.target is not None and state.background is not None:
        gap = float(state.target) - float(state.background)
    else:
        gap = None
    return panel(body, "Scores", ok=(gap is not None and gap > 0))


def _seq_panel(state: RunState) -> Panel:
    if not state.sequence:
        return panel(Text("no sequence yet", style="agcre.faint"),
                     "ISM optimization", accent=True)
    body = render_sequence(
        state.sequence,
        mutated_positions=state.mutated_positions,
        current_pos=state.current_pos,
    )
    n_mut = len(state.mutated_positions or set())
    caption = Text(f"\n{len(state.sequence)} bp · {n_mut} mutated", style="agcre.dim")
    body.append_text(caption)
    return panel(body, "ISM optimization", accent=True)


def _mutlog_panel(state: RunState) -> Panel:
    log = state.mutation_log
    if not log:
        return panel(Text("no mutations yet", style="agcre.faint"), "Mutation log")
    body = Text()
    # newest rows last-in the source; show the most recent up to 10, newest first
    recent = list(log)[-10:]
    for i, entry in enumerate(reversed(recent)):
        if i:
            body.append("\n")
        rnd = entry.get("round", "?")
        pos = entry.get("pos", "?")
        old = entry.get("old", "?")
        new = entry.get("new", "?")
        delta = entry.get("delta", 0.0)
        try:
            dval = float(delta)
        except (TypeError, ValueError):
            dval = 0.0
        body.append(f"R{rnd} pos {pos} ", style="agcre.dim")
        body.append(f"{old}→{new} ", style="agcre.txt")
        body.append(f"{'+' if dval >= 0 else ''}{dval:.3f}",
                    style="agcre.ok" if dval >= 0 else "agcre.bad")
    return panel(body, "Mutation log")


def _footer_text(state: RunState) -> Text:
    t = Text()
    if state.done:
        t.append("● done", style="agcre.foot.done")
    else:
        t.append("● live", style="agcre.foot.live")
    t.append("  ")
    t.append("turns ", style="agcre.dim")
    t.append(f"{state.turns}", style="agcre.txt")
    if state.tokens:
        t.append("  tok ", style="agcre.dim")
        t.append(state.tokens, style="agcre.txt")
    if state.cost:
        t.append("  cost ", style="agcre.dim")
        t.append(state.cost, style="agcre.txt")
    if state.model:
        t.append("  model ", style="agcre.dim")
        t.append(state.model, style="agcre.txt")
    return t


# ---------------------------------------------------------------------------
# Full render
# ---------------------------------------------------------------------------
def render_dashboard(state: RunState, *, width: int) -> Layout:
    """Build the dashboard layout and populate every region from ``state``.

    ``width`` is accepted for parity with the caller's responsive contract; the
    caller only invokes this when ``width >= NARROW_THRESHOLD``. Every panel is
    empty-safe, so a partially-filled :class:`RunState` never raises.
    """
    layout = build_dashboard()
    layout["goal"].update(_goal_text(state))
    layout["status"].update(_status_text(state))
    layout["reasoning"].update(_reasoning_panel(state))
    layout["tools"].update(_tools_panel(state))
    layout["tasks"].update(_tasks_panel(state))
    layout["slurm"].update(_slurm_panel(state))
    layout["scores"].update(_scores_panel(state))
    layout["seq"].update(_seq_panel(state))
    layout["mutlog"].update(_mutlog_panel(state))
    layout["footer"].update(_footer_text(state))
    return layout


__all__ = [
    "RunState",
    "NARROW_THRESHOLD",
    "build_dashboard",
    "panel",
    "bar",
    "sparkline",
    "risk_pill",
    "tool_row",
    "render_sequence",
    "scores_block",
    "render_dashboard",
]


# ---------------------------------------------------------------------------
# __main__ demo
# ---------------------------------------------------------------------------
if __name__ == "__main__":  # pragma: no cover
    import time
    from rich.live import Live

    seq = "ATGCGATCGTAGCTAGCTAGGCTATCGATCGATCGTAGCTAGCATCGATCGTAGCTAGCTA"
    demo = RunState(
        goal="Design an MHB-specific synthetic enhancer at 16hpf",
        status="designing MHB enhancer @ 16hpf",
        reasoning="Resolving MHB target celltype…\nSelecting log_gap objective…\nSeeding ISM at chr4:29480218.",
        tools=[
            dict(name="mammalian_list_celltypes", risk="low", state="done",
                 detail="matched: midbrain-hindbrain boundary", duration="1.2s"),
            dict(name="decima_optimize", risk="high", state="running",
                 detail="100 iters · seed 42", duration="3m 4s"),
        ],
        tasks=[
            dict(label="resolve MHB target", state="done"),
            dict(label="optimize sequence", state="running"),
            dict(label="score + report", state="pending"),
        ],
        slurm=dict(job_id="25381638", partition="gpu:1", status="RUNNING", elapsed="3m 04s"),
        target=0.74,
        background=0.32,
        gap_history=[0.05, 0.11, 0.19, 0.28, 0.35, 0.40, 0.42],
        sequence=seq,
        mutated_positions={3, 7, 12, 20, 41},
        current_pos=7,
        mutation_log=[
            dict(round=10, pos=3, old="A", new="G", delta=0.012),
            dict(round=11, pos=20, old="T", new="C", delta=-0.004),
            dict(round=12, pos=7, old="A", new="G", delta=0.021),
        ],
        turns=7,
        tokens="33k",
        cost="$0.21",
        model="claude-opus",
        done=False,
    )
    console = make_console()
    with Live(render_dashboard(demo, width=console.size.width),
              console=console, refresh_per_second=8, screen=False):
        time.sleep(2)
