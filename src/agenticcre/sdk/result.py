"""
Result Types for Claude Agent SDK Integration.

This module defines the result types returned by the AgenticCREClient.
These mirror the existing DesignResult from meta_agent.py but are
designed for the SDK architecture.

Usage:
    from agenticcre.sdk.result import DesignResult, ValidationResult

    result = client.design("Design muscle enhancer at 16hpf")
    print(result.designed_sequence)
    print(result.scores)
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from datetime import datetime


@dataclass
class DesignResult:
    """
    Result from a regulatory element design workflow.

    This is the primary result type returned by AgenticCREClient.design().

    Attributes:
        designed_sequence: The final optimized DNA sequence
        target_celltype: Target cell type for the design
        timepoint: Developmental timepoint
        scores: Dict of scores (specificity, target_mean, background_mean, etc.)
        reasoning_trace: List of reasoning steps from the agent
        tool_calls: List of tool calls made during the workflow
        status: Task status ("completed", "designed", "failed", "error")
        success: Whether the task completed successfully (deprecated, use status)
        error_message: Error message if failed
        metadata: Additional metadata (timestamps, model, etc.)

    Status values:
        - "designed": A sequence was designed/optimized (decima_optimize was called)
        - "completed": Analysis task completed successfully (no design expected)
        - "failed": Task failed (errors occurred)
        - "error": Critical error prevented completion
    """
    # Core results
    designed_sequence: Optional[str] = None
    target_celltype: Optional[str] = None
    timepoint: Optional[str] = None

    # Scores and metrics
    scores: Dict[str, float] = field(default_factory=dict)

    # Transparency
    reasoning_trace: List[str] = field(default_factory=list)
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)

    # Status
    status: str = "pending"  # "designed", "completed", "failed", "error"
    success: bool = False  # Deprecated: use status instead
    error_message: Optional[str] = None

    # Metadata
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """Set default metadata."""
        if "timestamp" not in self.metadata:
            self.metadata["timestamp"] = datetime.now().isoformat()

    @property
    def specificity_score(self) -> Optional[float]:
        """Get the specificity score (target - background)."""
        return self.scores.get("specificity") or self.scores.get("best_score")

    @property
    def improvement(self) -> Optional[float]:
        """Get the improvement over baseline."""
        return self.scores.get("improvement")

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "designed_sequence": self.designed_sequence,
            "target_celltype": self.target_celltype,
            "timepoint": self.timepoint,
            "scores": self.scores,
            "reasoning_trace": self.reasoning_trace,
            "tool_calls": self.tool_calls,
            "success": self.success,
            "error_message": self.error_message,
            "metadata": self.metadata,
        }

    def to_fasta(self, header: Optional[str] = None) -> str:
        """
        Format the designed sequence as FASTA.

        Args:
            header: Optional custom header (auto-generated if not provided)

        Returns:
            FASTA-formatted string
        """
        if not self.designed_sequence:
            return ""

        if header is None:
            header = f">{self.target_celltype}_{self.timepoint}_designed"
            if self.specificity_score:
                header += f"_score{self.specificity_score:.3f}"

        return f"{header}\n{self.designed_sequence}"

    def summary(self) -> str:
        """Generate a human-readable summary."""
        # Determine display status
        status_display = {
            "designed": "DESIGNED (sequence optimized)",
            "completed": "COMPLETED (analysis task)",
            "failed": "FAILED",
            "error": "ERROR",
            "pending": "PENDING",
        }.get(self.status, self.status.upper())

        lines = [
            "=" * 60,
            "AGENTICCRE RESULT SUMMARY",
            "=" * 60,
            f"Status: {status_display}",
        ]

        if self.error_message:
            lines.append(f"Error: {self.error_message}")

        if self.designed_sequence:
            lines.append(f"Target: {self.target_celltype} at {self.timepoint}")
            lines.append(f"Sequence length: {len(self.designed_sequence)} bp")
            lines.append(f"Sequence: {self.designed_sequence[:50]}...")

        if self.scores:
            lines.append("\nScores:")
            for key, value in self.scores.items():
                lines.append(f"  {key}: {value:.4f}")

        lines.append(f"\nReasoning steps: {len(self.reasoning_trace)}")
        lines.append(f"Tool calls: {len(self.tool_calls)}")
        lines.append("=" * 60)

        return "\n".join(lines)


@dataclass
class ToolCallRecord:
    """Record of a single tool call."""
    tool_name: str
    tool_input: Dict[str, Any]
    tool_output: Optional[Dict[str, Any]] = None
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    duration_ms: Optional[float] = None
    success: bool = True
    error: Optional[str] = None


@dataclass
class ConversationTurn:
    """A single turn in the agent conversation."""
    role: str  # "user", "assistant", "tool"
    content: Any
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class AgentSession:
    """
    Complete session record for debugging and analysis.

    This captures the full conversation and tool usage for a design session.
    """
    session_id: str
    goal: str
    organism: str
    model: str
    turns: List[ConversationTurn] = field(default_factory=list)
    tool_calls: List[ToolCallRecord] = field(default_factory=list)
    result: Optional[DesignResult] = None
    start_time: str = field(default_factory=lambda: datetime.now().isoformat())
    end_time: Optional[str] = None
    total_tokens: int = 0
    total_cost: float = 0.0

    def add_turn(self, role: str, content: Any):
        """Add a conversation turn."""
        self.turns.append(ConversationTurn(role=role, content=content))

    def add_tool_call(self, record: ToolCallRecord):
        """Add a tool call record."""
        self.tool_calls.append(record)

    def complete(self, result: DesignResult):
        """Mark session as complete."""
        self.result = result
        self.end_time = datetime.now().isoformat()
