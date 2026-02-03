#!/usr/bin/env python3
"""
Demo of the AgenticCRE Rich CLI interface.

This demonstrates the terminal UI components without running the actual SDK,
useful for testing the display and UI flow.

Usage:
    python examples/cli_demo.py
"""

import sys
import time
from pathlib import Path

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

from rich.console import Console

from agenticcre.cli.display import (
    AgenticCREDisplay,
    TaskStatus,
    ReasoningDisplay,
    QuestionOption,
)


def demo_display():
    """Demonstrate the display components."""
    console = Console()
    display = AgenticCREDisplay(console=console)

    # Set up session
    display.session_id = "demo1"
    display.set_goal("Design an eye-specific enhancer at 24hpf")

    # Add tasks
    display.add_task("Analyze target cell type (optic cup)")
    display.add_task("Identify background tissues to avoid")
    display.add_task("Generate candidate sequences")
    display.add_task("Validate motif content")
    display.add_task("Check sequence naturalness")

    console.print("\n[bold cyan]Starting demo of AgenticCRE Rich CLI[/bold cyan]\n")
    console.print("[dim]Watch the tasks progress through different states...[/dim]\n")

    with display.live_context():
        # Simulate workflow
        time.sleep(1)

        # Task 1: Complete
        display.update_task(0, TaskStatus.IN_PROGRESS)
        display.set_current_operation(
            "Analyzing cell types...",
            {"Timepoint": "24hpf", "Query": "optic cup"}
        )
        time.sleep(1.5)

        display.update_task(0, TaskStatus.COMPLETED, result="Found optic_cup_24hpf")
        display.set_current_operation(None)
        time.sleep(0.5)

        # Task 2: Complete
        display.update_task(1, TaskStatus.IN_PROGRESS)
        display.set_current_operation("Identifying background tissues...")
        time.sleep(1)

        display.add_reasoning(ReasoningDisplay(
            step_number=1,
            tool_name="decima_filter_tasks",
            rationale="Need to identify tissues to suppress for specificity",
            confidence="HIGH",
        ))
        time.sleep(1)

        display.update_task(1, TaskStatus.COMPLETED, result="Selected 45 background tissues")
        display.set_current_operation(None)
        time.sleep(0.5)

        # Task 3: In progress with substatus
        display.update_task(2, TaskStatus.IN_PROGRESS)
        display.set_current_operation(
            "Running multi_init_optimize...",
            {"Target": "optic_cup_24hpf", "Initializations": "10"}
        )

        for i in range(1, 11):
            display.update_task(
                2,
                TaskStatus.IN_PROGRESS,
                substatus=f"Initialization {i}/10 (best: {0.75 + i*0.01:.3f})"
            )
            time.sleep(0.5)

        display.add_reasoning(ReasoningDisplay(
            step_number=2,
            tool_name="multi_init_optimize",
            rationale="Multiple initializations improve chance of global optimum",
            confidence="HIGH",
        ))

        display.update_task(2, TaskStatus.COMPLETED, result="Score: 0.852 (init #7)")
        display.set_current_operation(None)
        time.sleep(0.5)

        # Task 4
        display.update_task(3, TaskStatus.IN_PROGRESS)
        display.set_current_operation("Scanning for motifs...")
        time.sleep(1)
        display.update_task(3, TaskStatus.COMPLETED, result="Found 12 motifs")
        display.set_current_operation(None)
        time.sleep(0.5)

        # Task 5
        display.update_task(4, TaskStatus.IN_PROGRESS)
        display.set_current_operation("Computing naturalness score...")
        time.sleep(1)
        display.update_task(4, TaskStatus.COMPLETED, result="Naturalness: 0.89")
        display.set_current_operation(None)

        display.set_status("Design complete!")
        time.sleep(2)

    # Show result
    console.print("\n")
    display.print_sequence(
        "ATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCG"
        "ATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCG"
        "ATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCG"
    )


def demo_questions():
    """Demonstrate the question interface."""
    console = Console()
    display = AgenticCREDisplay(console=console)

    console.print("\n[bold cyan]Demo: Interactive Questions[/bold cyan]\n")

    # Question 1
    options = [
        QuestionOption("All non-eye tissues", "Suppress all non-eye tissues", recommended=True),
        QuestionOption("Only neural tissues", "Brain, spinal cord, etc."),
        QuestionOption("Only mesodermal tissues", "Muscle, heart, etc."),
    ]

    idx, answer = display.ask_question(
        "Which background tissues should we suppress?",
        options,
        allow_custom=True
    )

    console.print(f"\n[green]You selected:[/green] {answer}")

    # Question 2
    options2 = [
        QuestionOption("10", "Fast, less diverse"),
        QuestionOption("50", "Balanced (recommended)", recommended=True),
        QuestionOption("100", "Slow, more diverse"),
    ]

    idx2, answer2 = display.ask_question(
        "How many optimization initializations?",
        options2,
        allow_custom=False
    )

    console.print(f"\n[green]You selected:[/green] {answer2}")


def demo_error():
    """Demonstrate error handling."""
    console = Console()
    display = AgenticCREDisplay(console=console)

    console.print("\n[bold cyan]Demo: Error Display[/bold cyan]\n")

    display.print_error(
        "Failed to load model checkpoint.\n"
        "Path: /nonexistent/path/model.pt\n"
        "Ensure the checkpoint exists and is readable.",
        title="Model Loading Error"
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Demo AgenticCRE CLI")
    parser.add_argument(
        "--demo",
        choices=["display", "questions", "error", "all"],
        default="all",
        help="Which demo to run"
    )
    args = parser.parse_args()

    if args.demo == "display":
        demo_display()
    elif args.demo == "questions":
        demo_questions()
    elif args.demo == "error":
        demo_error()
    else:
        demo_display()
        demo_questions()
        demo_error()

    print("\n[Demo complete]")
