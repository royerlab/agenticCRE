"""
AgenticCRE Command Line Interface.

Provides a Claude Code-like terminal experience for CRE design.

Usage:
    from agenticcre.cli import run_interactive_design

    result = run_interactive_design(
        goal="Design an eye enhancer at 24hpf",
        organism="zebrafish"
    )
"""

from .display import (
    AgenticCREDisplay,
    TaskStatus,
    TaskItem,
    ReasoningDisplay,
    QuestionOption,
    create_display,
)

from .orchestrator import (
    CLIOrchestrator,
    TaskParser,
    create_orchestrator,
)

from .main import cli, app


def run_interactive_design(
    goal: str,
    organism: str = "zebrafish",
    model: str = "claude-opus-4-6",
    max_turns: int = 20,
    verbose: bool = False,
):
    """
    Run an interactive design session with the rich CLI.

    This is a convenience function for programmatic use of the CLI.

    Args:
        goal: Natural language design goal
        organism: Target organism
        model: Claude model to use
        max_turns: Maximum conversation turns
        verbose: Show verbose output

    Returns:
        DesignResult from the design session

    Example:
        result = run_interactive_design(
            goal="Design an eye-specific enhancer at 24hpf",
            organism="zebrafish"
        )
        print(result.designed_sequence)
    """
    from rich.console import Console

    console = Console()
    display = AgenticCREDisplay(console=console)

    orchestrator = CLIOrchestrator(
        display=display,
        organism=organism,
        model=model,
        verbose=verbose,
    )

    with display.live_context():
        result = orchestrator.run(goal, max_turns=max_turns)

    return result


__all__ = [
    # Display
    "AgenticCREDisplay",
    "TaskStatus",
    "TaskItem",
    "ReasoningDisplay",
    "QuestionOption",
    "create_display",
    # Orchestrator
    "CLIOrchestrator",
    "TaskParser",
    "create_orchestrator",
    # Main
    "cli",
    "app",
    # Convenience
    "run_interactive_design",
    # New: ISM viewer and streaming UI
    "ISMViewer",
    "StreamingUI",
]
