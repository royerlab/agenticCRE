"""
Demo mode runner for AgenticCRE.

Replays pre-computed ISM optimization results with realistic terminal animation,
chain-of-thought reasoning traces, and post-optimization visualizations.
Designed for generating compelling demonstration videos.
"""

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from .demo_data import (
    PrerunData,
    ToolCallInfo,
    load_prerun_results,
    get_default_demo_data_dir,
    validate_demo_data,
    DemoDataValidationError,
)
from .demo_visualization import (
    plot_optimization_trajectory,
    create_final_report,
)
from .display import AgenticCREDisplay, TaskStatus, ReasoningDisplay


@dataclass
class DemoConfig:
    """Configuration for demo mode."""
    data_dir: Path
    speed_multiplier: float = 1.0
    progress_interval: float = 5.0  # seconds between updates at 1x speed
    show_plots: bool = True
    show_reasoning: bool = True
    output_dir: Optional[Path] = None
    verbose: bool = False

    @property
    def actual_interval(self) -> float:
        """Get actual interval between updates (adjusted for speed)."""
        return self.progress_interval / self.speed_multiplier


class DemoRunner:
    """
    Runner for demo mode that replays pre-computed results.

    Usage:
        config = DemoConfig(data_dir=Path("results/muscle-enhancer-test"))
        runner = DemoRunner(config, display, console)
        runner.run("Design a muscle promoter for zebrafish at 16hpf")
    """

    def __init__(
        self,
        config: DemoConfig,
        display: AgenticCREDisplay,
        console: Console,
    ):
        self.config = config
        self.display = display
        self.console = console
        self.data: Optional[PrerunData] = None

    def load_prerun_data(self) -> bool:
        """
        Load pre-run data from the configured directory.

        Returns True if successful, False otherwise.
        """
        try:
            self.data = load_prerun_results(self.config.data_dir)

            # Validate data
            warnings = validate_demo_data(self.data)
            if warnings and self.config.verbose:
                for warning in warnings:
                    self.console.print(f"[yellow]Warning: {warning}[/yellow]")

            return True

        except DemoDataValidationError as e:
            self.console.print(f"[red]Demo data error: {e}[/red]")
            return False
        except Exception as e:
            self.console.print(f"[red]Failed to load demo data: {e}[/red]")
            if self.config.verbose:
                import traceback
                self.console.print(traceback.format_exc())
            return False

    def run(self, goal: str) -> Dict[str, Any]:
        """
        Execute demo sequence with timed progress animation.

        Parameters
        ----------
        goal : str
            The design goal (may be overridden by loaded data)

        Returns
        -------
        dict
            Result dictionary with sequence, scores, etc.
        """
        # Load data if not already loaded
        if self.data is None:
            if not self.load_prerun_data():
                return {"success": False, "error": "Failed to load demo data"}

        # Use goal from data if available, otherwise use provided goal
        if self.data.goal:
            goal = self.data.goal.strip().split('\n')[0]  # First line of goal

        self.display.set_goal(goal)

        # Add tasks based on tool calls
        self._setup_tasks()

        # Animate through the demo
        result = self._animate_demo()

        # Show final visualizations
        if self.config.show_plots:
            self._show_final_plots()

        return result

    def _setup_tasks(self):
        """Set up task list based on loaded data."""
        self.display.clear_tasks()

        # Standard tasks for a design session
        tasks = [
            ("Identify target cell type indices", "decima_filter_tasks"),
            ("Optimize sequence via ISM", "decima_optimize"),
            ("Validate with motif analysis", "jaspar_scan"),
            ("Generate final report", "report"),
        ]

        self._task_indices = {}
        for description, tool_name in tasks:
            idx = self.display.add_task(description, TaskStatus.PENDING)
            self._task_indices[tool_name] = idx

    def _animate_demo(self) -> Dict[str, Any]:
        """Animate through the demo with timed progress."""
        df = self.data.optimization_history

        # Phase 1: Identify target indices
        self._animate_task("decima_filter_tasks")

        # Phase 2: ISM Optimization
        self._animate_ism_optimization()

        # Phase 3: Motif validation (optional)
        self._animate_task("jaspar_scan")

        # Phase 4: Final report
        self._animate_task("report")

        # Build result
        final_row = df.iloc[-1]
        result = {
            "success": True,
            "designed_sequence": final_row['sequence'],
            "target_celltype": self.data.target_celltype,
            "timepoint": self.data.timepoint,
            "scores": {
                "specificity": float(final_row['specificity']),
                "target_mean": float(final_row['target_mean']),
                "background_mean": float(final_row['background_mean']),
            },
            "total_rounds": len(df),
            "metadata": {
                "demo_mode": True,
                "data_dir": str(self.config.data_dir),
                "speed_multiplier": self.config.speed_multiplier,
            }
        }

        return result

    def _animate_task(self, tool_name: str):
        """Animate a non-ISM task completion."""
        if tool_name not in self._task_indices:
            return

        idx = self._task_indices[tool_name]

        # Mark as in progress
        self.display.update_task(idx, TaskStatus.IN_PROGRESS)

        # Show reasoning if available
        if self.config.show_reasoning:
            reasoning = self._find_reasoning_for_tool(tool_name)
            if reasoning:
                self.display.add_reasoning(ReasoningDisplay(
                    step_number=reasoning.step_number,
                    tool_name=reasoning.chosen_tool,
                    rationale=reasoning.tool_rationale[:100] + "..."
                    if len(reasoning.tool_rationale) > 100 else reasoning.tool_rationale,
                    confidence=reasoning.confidence,
                ))

        # Simulate processing time
        time.sleep(min(1.0 / self.config.speed_multiplier, 2.0))

        # Mark as completed
        result_text = self._get_task_result(tool_name)
        self.display.update_task(idx, TaskStatus.COMPLETED, result=result_text)

    def _find_reasoning_for_tool(self, tool_name: str):
        """Find reasoning info for a specific tool call."""
        for tc in self.data.tool_calls:
            if tc.tool_name == tool_name and tc.reasoning:
                return tc.reasoning
        return None

    def _get_task_result(self, tool_name: str) -> Optional[str]:
        """Get result text for a completed task."""
        if tool_name == "decima_filter_tasks":
            # Find the tool call result
            for tc in self.data.tool_calls:
                if tc.tool_name == tool_name:
                    target_count = tc.tool_output.get('target_count', 1)
                    bg_count = tc.tool_output.get('background_count', 24)
                    return f"{target_count} target, {bg_count} background indices"
            return "Target indices identified"

        elif tool_name == "jaspar_scan":
            return "Motifs validated"

        elif tool_name == "report":
            return "Report generated"

        return None

    def _animate_ism_optimization(self):
        """Animate through ISM optimization rounds."""
        tool_name = "decima_optimize"
        if tool_name not in self._task_indices:
            return

        idx = self._task_indices[tool_name]
        df = self.data.optimization_history

        # Mark as in progress
        self.display.update_task(idx, TaskStatus.IN_PROGRESS)

        # Show reasoning
        if self.config.show_reasoning:
            reasoning = self._find_reasoning_for_tool(tool_name)
            if reasoning:
                self.display.add_reasoning(ReasoningDisplay(
                    step_number=reasoning.step_number,
                    tool_name=reasoning.chosen_tool,
                    rationale=reasoning.tool_rationale[:100] + "..."
                    if len(reasoning.tool_rationale) > 100 else reasoning.tool_rationale,
                    confidence=reasoning.confidence,
                ))

        total_rounds = len(df)

        # Determine which rounds to show (sample evenly)
        # Show rounds: 1, 11, 21, 31, ... (every 10th) plus the last one
        rounds_to_show = list(range(0, total_rounds, max(1, total_rounds // 10)))
        if total_rounds - 1 not in rounds_to_show:
            rounds_to_show.append(total_rounds - 1)

        prev_specificity = None

        for i, round_idx in enumerate(rounds_to_show):
            row = df.iloc[round_idx]
            round_num = int(row['round'])
            specificity = float(row['specificity'])
            target_mean = float(row['target_mean'])
            background_mean = float(row['background_mean'])
            position = int(row['position'])
            base = str(row['base'])
            elapsed = float(row.get('time_elapsed', 0))

            # Calculate delta
            delta_spec = None
            if prev_specificity is not None:
                delta_spec = specificity - prev_specificity
            prev_specificity = specificity

            # Update ISM progress display
            self.display.set_ism_progress(
                current_round=round_num,
                total_rounds=total_rounds,
                current_specificity=specificity,
                target_mean=target_mean,
                background_mean=background_mean,
                elapsed_time=elapsed,
                last_change_position=position,
                last_change_base=base,
                delta_specificity=delta_spec,
            )

            # Update task substatus
            self.display.update_task(
                idx,
                TaskStatus.IN_PROGRESS,
                substatus=f"Round {round_num}/{total_rounds} - Specificity: {specificity:.3f}"
            )

            # Sleep between updates
            time.sleep(self.config.actual_interval)

        # Clear ISM progress display
        self.display.clear_ism_progress()

        # Mark as completed
        final_spec = float(df.iloc[-1]['specificity'])
        self.display.update_task(
            idx,
            TaskStatus.COMPLETED,
            result=f"Final specificity: {final_spec:.4f}"
        )

    def _show_final_plots(self):
        """Display final visualization plots."""
        if not self.config.show_plots:
            return

        # Temporarily stop live display
        if self.display._live:
            self.display._live.stop()

        try:
            # Plot optimization trajectory
            self.console.print("\n[bold]Generating optimization trajectory plot...[/bold]")

            output_path = None
            if self.config.output_dir:
                self.config.output_dir.mkdir(parents=True, exist_ok=True)
                output_path = self.config.output_dir / "optimization_trajectory.png"

            fig = plot_optimization_trajectory(
                self.data.optimization_history,
                output_path=output_path,
                show=True,
                title_suffix=f"{self.data.target_celltype} @ {self.data.timepoint}",
            )

            if output_path:
                self.console.print(f"[green]Plot saved to: {output_path}[/green]")

            # Print final report
            final_row = self.data.optimization_history.iloc[-1]
            report = create_final_report(
                sequence=final_row['sequence'],
                scores={
                    'specificity': float(final_row['specificity']),
                    'target_mean': float(final_row['target_mean']),
                    'background_mean': float(final_row['background_mean']),
                },
                target_celltype=self.data.target_celltype,
                timepoint=self.data.timepoint,
                total_rounds=len(self.data.optimization_history),
            )

            self.console.print("\n")
            self.console.print(Panel(
                report,
                title="[bold green]Final Design Report[/bold green]",
                border_style="green",
                padding=(1, 2),
            ))

        finally:
            # Resume live display
            if self.display._live:
                self.display._live.start()


def run_demo_mode(
    goal: str,
    demo_data_dir: Optional[Path] = None,
    demo_speed: float = 1.0,
    show_plots: bool = True,
    show_reasoning: bool = True,
    output_dir: Optional[Path] = None,
    verbose: bool = False,
    console: Optional[Console] = None,
) -> Dict[str, Any]:
    """
    Run AgenticCRE in demo mode.

    This is the main entry point for demo mode from the CLI.

    Parameters
    ----------
    goal : str
        Design goal in natural language
    demo_data_dir : Path, optional
        Directory with pre-run results. If None, uses default.
    demo_speed : float, default 1.0
        Playback speed multiplier (2.0 = 2x faster)
    show_plots : bool, default True
        Whether to show matplotlib plots
    show_reasoning : bool, default True
        Whether to show chain-of-thought reasoning
    output_dir : Path, optional
        Directory to save outputs
    verbose : bool, default False
        Verbose output
    console : Console, optional
        Rich console instance

    Returns
    -------
    dict
        Result dictionary with success status, sequence, scores, etc.
    """
    if console is None:
        console = Console()

    # Use default data directory if not specified
    if demo_data_dir is None:
        demo_data_dir = get_default_demo_data_dir()

    # Create config
    config = DemoConfig(
        data_dir=demo_data_dir,
        speed_multiplier=demo_speed,
        show_plots=show_plots,
        show_reasoning=show_reasoning,
        output_dir=output_dir,
        verbose=verbose,
    )

    # Create display
    display = AgenticCREDisplay(console=console)

    # Create and run demo
    runner = DemoRunner(config, display, console)

    # Run with live display
    with display.live_context():
        result = runner.run(goal)

    return result
