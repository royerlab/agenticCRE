"""
AgenticCRE — shared render helpers   (REFERENCE SNIPPET)
=======================================================
Sequence colorizer, score bars, gap sparkline, risk pills, tool rows.
These are the small renderables the dashboard panels are built from.
"""
from rich.text import Text

try:
    from .theme import C
except ImportError:
    from theme import C

SPARK = "▁▂▃▄▅▆▇█"


# ---- DNA sequence ----------------------------------------------------------
def render_sequence(seq: str, *, mutated_pos: set[int] | None = None,
                    current_pos: int | None = None, per_line: int = 60) -> Text:
    """
    Color each base by identity. Positions the optimizer has changed are shown
    full-color; untouched positions are dimmed; the just-mutated position gets a
    violet highlight block. Wraps at `per_line`.
    """
    mutated_pos = mutated_pos or set()
    t = Text()
    for i, base in enumerate(seq):
        if i and i % per_line == 0:
            t.append("\n")
        if i == current_pos:
            t.append(base, style="agcre.mut")
        elif i in mutated_pos:
            t.append(base, style=f"agcre.{base}")
        else:
            t.append(base, style="agcre.base.untouched")
    return t


# ---- horizontal bar --------------------------------------------------------
def bar(value: float, *, width: int = 22, style: str = "agcre.bar.target") -> Text:
    fill = max(0, min(width, round(value * width)))
    t = Text()
    t.append("█" * fill, style=style)
    t.append("░" * (width - fill), style="agcre.bar.empty")
    return t


# ---- sparkline -------------------------------------------------------------
def sparkline(values: list[float]) -> Text:
    if len(values) < 2:
        return Text("")
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0
    s = "".join(SPARK[max(0, min(7, round((v - lo) / span * 7)))] for v in values)
    return Text(s, style="agcre.spark")


# ---- risk pill -------------------------------------------------------------
RISK = {"high": ("HIGH", "agcre.risk.high"),
        "med":  ("MED",  "agcre.risk.med"),
        "low":  ("LOW",  "agcre.risk.low")}

def risk_pill(level: str) -> Text:
    label, style = RISK[level]
    return Text(label, style=style)


# ---- one tool-call row -----------------------------------------------------
def tool_row(name: str, level: str, *, state: str = "running",
             detail: str = "", duration: str = "") -> Text:
    """state ∈ {pending, running, done}."""
    icon = {"done": ("✓", "agcre.ok"),
            "running": ("⠿", "agcre.accent"),
            "pending": ("·", "agcre.faint")}[state]
    t = Text()
    t.append(f"{icon[0]} ", style=icon[1])
    t.append(name, style="agcre.txt")
    t.append("  ")
    t.append_text(risk_pill(level))
    if duration:
        t.append(f"  {duration}", style="agcre.dim")
    if detail:
        t.append(f"\n   {detail}", style="agcre.dim")
    return t


# ---- target / background / gap block --------------------------------------
def scores_block(target: float, background: float, gap_history: list[float]) -> Text:
    gap = target - background
    t = Text()
    t.append("Target   MHB    ", style="agcre.dim")
    t.append_text(bar(target, style="agcre.bar.target"))
    t.append(f"  {target:.3f}\n", style="agcre.ok")
    t.append("Backgrnd 303×   ", style="agcre.dim")
    t.append_text(bar(background, style="agcre.bar.bg"))
    t.append(f"  {background:.3f}\n", style="agcre.bad")
    t.append("\nSpecificity gap ", style="agcre.txt")
    t.append(f"{'+' if gap >= 0 else ''}{gap:.3f}", style="agcre.accent2")
    if len(gap_history) > 1:
        t.append("\ngap ", style="agcre.dim")
        t.append_text(sparkline(gap_history))
    return t
