"""Tests for ISM optimization viewer."""

import csv
import math
import os
import tempfile

import pytest

from agenticcre.cli.ism_viewer import (
    BASE_COLORS,
    LOG_GAP_EPSILON,
    METRIC_MODES,
    ISMRound,
    ISMState,
    ISMViewer,
)


# ── Fixtures ──────────────────────────────────────────────────────────

SAMPLE_SEQUENCE = "A" * 200


def _write_csv(path: str, rows: list[dict]):
    """Write ISM optimization CSV with standard columns."""
    fieldnames = [
        "Round", "Position", "Base", "Specificity",
        "Target_Mean", "Background_Mean", "Current_Element",
        "Time_Elapsed", "Convergence_Status",
    ]
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _make_rows(n: int = 5) -> list[dict]:
    """Generate n sample ISM rows with predictable mutations."""
    seq = list(SAMPLE_SEQUENCE)
    rows = []
    for i in range(n):
        pos = i * 10
        old = seq[pos]
        new = "T" if old != "T" else "G"
        seq[pos] = new
        rows.append({
            "Round": i + 1,
            "Position": pos,
            "Base": new,
            "Specificity": 0.01 * (i + 1),
            "Target_Mean": 0.5 + 0.1 * i,
            "Background_Mean": 0.49 + 0.09 * i,
            "Current_Element": "".join(seq),
            "Time_Elapsed": f"{50 * (i + 1)}s",
            "Convergence_Status": "continuing" if i < n - 1 else "converged",
        })
    return rows


# ── ISMState tests ────────────────────────────────────────────────────

class TestISMState:
    def test_empty_state(self):
        state = ISMState()
        assert state.current_round == 0
        assert state.latest_specificity == 0.0
        assert state.specificity_trend == "—"
        assert not state.is_converged

    def test_with_rounds(self):
        rounds = [
            ISMRound(i, i * 10, "T", "A", 0.01 * i, 0.5, 0.49, "A" * 200, "50s", "continuing")
            for i in range(1, 11)
        ]
        state = ISMState(rounds=rounds)
        assert state.current_round == 10
        assert state.latest_specificity == pytest.approx(0.10)
        assert state.specificity_trend == "↑"

    def test_converged_detection(self):
        """Convergence detected when last 10 rounds have spread < 0.005."""
        rounds = [
            ISMRound(i, 0, "T", "A", 1.5 + 0.001 * (i % 2), 3.0, 1.5, "A" * 200, "50s", "continuing")
            for i in range(1, 15)
        ]
        state = ISMState(rounds=rounds)
        assert state.is_converged


# ── ISMViewer CSV parsing tests ───────────────────────────────────────

class TestISMViewerParsing:
    def test_parse_full_csv(self, tmp_path):
        csv_path = str(tmp_path / "test.csv")
        rows = _make_rows(5)
        _write_csv(csv_path, rows)

        viewer = ISMViewer(csv_path)
        new_rounds = viewer.poll_once()

        assert len(new_rounds) == 5
        assert new_rounds[0].round_num == 1
        assert new_rounds[0].position == 0
        assert new_rounds[0].base == "T"
        assert new_rounds[-1].convergence_status == "converged"

    def test_incremental_polling(self, tmp_path):
        csv_path = str(tmp_path / "test.csv")

        # Write first 3 rows
        rows = _make_rows(5)
        _write_csv(csv_path, rows[:3])

        viewer = ISMViewer(csv_path)
        first_batch = viewer.poll_once()
        assert len(first_batch) == 3

        # Append 2 more rows
        with open(csv_path, "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            for row in rows[3:]:
                writer.writerow(row)

        second_batch = viewer.poll_once()
        assert len(second_batch) == 2
        assert viewer.state.current_round == 5

    def test_nonexistent_file(self):
        viewer = ISMViewer("/nonexistent/file.csv")
        assert viewer.poll_once() == []

    def test_empty_file(self, tmp_path):
        csv_path = str(tmp_path / "empty.csv")
        with open(csv_path, "w") as f:
            f.write("Round,Position,Base,Specificity,Target_Mean,Background_Mean,Current_Element,Time_Elapsed,Convergence_Status\n")

        viewer = ISMViewer(csv_path)
        assert viewer.poll_once() == []

    def test_delta_specificity(self, tmp_path):
        csv_path = str(tmp_path / "test.csv")
        rows = _make_rows(3)
        _write_csv(csv_path, rows)

        viewer = ISMViewer(csv_path)
        viewer.poll_once()

        # Round 2 should have delta = 0.02 - 0.01 = 0.01
        assert viewer.state.rounds[1].delta_specificity == pytest.approx(0.01)

    def test_old_base_derivation(self, tmp_path):
        csv_path = str(tmp_path / "test.csv")
        rows = _make_rows(3)
        _write_csv(csv_path, rows)

        viewer = ISMViewer(csv_path)
        viewer.poll_once()

        # Round 1: no previous sequence, old_base = "N"
        assert viewer.state.rounds[0].old_base == "N"
        # Round 2: previous sequence available, old_base derived
        assert viewer.state.rounds[1].old_base == "A"  # original was "A"


# ── ISMViewer rendering tests ────────────────────────────────────────

class TestISMViewerRendering:
    def test_render_sequence_length(self, tmp_path):
        csv_path = str(tmp_path / "test.csv")
        _write_csv(csv_path, _make_rows(1))

        viewer = ISMViewer(csv_path)
        viewer.poll_once()

        r = viewer.state.rounds[0]
        text = viewer.render_sequence(r.sequence, r.position, r.old_base, r.base)
        # Should contain at least the full 200bp sequence
        plain = text.plain
        # The plain text includes the sequence (200 bases) plus mutation annotation
        assert len([c for c in plain if c in "ATGC"]) >= 200

    def test_render_metrics_panel(self, tmp_path):
        csv_path = str(tmp_path / "test.csv")
        _write_csv(csv_path, _make_rows(5))

        viewer = ISMViewer(csv_path)
        viewer.poll_once()

        panel = viewer.render_metrics()
        assert panel.title is not None

    def test_render_empty_state(self):
        viewer = ISMViewer("/nonexistent.csv")
        group = viewer.render()
        # Should not crash on empty state
        assert group is not None

    def test_sparkline(self, tmp_path):
        csv_path = str(tmp_path / "test.csv")
        _write_csv(csv_path, _make_rows(5))

        viewer = ISMViewer(csv_path)
        viewer.poll_once()

        sparkline = viewer.render_specificity_sparkline()
        plain = sparkline.plain
        assert "Specificity" in plain

    def test_base_colors_complete(self):
        """All 4 DNA bases have colors defined."""
        for base in "ATGC":
            assert base in BASE_COLORS


# ── _compute_metric tests ────────────────────────────────────────────

class TestComputeMetric:
    def test_simple_metric(self, tmp_path):
        csv_path = str(tmp_path / "test.csv")
        _write_csv(csv_path, _make_rows(1))
        viewer = ISMViewer(csv_path, metric="simple")
        assert viewer._compute_metric(0.8, 0.3) == pytest.approx(0.5)

    def test_log_gap_metric(self, tmp_path):
        """The displayed log_gap uses the epsilon the optimizer maximises.

        It used to use 0.01 against the optimizer's 0.1, so the curve on screen
        could rank rounds differently from the run producing them.
        """
        csv_path = str(tmp_path / "test.csv")
        _write_csv(csv_path, _make_rows(1))
        viewer = ISMViewer(csv_path, metric="log_gap")
        expected = (
            math.log(0.8 + LOG_GAP_EPSILON) - math.log(0.3 + LOG_GAP_EPSILON)
        )
        assert LOG_GAP_EPSILON == 0.1
        assert viewer._compute_metric(0.8, 0.3) == pytest.approx(expected)

    def test_ratio_metric(self, tmp_path):
        csv_path = str(tmp_path / "test.csv")
        _write_csv(csv_path, _make_rows(1))
        viewer = ISMViewer(csv_path, metric="ratio")
        expected = 0.8 / (0.3 + 0.01)
        assert viewer._compute_metric(0.8, 0.3) == pytest.approx(expected)

    def test_log_gap_with_zero_bg(self, tmp_path):
        """log_gap handles zero background via epsilon."""
        csv_path = str(tmp_path / "test.csv")
        _write_csv(csv_path, _make_rows(1))
        viewer = ISMViewer(csv_path, metric="log_gap")
        result = viewer._compute_metric(0.5, 0.0)
        expected = math.log(0.5 + LOG_GAP_EPSILON) - math.log(LOG_GAP_EPSILON)
        assert result == pytest.approx(expected)

    def test_ratio_with_zero_bg(self, tmp_path):
        """ratio handles zero background via epsilon."""
        csv_path = str(tmp_path / "test.csv")
        _write_csv(csv_path, _make_rows(1))
        viewer = ISMViewer(csv_path, metric="ratio")
        result = viewer._compute_metric(0.5, 0.0)
        assert result == pytest.approx(0.5 / 0.01)

    def test_invalid_metric_raises(self, tmp_path):
        csv_path = str(tmp_path / "test.csv")
        _write_csv(csv_path, _make_rows(1))
        with pytest.raises(ValueError, match="Unknown metric"):
            ISMViewer(csv_path, metric="bogus")

    def test_metric_label_simple(self):
        viewer = ISMViewer("/nonexistent.csv", metric="simple")
        assert viewer._metric_label == "Specificity"

    def test_metric_label_log_gap(self):
        """The label names the epsilon.

        A bare "log_gap" on screen read as the paper's metric, which uses a
        different epsilon from the one this viewer used to compute.
        """
        viewer = ISMViewer("/nonexistent.csv", metric="log_gap")
        assert viewer._metric_label == "Specificity (log_gap, eps=0.1)"

    def test_metric_label_ratio(self):
        viewer = ISMViewer("/nonexistent.csv", metric="ratio")
        assert viewer._metric_label == "Specificity (ratio, eps=0.01)"


# ── Sparkline uses selected metric ───────────────────────────────────

class TestSparklineMetric:
    def test_sparkline_label_reflects_metric(self, tmp_path):
        csv_path = str(tmp_path / "test.csv")
        _write_csv(csv_path, _make_rows(5))

        viewer = ISMViewer(csv_path, metric="log_gap")
        viewer.poll_once()

        sparkline = viewer.render_specificity_sparkline()
        assert "log_gap" in sparkline.plain

    def test_sparkline_values_differ_by_metric(self, tmp_path):
        csv_path = str(tmp_path / "test.csv")
        _write_csv(csv_path, _make_rows(5))

        viewer_simple = ISMViewer(csv_path, metric="simple")
        viewer_simple.poll_once()
        spark_simple = viewer_simple.render_specificity_sparkline().plain

        viewer_log = ISMViewer(csv_path, metric="log_gap")
        viewer_log.poll_once()
        spark_log = viewer_log.render_specificity_sparkline().plain

        # The range annotations should differ
        assert spark_simple != spark_log
