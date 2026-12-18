"""Check the terminal wordmark against the original two-tone Design A."""

from io import StringIO

import pytest
from rich.cells import cell_len
from rich.console import Console

from agenticcre.cli.banner import print_startup_banner, render_oneliner
from agenticcre.cli.theme import THEME

# Visible rows from the design, including the three-cell word space.
EXPECTED = [
    " ███   ████ █████ █   █ █████ █████  ████    ████ ████  █████",
    "█   █ █     █     ██  █   █     █   █       █     █   █ █",
    "█   █ █     █     █ █ █   █     █   █       █     █   █ █",
    "█████ █  ██ ████  █  ██   █     █   █       █     ████  ████",
    "█   █ █   █ █     █   █   █     █   █       █     █ █   █",
    "█   █ █   █ █     █   █   █     █   █       █     █  █  █",
    "█   █  ████ █████ █   █   █   █████  ████    ████ █   █ █████",
]


def _console(width=80, terminal=True):
    return Console(file=StringIO(), record=True, width=width, height=24, theme=THEME, force_terminal=terminal)


@pytest.mark.parametrize("width", [61, 62, 80, 100, 120, 140])
def test_design_a_is_centered_as_one_block(width):
    console = _console(width)
    print_startup_banner(console)
    rows = console.export_text().splitlines()
    margin = " " * ((width - 61) // 2)
    assert rows == [margin + line for line in EXPECTED]
    assert max(map(cell_len, rows)) <= width


def test_design_a_splits_the_colors_between_words():
    console = _console(61)
    print_startup_banner(console)
    html = console.export_html(inline_styles=True)
    left = html.index("#e8e3f5")
    right = html.index("#9d7bff", left)
    assert EXPECTED[0][:41] in html[left:right]
    assert EXPECTED[0][44:] in html[right:]


@pytest.mark.parametrize("width", [12, 24, 40, 60])
@pytest.mark.parametrize("big", [True, False])
def test_narrow_mark_never_wraps(width, big):
    console = _console(width)
    print_startup_banner(console, big=big)
    line, = console.export_text().splitlines()
    assert "agenticCRE" in line
    assert cell_len(line) <= width


@pytest.mark.parametrize("flags", [{"big": True}, {"no_fancy": True}])
def test_explicit_wordmark_works_in_a_pipe(flags):
    console = _console(61, terminal=False)
    print_startup_banner(console, **flags)
    assert console.export_text().splitlines() == EXPECTED


@pytest.mark.parametrize("flags", [{}, {"big": True}, {"no_fancy": True}])
def test_quiet_wins_over_explicit_wordmark(flags):
    console = _console()
    print_startup_banner(console, quiet=True, **flags)
    line, = console.export_text().splitlines()
    assert "⌬ agenticCRE" in line


def test_render_oneliner_version_passthrough():
    console = _console()
    render_oneliner(console, version="9.9")
    assert "agenticCRE v9.9" in console.export_text()
