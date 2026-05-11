"""Unit tests for ``agenticcre.cli.review`` (M7 reasoning review CLI)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from agenticcre.cli.review import (
    FILE_IO_TOOLS,
    RUBRIC_AXES,
    discover_roles,
    filter_gradable,
    load_role_records,
    render_role_review,
    render_summary,
    review_session,
    write_grading_csv,
)


# ---------------------------------------------------------------------------
# Fixture builders
# ---------------------------------------------------------------------------


def _write_role_log(session_dir: Path, role: str, records):
    path = session_dir / f"{role}_observation_log.jsonl"
    with path.open("w") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")
    return path


def _rec(step, tool, *, reasoning="", role="biologist", success=True,
         duration=0.5, args=None, result="ok"):
    return {
        "step": step,
        "tool": tool,
        "agent_role": role,
        "agent_id": "task_1",
        "reasoning": reasoning,
        "risk_tier": "MEDIUM",
        "success": success,
        "duration_s": duration,
        "args_summary": json.dumps(args or {}),
        "result_summary": result,
    }


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------


class TestLoaders:
    def test_load_role_records_missing_returns_empty(self, tmp_path):
        assert load_role_records(tmp_path, "biologist") == []

    def test_discover_roles_canonical_order(self, tmp_path):
        # Write out-of-order to confirm sorting is deterministic
        for role in ("comp-biologist", "biologist", "ai-ml-scientist"):
            _write_role_log(tmp_path, role, [_rec(1, "atlas_search")])
        roles = discover_roles(tmp_path)
        # Canonical order: biologist → ai-ml-scientist → comp-biologist
        assert roles == ["biologist", "ai-ml-scientist", "comp-biologist"]

    def test_discover_roles_includes_non_canonical_alphabetical(self, tmp_path):
        _write_role_log(tmp_path, "biologist", [_rec(1, "x")])
        _write_role_log(tmp_path, "z-custom-role", [_rec(1, "x")])
        _write_role_log(tmp_path, "a-custom-role", [_rec(1, "x")])
        roles = discover_roles(tmp_path)
        # Canonical first, extras alphabetical after.
        assert roles[0] == "biologist"
        assert roles[1:] == ["a-custom-role", "z-custom-role"]

    def test_filter_gradable_strips_file_io_by_default(self):
        records = [
            _rec(1, "atlas_search"),
            _rec(2, "Bash"),
            _rec(3, "de_analysis"),
            _rec(4, "Read"),
            _rec(5, "Write"),
            _rec(6, "predict_activity"),
        ]
        out = filter_gradable(records)
        tools = [r["tool"] for r in out]
        assert tools == ["atlas_search", "de_analysis", "predict_activity"]
        for t in FILE_IO_TOOLS:
            assert t not in tools

    def test_filter_gradable_include_file_io_keeps_all(self):
        records = [_rec(1, "atlas_search"), _rec(2, "Bash"), _rec(3, "Read")]
        out = filter_gradable(records, include_file_io=True)
        assert [r["tool"] for r in out] == ["atlas_search", "Bash", "Read"]


# ---------------------------------------------------------------------------
# Markdown rendering
# ---------------------------------------------------------------------------


class TestRenderRoleReview:
    def test_renders_one_section_per_call(self):
        records = [
            _rec(1, "atlas_search", reasoning="check coverage"),
            _rec(2, "de_analysis", reasoning="rank markers"),
        ]
        md = render_role_review("biologist", records, session_id="sess_x")
        assert "# Reasoning review — `biologist` sub-agent" in md
        assert "Session: `sess_x`" in md
        assert "Step 1 · `atlas_search`" in md
        assert "Step 2 · `de_analysis`" in md
        assert "check coverage" in md
        assert "rank markers" in md

    def test_grade_block_has_every_rubric_axis(self):
        records = [_rec(1, "atlas_search", reasoning="x")]
        md = render_role_review("biologist", records)
        for axis, _ in RUBRIC_AXES:
            assert f"`{axis}`" in md, f"missing rubric axis {axis!r}"

    def test_empty_reasoning_is_flagged(self):
        records = [_rec(1, "atlas_search", reasoning="")]
        md = render_role_review("biologist", records)
        assert "none captured" in md.lower()

    def test_coverage_count_in_header(self):
        records = [
            _rec(1, "atlas_search", reasoning="a"),
            _rec(2, "de_analysis", reasoning=""),
            _rec(3, "predict_activity", reasoning="c"),
        ]
        md = render_role_review("biologist", records)
        assert "Total gradable tool calls: **3**" in md
        assert "With reasoning attached: **2/3**" in md


# ---------------------------------------------------------------------------
# Run-level summary
# ---------------------------------------------------------------------------


class TestRenderSummary:
    def test_per_role_coverage_table(self, tmp_path):
        per_role = {
            "biologist": [
                _rec(1, "atlas_search", reasoning="ok"),
                _rec(2, "de_analysis", reasoning=""),
            ],
            "ai-ml-scientist": [
                _rec(3, "predict_activity", reasoning="x"),
            ],
        }
        md = render_summary(tmp_path, per_role)
        assert "Per-role coverage" in md
        # biologist: 1 reasoned out of 2 = 50%
        assert "| `biologist` | 2 | 1 | 50% |" in md
        # ai-ml-scientist: 1/1 = 100%
        assert "| `ai-ml-scientist` | 1 | 1 | 100% |" in md

    def test_gaps_section_lists_calls_without_reasoning(self, tmp_path):
        per_role = {
            "biologist": [
                _rec(1, "atlas_search", reasoning="ok"),
                _rec(2, "de_analysis", reasoning=""),
            ],
        }
        md = render_summary(tmp_path, per_role)
        assert "Gaps — gradable calls without reasoning" in md
        assert "`de_analysis`" in md
        # The reasoned call should not appear in the gaps section
        gaps_section = md.split("## Gaps")[1]
        assert "atlas_search" not in gaps_section

    def test_no_gaps_says_so(self, tmp_path):
        per_role = {"biologist": [_rec(1, "atlas_search", reasoning="ok")]}
        md = render_summary(tmp_path, per_role)
        assert "every gradable call has reasoning attached" in md.lower()

    def test_tool_distribution_listed(self, tmp_path):
        per_role = {
            "biologist": [
                _rec(1, "atlas_search", reasoning="r"),
                _rec(2, "atlas_search", reasoning="r"),
                _rec(3, "de_analysis", reasoning="r"),
            ],
        }
        md = render_summary(tmp_path, per_role)
        # Most-common first
        atlas_idx = md.find("`atlas_search` — 2")
        de_idx = md.find("`de_analysis` — 1")
        assert atlas_idx > 0
        assert de_idx > atlas_idx


# ---------------------------------------------------------------------------
# CSV export
# ---------------------------------------------------------------------------


class TestWriteGradingCSV:
    def test_row_per_call_with_empty_rubric_columns(self, tmp_path):
        per_role = {
            "biologist": [
                _rec(1, "atlas_search", reasoning="why this tool"),
            ],
            "comp-biologist": [
                _rec(2, "fimo_scan", reasoning="motif scan"),
            ],
        }
        out = tmp_path / "grading.csv"
        n = write_grading_csv(out, per_role)
        assert n == 2
        rows = list(csv.DictReader(out.open()))
        assert {r["role"] for r in rows} == {"biologist", "comp-biologist"}
        for r in rows:
            for axis, _ in RUBRIC_AXES:
                assert r[axis] == "", f"axis {axis!r} should be empty"
            assert r["notes"] == ""
            assert r["reasoning"]  # non-empty


# ---------------------------------------------------------------------------
# Top-level review_session
# ---------------------------------------------------------------------------


class TestReviewSession:
    def test_writes_all_artifacts(self, tmp_path):
        _write_role_log(tmp_path, "biologist", [
            _rec(1, "atlas_search", reasoning="ok"),
            _rec(2, "Bash", reasoning="should be filtered"),
        ])
        _write_role_log(tmp_path, "ai-ml-scientist", [
            _rec(3, "predict_activity", role="ai-ml-scientist", reasoning="forward pass"),
        ])

        result = review_session(tmp_path)

        assert (tmp_path / "biologist_reasoning_review.md").exists()
        assert (tmp_path / "ai-ml-scientist_reasoning_review.md").exists()
        assert (tmp_path / "reasoning_summary.md").exists()
        assert (tmp_path / "reasoning_grading.csv").exists()
        # Bash filtered out
        assert result["per_role_counts"]["biologist"] == 1

    def test_role_filter(self, tmp_path):
        _write_role_log(tmp_path, "biologist", [_rec(1, "atlas_search", reasoning="r")])
        _write_role_log(tmp_path, "ai-ml-scientist",
                        [_rec(2, "predict_activity", role="ai-ml-scientist", reasoning="r")])
        review_session(tmp_path, roles=["biologist"])
        assert (tmp_path / "biologist_reasoning_review.md").exists()
        assert not (tmp_path / "ai-ml-scientist_reasoning_review.md").exists()

    def test_csv_only_format(self, tmp_path):
        _write_role_log(tmp_path, "biologist", [_rec(1, "atlas_search", reasoning="r")])
        review_session(tmp_path, fmt="csv")
        assert (tmp_path / "reasoning_grading.csv").exists()
        assert not (tmp_path / "biologist_reasoning_review.md").exists()
        assert not (tmp_path / "reasoning_summary.md").exists()

    def test_md_only_format(self, tmp_path):
        _write_role_log(tmp_path, "biologist", [_rec(1, "atlas_search", reasoning="r")])
        review_session(tmp_path, fmt="md")
        assert (tmp_path / "biologist_reasoning_review.md").exists()
        assert (tmp_path / "reasoning_summary.md").exists()
        assert not (tmp_path / "reasoning_grading.csv").exists()

    def test_include_file_io_keeps_bash(self, tmp_path):
        _write_role_log(tmp_path, "biologist", [
            _rec(1, "atlas_search", reasoning="r"),
            _rec(2, "Bash", reasoning="b"),
        ])
        review_session(tmp_path, include_file_io=True)
        md = (tmp_path / "biologist_reasoning_review.md").read_text()
        assert "Bash" in md

    def test_missing_logs_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            review_session(tmp_path)

    def test_invalid_format_raises(self, tmp_path):
        _write_role_log(tmp_path, "biologist", [_rec(1, "atlas_search")])
        with pytest.raises(ValueError):
            review_session(tmp_path, fmt="xml")
