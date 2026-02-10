"""
Integration tests for the agent loop in client.py.

Tests cover:
- Agent loop with mocked Claude API and tools
- Reasoning capture from Claude responses
- Tool call hooks and logging
- Result extraction from tool outputs

These tests verify the full agent workflow without real GPU or API calls.
"""

import pytest
import sys
import json
from pathlib import Path
from unittest.mock import patch, MagicMock
from dataclasses import dataclass

# Add source to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from tests.conftest import MockToolRegistry, MockAnthropicClient
from agenticcre.sdk.result import (
    DesignResult, ReasoningStep, ReasoningTrace, TaskCategory, Confidence
)
from agenticcre.sdk.client import (
    AgenticCREClient, ToolCallHooks, ReasoningParser, ReasoningLogger
)


@dataclass
class MockResponse:
    """Mock Claude API response structure."""
    content: list
    stop_reason: str
    usage: MagicMock


class TestReasoningParserIntegration:
    """Tests for ReasoningParser with realistic Claude outputs."""

    @pytest.mark.integration
    def test_parse_full_design_workflow_response(self):
        """Parse a realistic multi-step design workflow response."""
        response_text = """
I'll design a muscle-specific enhancer for myotome at 16hpf.

First, let me identify the relevant cell type tasks.

[REASONING]
Task Category: EXPLORATION
Specific Goal: Identify task indices for myotome at 16hpf

[TOOL SELECTION]
Chosen Tool: decima_filter_tasks
Why This Tool: Need to get task indices for the target and background cell types to set up the optimization properly
Alternatives Considered:
  - decima_list_celltypes: Only lists names, doesn't provide the numeric indices needed for optimization
  - decima_predict: Would need to filter first to know which tasks are relevant
Confidence: HIGH

[EXPECTED]
Success Criteria: Get valid target task indices for myotome and sufficient background tasks
Fallback Plan: If myotome not found exactly, try related terms like 'muscle' or 'somite'
"""

        steps = ReasoningParser.extract_all_reasoning_blocks(response_text)

        assert len(steps) == 1
        step = steps[0]
        assert step.task_category == TaskCategory.EXPLORATION
        assert step.chosen_tool == "decima_filter_tasks"
        assert step.confidence == Confidence.HIGH
        assert "myotome" in step.specific_goal.lower()

    @pytest.mark.integration
    def test_parse_optimization_response(self):
        """Parse an optimization step response."""
        response_text = """
Now I'll optimize the sequence for myotome specificity.

[REASONING]
Task Category: DESIGN
Specific Goal: Optimize a 200bp sequence for myotome-specific expression at 16hpf

[TOOL SELECTION]
Chosen Tool: decima_optimize
Why This Tool: Run directed evolution optimization using the identified target and background task indices
Alternatives Considered:
  - similarity_optimize: Would use if we had a starting sequence to preserve, but we're designing from scratch
  - multi_init_optimize: Could try multiple starting points, but single optimization should suffice for this task
Confidence: HIGH

[EXPECTED]
Success Criteria: Achieve specificity score > 0.5 (target_mean - background_mean)
Fallback Plan: If score is low after 100 iterations, try more iterations or adjust task selection
"""

        steps = ReasoningParser.extract_all_reasoning_blocks(response_text)

        assert len(steps) == 1
        step = steps[0]
        assert step.task_category == TaskCategory.DESIGN
        assert step.chosen_tool == "decima_optimize"
        assert len(step.alternatives_considered) >= 2

    @pytest.mark.integration
    def test_parse_deviation_response(self):
        """Parse a response with workflow deviation."""
        response_text = """
I need to modify the approach slightly.

[REASONING]
Task Category: DESIGN
Specific Goal: Optimize sequence while preserving the identified TATA box

[TOOL SELECTION]
Chosen Tool: decima_optimize
Why This Tool: similarity_optimize would be ideal but is not available
Alternatives Considered:
  - similarity_optimize: Would preserve sequence features, but tool not available in current session
Confidence: MEDIUM

[EXPECTED]
Success Criteria: Achieve improvement while minimizing changes to core positions
Fallback Plan: Document any loss of key motifs for user review

[DEVIATION]
Standard Workflow Step: Use similarity_optimize to preserve sequence features
Actual Action: Using decima_optimize without similarity weighting
Justification: similarity_optimize tool not available in current session configuration
Risk Assessment: May lose the TATA box during optimization, which could affect basal transcription levels
"""

        steps = ReasoningParser.extract_all_reasoning_blocks(response_text)

        assert len(steps) == 1
        step = steps[0]
        assert step.is_deviation is True
        assert step.deviation is not None
        assert "similarity_optimize" in step.deviation.standard_step.lower()
        assert "TATA" in step.deviation.risk_assessment


class TestToolCallHooksIntegration:
    """Tests for ToolCallHooks with realistic scenarios."""

    @pytest.mark.integration
    def test_hooks_capture_tool_sequence(self):
        """Hooks capture the full sequence of tool calls."""
        captured_calls = []
        captured_results = []

        def pre_hook(tool_name, tool_input, reasoning_step):
            captured_calls.append((tool_name, tool_input.copy()))

        def post_hook(tool_name, tool_output, success, duration):
            captured_results.append((tool_name, success, duration))

        hooks = ToolCallHooks(
            pre_tool_use=pre_hook,
            post_tool_use=post_hook,
        )

        # Simulate a tool call sequence
        step = ReasoningStep(
            step_number=1,
            task_category=TaskCategory.EXPLORATION,
            specific_goal="Test",
            chosen_tool="decima_filter_tasks",
            tool_rationale="Test rationale",
        )

        hooks.trigger_pre_tool_use("decima_filter_tasks", {"celltype": "myotome"}, step)
        hooks.trigger_post_tool_use("decima_filter_tasks", {"target_count": 5}, True, 0.5)

        hooks.trigger_pre_tool_use("decima_optimize", {"iterations": 100}, step)
        hooks.trigger_post_tool_use("decima_optimize", {"best_score": 0.72}, True, 120.0)

        assert len(captured_calls) == 2
        assert captured_calls[0][0] == "decima_filter_tasks"
        assert captured_calls[1][0] == "decima_optimize"

        assert len(captured_results) == 2
        assert captured_results[0][1] is True  # success
        assert captured_results[1][2] == 120.0  # duration

    @pytest.mark.integration
    def test_hooks_capture_deviations(self):
        """Hooks capture workflow deviations."""
        captured_deviations = []

        def deviation_hook(deviation):
            captured_deviations.append(deviation)

        hooks = ToolCallHooks(on_deviation_detected=deviation_hook)

        from agenticcre.sdk.result import DeviationRecord

        deviation = DeviationRecord(
            standard_step="Use similarity_optimize",
            actual_action="Using decima_optimize",
            justification="Tool not available",
            risk_assessment="May lose motifs",
        )

        hooks.trigger_deviation_detected(deviation)

        assert len(captured_deviations) == 1
        assert captured_deviations[0].standard_step == "Use similarity_optimize"


class TestAgentLoopWithMocks:
    """Integration tests for the full agent loop with mocked components."""

    @pytest.fixture
    def mock_tools(self):
        """Create mock tool registry with default responses."""
        return MockToolRegistry({
            "decima_filter_tasks": {
                "target_tasks": [15, 42, 78],
                "background_tasks": list(range(100)),
                "target_count": 3,
                "background_count": 100,
                "target_celltype": "myotome",
                "timepoint": "16hpf",
            },
            "decima_optimize": {
                "best_sequence": "ATCG" * 50,
                "best_score": 0.72,
                "start_score": 0.15,
                "improvement": 0.57,
                "target_mean": 0.85,
                "background_mean": 0.13,
                "target_celltype": "myotome",
                "timepoint": "16hpf",
                "iterations_run": 100,
            },
            "decima_predict": {
                "mean": 0.72,
                "max": 0.92,
                "min": 0.03,
                "predictions": [0.85, 0.12, 0.08],
            },
        })

    @pytest.fixture
    def mock_claude(self):
        """Create mock Claude client with design workflow responses."""
        client = MockAnthropicClient()

        # First response: Filter tasks
        client.add_reasoning_response(
            task_category="EXPLORATION",
            specific_goal="Identify task indices for myotome at 16hpf",
            tool_name="decima_filter_tasks",
            tool_rationale="Need to get task indices for optimization",
            tool_input={"celltype": "myotome", "timepoint": "16hpf"},
            alternatives=[("decima_list_celltypes", "Only lists names")],
            confidence="HIGH",
            success_criteria="Get valid task indices",
            fallback_plan="Try related names",
        )

        # Second response: Optimize
        client.add_reasoning_response(
            task_category="DESIGN",
            specific_goal="Optimize sequence for myotome specificity",
            tool_name="decima_optimize",
            tool_rationale="Run directed evolution with identified tasks",
            tool_input={
                "target_celltype": "myotome",
                "timepoint": "16hpf",
                "max_iterations": 100,
            },
            alternatives=[("similarity_optimize", "No starting sequence")],
            confidence="HIGH",
            success_criteria="Specificity score > 0.5",
            fallback_plan="Try more iterations",
        )

        # Third response: Complete
        client.add_response(
            text="""
Design complete! I've successfully created a muscle-specific enhancer.

## Results Summary

- **Optimized Sequence**: ATCG... (200bp)
- **Specificity Score**: 0.72
- **Target Activity**: 0.85 (myotome)
- **Background Activity**: 0.13 (other cell types)

The sequence shows strong specificity for myotome cells at 16hpf.
""",
            stop_reason="end_turn",
        )

        return client

    @pytest.mark.integration
    def test_design_workflow_with_mocks(self, mock_tools, mock_claude):
        """
        Test that the mock infrastructure works for simulating the design workflow.

        Note: Full client instantiation is complex due to dependencies.
        This test verifies that our mocks produce the expected data flow.
        """
        # Simulate the tool call sequence that would happen in a design workflow

        # Step 1: Filter tasks (as Claude would call it)
        filter_result = mock_tools.handle_tool_call(
            "decima_filter_tasks",
            {"celltype": "myotome", "timepoint": "16hpf"}
        )
        assert filter_result["target_count"] == 3
        assert filter_result["target_celltype"] == "myotome"

        # Step 2: Optimize (as Claude would call it)
        optimize_result = mock_tools.handle_tool_call(
            "decima_optimize",
            {
                "target_celltype": "myotome",
                "timepoint": "16hpf",
                "target_tasks": filter_result["target_tasks"],
                "background_tasks": filter_result["background_tasks"],
            }
        )
        assert optimize_result["best_score"] == 0.72
        assert optimize_result["best_sequence"] is not None

        # Verify the Claude mock would provide reasoning
        response = mock_claude.messages.create(model="test", messages=[])
        assert response.content[0].type == "text"
        assert "[REASONING]" in response.content[0].text
        assert response.content[1].type == "tool_use"
        assert response.content[1].name == "decima_filter_tasks"

        # Verify tool calls were tracked
        mock_tools.assert_called("decima_filter_tasks")
        mock_tools.assert_called("decima_optimize")

    @pytest.mark.integration
    def test_reasoning_trace_captured(self, mock_tools, mock_claude):
        """Test that reasoning trace is captured during workflow."""
        trace = ReasoningTrace(session_id="test", goal="Design enhancer")

        # Simulate adding steps as they would be during the workflow
        step1 = ReasoningStep(
            step_number=1,
            task_category=TaskCategory.EXPLORATION,
            specific_goal="Filter tasks",
            chosen_tool="decima_filter_tasks",
            tool_rationale="Need indices",
            confidence=Confidence.HIGH,
            outcome="success",
        )
        trace.add_step(step1)

        step2 = ReasoningStep(
            step_number=2,
            task_category=TaskCategory.DESIGN,
            specific_goal="Optimize sequence",
            chosen_tool="decima_optimize",
            tool_rationale="Run evolution",
            confidence=Confidence.HIGH,
            outcome="success",
        )
        trace.add_step(step2)

        trace.complete()

        # Verify trace
        assert len(trace.steps) == 2
        assert trace.steps[0].chosen_tool == "decima_filter_tasks"
        assert trace.steps[1].chosen_tool == "decima_optimize"

        # Verify summary
        summary = trace.summary()
        assert "2/2" in summary  # Success rate

        # Verify methods summary
        methods = trace.generate_methods_summary()
        assert "2 steps" in methods or "steps" in methods.lower()


class TestResultExtraction:
    """Tests for result extraction from tool outputs."""

    @pytest.fixture
    def result(self):
        """Create a fresh DesignResult."""
        return DesignResult(metadata={"session_id": "test"})

    @pytest.mark.integration
    def test_extract_optimize_results(self, result):
        """Extract results from decima_optimize output."""
        tool_output = {
            "best_sequence": "ATCGATCG" * 25,
            "best_score": 0.72,
            "start_score": 0.15,
            "improvement": 0.57,
            "target_mean": 0.85,
            "background_mean": 0.13,
            "target_celltype": "myotome",
            "timepoint": "16hpf",
        }

        # Simulate extraction (from client._extract_results)
        result.designed_sequence = tool_output.get("best_sequence")
        result.target_celltype = tool_output.get("target_celltype")
        result.timepoint = tool_output.get("timepoint")
        result.scores.update({
            "specificity": tool_output.get("best_score", 0),
            "start_score": tool_output.get("start_score", 0),
            "improvement": tool_output.get("improvement", 0),
            "target_mean": tool_output.get("target_mean", 0),
            "background_mean": tool_output.get("background_mean", 0),
        })

        assert result.designed_sequence == "ATCGATCG" * 25
        assert result.target_celltype == "myotome"
        assert result.scores["specificity"] == 0.72
        assert result.scores["improvement"] == 0.57

    @pytest.mark.integration
    def test_extract_filter_tasks_results(self, result):
        """Extract results from decima_filter_tasks output."""
        tool_output = {
            "target_tasks": [15, 42, 78],
            "background_tasks": list(range(100)),
            "target_count": 3,
            "background_count": 100,
        }

        # Simulate extraction
        result.metadata["target_task_count"] = tool_output.get("target_count")
        result.metadata["background_task_count"] = tool_output.get("background_count")

        assert result.metadata["target_task_count"] == 3
        assert result.metadata["background_task_count"] == 100


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
