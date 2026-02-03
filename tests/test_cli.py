"""
Tests for the CLI display and orchestrator components.
"""

import sys
from pathlib import Path
from io import StringIO

import pytest

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))


class TestTaskParser:
    """Test task parsing from Claude responses."""

    def test_parse_tasks_block(self):
        """Test parsing [TASKS] block."""
        from agenticcre.cli.orchestrator import TaskParser

        text = """
        [TASKS]
        1. Analyze target cell type
        2. Generate candidate sequences
        3. Validate motif content
        [/TASKS]
        """

        tasks = TaskParser.parse_tasks_block(text)
        assert len(tasks) == 3
        assert tasks[0] == "Analyze target cell type"
        assert tasks[1] == "Generate candidate sequences"
        assert tasks[2] == "Validate motif content"

    def test_parse_empty_tasks(self):
        """Test parsing when no tasks block exists."""
        from agenticcre.cli.orchestrator import TaskParser

        text = "Just some regular text without tasks."
        tasks = TaskParser.parse_tasks_block(text)
        assert tasks == []

    def test_parse_task_updates(self):
        """Test parsing [TASK_UPDATE] markers."""
        from agenticcre.cli.orchestrator import TaskParser

        text = """
        [TASK_UPDATE] 1 -> in_progress
        Doing some work...
        [TASK_UPDATE] 1 -> complete
        [TASK_UPDATE] 2 -> in_progress
        """

        updates = TaskParser.parse_task_updates(text)
        assert len(updates) == 3
        assert updates[0] == (1, "in_progress")
        assert updates[1] == (1, "complete")
        assert updates[2] == (2, "in_progress")


class TestTaskStatus:
    """Test TaskStatus enum."""

    def test_status_values(self):
        """Test that all status values are defined."""
        from agenticcre.cli.display import TaskStatus

        assert TaskStatus.PENDING.value == "pending"
        assert TaskStatus.IN_PROGRESS.value == "in_progress"
        assert TaskStatus.COMPLETED.value == "completed"
        assert TaskStatus.FAILED.value == "failed"
        assert TaskStatus.SKIPPED.value == "skipped"


class TestAgenticCREDisplay:
    """Test the display class."""

    def test_add_task(self):
        """Test adding tasks."""
        from agenticcre.cli.display import AgenticCREDisplay, TaskStatus

        display = AgenticCREDisplay()
        idx = display.add_task("Test task")

        assert idx == 0
        assert len(display.tasks) == 1
        assert display.tasks[0].description == "Test task"
        assert display.tasks[0].status == TaskStatus.PENDING

    def test_update_task(self):
        """Test updating task status."""
        from agenticcre.cli.display import AgenticCREDisplay, TaskStatus

        display = AgenticCREDisplay()
        display.add_task("Test task")

        display.update_task(0, TaskStatus.IN_PROGRESS)
        assert display.tasks[0].status == TaskStatus.IN_PROGRESS
        assert display.tasks[0].started_at is not None

        display.update_task(0, TaskStatus.COMPLETED, result="Done!")
        assert display.tasks[0].status == TaskStatus.COMPLETED
        assert display.tasks[0].result == "Done!"
        assert display.tasks[0].completed_at is not None

    def test_set_current_operation(self):
        """Test setting current operation."""
        from agenticcre.cli.display import AgenticCREDisplay

        display = AgenticCREDisplay()
        display.set_current_operation("Testing...", {"key": "value"})

        assert display.current_operation == "Testing..."
        assert display.current_operation_details == {"key": "value"}

        display.set_current_operation(None)
        assert display.current_operation is None

    def test_add_reasoning(self):
        """Test adding reasoning steps."""
        from agenticcre.cli.display import AgenticCREDisplay, ReasoningDisplay

        display = AgenticCREDisplay()

        for i in range(5):
            display.add_reasoning(ReasoningDisplay(
                step_number=i,
                tool_name=f"tool_{i}",
                rationale=f"Reason {i}",
                confidence="HIGH",
            ))

        # Should only keep last 3
        assert len(display.reasoning_steps) == 3
        assert display.reasoning_steps[-1].step_number == 4

    def test_clear_tasks(self):
        """Test clearing tasks."""
        from agenticcre.cli.display import AgenticCREDisplay

        display = AgenticCREDisplay()
        display.add_task("Task 1")
        display.add_task("Task 2")
        display.clear_tasks()

        assert len(display.tasks) == 0


class TestQuestionOption:
    """Test QuestionOption dataclass."""

    def test_basic_option(self):
        """Test creating a basic option."""
        from agenticcre.cli.display import QuestionOption

        opt = QuestionOption("Option 1", "Description", recommended=True)
        assert opt.label == "Option 1"
        assert opt.description == "Description"
        assert opt.recommended is True

    def test_option_defaults(self):
        """Test option defaults."""
        from agenticcre.cli.display import QuestionOption

        opt = QuestionOption("Option 1")
        assert opt.description is None
        assert opt.recommended is False


class TestCLIOrchestrator:
    """Test the CLI orchestrator."""

    def test_tool_task_matching(self):
        """Test matching tools to tasks."""
        from agenticcre.cli.display import AgenticCREDisplay, TaskStatus
        from agenticcre.cli.orchestrator import CLIOrchestrator

        display = AgenticCREDisplay()
        display.add_task("Analyze cell type")
        display.add_task("Optimize sequence")
        display.add_task("Validate motifs")

        # Create orchestrator without initializing the SDK client
        orchestrator = CLIOrchestrator.__new__(CLIOrchestrator)
        orchestrator.display = display
        orchestrator._task_mappings = []

        # Test matching
        match = orchestrator._match_tool_to_task("decima_optimize")
        # Should match "Optimize sequence" (index 1) since it contains "optimi"
        assert match is not None


class TestTaskItem:
    """Test TaskItem dataclass."""

    def test_task_item_creation(self):
        """Test creating a task item."""
        from agenticcre.cli.display import TaskItem, TaskStatus

        task = TaskItem(description="Test task")
        assert task.description == "Test task"
        assert task.status == TaskStatus.PENDING
        assert task.substatus is None
        assert task.result is None

    def test_task_item_with_status(self):
        """Test task item with different status."""
        from agenticcre.cli.display import TaskItem, TaskStatus

        task = TaskItem(
            description="Test task",
            status=TaskStatus.COMPLETED,
            result="Success!"
        )
        assert task.status == TaskStatus.COMPLETED
        assert task.result == "Success!"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
