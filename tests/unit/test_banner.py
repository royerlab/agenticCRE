"""Tests for the startup banner (Phase 1 — shared identity).

Only requires ``rich`` (a core dependency); no GPU / grelu / torch imports,
so these run under ``TEST_MODE=fast`` and in plain-pip CI.
"""

import pytest
from rich.cells import cell_len
from rich.console import Console

from agenticcre.cli.banner import (
    ACRE_FIGLET,
    AGENTICCRE_FIGLET,
    HELIX,
    print_startup_banner,
    render_banner,
    render_oneliner,
)
from agenticcre.cli.theme import THEME


def _recording_console() -> Console:
    """A wide recording console with the shared theme attached."""
    return Console(record=True, width=120, theme=THEME)


# ── render functions run without raising ──────────────────────────────

class TestRenderRunsClean:
    def test_render_banner_default(self):
        console = _recording_console()
        render_banner(console)
        out = console.export_text()
        # Wordmark + tagline both reference CRE.
        assert "CRE" in out
        assert "agenticCRE" in out

    def test_render_banner_big(self):
        console = _recording_console()
        render_banner(console, big=True)
        out = console.export_text()
        assert "CRE" in out
        assert "agenticCRE" in out

    def test_render_oneliner(self):
        console = _recording_console()
        render_oneliner(console)
        out = console.export_text()
        assert "CRE" in out
        assert "agenticCRE" in out

    def test_render_oneliner_version_passthrough(self):
        console = _recording_console()
        render_oneliner(console, version="9.9")
        out = console.export_text()
        assert "9.9" in out

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"quiet": True},
            {"quiet": False, "no_fancy": True},
            {"quiet": False, "no_fancy": True, "big": True},
            {"quiet": False, "no_fancy": False},
            {"quiet": False, "no_fancy": False, "big": True},
        ],
    )
    def test_print_startup_banner_variants(self, kwargs):
        console = _recording_console()
        print_startup_banner(console, **kwargs)
        out = console.export_text()
        assert "CRE" in out

    def test_quiet_takes_precedence_over_no_fancy(self):
        """quiet > no_fancy: quiet path renders the one-liner glyph."""
        console = _recording_console()
        print_startup_banner(console, quiet=True, no_fancy=True)
        out = console.export_text()
        # The one-liner uses the ⌬ mark; the figlet fallback does not.
        assert "⌬" in out


# ── baked-art line-width consistency ──────────────────────────────────

class TestBakedArtWidths:
    def test_helix_rows_equal_width(self):
        """Every HELIX row has identical display width (monospace block)."""
        widths = {cell_len(line) for line in HELIX}
        assert len(widths) == 1, f"ragged HELIX widths: {widths}"

    def test_helix_is_nine_rows(self):
        assert len(HELIX) == 9

    @pytest.mark.parametrize(
        "name,block",
        [("ACRE_FIGLET", ACRE_FIGLET), ("AGENTICCRE_FIGLET", AGENTICCRE_FIGLET)],
    )
    def test_figlet_rows_equal_width(self, name, block):
        """Each wordmark is a true rectangle: every glyph row shares one
        display width (banner._rectangle right-pads rows uniformly)."""
        rows = block.split("\n")
        assert len(rows) > 1
        widths = {cell_len(row) for row in rows}
        assert len(widths) == 1, f"ragged {name} widths: {widths}"

    def test_acre_is_seven_rows(self):
        assert len(ACRE_FIGLET.split("\n")) == 7

    def test_agenticcre_is_seven_rows(self):
        assert len(AGENTICCRE_FIGLET.split("\n")) == 7
