"""Tests for the shared CLI theme (Phase 1 — shared identity).

Only requires ``rich`` (a core dependency); no GPU / grelu / torch imports,
so these run under ``TEST_MODE=fast`` and in plain-pip CI.
"""

import pytest
from rich.console import Console
from rich.style import Style

from agenticcre.cli.theme import C, THEME, make_console


# ── THEME style-name coverage ─────────────────────────────────────────

# A representative set spanning every category the theme defines:
# generic accents, titles/labels, risk tiers, DNA bases, the mutated-base
# style, panel borders, score bars, the sparkline, and the footer states.
EXPECTED_STYLES = [
    "agcre.accent",
    "agcre.title",
    "agcre.risk.high",
    "agcre.risk.med",
    "agcre.risk.low",
    "agcre.A",
    "agcre.T",
    "agcre.G",
    "agcre.C",
    "agcre.mut",
    "agcre.border",
    "agcre.border.accent",
    "agcre.border.ok",
    "agcre.bar.target",
    "agcre.spark",
    "agcre.foot.live",
    "agcre.foot.done",
]


class TestThemeStyles:
    def test_theme_is_a_rich_theme(self):
        from rich.theme import Theme

        assert isinstance(THEME, Theme)

    @pytest.mark.parametrize("name", EXPECTED_STYLES)
    def test_expected_style_resolves(self, name):
        """Every expected agcre.* style name is present and resolves."""
        assert name in THEME.styles
        style = THEME.styles[name]
        # Each entry resolves to a usable rich Style object.
        assert isinstance(style, Style)

    def test_all_theme_keys_namespaced(self):
        """Every style WE add (beyond Rich's inherited defaults) is agcre.*-namespaced.

        THEME inherits Rich's DEFAULT_STYLES (inherit=True) so that bare styles
        like 'dim'/'bold'/'repr.*' still resolve; our own additions must all be
        under the agcre.* namespace.
        """
        from rich.default_styles import DEFAULT_STYLES

        custom = set(THEME.styles) - set(DEFAULT_STYLES)
        assert custom, "theme added no custom styles"
        for name in custom:
            assert name.startswith("agcre."), name

    def test_risk_tiers_distinct(self):
        """HIGH / MED / LOW risk styles map to different colors."""
        high = THEME.styles["agcre.risk.high"].color
        med = THEME.styles["agcre.risk.med"].color
        low = THEME.styles["agcre.risk.low"].color
        triplet = {c.name for c in (high, med, low) if c is not None}
        assert len(triplet) == 3

    def test_dna_base_styles_distinct(self):
        """The four DNA-base styles map to four different colors."""
        colors = {THEME.styles[f"agcre.{b}"].color.name for b in "ATGC"}
        assert len(colors) == 4


# ── C — locked palette hexes ──────────────────────────────────────────

class TestPaletteHexes:
    def test_accent_hex(self):
        assert C["acc"] == "#9d7bff"

    def test_dna_base_hexes(self):
        """DNA base hexes are locked (sequence legibility across palettes)."""
        assert C["A"] == "#ef5a60"  # red
        assert C["T"] == "#57c873"  # green
        assert C["G"] == "#e6a94b"  # yellow/amber
        assert C["C"] == "#5b8def"  # blue

    def test_accent_threads_into_theme(self):
        """agcre.accent / agcre.title carry the locked accent hex."""
        for name in ("agcre.accent", "agcre.title"):
            style = THEME.styles[name]
            assert style.color is not None
            assert style.color.triplet.hex.lower() == C["acc"].lower()

    def test_dna_hexes_thread_into_theme(self):
        """agcre.A/T/G/C carry the locked DNA-base hexes."""
        for base in "ATGC":
            style = THEME.styles[f"agcre.{base}"]
            assert style.color is not None
            assert style.color.triplet.hex.lower() == C[base].lower()


# ── make_console factory ──────────────────────────────────────────────

class TestMakeConsole:
    def test_returns_themed_console(self):
        console = make_console()
        assert isinstance(console, Console)
        # The shared theme is attached: agcre.* styles resolve on it.
        for name in EXPECTED_STYLES:
            assert console.get_style(name) is not None

    def test_no_color_flag_sets_no_color(self):
        console = make_console(no_color=True)
        assert console.no_color is True

    def test_no_color_disables_color(self):
        """no_color strips color from the ACTUAL terminal output (bold/italic
        attributes may remain — NO_COLOR concerns color, not all styling).

        We assert against the real written output: export_text(styles=True)
        re-encodes the record buffer and keeps color regardless of no_color.
        """
        import io

        buf = io.StringIO()
        console = make_console(no_color=True, file=buf, force_terminal=True, width=80)
        console.print("[agcre.accent]hello[/] [agcre.risk.high]HIGH[/]")
        out = buf.getvalue()
        assert "\x1b[38" not in out  # no foreground color
        assert "\x1b[48" not in out  # no background color
        assert "hello" in out
        assert "HIGH" in out

    def test_color_path_can_emit_ansi(self):
        """Sanity check: with color enabled the styled output carries ANSI."""
        console = make_console(record=True, width=80, force_terminal=True)
        console.print("[agcre.accent]hello[/]")
        exported = console.export_text(styles=True)
        assert "\x1b[" in exported

    def test_forwards_kwargs(self):
        console = make_console(width=123)
        assert console.width == 123

    def test_falsy_no_color_leaves_autodetect(self, monkeypatch):
        """no_color=None does not override Rich's environment autodetection."""
        monkeypatch.delenv("NO_COLOR", raising=False)
        console = make_console(no_color=None, force_terminal=True)
        assert console.no_color is False
