"""
AgenticCRE — startup banner (logo C: helix + wordmark).

Renders the chosen identity:
  • default  -> DNA helix beside a two-tone agenticCRE wordmark.
  • big      -> full "agenticCRE" block wordmark.
  • quiet    -> single-line mark (logo F).
  • no_fancy -> figlet wordmark alone (logo A), no box-drawing glyphs.

Baked ASCII art only — there is no ``pyfiglet`` dependency. The verified
block-font wordmarks and the DNA helix motif are stored as module constants.
"""
from typing import Optional

from rich.console import Console
from rich.text import Text
from rich.table import Table

try:
    from .theme import C, THEME
except ImportError:                      # allow standalone run
    from theme import C, THEME

# ---- DNA helix motif (9 rows x 8 cols, verified monospace alignment) -------
HELIX = [
    "  ╭──╮  ",
    "A─┤  ├─T",
    "  ╰╮╭╯  ",
    "G══╳╳══C",
    "  ╭╯╰╮  ",
    "C─┤  ├─G",
    "  ╰╮╭╯  ",
    "T══╳╳══A",
    "  ╭╯╰╮  ",
]

# ---- baked block wordmarks (no pyfiglet dependency) ------------------------
def _rectangle(art: str) -> str:
    """Right-pad every row to a uniform width so the block is a true rectangle
    (keeps the wordmark aligned beside the helix and renders cleanly)."""
    rows = [r.rstrip() for r in art.split("\n")]
    width = max(len(r) for r in rows)
    return "\n".join(r.ljust(width) for r in rows)


ACRE_FIGLET = _rectangle(r"""
 ███   ████ ████  █████
█   █ █     █   █ █
█   █ █     █   █ █
█████ █     ████  ████
█   █ █     █ █   █
█   █ █     █  █  █
█   █  ████ █   █ █████ """.strip("\n"))

AGENTICCRE_FIGLET = _rectangle(r"""
 ███   ████ █████ █   █ █████ █████  ████  ████ ████  █████
█   █ █     █     ██  █   █     █   █     █     █   █ █
█   █ █     █     █ █ █   █     █   █     █     █   █ █
█████ █  ██ ████  █  ██   █     █   █     █     ████  ████
█   █ █   █ █     █   █   █     █   █     █     █ █   █
█   █ █   █ █     █   █   █     █   █     █     █  █  █
█   █  ████ █████ █   █   █   █████  ████  ████ █   █ █████ """.strip("\n"))


def _colorize_helix() -> Text:
    """Color A/T/G/C inside the helix; everything else dim violet."""
    t = Text()
    for i, line in enumerate(HELIX):
        if i:
            t.append("\n")
        for ch in line:
            t.append(ch, style=f"agcre.{ch}" if ch in "ATGC" else "agcre.dim")
    return t


def _wordmark() -> Text:
    return Text.assemble(("agentic", "bold"), ("CRE", "agcre.accent"))


def render_banner(console: Console, big: bool = False) -> None:
    """Logo C. Keep the two halves aligned even on a small terminal."""
    if console.width < 40:
        render_oneliner(console)
        return
    word = _wordmark()
    if big and console.width >= 74:
        word = Text()
        for row in AGENTICCRE_FIGLET.splitlines():
            word.append(row[:42], style="bold")
            word.append(row[42:] + "\n", style="agcre.accent")
        word.append_text(_wordmark())
        word.append("   ·   ", style="agcre.dim")
    else:
        word.append("\n")
    word.append("SYNTHETIC ENHANCER DESIGN", style="agcre.dim")
    grid = Table.grid(padding=(0, 4))
    grid.add_column(no_wrap=True)
    grid.add_column(vertical="middle")
    grid.add_row(_colorize_helix(), word)
    console.print()
    console.print(grid, justify="center")


def render_oneliner(console: Console, version: Optional[str] = None) -> None:
    """Logo F — fast / scripted / quiet startup.

    Args:
        console: themed Rich console to print to.
        version: version string to display. Resolved from the installed
            package metadata when omitted. Resolution happens in the body,
            not in the signature default: a default is evaluated once at
            import, so an in-place reinstall would leave a stale string
            behind for the life of the process.
    """
    if version is None:
        from agenticcre import __version__

        version = __version__
    t = Text()
    t.append("╴╴╴ ", style="agcre.faint")
    t.append("⌬", style="agcre.accent")
    t.append(" ")
    t.append_text(_wordmark())
    t.append(f" v{version} ", style="agcre.dim")
    if console.width >= 40:
        t.append("· ready ", style="agcre.dim")
        t.append("● ", style="agcre.ok")
        t.append("╴╴╴", style="agcre.faint")
    console.print(t)


def print_startup_banner(
    console: Console,
    *,
    quiet: bool = False,
    big: bool = False,
    no_fancy: bool = False,
) -> None:
    """Dispatch to the appropriate banner variant.

    Args:
        console: themed Rich console to print to.
        quiet: render the single-line mark (logo F).
        big: render the full ``agenticCRE`` wordmark (logo C, big).
        no_fancy: render the figlet wordmark alone (logo A) — no
            box-drawing glyphs, for terminals that can't render them.

    Precedence: ``quiet`` > ``no_fancy`` > ``render_banner``.
    """
    if quiet or (not console.is_terminal and not big and not no_fancy):
        render_oneliner(console)
        return
    if no_fancy:
        # logo A — wordmark alone + bracketed tagline, no box-drawing glyphs.
        word = AGENTICCRE_FIGLET if big else ACRE_FIGLET
        tagline = Text()
        tagline.append("[ agenticCRE · synthetic enhancer design ]", style="agcre.dim")
        console.print()
        console.print(Text(word, style="agcre.accent"))
        console.print(tagline)
        console.print()
        return
    render_banner(console, big=big)


if __name__ == "__main__":
    con = Console(theme=THEME)
    render_banner(con)
    render_oneliner(con)
    render_banner(con, big=True)
    print_startup_banner(con, no_fancy=True)
