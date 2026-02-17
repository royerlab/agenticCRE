"""
Test configuration for AgenticCRE.

This module provides test modes and configuration for running tests at
different levels of fidelity:
- FAST: Mock everything, <30 seconds (unit tests)
- STANDARD: Mock GPU tools only, real CPU tools (integration tests)
- FULL: Real everything including GPU + Claude API (E2E tests)

Usage:
    # Set via environment variable
    TEST_MODE=fast pytest tests/unit -v

    # Or import directly
    from tests.config import TestConfig, TestMode
    config = TestConfig.from_env()
"""

import os
from enum import Enum
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Any, List, Optional, Set


class TestMode(Enum):
    """Test execution modes with different levels of mocking."""

    FAST = "fast"
    """Mock everything external (Claude API + all tools). <30 sec runtime."""

    STANDARD = "standard"
    """Mock GPU tools + Claude API, run real CPU-only tools. 1-5 min runtime."""

    FULL = "full"
    """Run everything real (requires GPU + API key). 10-30 min runtime."""


# Tools that require GPU and should be mocked in FAST/STANDARD modes
GPU_TOOLS: Set[str] = {
    "decima_optimize",
    "decima_predict",
    "multi_init_optimize",
    "similarity_optimize",
    # CODA/Malinois tools (human MPRA model)
    "coda_predict",
    "coda_optimize",
}

# Tools that are CPU-only and fast (<1 sec)
CPU_TOOLS: Set[str] = {
    "decima_list_celltypes",
    "decima_filter_tasks",
    "jaspar_scan",
    "motif_scan",
    "motif_interpret",
    "polygraph_score",
    "motif_validate",
    "atlas_query",
    "atac_score",
    "de_analyze",
    "promoter_extract",
    # CODA/Malinois CPU tools
    "coda_list_celltypes",
}


@dataclass
class TestConfig:
    """
    Test configuration based on test mode.

    Attributes:
        mode: The test mode (FAST, STANDARD, FULL)
        mock_claude_api: Whether to mock the Anthropic Claude API
        mock_gpu_tools: Whether to mock GPU-requiring tools
        mock_cpu_tools: Whether to mock CPU-only tools
        fixtures_dir: Directory containing test fixtures
        use_recorded_responses: Whether to use pre-recorded API/tool responses
    """
    mode: TestMode = TestMode.FAST
    mock_claude_api: bool = True
    mock_gpu_tools: bool = True
    mock_cpu_tools: bool = True
    fixtures_dir: Path = field(default_factory=lambda: Path(__file__).parent / "fixtures")
    use_recorded_responses: bool = True

    @classmethod
    def from_env(cls) -> "TestConfig":
        """
        Create TestConfig from environment variables.

        Environment variables:
            TEST_MODE: fast, standard, or full (default: fast)
            TEST_FIXTURES_DIR: Path to fixtures directory (optional)

        Returns:
            Configured TestConfig instance
        """
        mode_str = os.environ.get("TEST_MODE", "fast").lower()

        try:
            mode = TestMode(mode_str)
        except ValueError:
            print(f"Warning: Unknown TEST_MODE '{mode_str}', defaulting to 'fast'")
            mode = TestMode.FAST

        # Configure mocking based on mode
        if mode == TestMode.FAST:
            mock_claude_api = True
            mock_gpu_tools = True
            mock_cpu_tools = True
        elif mode == TestMode.STANDARD:
            mock_claude_api = True
            mock_gpu_tools = True
            mock_cpu_tools = False  # Run real CPU tools
        else:  # FULL
            mock_claude_api = False
            mock_gpu_tools = False
            mock_cpu_tools = False

        # Custom fixtures directory
        fixtures_dir = Path(os.environ.get(
            "TEST_FIXTURES_DIR",
            Path(__file__).parent / "fixtures"
        ))

        return cls(
            mode=mode,
            mock_claude_api=mock_claude_api,
            mock_gpu_tools=mock_gpu_tools,
            mock_cpu_tools=mock_cpu_tools,
            fixtures_dir=fixtures_dir,
            use_recorded_responses=(mode != TestMode.FULL),
        )

    def should_mock_tool(self, tool_name: str) -> bool:
        """
        Determine if a specific tool should be mocked.

        Args:
            tool_name: Name of the tool

        Returns:
            True if the tool should be mocked, False to run real tool
        """
        if tool_name in GPU_TOOLS:
            return self.mock_gpu_tools
        if tool_name in CPU_TOOLS:
            return self.mock_cpu_tools
        # Unknown tools default to being mocked
        return True

    def get_mocked_tools(self) -> Set[str]:
        """Get the set of tools that should be mocked."""
        mocked = set()
        if self.mock_gpu_tools:
            mocked.update(GPU_TOOLS)
        if self.mock_cpu_tools:
            mocked.update(CPU_TOOLS)
        return mocked

    def get_real_tools(self) -> Set[str]:
        """Get the set of tools that should run real implementations."""
        all_tools = GPU_TOOLS | CPU_TOOLS
        return all_tools - self.get_mocked_tools()

    def __repr__(self) -> str:
        return (
            f"TestConfig(mode={self.mode.value}, "
            f"mock_claude={self.mock_claude_api}, "
            f"mock_gpu={self.mock_gpu_tools}, "
            f"mock_cpu={self.mock_cpu_tools})"
        )


# Singleton for easy access
_config: Optional[TestConfig] = None


def get_test_config() -> TestConfig:
    """Get the global test configuration (creates from env if needed)."""
    global _config
    if _config is None:
        _config = TestConfig.from_env()
    return _config


def reset_test_config():
    """Reset the global test configuration (for testing the test framework)."""
    global _config
    _config = None
