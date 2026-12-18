"""The first screen and the short, offline-safe command guide."""

from rich.console import Console
from rich.table import Table
from rich.text import Text

from .banner import render_oneliner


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
    if help_page:
        render_oneliner(console)
        console.print(Text("Usage: agenticcre [OPTIONS] COMMAND [ARGS]..."))
    console.print()
    console.print("OFFLINE  ·  No login or model charges", style="agcre.label")
    offline = [
        ("agenticcre replay", "Watch a bundled recording"),
        ("agenticcre design --demo -i", "Choose a recording and speed"),
    ]
    if help_page:
        offline.append(("agenticcre replay SESSION_DIR", "Play a saved session"))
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
                ("-h, --help", "Show this guide"),
            ],
        )
        console.print()
    more = "agenticcre COMMAND --help" if help_page else "agenticcre --help"
    console.print(
        Text.assemble(
            (more, "agcre.accent2"),
            ("   ·   ", "agcre.dim"),
            ("agenticcre --help-all", "agcre.accent2"),
            "  All commands",
        )
    )
