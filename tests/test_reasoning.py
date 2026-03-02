"""
Tests for reasoning capture and transparency features.

Tests cover:
- ReasoningStep and ReasoningTrace dataclasses
- ReasoningParser for extracting reasoning from text
- Coordination helper functions
- ToolCallHooks
- File-based logging
"""

import json
import pytest
import tempfile
from pathlib import Path
from datetime import datetime
import sys

# Add source to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from agenticcre.sdk.result import (
    ReasoningStep, ReasoningTrace, AlternativeConsidered,
    DeviationRecord, TaskCategory, Confidence, ErrorCategory
)
from agenticcre.sdk.client import ReasoningParser, ReasoningLogger, ToolCallHooks
from agenticcre.sdk.agent_definitions import (
    DelegationCriteria, DelegationType, HandoffTemplate,
    should_delegate, select_agent_for_task, create_handoff,
    analyze_task_complexity
)


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def sample_reasoning_step():
    """Create a sample reasoning step."""
    return ReasoningStep(
        step_number=1,
        task_category=TaskCategory.DESIGN,
        specific_goal="Identify task indices for myotome at 16hpf",
        chosen_tool="decima_filter_tasks",
        tool_rationale="Need to get task indices before optimization",
        alternatives_considered=[
            AlternativeConsidered(
                tool_name="decima_list_celltypes",
                reason_not_chosen="Only lists names, doesn't provide indices"
            )
        ],
        confidence=Confidence.HIGH,
        success_criteria="Get valid target and background task indices",
        fallback_plan="Try related cell type names if exact match not found",
        is_deviation=False,
        deviation=None,
        outcome="success",
        outcome_details="Found 5 target tasks and 299 background tasks",
    )


@pytest.fixture
def sample_reasoning_trace(sample_reasoning_step):
    """Create a sample reasoning trace."""
    trace = ReasoningTrace(
        session_id="test123",
        goal="Design a muscle-specific enhancer at 16hpf",
    )
    trace.add_step(sample_reasoning_step)

    # Add a second step
    step2 = ReasoningStep(
        step_number=2,
        task_category=TaskCategory.DESIGN,
        specific_goal="Optimize sequence for myotome specificity",
        chosen_tool="decima_optimize",
        tool_rationale="Run directed evolution with identified task indices",
        alternatives_considered=[
            AlternativeConsidered(
                tool_name="similarity_optimize",
                reason_not_chosen="No starting sequence to preserve"
            )
        ],
        confidence=Confidence.HIGH,
        success_criteria="Achieve specificity score > 0.5",
        fallback_plan="Try more iterations if score is low",
        outcome="success",
        outcome_details="Achieved specificity score of 0.72",
    )
    trace.add_step(step2)
    trace.complete()

    return trace


@pytest.fixture
def sample_reasoning_text():
    """Sample Claude response with reasoning blocks."""
    return """
I'll design a muscle-specific enhancer for you.

[REASONING]
Task Category: DESIGN
Specific Goal: Identify task indices for myotome at 16hpf

[TOOL SELECTION]
Chosen Tool: decima_filter_tasks
Why This Tool: Need to get task indices for optimization. This tool provides the numeric indices required by decima_optimize.
Alternatives Considered:
  - decima_list_celltypes: Only lists names, doesn't provide task indices
  - decima_predict: Need filter first to set up optimization properly
Confidence: HIGH

[EXPECTED]
Success Criteria: Get valid target and background task indices for myotome
Fallback Plan: Try related cell type names (muscle, somite) if myotome not found
"""


@pytest.fixture
def sample_deviation_text():
    """Sample Claude response with deviation block."""
    return """
[REASONING]
Task Category: DESIGN
Specific Goal: Optimize sequence while preserving TATA box

[TOOL SELECTION]
Chosen Tool: decima_optimize
Why This Tool: similarity_optimize is not available in current session
Alternatives Considered:
  - similarity_optimize: Would be ideal but not available
Confidence: MEDIUM

[EXPECTED]
Success Criteria: Achieve specificity improvement
Fallback Plan: Document that motif may be lost

[DEVIATION]
Standard Workflow Step: Use similarity_optimize to preserve sequence features
Actual Action: Using decima_optimize instead
Justification: similarity_optimize tool not available in current session
Risk Assessment: TATA box may be modified during optimization, reducing biological function
"""


# ============================================================================
# ReasoningStep Tests
# ============================================================================

class TestReasoningStep:
    """Tests for ReasoningStep dataclass."""

    def test_reasoning_step_creation(self, sample_reasoning_step):
        """Test basic reasoning step creation."""
        step = sample_reasoning_step
        assert step.step_number == 1
        assert step.task_category == TaskCategory.DESIGN
        assert step.chosen_tool == "decima_filter_tasks"
        assert step.confidence == Confidence.HIGH
        assert step.outcome == "success"

    def test_reasoning_step_to_dict(self, sample_reasoning_step):
        """Test conversion to dictionary."""
        d = sample_reasoning_step.to_dict()
        assert d["step_number"] == 1
        assert d["task_category"] == "DESIGN"
        assert d["confidence"] == "HIGH"
        assert len(d["alternatives_considered"]) == 1
        assert d["alternatives_considered"][0]["tool_name"] == "decima_list_celltypes"

    def test_reasoning_step_summary_line(self, sample_reasoning_step):
        """Test summary line generation."""
        line = sample_reasoning_step.summary_line()
        assert "[1]" in line
        assert "✓" in line  # success symbol
        assert "decima_filter_tasks" in line
        assert "(+++)" in line  # HIGH confidence

    def test_reasoning_step_with_deviation(self):
        """Test reasoning step with deviation."""
        deviation = DeviationRecord(
            standard_step="Use similarity_optimize",
            actual_action="Using decima_optimize instead",
            justification="Tool not available",
            risk_assessment="May lose sequence features",
        )
        step = ReasoningStep(
            step_number=1,
            task_category=TaskCategory.DESIGN,
            specific_goal="Optimize with deviation",
            chosen_tool="decima_optimize",
            tool_rationale="Fallback tool",
            is_deviation=True,
            deviation=deviation,
        )

        line = step.summary_line()
        assert "[DEVIATION]" in line

        d = step.to_dict()
        assert d["is_deviation"] is True
        assert d["deviation"]["standard_step"] == "Use similarity_optimize"


# ============================================================================
# ReasoningTrace Tests
# ============================================================================

class TestReasoningTrace:
    """Tests for ReasoningTrace dataclass."""

    def test_reasoning_trace_creation(self):
        """Test basic trace creation."""
        trace = ReasoningTrace(
            session_id="test123",
            goal="Design an enhancer",
        )
        assert trace.session_id == "test123"
        assert trace.goal == "Design an enhancer"
        assert len(trace.steps) == 0

    def test_reasoning_trace_add_step(self, sample_reasoning_step):
        """Test adding steps to trace."""
        trace = ReasoningTrace(session_id="test", goal="Test goal")
        trace.add_step(sample_reasoning_step)
        assert len(trace.steps) == 1
        assert trace.steps[0].chosen_tool == "decima_filter_tasks"

    def test_reasoning_trace_complete(self):
        """Test completing a trace."""
        trace = ReasoningTrace(session_id="test", goal="Test goal")
        assert trace.end_time is None
        trace.complete()
        assert trace.end_time is not None

    def test_reasoning_trace_to_dict(self, sample_reasoning_trace):
        """Test conversion to dictionary."""
        d = sample_reasoning_trace.to_dict()
        assert d["session_id"] == "test123"
        assert len(d["steps"]) == 2
        assert d["end_time"] is not None

    def test_reasoning_trace_to_json(self, sample_reasoning_trace):
        """Test conversion to JSON."""
        j = sample_reasoning_trace.to_json()
        parsed = json.loads(j)
        assert parsed["session_id"] == "test123"
        assert len(parsed["steps"]) == 2

    def test_reasoning_trace_summary(self, sample_reasoning_trace):
        """Test summary generation."""
        summary = sample_reasoning_trace.summary()
        assert "REASONING TRACE SUMMARY" in summary
        assert "test123" in summary
        assert "Success rate: 2/2" in summary
        assert "Deviations: 0" in summary

    def test_reasoning_trace_methods_summary(self, sample_reasoning_trace):
        """Test methods summary generation."""
        methods = sample_reasoning_trace.generate_methods_summary()
        assert "2 steps" in methods
        assert "decima_filter_tasks" in methods or "decima_optimize" in methods

    def test_reasoning_trace_transcript_markdown(self, sample_reasoning_trace):
        """Test markdown transcript generation."""
        md = sample_reasoning_trace.to_transcript_markdown()
        assert "# Reasoning Transcript" in md
        assert "## Step 1" in md
        assert "## Step 2" in md
        assert "**Category:** DESIGN" in md

    def test_reasoning_trace_save_load(self, sample_reasoning_trace):
        """Test saving and loading trace."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "trace.json"
            sample_reasoning_trace.save(path)

            loaded = ReasoningTrace.load(path)
            assert loaded.session_id == sample_reasoning_trace.session_id
            assert len(loaded.steps) == 2
            assert loaded.steps[0].chosen_tool == "decima_filter_tasks"


# ============================================================================
# ReasoningParser Tests
# ============================================================================

class TestReasoningParser:
    """Tests for ReasoningParser."""

    def test_parse_basic_reasoning_block(self, sample_reasoning_text):
        """Test parsing a basic reasoning block."""
        step = ReasoningParser.parse_reasoning_block(sample_reasoning_text, step_number=1)

        assert step is not None
        assert step.step_number == 1
        assert step.task_category == TaskCategory.DESIGN
        assert step.chosen_tool == "decima_filter_tasks"
        assert step.confidence == Confidence.HIGH

    def test_parse_tool_rationale(self, sample_reasoning_text):
        """Test parsing tool rationale."""
        step = ReasoningParser.parse_reasoning_block(sample_reasoning_text, step_number=1)

        assert step is not None
        assert "task indices" in step.tool_rationale.lower()

    def test_parse_alternatives_considered(self, sample_reasoning_text):
        """Test parsing alternatives considered."""
        step = ReasoningParser.parse_reasoning_block(sample_reasoning_text, step_number=1)

        assert step is not None
        assert len(step.alternatives_considered) >= 1
        alt_tools = [a.tool_name for a in step.alternatives_considered]
        assert "decima_list_celltypes" in alt_tools or "decima_predict" in alt_tools

    def test_parse_success_criteria(self, sample_reasoning_text):
        """Test parsing success criteria."""
        step = ReasoningParser.parse_reasoning_block(sample_reasoning_text, step_number=1)

        assert step is not None
        assert "task indices" in step.success_criteria.lower()

    def test_parse_fallback_plan(self, sample_reasoning_text):
        """Test parsing fallback plan."""
        step = ReasoningParser.parse_reasoning_block(sample_reasoning_text, step_number=1)

        assert step is not None
        assert "muscle" in step.fallback_plan.lower() or "somite" in step.fallback_plan.lower()

    def test_parse_deviation_block(self, sample_deviation_text):
        """Test parsing deviation block."""
        step = ReasoningParser.parse_reasoning_block(sample_deviation_text, step_number=1)

        assert step is not None
        assert step.is_deviation is True
        assert step.deviation is not None
        assert "similarity_optimize" in step.deviation.standard_step.lower()

    def test_parse_no_reasoning_block(self):
        """Test parsing text without reasoning block."""
        text = "This is just regular text without any reasoning blocks."
        step = ReasoningParser.parse_reasoning_block(text, step_number=1)
        assert step is None

    def test_extract_all_reasoning_blocks(self):
        """Test extracting multiple reasoning blocks."""
        text = """
First I'll filter the tasks.

[REASONING]
Task Category: EXPLORATION
Specific Goal: Get task indices

[TOOL SELECTION]
Chosen Tool: decima_filter_tasks
Why This Tool: Need indices
Alternatives Considered:
  - other_tool: Not applicable
Confidence: HIGH

[EXPECTED]
Success Criteria: Get indices
Fallback Plan: Try other names

Now I'll optimize.

[REASONING]
Task Category: DESIGN
Specific Goal: Optimize sequence

[TOOL SELECTION]
Chosen Tool: decima_optimize
Why This Tool: Run optimization
Alternatives Considered:
  - similarity_optimize: No starting sequence
Confidence: HIGH

[EXPECTED]
Success Criteria: High specificity
Fallback Plan: More iterations
"""
        steps = ReasoningParser.extract_all_reasoning_blocks(text)
        assert len(steps) == 2
        assert steps[0].chosen_tool == "decima_filter_tasks"
        assert steps[1].chosen_tool == "decima_optimize"


# ============================================================================
# ToolCallHooks Tests
# ============================================================================

class TestToolCallHooks:
    """Tests for ToolCallHooks."""

    def test_hooks_default_none(self):
        """Test that hooks default to None."""
        hooks = ToolCallHooks()
        assert hooks.pre_tool_use is None
        assert hooks.post_tool_use is None
        assert hooks.on_reasoning_parsed is None
        assert hooks.on_deviation_detected is None

    def test_pre_tool_use_hook(self, sample_reasoning_step):
        """Test pre-tool-use hook."""
        calls = []

        def pre_hook(tool_name, tool_input, reasoning_step):
            calls.append((tool_name, tool_input, reasoning_step))

        hooks = ToolCallHooks(pre_tool_use=pre_hook)
        hooks.trigger_pre_tool_use("test_tool", {"param": 1}, sample_reasoning_step)

        assert len(calls) == 1
        assert calls[0][0] == "test_tool"
        assert calls[0][1] == {"param": 1}
        assert calls[0][2].step_number == 1

    def test_post_tool_use_hook(self):
        """Test post-tool-use hook."""
        calls = []

        def post_hook(tool_name, tool_output, success, duration):
            calls.append((tool_name, tool_output, success, duration))

        hooks = ToolCallHooks(post_tool_use=post_hook)
        hooks.trigger_post_tool_use("test_tool", {"result": "ok"}, True, 0.5)

        assert len(calls) == 1
        assert calls[0][0] == "test_tool"
        assert calls[0][2] is True
        assert calls[0][3] == 0.5

    def test_hook_exception_handling(self):
        """Test that hook exceptions don't break the workflow."""
        def bad_hook(*args, **kwargs):
            raise ValueError("Hook error")

        hooks = ToolCallHooks(pre_tool_use=bad_hook)
        # Should not raise
        hooks.trigger_pre_tool_use("tool", {}, None)


# ============================================================================
# ReasoningLogger Tests
# ============================================================================

class TestReasoningLogger:
    """Tests for ReasoningLogger."""

    def test_logger_disabled_by_default(self):
        """Test logger is disabled when no log_dir provided."""
        logger = ReasoningLogger(log_dir=None)
        assert logger.log_dir is None
        assert logger.session_dir is None

        # Should not raise even when disabled
        logger.start_session("test", "goal")
        logger.log_tool_call("tool", {}, {}, True, 0.1)

    def test_logger_creates_session_dir(self):
        """Test logger creates session directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = ReasoningLogger(log_dir=Path(tmpdir))
            logger.start_session("test123", "Test goal")

            assert logger.session_dir is not None
            assert logger.session_dir.exists()
            assert "test123" in str(logger.session_dir)

    def test_logger_saves_metadata(self):
        """Test logger saves session metadata."""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = ReasoningLogger(log_dir=Path(tmpdir))
            logger.start_session("test123", "Test goal")

            metadata_file = logger.session_dir / "metadata.json"
            assert metadata_file.exists()

            with open(metadata_file) as f:
                metadata = json.load(f)

            assert metadata["session_id"] == "test123"
            assert metadata["goal"] == "Test goal"

    def test_logger_logs_tool_calls(self, sample_reasoning_step):
        """Test logger logs tool calls to JSONL."""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = ReasoningLogger(log_dir=Path(tmpdir))
            logger.start_session("test123", "Test goal")

            logger.log_tool_call(
                tool_name="decima_filter_tasks",
                tool_input={"celltype": "myotome"},
                tool_output={"target_count": 5},
                success=True,
                duration=0.5,
                reasoning_step=sample_reasoning_step
            )

            tool_calls_file = logger.session_dir / "tool_calls.jsonl"
            assert tool_calls_file.exists()

            with open(tool_calls_file) as f:
                line = f.readline()
                record = json.loads(line)

            assert record["tool_name"] == "decima_filter_tasks"
            assert record["success"] is True
            assert record["reasoning"]["step_number"] == 1


# ============================================================================
# Coordination Helper Tests
# ============================================================================

class TestDelegationCriteria:
    """Tests for DelegationCriteria."""

    def test_default_criteria(self):
        """Test default criteria."""
        criteria = DelegationCriteria()
        assert criteria.get_decision() == DelegationType.CALL_TOOL_DIRECTLY

    def test_user_specified_tool(self):
        """Test user-specified tool takes priority."""
        criteria = DelegationCriteria(
            user_specified_tool=True,
            requires_workflow=True  # Should still be direct
        )
        assert criteria.get_decision() == DelegationType.CALL_TOOL_DIRECTLY

    def test_lookup_is_direct(self):
        """Test lookup tasks are direct."""
        criteria = DelegationCriteria(is_lookup=True)
        assert criteria.get_decision() == DelegationType.CALL_TOOL_DIRECTLY

    def test_workflow_delegates(self):
        """Test workflow tasks delegate."""
        criteria = DelegationCriteria(requires_workflow=True)
        assert criteria.get_decision() == DelegationType.DELEGATE_TO_SUBAGENT

    def test_interpretation_delegates(self):
        """Test interpretation tasks delegate."""
        criteria = DelegationCriteria(requires_interpretation=True)
        assert criteria.get_decision() == DelegationType.DELEGATE_TO_SUBAGENT


class TestHandoffTemplate:
    """Tests for HandoffTemplate."""

    def test_handoff_format(self):
        """Test handoff template formatting."""
        handoff = HandoffTemplate(
            agent_name="design-agent",
            task_description="Design a muscle enhancer",
            context="Using Decima model",
            constraints="Must avoid brain expression",
            success_criteria="Specificity > 0.5",
        )

        formatted = handoff.format()
        assert "[HANDOFF TO design-agent]" in formatted
        assert "Design a muscle enhancer" in formatted
        assert "Using Decima model" in formatted
        assert "Must avoid brain expression" in formatted
        assert "Specificity > 0.5" in formatted


class TestCoordinationHelpers:
    """Tests for coordination helper functions."""

    def test_should_delegate_design_task(self):
        """Test delegation for design tasks."""
        assert should_delegate("Design a muscle-specific enhancer") is True
        assert should_delegate("Optimize this sequence for myotome") is True

    def test_should_not_delegate_lookup(self):
        """Test no delegation for lookup tasks."""
        assert should_delegate("List available cell types") is False
        assert should_delegate("Show me the available tasks") is False

    def test_should_not_delegate_user_specified_tool(self):
        """Test no delegation when user specifies tool."""
        assert should_delegate(
            "Design an enhancer",
            user_specified_tool="decima_optimize"
        ) is False

    def test_select_agent_design(self):
        """Test agent selection for design tasks."""
        assert select_agent_for_task("Design an enhancer") == "design-agent"
        assert select_agent_for_task("Optimize this sequence") == "design-agent"

    def test_select_agent_analysis(self):
        """Test agent selection for analysis tasks."""
        assert select_agent_for_task("Analyze the motifs in this sequence") == "analysis-agent"
        assert select_agent_for_task("Explain why this enhancer works") == "analysis-agent"

    def test_select_agent_validation(self):
        """Test agent selection for validation tasks."""
        assert select_agent_for_task("Validate this design") == "validation-agent"
        assert select_agent_for_task("Verify the predictions") == "validation-agent"
        assert select_agent_for_task("Check quality control") == "validation-agent"
        assert select_agent_for_task("Check for off-target activity") == "validation-agent"

    def test_analyze_task_complexity(self):
        """Test task complexity analysis."""
        criteria = analyze_task_complexity("Design a muscle enhancer from scratch")
        assert criteria.requires_workflow is True

        criteria = analyze_task_complexity("List available cell types")
        assert criteria.is_lookup is True

        criteria = analyze_task_complexity("Interpret the regulatory logic")
        assert criteria.requires_interpretation is True

    def test_create_handoff(self):
        """Test handoff creation."""
        handoff = create_handoff(
            agent_name="design-agent",
            task_description="Design muscle enhancer",
            context="16hpf timepoint",
            constraints="Avoid brain",
            success_criteria="Score > 0.5",
        )

        assert handoff.agent_name == "design-agent"
        assert handoff.task_description == "Design muscle enhancer"
        formatted = handoff.format()
        assert "[HANDOFF TO design-agent]" in formatted


# ============================================================================
# Integration Tests
# ============================================================================

class TestReasoningIntegration:
    """Integration tests for reasoning features."""

    def test_full_reasoning_workflow(self):
        """Test a full reasoning workflow."""
        # Create trace
        trace = ReasoningTrace(
            session_id="integration_test",
            goal="Design and validate a muscle enhancer",
        )

        # Add exploration step
        step1 = ReasoningStep(
            step_number=1,
            task_category=TaskCategory.EXPLORATION,
            specific_goal="Find myotome task indices",
            chosen_tool="decima_filter_tasks",
            tool_rationale="Need indices for optimization",
            confidence=Confidence.HIGH,
            success_criteria="Get valid indices",
            outcome="success",
        )
        trace.add_step(step1)

        # Add design step
        step2 = ReasoningStep(
            step_number=2,
            task_category=TaskCategory.DESIGN,
            specific_goal="Optimize sequence",
            chosen_tool="decima_optimize",
            tool_rationale="Run directed evolution",
            confidence=Confidence.HIGH,
            success_criteria="Specificity > 0.5",
            outcome="success",
            outcome_details="Achieved 0.72",
        )
        trace.add_step(step2)

        # Add validation step
        step3 = ReasoningStep(
            step_number=3,
            task_category=TaskCategory.VALIDATION,
            specific_goal="Verify predictions",
            chosen_tool="decima_predict",
            tool_rationale="Confirm reported scores",
            confidence=Confidence.HIGH,
            success_criteria="Scores match within 5%",
            outcome="success",
        )
        trace.add_step(step3)

        trace.complete()

        # Generate outputs
        summary = trace.summary()
        methods = trace.generate_methods_summary()
        md = trace.to_transcript_markdown()

        # Verify outputs
        assert "3/3" in summary  # All steps successful
        assert "EXPLORATION" in methods or "exploration" in methods.lower() or "3 steps" in methods
        assert "## Step 1" in md
        assert "## Step 2" in md
        assert "## Step 3" in md

    def test_reasoning_with_deviation(self):
        """Test reasoning workflow with deviation."""
        trace = ReasoningTrace(
            session_id="deviation_test",
            goal="Optimize while preserving motifs",
        )

        # Add step with deviation
        deviation = DeviationRecord(
            standard_step="Use similarity_optimize",
            actual_action="Using decima_optimize",
            justification="Tool not available",
            risk_assessment="May lose motifs",
        )

        step = ReasoningStep(
            step_number=1,
            task_category=TaskCategory.DESIGN,
            specific_goal="Optimize with constraints",
            chosen_tool="decima_optimize",
            tool_rationale="Fallback option",
            confidence=Confidence.MEDIUM,
            is_deviation=True,
            deviation=deviation,
            outcome="success",
        )
        trace.add_step(step)
        trace.complete()

        summary = trace.summary()
        assert "Deviations: 1" in summary

        md = trace.to_transcript_markdown()
        assert "Deviation from Standard Workflow" in md


# ============================================================================
# Tiered Reasoning Tests
# ============================================================================

class TestTieredReasoning:
    """Tests for tiered reasoning (parse_tiered, risk classification)."""

    def test_parse_tiered_high_risk_structured(self):
        """HIGH-risk tool with structured [REASONING] block."""
        text = """
[REASONING]
Task Category: DESIGN
Specific Goal: Optimize sequence for myotome specificity

[TOOL SELECTION]
Chosen Tool: decima_optimize
Why This Tool: Run directed evolution with identified task indices
Alternatives Considered:
  - similarity_optimize: No starting sequence to preserve
Confidence: HIGH

[EXPECTED]
Success Criteria: Achieve specificity score > 0.5
Fallback Plan: Try more iterations if score is low
"""
        step = ReasoningParser.parse_tiered(text, "decima_optimize", 1)
        assert step.chosen_tool == "decima_optimize"
        assert step.risk_tier == "HIGH"
        assert step.confidence == Confidence.HIGH
        assert len(step.alternatives_considered) >= 1

    def test_parse_tiered_high_risk_natural_language(self):
        """HIGH-risk tool with natural language reasoning (no [REASONING] tags)."""
        text = """I'll use decima_optimize to run directed evolution targeting myotome
specificity. This is the right tool because we have no starting sequence,
so similarity_optimize isn't needed."""
        step = ReasoningParser.parse_tiered(text, "decima_optimize", 1)
        assert step.chosen_tool == "decima_optimize"
        assert step.risk_tier == "HIGH"
        # Should extract natural language rationale
        assert step.tool_rationale != ""
        assert step.tool_rationale != "(reasoning not parsed from response)"

    def test_parse_tiered_medium_risk(self):
        """MEDIUM-risk tool extracts brief rationale."""
        text = "I'll use decima_predict to check the optimized sequence's activity across cell types."
        step = ReasoningParser.parse_tiered(text, "decima_predict", 2)
        assert step.chosen_tool == "decima_predict"
        assert step.risk_tier == "MEDIUM"

    def test_parse_tiered_low_risk(self):
        """LOW-risk tool creates minimal step with no reasoning needed."""
        text = "Let me look up the available cell types."
        step = ReasoningParser.parse_tiered(text, "decima_list_celltypes", 1)
        assert step.chosen_tool == "decima_list_celltypes"
        assert step.risk_tier == "LOW"
        assert step.confidence == Confidence.HIGH  # LOW-risk = HIGH confidence

    def test_risk_tier_in_step_dict(self):
        """Verify risk_tier is serialized in to_dict()."""
        step = ReasoningStep(
            step_number=1,
            task_category=TaskCategory.DESIGN,
            specific_goal="Test",
            chosen_tool="decima_optimize",
            tool_rationale="Test",
            risk_tier="HIGH",
        )
        d = step.to_dict()
        assert d["risk_tier"] == "HIGH"

    def test_risk_tier_default(self):
        """Verify default risk_tier is MEDIUM."""
        step = ReasoningStep(
            step_number=1,
            task_category=TaskCategory.DESIGN,
            specific_goal="Test",
            chosen_tool="test_tool",
            tool_rationale="Test",
        )
        assert step.risk_tier == "MEDIUM"

    def test_risk_tier_in_summary_line(self):
        """Verify risk_tier shows in summary_line for non-MEDIUM tiers."""
        step_high = ReasoningStep(
            step_number=1,
            task_category=TaskCategory.DESIGN,
            specific_goal="Optimize",
            chosen_tool="decima_optimize",
            tool_rationale="Test",
            risk_tier="HIGH",
            outcome="success",
        )
        assert "[HIGH]" in step_high.summary_line()

        step_low = ReasoningStep(
            step_number=2,
            task_category=TaskCategory.EXPLORATION,
            specific_goal="Lookup",
            chosen_tool="decima_list_celltypes",
            tool_rationale="Test",
            risk_tier="LOW",
            outcome="success",
        )
        assert "[LOW]" in step_low.summary_line()

        step_medium = ReasoningStep(
            step_number=3,
            task_category=TaskCategory.DESIGN,
            specific_goal="Predict",
            chosen_tool="decima_predict",
            tool_rationale="Test",
            risk_tier="MEDIUM",
            outcome="success",
        )
        # MEDIUM is default, should NOT show tier marker
        assert "[MEDIUM]" not in step_medium.summary_line()

    def test_risk_classification_coverage(self):
        """All tools in agent definitions should appear in TOOL_RISK_CLASSIFICATION."""
        from agenticcre.sdk.prompts import TOOL_RISK_CLASSIFICATION
        from agenticcre.sdk.agent_definitions import get_all_agents

        all_agent_tools = set()
        for agent in get_all_agents().values():
            all_agent_tools.update(agent.tools)

        missing = all_agent_tools - set(TOOL_RISK_CLASSIFICATION.keys())
        assert missing == set(), f"Tools missing from TOOL_RISK_CLASSIFICATION: {missing}"

    def test_risk_tier_save_load(self):
        """Verify risk_tier survives save/load round-trip."""
        trace = ReasoningTrace(
            session_id="tier_test",
            goal="Test risk tier persistence",
        )
        step = ReasoningStep(
            step_number=1,
            task_category=TaskCategory.DESIGN,
            specific_goal="Optimize",
            chosen_tool="decima_optimize",
            tool_rationale="Test",
            risk_tier="HIGH",
            outcome="success",
        )
        trace.add_step(step)
        trace.complete()

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "trace.json"
            trace.save(path)
            loaded = ReasoningTrace.load(path)
            assert loaded.steps[0].risk_tier == "HIGH"

    def test_risk_tier_default_on_load(self):
        """Verify missing risk_tier defaults to MEDIUM on load."""
        # Simulate old-format trace without risk_tier
        trace_data = {
            "session_id": "old_test",
            "goal": "Old trace",
            "steps": [{
                "step_number": 1,
                "task_category": "DESIGN",
                "specific_goal": "Test",
                "chosen_tool": "decima_optimize",
                "tool_rationale": "Test",
                "alternatives_considered": [],
                "confidence": "HIGH",
                "outcome": "success",
                # No risk_tier field
            }],
            "start_time": "2024-01-01T00:00:00",
            "end_time": "2024-01-01T00:01:00",
            "metadata": {},
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "old_trace.json"
            with open(path, "w") as f:
                json.dump(trace_data, f)
            loaded = ReasoningTrace.load(path)
            assert loaded.steps[0].risk_tier == "MEDIUM"


# ============================================================================
# Prompt Assembly Tests
# ============================================================================

class TestPromptAssembly:
    """Tests for prompt assembly with new constants."""

    def test_output_quality_included(self):
        """Verify OUTPUT_QUALITY_REQUIREMENTS is in the assembled prompt."""
        from agenticcre.sdk.prompts import get_orchestrator_prompt
        prompt = get_orchestrator_prompt(organism="zebrafish")
        assert "Output Quality Requirements" in prompt
        assert "Banned Patterns" in prompt

    def test_output_quality_excluded(self):
        """Verify OUTPUT_QUALITY_REQUIREMENTS can be excluded."""
        from agenticcre.sdk.prompts import get_orchestrator_prompt
        prompt = get_orchestrator_prompt(organism="zebrafish", include_output_quality=False)
        assert "Banned Patterns" not in prompt

    def test_reasoning_patterns_replaces_decision_tree(self):
        """Verify REASONING_PATTERNS replaces the old decision tree."""
        from agenticcre.sdk.prompts import get_orchestrator_prompt
        prompt = get_orchestrator_prompt(organism="zebrafish")
        # New content
        assert "Reasoning Patterns for Tool Selection" in prompt
        assert "Starting Point" in prompt
        assert "Task Complexity" in prompt
        # Old content should NOT be present
        assert "Has starting sequence?" not in prompt
        assert "├── YES → Has multiple starting sequences?" not in prompt

    def test_tiered_reasoning_in_prompt(self):
        """Verify tiered reasoning requirements are included."""
        from agenticcre.sdk.prompts import get_orchestrator_prompt
        prompt = get_orchestrator_prompt(organism="zebrafish")
        assert "Tiered Reasoning Requirements" in prompt
        assert "HIGH-risk tools" in prompt
        assert "MEDIUM-risk tools" in prompt
        assert "LOW-risk tools" in prompt

    def test_error_recovery_philosophy(self):
        """Verify error recovery philosophy replaces old patterns."""
        from agenticcre.sdk.prompts import get_orchestrator_prompt
        prompt = get_orchestrator_prompt(organism="zebrafish")
        assert "Error Recovery Philosophy" in prompt
        # Old format mandates should NOT be present
        assert "[ERROR ANALYSIS]" not in prompt
        assert "[RECOVERY ATTEMPT]" not in prompt

    def test_agent_selection_guidance_in_prompt(self):
        """Verify AGENT_SELECTION_GUIDANCE is in the prompt."""
        from agenticcre.sdk.prompts import get_orchestrator_prompt
        prompt = get_orchestrator_prompt(organism="zebrafish")
        assert "Agent Selection" in prompt
        assert "design-agent" in prompt

    def test_backward_compat_params(self):
        """Old parameter names still work in get_orchestrator_prompt()."""
        from agenticcre.sdk.prompts import get_orchestrator_prompt

        # Using new alias names should work
        prompt = get_orchestrator_prompt(
            organism="zebrafish",
            include_reasoning_patterns=True,
            include_tiered_reasoning=True,
            include_error_philosophy=True,
        )
        assert "Reasoning Patterns" in prompt
        assert "Tiered Reasoning" in prompt
        assert "Error Recovery Philosophy" in prompt

    def test_backward_compat_constants(self):
        """Old constant names are still importable."""
        from agenticcre.sdk.prompts import (
            TOOL_SELECTION_DECISION_TREE,
            REASONING_REQUIREMENTS,
            ERROR_RECOVERY_PATTERNS,
            REASONING_PATTERNS,
            TIERED_REASONING_REQUIREMENTS,
            ERROR_RECOVERY_PHILOSOPHY,
        )
        # Old names should point to new content
        assert TOOL_SELECTION_DECISION_TREE is REASONING_PATTERNS
        assert REASONING_REQUIREMENTS is TIERED_REASONING_REQUIREMENTS
        assert ERROR_RECOVERY_PATTERNS is ERROR_RECOVERY_PHILOSOPHY

    def test_no_mandatory_reasoning_blocks_in_orchestrator(self):
        """Verify orchestrator prompt doesn't mandate [REASONING] blocks."""
        from agenticcre.sdk.prompts import ORCHESTRATOR_SYSTEM_PROMPT
        assert "CRITICAL: You must provide EXPLICIT REASONING" not in ORCHESTRATOR_SYSTEM_PROMPT
        assert "State the reasoning block (required!)" not in ORCHESTRATOR_SYSTEM_PROMPT
        assert "Always Provide Reasoning" not in ORCHESTRATOR_SYSTEM_PROMPT

    def test_no_mandatory_reasoning_in_deviation(self):
        """Verify deviation guardrails don't mandate [DEVIATION] block format."""
        from agenticcre.sdk.prompts import DEVIATION_GUARDRAILS
        assert "[DEVIATION]" not in DEVIATION_GUARDRAILS
        assert "Standard Workflow Step:" not in DEVIATION_GUARDRAILS


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
