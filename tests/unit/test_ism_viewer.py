"""Tests for ISM optimization viewer."""

import csv
import os
import tempfile

import pytest

from agenticcre.cli.ism_viewer import BASE_COLORS, ISMRound, ISMState, ISMViewer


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
