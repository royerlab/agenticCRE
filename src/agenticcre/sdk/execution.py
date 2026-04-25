"""
Execution routing layer for AgenticCRE.

This module routes tool calls to the appropriate executor based on:
- The current execution environment (login node vs compute node)
- Whether the tool requires GPU resources
- User-specified execution mode

SLURM-eligible tools (require GPU):
- decima_optimize
- decima_predict
- multi_init_optimize
- similarity_optimize

Local-only tools (CPU only, fast):
- decima_list_celltypes
- decima_filter_tasks
- jaspar_scan
- motif_scan
- etc.

Usage:
    from agenticcre.sdk.execution import ExecutionRouter, ExecutionMode

    router = ExecutionRouter(mode=ExecutionMode.AUTO)
    result = router.execute("decima_optimize", {"target_celltype": "myotome"})
"""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set
import os
import tempfile

from agenticcre.sdk.environment import (
    NodeType,
    detect_node_type,
    is_slurm_available,
    should_use_slurm,
)


class ExecutionMode(Enum):
    """Execution mode for tool calls."""
    AUTO = "auto"       # Automatically detect based on environment
    SLURM = "slurm"     # Always offload to SLURM (error if unavailable)
    DIRECT = "direct"   # Always run directly (may fail without GPU)


# Tools that require GPU and should be offloaded to SLURM
SLURM_ELIGIBLE_TOOLS: Set[str] = {
    "decima_optimize",
    "decima_predict",
    "multi_init_optimize",
    "similarity_optimize",
    "grelu_optimize",
    "ledidi_edit",
    "ledidi_optimize",
    "ledidi_compare_to_ism",
    # "coda_optimize" — deprecated 2026-04-23; use grelu_optimize(model='mpra-gosai')
}

# Tools that are CPU-only and should always run locally
LOCAL_ONLY_TOOLS: Set[str] = {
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
}

# SLURM resource configurations per tool
SLURM_TOOL_CONFIGS: Dict[str, Dict[str, Any]] = {
    "decima_optimize": {
        "partition": "gpu",
        "gpus": 1,
        "memory": "32G",
        "time": "3:00:00",
        "cpus_per_task": 4,
    },
    "decima_predict": {
        "partition": "gpu",
        "gpus": 1,
        "memory": "16G",
        "time": "0:30:00",
        "cpus_per_task": 2,
    },
    "multi_init_optimize": {
        "partition": "gpu",
        "gpus": 1,
        "memory": "48G",
        "time": "4:00:00",
        "cpus_per_task": 4,
    },
    "similarity_optimize": {
        "partition": "gpu",
        "gpus": 1,
        "memory": "32G",
        "time": "2:00:00",
        "cpus_per_task": 4,
    },
    # "coda_optimize" — deprecated 2026-04-23. Config kept for benchmark
    # reproducibility if the tool is re-registered manually.
    "coda_optimize": {
        "partition": "gpu",
        "gpus": 1,
        "memory": "16G",
        "time": "1:00:00",
        "cpus_per_task": 2,
    },
    # gReLU covers human + mouse via Borzoi (524kb, heavy), ATAC-CATlas, and
    # MPRA-Gosai (200bp, light). Profile sized for Borzoi worst case — smaller
    # models complete well under the limit.
    "grelu_optimize": {
        "partition": "gpu",
        "gpus": 1,
        "memory": "80G",
        "time": "6:00:00",
        "cpus_per_task": 8,
    },
    "ledidi_edit": {
        "partition": "gpu",
        "gpus": 1,
        "memory": "32G",
        "time": "1:00:00",
        "cpus_per_task": 4,
    },
    "ledidi_optimize": {
        "partition": "gpu",
        "gpus": 1,
        "memory": "32G",
        "time": "2:00:00",
        "cpus_per_task": 4,
    },
    "ledidi_compare_to_ism": {
        "partition": "gpu",
        "gpus": 1,
        "memory": "32G",
        "time": "2:00:00",
        "cpus_per_task": 4,
    },
}


@dataclass
class ExecutionContext:
    """Context for tool execution."""
    tool_name: str
    tool_input: Dict[str, Any]
    mode: ExecutionMode = ExecutionMode.AUTO
    node_type: Optional[NodeType] = None
    use_slurm: bool = False
    slurm_config: Optional[Dict[str, Any]] = None


@dataclass
class SLURMStatusCallback:
    """Callback interface for SLURM status updates."""
    on_submitted: Optional[Callable[[str, str], None]] = None  # job_id, tool_name
    on_running: Optional[Callable[[str, str, float], None]] = None  # job_id, status, elapsed
    on_completed: Optional[Callable[[str, bool, float], None]] = None  # job_id, success, elapsed


class ExecutionRouter:
    """
    Routes tool calls to appropriate executors.

    Decides whether to run tools directly or offload to SLURM based on:
    - Execution mode (auto, slurm, direct)
    - Current environment (login vs compute node)
    - Tool type (GPU-required vs CPU-only)

    Example:
        router = ExecutionRouter(mode=ExecutionMode.AUTO)

        # On login node: submits to SLURM
        # On compute node: runs directly
        result = router.execute("decima_optimize", {"target_celltype": "myotome"})
    """

    def __init__(
        self,
        mode: ExecutionMode = ExecutionMode.AUTO,
        output_dir: Optional[Path] = None,
        poll_interval: float = 30.0,
        status_callback: Optional[SLURMStatusCallback] = None,
        verbose: bool = False,
    ):
        """
        Initialize the execution router.

        Args:
            mode: Execution mode (auto, slurm, direct)
            output_dir: Directory for SLURM job files. Defaults to temp dir.
            poll_interval: Interval for polling SLURM job status (seconds)
            status_callback: Optional callback for SLURM status updates
            verbose: Print verbose output
        """
        self.mode = mode
        self.output_dir = output_dir or Path(tempfile.mkdtemp(prefix="agenticcre_"))
        self.poll_interval = poll_interval
        self.status_callback = status_callback or SLURMStatusCallback()
        self.verbose = verbose

        # Lazily initialized SLURM executor
        self._slurm_executor = None

        # Detect environment once
        self._node_type = detect_node_type()
        self._slurm_available = is_slurm_available()

    @property
    def slurm_executor(self):
        """Lazily create SLURM executor."""
        if self._slurm_executor is None:
            from agenticcre.sdk.slurm_executor import SLURMToolExecutor
            self._slurm_executor = SLURMToolExecutor(
                output_dir=self.output_dir,
                poll_interval=self.poll_interval,
                status_callback=self.status_callback,
                verbose=self.verbose,
            )
        return self._slurm_executor

    def is_slurm_eligible(self, tool_name: str) -> bool:
        """Check if a tool is eligible for SLURM execution."""
        return tool_name in SLURM_ELIGIBLE_TOOLS

    def is_local_only(self, tool_name: str) -> bool:
        """Check if a tool should only run locally."""
        return tool_name in LOCAL_ONLY_TOOLS

    def get_slurm_config(self, tool_name: str) -> Dict[str, Any]:
        """Get SLURM configuration for a tool."""
        return SLURM_TOOL_CONFIGS.get(tool_name, {
            "partition": "gpu",
            "gpus": 1,
            "memory": "16G",
            "time": "1:00:00",
            "cpus_per_task": 2,
        })

    def should_use_slurm_for_tool(self, tool_name: str) -> bool:
        """
        Determine if SLURM should be used for a specific tool.

        Args:
            tool_name: Name of the tool

        Returns:
            True if the tool should be offloaded to SLURM
        """
        # Local-only tools never use SLURM
        if self.is_local_only(tool_name):
            return False

        # Non-eligible tools don't use SLURM
        if not self.is_slurm_eligible(tool_name):
            return False

        # Check mode
        if self.mode == ExecutionMode.DIRECT:
            return False

        if self.mode == ExecutionMode.SLURM:
            if not self._slurm_available:
                raise RuntimeError(
                    "SLURM mode requested but SLURM is not available. "
                    "Run from a system with SLURM installed."
                )
            return True

        # AUTO mode: use SLURM only on login nodes
        return self._node_type == NodeType.LOGIN and self._slurm_available

    def create_context(self, tool_name: str, tool_input: Dict[str, Any]) -> ExecutionContext:
        """Create execution context for a tool call."""
        use_slurm = self.should_use_slurm_for_tool(tool_name)

        return ExecutionContext(
            tool_name=tool_name,
            tool_input=tool_input,
            mode=self.mode,
            node_type=self._node_type,
            use_slurm=use_slurm,
            slurm_config=self.get_slurm_config(tool_name) if use_slurm else None,
        )

    def execute(
        self,
        tool_name: str,
        tool_input: Dict[str, Any],
        direct_handler: Optional[Callable] = None,
    ) -> Dict[str, Any]:
        """
        Execute a tool call, routing to SLURM if appropriate.

        Args:
            tool_name: Name of the tool to execute
            tool_input: Input parameters for the tool
            direct_handler: Optional handler for direct execution.
                           If not provided, uses registry.handle_tool_call

        Returns:
            Tool execution result
        """
        context = self.create_context(tool_name, tool_input)

        if self.verbose:
            print(f"[ExecutionRouter] Tool: {tool_name}")
            print(f"[ExecutionRouter] Mode: {self.mode.value}")
            print(f"[ExecutionRouter] Node type: {self._node_type.value}")
            print(f"[ExecutionRouter] Use SLURM: {context.use_slurm}")

        if context.use_slurm:
            # Offload to SLURM
            return self.slurm_executor.execute(
                tool_name=tool_name,
                tool_input=tool_input,
                slurm_config=context.slurm_config,
            )
        else:
            # Run directly
            if direct_handler is not None:
                return direct_handler(tool_name, tool_input)
            else:
                from agenticcre.sdk.tools.registry import handle_tool_call
                return handle_tool_call(tool_name, tool_input)

    def get_execution_info(self) -> Dict[str, Any]:
        """Get information about the current execution environment."""
        return {
            "mode": self.mode.value,
            "node_type": self._node_type.value,
            "slurm_available": self._slurm_available,
            "output_dir": str(self.output_dir),
            "poll_interval": self.poll_interval,
            "slurm_eligible_tools": sorted(SLURM_ELIGIBLE_TOOLS),
            "local_only_tools": sorted(LOCAL_ONLY_TOOLS),
        }


def create_execution_router(
    mode: str = "auto",
    output_dir: Optional[str] = None,
    poll_interval: float = 30.0,
    verbose: bool = False,
) -> ExecutionRouter:
    """
    Factory function to create an ExecutionRouter.

    Args:
        mode: Execution mode string ("auto", "slurm", "direct")
        output_dir: Output directory for SLURM files
        poll_interval: SLURM polling interval
        verbose: Verbose output

    Returns:
        Configured ExecutionRouter instance
    """
    mode_enum = ExecutionMode(mode.lower())
    output_path = Path(output_dir) if output_dir else None

    return ExecutionRouter(
        mode=mode_enum,
        output_dir=output_path,
        poll_interval=poll_interval,
        verbose=verbose,
    )
