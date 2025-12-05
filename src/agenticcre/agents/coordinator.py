"""
Workflow Coordinator for orchestrating multi-agent interactions.

The Coordinator manages:
1. State management across subtask executions
2. Inter-agent communication
3. Resource allocation
4. Progress monitoring
5. Error recovery strategies

This is used by MetaAgent to manage workflow execution.
"""

from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum
import time


class SubtaskStatus(Enum):
    """Status of a subtask in the workflow."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class SubtaskExecution:
    """
    Records execution details for a subtask.

    Attributes:
        name: Subtask identifier
        status: Current status
        start_time: When execution started
        end_time: When execution finished
        duration: Total execution time (seconds)
        result: Execution result
        error: Error message if failed
        retry_count: Number of retries attempted
    """
    name: str
    status: SubtaskStatus = SubtaskStatus.PENDING
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    duration: Optional[float] = None
    result: Optional[Any] = None
    error: Optional[str] = None
    retry_count: int = 0


class WorkflowState:
    """
    Maintains state across subtask executions.

    The workflow state acts as a shared memory where:
    - Subtasks read inputs
    - Subtasks write outputs
    - Meta-Agent tracks progress

    Example:
        >>> state = WorkflowState()
        >>>
        >>> # Subtask 1 writes marker genes
        >>> state.set("marker_genes", ["myod1", "myog", "mylz2"])
        >>>
        >>> # Subtask 2 reads marker genes
        >>> markers = state.get("marker_genes")
        >>> # ... use markers to initialize sequence ...
        >>> state.set("start_sequence", "ATCG..."*50)
        >>>
        >>> # Subtask 3 optimizes sequence
        >>> start_seq = state.get("start_sequence")
        >>> # ... run optimization ...
        >>> state.set("optimized_sequence", result)
    """

    def __init__(self):
        """Initialize empty workflow state."""
        self._state: Dict[str, Any] = {}
        self._history: List[Dict[str, Any]] = []

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get value from workflow state.

        Args:
            key: State variable name
            default: Default value if key not found

        Returns:
            Value from state, or default
        """
        return self._state.get(key, default)

    def set(self, key: str, value: Any):
        """
        Set value in workflow state.

        Args:
            key: State variable name
            value: Value to store

        Logs the update to history for debugging/transparency.
        """
        self._state[key] = value
        self._history.append({
            "action": "set",
            "key": key,
            "timestamp": time.time()
        })

    def has(self, key: str) -> bool:
        """
        Check if key exists in state.

        Args:
            key: State variable name

        Returns:
            True if key exists
        """
        return key in self._state

    def require(self, *keys: str):
        """
        Assert that required keys exist in state.

        Args:
            *keys: Required key names

        Raises:
            KeyError: If any key is missing

        Example:
            >>> state.require("start_sequence", "objective_function")
            >>> # Raises KeyError if either key missing
        """
        missing = [k for k in keys if k not in self._state]
        if missing:
            raise KeyError(
                f"Missing required state variables: {missing}. "
                f"Available: {list(self._state.keys())}"
            )

    def snapshot(self) -> Dict[str, Any]:
        """
        Get copy of current state.

        Returns:
            Dict containing current state

        Useful for checkpointing or debugging.
        """
        return self._state.copy()

    def restore(self, snapshot: Dict[str, Any]):
        """
        Restore state from snapshot.

        Args:
            snapshot: Previous state snapshot

        Useful for rollback after failed subtasks.
        """
        self._state = snapshot.copy()
        self._history.append({
            "action": "restore",
            "timestamp": time.time()
        })


class WorkflowCoordinator:
    """
    Coordinates execution of subtasks with state management and error recovery.

    The coordinator:
    1. Executes subtasks in order
    2. Manages workflow state
    3. Handles errors and retries
    4. Tracks execution metrics
    5. Provides progress monitoring

    Usage:
        >>> coordinator = WorkflowCoordinator()
        >>>
        >>> # Define subtask executors
        >>> def find_markers(state):
        ...     markers = ["myod1", "myog"]
        ...     state.set("marker_genes", markers)
        ...     return {"markers": markers}
        >>>
        >>> def optimize_seq(state):
        ...     markers = state.get("marker_genes")
        ...     # ... optimization logic ...
        ...     state.set("optimized_sequence", result)
        ...     return {"sequence": result}
        >>>
        >>> # Register subtasks
        >>> coordinator.register_subtask("find_markers", find_markers)
        >>> coordinator.register_subtask("optimize", optimize_seq)
        >>>
        >>> # Execute workflow
        >>> result = coordinator.execute(["find_markers", "optimize"])
    """

    def __init__(
        self,
        max_retries: int = 2,
        retry_delay: float = 1.0
    ):
        """
        Initialize workflow coordinator.

        Args:
            max_retries: Maximum retry attempts per subtask
            retry_delay: Delay between retries (seconds)
        """
        self.state = WorkflowState()
        self.subtask_executors: Dict[str, Callable] = {}
        self.execution_log: List[SubtaskExecution] = []
        self.max_retries = max_retries
        self.retry_delay = retry_delay

    def register_subtask(
        self,
        name: str,
        executor: Callable[[WorkflowState], Any]
    ):
        """
        Register a subtask executor function.

        Args:
            name: Subtask identifier
            executor: Function that takes WorkflowState and returns result
                     The function should:
                     - Read inputs from state using state.get()
                     - Execute the subtask
                     - Write outputs to state using state.set()
                     - Return result dict

        Example:
            >>> def my_subtask(state: WorkflowState) -> Dict:
            ...     # Read input
            ...     input_data = state.get("input_key")
            ...
            ...     # Do work
            ...     result = process(input_data)
            ...
            ...     # Write output
            ...     state.set("output_key", result)
            ...
            ...     return {"status": "success", "value": result}
            >>>
            >>> coordinator.register_subtask("my_subtask", my_subtask)
        """
        self.subtask_executors[name] = executor

    def execute(
        self,
        subtask_names: List[str],
        verbose: bool = True
    ) -> Dict[str, Any]:
        """
        Execute a sequence of subtasks.

        Args:
            subtask_names: Ordered list of subtasks to execute
            verbose: Print progress messages

        Returns:
            Dict with:
                - success: Whether all subtasks succeeded
                - results: List of subtask results
                - executions: List of SubtaskExecution records
                - state: Final workflow state

        Example:
            >>> result = coordinator.execute(
            ...     ["find_markers", "initialize_seq", "optimize", "validate"],
            ...     verbose=True
            ... )
            >>> if result["success"]:
            ...     final_seq = result["state"].get("optimized_sequence")
        """
        if verbose:
            print(f"Executing {len(subtask_names)} subtasks...")
            print()

        all_succeeded = True

        for i, name in enumerate(subtask_names, 1):
            if verbose:
                print(f"[{i}/{len(subtask_names)}] {name}")

            execution = SubtaskExecution(name=name)
            execution.status = SubtaskStatus.RUNNING
            execution.start_time = time.time()

            # Execute with retries
            success = False
            for attempt in range(self.max_retries + 1):
                try:
                    if name not in self.subtask_executors:
                        raise KeyError(
                            f"Subtask '{name}' not registered. "
                            f"Available: {list(self.subtask_executors.keys())}"
                        )

                    executor = self.subtask_executors[name]
                    result = executor(self.state)

                    execution.result = result
                    execution.status = SubtaskStatus.COMPLETED
                    success = True

                    if verbose:
                        print(f"  ✓ Completed")

                    break

                except Exception as e:
                    execution.retry_count = attempt

                    if attempt < self.max_retries:
                        if verbose:
                            print(f"  ⚠ Failed (attempt {attempt + 1}), retrying...")
                        time.sleep(self.retry_delay)
                    else:
                        execution.status = SubtaskStatus.FAILED
                        execution.error = str(e)
                        all_succeeded = False

                        if verbose:
                            print(f"  ✗ Failed: {e}")

            execution.end_time = time.time()
            execution.duration = execution.end_time - execution.start_time
            self.execution_log.append(execution)

            if not success:
                break  # Stop on first failure

            if verbose:
                print()

        return {
            "success": all_succeeded,
            "results": [ex.result for ex in self.execution_log],
            "executions": self.execution_log,
            "state": self.state.snapshot()
        }

    def get_execution_summary(self) -> str:
        """
        Generate human-readable execution summary.

        Returns:
            String with execution statistics

        Example:
            >>> result = coordinator.execute([...])
            >>> print(coordinator.get_execution_summary())
        """
        if not self.execution_log:
            return "No executions recorded"

        total = len(self.execution_log)
        completed = sum(1 for ex in self.execution_log if ex.status == SubtaskStatus.COMPLETED)
        failed = sum(1 for ex in self.execution_log if ex.status == SubtaskStatus.FAILED)
        total_time = sum(ex.duration or 0 for ex in self.execution_log)

        summary = f"""
Workflow Execution Summary
==========================
Total subtasks: {total}
Completed: {completed}
Failed: {failed}
Total time: {total_time:.2f}s

Subtask Details:
"""
        for ex in self.execution_log:
            status_emoji = {
                SubtaskStatus.COMPLETED: "✓",
                SubtaskStatus.FAILED: "✗",
                SubtaskStatus.SKIPPED: "⊘"
            }.get(ex.status, "?")

            summary += f"\n{status_emoji} {ex.name}: {ex.status.value}"
            if ex.duration:
                summary += f" ({ex.duration:.2f}s)"
            if ex.retry_count > 0:
                summary += f" [retried {ex.retry_count}x]"
            if ex.error:
                summary += f"\n  Error: {ex.error}"

        return summary


# Example usage
if __name__ == "__main__":
    print("=" * 70)
    print("WORKFLOW COORDINATOR DEMO")
    print("=" * 70)
    print()

    # Create coordinator
    coordinator = WorkflowCoordinator()

    # Define example subtasks
    def subtask_1(state: WorkflowState):
        """Find marker genes."""
        print("  Finding marker genes...")
        markers = ["myod1", "myog", "mylz2"]
        state.set("marker_genes", markers)
        return {"markers": markers}

    def subtask_2(state: WorkflowState):
        """Initialize sequence."""
        print("  Initializing sequence...")
        markers = state.get("marker_genes")
        print(f"    Using {len(markers)} markers")
        sequence = "ATCG" * 50
        state.set("start_sequence", sequence)
        return {"sequence": sequence}

    def subtask_3(state: WorkflowState):
        """Optimize sequence."""
        print("  Optimizing sequence...")
        start_seq = state.get("start_sequence")
        print(f"    Starting from {len(start_seq)}bp")
        # Mock optimization
        optimized = start_seq[:100] + "TATA" + start_seq[104:]
        state.set("optimized_sequence", optimized)
        return {"optimized": optimized, "improvement": 0.15}

    # Register subtasks
    coordinator.register_subtask("find_markers", subtask_1)
    coordinator.register_subtask("initialize", subtask_2)
    coordinator.register_subtask("optimize", subtask_3)

    # Execute workflow
    result = coordinator.execute(
        ["find_markers", "initialize", "optimize"],
        verbose=True
    )

    print()
    print(coordinator.get_execution_summary())
    print()
    print(f"Success: {result['success']}")
    print(f"Final state keys: {list(result['state'].keys())}")
