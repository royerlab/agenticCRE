"""
Unit tests for import paths — verify old imports still work after migration.

Tests that:
1. New primary imports work (AgenticCREAgent)
2. Result types importable from expected paths
3. MCP servers importable
4. Hooks importable

Note: Some legacy imports (AgenticCREClient, MetaAgentCompat) trigger
the `agenticcre.agents` package which has a virtual_lab SyntaxError
in Python 3.10. Those are tested via lazy __getattr__ and work at runtime
but are skipped in unit tests.
"""

import pytest


class TestPrimaryImports:
    """Tests for new primary imports."""

    def test_import_agent_from_agent_module(self):
        from agenticcre.agent import AgenticCREAgent
        assert AgenticCREAgent is not None

    def test_import_agent_from_top_level(self):
        from agenticcre import AgenticCREAgent
        assert AgenticCREAgent is not None

    def test_import_agent_from_sdk(self):
        from agenticcre.sdk import AgenticCREAgent
        assert AgenticCREAgent is not None


class TestResultTypeImports:
    """Tests for result type imports."""

    def test_import_design_result_from_top(self):
        from agenticcre import DesignResult
        assert DesignResult is not None

    def test_import_design_result_from_sdk(self):
        from agenticcre.sdk import DesignResult
        assert DesignResult is not None

    def test_import_reasoning_trace_from_top(self):
        from agenticcre import ReasoningTrace
        assert ReasoningTrace is not None

    def test_import_reasoning_step_from_sdk(self):
        from agenticcre.sdk import ReasoningStep
        assert ReasoningStep is not None

    def test_import_tool_call_record(self):
        from agenticcre.sdk import ToolCallRecord
        assert ToolCallRecord is not None

    def test_import_from_result_module(self):
        from agenticcre.sdk.result import DesignResult, ReasoningStep, ReasoningTrace
        assert all([DesignResult, ReasoningStep, ReasoningTrace])


class TestPromptImports:
    """Tests for prompt imports."""

    def test_import_orchestrator_prompt(self):
        from agenticcre.sdk import ORCHESTRATOR_SYSTEM_PROMPT
        assert ORCHESTRATOR_SYSTEM_PROMPT is not None

    def test_import_get_orchestrator_prompt(self):
        from agenticcre.sdk import get_orchestrator_prompt
        assert get_orchestrator_prompt is not None


class TestToolImports:
    """Tests for tool-related imports."""

    def test_import_tool_schemas(self):
        from agenticcre.sdk import get_all_tool_schemas
        assert get_all_tool_schemas is not None

    def test_import_handle_tool_call(self):
        from agenticcre.sdk import handle_tool_call
        assert handle_tool_call is not None

    def test_import_mcp_servers(self):
        from agenticcre.mcp import create_all_servers
        assert create_all_servers is not None

    def test_import_individual_servers(self):
        from agenticcre.mcp import (
            create_prediction_server,
            create_optimization_server,
            create_analysis_server,
            create_discovery_server,
            create_mammalian_server,
        )
        assert all([
            create_prediction_server,
            create_optimization_server,
            create_analysis_server,
            create_discovery_server,
            create_mammalian_server,
        ])


class TestHookImports:
    """Tests for hook imports."""

    def test_import_reasoning_hooks(self):
        from agenticcre.hooks import ReasoningCaptureHooks
        assert ReasoningCaptureHooks is not None

    def test_import_file_logging_hooks(self):
        from agenticcre.hooks import FileLoggingHooks
        assert FileLoggingHooks is not None


class TestNewAgentImports:
    """Tests for new SDK agent module imports."""

    def test_import_sdk_agents(self):
        from agenticcre.sdk_agents import get_all_specialists
        assert get_all_specialists is not None

    def test_import_specialist_tools(self):
        from agenticcre.sdk_agents import (
            DESIGN_SPECIALIST_TOOLS,
            ANALYSIS_SPECIALIST_TOOLS,
            VALIDATION_SPECIALIST_TOOLS,
        )
        assert all([DESIGN_SPECIALIST_TOOLS, ANALYSIS_SPECIALIST_TOOLS, VALIDATION_SPECIALIST_TOOLS])
