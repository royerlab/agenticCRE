"""
Pytest fixtures and configuration for AgenticCRE tests.

This module provides:
- MockToolRegistry: Returns pre-recorded responses instead of running real tools
- MockAnthropicClient: Simulates Claude API responses for agent tests
- Fixture loaders for pre-recorded tool responses
- Test isolation utilities (registry reset, etc.)

Usage:
    def test_my_feature(mock_tool_registry, test_config):
        # mock_tool_registry is automatically configured based on TEST_MODE
        result = mock_tool_registry.handle_tool_call("decima_filter_tasks", {...})
"""

import json
import pytest
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from unittest.mock import MagicMock, patch

from tests.config import TestConfig, TestMode, get_test_config, reset_test_config


# =============================================================================
# MOCK TOOL REGISTRY
# =============================================================================

@dataclass
class ToolCallInfo:
    """Record of a tool call for verification."""
    tool_name: str
    tool_input: Dict[str, Any]
    timestamp: float = 0.0


class MockToolRegistry:
    """
    Mock tool registry that returns pre-recorded responses.

    This registry intercepts tool calls and returns responses from a response map,
    allowing tests to run without actual GPU/API calls.

    Features:
    - Configurable response map for each tool
    - Call history tracking for verification
    - Passthrough mode for tools that should run real implementations
    - Error simulation for testing error handling

    Example:
        registry = MockToolRegistry({
            "decima_filter_tasks": {
                "target_tasks": [1, 2, 3],
                "background_tasks": [4, 5, 6],
            }
        })

        result = registry.handle_tool_call("decima_filter_tasks", {"celltype": "myotome"})
        assert result["target_tasks"] == [1, 2, 3]
        assert len(registry.call_history) == 1
    """

    def __init__(
        self,
        response_map: Optional[Dict[str, Any]] = None,
        passthrough_tools: Optional[Set[str]] = None,
        real_registry: Optional[Any] = None,
    ):
        """
        Initialize the mock registry.

        Args:
            response_map: Map of tool_name -> mock response
            passthrough_tools: Tools that should call real implementation
            real_registry: Real registry for passthrough calls
        """
        self.response_map: Dict[str, Any] = response_map or {}
        self.passthrough_tools: Set[str] = passthrough_tools or set()
        self.real_registry = real_registry
        self.call_history: List[ToolCallInfo] = []

        # Support for callable responses (functions that return responses)
        self._response_functions: Dict[str, Callable] = {}

        # Error simulation
        self._error_tools: Dict[str, str] = {}  # tool_name -> error message

    def set_response(self, tool_name: str, response: Any):
        """Set the mock response for a tool."""
        self.response_map[tool_name] = response

    def set_response_function(self, tool_name: str, fn: Callable[[Dict], Any]):
        """Set a function that generates responses based on input."""
        self._response_functions[tool_name] = fn

    def set_error(self, tool_name: str, error_message: str):
        """Configure a tool to return an error."""
        self._error_tools[tool_name] = error_message

    def clear_error(self, tool_name: str):
        """Clear error configuration for a tool."""
        self._error_tools.pop(tool_name, None)

    def add_passthrough(self, tool_name: str):
        """Add a tool to the passthrough set."""
        self.passthrough_tools.add(tool_name)

    def remove_passthrough(self, tool_name: str):
        """Remove a tool from the passthrough set."""
        self.passthrough_tools.discard(tool_name)

    def handle_tool_call(
        self,
        tool_name: str,
        tool_input: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Handle a tool call, returning mock or real response.

        Args:
            tool_name: Name of the tool
            tool_input: Tool input parameters

        Returns:
            Tool response (mock or real)
        """
        import time

        # Record the call
        self.call_history.append(ToolCallInfo(
            tool_name=tool_name,
            tool_input=tool_input.copy(),
            timestamp=time.time(),
        ))

        # Check for error simulation
        if tool_name in self._error_tools:
            return {"error": self._error_tools[tool_name]}

        # Check for passthrough
        if tool_name in self.passthrough_tools and self.real_registry:
            return self.real_registry.handle_tool_call(tool_name, tool_input)

        # Check for response function
        if tool_name in self._response_functions:
            return self._response_functions[tool_name](tool_input)

        # Check response map
        if tool_name in self.response_map:
            response = self.response_map[tool_name]
            # If response is a list, pop the first one (for multi-call scenarios)
            if isinstance(response, list) and response:
                return response.pop(0)
            return response

        # No mock found
        return {
            "error": f"No mock response configured for tool: {tool_name}",
            "tool_input": tool_input,
        }

    def get_calls(self, tool_name: Optional[str] = None) -> List[ToolCallInfo]:
        """
        Get call history, optionally filtered by tool name.

        Args:
            tool_name: If provided, filter to this tool only

        Returns:
            List of ToolCallInfo records
        """
        if tool_name is None:
            return self.call_history.copy()
        return [c for c in self.call_history if c.tool_name == tool_name]

    def get_call_count(self, tool_name: Optional[str] = None) -> int:
        """Get the number of calls, optionally filtered by tool name."""
        return len(self.get_calls(tool_name))

    def assert_called(self, tool_name: str, times: Optional[int] = None):
        """Assert a tool was called (optionally a specific number of times)."""
        count = self.get_call_count(tool_name)
        if times is not None:
            assert count == times, f"Expected {tool_name} called {times} times, got {count}"
        else:
            assert count > 0, f"Expected {tool_name} to be called, but it wasn't"

    def assert_not_called(self, tool_name: str):
        """Assert a tool was not called."""
        count = self.get_call_count(tool_name)
        assert count == 0, f"Expected {tool_name} not called, but called {count} times"

    def reset(self):
        """Reset call history."""
        self.call_history.clear()


# =============================================================================
# MOCK ANTHROPIC CLIENT
# =============================================================================

@dataclass
class MockTextBlock:
    """Mock text content block."""
    type: str = "text"
    text: str = ""


@dataclass
class MockToolUseBlock:
    """Mock tool use content block."""
    type: str = "tool_use"
    id: str = ""
    name: str = ""
    input: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MockUsage:
    """Mock usage data."""
    input_tokens: int = 100
    output_tokens: int = 200


@dataclass
class MockAPIResponse:
    """Mock API response."""
    content: List[Any] = field(default_factory=list)
    stop_reason: str = "end_turn"
    usage: MockUsage = field(default_factory=MockUsage)


class MockAnthropicClient:
    """
    Mock Anthropic client for testing agent workflows.

    Simulates Claude API responses without making real API calls.
    Supports configurable response sequences and tool call simulation.

    Example:
        client = MockAnthropicClient()
        client.add_response(
            text="I'll filter the tasks first.",
            tool_calls=[("decima_filter_tasks", {"celltype": "myotome"})]
        )
        client.add_response(text="Design complete!")

        # Use in agent workflow
        response = client.messages.create(...)
    """

    def __init__(self):
        self.responses: List[MockAPIResponse] = []
        self.request_history: List[Dict[str, Any]] = []
        self._response_index = 0

        # Create mock messages interface
        self.messages = MagicMock()
        self.messages.create = self._create_message

    def add_response(
        self,
        text: str = "",
        tool_calls: Optional[List[Tuple[str, Dict]]] = None,
        stop_reason: str = "end_turn",
        input_tokens: int = 100,
        output_tokens: int = 200,
    ):
        """
        Add a response to the sequence.

        Args:
            text: Text content of the response
            tool_calls: List of (tool_name, tool_input) tuples
            stop_reason: Stop reason ("end_turn" or "tool_use")
            input_tokens: Simulated input token count
            output_tokens: Simulated output token count
        """
        content = []

        if text:
            content.append(MockTextBlock(type="text", text=text))

        if tool_calls:
            for i, (tool_name, tool_input) in enumerate(tool_calls):
                content.append(MockToolUseBlock(
                    type="tool_use",
                    id=f"tool_{self._response_index}_{i}",
                    name=tool_name,
                    input=tool_input,
                ))
            stop_reason = "tool_use"

        response = MockAPIResponse(
            content=content,
            stop_reason=stop_reason,
            usage=MockUsage(input_tokens=input_tokens, output_tokens=output_tokens),
        )

        self.responses.append(response)

    def add_reasoning_response(
        self,
        task_category: str,
        specific_goal: str,
        tool_name: str,
        tool_rationale: str,
        tool_input: Dict[str, Any],
        alternatives: Optional[List[Tuple[str, str]]] = None,
        confidence: str = "HIGH",
        success_criteria: str = "",
        fallback_plan: str = "",
    ):
        """
        Add a response with proper reasoning blocks.

        This generates a Claude-style response with [REASONING], [TOOL SELECTION],
        and [EXPECTED] blocks.

        Args:
            task_category: DESIGN, ANALYSIS, VALIDATION, etc.
            specific_goal: What this step is trying to accomplish
            tool_name: The tool being called
            tool_rationale: Why this tool was chosen
            tool_input: Input parameters for the tool
            alternatives: List of (tool_name, reason_not_chosen) tuples
            confidence: HIGH, MEDIUM, or LOW
            success_criteria: How to know if successful
            fallback_plan: What to do if it fails
        """
        # Build reasoning text
        alt_text = ""
        if alternatives:
            alt_lines = [f"  - {name}: {reason}" for name, reason in alternatives]
            alt_text = "\n".join(alt_lines)
        else:
            alt_text = "  - None considered"

        text = f"""
[REASONING]
Task Category: {task_category}
Specific Goal: {specific_goal}

[TOOL SELECTION]
Chosen Tool: {tool_name}
Why This Tool: {tool_rationale}
Alternatives Considered:
{alt_text}
Confidence: {confidence}

[EXPECTED]
Success Criteria: {success_criteria}
Fallback Plan: {fallback_plan}
"""
        self.add_response(
            text=text,
            tool_calls=[(tool_name, tool_input)]
        )

    def _create_message(self, **kwargs) -> MockAPIResponse:
        """Mock implementation of messages.create()."""
        # Record the request
        self.request_history.append(kwargs)

        # Return next response in sequence
        if self._response_index < len(self.responses):
            response = self.responses[self._response_index]
            self._response_index += 1
            return response
        else:
            # Default empty response
            return MockAPIResponse(
                content=[],
                stop_reason="end_turn",
                usage=MockUsage(input_tokens=0, output_tokens=0),
            )

    def reset(self):
        """Reset the client state."""
        self.responses.clear()
        self.request_history.clear()
        self._response_index = 0


# =============================================================================
# FIXTURE LOADERS
# =============================================================================

def load_fixture(fixture_path: Path) -> Any:
    """
    Load a fixture file (JSON).

    Args:
        fixture_path: Path to the fixture file

    Returns:
        Parsed fixture data
    """
    if not fixture_path.exists():
        raise FileNotFoundError(f"Fixture not found: {fixture_path}")

    with open(fixture_path) as f:
        return json.load(f)


def load_tool_response(tool_name: str, scenario: str, fixtures_dir: Path) -> Dict[str, Any]:
    """
    Load a pre-recorded tool response.

    Args:
        tool_name: Name of the tool
        scenario: Scenario name (e.g., "myotome_16hpf_success")
        fixtures_dir: Base fixtures directory

    Returns:
        Tool response data
    """
    fixture_path = fixtures_dir / "tool_responses" / tool_name / f"{scenario}.json"
    return load_fixture(fixture_path)


def load_all_tool_responses(tool_name: str, fixtures_dir: Path) -> Dict[str, Any]:
    """
    Load all pre-recorded responses for a tool.

    Args:
        tool_name: Name of the tool
        fixtures_dir: Base fixtures directory

    Returns:
        Dict mapping scenario names to responses
    """
    tool_dir = fixtures_dir / "tool_responses" / tool_name
    if not tool_dir.exists():
        return {}

    responses = {}
    for file_path in tool_dir.glob("*.json"):
        scenario = file_path.stem
        responses[scenario] = load_fixture(file_path)

    return responses


# =============================================================================
# PYTEST FIXTURES
# =============================================================================

@pytest.fixture(scope="session")
def test_config() -> TestConfig:
    """Get the test configuration for this session."""
    return get_test_config()


@pytest.fixture
def mock_tool_registry(test_config: TestConfig) -> MockToolRegistry:
    """
    Create a MockToolRegistry configured based on test mode.

    In FAST mode: All tools are mocked
    In STANDARD mode: GPU tools are mocked, CPU tools passthrough
    In FULL mode: All tools passthrough (for real execution)
    """
    # Get real registry for passthrough
    from agenticcre.sdk.tools.registry import get_registry, reset_registry

    # Reset to ensure clean state
    reset_registry()
    real_registry = get_registry()

    # Configure passthrough based on mode
    if test_config.mode == TestMode.FULL:
        passthrough_tools = set(real_registry.get_available_tools())
    elif test_config.mode == TestMode.STANDARD:
        # Passthrough CPU tools only
        from tests.config import CPU_TOOLS
        passthrough_tools = CPU_TOOLS.copy()
    else:
        # FAST mode: no passthrough
        passthrough_tools = set()

    # Load default responses from fixtures
    response_map = {}
    if test_config.fixtures_dir.exists():
        responses_dir = test_config.fixtures_dir / "tool_responses"
        if responses_dir.exists():
            for tool_dir in responses_dir.iterdir():
                if tool_dir.is_dir():
                    tool_name = tool_dir.name
                    # Load default.json if it exists
                    default_file = tool_dir / "default.json"
                    if default_file.exists():
                        response_map[tool_name] = load_fixture(default_file)

    registry = MockToolRegistry(
        response_map=response_map,
        passthrough_tools=passthrough_tools,
        real_registry=real_registry,
    )

    yield registry

    # Cleanup
    reset_registry()


@pytest.fixture
def mock_anthropic_client() -> MockAnthropicClient:
    """Create a fresh MockAnthropicClient."""
    return MockAnthropicClient()


@pytest.fixture
def fixtures_dir(test_config: TestConfig) -> Path:
    """Get the fixtures directory."""
    return test_config.fixtures_dir


@pytest.fixture
def reset_global_registry():
    """
    Fixture to reset the global tool registry before/after tests.

    Use this when you need a clean registry state.
    """
    from agenticcre.sdk.tools.registry import reset_registry
    reset_registry()
    yield
    reset_registry()


@pytest.fixture(autouse=True)
def isolate_default_optimizer_lever():
    """Keep one test's optimizer lever out of every later test.

    ``agenticcre.cli.compute_policy.apply_compute_policy`` pins the optimizer by
    writing ``$AGENTICCRE_DEFAULT_OPTIMIZER`` into ``os.environ``, because child
    processes have to inherit it. That write is process-global and outlives the
    test that caused it. Every later prompt builder then reads the pinned value,
    and the role prompts render the other optimizer's branch.

    The value written depends on the hardware, which is why this surfaced only on
    CI. ``recommend_optimizer`` returns "ledidi" on a machine with no GPU and no
    SLURM, which is a GitHub runner, and "ism" on a host that can reach a GPU,
    which is the development cluster. On the cluster the leaked value equals the
    default and nothing changes; on CI it does not, and four prompt-contract
    cases in tests/unit failed on every run on main.

    Snapshot the variable around every test and put it back. Absent stays absent:
    ``monkeypatch.delenv(..., raising=False)`` records nothing to undo when the
    key was never there, so it cannot repair this.
    """
    import os

    key = "AGENTICCRE_DEFAULT_OPTIMIZER"
    before = os.environ.get(key)
    try:
        yield
    finally:
        if before is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = before


@pytest.fixture(params=[False, True], ids=["plain", "forced-color"])
def typer_color(request, monkeypatch):
    """Run a test once with Typer colour forced off and once with it forced on.

    Typer decides at import time whether Rich treats the output as a terminal. It
    reads ``GITHUB_ACTIONS``, ``FORCE_COLOR`` and ``PY_COLORS`` once, into
    ``typer.rich_utils.FORCE_TERMINAL``. The CI runner sets ``GITHUB_ACTIONS``, so
    Typer usage errors carry ANSI escapes there and not on a workstation. A test
    that matches option names in that output passed locally and failed on CI.

    This fixture sets ``FORCE_TERMINAL`` for the test, so the result no longer
    depends on the host environment. Typer reads the value each time it builds a
    console, and ``monkeypatch`` restores it afterwards. The fixture returns the
    value it set. Pair it with ``tests.cli_color.assert_color_state`` to confirm the
    run took the intended path. Strip the escapes with ``click.unstyle`` before you
    match text.
    """
    import typer.rich_utils

    monkeypatch.setattr(typer.rich_utils, "FORCE_TERMINAL", request.param)
    return request.param


# =============================================================================
# PYTEST HOOKS FOR CONFIGURATION
# =============================================================================

def pytest_configure(config):
    """Add custom markers."""
    config.addinivalue_line(
        "markers", "unit: Fast unit tests with no external dependencies"
    )
    config.addinivalue_line(
        "markers", "integration: Integration tests with mocked GPU tools"
    )
    config.addinivalue_line(
        "markers", "e2e: End-to-end tests requiring GPU and API access"
    )
    config.addinivalue_line(
        "markers", "gpu: Tests requiring GPU access"
    )
    config.addinivalue_line(
        "markers", "slow: Tests taking >10 seconds"
    )


def pytest_collection_modifyitems(config, items):
    """
    Automatically skip tests based on TEST_MODE.

    - In FAST mode: Skip e2e and gpu tests
    - In STANDARD mode: Skip e2e tests
    - In FULL mode: Run everything
    """
    test_config = get_test_config()

    skip_e2e = pytest.mark.skip(reason="E2E tests skipped in current TEST_MODE")
    skip_gpu = pytest.mark.skip(reason="GPU tests skipped in current TEST_MODE")
    skip_slow = pytest.mark.skip(reason="Slow tests skipped in current TEST_MODE")

    for item in items:
        if test_config.mode == TestMode.FAST:
            if "e2e" in item.keywords:
                item.add_marker(skip_e2e)
            if "gpu" in item.keywords:
                item.add_marker(skip_gpu)
            if "slow" in item.keywords:
                item.add_marker(skip_slow)
        elif test_config.mode == TestMode.STANDARD:
            if "e2e" in item.keywords:
                item.add_marker(skip_e2e)


def pytest_report_header(config):
    """Add test mode info to pytest header."""
    test_config = get_test_config()
    return [
        f"AgenticCRE Test Mode: {test_config.mode.value}",
        f"  Mock Claude API: {test_config.mock_claude_api}",
        f"  Mock GPU Tools: {test_config.mock_gpu_tools}",
        f"  Mock CPU Tools: {test_config.mock_cpu_tools}",
    ]
