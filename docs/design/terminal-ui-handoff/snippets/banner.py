"""
AgenticCRE — startup banner (logo C: helix + wordmark)   (REFERENCE SNIPPET)
===========================================================================
Renders the chosen identity:
  • default  -> DNA helix motif + "aCRE" figlet wordmark, violet, with
               "agenticCRE" + tagline beneath.
  • --big    -> full "agenticCRE" block wordmark (60 cols).
  • --quiet  -> single-line mark (logo F).
  • fallback -> if the terminal can't render box-drawing glyphs, use the
               figlet wordmark alone (logo A).

The wordmark can be produced at runtime with `pyfiglet` (recommended — no
baked art to maintain) OR pasted from the baked strings below.
"""
from rich.console import Console, Group
from rich.text import Text
from rich.table import Table
from rich.align import Align

try:
    from .theme import C, THEME
except ImportError:                      # allow standalone run
    from theme import C, THEME

# ---- DNA helix motif (9 rows x 9 cols, verified monospace alignment) -------
HELIX = [
    "   ╭─╮   ",
    " A╱   ╲T ",
    "  │   │  ",
    " G╲   ╱C ",
    "   ╳╳╳   ",
    " C╱   ╲G ",
    "  │   │  ",
    " T╲   ╱A ",
    "   ╰─╯   ",
]

# ---- baked block wordmarks (fallback if you don't want a pyfiglet dep) -----
ACRE_FIGLET = r"""
 ███   ████ ████  █████
█   █ █     █   █ █
█   █ █     █   █ █
█████ █     ████  ████
█   █ █     █ █   █
█   █ █     █  █  █
█   █  ████ █   █ █████ """.strip("\n")

AGENTICCRE_FIGLET = r"""
 ███   ████ █████ █   █ █████ █████  ████  ████ ████  █████
█   █ █     █     ██  █   █     █   █     █     █   █ █
█   █ █     █     █ █ █   █     █   █     █     █   █ █
█████ █  ██ ████  █  ██   █     █   █     █     ████  ████
█   █ █   █ █     █   █   █     █   █     █     █ █   █
█   █ █   █ █     █   █   █     █   █     █     █  █  █
█   █  ████ █████ █   █   █   █████  ████  ████ █   █ █████ """.strip("\n")


def _wordmark(text: str, font: str = "ansi_shadow") -> str:
    """Prefer pyfiglet; fall back to baked block art."""
    try:
        from pyfiglet import Figlet
        return Figlet(font=font).renderText(text).rstrip("\n")
    except Exception:
        return ACRE_FIGLET if text.lower() in ("acre", "a c r e") else AGENTICCRE_FIGLET


def _colorize_helix() -> Text:
    """Color A/T/G/C inside the helix; everything else dim violet."""
    t = Text()
    for line in HELIX:
        for ch in line:
            if ch in "ATGC":
                t.append(ch, style=f"agcre.{ch}")
            else:
                t.append(ch, style="agcre.faint")
        t.append("\n")
    return t


def render_banner(console: Console, big: bool = False) -> None:
    word = AGENTICCRE_FIGLET if big else _wordmark("aCRE")
    word_txt = Text(word, style="agcre.accent")

    grid = Table.grid(padding=(0, 4))
    grid.add_column()  # helix
    grid.add_column()  # wordmark
    # vertically center the 7-row wordmark against the 9-row helix
    pad = Text("\n")  # one blank line top
    grid.add_row(_colorize_helix(), Group(pad, word_txt))

    sub = Text()
    sub.append("agentic", style="agcre.txt")
    sub.append("CRE", style="agcre.accent")
    sub.append("   ·   ", style="agcre.faint")
    sub.append("synthetic enhancer design", style="agcre.dim")

    console.print()
    console.print(grid)
    console.print(Align.left(sub))
    console.print()


def render_oneliner(console: Console, version: str = "0.1") -> None:
    """logo F — fast / scripted / --quiet startup."""
    t = Text()
    t.append("╴╴╴ ", style="agcre.faint")
    t.append("⌬", style="agcre.accent")
    t.append(" agentic", style="agcre.txt")
    t.append("CRE", style="agcre.accent")
    t.append(f" v{version} ", style="agcre.dim")
    t.append("· ready ", style="agcre.dim")
    t.append("●", style="agcre.ok")
    t.append(" ╴╴╴", style="agcre.faint")
    console.print(t)


if __name__ == "__main__":
    con = Console(theme=THEME)
    render_banner(con)
    render_oneliner(con)
    render_banner(con, big=True)
