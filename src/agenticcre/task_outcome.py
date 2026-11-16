"""Shared, conservative task-intent detection for result finalizers."""
from __future__ import annotations

import re


def goal_requests_design(goal: str) -> bool:
    """Recognize an explicit request to make DNA, not a report about design.

    Ambiguous goals can set ``DesignResult.metadata['requested_task']``.
    """
    match = re.match(
        r"^\s*(?:(?:please|can you|could you|i want you to|i need you to)\s+)*"
        r"(?:design|create|build|optimize|generate)\b(?P<object>.*)",
        goal or "", re.IGNORECASE | re.DOTALL,
    )
    if not match:
        return False
    object_text = match.group("object")
    if re.match(r"^\s*(?:an?\s+|the\s+)?(?:report|summary|analysis|chart|figure|table|comparison)\b",
                object_text, re.IGNORECASE):
        return False
    return bool(re.search(
        r"\b(?:enhancer|promoter|regulatory element|dna|sequence|cre|construct)\b",
        object_text, re.IGNORECASE,
    ))
