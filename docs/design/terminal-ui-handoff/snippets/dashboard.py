"""
AgenticCRE — Dashboard streaming layout (Variation B)   (REFERENCE SNIPPET)
==========================================================================
"Mission control": reasoning, tool stream, task plan, SLURM, scores, and the
live ISM optimizer all visible at once, driven by rich.live.Live.

This shows the LAYOUT TREE and the update contract. Wire the .update() calls
to your real stream bridge (cli/stream.py) — see README §7 for the data map.

Layout tree
-----------
root
├─ status     (size 1)            slim run status / breadcrumb (banner only at t=0)
├─ body       (ratio 1)
│  ├─ left    (ratio 2)
│  │  ├─ reasoning  (ratio 1)     extended thinking, streamed
│  │  └─ tools      (ratio 1)     tool calls + risk tiers
│  └─ right   (ratio 1)
│     ├─ tasks      (ratio 2)     task-plan checklist
│     ├─ slurm      (size 5)      compute job status / queue
│     └─ scores     (ratio 2)     target/bg bars + gap sparkline
├─ ism        (size 12)          FULL WIDTH: sequence | mutation log
└─ footer     (size 1)           turns · tokens · cost · model
"""
from rich.console import Console
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.text import Text
from rich import box

try:
    from .theme import THEME
except ImportError:
    from theme import THEME


def build_dashboard() -> Layout:
    root = Layout(name="root")
    root.split_column(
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


def panel(renderable, title: str, *, accent: bool = False, ok: bool = False) -> Panel:
    border = "agcre.border.ok" if ok else "agcre.border.accent" if accent else "agcre.border"
    return Panel(renderable, title=f"[agcre.title]{title}[/]", title_align="left",
                 border_style=border, box=box.ROUNDED, padding=(0, 1))


# ---- responsive degradation -----------------------------------------------
# If console.size.width < 100  -> collapse to the "adaptive" single-column log
# (scrolling transcript + a pinned ISM strip). Keep the dashboard for >= 100 cols.
NARROW_THRESHOLD = 100


def run_demo():
    """Minimal smoke test with placeholder content."""
    console = Console(theme=THEME)
    layout = build_dashboard()
    layout["status"].update(Text("⠿ live · designing MHB enhancer @ 16hpf", style="agcre.foot.live"))
    layout["reasoning"].update(panel(Text("…thinking…", style="agcre.reason"), "Reasoning", accent=True))
    layout["tools"].update(panel(Text("decima_optimize  HIGH", style="agcre.txt"), "Tool calls"))
    layout["tasks"].update(panel(Text("✓ resolve MHB\n⠿ optimize", style="agcre.txt"), "Task plan"))
    layout["slurm"].update(panel(Text("job 25381638 · gpu:1 · running", style="agcre.info"), "Compute"))
    layout["scores"].update(panel(Text("gap +0.42", style="agcre.accent2"), "Scores", ok=True))
    layout["seq"].update(panel(Text("ATGC…", style="agcre.txt"), "ISM optimization", accent=True))
    layout["mutlog"].update(panel(Text("R12 pos 7 A→G +0.01", style="agcre.dim"), "Mutation log"))
    layout["footer"].update(Text("turns 7 · 33k tok · $0.21 · claude-opus", style="agcre.dim"))

    with Live(layout, console=console, refresh_per_second=8, screen=False):
        import time; time.sleep(3)


if __name__ == "__main__":
    run_demo()
