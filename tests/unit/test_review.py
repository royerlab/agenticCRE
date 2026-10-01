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
    identify_tight_loops,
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


class TestIdentifyTightLoops:
    """Tight-loop coverage logic — a leader with reasoning + the SAME
    tool covers consecutive followers with empty reasoning. The
    motivating case is the production M6 run (job 32724163) where
    the biologist ran 16 consecutive `predict_activity` calls with a
    single `record_step` before the batch."""

    def test_finds_simple_loop(self):
        records = [
            _rec(13, "predict_activity", reasoning="screen all 16 candidates"),
            _rec(14, "predict_activity", reasoning=""),
            _rec(15, "predict_activity", reasoning=""),
            _rec(16, "predict_activity", reasoning=""),
        ]
        loops = identify_tight_loops(records)
        assert len(loops) == 1
        assert loops[0]["leader_step"] == 13
        assert loops[0]["member_steps"] == [14, 15, 16]
        assert loops[0]["tool"] == "predict_activity"
        assert "screen all 16" in loops[0]["leader_reasoning"]

    def test_no_loop_when_tools_differ(self):
        records = [
            _rec(1, "atlas_search", reasoning="check coverage"),
            _rec(2, "de_analysis", reasoning=""),
        ]
        assert identify_tight_loops(records) == []

    def test_no_loop_when_leader_has_no_reasoning(self):
        records = [
            _rec(1, "predict_activity", reasoning=""),
            _rec(2, "predict_activity", reasoning=""),
        ]
        assert identify_tight_loops(records) == []

    def test_no_loop_when_follower_already_has_reasoning(self):
        """If the second predict_activity has its own reasoning, it's
        not a covered loop — it's two separate calls."""
        records = [
            _rec(1, "predict_activity", reasoning="first"),
            _rec(2, "predict_activity", reasoning="second"),
        ]
        assert identify_tight_loops(records) == []

    def test_multiple_loops_in_sequence(self):
        records = [
            _rec(1, "atlas_search", reasoning="pick atlas"),
            _rec(2, "atlas_search", reasoning=""),
            _rec(3, "atlas_search", reasoning=""),
            _rec(4, "de_analysis", reasoning="rank markers"),
            _rec(5, "predict_activity", reasoning="batch forward-pass"),
            _rec(6, "predict_activity", reasoning=""),
            _rec(7, "predict_activity", reasoning=""),
        ]
        loops = identify_tight_loops(records)
        assert len(loops) == 2
        assert loops[0]["leader_step"] == 1
        assert loops[0]["member_steps"] == [2, 3]
        assert loops[1]["leader_step"] == 5
        assert loops[1]["member_steps"] == [6, 7]

    def test_loop_stops_at_different_tool(self):
        records = [
            _rec(1, "predict_activity", reasoning="batch"),
            _rec(2, "predict_activity", reasoning=""),
            _rec(3, "filter_celltypes", reasoning=""),  # different tool — breaks loop
            _rec(4, "predict_activity", reasoning=""),  # standalone
        ]
        loops = identify_tight_loops(records)
        assert len(loops) == 1
        assert loops[0]["member_steps"] == [2]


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
        # New header: "N direct + M inherited via tight-loop = total/all effective"
        assert "2** direct" in md
        assert "0** inherited" in md
        assert "**2/3**" in md and "effective coverage" in md
        assert "Genuine gaps (uncovered): **1**" in md


# ---------------------------------------------------------------------------
# Run-level summary
# ---------------------------------------------------------------------------


class TestTightLoopRenderingIntegration:
    """The full render path must propagate tight-loop attribution into
    Markdown + CSV outputs so reviewers see "step 14 inherits step 13"
    rather than "step 14 has no reasoning"."""

    def test_role_md_annotates_inherited_followers(self):
        records = [
            _rec(13, "predict_activity", reasoning="batch screen 3 candidates"),
            _rec(14, "predict_activity", reasoning=""),
            _rec(15, "predict_activity", reasoning=""),
        ]
        md = render_role_review("biologist", records)
        # Header counters use the new direct/inherited split
        assert "1** direct" in md and "2** inherited" in md
        # Effective coverage = 3/3
        assert "3/3" in md
        # Leader is tagged
        assert "tight-loop leader (×3)" in md
        # Followers show "Inherited from step N"
        assert "Inherited from step 13" in md
        # Leader's reasoning text appears under inherited followers
        assert md.count("batch screen 3 candidates") >= 2  # leader + at least one inherit block

    def test_summary_separates_genuine_gaps_from_covered_loops(self, tmp_path):
        per_role = {
            "biologist": [
                _rec(13, "predict_activity", reasoning="batch screen"),
                _rec(14, "predict_activity", reasoning=""),  # covered
                _rec(15, "predict_activity", reasoning=""),  # covered
                _rec(16, "filter_celltypes", reasoning=""),  # GENUINE GAP
            ],
        }
        md = render_summary(tmp_path, per_role)
        # Effective coverage line should include "1 direct + 2 inherited"
        assert "1 direct + 2 inherited" in md
        # Per-role table has Effective column showing 3 of 4 = 75%
        assert "75%" in md
        # Covered loops section renders
        assert "Tight loops (covered" in md
        assert "leader" in md and "followers" in md
        # Genuine gaps section shows only filter_celltypes, not the 14/15
        gaps_section = md.split("## Genuine gaps")[1]
        assert "filter_celltypes" in gaps_section
        assert "step 14" not in gaps_section
        assert "step 15" not in gaps_section

    def test_summary_no_gaps_when_only_inherited(self, tmp_path):
        per_role = {
            "biologist": [
                _rec(1, "predict_activity", reasoning="batch"),
                _rec(2, "predict_activity", reasoning=""),
                _rec(3, "predict_activity", reasoning=""),
            ],
        }
        md = render_summary(tmp_path, per_role)
        assert "every uncovered call has reasoning attached" in md.lower()

    def test_csv_inherited_columns_populated(self, tmp_path):
        per_role = {
            "biologist": [
                _rec(10, "predict_activity", reasoning="screen 2 candidates"),
                _rec(11, "predict_activity", reasoning=""),
                _rec(12, "atlas_search", reasoning=""),  # uncovered gap
            ],
        }
        out = tmp_path / "grading.csv"
        write_grading_csv(out, per_role)
        rows = list(csv.DictReader(out.open()))
        by_step = {int(r["step"]): r for r in rows}
        # Leader row
        assert by_step[10]["inherited_from_step"] == ""
        assert by_step[10]["effective_reasoning"] == "screen 2 candidates"
        # Inherited follower
        assert by_step[11]["inherited_from_step"] == "10"
        assert by_step[11]["effective_reasoning"] == "screen 2 candidates"
        # Genuine gap
        assert by_step[12]["inherited_from_step"] == ""
        assert by_step[12]["effective_reasoning"] == ""


class TestVisibilityRename:
    """The metric formerly known as 'Coverage' is now 'Reasoning
    visibility' — separating the gradeability stat from a performance
    judgement. Tests ensure the rename is visible in the rendered
    summary and that the visibility-vs-quality caveat is present."""

    def test_summary_uses_visibility_not_coverage(self, tmp_path):
        per_role = {
            "biologist": [_rec(1, "atlas_search", reasoning="ok")],
        }
        md = render_summary(tmp_path, per_role)
        # New name
        assert "Reasoning visibility" in md
        assert "gradeable" in md.lower()
        # Old name removed (singular form)
        assert "**Reasoning coverage:**" not in md
        # Per-role table header renamed
        assert "Per-role reasoning visibility" in md
        # Caveat present
        assert "Visibility ≠ scientific performance" in md


class TestScientificOutputSection:
    """The summary now includes a 'Scientific output' section that
    pulls structural signals from the role reports on disk —
    orthogonal to the reasoning-visibility stat. PR #137 follow-up
    after the no-ISM dry-run (job 32797549) made it clear the two
    signals are independent: comp-biologist hit 53% visibility but
    produced a richly structured interpretation_report with 47
    blocking issues across 4 types."""

    def _write_full_session(self, tmp_path):
        """Write a synthetic session_dir with all five report files."""
        (tmp_path / "biologist_report.json").write_text(json.dumps({
            "candidates": [{"gene": "her5"}, {"gene": "en2a"}, {"gene": "pax2a"}],
        }))
        (tmp_path / "ml_prediction_report.json").write_text(json.dumps({
            "candidate_predictions": [{}, {}, {}],
            "ism_designs": [{}],
        }))
        (tmp_path / "interpretation_report.json").write_text(json.dumps({
            "has_blocking_issues": True,
            "blocking_issues": [
                {"type": "expression_too_weak"},
                {"type": "expression_too_weak"},
                {"type": "off_target_dominant"},
                {"type": "missing_driver_motifs"},
            ],
            "per_sequence": [{}, {}, {}],
            "report_metadata": {"negative_evidence_caveat_applied": True},
        }))
        (tmp_path / "qc_report.json").write_text(json.dumps({
            "overall_status": "WARN",
            "composite_score": 0.72,
            "blocking_issues": [],
            "warnings": ["motifs missing"],
        }))
        (tmp_path / "master_report.json").write_text(json.dumps({"x": 1}))
        (tmp_path / "master_report.md").write_text("# narrative")

    def test_summary_renders_scientific_output_section(self, tmp_path):
        self._write_full_session(tmp_path)
        _write_role_log(tmp_path, "biologist", [_rec(1, "atlas_search", reasoning="ok")])
        md = render_summary(tmp_path, {"biologist": [_rec(1, "atlas_search", reasoning="ok")]})
        assert "## Scientific output" in md
        # Each report listed with present marker
        assert "✓" in md
        assert "`biologist_report.json` — 3 candidates" in md
        assert "`ml_prediction_report.json` — 3 forward-pass + 1 ISM" in md
        # Comp-biologist verdict reflected
        assert "has_blocking_issues: True" in md
        assert "expression_too_weak=2" in md
        assert "negative_evidence_caveat_applied: True" in md
        # QC details
        assert "status=WARN" in md
        assert "composite=0.72" in md
        # Master narrative both present
        assert "json + md present; narrative unverified" in md
        assert "claims=missing" in md and "sequence_export=missing" in md
        assert "paper-ready" not in md

    def test_summary_flags_missing_reports(self, tmp_path):
        # Only biologist_report exists — others should show ✗ missing
        (tmp_path / "biologist_report.json").write_text(json.dumps({
            "candidates": [{"gene": "her5"}],
        }))
        md = render_summary(tmp_path, {"biologist": [_rec(1, "atlas_search", reasoning="ok")]})
        # biologist present
        assert "✓ `biologist_report.json`" in md
        # ml / interp / qc / master_report missing
        for missing in ("ml_prediction_report.json", "interpretation_report.json",
                        "qc_report.json", "master_report.{json,md}"):
            # The ✗ marker plus the file name on the same bullet line
            assert f"✗ `{missing}`" in md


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
        assert "Per-role reasoning visibility" in md
        # New columns: | Role | Gradable | Direct | Inherited | Effective | Genuine gap |
        # biologist: 2 total, 1 direct, 0 inherited, effective 1 (50%), 1 gap
        assert "| `biologist` | 2 | 1 | 0 | 1 (50%) | 1 |" in md
        # ai-ml-scientist: 1 total, 1 direct, 0 inherited, effective 1 (100%), 0 gap
        assert "| `ai-ml-scientist` | 1 | 1 | 0 | 1 (100%) | 0 |" in md

    def test_gaps_section_lists_calls_without_reasoning(self, tmp_path):
        per_role = {
            "biologist": [
                _rec(1, "atlas_search", reasoning="ok"),
                _rec(2, "de_analysis", reasoning=""),
            ],
        }
        md = render_summary(tmp_path, per_role)
        # Section header renamed: "Genuine gaps" (separates covered loops)
        assert "Genuine gaps" in md
        assert "`de_analysis`" in md
        # The reasoned call should not appear in the gaps section
        gaps_section = md.split("## Genuine gaps")[1]
        assert "atlas_search" not in gaps_section

    def test_no_gaps_says_so(self, tmp_path):
        per_role = {"biologist": [_rec(1, "atlas_search", reasoning="ok")]}
        md = render_summary(tmp_path, per_role)
        assert "every uncovered call has reasoning attached" in md.lower()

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
