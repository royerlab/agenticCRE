"""Tests for the mission-control dashboard streaming layout (Variation B).

Imports only ``rich`` + ``agenticcre.cli.dashboard`` / ``agenticcre.cli.theme``.
No GPU / grelu / API-key dependencies. Mirrors ``tests/unit/test_ism_viewer.py``.
"""

from rich.layout import Layout
from rich.panel import Panel

from agenticcre.cli.dashboard import (
    NARROW_THRESHOLD,
    RunState,
    bar,
    build_dashboard,
    panel,
    render_dashboard,
)
from agenticcre.cli.theme import make_console


# ── Fixtures ──────────────────────────────────────────────────────────

# Region names that build_dashboard() must expose (spec §4.4). These are
# load-bearing: StreamingUI + render_dashboard() address regions by name.
REGION_NAMES = [
    "goal",
    "status",
    "body",
    "left",
    "right",
    "reasoning",
    "tools",
    "tasks",
    "slurm",
    "scores",
    "ism",
    "seq",
    "mutlog",
    "footer",
]


def _populated_state() -> RunState:
    """A richly-populated RunState touching every panel path."""
    seq = "ATGCGATCGTAGCTAGCTAGGCTATCGATCGATCGTAGCTAGCATCGATCGTAGCTAGCTA"
    return RunState(
        goal="Design an MHB-specific synthetic enhancer at 16hpf",
        status="designing MHB enhancer @ 16hpf",
        reasoning="Resolving MHB target celltype…\nSelecting log_gap objective…",
        tools=[
            dict(name="mammalian_list_celltypes", risk="low", state="done",
                 detail="matched: midbrain-hindbrain boundary", duration="1.2s"),
            dict(name="decima_optimize", risk="high", state="running",
                 detail="100 iters · seed 42", duration="3m 4s"),
        ],
        tasks=[
            dict(label="resolve MHB target", state="done"),
            dict(label="optimize sequence", state="running"),
            dict(label="score + report", state="pending"),
        ],
        slurm=dict(job_id="25381638", partition="gpu:1", status="RUNNING",
                   elapsed="3m 04s"),
        target=0.74,
        background=0.32,
        gap_history=[0.05, 0.11, 0.19, 0.28, 0.35, 0.40, 0.42],
        sequence=seq,
        mutated_positions={3, 7, 12, 20, 41},
        current_pos=7,
        mutation_log=[
            dict(round=10, pos=3, old="A", new="G", delta=0.012),
            dict(round=11, pos=20, old="T", new="C", delta=-0.004),
            dict(round=12, pos=7, old="A", new="G", delta=0.021),
        ],
        turns=7,
        tokens="33k",
        cost="$0.21",
        model="claude-opus",
        done=False,
    )


def _export(state: RunState, *, width: int, no_color: bool = False,
            styles: bool = False) -> str:
    """Render a RunState to plain (or styled) text via a recording console."""
    # Generous height so vertically-stacked panels (e.g. the task list) are not
    # clipped by the default record-console height when asserting on content.
    console = make_console(no_color=no_color, record=True, width=width, height=40)
    console.print(render_dashboard(state, width=width))
    return console.export_text(styles=styles)


# ── build_dashboard region tree ───────────────────────────────────────

class TestBuildDashboard:
    def test_returns_layout(self):
        layout = build_dashboard()
        assert isinstance(layout, Layout)

    def test_exposes_every_named_region(self):
        """Every region in the shared contract is addressable by name."""
        layout = build_dashboard()
        for name in REGION_NAMES:
            # layout[name] raises KeyError if the region is missing.
            region = layout[name]
            assert isinstance(region, Layout)
            assert region.name == name

    def test_root_column_children(self):
        """Top-level split_column order: goal / status / body / ism / footer."""
        layout = build_dashboard()
        children = [child.name for child in layout.children]
        assert children == ["goal", "status", "body", "ism", "footer"]

    def test_body_row_children(self):
        layout = build_dashboard()
        children = [child.name for child in layout["body"].children]
        assert children == ["left", "right"]

    def test_left_column_children(self):
        layout = build_dashboard()
        children = [child.name for child in layout["left"].children]
        assert children == ["reasoning", "tools"]

    def test_right_column_children(self):
        layout = build_dashboard()
        children = [child.name for child in layout["right"].children]
        assert children == ["tasks", "slurm", "scores"]

    def test_ism_row_children(self):
        layout = build_dashboard()
        children = [child.name for child in layout["ism"].children]
        assert children == ["seq", "mutlog"]


# ── render_dashboard — empty & populated ──────────────────────────────

class TestRenderDashboard:
    def test_empty_state_renders_without_error(self):
        """An empty RunState renders (every panel is empty-safe)."""
        layout = render_dashboard(RunState(), width=120)
        assert isinstance(layout, Layout)
        text = _export(RunState(), width=120)
        assert text  # produced some output
        # empty-safe placeholders appear
        assert "waiting for reasoning" in text
        assert "no tool calls yet" in text
        assert "no sequence yet" in text

    def test_empty_state_all_regions_present(self):
        """render_dashboard on an empty state still returns all regions."""
        layout = render_dashboard(RunState(), width=120)
        for name in REGION_NAMES:
            assert layout[name].name == name

    def test_populated_state_returns_layout(self):
        state = _populated_state()
        layout = render_dashboard(state, width=120)
        assert isinstance(layout, Layout)

    def test_populated_state_renders_expected_bits(self):
        """Exported text contains a tool name, the model, and a base letter."""
        state = _populated_state()
        text = _export(state, width=120)
        # a tool name
        assert "decima_optimize" in text
        # the model string (footer)
        assert "claude-opus" in text
        # at least one DNA base letter from the sequence
        assert any(base in text for base in "ATGC")
        # status breadcrumb + a task label
        assert "MHB enhancer" in text
        assert "optimize sequence" in text

    def test_populated_state_shows_slurm_and_scores(self):
        state = _populated_state()
        text = _export(state, width=120)
        assert "25381638" in text  # slurm job id
        assert "0.740" in text     # target value formatted in scores block

    def test_goal_pinned_at_top(self):
        """The prompt/goal is rendered in the top goal region."""
        state = _populated_state()
        text = _export(state, width=140)
        assert "agenticCRE" in text
        assert "synthetic enhancer at 16hpf" in text
        # empty goal is safe (wordmark still shows)
        empty_text = _export(RunState(), width=140)
        assert "agenticCRE" in empty_text

    def test_explicit_gap_override(self):
        """RunState.gap overrides the target-background difference in Scores."""
        st = RunState(target=0.99, background=2.42, gap=1.70, gap_history=[0.1, 0.8, 1.7])
        text = _export(st, width=140)
        assert "+1.700" in text  # explicit objective shown, not the negative diff


# ── Width matrix ──────────────────────────────────────────────────────

class TestWidthMatrix:
    def test_render_at_threshold_width(self):
        """Dashboard is only invoked >= NARROW_THRESHOLD; width=100 succeeds."""
        assert NARROW_THRESHOLD == 100
        state = _populated_state()
        text = _export(state, width=100)
        assert text

    def test_render_at_wide_width(self):
        state = _populated_state()
        text = _export(state, width=140)
        assert text

    def test_render_empty_at_both_widths(self):
        for width in (100, 140):
            layout = render_dashboard(RunState(), width=width)
            assert isinstance(layout, Layout)
            text = _export(RunState(), width=width)
            assert text


# ── NO_COLOR path ─────────────────────────────────────────────────────

class TestNoColor:
    def test_no_color_emits_no_ansi_color(self):
        """no_color strips color from the ACTUAL terminal output (bold may remain).

        Note: export_text(styles=True) re-encodes the record buffer and keeps
        color regardless of no_color, so we assert against the real written
        output (force_terminal + no_color) instead.
        """
        import io

        buf = io.StringIO()
        console = make_console(no_color=True, file=buf, force_terminal=True, width=120)
        console.print(render_dashboard(_populated_state(), width=120))
        out = buf.getvalue()
        assert "\x1b[38" not in out  # no foreground color
        assert "\x1b[48" not in out  # no background color

    def test_no_color_still_renders_content(self):
        """Glyph/text differentiation survives when color is disabled."""
        state = _populated_state()
        text = _export(state, width=120, no_color=True)
        assert "decima_optimize" in text
        assert "claude-opus" in text


# ── panel() helper ────────────────────────────────────────────────────

class TestPanel:
    def test_returns_panel_with_title(self):
        p = panel(Panel.fit("x") if False else "body-content", "My Title")
        assert isinstance(p, Panel)
        # title is wrapped in the agcre.title markup by the helper
        assert "My Title" in str(p.title)

    def test_accent_and_ok_variants_return_panels(self):
        base = panel("x", "Base")
        accent = panel("x", "Accent", accent=True)
        ok = panel("x", "Ok", ok=True)
        for p in (base, accent, ok):
            assert isinstance(p, Panel)
        # border styles differ across variants
        assert base.border_style == "agcre.border"
        assert accent.border_style == "agcre.border.accent"
        assert ok.border_style == "agcre.border.ok"

    def test_ok_takes_precedence_over_accent(self):
        p = panel("x", "Both", accent=True, ok=True)
        assert p.border_style == "agcre.border.ok"


# ── bar() helper ──────────────────────────────────────────────────────

class TestBar:
    def test_fill_clamps_within_width(self):
        """Fill count stays within [0, width] for out-of-range values."""
        for value in (-5.0, 0.0, 0.5, 1.0, 3.0):
            width = 22
            t = bar(value, width=width)
            fill = t.plain.count("█")
            empty = t.plain.count("░")
            assert 0 <= fill <= width
            assert fill + empty == width

    def test_zero_value_no_fill(self):
        t = bar(0.0, width=10)
        assert t.plain.count("█") == 0
        assert t.plain.count("░") == 10

    def test_full_value_all_fill(self):
        t = bar(1.0, width=10)
        assert t.plain.count("█") == 10
        assert t.plain.count("░") == 0

    def test_invalid_value_defaults_to_zero(self):
        t = bar("not-a-number", width=8)  # type: ignore[arg-type]
        assert t.plain.count("█") == 0
        assert t.plain.count("░") == 8
