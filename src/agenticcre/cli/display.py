"""
Rich terminal display for AgenticCRE.

Provides a Claude Code-like interface with:
- Task list visualization
- Progress indicators
- Interactive questions
- Reasoning display
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Callable

from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskID
from rich.table import Table
from rich.text import Text
from rich.prompt import IntPrompt, Prompt
from rich.rule import Rule
from rich.layout import Layout
from rich.syntax import Syntax
from rich.markdown import Markdown


class TaskStatus(Enum):
    """Status of a task in the task list."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class TaskItem:
    """A single task in the task list."""
    description: str
    status: TaskStatus = TaskStatus.PENDING
    substatus: Optional[str] = None  # e.g., "5/10 complete"
    result: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


@dataclass
class ReasoningDisplay:
    """A reasoning step to display."""
    step_number: int
    tool_name: str
    rationale: str
    confidence: str
    expected: Optional[str] = None
    # Enhanced fields for detailed chain-of-thought
    tools_considered: Optional[List[str]] = None  # Tools being evaluated
    decision_factors: Optional[List[str]] = None  # Why this tool was chosen
    phase: Optional[str] = None  # "planning", "execution", etc.


@dataclass
class SLURMJobDisplay:
    """SLURM job status for display."""
    job_id: str
    tool_name: str
    status: str  # pending, running, completed, failed
    elapsed_seconds: float = 0.0

    @property
    def elapsed_formatted(self) -> str:
        """Get formatted elapsed time string."""
        seconds = self.elapsed_seconds
        if seconds < 60:
            return f"{seconds:.0f}s"
        elif seconds < 3600:
            mins = int(seconds // 60)
            secs = int(seconds % 60)
            return f"{mins}m {secs}s"
        else:
            hours = int(seconds // 3600)
            mins = int((seconds % 3600) // 60)
            return f"{hours}h {mins}m"

    @property
    def status_icon(self) -> str:
        """Get status icon."""
        icons = {
            "pending": "[dim]⏳[/dim]",
            "submitted": "[yellow]📤[/yellow]",
            "running": "[cyan]🔄[/cyan]",
            "completed": "[green]✓[/green]",
            "failed": "[red]✗[/red]",
        }
        return icons.get(self.status, "[dim]?[/dim]")


@dataclass
class QuestionOption:
    """An option for a multiple choice question."""
    label: str
    description: Optional[str] = None
    recommended: bool = False


@dataclass
class ISMProgressDisplay:
    """Progress display for ISM optimization in demo mode."""
    current_round: int
    total_rounds: int
    current_specificity: float
    target_mean: float
    background_mean: float
    elapsed_time: float = 0.0
    last_change_position: Optional[int] = None
    last_change_base: Optional[str] = None
    delta_specificity: Optional[float] = None

    @property
    def progress_percent(self) -> float:
        """Get progress as percentage."""
        if self.total_rounds == 0:
            return 0.0
        return (self.current_round / self.total_rounds) * 100

    @property
    def elapsed_formatted(self) -> str:
        """Get formatted elapsed time string."""
        seconds = self.elapsed_time
        if seconds < 60:
            return f"{seconds:.0f}s"
        elif seconds < 3600:
            mins = int(seconds // 60)
            secs = int(seconds % 60)
            return f"{mins}m {secs}s"
        else:
            hours = int(seconds // 3600)
            mins = int((seconds % 3600) // 60)
            return f"{hours}h {mins}m"


class AgenticCREDisplay:
    """
    Rich terminal display for AgenticCRE sessions.

    Provides a visual interface similar to Claude Code with:
    - Header showing goal and session info
    - Task list with progress indicators
    - Current operation with spinner
    - Reasoning display (collapsible)
    - Interactive question prompts

    Usage:
        display = AgenticCREDisplay()
        with display.live_context():
            display.set_goal("Design an eye enhancer at 24hpf")
            display.add_task("Analyze target cell type")
            display.update_task(0, TaskStatus.IN_PROGRESS)
            # ... work happens ...
            display.update_task(0, TaskStatus.COMPLETED)
    """

    # Status icons
    ICONS = {
        TaskStatus.PENDING: "[dim]○[/dim]",
        TaskStatus.IN_PROGRESS: "[bold cyan]▶[/bold cyan]",
        TaskStatus.COMPLETED: "[bold green]✓[/bold green]",
        TaskStatus.FAILED: "[bold red]✗[/bold red]",
        TaskStatus.SKIPPED: "[dim]⊘[/dim]",
    }

    STATUS_LABELS = {
        TaskStatus.PENDING: "[dim]pending[/dim]",
        TaskStatus.IN_PROGRESS: "[cyan]running[/cyan]",
        TaskStatus.COMPLETED: "[green]done[/green]",
        TaskStatus.FAILED: "[red]failed[/red]",
        TaskStatus.SKIPPED: "[dim]skipped[/dim]",
    }

    def __init__(self, console: Optional[Console] = None):
        """Initialize the display."""
        self.console = console or Console()
        self._live: Optional[Live] = None

        # State
        self.session_id: Optional[str] = None
        self.goal: Optional[str] = None
        self.tasks: List[TaskItem] = []
        self.current_operation: Optional[str] = None
        self.current_operation_details: Dict[str, Any] = {}
        self.reasoning_steps: List[ReasoningDisplay] = []
        self.show_reasoning: bool = True
        self.status_message: Optional[str] = None

        # SLURM job tracking
        self.slurm_job: Optional[SLURMJobDisplay] = None

        # ISM progress tracking for demo mode
        self.ism_progress: Optional[ISMProgressDisplay] = None

        # Progress tracking for parallel jobs
        self._progress = Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            console=self.console,
        )
        self._parallel_tasks: Dict[str, TaskID] = {}

    def live_context(self) -> Live:
        """Get a Live context for continuous updates."""
        self._live = Live(
            self._render(),
            console=self.console,
            refresh_per_second=10,
            transient=False,
        )
        return self._live

    def _refresh(self):
        """Refresh the live display."""
        if self._live:
            self._live.update(self._render())

    def set_session(self, session_id: str, goal: str):
        """Set session info."""
        self.session_id = session_id
        self.goal = goal
        self._refresh()

    def set_goal(self, goal: str):
        """Set the current goal."""
        self.goal = goal
        self._refresh()

    def add_task(self, description: str, status: TaskStatus = TaskStatus.PENDING) -> int:
        """Add a task to the task list. Returns the task index."""
        task = TaskItem(description=description, status=status)
        if status == TaskStatus.IN_PROGRESS:
            task.started_at = datetime.now()
        self.tasks.append(task)
        self._refresh()
        return len(self.tasks) - 1

    def update_task(
        self,
        index: int,
        status: TaskStatus,
        substatus: Optional[str] = None,
        result: Optional[str] = None
    ):
        """Update task status."""
        if 0 <= index < len(self.tasks):
            task = self.tasks[index]
            old_status = task.status
            task.status = status
            task.substatus = substatus
            if result:
                task.result = result

            # Track timing
            if status == TaskStatus.IN_PROGRESS and old_status == TaskStatus.PENDING:
                task.started_at = datetime.now()
            elif status in (TaskStatus.COMPLETED, TaskStatus.FAILED):
                task.completed_at = datetime.now()

            self._refresh()

    def clear_tasks(self):
        """Clear all tasks."""
        self.tasks = []
        self._refresh()

    def set_current_operation(
        self,
        operation: Optional[str],
        details: Optional[Dict[str, Any]] = None
    ):
        """Set the current operation being performed."""
        self.current_operation = operation
        self.current_operation_details = details or {}
        self._refresh()

    def add_reasoning(self, step: ReasoningDisplay):
        """Add a reasoning step to display."""
        self.reasoning_steps.append(step)
        # Keep only last 3 for display
        if len(self.reasoning_steps) > 3:
            self.reasoning_steps = self.reasoning_steps[-3:]
        self._refresh()

    def animate_reasoning(
        self,
        step: ReasoningDisplay,
        tool_delay: float = 0.4,
        factor_delay: float = 0.3,
        speed_multiplier: float = 1.0,
    ):
        """
        Animate chain-of-thought with typewriter effect.

        Progressively reveals:
        1. Step header (e.g., "[Step 2] TOOL SELECTION")
        2. "Tools considered:" label
        3. Each tool one by one (tool_delay between each)
        4. Checkmark on selected tool
        5. "Decision factors:" with bullets
        6. Final "Selected:" and "Rationale:"

        Parameters
        ----------
        step : ReasoningDisplay
            The reasoning step to animate
        tool_delay : float
            Base delay between each tool reveal (seconds)
        factor_delay : float
            Base delay between each decision factor (seconds)
        speed_multiplier : float
            Speed multiplier (2.0 = 2x faster)
        """
        import time

        # Adjust delays for speed
        actual_tool_delay = tool_delay / speed_multiplier
        actual_factor_delay = factor_delay / speed_multiplier
        header_delay = 0.3 / speed_multiplier
        section_delay = 0.4 / speed_multiplier

        # Create a partial step that we'll build up
        animated_step = ReasoningDisplay(
            step_number=step.step_number,
            tool_name=step.tool_name,
            rationale="",
            confidence="",
            expected=step.expected,
            tools_considered=None,
            decision_factors=None,
            phase=step.phase,
        )

        # Phase 1: Show header only
        self.reasoning_steps = [animated_step]
        self._refresh()
        time.sleep(header_delay)

        # Phase 2: Show "Tools considered:" and reveal tools one by one
        if step.tools_considered:
            animated_step.tools_considered = []
            self._refresh()
            time.sleep(section_delay)

            for tool in step.tools_considered:
                animated_step.tools_considered.append(tool)
                self._refresh()
                time.sleep(actual_tool_delay)

        # Phase 3: Show decision factors one by one
        if step.decision_factors:
            time.sleep(section_delay)
            animated_step.decision_factors = []
            self._refresh()

            for factor in step.decision_factors:
                animated_step.decision_factors.append(factor)
                self._refresh()
                time.sleep(actual_factor_delay)

        # Phase 4: Show final selection info
        time.sleep(section_delay)
        animated_step.rationale = step.rationale
        self._refresh()
        time.sleep(header_delay)

        animated_step.confidence = step.confidence
        self._refresh()

        # Final pause to let user see complete reasoning
        time.sleep(section_delay)

    def set_slurm_status(
        self,
        job_id: str,
        tool_name: str,
        status: str,
        elapsed_seconds: float = 0.0,
    ):
        """Set SLURM job status for display."""
        self.slurm_job = SLURMJobDisplay(
            job_id=job_id,
            tool_name=tool_name,
            status=status,
            elapsed_seconds=elapsed_seconds,
        )
        self._refresh()

    def clear_slurm_status(self):
        """Clear SLURM job display."""
        self.slurm_job = None
        self._refresh()

    def set_ism_progress(
        self,
        current_round: int,
        total_rounds: int,
        current_specificity: float,
        target_mean: float,
        background_mean: float,
        elapsed_time: float = 0.0,
        last_change_position: Optional[int] = None,
        last_change_base: Optional[str] = None,
        delta_specificity: Optional[float] = None,
    ):
        """Set ISM optimization progress for demo mode display."""
        self.ism_progress = ISMProgressDisplay(
            current_round=current_round,
            total_rounds=total_rounds,
            current_specificity=current_specificity,
            target_mean=target_mean,
            background_mean=background_mean,
            elapsed_time=elapsed_time,
            last_change_position=last_change_position,
            last_change_base=last_change_base,
            delta_specificity=delta_specificity,
        )
        self._refresh()

    def clear_ism_progress(self):
        """Clear ISM progress display."""
        self.ism_progress = None
        self._refresh()

    def set_status(self, message: Optional[str]):
        """Set a status message."""
        self.status_message = message
        self._refresh()

    def _render_header(self) -> Panel:
        """Render the header panel."""
        header_text = Text()
        header_text.append("🧬 AgenticCRE", style="bold cyan")

        if self.session_id:
            header_text.append(f"  Session: {self.session_id}", style="dim")

        content = Group(
            header_text,
            Rule(style="dim"),
            Text(f"Goal: {self.goal or '(no goal set)'}", style="white"),
        )

        return Panel(
            content,
            border_style="cyan",
            padding=(0, 1),
        )

    def _render_tasks(self) -> Panel:
        """Render the task list panel."""
        if not self.tasks:
            return Panel(
                "[dim]No tasks yet...[/dim]",
                title="[bold]Tasks[/bold]",
                border_style="blue",
                padding=(0, 1),
            )

        table = Table.grid(padding=(0, 2))
        table.add_column("icon", width=2)
        table.add_column("description", ratio=1)
        table.add_column("status", justify="right", width=12)

        for task in self.tasks:
            icon = self.ICONS[task.status]
            desc = task.description
            if task.substatus:
                desc = f"{desc}\n    [dim]└─ {task.substatus}[/dim]"
            if task.result and task.status == TaskStatus.COMPLETED:
                desc = f"{desc}\n    [dim green]└─ {task.result}[/dim green]"
            status_label = self.STATUS_LABELS[task.status]

            table.add_row(icon, desc, f"[{status_label}]")

        return Panel(
            table,
            title="[bold]Tasks[/bold]",
            border_style="blue",
            padding=(0, 1),
        )

    def _render_current_operation(self) -> Optional[Panel]:
        """Render the current operation panel."""
        if not self.current_operation:
            return None

        lines = [Text(f"⣾ {self.current_operation}", style="bold yellow")]

        for key, value in self.current_operation_details.items():
            lines.append(Text(f"  {key}: {value}", style="dim"))

        return Panel(
            Group(*lines),
            title="[bold]Current Operation[/bold]",
            border_style="yellow",
            padding=(0, 1),
        )

    def _render_reasoning(self) -> Optional[Panel]:
        """Render the reasoning panel with detailed chain-of-thought."""
        if not self.reasoning_steps or not self.show_reasoning:
            return None

        # Show only the most recent step
        step = self.reasoning_steps[-1]

        lines = []

        # Phase indicator if available
        phase_label = step.phase.upper() if step.phase else "TOOL SELECTION"
        header = Text()
        header.append(f"[Step {step.step_number}] ", style="bold white")
        header.append(phase_label, style="bold cyan")
        lines.append(header)
        lines.append(Text(""))  # spacing

        # Show tools being considered (if available)
        if step.tools_considered:
            tools_header = Text()
            tools_header.append("Tools considered:", style="bold cyan")
            lines.append(tools_header)
            for tool in step.tools_considered:
                tool_line = Text()
                if tool == step.tool_name:
                    tool_line.append("  → ", style="bold green")
                    tool_line.append(tool, style="bold green")
                    tool_line.append(" ✓", style="bold green")
                else:
                    tool_line.append("  ○ ", style="dim")
                    tool_line.append(tool, style="dim")
                lines.append(tool_line)
            lines.append(Text(""))  # spacing

        # Show decision factors (if available)
        if step.decision_factors:
            factors_header = Text()
            factors_header.append("Decision factors:", style="bold yellow")
            lines.append(factors_header)
            for factor in step.decision_factors:
                factor_line = Text()
                factor_line.append("  • ", style="yellow")
                factor_line.append(factor, style="white")
                lines.append(factor_line)
            lines.append(Text(""))  # spacing

        # Selected tool
        selected = Text()
        selected.append("Selected: ", style="white")
        selected.append(step.tool_name, style="bold cyan")
        lines.append(selected)

        # Rationale
        if step.rationale:
            rationale = Text()
            rationale.append("Rationale: ", style="white")
            rationale.append(step.rationale, style="dim")
            lines.append(rationale)

        # Confidence
        conf = Text()
        conf.append("Confidence: ", style="white")
        conf_style = "bold green" if step.confidence == "HIGH" else "bold yellow"
        conf.append(step.confidence, style=conf_style)
        lines.append(conf)

        return Panel(
            Group(*lines),
            title="[bold]Chain of Thought[/bold]",
            border_style="cyan",
            padding=(0, 1),
        )

    def _render_status(self) -> Optional[Text]:
        """Render status message."""
        if not self.status_message:
            return None
        return Text(f"\n{self.status_message}", style="dim")

    def _render_slurm_panel(self) -> Optional[Panel]:
        """Render the SLURM job status panel."""
        if not self.slurm_job:
            return None

        job = self.slurm_job
        status_color = {
            "pending": "dim",
            "submitted": "yellow",
            "running": "cyan",
            "completed": "green",
            "failed": "red",
        }.get(job.status, "dim")

        content = Group(
            Text(f"{job.status_icon} SLURM Job: {job.job_id}", style="bold"),
            Text(f"Tool: {job.tool_name}", style="dim"),
            Text(f"Status: [{status_color}]{job.status}[/{status_color}]"),
            Text(f"Elapsed: {job.elapsed_formatted}", style="dim"),
        )

        return Panel(
            content,
            title="[bold]Compute Job[/bold]",
            border_style=status_color,
            padding=(0, 1),
        )

    def _render_ism_progress(self) -> Optional[Panel]:
        """Render the ISM optimization progress panel for demo mode."""
        if not self.ism_progress:
            return None

        ism = self.ism_progress

        # Build progress bar
        bar_width = 40
        filled = int(bar_width * ism.current_round / max(ism.total_rounds, 1))
        empty = bar_width - filled
        progress_bar = f"[bold cyan]{'█' * filled}[/bold cyan][dim]{'░' * empty}[/dim]"

        lines = [
            Text(""),  # spacing
            Text(f"{progress_bar} {ism.current_round}/{ism.total_rounds}"),
            Text(""),  # spacing
            Text(f"Specificity: [bold cyan]{ism.current_specificity:.4f}[/bold cyan]"),
            Text(f"  Target mean:     [green]{ism.target_mean:.4f}[/green]"),
            Text(f"  Background mean: [red]{ism.background_mean:.4f}[/red]"),
        ]

        # Add last change info if available
        if ism.last_change_position is not None and ism.last_change_base is not None:
            lines.append(Text(""))  # spacing
            delta_str = ""
            if ism.delta_specificity is not None:
                sign = "+" if ism.delta_specificity >= 0 else ""
                color = "green" if ism.delta_specificity >= 0 else "red"
                delta_str = f" ([{color}]Δ specificity: {sign}{ism.delta_specificity:.4f}[/{color}])"
            lines.append(
                Text(f"Round {ism.current_round}: Position {ism.last_change_position} → {ism.last_change_base}{delta_str}")
            )

        content = Group(*lines)

        return Panel(
            content,
            title="[bold]ISM Optimization Progress[/bold]",
            border_style="cyan",
            padding=(0, 1),
        )

    def _render(self) -> Group:
        """Render the complete display."""
        components = [self._render_header()]

        # Reasoning FIRST (shows how agent thinks through the problem)
        reasoning_panel = self._render_reasoning()
        if reasoning_panel:
            components.append(reasoning_panel)

        # Tasks panel (shows execution after reasoning)
        components.append(self._render_tasks())

        # Current operation (if any)
        op_panel = self._render_current_operation()
        if op_panel:
            components.append(op_panel)

        # SLURM job panel (if any)
        slurm_panel = self._render_slurm_panel()
        if slurm_panel:
            components.append(slurm_panel)

        # ISM progress panel for demo mode (if any)
        ism_panel = self._render_ism_progress()
        if ism_panel:
            components.append(ism_panel)

        # Status message
        status = self._render_status()
        if status:
            components.append(status)

        return Group(*components)

    # =========================================================================
    # Interactive Question Methods
    # =========================================================================

    def ask_question(
        self,
        question: str,
        options: List[QuestionOption],
        allow_custom: bool = True,
    ) -> tuple[int, str]:
        """
        Ask an interactive multiple choice question.

        Returns (index, answer_text) tuple.
        """
        # Temporarily stop live display for interactive input
        if self._live:
            self._live.stop()

        try:
            self.console.print()  # Add spacing

            # Build question panel
            question_text = Text(f"\n{question}\n", style="bold")

            options_text = Text()
            for i, opt in enumerate(options, 1):
                marker = "[bold cyan]→[/bold cyan]" if opt.recommended else " "
                rec = " (recommended)" if opt.recommended else ""
                options_text.append(f"  {marker} [{i}] {opt.label}{rec}\n")
                if opt.description:
                    options_text.append(f"      [dim]{opt.description}[/dim]\n")

            if allow_custom:
                options_text.append(f"  [dim]  [{len(options) + 1}] Other (custom input)...[/dim]\n")

            panel = Panel(
                Group(question_text, options_text),
                title="[bold yellow]Question[/bold yellow]",
                border_style="yellow",
                padding=(0, 1),
            )
            self.console.print(panel)

            # Get input
            max_choice = len(options) + 1 if allow_custom else len(options)
            choice = IntPrompt.ask(
                f"Enter choice [1-{max_choice}]",
                console=self.console,
                default=1,
            )

            # Validate
            if choice < 1 or choice > max_choice:
                self.console.print("[red]Invalid choice, using default[/red]")
                choice = 1

            # Handle custom input
            if allow_custom and choice == len(options) + 1:
                custom = Prompt.ask("Enter your answer", console=self.console)
                return (choice - 1, custom)

            return (choice - 1, options[choice - 1].label)

        finally:
            # Resume live display
            if self._live:
                self._live.start()
                self._refresh()

    def ask_confirmation(self, message: str, default: bool = True) -> bool:
        """Ask a yes/no confirmation."""
        if self._live:
            self._live.stop()

        try:
            self.console.print()
            result = Prompt.ask(
                f"[yellow]{message}[/yellow] [dim]({'Y/n' if default else 'y/N'})[/dim]",
                console=self.console,
                default="y" if default else "n",
            )
            return result.lower() in ("y", "yes", "")
        finally:
            if self._live:
                self._live.start()
                self._refresh()

    # =========================================================================
    # Parallel Job Progress
    # =========================================================================

    def start_parallel_job(self, job_id: str, description: str, total: int = 100):
        """Start tracking a parallel job."""
        task_id = self._progress.add_task(description, total=total)
        self._parallel_tasks[job_id] = task_id
        self._refresh()

    def update_parallel_job(self, job_id: str, completed: int, description: Optional[str] = None):
        """Update parallel job progress."""
        if job_id in self._parallel_tasks:
            task_id = self._parallel_tasks[job_id]
            self._progress.update(task_id, completed=completed)
            if description:
                self._progress.update(task_id, description=description)
            self._refresh()

    def complete_parallel_job(self, job_id: str, result: Optional[str] = None):
        """Mark a parallel job as complete."""
        if job_id in self._parallel_tasks:
            task_id = self._parallel_tasks[job_id]
            self._progress.update(task_id, completed=100)
            if result:
                self._progress.update(task_id, description=f"[green]✓[/green] {result}")
            del self._parallel_tasks[job_id]
            self._refresh()

    # =========================================================================
    # Convenience Methods
    # =========================================================================

    def print_result(self, result: Any, title: str = "Result"):
        """Print a result panel."""
        if self._live:
            self._live.stop()

        self.console.print()
        self.console.print(Panel(
            str(result),
            title=f"[bold green]{title}[/bold green]",
            border_style="green",
            padding=(1, 2),
        ))

        if self._live:
            self._live.start()

    def print_error(self, error: str, title: str = "Error"):
        """Print an error panel."""
        if self._live:
            self._live.stop()

        self.console.print()
        self.console.print(Panel(
            str(error),
            title=f"[bold red]{title}[/bold red]",
            border_style="red",
            padding=(1, 2),
        ))

        if self._live:
            self._live.start()

    def print_sequence(self, sequence: str, title: str = "Designed Sequence"):
        """Print a DNA sequence with formatting."""
        if self._live:
            self._live.stop()

        # Format sequence with line breaks every 60 chars
        formatted = "\n".join(
            sequence[i:i+60] for i in range(0, len(sequence), 60)
        )

        self.console.print()
        self.console.print(Panel(
            Syntax(formatted, "text", theme="monokai"),
            title=f"[bold cyan]{title}[/bold cyan] ({len(sequence)} bp)",
            border_style="cyan",
            padding=(1, 2),
        ))

        if self._live:
            self._live.start()


# Convenience function for simple usage
def create_display() -> AgenticCREDisplay:
    """Create a new display instance."""
    return AgenticCREDisplay()
