"""Tests for multi-seed ISM viewer support.

Covers:
- ISMViewer compact/label/timeout params
- ISMViewer.render_compact() output
- StreamingUI multi-viewer state management
- StreamingUI._check_for_ism_csv() for both single and multi-seed results
"""

import csv
import json
import os
import tempfile
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from agenticcre.cli.ism_viewer import ISMViewer, ISMState


# ── Helpers ──────────────────────────────────────────────────────────────


SAMPLE_SEQUENCE = "A" * 200


def _write_csv(path: str, n: int = 5):
    """Write n ISM rounds to path."""
    fieldnames = [
        "Round", "Position", "Base", "Specificity",
        "Target_Mean", "Background_Mean", "Current_Element",
        "Time_Elapsed", "Convergence_Status",
    ]
    seq = list(SAMPLE_SEQUENCE)
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for i in range(n):
            pos = i * 10
            seq[pos] = "T" if seq[pos] != "T" else "G"
            writer.writerow({
                "Round": i + 1,
                "Position": pos,
                "Base": seq[pos],
                "Specificity": 0.1 * (i + 1),
                "Target_Mean": 0.5 + 0.05 * i,
                "Background_Mean": 0.3,
                "Current_Element": "".join(seq),
                "Time_Elapsed": str(10 * (i + 1)),
                "Convergence_Status": "continuing",
            })


# ── ISMViewer params ──────────────────────────────────────────────────────


def test_ism_viewer_default_params():
    """New parameters have sensible defaults."""
    viewer = ISMViewer("/tmp/nonexistent.csv")
    assert viewer.label == ""
    assert viewer.compact is False
    assert viewer.initial_timeout == 300.0
    assert viewer.stale_timeout == 60.0


def test_ism_viewer_label_param():
    viewer = ISMViewer("/tmp/nonexistent.csv", label="Seed 0")
    assert viewer.label == "Seed 0"


def test_ism_viewer_compact_param():
    viewer = ISMViewer("/tmp/nonexistent.csv", compact=True)
    assert viewer.compact is True


def test_ism_viewer_timeout_params():
    viewer = ISMViewer("/tmp/nonexistent.csv", initial_timeout=120.0, stale_timeout=30.0)
    assert viewer.initial_timeout == 120.0
    assert viewer.stale_timeout == 30.0


# ── render_compact ────────────────────────────────────────────────────────


def test_render_compact_no_data():
    """render_compact with no rounds shows waiting message."""
    from rich.panel import Panel

    viewer = ISMViewer("/tmp/nonexistent.csv", label="Seed 2")
    panel = viewer.render_compact()
    assert isinstance(panel, Panel)
    # Title contains label
    assert "Seed 2" in str(panel.title)


def test_render_compact_with_data():
    """render_compact with rounds includes round number and specificity."""
    from rich.panel import Panel

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
        path = f.name

    try:
        _write_csv(path, n=5)
        viewer = ISMViewer(path, label="Seed 1")
        viewer.poll_once()
        assert len(viewer.state.rounds) == 5

        panel = viewer.render_compact()
        assert isinstance(panel, Panel)
        # Should have round number in title
        assert "R5" in str(panel.title)
    finally:
        os.unlink(path)


def test_render_compact_label_in_title():
    """render_compact title contains the viewer label."""
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
        path = f.name
    try:
        _write_csv(path, n=3)
        viewer = ISMViewer(path, label="MySeed")
        viewer.poll_once()
        panel = viewer.render_compact()
        assert "MySeed" in str(panel.title)
    finally:
        os.unlink(path)


def test_render_full_includes_label_when_set():
    """render() includes label in header text when label is set."""
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
        path = f.name
    try:
        _write_csv(path, n=3)
        viewer = ISMViewer(path, label="Lead")
        viewer.poll_once()
        group = viewer.render()
        # Render to string and check label appears
        from agenticcre.cli.theme import make_console
        import io
        buf = io.StringIO()
        # Renderables now reference the shared agcre.* theme styles, which only
        # resolve on a themed console (every production print path uses make_console).
        console = make_console(no_color=True, file=buf, width=200)
        console.print(group)
        output = buf.getvalue()
        assert "Lead" in output
    finally:
        os.unlink(path)


# ── StreamingUI multi-viewer state ────────────────────────────────────────


class _MockToolResultBlock:
    """Minimal mock for ToolResultBlock."""
    def __init__(self, content: str, tool_use_id: str = "abc"):
        self.content = content
        self.tool_use_id = tool_use_id
        self.is_error = False


class _MockAssistantMessage:
    """Minimal mock for AssistantMessage."""
    def __init__(self, *blocks):
        self.content = list(blocks)


def _make_streaming_ui():
    """Create StreamingUI without importing claude_agent_sdk for the query."""
    from agenticcre.cli.stream import StreamingUI
    return StreamingUI(show_reasoning=False, interactive=False)


def test_streaming_ui_initial_state():
    """StreamingUI starts with empty viewer dict."""
    ui = _make_streaming_ui()
    assert ui._ism_viewers == {}
    assert ui._ism_lead_label is None


def test_check_for_ism_csv_single_seed():
    """Single decima_optimize result creates one 'ISM' viewer."""
    ui = _make_streaming_ui()

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
        path = f.name
    try:
        result_json = json.dumps({"output_csv": path, "final_score": 0.5})
        block = _MockToolResultBlock(content=result_json)

        with (
            patch("claude_agent_sdk.AssistantMessage", _MockAssistantMessage),
            patch("claude_agent_sdk.ToolResultBlock", _MockToolResultBlock),
        ):
            msg = _MockAssistantMessage(block)
            ui._check_for_ism_csv(msg)

        assert "ISM" in ui._ism_viewers
        assert len(ui._ism_viewers) == 1
        assert ui._ism_viewers["ISM"].csv_path == path
        assert ui._ism_lead_label == "ISM"
    finally:
        os.unlink(path)


def test_check_for_ism_csv_multi_seed():
    """Multi-seed result creates N 'Seed N' viewers."""
    ui = _make_streaming_ui()

    with (
        tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f0,
        tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f1,
        tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f2,
    ):
        p0, p1, p2 = f0.name, f1.name, f2.name

    try:
        result_json = json.dumps({
            "csv_paths": [p0, p1, p2],
            "n_seeds": 3,
            "target_celltype": "myotome",
        })
        block = _MockToolResultBlock(content=result_json)

        with (
            patch("claude_agent_sdk.AssistantMessage", _MockAssistantMessage),
            patch("claude_agent_sdk.ToolResultBlock", _MockToolResultBlock),
        ):
            msg = _MockAssistantMessage(block)
            ui._check_for_ism_csv(msg)

        assert len(ui._ism_viewers) == 3
        assert "Seed 0" in ui._ism_viewers
        assert "Seed 1" in ui._ism_viewers
        assert "Seed 2" in ui._ism_viewers
        assert ui._ism_viewers["Seed 0"].csv_path == p0
        assert ui._ism_viewers["Seed 1"].csv_path == p1
        assert ui._ism_viewers["Seed 2"].csv_path == p2
        # All seeds start in compact mode
        for viewer in ui._ism_viewers.values():
            assert viewer.compact is True
    finally:
        for p in (p0, p1, p2):
            os.unlink(p)


def test_check_for_ism_csv_no_duplicate():
    """Calling _check_for_ism_csv twice does not add duplicate viewers."""
    ui = _make_streaming_ui()

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
        path = f.name
    try:
        result_json = json.dumps({"output_csv": path})
        block = _MockToolResultBlock(content=result_json)

        with (
            patch("claude_agent_sdk.AssistantMessage", _MockAssistantMessage),
            patch("claude_agent_sdk.ToolResultBlock", _MockToolResultBlock),
        ):
            msg = _MockAssistantMessage(block)
            ui._check_for_ism_csv(msg)
            ui._check_for_ism_csv(msg)

        assert len(ui._ism_viewers) == 1
    finally:
        os.unlink(path)


def test_render_ism_viewers_single():
    """_render_ism_viewers returns full render for single viewer with data."""
    ui = _make_streaming_ui()

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
        path = f.name
    try:
        _write_csv(path, n=5)
        from agenticcre.cli.ism_viewer import ISMViewer
        viewer = ISMViewer(path, label="")
        viewer.poll_once()
        ui._ism_viewers["ISM"] = viewer

        components = ui._render_ism_viewers()
        assert len(components) == 1
    finally:
        os.unlink(path)


def test_render_ism_viewers_multi_before_lock_all_compact():
    """Before any seed reaches LEAD_LOCK_ROUND, all viewers show compact."""
    from agenticcre.cli.stream import LEAD_LOCK_ROUND
    ui = _make_streaming_ui()

    paths = []
    try:
        for i in range(3):
            with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
                paths.append(f.name)
            # Write fewer rows than LEAD_LOCK_ROUND
            _write_csv(paths[-1], n=LEAD_LOCK_ROUND - 1)

            viewer = ISMViewer(paths[-1], label=f"Seed {i}", compact=True)
            viewer.poll_once()
            ui._ism_viewers[f"Seed {i}"] = viewer

        components = ui._render_ism_viewers()
        assert len(components) == 3
        # No lead locked in yet
        assert ui._ism_lead_label is None
    finally:
        for p in paths:
            os.unlink(p)


def test_render_ism_viewers_multi_locks_best_at_round_10():
    """Once a seed reaches LEAD_LOCK_ROUND, best seed is locked as lead."""
    from agenticcre.cli.stream import LEAD_LOCK_ROUND
    ui = _make_streaming_ui()

    paths = []
    try:
        for i in range(3):
            with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
                paths.append(f.name)
            # Write >= LEAD_LOCK_ROUND rows so lock-in triggers
            _write_csv(paths[-1], n=LEAD_LOCK_ROUND + 2)

            viewer = ISMViewer(paths[-1], label=f"Seed {i}", compact=True)
            viewer.poll_once()
            # Inflate score of seed 1 to make it the best at round 10
            if i == 1 and viewer.state.rounds:
                for r in viewer.state.rounds:
                    r.target_mean = 0.99
                    r.background_mean = 0.01
            ui._ism_viewers[f"Seed {i}"] = viewer

        components = ui._render_ism_viewers()
        # Should have 3 components (all 3 seeds shown)
        assert len(components) == 3
        # Lead should be locked in as Seed 1 (highest target_mean)
        assert ui._ism_lead_label == "Seed 1"
    finally:
        for p in paths:
            os.unlink(p)


def test_lead_stays_locked_after_other_seed_improves():
    """Lead label does not change once locked in, even if another seed overtakes."""
    from agenticcre.cli.stream import LEAD_LOCK_ROUND
    ui = _make_streaming_ui()

    paths = []
    try:
        for i in range(2):
            with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
                paths.append(f.name)
            _write_csv(paths[-1], n=LEAD_LOCK_ROUND + 2)

            viewer = ISMViewer(paths[-1], label=f"Seed {i}", compact=True)
            viewer.poll_once()
            if i == 0 and viewer.state.rounds:
                for r in viewer.state.rounds:
                    r.target_mean = 0.9
                    r.background_mean = 0.01
            ui._ism_viewers[f"Seed {i}"] = viewer

        # First render: Seed 0 is better → locked in
        ui._render_ism_viewers()
        assert ui._ism_lead_label == "Seed 0"

        # Now boost Seed 1 scores
        for r in ui._ism_viewers["Seed 1"].state.rounds:
            r.target_mean = 0.99
            r.background_mean = 0.001

        # Second render: lead should still be Seed 0 (locked)
        ui._render_ism_viewers()
        assert ui._ism_lead_label == "Seed 0"
    finally:
        for p in paths:
            os.unlink(p)
