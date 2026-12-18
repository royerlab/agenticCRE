"""AgenticCRE terminal identity. Design A uses the original seven-row bitmap."""

from typing import Optional

from rich.console import Console
from rich.text import Text

# Preserve the five-cell glyphs from the prototype without a font dependency.
# Keep the words separate so their colors and spacing never depend on markup.
_WORDMARK = (
    (" ███   ████ █████ █   █ █████ █████  ████", " ████ ████  █████"),
    ("█   █ █     █     ██  █   █     █   █    ", "█     █   █ █"),
    ("█   █ █     █     █ █ █   █     █   █    ", "█     █   █ █"),
    ("█████ █  ██ ████  █  ██   █     █   █    ", "█     ████  ████"),
    ("█   █ █   █ █     █   █   █     █   █    ", "█     █ █   █"),
    ("█   █ █   █ █     █   █   █     █   █    ", "█     █  █  █"),
    ("█   █  ████ █████ █   █   █   █████  ████", " ████ █   █ █████"),
)
_GAP = "   "
_WIDTH = max(len(left) + len(_GAP) + len(right) for left, right in _WORDMARK)


def supports_startup_glyphs(console: Console) -> bool:
    """Check the destination stream before rendering the wordmark and guide."""
    try:
        "█⌬·".encode(console.encoding)
    except (UnicodeEncodeError, LookupError):
        return False
    return True


def render_banner(console: Console) -> None:
    """Center the two-tone AGENTIC CRE as a block to keep the columns aligned."""
    if console.width < _WIDTH:
        render_oneliner(console)
        return
    margin = " " * ((console.width - _WIDTH) // 2)
    use_blocks = supports_startup_glyphs(console)
    for left, right in _WORDMARK:
        if not use_blocks:
            left, right = left.replace("█", "#"), right.replace("█", "#")
        console.print(Text.assemble(margin, (left, "agcre.txt"), _GAP, (right, "agcre.accent")))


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
    mark = Text.assemble(("agentic", "bold"), ("CRE", "agcre.accent"))
    if console.width >= 24:
        prefix = "⌬ " if supports_startup_glyphs(console) else ""
        mark = Text.assemble((prefix, "agcre.accent"), mark, (f" v{version}", "agcre.dim"))
    console.print(mark, no_wrap=True)


def print_startup_banner(
    console: Console,
    *,
    quiet: bool = False,
    big: bool = False,
    no_fancy: bool = False,
) -> None:
    """Use the compact mark for quiet or piped output unless explicitly expanded.

    The default wordmark is also the original no_fancy variant (logo A).
    """
    if quiet or (not console.is_terminal and not big and not no_fancy):
        render_oneliner(console)
    else:
        render_banner(console)


if __name__ == "__main__":
    from agenticcre.cli.theme import make_console

    print_startup_banner(make_console(), big=True)
