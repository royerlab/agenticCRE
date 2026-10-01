"""
Integration tests for the SDK migration.

Tests the full workflow with mocked MCP servers:
1. AgenticCREAgent constructs valid options
2. Reasoning hooks capture tool calls
3. File logging produces expected audit trail
4. DesignResult assembles correctly from tool outputs
5. Feature parity with old agent loop
"""

import asyncio
import json
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agenticcre.agent import AgenticCREAgent
from agenticcre.hooks import FileLoggingHooks, ReasoningCaptureHooks
from agenticcre.sdk.result import DesignResult, ReasoningTrace, SequenceProvenance


class TestReasoningHooksIntegration:
    """Test that hooks correctly build a trace through a sequence of tool calls."""

    @pytest.mark.asyncio
    async def test_full_trace_from_tool_sequence(self):
        """Simulate a design workflow: filter → optimize → predict → jaspar."""
        hooks = ReasoningCaptureHooks(session_id="integration-1", goal="Design myotome enhancer")

        # Step 1: filter_tasks (LOW risk)
        await hooks.pre_tool_use(
            {"tool_name": "mcp__prediction__decima_filter_tasks", "tool_input": {"target_celltype": "myotome"}},
            "call-1", {},
        )
        await hooks.post_tool_use(
            {"tool_name": "mcp__prediction__decima_filter_tasks", "is_error": False, "tool_result": "5 targets"},
            "call-1", {},
        )

        # Step 2: decima_optimize (HIGH risk)
        await hooks.pre_tool_use(
            {"tool_name": "mcp__optimization__decima_optimize", "tool_input": {"target_celltype": "myotome"}},
            "call-2", {},
        )
        await hooks.post_tool_use(
            {"tool_name": "mcp__optimization__decima_optimize", "is_error": False, "tool_result": "best_score=0.7"},
            "call-2", {},
        )

        # Step 3: decima_predict (MEDIUM risk)
        await hooks.pre_tool_use(
            {"tool_name": "mcp__prediction__decima_predict", "tool_input": {"sequence": "ATCG" * 50}},
            "call-3", {},
        )
        await hooks.post_tool_use(
            {"tool_name": "mcp__prediction__decima_predict", "is_error": False},
            "call-3", {},
        )

        # Step 4: jaspar_scan (MEDIUM risk)
        await hooks.pre_tool_use(
            {"tool_name": "mcp__analysis__jaspar_scan", "tool_input": {"sequence": "ATCG" * 50}},
            "call-4", {},
        )
        await hooks.post_tool_use(
            {"tool_name": "mcp__analysis__jaspar_scan", "is_error": False},
            "call-4", {},
        )

        # Verify trace
        trace = hooks.get_trace()
        assert len(trace.steps) == 4
        assert trace.steps[0].risk_tier == "LOW"
        assert trace.steps[1].risk_tier == "HIGH"
        assert trace.steps[2].risk_tier == "MEDIUM"
        assert trace.steps[3].risk_tier == "MEDIUM"
        assert all(s.outcome == "success" for s in trace.steps)

        # Verify summary works
        summary = trace.summary()
        assert "4" in summary  # 4 steps
        assert "4/4" in summary  # success rate

        # Verify methods summary works
        methods = trace.generate_methods_summary()
        assert "4 steps" in methods

    @pytest.mark.asyncio
    async def test_trace_with_failure(self):
        """Test that failures are recorded correctly."""
        hooks = ReasoningCaptureHooks(session_id="integration-2", goal="Test failure")

        await hooks.pre_tool_use(
            {"tool_name": "mcp__optimization__decima_optimize"},
            "call-1", {},
        )
        await hooks.post_tool_use_failure(
            {"tool_name": "mcp__optimization__decima_optimize", "error": "GPU OOM"},
            "call-1", {},
        )

        trace = hooks.get_trace()
        assert trace.steps[0].outcome == "failure"
        assert "0/1" in trace.summary()  # 0 successes

    @pytest.mark.asyncio
    async def test_trace_with_delegation(self):
        """Test subagent delegation tracking."""
        hooks = ReasoningCaptureHooks(session_id="integration-3", goal="Test delegation")

        await hooks.on_subagent_start({"agent_type": "biologist-agent", "agent_id": "agent-1"}, "agent-1", {})
        await hooks.pre_tool_use(
            {"tool_name": "mcp__optimization__decima_optimize"},
            "call-1", {},
        )
        await hooks.post_tool_use(
            {"tool_name": "mcp__optimization__decima_optimize", "is_error": False},
            "call-1", {},
        )
        await hooks.on_subagent_stop({}, "agent-1", {})

        trace = hooks.get_trace()
        assert len(trace.metadata.get("delegations", [])) == 1
        delegation = trace.metadata["delegations"][0]
        assert delegation["agent_type"] == "biologist-agent"
        assert "completed_at" in delegation


class TestFileLoggingIntegration:
    """Test that FileLoggingHooks creates a complete audit trail."""

    @pytest.mark.asyncio
    async def test_full_session_logging(self):
        """Run a simulated session and verify all log files are created."""
        with tempfile.TemporaryDirectory() as log_dir:
            hooks = FileLoggingHooks(log_dir=log_dir, session_id="log-test")
            hooks.start_session("log-test", "Design myotome enhancer", "claude-sonnet-4-5")

            # Simulate tool calls
            await hooks.pre_tool_use(
                {"tool_name": "mcp__prediction__decima_filter_tasks"},
                "call-1", {},
            )
            await hooks.post_tool_use(
                {"tool_name": "mcp__prediction__decima_filter_tasks", "is_error": False},
                "call-1", {},
            )

            await hooks.pre_tool_use(
                {"tool_name": "mcp__optimization__decima_optimize"},
                "call-2", {},
            )
            await hooks.post_tool_use(
                {"tool_name": "mcp__optimization__decima_optimize", "is_error": False},
                "call-2", {},
            )

            # End session
            result = DesignResult(
                designed_sequence="ATCG" * 50,
                sequence_provenance=SequenceProvenance.TOOL.value,
                target_celltype="myotome",
                status="designed",
                success=True,
            )
            hooks.end_session(result)

            # Verify files
            session_dir = hooks.session_dir
            assert (session_dir / "metadata.json").exists()
            assert (session_dir / "tool_calls.jsonl").exists()
            assert (session_dir / "reasoning_trace.json").exists()
            assert (session_dir / "transcript.md").exists()
            assert (session_dir / "methods_summary.md").exists()
            assert (session_dir / "result_summary.txt").exists()

            # Verify metadata has both start and end times
            with open(session_dir / "metadata.json") as f:
                metadata = json.load(f)
            assert "start_time" in metadata
            assert "end_time" in metadata
            assert metadata["status"] == "designed"

            # Verify tool_calls.jsonl has 4 entries (2 starts + 2 ends)
            with open(session_dir / "tool_calls.jsonl") as f:
                lines = f.readlines()
            assert len(lines) == 4

            # Verify reasoning trace is valid JSON
            with open(session_dir / "reasoning_trace.json") as f:
                trace_data = json.load(f)
            assert trace_data["goal"] == "Design myotome enhancer"
            assert len(trace_data["steps"]) == 2


class TestAgentResultAssembly:
    """Test that AgenticCREAgent correctly assembles DesignResult."""

    def test_result_from_multiple_tool_calls(self):
        """Simulate a design workflow and verify result assembly."""
        agent = AgenticCREAgent()

        # Simulate tool calls
        agent._result.tool_calls = [
            {
                "tool_name": "mcp__prediction__decima_filter_tasks",
                "tool_input": {"target_celltype": "myotome"},
                "tool_output": {"target_count": 5, "background_count": 299},
            },
            {
                "tool_name": "mcp__optimization__decima_optimize",
                "tool_input": {"target_celltype": "myotome"},
                "tool_output": {
                    "best_sequence": "ATCG" * 50,
                    "best_score": 0.72,
                    "start_score": 0.05,
                    "improvement": 0.67,
                    "target_mean": 0.85,
                    "background_mean": 0.13,
                },
            },
            {
                "tool_name": "mcp__prediction__decima_predict",
                "tool_input": {"sequence": "ATCG" * 50},
                "tool_output": {"mean": 0.42, "max": 0.85, "min": 0.01},
            },
            {
                "tool_name": "mcp__analysis__jaspar_scan",
                "tool_input": {"sequence": "ATCG" * 50},
                "tool_output": {
                    "motifs": [{"tf_name": "MYOD1", "score": 12.5}],
                    "n_motifs": 1,
                },
            },
        ]

        result = agent.get_design_result()

        assert result.designed_sequence == "ATCG" * 50
        assert result.scores["specificity"] == 0.72
        assert result.scores["improvement"] == 0.67
        assert result.metadata["last_prediction"]["mean"] == 0.42
        assert result.metadata["n_motifs_found"] == 1
        assert result.status == "designed"
        assert result.success is True
        assert result.reasoning is not None

    def test_result_with_no_optimization(self):
        """Analysis-only workflow should still produce a valid result."""
        agent = AgenticCREAgent()
        agent._result.tool_calls = [
            {
                "tool_name": "mcp__prediction__decima_predict",
                "tool_input": {"sequence": "ATCG" * 50},
                "tool_output": {"mean": 0.42, "max": 0.85, "min": 0.01},
            },
        ]

        result = agent.get_design_result()
        assert result.designed_sequence is None
        assert result.status == "completed"

    def test_result_with_error_tool_calls(self):
        """An unrecovered optimizer error must not look like completion."""
        agent = AgenticCREAgent()
        agent._result.tool_calls = [
            {
                "tool_name": "mcp__optimization__decima_optimize",
                "tool_input": {"target_celltype": "myotome"},
                "tool_output": {"error": "GPU timeout after 600s"},
            },
        ]

        result = agent.get_design_result()
        assert result.designed_sequence is None
        assert result.status == "failed"
        assert result.success is False
        assert result.error_message == "GPU timeout after 600s"


class TestFeatureParity:
    """
    Tests ensuring the new SDK agent has feature parity with the old client.

    These test that key behaviors are preserved:
    1. Result extraction from each tool type
    2. MCP prefix handling
    3. Status determination logic
    """

    def test_decima_optimize_extraction_matches_old(self):
        """_extract_tool_result should produce same scores as old _extract_results."""
        agent = AgenticCREAgent()
        output = {
            "best_sequence": "GCTA" * 50,
            "best_score": 0.65,
            "start_score": 0.10,
            "improvement": 0.55,
            "target_mean": 0.75,
            "background_mean": 0.10,
        }

        agent._extract_tool_result("decima_optimize", output)

        assert agent._result.designed_sequence == "GCTA" * 50
        assert agent._result.scores["specificity"] == 0.65
        assert agent._result.scores["start_score"] == 0.10
        assert agent._result.scores["improvement"] == 0.55
        assert agent._result.scores["target_mean"] == 0.75
        assert agent._result.scores["background_mean"] == 0.10

    def test_similarity_optimize_extraction_has_method(self):
        agent = AgenticCREAgent()
        output = {
            "best_sequence": "GCTA" * 50,
            "best_score": 0.50,
            "similarity": 0.85,
        }

        agent._extract_tool_result("similarity_optimize", output)

        assert agent._result.metadata["optimization_method"] == "similarity_weighted"
        assert agent._result.scores["sequence_similarity"] == 0.85

    def test_multi_init_extraction_has_method(self):
        agent = AgenticCREAgent()
        output = {"best_sequence": "ATCG" * 50, "best_score": 0.60}

        agent._extract_tool_result("multi_init_optimize", output)

        assert agent._result.metadata["optimization_method"] == "multi_init"

    def test_jaspar_metadata_extraction(self):
        agent = AgenticCREAgent()
        output = {"motifs": [{"tf": "SOX2"}, {"tf": "MYOD1"}], "n_motifs": 2}

        agent._extract_tool_result("jaspar_scan", output)

        assert agent._result.metadata["n_motifs_found"] == 2
        assert len(agent._result.metadata["jaspar_motifs"]) == 2

    def test_polygraph_score_extraction(self):
        agent = AgenticCREAgent()
        output = {"scores": [{"naturalness": 0.75}]}

        agent._extract_tool_result("polygraph_score", output)

        assert agent._result.scores["naturalness"] == 0.75
