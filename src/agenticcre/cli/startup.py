"""The first screen and the short, offline-safe command guide."""

from rich.console import Console
from rich.table import Table
from rich.text import Text

from .banner import supports_startup_glyphs


def _rows(console: Console, rows: list[tuple[str, str]]) -> None:
    """Keep examples copyable when a description would crowd the command."""
    if console.width < 76:
        for command, note in rows:
            console.print(Text(command, style="agcre.accent"))
            console.print(Text("  " + note))
        return
    grid = Table.grid(padding=(0, 3))
    grid.add_column(style="agcre.accent", no_wrap=True, width=29)
    grid.add_column()
    for command, note in rows:
        grid.add_row(Text(command), Text(note))
    console.print(grid)


def print_guide(console: Console, *, help_page: bool = False) -> None:
    separator = "·" if supports_startup_glyphs(console) else "-"
    if help_page:
        console.print(Text("Usage: agenticcre [OPTIONS] COMMAND [ARGS]..."))
    else:
        console.print()
    console.print(f"OFFLINE  {separator}  No login or model charges", style="agcre.label")
    offline = [
        ("agenticcre replay", "Watch a bundled recording"),
        ("agenticcre design --demo -i", "Choose a recording and speed"),
    ]
    _rows(console, offline)
    console.print()
    console.print("LIVE", style="agcre.label")
    _rows(
        console,
        [
            ("agenticcre auth status", "Check the active account"),
            ("agenticcre stream", "Live chat (charges may apply)"),
        ],
    )
    console.print()
    if help_page:
        console.print("OPTIONS", style="agcre.label")
        _rows(
            console,
            [
                ("--layout", "auto (default), adaptive, dashboard or calm"),
                ("--quiet / --big", "Compact or full wordmark"),
                ("--no-color", "Disable color (also honors NO_COLOR)"),
                ("-V, --version", "Print the installed version"),
            ],
        )
        console.print()
    more = Text("agenticcre COMMAND --help" if help_page else "agenticcre --help", style="agcre.accent2")
    reference = Text.assemble(("agenticcre --help-all", "agcre.accent2"), "  All commands")
    footer = Text.assemble(more, (f"   {separator}   ", "agcre.dim"), reference)
    if footer.cell_len > console.width:
        console.print(more)
        console.print(reference)
    else:
        console.print(footer)
