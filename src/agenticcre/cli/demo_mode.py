"""
Demo mode runner for AgenticCRE.

Replay recorded trajectories offline. Sessions with tool logs also support
the original illustrated walkthrough.
"""

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from .demo_data import (
    PrerunData,
    load_prerun_results,
    get_default_demo_data_dir,
    validate_demo_data,
    DemoDataValidationError,
)
from .display import AgenticCREDisplay, TaskStatus, ReasoningDisplay
from . import dashboard
from .demo_dashboard import TASK_SPECS, play_demo_dashboard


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
    # Animation timing (at 1x speed)
    tool_reveal_delay: float = 0.4  # Delay between each tool in list
    factor_reveal_delay: float = 0.3  # Delay between decision factors
    layout: str = "auto"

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

            if self.data.optimization_history.empty:
                raise DemoDataValidationError(f"No recorded rounds in {self.config.data_dir}")

            # The shipped CSVs have no session logs or prompts by design.
            if self.config.verbose and self.data.session_metadata:
                for warning in validate_demo_data(self.data):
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
            Retained for compatibility. Only recorded goals appear in playback.

        Returns
        -------
        dict
            Result dictionary with sequence, scores, etc.
        """
        # Load data if not already loaded
        if self.data is None:
            if not self.load_prerun_data():
                return {"success": False, "error": "Failed to load demo data"}

        recorded_goal = self.data.goal.strip().split('\n')[0]
        label = f"{self.data.target_celltype} @ {self.data.timepoint}"
        self.display.set_goal(recorded_goal or f"Replay {label}")

        if self.data.tool_calls:
            if self.uses_dashboard():
                self._play_dashboard()
            else:
                self._animate_planning_phase()
                self._setup_tasks()
                self._animate_demo()
        else:
            # A CSV alone cannot substantiate planning, tool calls or validation.
            self._replay_trajectory(label, recorded_goal)
        result = self._build_result()

        # Show final visualizations
        if self.config.show_plots:
            self._show_final_plots()

        return result

    def resolve_layout(self) -> str:
        """Resolve the layout branch this demo renders in.

        Mirrors ``StreamingUI._resolve_layout_mode``. An explicit choice is
        independent of the terminal width. Auto expands to the dashboard only
        on a wide interactive terminal.
        """
        mode = (self.config.layout or "auto").lower()
        if mode in ("dashboard", "adaptive", "calm"):
            return mode
        if (self.console.is_interactive
                and self.console.size.width >= dashboard.NARROW_THRESHOLD):
            return "dashboard"
        return "adaptive"

    def uses_dashboard(self) -> bool:
        """Report whether a session with recorded tool calls takes the dashboard.

        The caller needs this before the run starts, because the dashboard
        opens its own ``Live`` and must not nest inside the display's one.
        """
        return self.resolve_layout() in ("dashboard", "calm")

    def _ism_rounds(self):
        """Convert the recorded history into rounds the dashboard can read."""
        from .ism_viewer import ISMViewer
        from .replay import rows_to_ism_rounds

        history = self.data.optimization_history
        rows = [ISMViewer._normalize_row(row) for row in history.to_dict("records")]
        return rows_to_ism_rounds(rows)

    def _play_dashboard(self) -> None:
        """Replay a session with recorded tool calls as dashboard frames."""
        play_demo_dashboard(
            self.console,
            self.data,
            self._ism_rounds(),
            seconds=10 * self.config.actual_interval,
            calm=self.resolve_layout() == "calm",
        )

    def _replay_trajectory(self, label: str, recorded_goal: str) -> None:
        """Show only the rounds present in the recording."""
        history = self.data.optimization_history
        total = len(history)
        self.console.print(Text(f"Replaying {total} recorded rounds for {label}"))
        if recorded_goal:
            self.console.print(Text(f"Recorded goal: {recorded_goal}"))
        from .ism_viewer import ISMViewer
        from .playback import play_recording
        from .replay import rows_to_ism_rounds

        rows = [ISMViewer._normalize_row(row) for row in history.to_dict("records")]
        rounds = rows_to_ism_rounds(rows)
        if len(rounds) != total:
            raise DemoDataValidationError("Could not read every recorded round.")
        play_recording(
            self.console, rounds, label,
            seconds=10 * self.config.actual_interval, layout=self.config.layout,
        )

    def _animate_planning_phase(self):
        """
        Animate the agent's planning phase - showing how it reasons through
        available tools and designs its workflow BEFORE execution.

        Shows detailed chain-of-thought with:
        - Tools being considered
        - Decision factors for selection
        - Clear rationale for each step
        """
        if not self.config.show_reasoning:
            return

        # All available tools in the AgenticCRE toolkit
        all_tools = [
            "decima_predict",
            "decima_filter_tasks",
            "decima_optimize",
            "jaspar_scan",
            "sequence_analysis",
            "genome_lookup",
        ]

        # Planning steps that show agent's detailed thought process
        planning_steps = [
            {
                "step": 1,
                "phase": "goal analysis",
                "tool": "PARSING GOAL",
                "tools_considered": None,
                "decision_factors": [
                    f"Target tissue: {self.data.target_celltype}",
                    f"Developmental stage: {self.data.timepoint}",
                    "Organism: zebrafish (Danio rerio)",
                    "Task type: tissue-specific enhancer design",
                ],
                "rationale": "Extracted design parameters from natural language goal.",
                "confidence": "HIGH",
            },
            {
                "step": 2,
                "phase": "tool selection",
                "tool": "decima_filter_tasks",
                "tools_considered": all_tools,
                "decision_factors": [
                    "Need to identify target cell type indices",
                    "Must separate myotome from other tissues",
                    "Required for specificity optimization",
                ],
                "rationale": "First step: identify which Decima output channels correspond to myotome vs background tissues.",
                "confidence": "HIGH",
            },
            {
                "step": 3,
                "phase": "tool selection",
                "tool": "decima_optimize",
                "tools_considered": ["decima_predict", "decima_optimize", "sequence_analysis"],
                "decision_factors": [
                    "Need iterative sequence optimization",
                    "ISM (in-silico mutagenesis) for single-base changes",
                    "Maximize target/background expression ratio",
                    "decima_predict only predicts, doesn't optimize",
                ],
                "rationale": "ISM optimization will iteratively mutate sequence to maximize muscle specificity.",
                "confidence": "HIGH",
            },
            {
                "step": 4,
                "phase": "tool selection",
                "tool": "jaspar_scan",
                "tools_considered": ["jaspar_scan", "sequence_analysis", "genome_lookup"],
                "decision_factors": [
                    "Validate muscle-specific TF binding sites",
                    "Check for MyoD, Myogenin, MEF2 motifs",
                    "Ensure biological plausibility",
                ],
                "rationale": "Final validation: confirm optimized sequence contains expected muscle TF motifs.",
                "confidence": "HIGH",
            },
        ]

        for step_info in planning_steps:
            step = ReasoningDisplay(
                step_number=step_info["step"],
                tool_name=step_info["tool"],
                rationale=step_info["rationale"],
                confidence=step_info["confidence"],
                phase=step_info.get("phase"),
                tools_considered=step_info.get("tools_considered"),
                decision_factors=step_info.get("decision_factors"),
            )
            # Animate with typewriter effect
            self.display.animate_reasoning(
                step,
                tool_delay=self.config.tool_reveal_delay,
                factor_delay=self.config.factor_reveal_delay,
                speed_multiplier=self.config.speed_multiplier,
            )

    def _setup_tasks(self):
        """Set up task list based on loaded data."""
        self.display.clear_tasks()

        # Standard tasks for a design session. The dashboard path reads the
        # same list, so both paths name the tasks identically.
        self._task_indices = {}
        for description, tool_name in TASK_SPECS:
            idx = self.display.add_task(description, TaskStatus.PENDING)
            self._task_indices[tool_name] = idx

    def _animate_demo(self) -> None:
        """Animate the illustrated session walkthrough."""

        # Phase 1: Identify target indices
        self._animate_task("decima_filter_tasks")

        # Phase 2: ISM Optimization
        self._animate_ism_optimization()

        # Phase 3: Motif validation (optional)
        self._animate_task("jaspar_scan")

        # Phase 4: Final report
        self._animate_task("report")

    def _build_result(self) -> Dict[str, Any]:
        df = self.data.optimization_history
        final_row = df.iloc[-1]
        return {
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

    def _animate_task(self, tool_name: str):
        """Animate a non-ISM task completion with detailed chain-of-thought."""
        if tool_name not in self._task_indices:
            return

        idx = self._task_indices[tool_name]

        # Mark as in progress
        self.display.update_task(idx, TaskStatus.IN_PROGRESS)

        # Show detailed reasoning with tool selection (animated)
        if self.config.show_reasoning:
            reasoning_info = self._get_detailed_reasoning(tool_name)
            step = ReasoningDisplay(
                step_number=reasoning_info["step"],
                tool_name=reasoning_info["tool"],
                rationale=reasoning_info["rationale"],
                confidence=reasoning_info["confidence"],
                phase=reasoning_info.get("phase", "execution"),
                tools_considered=reasoning_info.get("tools_considered"),
                decision_factors=reasoning_info.get("decision_factors"),
            )
            self.display.animate_reasoning(
                step,
                tool_delay=self.config.tool_reveal_delay,
                factor_delay=self.config.factor_reveal_delay,
                speed_multiplier=self.config.speed_multiplier,
            )

        # Simulate processing time (shorter since animation took time)
        time.sleep(min(0.5 / self.config.speed_multiplier, 1.0))

        # Mark as completed
        result_text = self._get_task_result(tool_name)
        self.display.update_task(idx, TaskStatus.COMPLETED, result=result_text)

    def _get_detailed_reasoning(self, tool_name: str) -> dict:
        """Get detailed chain-of-thought reasoning for a tool."""
        # All available tools for showing what's being considered
        all_tools = [
            "decima_predict",
            "decima_filter_tasks",
            "decima_optimize",
            "jaspar_scan",
            "sequence_analysis",
            "genome_lookup",
        ]

        # Detailed reasoning for each tool
        reasoning_map = {
            "decima_filter_tasks": {
                "step": 1,
                "phase": "execution",
                "tool": "decima_filter_tasks",
                "tools_considered": all_tools,
                "decision_factors": [
                    "Need target cell type indices for specificity",
                    "Must identify myotome task index",
                    "Separate target from 24 background tissues",
                ],
                "rationale": "Querying Decima model metadata to find myotome cell type index and background tissue indices.",
                "confidence": "HIGH",
            },
            "decima_optimize": {
                "step": 2,
                "phase": "execution",
                "tool": "decima_optimize",
                "tools_considered": ["decima_predict", "decima_optimize", "sequence_analysis"],
                "decision_factors": [
                    "ISM iteratively tests single-base mutations",
                    "Maximizes target/background ratio",
                    "50 rounds of optimization",
                ],
                "rationale": "Running ISM optimization to maximize muscle-specific expression while minimizing off-target activity.",
                "confidence": "HIGH",
            },
            "jaspar_scan": {
                "step": 3,
                "phase": "validation",
                "tool": "jaspar_scan",
                "tools_considered": ["jaspar_scan", "sequence_analysis", "genome_lookup"],
                "decision_factors": [
                    "Validate muscle TF binding sites",
                    "Check for MyoD, Myogenin, MEF2 motifs",
                    "Ensure biological plausibility",
                ],
                "rationale": "Scanning optimized sequence for muscle-specific transcription factor binding motifs.",
                "confidence": "HIGH",
            },
            "report": {
                "step": 4,
                "phase": "summary",
                "tool": "generate_report",
                "tools_considered": None,
                "decision_factors": [
                    "Compile optimization metrics",
                    "Summarize final sequence properties",
                    "Document design rationale",
                ],
                "rationale": "Generating final report with sequence, metrics, and validation results.",
                "confidence": "HIGH",
            },
        }

        return reasoning_map.get(tool_name, {
            "step": 0,
            "tool": tool_name,
            "rationale": f"Executing {tool_name}",
            "confidence": "MEDIUM",
        })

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
        """Animate through ISM optimization rounds with detailed chain-of-thought."""
        tool_name = "decima_optimize"
        if tool_name not in self._task_indices:
            return

        idx = self._task_indices[tool_name]
        df = self.data.optimization_history

        # Mark as in progress
        self.display.update_task(idx, TaskStatus.IN_PROGRESS)

        # Show detailed reasoning with tool selection (animated)
        if self.config.show_reasoning:
            reasoning_info = self._get_detailed_reasoning(tool_name)
            step = ReasoningDisplay(
                step_number=reasoning_info["step"],
                tool_name=reasoning_info["tool"],
                rationale=reasoning_info["rationale"],
                confidence=reasoning_info["confidence"],
                phase=reasoning_info.get("phase", "execution"),
                tools_considered=reasoning_info.get("tools_considered"),
                decision_factors=reasoning_info.get("decision_factors"),
            )
            self.display.animate_reasoning(
                step,
                tool_delay=self.config.tool_reveal_delay,
                factor_delay=self.config.factor_reveal_delay,
                speed_multiplier=self.config.speed_multiplier,
            )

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

        from .demo_visualization import create_final_report, plot_optimization_trajectory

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

            plot_optimization_trajectory(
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
    layout: str = "auto",
) -> Dict[str, Any]:
    """
    Run AgenticCRE in demo mode.

    This is the main entry point for demo mode from the CLI.

    Parameters
    ----------
    goal : str
        Retained for compatibility. Only recorded goals appear in playback.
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
        layout=layout,
        show_plots=show_plots,
        show_reasoning=show_reasoning,
        output_dir=output_dir,
        verbose=verbose,
    )

    # Create display
    display = AgenticCREDisplay(console=console)

    # Create and run demo
    runner = DemoRunner(config, display, console)

    if not runner.load_prerun_data():
        return {"success": False, "error": "Failed to load demo data"}
    # The dashboard path and the trajectory path each open their own Live.
    # Only the illustrated walkthrough runs inside the display's Live.
    if not runner.data.tool_calls or runner.uses_dashboard():
        return runner.run(goal)
    with display.live_context():
        return runner.run(goal)
