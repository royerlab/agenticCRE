"""Render one interactive CLI question at a time."""

from typing import Any

from rich.console import Console
from rich.prompt import Prompt
from rich.text import Text


def print_question(console: Console, item: dict[str, Any], index: int, total: int) -> list[str]:
    """Print a wrapping question and return the labels in displayed order."""
    # Literal Text keeps brackets and long labels intact, even on narrow screens.
    text = Text()
    if total > 1:
        text.append(f"{index}/{total}  ", style="agcre.accent")
    header = str(item.get("header") or "").strip()
    if header:
        text.append(f"{header} — ", style="bold")
    text.append(str(item.get("question") or "The agent has a question:"))

    labels = []
    for number, option in enumerate(item.get("options") or [], 1):
        if isinstance(option, dict):
            label = str(option.get("label") or number)
            description = str(option.get("description") or "")
        else:
            label, description = str(option), ""
        labels.append(label)
        text.append(f"\n  {number}. ", style="agcre.accent")
        text.append(label)
        if description:
            text.append(f" — {description}", style="dim")

    console.print()
    console.print(text)
    return labels


def read_answer(console: Console, labels: list[str], *, multi: bool = False,
                label_only: bool = False) -> str:
    """Map displayed numbers and case-insensitive labels back to their original values."""
    if label_only:
        prompt = "Number or label"
    elif labels and multi:
        prompt = "Numbers or text, comma-separated"
    else:
        prompt = "Number or text" if labels else "Your answer"
    raw = Prompt.ask(f"[agcre.accent]{prompt}[/agcre.accent]", console=console).strip()
    parts = raw.split(",") if multi else [raw]
    choices = [part.strip() for part in parts if part.strip()]
    if not choices:
        raise EOFError("Question cancelled without an answer")

    def resolve(choice: str) -> str:
        if choice.isdecimal() and 1 <= int(choice) <= len(labels):
            return labels[int(choice) - 1]
        return next((label for label in labels if label.casefold() == choice.casefold()), choice)

    return ", ".join(resolve(choice) for choice in choices)


def choose_option(console: Console, question: str, choices: list[str], index: int, total: int) -> str:
    """Use the same numbered prompt for an offline menu with fixed choices."""
    labels = print_question(console, {"question": question, "options": choices}, index, total)
    while True:
        answer = read_answer(console, labels, label_only=True)
        if answer in labels:
            return answer
        console.print(f"Choose a number from 1 to {len(labels)} or press Enter to cancel.")
