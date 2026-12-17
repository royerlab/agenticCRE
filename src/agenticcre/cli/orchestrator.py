"""
CLI Orchestrator for AgenticCRE.

Wires the Rich display to the SDK client, providing:
- Automatic task extraction from Claude's responses
- Progress updates via tool call hooks
- Interactive question routing
- Reasoning visualization
"""

from __future__ import annotations

import re
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable, Dict, List, Optional
from datetime import datetime

if TYPE_CHECKING:
    from agenticcre.sdk.client import ToolCallHooks
    from agenticcre.sdk.result import DeviationRecord, DesignResult, ReasoningStep

from .display import (
    AgenticCREDisplay,
    TaskStatus,
    TaskItem,
    ReasoningDisplay,
    QuestionOption,
    SLURMJobDisplay,
)


@dataclass
class TaskMapping:
    """Maps Claude's task descriptions to display tasks."""
    task_index: int
    description: str
    tool_pattern: Optional[str] = None  # Regex pattern to match tool names


class TaskParser:
    """
    Parses task lists from Claude's responses.

    Looks for patterns like:
    [TASKS]
    1. Analyze target cell type
    2. Generate candidate sequences
    [/TASKS]

    Or inline markers:
    [TASK_UPDATE] 1 -> in_progress
    [TASK_UPDATE] 1 -> complete
    """

    TASKS_BLOCK_PATTERN = re.compile(
        r'\[TASKS\](.*?)\[/TASKS\]',
        re.DOTALL | re.IGNORECASE
    )

    TASK_ITEM_PATTERN = re.compile(
        r'^\s*(\d+)\.\s*(.+)$',
        re.MULTILINE
    )

    TASK_UPDATE_PATTERN = re.compile(
        r'\[TASK_UPDATE\]\s*(\d+)\s*->\s*(\w+)',
        re.IGNORECASE
    )

    @classmethod
    def parse_tasks_block(cls, text: str) -> List[str]:
        """Parse a [TASKS] block into a list of task descriptions."""
        match = cls.TASKS_BLOCK_PATTERN.search(text)
        if not match:
            return []

        block = match.group(1)
        tasks = []
        for item_match in cls.TASK_ITEM_PATTERN.finditer(block):
            tasks.append(item_match.group(2).strip())

        return tasks

    @classmethod
    def parse_task_updates(cls, text: str) -> List[tuple[int, str]]:
        """Parse [TASK_UPDATE] markers. Returns list of (task_num, new_status)."""
        updates = []
        for match in cls.TASK_UPDATE_PATTERN.finditer(text):
            task_num = int(match.group(1))
            status = match.group(2).lower()
            updates.append((task_num, status))
        return updates


class CLIOrchestrator:
    """
    Orchestrates the CLI experience around AgenticCREClient.

    Provides a Claude Code-like interface by:
    1. Extracting tasks from Claude's planning responses
    2. Updating task status based on tool calls
    3. Displaying reasoning steps
    4. Routing questions to interactive prompts

    Usage:
        display = AgenticCREDisplay()
        orchestrator = CLIOrchestrator(display)

        with display.live_context():
            result = orchestrator.run("Design an eye enhancer at 24hpf")
    """

    # Map tool names to likely task patterns
    TOOL_TASK_HINTS = {
        "decima_list_celltypes": "cell type",
        "decima_filter_tasks": "target|background",
        "decima_predict": "predict",
        "decima_optimize": "optimi|design|generate",
        "multi_init_optimize": "optimi|design|generate|multi",
        "similarity_optimize": "optimi|similar",
        "jaspar_scan": "motif|jaspar|tfbs",
        "polygraph_score": "natural|polygraph",
        "validate_motifs": "valid",
        "atlas_search": "atlas|expression",
        "atac_peaks_near_tss": "atac|chromatin|access",
    }

    def __init__(
        self,
        display: AgenticCREDisplay,
        organism: str = "zebrafish",
        model: str = "claude-opus-4-6",
        verbose: bool = False,
        execution_mode: str = "auto",
        slurm_poll_interval: float = 30.0,
        **client_kwargs
    ):
        """
        Initialize the orchestrator.

        Args:
            display: The AgenticCREDisplay instance
            organism: Target organism
            model: Claude model to use
            verbose: Also print to console (in addition to display)
            execution_mode: How to run GPU tools: "auto", "slurm", "direct"
            slurm_poll_interval: How often to poll SLURM job status (seconds)
            **client_kwargs: Additional kwargs for AgenticCREClient
        """
        self.display = display
        self.organism = organism
        self.model = model
        self.verbose = verbose
        self.execution_mode = execution_mode

        # Task tracking
        self._task_mappings: List[TaskMapping] = []
        self._current_task_index: Optional[int] = None
        self._tasks_extracted: bool = False

        # Question handling
        self._pending_question: Optional[Dict] = None
        self._question_callback: Optional[Callable] = None

        # Keep the legacy client and tool registry off the CLI startup path.
        from agenticcre.sdk.client import AgenticCREClient

        self._client = AgenticCREClient(
            organism=organism,
            model=model,
            verbose=verbose,
            hooks=self._create_hooks(),
            execution_mode=execution_mode,
            slurm_poll_interval=slurm_poll_interval,
            **client_kwargs
        )

    def _create_hooks(self) -> ToolCallHooks:
        """Create hooks that update the display."""
        from agenticcre.sdk.client import ToolCallHooks

        return ToolCallHooks(
            pre_tool_use=self._on_pre_tool_use,
            post_tool_use=self._on_post_tool_use,
            on_reasoning_parsed=self._on_reasoning_parsed,
            on_deviation_detected=self._on_deviation_detected,
            on_slurm_status=self._on_slurm_status_update,
        )

    def _on_pre_tool_use(
        self,
        tool_name: str,
        tool_input: Dict,
        reasoning_step: Optional[ReasoningStep]
    ):
        """Called before each tool execution."""
        # Handle special ask_user_question tool
        if tool_name == "ask_user_question":
            self._handle_question_tool(tool_input)
            return

        # Update current operation display
        details = self._format_tool_details(tool_name, tool_input)
        self.display.set_current_operation(f"Running {tool_name}...", details)

        # Try to match to a task
        matched_task = self._match_tool_to_task(tool_name)
        if matched_task is not None:
            self._current_task_index = matched_task
            self.display.update_task(matched_task, TaskStatus.IN_PROGRESS)

    def _on_post_tool_use(
        self,
        tool_name: str,
        tool_output: Dict,
        success: bool,
        duration: float
    ):
        """Called after each tool execution."""
        # Clear current operation
        self.display.set_current_operation(None)

        # Update task status
        if self._current_task_index is not None:
            status = TaskStatus.COMPLETED if success else TaskStatus.FAILED
            result = self._format_tool_result(tool_name, tool_output) if success else None
            self.display.update_task(self._current_task_index, status, result=result)
            self._current_task_index = None

    def _on_reasoning_parsed(self, step: ReasoningStep):
        """Called when a reasoning step is parsed."""
        reasoning_display = ReasoningDisplay(
            step_number=step.step_number,
            tool_name=step.chosen_tool,
            rationale=step.tool_rationale[:100] + "..." if len(step.tool_rationale) > 100 else step.tool_rationale,
            confidence=step.confidence.value if step.confidence else "MEDIUM",
            expected=step.success_criteria,
        )
        self.display.add_reasoning(reasoning_display)

    def _on_deviation_detected(self, deviation: DeviationRecord):
        """Called when a workflow deviation is detected."""
        # Ask user for confirmation on high-risk deviations
        if "high" in deviation.risk_assessment.lower():
            confirmed = self.display.ask_confirmation(
                f"Deviation detected: {deviation.actual_action}\n"
                f"Risk: {deviation.risk_assessment}\n"
                f"Allow this deviation?"
            )
            if not confirmed:
                raise ValueError(f"User rejected deviation: {deviation.actual_action}")

    def _on_slurm_status_update(self, job_id: str, status: str, elapsed_seconds: float):
        """Called when SLURM job status changes."""
        # Get the current tool name from context
        tool_name = "compute job"
        if self._current_task_index is not None and self._current_task_index < len(self.display.tasks):
            tool_name = self.display.tasks[self._current_task_index].description

        # Update display
        if status in ("completed", "failed"):
            # Clear SLURM display when job finishes
            self.display.clear_slurm_status()
        else:
            self.display.set_slurm_status(
                job_id=job_id,
                tool_name=tool_name,
                status=status,
                elapsed_seconds=elapsed_seconds,
            )

    def _handle_question_tool(self, tool_input: Dict):
        """Handle the ask_user_question tool by showing interactive prompt."""
        question = tool_input.get("question", "")
        options_raw = tool_input.get("options", [])
        recommended = tool_input.get("recommended")

        options = [
            QuestionOption(
                label=opt,
                recommended=(i == recommended) if recommended is not None else False
            )
            for i, opt in enumerate(options_raw)
        ]

        choice_idx, answer = self.display.ask_question(question, options)
        self._pending_question = {"answer": answer, "index": choice_idx}

    def _match_tool_to_task(self, tool_name: str) -> Optional[int]:
        """Try to match a tool name to a task in the list."""
        # Check explicit mappings first
        for mapping in self._task_mappings:
            if mapping.tool_pattern:
                if re.search(mapping.tool_pattern, tool_name, re.IGNORECASE):
                    return mapping.task_index

        # Use hints to match by task description
        hint_pattern = self.TOOL_TASK_HINTS.get(tool_name)
        if hint_pattern:
            for i, task in enumerate(self.display.tasks):
                if task.status == TaskStatus.PENDING:
                    if re.search(hint_pattern, task.description, re.IGNORECASE):
                        return i

        # Default: advance to next pending task
        for i, task in enumerate(self.display.tasks):
            if task.status == TaskStatus.PENDING:
                return i

        return None

    def _format_tool_details(self, tool_name: str, tool_input: Dict) -> Dict[str, Any]:
        """Format tool input for display."""
        details = {}

        if tool_name == "decima_optimize":
            details["Target"] = tool_input.get("target_celltype", "unknown")
            details["Timepoint"] = tool_input.get("timepoint", "unknown")
            details["Iterations"] = tool_input.get("max_iterations", 50)

        elif tool_name == "multi_init_optimize":
            details["Target"] = tool_input.get("target_celltype", "unknown")
            details["Initializations"] = tool_input.get("n_initializations", 10)

        elif tool_name == "jaspar_scan":
            details["Threshold"] = tool_input.get("threshold", 0.8)

        elif tool_name == "decima_predict":
            seq = tool_input.get("sequence", "")
            details["Sequence length"] = f"{len(seq)} bp"

        return details

    def _format_tool_result(self, tool_name: str, tool_output: Dict) -> Optional[str]:
        """Format tool output for task result display."""
        if "error" in tool_output:
            return None

        if tool_name == "decima_optimize":
            score = tool_output.get("best_score", 0)
            improvement = tool_output.get("improvement", 0)
            return f"Score: {score:.3f} (+{improvement:.3f})"

        elif tool_name == "multi_init_optimize":
            score = tool_output.get("best_score", 0)
            best_init = tool_output.get("best_init_index", "?")
            return f"Score: {score:.3f} (init #{best_init})"

        elif tool_name == "jaspar_scan":
            n_motifs = tool_output.get("n_motifs", 0)
            return f"Found {n_motifs} motifs"

        elif tool_name == "polygraph_score":
            scores = tool_output.get("scores", [])
            if scores:
                nat = scores[0].get("naturalness", 0)
                return f"Naturalness: {nat:.3f}"

        return None

    def _process_claude_text(self, text: str):
        """Process Claude's text response for tasks and updates."""
        # Extract tasks block if present and not already done
        if not self._tasks_extracted:
            tasks = TaskParser.parse_tasks_block(text)
            if tasks:
                self._tasks_extracted = True
                for i, task_desc in enumerate(tasks):
                    idx = self.display.add_task(task_desc)
                    self._task_mappings.append(TaskMapping(
                        task_index=idx,
                        description=task_desc,
                    ))

        # Process task updates
        updates = TaskParser.parse_task_updates(text)
        for task_num, status_str in updates:
            # Convert 1-indexed to 0-indexed
            task_idx = task_num - 1
            if 0 <= task_idx < len(self.display.tasks):
                if status_str == "in_progress":
                    self.display.update_task(task_idx, TaskStatus.IN_PROGRESS)
                elif status_str in ("complete", "completed", "done"):
                    self.display.update_task(task_idx, TaskStatus.COMPLETED)
                elif status_str in ("failed", "error"):
                    self.display.update_task(task_idx, TaskStatus.FAILED)
                elif status_str == "skipped":
                    self.display.update_task(task_idx, TaskStatus.SKIPPED)

    def run(
        self,
        goal: str,
        max_turns: int = 20,
    ) -> DesignResult:
        """
        Run the design workflow with CLI visualization.

        Args:
            goal: Natural language design goal
            max_turns: Maximum conversation turns

        Returns:
            DesignResult from the SDK client
        """
        # Set up display
        self.display.set_goal(goal)
        self.display.set_status("Starting design session...")

        # Add initial planning task
        self.display.add_task("Analyze goal and plan approach", TaskStatus.IN_PROGRESS)

        try:
            # Run the design
            # Note: We patch the client to capture text responses
            result = self._run_with_text_capture(goal, max_turns)

            # Mark success
            self.display.set_status("Design complete!")

            # Show result
            if result.designed_sequence:
                self.display.print_sequence(result.designed_sequence)

            return result

        except Exception as e:
            self.display.set_status(f"Error: {e}")
            self.display.print_error(str(e))
            raise

    def _run_with_text_capture(self, goal: str, max_turns: int) -> DesignResult:
        """Run design while capturing text for task extraction."""
        # Store original system prompt
        original_prompt = self._client._system_prompt

        # Enhance prompt with task decomposition instructions
        enhanced_prompt = original_prompt + "\n\n" + TASK_DECOMPOSITION_PROMPT

        self._client._system_prompt = enhanced_prompt

        try:
            # Run the design
            session = self._client.design(goal, max_turns=max_turns, return_session=True)

            # Process all assistant turns for task extraction
            for turn in session.turns:
                if turn.get("role") == "assistant":
                    content = turn.get("content", [])
                    for block in content:
                        if isinstance(block, dict) and block.get("type") == "text":
                            self._process_claude_text(block.get("text", ""))
                        elif isinstance(block, str):
                            self._process_claude_text(block)

            # Mark planning task as complete
            self.display.update_task(0, TaskStatus.COMPLETED)

            return session.result

        finally:
            # Restore original prompt
            self._client._system_prompt = original_prompt


# Task decomposition prompt addition
TASK_DECOMPOSITION_PROMPT = """
## Task Decomposition

Before starting work, decompose the design goal into discrete tasks.
Output your plan in this format:

[TASKS]
1. First task description
2. Second task description
3. Third task description
[/TASKS]

As you complete each task, mark it:
- Starting a task: [TASK_UPDATE] 1 -> in_progress
- Completing a task: [TASK_UPDATE] 1 -> complete
- If a task fails: [TASK_UPDATE] 1 -> failed

This helps track progress throughout the design workflow.
"""


def create_orchestrator(
    display: Optional[AgenticCREDisplay] = None,
    execution_mode: str = "auto",
    slurm_poll_interval: float = 30.0,
    **kwargs
) -> CLIOrchestrator:
    """
    Create an orchestrator with default settings.

    Args:
        display: Optional display instance (creates new one if not provided)
        execution_mode: How to run GPU tools: "auto", "slurm", "direct"
        slurm_poll_interval: How often to poll SLURM job status (seconds)
        **kwargs: Additional kwargs for CLIOrchestrator

    Returns:
        Configured CLIOrchestrator instance
    """
    if display is None:
        display = AgenticCREDisplay()
    return CLIOrchestrator(
        display,
        execution_mode=execution_mode,
        slurm_poll_interval=slurm_poll_interval,
        **kwargs
    )
