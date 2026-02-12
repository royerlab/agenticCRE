"""
Unit tests for the test infrastructure itself.

Tests cover:
- TestConfig creation and behavior
- MockToolRegistry functionality
- MockAnthropicClient functionality
- Fixture loading utilities

These tests ensure the test framework works correctly.
"""

import pytest
import os
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

# Direct imports (not from src)
from tests.config import (
    TestMode,
    TestConfig,
    get_test_config,
    reset_test_config,
    GPU_TOOLS,
    CPU_TOOLS,
)
from tests.conftest import (
    MockToolRegistry,
    MockAnthropicClient,
    ToolCallInfo,
    load_fixture,
)


class TestTestMode:
    """Tests for TestMode enum."""

    @pytest.mark.unit
    def test_modes_exist(self):
        """All expected test modes exist."""
        assert TestMode.FAST.value == "fast"
        assert TestMode.STANDARD.value == "standard"
        assert TestMode.FULL.value == "full"

    @pytest.mark.unit
    def test_mode_from_string(self):
        """TestMode can be created from string."""
        assert TestMode("fast") == TestMode.FAST
        assert TestMode("standard") == TestMode.STANDARD
        assert TestMode("full") == TestMode.FULL


class TestTestConfig:
    """Tests for TestConfig dataclass."""

    def setup_method(self):
        """Reset test config before each test."""
        reset_test_config()

    def teardown_method(self):
        """Reset test config after each test."""
        reset_test_config()

    @pytest.mark.unit
    def test_default_config(self):
        """Default config uses FAST mode with all mocking."""
        config = TestConfig()

        assert config.mode == TestMode.FAST
        assert config.mock_claude_api is True
        assert config.mock_gpu_tools is True
        assert config.mock_cpu_tools is True

    @pytest.mark.unit
    def test_fast_mode_config(self):
        """FAST mode mocks everything."""
        with patch.dict(os.environ, {"TEST_MODE": "fast"}):
            config = TestConfig.from_env()

        assert config.mode == TestMode.FAST
        assert config.mock_claude_api is True
        assert config.mock_gpu_tools is True
        assert config.mock_cpu_tools is True

    @pytest.mark.unit
    def test_standard_mode_config(self):
        """STANDARD mode mocks GPU but not CPU tools."""
        with patch.dict(os.environ, {"TEST_MODE": "standard"}):
            config = TestConfig.from_env()

        assert config.mode == TestMode.STANDARD
        assert config.mock_claude_api is True
        assert config.mock_gpu_tools is True
        assert config.mock_cpu_tools is False

    @pytest.mark.unit
    def test_full_mode_config(self):
        """FULL mode mocks nothing."""
        with patch.dict(os.environ, {"TEST_MODE": "full"}):
            config = TestConfig.from_env()

        assert config.mode == TestMode.FULL
        assert config.mock_claude_api is False
        assert config.mock_gpu_tools is False
        assert config.mock_cpu_tools is False

    @pytest.mark.unit
    def test_invalid_mode_defaults_to_fast(self):
        """Invalid TEST_MODE defaults to fast."""
        with patch.dict(os.environ, {"TEST_MODE": "invalid_mode"}):
            config = TestConfig.from_env()

        assert config.mode == TestMode.FAST

    @pytest.mark.unit
    def test_should_mock_tool_gpu(self):
        """should_mock_tool correctly handles GPU tools."""
        config = TestConfig(mock_gpu_tools=True, mock_cpu_tools=False)

        assert config.should_mock_tool("decima_optimize") is True
        assert config.should_mock_tool("decima_predict") is True
        assert config.should_mock_tool("decima_filter_tasks") is False

    @pytest.mark.unit
    def test_should_mock_tool_cpu(self):
        """should_mock_tool correctly handles CPU tools."""
        config = TestConfig(mock_gpu_tools=False, mock_cpu_tools=True)

        assert config.should_mock_tool("decima_optimize") is False
        assert config.should_mock_tool("jaspar_scan") is True

    @pytest.mark.unit
    def test_get_mocked_tools(self):
        """get_mocked_tools returns correct set."""
        config = TestConfig(mock_gpu_tools=True, mock_cpu_tools=False)
        mocked = config.get_mocked_tools()

        assert GPU_TOOLS <= mocked  # All GPU tools should be mocked
        assert not (CPU_TOOLS & mocked)  # No CPU tools should be mocked

    @pytest.mark.unit
    def test_get_real_tools(self):
        """get_real_tools returns correct set."""
        config = TestConfig(mock_gpu_tools=True, mock_cpu_tools=False)
        real = config.get_real_tools()

        assert CPU_TOOLS <= real  # All CPU tools should be real
        assert not (GPU_TOOLS & real)  # No GPU tools should be real


class TestMockToolRegistry:
    """Tests for MockToolRegistry class."""

    @pytest.mark.unit
    def test_basic_mock_response(self):
        """Registry returns configured mock response."""
        registry = MockToolRegistry({
            "decima_filter_tasks": {"target_count": 5}
        })

        result = registry.handle_tool_call("decima_filter_tasks", {"celltype": "myotome"})

        assert result["target_count"] == 5

    @pytest.mark.unit
    def test_call_history_tracking(self):
        """Registry tracks call history."""
        registry = MockToolRegistry({"tool1": {"result": "ok"}})

        registry.handle_tool_call("tool1", {"param": "value"})
        registry.handle_tool_call("tool1", {"param": "other"})

        assert len(registry.call_history) == 2
        assert registry.call_history[0].tool_name == "tool1"
        assert registry.call_history[0].tool_input == {"param": "value"}

    @pytest.mark.unit
    def test_get_calls_filtering(self):
        """get_calls filters by tool name."""
        registry = MockToolRegistry({
            "tool1": {"result": 1},
            "tool2": {"result": 2},
        })

        registry.handle_tool_call("tool1", {})
        registry.handle_tool_call("tool2", {})
        registry.handle_tool_call("tool1", {})

        assert len(registry.get_calls("tool1")) == 2
        assert len(registry.get_calls("tool2")) == 1
        assert len(registry.get_calls()) == 3  # All calls

    @pytest.mark.unit
    def test_assert_called(self):
        """assert_called works correctly."""
        registry = MockToolRegistry({"tool1": {}})

        registry.handle_tool_call("tool1", {})

        # Should not raise
        registry.assert_called("tool1")
        registry.assert_called("tool1", times=1)

        # Should raise
        with pytest.raises(AssertionError):
            registry.assert_called("tool2")

        with pytest.raises(AssertionError):
            registry.assert_called("tool1", times=2)

    @pytest.mark.unit
    def test_assert_not_called(self):
        """assert_not_called works correctly."""
        registry = MockToolRegistry({"tool1": {}})

        # Should not raise
        registry.assert_not_called("tool1")

        registry.handle_tool_call("tool1", {})

        # Should raise now
        with pytest.raises(AssertionError):
            registry.assert_not_called("tool1")

    @pytest.mark.unit
    def test_set_response(self):
        """set_response updates mock responses."""
        registry = MockToolRegistry()

        registry.set_response("my_tool", {"value": 42})
        result = registry.handle_tool_call("my_tool", {})

        assert result["value"] == 42

    @pytest.mark.unit
    def test_response_function(self):
        """Response functions generate dynamic responses."""
        registry = MockToolRegistry()

        def dynamic_response(tool_input):
            return {"echoed": tool_input.get("value", 0) * 2}

        registry.set_response_function("double", dynamic_response)

        result = registry.handle_tool_call("double", {"value": 21})
        assert result["echoed"] == 42

    @pytest.mark.unit
    def test_error_simulation(self):
        """set_error simulates tool errors."""
        registry = MockToolRegistry({"tool1": {"success": True}})

        registry.set_error("tool1", "Simulated failure")
        result = registry.handle_tool_call("tool1", {})

        assert "error" in result
        assert result["error"] == "Simulated failure"

        # Clear error
        registry.clear_error("tool1")
        result = registry.handle_tool_call("tool1", {})
        assert result["success"] is True

    @pytest.mark.unit
    def test_passthrough_to_real_registry(self):
        """Passthrough calls real registry for specified tools."""
        # Create a mock "real" registry
        class FakeRealRegistry:
            def handle_tool_call(self, tool_name, tool_input):
                return {"from_real": True, "tool": tool_name}

        registry = MockToolRegistry(
            response_map={"mock_tool": {"from_mock": True}},
            passthrough_tools={"real_tool"},
            real_registry=FakeRealRegistry(),
        )

        mock_result = registry.handle_tool_call("mock_tool", {})
        assert mock_result["from_mock"] is True

        real_result = registry.handle_tool_call("real_tool", {})
        assert real_result["from_real"] is True

    @pytest.mark.unit
    def test_unknown_tool_returns_error(self):
        """Unknown tools without mock return error."""
        registry = MockToolRegistry()

        result = registry.handle_tool_call("unknown_tool", {"param": "value"})

        assert "error" in result
        assert "No mock response" in result["error"]

    @pytest.mark.unit
    def test_reset_clears_history(self):
        """reset() clears call history."""
        registry = MockToolRegistry({"tool": {}})

        registry.handle_tool_call("tool", {})
        assert len(registry.call_history) == 1

        registry.reset()
        assert len(registry.call_history) == 0


class TestMockAnthropicClient:
    """Tests for MockAnthropicClient class."""

    @pytest.mark.unit
    def test_basic_response(self):
        """Client returns configured text response."""
        client = MockAnthropicClient()
        client.add_response(text="Hello, world!")

        response = client.messages.create(model="test", messages=[])

        assert len(response.content) == 1
        assert response.content[0].type == "text"
        assert response.content[0].text == "Hello, world!"

    @pytest.mark.unit
    def test_tool_call_response(self):
        """Client returns tool call response."""
        client = MockAnthropicClient()
        client.add_response(
            text="I'll call a tool",
            tool_calls=[("decima_filter_tasks", {"celltype": "myotome"})]
        )

        response = client.messages.create(model="test", messages=[])

        assert len(response.content) == 2
        assert response.content[0].type == "text"
        assert response.content[1].type == "tool_use"
        assert response.content[1].name == "decima_filter_tasks"
        assert response.stop_reason == "tool_use"

    @pytest.mark.unit
    def test_response_sequence(self):
        """Client returns responses in sequence."""
        client = MockAnthropicClient()
        client.add_response(text="First")
        client.add_response(text="Second")

        r1 = client.messages.create(model="test", messages=[])
        r2 = client.messages.create(model="test", messages=[])

        assert r1.content[0].text == "First"
        assert r2.content[0].text == "Second"

    @pytest.mark.unit
    def test_request_history(self):
        """Client tracks request history."""
        client = MockAnthropicClient()
        client.add_response(text="Response")

        client.messages.create(
            model="claude-3-opus",
            messages=[{"role": "user", "content": "Hello"}],
            temperature=0.5,
        )

        assert len(client.request_history) == 1
        assert client.request_history[0]["model"] == "claude-3-opus"
        assert client.request_history[0]["temperature"] == 0.5

    @pytest.mark.unit
    def test_reasoning_response(self):
        """add_reasoning_response creates proper format."""
        client = MockAnthropicClient()
        client.add_reasoning_response(
            task_category="DESIGN",
            specific_goal="Identify task indices",
            tool_name="decima_filter_tasks",
            tool_rationale="Need indices for optimization",
            tool_input={"celltype": "myotome"},
            alternatives=[("decima_list_celltypes", "Only lists names")],
            confidence="HIGH",
            success_criteria="Get valid indices",
            fallback_plan="Try related names",
        )

        response = client.messages.create(model="test", messages=[])

        # Should have text with reasoning blocks
        text = response.content[0].text
        assert "[REASONING]" in text
        assert "Task Category: DESIGN" in text
        assert "[TOOL SELECTION]" in text
        assert "Chosen Tool: decima_filter_tasks" in text
        assert "Confidence: HIGH" in text

        # Should have tool call
        assert response.content[1].type == "tool_use"
        assert response.content[1].name == "decima_filter_tasks"

    @pytest.mark.unit
    def test_token_usage(self):
        """Client returns simulated token usage."""
        client = MockAnthropicClient()
        client.add_response(text="Test", input_tokens=150, output_tokens=250)

        response = client.messages.create(model="test", messages=[])

        assert response.usage.input_tokens == 150
        assert response.usage.output_tokens == 250

    @pytest.mark.unit
    def test_reset(self):
        """reset() clears all state."""
        client = MockAnthropicClient()
        client.add_response(text="Test")
        client.messages.create(model="test", messages=[])

        client.reset()

        assert len(client.responses) == 0
        assert len(client.request_history) == 0


class TestFixtureLoading:
    """Tests for fixture loading utilities."""

    @pytest.mark.unit
    def test_load_fixture(self):
        """load_fixture reads JSON files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            fixture_path = Path(tmpdir) / "test.json"
            fixture_path.write_text('{"key": "value", "number": 42}')

            data = load_fixture(fixture_path)

            assert data["key"] == "value"
            assert data["number"] == 42

    @pytest.mark.unit
    def test_load_fixture_not_found(self):
        """load_fixture raises error for missing file."""
        with pytest.raises(FileNotFoundError):
            load_fixture(Path("/nonexistent/path.json"))


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
