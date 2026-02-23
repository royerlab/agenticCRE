"""
Tests for Phase 3 LLM migration - ToolDiscovery, TaskPlanner, BiologicalAgent.

Tests verify that the migrated components properly use the LLM backend abstraction
instead of direct Anthropic client calls.
"""

import json
import os
import pytest
from unittest.mock import MagicMock, patch
from dataclasses import dataclass

import sys
from pathlib import Path

# Add source to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from agenticcre.llm.types import (
    TextBlock,
    ToolUseBlock,
    TokenUsage,
    LLMResponse,
)
from agenticcre.llm.backend import LLMBackend


# ============================================================================
# Mock Backend for Testing
# ============================================================================

class MockBackend(LLMBackend):
    """Mock backend for testing migrated components."""

    def __init__(self, responses=None):
        """Initialize with predefined responses.

        Args:
            responses: List of responses to return in sequence, or single response
        """
        super().__init__(model="mock-model")
        if responses is None:
            responses = [LLMResponse(content=[TextBlock(text="Mock response")])]
        elif isinstance(responses, LLMResponse):
            responses = [responses]
        self.responses = responses
        self.call_count = 0
        self.call_history = []

    @property
    def name(self) -> str:
        return "Mock"

    def chat(self, messages, system=None, tools=None, max_tokens=4096,
             temperature=0.7, **kwargs):
        """Return next mock response and record call."""
        self.call_history.append({
            "messages": messages,
            "system": system,
            "tools": tools,
            "max_tokens": max_tokens,
            "temperature": temperature,
            **kwargs
        })
        response = self.responses[self.call_count % len(self.responses)]
        self.call_count += 1
        return response

    def supports_tools(self):
        return True


# ============================================================================
# ToolDiscovery Tests
# ============================================================================

class TestToolDiscoveryMigration:
    """Tests for ToolDiscovery using LLM backend."""

    def test_init_with_backend(self):
        """Test initialization with injected backend."""
        from agenticcre.tools.tool_discovery import ToolDiscovery

        mock_backend = MockBackend()
        discovery = ToolDiscovery(backend=mock_backend)

        assert discovery.backend is mock_backend

    def test_init_default_registry(self):
        """Test default registry is created."""
        from agenticcre.tools.tool_discovery import ToolDiscovery, ToolRegistry

        mock_backend = MockBackend()
        discovery = ToolDiscovery(backend=mock_backend)

        assert discovery.registry is not None
        assert len(discovery.registry.capabilities) > 0

    def test_recommend_tool_uses_backend(self):
        """Test that recommend_tool uses the LLM backend."""
        from agenticcre.tools.tool_discovery import ToolDiscovery

        # Create mock response with valid JSON
        response = LLMResponse(
            content=[TextBlock(text=json.dumps({
                "tool_name": "ZebrafishDecima",
                "rationale": "Best for zebrafish predictions",
                "alternatives": ["GReLUTools"],
                "confidence": "high"
            }))]
        )
        mock_backend = MockBackend(responses=response)
        discovery = ToolDiscovery(backend=mock_backend)

        result = discovery.recommend_tool(
            task="predict activity for zebrafish enhancer",
            context={"organism": "zebrafish"}
        )

        assert mock_backend.call_count == 1
        assert result["tool_name"] == "ZebrafishDecima"
        assert result["confidence"] == "high"

    def test_recommend_tool_passes_correct_params(self):
        """Test that recommend_tool passes correct parameters to backend."""
        from agenticcre.tools.tool_discovery import ToolDiscovery

        response = LLMResponse(
            content=[TextBlock(text=json.dumps({
                "tool_name": "Test",
                "rationale": "Test reason",
                "alternatives": [],
                "confidence": "medium"
            }))]
        )
        mock_backend = MockBackend(responses=response)
        discovery = ToolDiscovery(backend=mock_backend)

        discovery.recommend_tool(
            task="test task",
            context={"key": "value"}
        )

        # Verify call parameters
        call = mock_backend.call_history[0]
        assert call["max_tokens"] == 1024
        assert call["temperature"] == 0.3
        assert len(call["messages"]) == 1
        assert "test task" in call["messages"][0]["content"]


# ============================================================================
# TaskPlanner Tests
# ============================================================================

class TestTaskPlannerMigration:
    """Tests for TaskPlanner using LLM backend."""

    def test_init_with_backend(self):
        """Test initialization with injected backend."""
        from agenticcre.planning.task_planner import TaskPlanner

        mock_backend = MockBackend()
        planner = TaskPlanner(backend=mock_backend)

        assert planner.backend is mock_backend

    def test_parse_goal_uses_backend(self):
        """Test that parse_goal uses the LLM backend."""
        from agenticcre.planning.task_planner import TaskPlanner

        response = LLMResponse(
            content=[TextBlock(text=json.dumps({
                "target_celltype": "myotome",
                "timepoint": "16hpf",
                "offtarget_celltypes": ["brain", "heart"],
                "signal_to_noise": "high",
                "temporal_dynamics": "sustained",
                "element_type": "enhancer"
            }))]
        )
        mock_backend = MockBackend(responses=response)
        planner = TaskPlanner(backend=mock_backend)

        goal = planner.parse_goal("Design myotome enhancer at 16hpf")

        assert mock_backend.call_count == 1
        assert goal.target_celltype == "myotome"
        assert goal.timepoint == "16hpf"

    def test_create_plan_uses_backend(self):
        """Test that create_plan uses the LLM backend."""
        from agenticcre.planning.task_planner import TaskPlanner, DesignGoal

        response = LLMResponse(
            content=[TextBlock(text=json.dumps({
                "reasoning_trace": "Step 1: Query atlas. Step 2: Optimize.",
                "estimated_complexity": "medium",
                "subtasks": [
                    {
                        "name": "atlas_query",
                        "description": "Get cell markers",
                        "tool": "AtlasAgent",
                        "inputs": ["celltype"],
                        "outputs": ["markers"],
                        "optional": False,
                        "rationale": "Need markers for optimization"
                    }
                ]
            }))]
        )
        mock_backend = MockBackend(responses=response)
        planner = TaskPlanner(backend=mock_backend)

        goal = DesignGoal(
            target_celltype="myotome",
            timepoint="16hpf",
            offtarget_celltypes=["brain"]
        )
        plan = planner.create_plan(goal)

        assert mock_backend.call_count == 1
        assert plan.estimated_complexity == "medium"
        assert len(plan.subtasks) == 1
        assert plan.subtasks[0].name == "atlas_query"

    def test_replan_uses_backend(self):
        """Test that replan uses the LLM backend."""
        from agenticcre.planning.task_planner import (
            TaskPlanner, DesignGoal, ExecutionPlan, Subtask
        )

        # Create initial plan
        goal = DesignGoal(
            target_celltype="myotome",
            timepoint="16hpf",
            offtarget_celltypes=["brain"]
        )
        original_plan = ExecutionPlan(
            goal=goal,
            subtasks=[Subtask(
                name="failed_task",
                description="This failed",
                tool="SomeTool",
                inputs=[],
                outputs=[]
            )],
            reasoning_trace="Original reasoning",
            estimated_complexity="simple",
            required_tools=["SomeTool"]
        )

        response = LLMResponse(
            content=[TextBlock(text=json.dumps({
                "reasoning_trace": "Analyzing failure. Using alternative approach.",
                "estimated_complexity": "medium",
                "subtasks": [
                    {
                        "name": "alternative_task",
                        "description": "Alternative approach",
                        "tool": "OtherTool",
                        "inputs": [],
                        "outputs": [],
                        "optional": False,
                        "rationale": "Avoids original failure"
                    }
                ]
            }))]
        )
        mock_backend = MockBackend(responses=response)
        planner = TaskPlanner(backend=mock_backend)

        new_plan = planner.replan(
            original_plan=original_plan,
            failed_subtask="failed_task",
            error_message="Task failed due to error"
        )

        assert mock_backend.call_count == 1
        assert new_plan.subtasks[0].name == "alternative_task"


# ============================================================================
# BiologicalAgent Tests
# ============================================================================

class TestBiologicalAgentMigration:
    """Tests for BiologicalAgent using LLM backend."""

    def test_init_with_backend(self):
        """Test initialization with injected backend."""
        from agenticcre.agents.base_agent import BiologicalAgent

        mock_backend = MockBackend()
        agent = BiologicalAgent(
            title="Test Agent",
            expertise="Testing",
            goal="Run tests",
            role="Tester",
            backend=mock_backend
        )

        assert agent.backend is mock_backend

    def test_reason_about_task_uses_backend(self):
        """Test that _reason_about_task uses the LLM backend."""
        from agenticcre.agents.base_agent import BiologicalAgent

        response = LLMResponse(
            content=[TextBlock(text=json.dumps({
                "selected_tool": "test_tool",
                "arguments": {"arg1": "value1"},
                "reasoning_trace": "Selected test_tool because it's appropriate"
            }))]
        )
        mock_backend = MockBackend(responses=response)

        agent = BiologicalAgent(
            title="Test Agent",
            expertise="Testing",
            goal="Run tests",
            role="Tester",
            backend=mock_backend
        )

        # Add a test tool
        agent.add_tool(
            name="test_tool",
            func=lambda arg1: f"Result: {arg1}",
            description="A test tool"
        )

        reasoning = agent._reason_about_task("Run the test tool")

        assert mock_backend.call_count == 1
        assert reasoning["selected_tool"] == "test_tool"

    def test_reason_and_act_full_cycle(self):
        """Test full reason_and_act cycle with backend."""
        from agenticcre.agents.base_agent import BiologicalAgent

        response = LLMResponse(
            content=[TextBlock(text=json.dumps({
                "selected_tool": "reverse_sequence",
                "arguments": {"sequence": "ATCG"},
                "reasoning_trace": "Need to reverse the sequence"
            }))]
        )
        mock_backend = MockBackend(responses=response)

        agent = BiologicalAgent(
            title="Sequence Agent",
            expertise="Sequence manipulation",
            goal="Process sequences",
            role="Processor",
            backend=mock_backend
        )

        agent.add_tool(
            name="reverse_sequence",
            func=lambda sequence: sequence[::-1],
            description="Reverses a DNA sequence"
        )

        result = agent.reason_and_act("Reverse the sequence ATCG")

        assert result["success"] is True
        assert result["result"] == "GCTA"
        assert result["tool_name"] == "reverse_sequence"


# ============================================================================
# Provider Selection Tests
# ============================================================================

class TestProviderSelection:
    """Tests for provider selection in migrated components."""

    def test_tool_discovery_lazy_backend(self):
        """Test that ToolDiscovery lazily creates backend."""
        from agenticcre.tools.tool_discovery import ToolDiscovery

        # Create without backend - should not fail
        discovery = ToolDiscovery(
            model="claude-sonnet-4-5-20250929"
        )

        # Backend should be created lazily
        assert discovery._backend is None

    def test_task_planner_lazy_backend(self):
        """Test that TaskPlanner lazily creates backend."""
        from agenticcre.planning.task_planner import TaskPlanner

        planner = TaskPlanner(model="claude-sonnet-4-5-20250929")
        assert planner._backend is None

    def test_biological_agent_lazy_backend(self):
        """Test that BiologicalAgent lazily creates backend."""
        from agenticcre.agents.base_agent import BiologicalAgent

        agent = BiologicalAgent(
            title="Test",
            expertise="Test",
            goal="Test",
            role="Test",
        )
        assert agent._backend is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
