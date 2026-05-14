"""Unit tests for ``agenticcre.cli.replay`` (M7 video replay CLI)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from agenticcre.cli.replay import (
    FILE_IO_TOOLS,
    ISM_TRIGGER_TOOL,
    ReplayConfig,
    ReplayEntry,
    _job_id_from_path,
    find_ism_trajectory_csv,
    load_master_report,
    load_metadata,
    load_observation_log,
    load_qc_report,
    parse_ism_csv,
    plan_timing,
    rows_to_ism_rounds,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _write_obs(session_dir: Path, records):
    path = session_dir / "observation_log.jsonl"
    with path.open("w") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")


def _rec(step, tool, *, role="biologist", agent_id="t1",
         reasoning="why", duration=1.0, success=True, ts=None,
         args="{}", result="ok"):
    return {
        "step": step,
        "timestamp": ts or f"2026-05-12T13:{step:02d}:00",
        "tool": tool,
        "agent_role": role,
        "agent_id": agent_id,
        "reasoning": reasoning,
        "risk_tier": "MEDIUM",
        "success": success,
        "duration_s": duration,
        "args_summary": args,
        "result_summary": result,
        "artifacts": [],
    }


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------


class TestLoaders:
    def test_load_observation_log_missing_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            load_observation_log(tmp_path)

    def test_load_observation_log_parses_records(self, tmp_path):
        _write_obs(tmp_path, [
            _rec(1, "atlas_search"),
            _rec(2, "de_analysis"),
        ])
        out = load_observation_log(tmp_path)
        assert len(out) == 2
        assert out[0].tool == "atlas_search"
        assert out[1].tool == "de_analysis"
        assert out[0].role == "biologist"
        assert isinstance(out[0].duration_s, float)

    def test_load_observation_log_sorts_by_timestamp(self, tmp_path):
        _write_obs(tmp_path, [
            _rec(2, "de_analysis", ts="2026-05-12T14:00:00"),
            _rec(1, "atlas_search", ts="2026-05-12T13:00:00"),
        ])
        out = load_observation_log(tmp_path)
        assert [e.tool for e in out] == ["atlas_search", "de_analysis"]

    def test_load_observation_log_skips_malformed(self, tmp_path):
        path = tmp_path / "observation_log.jsonl"
        path.write_text(
            json.dumps(_rec(1, "atlas_search")) + "\n"
            "this is not json\n"
            + json.dumps(_rec(2, "de_analysis")) + "\n"
        )
        out = load_observation_log(tmp_path)
        assert len(out) == 2

    def test_find_ism_trajectory_csv(self, tmp_path):
        (tmp_path / "ism_random_seed_mhb_trajectory.csv").write_text("Round\n")
        path = find_ism_trajectory_csv(tmp_path)
        assert path is not None
        assert path.name.startswith("ism_")

    def test_find_ism_trajectory_csv_missing_returns_none(self, tmp_path):
        assert find_ism_trajectory_csv(tmp_path) is None

    def test_load_metadata_missing_returns_empty(self, tmp_path):
        assert load_metadata(tmp_path) == {}

    def test_load_metadata_parses(self, tmp_path):
        (tmp_path / "metadata.json").write_text(json.dumps({"goal": "design MHB"}))
        assert load_metadata(tmp_path)["goal"] == "design MHB"

    def test_load_qc_report_missing_returns_none(self, tmp_path):
        assert load_qc_report(tmp_path) is None

    def test_load_qc_report_parses(self, tmp_path):
        (tmp_path / "qc_report.json").write_text(
            json.dumps({"overall_status": "WARN", "composite_score": 0.72})
        )
        qc = load_qc_report(tmp_path)
        assert qc["overall_status"] == "WARN"

    def test_load_master_report_missing_returns_empty(self, tmp_path):
        assert load_master_report(tmp_path) == ""

    def test_load_master_report_returns_content(self, tmp_path):
        (tmp_path / "master_report.md").write_text("# Run\n\nsome content")
        assert "some content" in load_master_report(tmp_path)


# ---------------------------------------------------------------------------
# Job-ID extraction
# ---------------------------------------------------------------------------


class TestJobIdFromPath:
    def test_extracts_from_canonical_layout(self):
        p = Path("/hpc/scratch/.../m6/run_32724163/session_20260512_125831_abc")
        assert _job_id_from_path(p) == "32724163"

    def test_returns_none_when_no_run_dir(self):
        p = Path("/some/other/path/session_xyz")
        assert _job_id_from_path(p) is None


# ---------------------------------------------------------------------------
# ISM CSV parsing
# ---------------------------------------------------------------------------


class TestParseISMCsv:
    def test_lowercase_header_normalized(self, tmp_path):
        """Real production CSVs use the lower-case schema with `sequence`
        and `converged` columns; ISMViewer's column map renames them.
        We rely on that map."""
        path = tmp_path / "ism.csv"
        path.write_text(
            "round,position,base,specificity,target_mean,background_mean,sequence,time_elapsed,converged\n"
            "1,5,A,0.5,1.0,0.5,ATCGATCG,1.0,False\n"
            "2,10,T,0.6,1.1,0.5,ATCGTTCG,2.0,False\n"
        )
        rows = parse_ism_csv(path)
        assert len(rows) == 2
        assert rows[0]["Round"] == "1"
        assert rows[0]["Current_Element"] == "ATCGATCG"

    def test_titlecase_header_passthrough(self, tmp_path):
        path = tmp_path / "ism.csv"
        path.write_text(
            "Round,Position,Base,Specificity,Target_Mean,Background_Mean,Current_Element,Time_Elapsed\n"
            "1,5,A,0.5,1.0,0.5,ATCGATCG,1.0\n"
        )
        rows = parse_ism_csv(path)
        assert rows[0]["Round"] == "1"

    def test_empty_csv_returns_empty(self, tmp_path):
        path = tmp_path / "ism.csv"
        path.write_text("")
        assert parse_ism_csv(path) == []

    def test_missing_csv_returns_empty(self, tmp_path):
        assert parse_ism_csv(tmp_path / "nope.csv") == []


class TestRowsToISMRounds:
    def test_basic_conversion(self):
        rows = [
            {"Round": "1", "Position": "5", "Base": "A", "Specificity": "0.5",
             "Target_Mean": "1.0", "Background_Mean": "0.5",
             "Current_Element": "ATCGATCG", "Time_Elapsed": "1"},
            {"Round": "2", "Position": "3", "Base": "G", "Specificity": "0.7",
             "Target_Mean": "1.2", "Background_Mean": "0.5",
             "Current_Element": "ATGGATCG", "Time_Elapsed": "2"},
        ]
        rounds = rows_to_ism_rounds(rows)
        assert len(rounds) == 2
        assert rounds[0].position == 5
        assert rounds[0].base == "A"
        assert rounds[0].specificity == 0.5
        # delta = current - previous
        assert abs(rounds[1].delta_specificity - 0.2) < 1e-6
        # old_base of round 2 is the prev sequence's base at position 3
        assert rounds[1].old_base == rows[0]["Current_Element"][3]

    def test_malformed_rows_skipped(self):
        rows = [
            {"Round": "1", "Position": "5", "Base": "A", "Specificity": "0.5",
             "Target_Mean": "1.0", "Background_Mean": "0.5",
             "Current_Element": "ATCG", "Time_Elapsed": "1"},
            {"Round": "2", "Position": "bad", "Base": "G"},   # missing fields
        ]
        rounds = rows_to_ism_rounds(rows)
        assert len(rounds) == 1


# ---------------------------------------------------------------------------
# Timing plan
# ---------------------------------------------------------------------------


def _entries(*specs):
    """specs = [(step, tool, role, duration_s, reasoning), ...]"""
    out = []
    for step, tool, role, dur, reasoning in specs:
        out.append(ReplayEntry(
            step=step,
            timestamp=None,   # unused in plan_timing
            tool=tool,
            role=role,
            agent_id="x",
            risk_tier="MEDIUM",
            reasoning=reasoning,
            args_summary="{}",
            result_summary="ok",
            success=True,
            duration_s=dur,
        ))
    return out


class TestPlanTiming:
    def test_total_length_respected_no_ism(self):
        """When there's no ISM trigger, all budget goes to agent events."""
        entries = _entries(
            (1, "atlas_search", "biologist", 1.0, "r"),
            (2, "de_analysis", "biologist", 2.0, "r"),
            (3, "predict_activity", "biologist", 0.5, "r"),
        )
        cfg = ReplayConfig(session_dir=Path("/tmp"), length_seconds=10.0)
        plan = plan_timing(entries, cfg)
        assert plan.ism_step_index is None
        assert plan.ism_block_seconds == 0.0
        total = sum(plan.per_entry.values())
        # Total should approach 10 (within floor compensation)
        assert 5.0 <= total <= 12.0

    def test_ism_block_gets_dedicated_budget(self):
        entries = _entries(
            (1, "atlas_search", "biologist", 1.0, "r"),
            (2, "optimize_sequence", "ai-ml-scientist", 3600.0, "r"),
            (3, "compute_qc_score", "comp-biologist", 0.5, "r"),
        )
        cfg = ReplayConfig(
            session_dir=Path("/tmp"), length_seconds=100.0,
            ism_budget_fraction=0.6,
        )
        plan = plan_timing(entries, cfg)
        assert plan.ism_step_index == 1
        # 60% of 100s = 60s for the ISM block
        assert plan.ism_block_seconds == pytest.approx(60.0, abs=0.5)
        # Per-entry for the ISM trigger should be ~0 — animation owns it
        assert plan.per_entry[2] == 0.0
        # Non-ISM entries divide the remaining 40s budget
        non_ism = plan.per_entry[1] + plan.per_entry[3]
        assert 35.0 <= non_ism <= 45.0

    def test_floor_respected(self):
        """Even very short real-duration entries get at least the floor."""
        entries = _entries(
            (1, "predict_activity", "biologist", 0.001, ""),
            (2, "predict_activity", "biologist", 0.001, ""),
        )
        cfg = ReplayConfig(
            session_dir=Path("/tmp"), length_seconds=10.0,
            min_event_display=0.25,
        )
        plan = plan_timing(entries, cfg)
        for step, hold in plan.per_entry.items():
            assert hold >= 0.25

    def test_file_io_held_at_floor_only(self):
        """Bash/Read/Write/Edit shouldn't burn screen time."""
        entries = _entries(
            (1, "atlas_search", "biologist", 5.0, "r"),
            (2, "Bash", "biologist", 5.0, "this should not get full weight"),
            (3, "Read", "biologist", 5.0, "this should not get full weight"),
        )
        cfg = ReplayConfig(
            session_dir=Path("/tmp"), length_seconds=10.0,
            include_file_io=False, min_event_display=0.25,
        )
        plan = plan_timing(entries, cfg)
        assert plan.per_entry[2] == pytest.approx(0.25, abs=0.01)
        assert plan.per_entry[3] == pytest.approx(0.25, abs=0.01)
        # atlas_search gets most of the agent budget
        assert plan.per_entry[1] > plan.per_entry[2]

    def test_include_file_io_keeps_full_weight(self):
        entries = _entries(
            (1, "atlas_search", "biologist", 5.0, "r"),
            (2, "Bash", "biologist", 5.0, "r"),
        )
        cfg = ReplayConfig(
            session_dir=Path("/tmp"), length_seconds=10.0,
            include_file_io=True, min_event_display=0.25,
        )
        plan = plan_timing(entries, cfg)
        # Both should get comparable holds when file-I/O is included
        assert plan.per_entry[2] > 0.25 + 0.01

    def test_empty_entries(self):
        plan = plan_timing([], ReplayConfig(session_dir=Path("/tmp"), length_seconds=10.0))
        assert plan.ism_step_index is None
        assert plan.per_entry == {}


# ---------------------------------------------------------------------------
# Constants — sanity checks
# ---------------------------------------------------------------------------


class TestConstants:
    def test_file_io_tools_complete(self):
        assert "Bash" in FILE_IO_TOOLS
        assert "Read" in FILE_IO_TOOLS
        assert "Write" in FILE_IO_TOOLS
        assert "Edit" in FILE_IO_TOOLS

    def test_ism_trigger_is_optimize_sequence(self):
        assert ISM_TRIGGER_TOOL == "optimize_sequence"
