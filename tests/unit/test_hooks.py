"""
Unit tests for SDK hooks (reasoning capture and file logging).

Tests that:
1. ReasoningCaptureHooks creates correct ReasoningSteps
2. MCP prefix stripping works correctly
3. Tool categorization is accurate
4. FileLoggingHooks writes expected files
5. Hooks handle edge cases (missing IDs, errors)
"""

import asyncio
import json
import tempfile
from pathlib import Path

import pytest

from agenticcre.hooks import (
    FileLoggingHooks,
    ReasoningCaptureHooks,
    _categorize_tool,
    _strip_mcp_prefix,
)
from agenticcre.sdk.result import TaskCategory


class TestStripMCPPrefix:
    """Tests for _strip_mcp_prefix()."""

    def test_strips_standard_prefix(self):
        assert _strip_mcp_prefix("mcp__prediction__decima_predict") == "decima_predict"
        assert _strip_mcp_prefix("mcp__optimization__decima_optimize") == "decima_optimize"
        assert _strip_mcp_prefix("mcp__analysis__jaspar_scan") == "jaspar_scan"
        assert _strip_mcp_prefix("mcp__discovery__de_analysis") == "de_analysis"

    def test_leaves_non_mcp_names(self):
        assert _strip_mcp_prefix("decima_predict") == "decima_predict"
        assert _strip_mcp_prefix("Read") == "Read"
        assert _strip_mcp_prefix("Task") == "Task"

    def test_handles_empty_string(self):
        assert _strip_mcp_prefix("") == ""

    def test_handles_single_prefix(self):
        assert _strip_mcp_prefix("mcp__only") == "mcp__only"


class TestCategorizeTool:
    """Tests for _categorize_tool()."""

    def test_optimization_tools(self):
        assert _categorize_tool("mcp__optimization__decima_optimize") == TaskCategory.DESIGN
        assert _categorize_tool("mcp__optimization__similarity_optimize") == TaskCategory.DESIGN
        assert _categorize_tool("mcp__optimization__ledidi_edit") == TaskCategory.DESIGN
        assert _categorize_tool("mcp__mammalian__mammalian_optimize") == TaskCategory.DESIGN

    def test_prediction_tools(self):
        assert _categorize_tool("mcp__prediction__decima_predict") == TaskCategory.VALIDATION
        assert _categorize_tool("mcp__prediction__coda_predict") == TaskCategory.VALIDATION
        assert _categorize_tool("mcp__mammalian__mammalian_predict") == TaskCategory.VALIDATION

    def test_analysis_tools(self):
        assert _categorize_tool("mcp__analysis__jaspar_scan") == TaskCategory.ANALYSIS
        assert _categorize_tool("mcp__analysis__polygraph_score") == TaskCategory.ANALYSIS

    def test_discovery_tools(self):
        assert _categorize_tool("mcp__discovery__de_analysis") == TaskCategory.DISCOVERY
        assert _categorize_tool("mcp__discovery__extract_promoters") == TaskCategory.DISCOVERY
        assert _categorize_tool("mcp__mammalian__mammalian_known_cres") == TaskCategory.DISCOVERY

    def test_lookup_tools(self):
        assert _categorize_tool("mcp__prediction__decima_list_celltypes") == TaskCategory.EXPLORATION
        assert _categorize_tool("mcp__prediction__decima_filter_tasks") == TaskCategory.EXPLORATION
        assert _categorize_tool("mcp__mammalian__mammalian_list_celltypes") == TaskCategory.EXPLORATION

    def test_unknown_tools(self):
        assert _categorize_tool("unknown_tool") == TaskCategory.EXPLORATION


class TestReasoningCaptureHooks:
    """Tests for ReasoningCaptureHooks."""

    @pytest.fixture
    def hooks(self):
        return ReasoningCaptureHooks(session_id="test-session", goal="Test goal")

    @pytest.mark.asyncio
    async def test_pre_tool_use_creates_step(self, hooks):
        await hooks.pre_tool_use(
            {"tool_name": "mcp__prediction__decima_predict", "tool_input": {"sequence": "ATCG"}},
            "tool-1",
            {},
        )

        trace = hooks.get_trace()
        assert len(trace.steps) == 1
        step = trace.steps[0]
        assert step.chosen_tool == "decima_predict"
        assert step.risk_tier == "MEDIUM"
        assert step.outcome == "pending"
        assert step.step_number == 1

    @pytest.mark.asyncio
    async def test_post_tool_use_updates_step(self, hooks):
        await hooks.pre_tool_use(
            {"tool_name": "mcp__prediction__decima_predict"},
            "tool-1",
            {},
        )
        await hooks.post_tool_use(
            {"tool_name": "mcp__prediction__decima_predict", "is_error": False, "tool_result": "OK"},
            "tool-1",
            {},
        )

        step = hooks.trace.steps[0]
        assert step.outcome == "success"

    @pytest.mark.asyncio
    async def test_post_tool_use_failure(self, hooks):
        await hooks.pre_tool_use(
            {"tool_name": "mcp__optimization__decima_optimize"},
            "tool-2",
            {},
        )
        # Failures go to post_tool_use_failure, not post_tool_use
        await hooks.post_tool_use_failure(
            {"tool_name": "mcp__optimization__decima_optimize",
             "tool_use_id": "tool-2",
             "error": "GPU timeout"},
            "tool-2",
            {},
        )

        step = hooks.trace.steps[0]
        assert step.outcome == "failure"

    @pytest.mark.asyncio
    async def test_high_risk_tool_has_high_tier(self, hooks):
        await hooks.pre_tool_use(
            {"tool_name": "mcp__optimization__decima_optimize"},
            "tool-3",
            {},
        )

        step = hooks.trace.steps[0]
        assert step.risk_tier == "HIGH"

    @pytest.mark.asyncio
    async def test_low_risk_tool_has_low_tier(self, hooks):
        await hooks.pre_tool_use(
            {"tool_name": "mcp__prediction__decima_list_celltypes"},
            "tool-4",
            {},
        )

        step = hooks.trace.steps[0]
        assert step.risk_tier == "LOW"

    @pytest.mark.asyncio
    async def test_multiple_steps_increment(self, hooks):
        for i in range(3):
            await hooks.pre_tool_use(
                {"tool_name": f"mcp__prediction__decima_predict"},
                f"tool-{i}",
                {},
            )

        assert len(hooks.trace.steps) == 3
        assert hooks.trace.steps[0].step_number == 1
        assert hooks.trace.steps[1].step_number == 2
        assert hooks.trace.steps[2].step_number == 3

    @pytest.mark.asyncio
    async def test_subagent_start_records_delegation(self, hooks):
        await hooks.on_subagent_start(
            {"agent_type": "design-specialist"},
            "agent-1",
            {},
        )

        delegations = hooks.trace.metadata.get("delegations", [])
        assert len(delegations) == 1
        assert delegations[0]["agent_type"] == "design-specialist"

    @pytest.mark.asyncio
    async def test_subagent_stop_records_completion(self, hooks):
        await hooks.on_subagent_start(
            {"description": "design-specialist"},
            "agent-1",
            {},
        )
        await hooks.on_subagent_stop(
            {},
            "agent-1",
            {},
        )

        delegations = hooks.trace.metadata.get("delegations", [])
        assert "completed_at" in delegations[0]

    @pytest.mark.asyncio
    async def test_post_with_missing_pre(self, hooks):
        """Post without matching pre should not crash."""
        result = await hooks.post_tool_use(
            {"tool_name": "unknown", "is_error": False},
            "nonexistent-id",
            {},
        )
        assert result == {}


class TestFileLoggingHooks:
    """Tests for FileLoggingHooks."""

    @pytest.fixture
    def log_dir(self):
        with tempfile.TemporaryDirectory() as d:
            yield d

    @pytest.fixture
    def hooks(self, log_dir):
        h = FileLoggingHooks(log_dir=log_dir, session_id="test", goal="Test")
        h.start_session("test", "Test goal", "claude-sonnet-4-5")
        return h

    def test_start_session_creates_directory(self, hooks, log_dir):
        assert hooks.session_dir is not None
        assert hooks.session_dir.exists()

    def test_start_session_creates_metadata(self, hooks):
        metadata_file = hooks.session_dir / "metadata.json"
        assert metadata_file.exists()
        with open(metadata_file) as f:
            data = json.load(f)
        assert data["goal"] == "Test goal"
        assert data["session_id"] == "test"

    @pytest.mark.asyncio
    async def test_pre_tool_use_logs_to_jsonl(self, hooks):
        await hooks.pre_tool_use(
            {"tool_name": "mcp__prediction__decima_predict"},
            "tool-1",
            {},
        )

        assert hooks.tool_calls_file.exists()
        with open(hooks.tool_calls_file) as f:
            lines = f.readlines()
        assert len(lines) == 1
        record = json.loads(lines[0])
        assert record["event"] == "tool_start"

    @pytest.mark.asyncio
    async def test_post_tool_use_logs_to_jsonl(self, hooks):
        await hooks.pre_tool_use(
            {"tool_name": "mcp__prediction__decima_predict"},
            "tool-1",
            {},
        )
        await hooks.post_tool_use(
            {"tool_name": "mcp__prediction__decima_predict", "is_error": False},
            "tool-1",
            {},
        )

        with open(hooks.tool_calls_file) as f:
            lines = f.readlines()
        assert len(lines) == 2
        assert json.loads(lines[1])["event"] == "tool_end"

    def test_save_trace_creates_files(self, hooks):
        hooks.save_trace()

        assert (hooks.session_dir / "reasoning_trace.json").exists()
        assert (hooks.session_dir / "transcript.md").exists()
        assert (hooks.session_dir / "methods_summary.md").exists()

    def test_end_session_updates_metadata(self, hooks):
        hooks.end_session()

        with open(hooks.session_dir / "metadata.json") as f:
            data = json.load(f)
        assert "end_time" in data

    def test_disabled_logging(self):
        """Hooks with no log_dir should not crash."""
        h = FileLoggingHooks(log_dir=None)
        h.start_session("test", "Test")
        h.save_trace()
        h.end_session()
        # Should complete without errors

    def test_finalize_subagent_logs_split_by_role(self, hooks):
        """PR #134 follow-up: split observation_log.jsonl by agent_role tag.

        When `_process_message` has tagged each record with `agent_role` /
        `agent_id` from `parent_tool_use_id`, the session-end finalizer
        should emit one `{role}_observation_log.jsonl` per non-empty role.
        """
        log = hooks.observation_log_file
        records = [
            {  # orchestrator (no role)
                "step": 1, "tool": "Task", "args_summary": "{}",
                "reasoning": "delegate biology", "agent_role": "", "agent_id": "",
            },
            {
                "step": 2, "tool": "atlas_search", "args_summary": '{"q":"MHB"}',
                "reasoning": "checking atlas", "agent_role": "biologist", "agent_id": "task_1",
            },
            {
                "step": 3, "tool": "de_analysis", "args_summary": "{}",
                "reasoning": "DE next", "agent_role": "biologist", "agent_id": "task_1",
            },
            {
                "step": 4, "tool": "predict_activity", "args_summary": "{}",
                "reasoning": "forward pass", "agent_role": "ml-scientist", "agent_id": "task_2",
            },
        ]
        with open(log, "w") as f:
            for r in records:
                f.write(json.dumps(r) + "\n")

        summary = hooks.finalize_subagent_observation_logs()

        assert summary["source"] == "live"
        bio_log = hooks.session_dir / "biologist_observation_log.jsonl"
        ml_log = hooks.session_dir / "ml-scientist_observation_log.jsonl"
        assert bio_log.exists()
        assert ml_log.exists()

        bio_lines = bio_log.read_text().splitlines()
        assert len(bio_lines) == 2
        assert json.loads(bio_lines[0])["tool"] == "atlas_search"
        assert json.loads(bio_lines[1])["tool"] == "de_analysis"

        ml_lines = ml_log.read_text().splitlines()
        assert len(ml_lines) == 1
        assert json.loads(ml_lines[0])["tool"] == "predict_activity"

        # Orchestrator-only record must NOT spawn a separate file
        assert not (hooks.session_dir / "_observation_log.jsonl").exists()

    def test_finalize_subagent_logs_no_tags_no_files(self, hooks):
        """If no record carries agent_role and no transcripts captured,
        the finalizer is a no-op (source=='none')."""
        log = hooks.observation_log_file
        with open(log, "w") as f:
            f.write(json.dumps({
                "step": 1, "tool": "atlas_search", "agent_role": "", "agent_id": "",
            }) + "\n")
        summary = hooks.finalize_subagent_observation_logs()
        assert summary["source"] == "none"
        assert summary["subagent_logs_written"] == []

    def test_record_step_reasoning_propagates_to_next_call(self, hooks):
        """PR #134 Option 1: record_step entries are stripped from
        per-role logs and their reasoning is spliced into the next
        sibling sub-agent tool call's reasoning field."""
        log = hooks.observation_log_file
        records = [
            # Orchestrator-level Task call (untouched)
            {"step": 1, "tool": "Task", "agent_role": "", "agent_id": "",
             "args_summary": "{}", "reasoning": "delegating to biologist"},
            # Biologist's reasoning capture before atlas_search
            {"step": 2, "tool": "record_step", "agent_role": "biologist",
             "agent_id": "task_1",
             "args_summary": json.dumps({
                 "role": "biologist",
                 "reasoning": "Checking the atlas for MHB coverage at 16hpf",
                 "intended_tool": "atlas_search",
                 "intended_args_summary": "celltype=MHB tp=16hpf",
             }),
             "reasoning": ""},
            # The actual atlas_search — currently empty reasoning
            {"step": 3, "tool": "atlas_search", "agent_role": "biologist",
             "agent_id": "task_1",
             "args_summary": '{"celltype": "MHB"}', "reasoning": ""},
            # Biologist's reasoning before de_analysis
            {"step": 4, "tool": "record_step", "agent_role": "biologist",
             "agent_id": "task_1",
             "args_summary": json.dumps({
                 "role": "biologist",
                 "reasoning": "DE analysis next to rank marker genes",
                 "intended_tool": "de_analysis",
                 "intended_args_summary": "celltype=MHB ranking=lfc",
             }),
             "reasoning": ""},
            {"step": 5, "tool": "de_analysis", "agent_role": "biologist",
             "agent_id": "task_1",
             "args_summary": "{}", "reasoning": ""},
        ]
        with open(log, "w") as f:
            for r in records:
                f.write(json.dumps(r) + "\n")

        summary = hooks.finalize_subagent_observation_logs()
        assert summary["source"] == "live"

        bio_log = hooks.session_dir / "biologist_observation_log.jsonl"
        assert bio_log.exists()
        lines = bio_log.read_text().splitlines()
        # record_step entries stripped → 2 entries (atlas_search + de_analysis)
        assert len(lines) == 2
        atlas = json.loads(lines[0])
        de = json.loads(lines[1])
        assert atlas["tool"] == "atlas_search"
        assert "atlas for MHB coverage" in atlas["reasoning"]
        assert de["tool"] == "de_analysis"
        assert "DE analysis next" in de["reasoning"]

        # Main log also rewritten: record_step entries dropped,
        # reasoning propagated to next sibling.
        main = log.read_text().splitlines()
        assert len(main) == 3  # 1 orchestrator + 2 real sub-agent calls
        main_entries = [json.loads(l) for l in main]
        tools = [e["tool"] for e in main_entries]
        assert "record_step" not in tools
        assert tools == ["Task", "atlas_search", "de_analysis"]
        # Reasoning back-filled in main log too
        assert "atlas for MHB coverage" in main_entries[1]["reasoning"]
        assert "DE analysis next" in main_entries[2]["reasoning"]
        # Orchestrator's own reasoning untouched
        assert main_entries[0]["reasoning"] == "delegating to biologist"

    def test_record_step_never_overwrites_existing_reasoning(self, hooks):
        """If a tool call already has reasoning (e.g. orchestrator-level
        call accidentally tagged), record_step must not overwrite it."""
        log = hooks.observation_log_file
        records = [
            {"step": 1, "tool": "record_step", "agent_role": "biologist",
             "agent_id": "task_1",
             "args_summary": json.dumps({
                 "role": "biologist",
                 "reasoning": "this should not appear",
                 "intended_tool": "atlas_search",
             }),
             "reasoning": ""},
            {"step": 2, "tool": "atlas_search", "agent_role": "biologist",
             "agent_id": "task_1",
             "args_summary": "{}", "reasoning": "PRE-EXISTING REASONING"},
        ]
        with open(log, "w") as f:
            for r in records:
                f.write(json.dumps(r) + "\n")
        hooks.finalize_subagent_observation_logs()
        bio = (hooks.session_dir / "biologist_observation_log.jsonl").read_text().splitlines()
        rec = json.loads(bio[0])
        assert rec["reasoning"] == "PRE-EXISTING REASONING"

    def test_start_session_sets_agenticcre_session_dir_env(self, log_dir, monkeypatch):
        """PR #134 Option 1: the record_step MCP tool reads
        AGENTICCRE_SESSION_DIR — start_session must export it so the
        in-process MCP server resolves the right output path."""
        import os
        monkeypatch.delenv("AGENTICCRE_SESSION_DIR", raising=False)
        h = FileLoggingHooks(log_dir=log_dir, session_id="envprobe", goal="x")
        h.start_session("envprobe", "x", "claude-sonnet-4-5")
        assert os.environ.get("AGENTICCRE_SESSION_DIR") == str(h.session_dir)
        h.end_session()
        assert "AGENTICCRE_SESSION_DIR" not in os.environ

    def test_end_session_restores_previous_session_dir_env(self, log_dir, monkeypatch):
        import os
        monkeypatch.setenv("AGENTICCRE_SESSION_DIR", "/previous/session")
        h = FileLoggingHooks(log_dir=log_dir, session_id="envprobe", goal="x")

        h.start_session("envprobe", "x", "claude-sonnet-4-5")
        assert os.environ["AGENTICCRE_SESSION_DIR"] == str(h.session_dir)
        h.end_session()

        assert os.environ["AGENTICCRE_SESSION_DIR"] == "/previous/session"

    def test_nested_sessions_restore_environment_stack(self, log_dir, monkeypatch):
        import os
        monkeypatch.delenv("AGENTICCRE_SESSION_DIR", raising=False)
        outer = FileLoggingHooks(log_dir=log_dir, session_id="outer", goal="x")
        inner = FileLoggingHooks(log_dir=log_dir, session_id="inner", goal="x")

        outer.start_session("outer", "x")
        outer_dir = str(outer.session_dir)
        inner.start_session("inner", "x")
        inner.end_session()
        assert os.environ["AGENTICCRE_SESSION_DIR"] == outer_dir
        outer.end_session()
        assert "AGENTICCRE_SESSION_DIR" not in os.environ

    def test_long_reasoning_propagates_via_role_reasoning_jsonl(self, hooks):
        """The first dry-run revealed that 74% of record_step args
        exceeded the 500-char truncation cap in args_summary. The
        merge must therefore prefer the untruncated
        ``{role}_reasoning.jsonl`` source written directly by the
        MCP tool. This test creates a long reasoning that would lose
        in the truncation fallback path and verifies it survives."""
        # Build a multi-sentence reasoning that's well over the 500-char
        # cap when serialized with role + intended_tool + intended_args.
        long_reasoning = (
            "I need to confirm that the Zebrahub atlas has midbrain-"
            "hindbrain-boundary coverage at the 16hpf developmental "
            "timepoint. Zebrahub is the default zebrafish multi-omic "
            "atlas for this lab, and the celltype label may vary "
            "slightly between MHB, midbrain hindbrain boundary, and "
            "midbrain-hindbrain boundary. If the atlas does not have "
            "this celltype at all, I will fall back to literature "
            "markers and a TSS-proximal extraction strategy with the "
            "standard 1kb window. This matches the recorded dry-run "
            "pattern where 74% of reasoning fields exceeded the cap."
        )
        assert len(long_reasoning) > 500

        # Write the per-role reasoning file directly (simulates what the
        # record_step MCP tool would write during a real run).
        with open(hooks.session_dir / "biologist_reasoning.jsonl", "w") as f:
            f.write(json.dumps({
                "timestamp": "2026-05-11T00:00:00",
                "role": "biologist",
                "reasoning": long_reasoning,
                "intended_tool": "atlas_search",
                "intended_args_summary": "celltype=MHB tp=16hpf",
            }) + "\n")

        # Observation log: record_step entry (with TRUNCATED args), then
        # the real atlas_search call.
        records = [
            {"step": 1, "tool": "record_step", "agent_role": "biologist",
             "agent_id": "task_1",
             "args_summary": json.dumps({
                 "role": "biologist",
                 "reasoning": long_reasoning,
             }, sort_keys=True)[:497] + "...",  # truncated!
             "reasoning": ""},
            {"step": 2, "tool": "atlas_search", "agent_role": "biologist",
             "agent_id": "task_1",
             "args_summary": '{"celltype": "MHB"}', "reasoning": ""},
        ]
        with open(hooks.observation_log_file, "w") as f:
            for r in records:
                f.write(json.dumps(r) + "\n")

        hooks.finalize_subagent_observation_logs()

        bio = (hooks.session_dir / "biologist_observation_log.jsonl").read_text().splitlines()
        assert len(bio) == 1
        rec = json.loads(bio[0])
        assert rec["tool"] == "atlas_search"
        # The full untruncated reasoning lands here, NOT the broken
        # truncated args_summary fallback.
        assert rec["reasoning"] == long_reasoning

    def test_end_session_auto_runs_review(self, hooks):
        """``end_session`` should call ``review_session`` after
        ``finalize_subagent_observation_logs`` so per-role review
        Markdown + grading CSV land in the bundle automatically.
        """
        # Seed observation_log with one biologist sub-agent call so the
        # finalizer has something to split + review.
        with open(hooks.observation_log_file, "w") as f:
            f.write(json.dumps({
                "step": 1, "tool": "atlas_search",
                "agent_role": "biologist", "agent_id": "t1",
                "args_summary": '{"celltype": "MHB"}',
                "reasoning": "checking atlas coverage",
                "result_summary": "667 cells",
            }) + "\n")

        hooks.end_session()

        # Review artifacts should be on disk.
        assert (hooks.session_dir / "biologist_reasoning_review.md").exists()
        assert (hooks.session_dir / "reasoning_summary.md").exists()
        assert (hooks.session_dir / "reasoning_grading.csv").exists()

    def test_end_session_review_failure_does_not_raise(self, hooks, monkeypatch):
        """An exception from ``review_session`` must NOT propagate out
        of ``end_session`` — session finalization is best-effort."""
        # Seed minimum data so review_session is reached.
        with open(hooks.observation_log_file, "w") as f:
            f.write(json.dumps({
                "step": 1, "tool": "atlas_search",
                "agent_role": "biologist", "agent_id": "t1",
                "args_summary": "{}", "reasoning": "x", "result_summary": "y",
            }) + "\n")

        from agenticcre.cli import review as review_mod

        def _explode(*_, **__):
            raise RuntimeError("synthetic failure")
        monkeypatch.setattr(review_mod, "review_session", _explode)

        # Must not raise
        hooks.end_session()

    def test_end_session_no_per_role_logs_skips_review(self, hooks):
        """If finalize_subagent produced no per-role files (orchestrator-
        only run), review_session raises FileNotFoundError internally —
        the end_session swallow path keeps things quiet."""
        # No observation_log entries → no per-role files → no review.
        hooks.end_session()
        # Confirm no review artifacts were created.
        assert not (hooks.session_dir / "reasoning_summary.md").exists()
        assert not (hooks.session_dir / "reasoning_grading.csv").exists()

    def test_queue_path_does_not_leak_reasoning_across_tools(self, hooks):
        """Regression for a bug surfaced by job 32644217: when an agent
        records intent for tool A but ends up calling tool B before
        tool A, the recorded reasoning must NOT attach to tool B.
        With a queue file present, matching is strictly by
        intended_tool — no cross-tool fallback."""
        with open(hooks.session_dir / "biologist_reasoning.jsonl", "w") as f:
            f.write(json.dumps({
                "role": "biologist",
                "reasoning": "DE analysis to rank markers",
                "intended_tool": "de_analysis",
            }) + "\n")

        records = [
            # The agent recorded intent for de_analysis, then made
            # an UNRELATED atac_check_availability call FIRST.
            {"step": 1, "tool": "record_step", "agent_role": "biologist",
             "agent_id": "t1", "args_summary": "{}", "reasoning": ""},
            {"step": 2, "tool": "atac_check_availability",
             "agent_role": "biologist", "agent_id": "t1",
             "args_summary": "{}", "reasoning": ""},
            {"step": 3, "tool": "de_analysis", "agent_role": "biologist",
             "agent_id": "t1", "args_summary": "{}", "reasoning": ""},
        ]
        with open(hooks.observation_log_file, "w") as f:
            for r in records:
                f.write(json.dumps(r) + "\n")

        hooks.finalize_subagent_observation_logs()
        bio = (hooks.session_dir / "biologist_observation_log.jsonl").read_text().splitlines()
        entries = [json.loads(l) for l in bio]
        by_tool = {e["tool"]: e["reasoning"] for e in entries}
        # atac_check_availability must NOT inherit the de_analysis reasoning
        assert by_tool["atac_check_availability"] == ""
        assert "DE analysis" in by_tool["de_analysis"]

    def test_queue_matches_by_intended_tool(self, hooks):
        """When the agent records multiple reasons in succession, each
        attaches to its matching intended_tool (FIFO within a tool name),
        not to whichever real call happens to come next."""
        # Two record_step calls; agent might emit them both then run
        # the tools in either order — match should be by intended_tool.
        with open(hooks.session_dir / "comp-biologist_reasoning.jsonl", "w") as f:
            f.write(json.dumps({
                "role": "comp-biologist",
                "reasoning": "scan for OTX2/EN motifs first",
                "intended_tool": "fimo_scan",
            }) + "\n")
            f.write(json.dumps({
                "role": "comp-biologist",
                "reasoning": "re-predict to validate ISM scores",
                "intended_tool": "predict_activity",
            }) + "\n")

        records = [
            # Note reversed call order
            {"step": 1, "tool": "predict_activity", "agent_role": "comp-biologist",
             "agent_id": "t1", "args_summary": "{}", "reasoning": ""},
            {"step": 2, "tool": "fimo_scan", "agent_role": "comp-biologist",
             "agent_id": "t1", "args_summary": "{}", "reasoning": ""},
        ]
        with open(hooks.observation_log_file, "w") as f:
            for r in records:
                f.write(json.dumps(r) + "\n")

        hooks.finalize_subagent_observation_logs()
        cb = (hooks.session_dir / "comp-biologist_observation_log.jsonl").read_text().splitlines()
        entries = [json.loads(l) for l in cb]
        by_tool = {e["tool"]: e["reasoning"] for e in entries}
        assert "re-predict" in by_tool["predict_activity"]
        assert "OTX2/EN motifs" in by_tool["fimo_scan"]
