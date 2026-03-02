"""
Result Types for Claude Agent SDK Integration.

This module defines the result types returned by the AgenticCREClient.
These mirror the existing DesignResult from meta_agent.py but are
designed for the SDK architecture.

Additionally provides structured reasoning capture for transparency and
reproducibility, including:
- ReasoningStep: Captures individual decision points
- ReasoningTrace: Full session reasoning trace with summary generation

Usage:
    from agenticcre.sdk.result import DesignResult, ReasoningStep, ReasoningTrace

    result = client.design("Design muscle enhancer at 16hpf")
    print(result.designed_sequence)
    print(result.scores)
    print(result.reasoning.summary())
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from datetime import datetime
from enum import Enum
import json
from pathlib import Path


# =============================================================================
# REASONING ENUMS AND DATA STRUCTURES
# =============================================================================

class TaskCategory(str, Enum):
    """Categories of tasks the agent can perform."""
    DESIGN = "DESIGN"
    ANALYSIS = "ANALYSIS"
    VALIDATION = "VALIDATION"
    DISCOVERY = "DISCOVERY"
    EXPLORATION = "EXPLORATION"  # Cell type lookup, filtering, etc.


class Confidence(str, Enum):
    """Confidence levels for tool selection."""
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class ErrorCategory(str, Enum):
    """Categories of errors for structured recovery."""
    PARAMETER = "PARAMETER"  # Bad input parameters
    DATA = "DATA"  # Missing or invalid data
    RESOURCE = "RESOURCE"  # GPU/memory/timeout
    UNKNOWN = "UNKNOWN"  # Catch-all


@dataclass
class AlternativeConsidered:
    """
    Record of an alternative tool that was considered but not chosen.

    Attributes:
        tool_name: Name of the alternative tool
        reason_not_chosen: Why this tool wasn't selected
    """
    tool_name: str
    reason_not_chosen: str

    def to_dict(self) -> Dict[str, str]:
        """Convert to dictionary."""
        return {
            "tool_name": self.tool_name,
            "reason_not_chosen": self.reason_not_chosen,
        }


@dataclass
class DeviationRecord:
    """
    Record when the agent deviates from the standard workflow.

    Attributes:
        standard_step: What the standard workflow would do
        actual_action: What the agent is doing instead
        justification: Why this deviation is appropriate
        risk_assessment: What could go wrong
        requires_confirmation: Whether user confirmation was required
    """
    standard_step: str
    actual_action: str
    justification: str
    risk_assessment: str
    requires_confirmation: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "standard_step": self.standard_step,
            "actual_action": self.actual_action,
            "justification": self.justification,
            "risk_assessment": self.risk_assessment,
            "requires_confirmation": self.requires_confirmation,
        }


@dataclass
class ReasoningStep:
    """
    Structured capture of reasoning before a tool call.

    This captures the "why" behind each tool selection, enabling
    transparency, debugging, and reproducibility for papers.

    Attributes:
        step_number: Sequential step number in the workflow
        task_category: Type of task (DESIGN, ANALYSIS, VALIDATION, DISCOVERY)
        specific_goal: One-sentence description of what this step achieves
        chosen_tool: Name of the tool being called
        tool_rationale: Why this tool was selected
        alternatives_considered: List of other tools considered
        confidence: Confidence level in the choice (HIGH, MEDIUM, LOW)
        success_criteria: What success looks like for this step
        fallback_plan: What to do if this step fails
        is_deviation: Whether this deviates from standard workflow
        deviation: Deviation record if is_deviation is True
        outcome: Result of the step (success, failure, partial, pending)
        outcome_details: Additional details about the outcome
        timestamp: When this step was executed
    """
    step_number: int
    task_category: TaskCategory
    specific_goal: str
    chosen_tool: str
    tool_rationale: str
    alternatives_considered: List[AlternativeConsidered] = field(default_factory=list)
    confidence: Confidence = Confidence.MEDIUM
    success_criteria: str = ""
    fallback_plan: str = ""
    is_deviation: bool = False
    deviation: Optional[DeviationRecord] = None
    outcome: str = "pending"  # success, failure, partial, pending
    outcome_details: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    risk_tier: str = "MEDIUM"  # HIGH, MEDIUM, LOW

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "step_number": self.step_number,
            "task_category": self.task_category.value if isinstance(self.task_category, TaskCategory) else self.task_category,
            "specific_goal": self.specific_goal,
            "chosen_tool": self.chosen_tool,
            "tool_rationale": self.tool_rationale,
            "alternatives_considered": [a.to_dict() for a in self.alternatives_considered],
            "confidence": self.confidence.value if isinstance(self.confidence, Confidence) else self.confidence,
            "success_criteria": self.success_criteria,
            "fallback_plan": self.fallback_plan,
            "is_deviation": self.is_deviation,
            "deviation": self.deviation.to_dict() if self.deviation else None,
            "outcome": self.outcome,
            "outcome_details": self.outcome_details,
            "timestamp": self.timestamp,
            "risk_tier": self.risk_tier,
        }

    def summary_line(self) -> str:
        """Generate a one-line summary for this step."""
        conf_indicator = {"HIGH": "+++", "MEDIUM": "++", "LOW": "+"}
        conf = conf_indicator.get(
            self.confidence.value if isinstance(self.confidence, Confidence) else self.confidence,
            "++"
        )
        outcome_symbol = {"success": "✓", "failure": "✗", "partial": "~", "pending": "?"}
        symbol = outcome_symbol.get(self.outcome, "?")

        deviation_marker = " [DEVIATION]" if self.is_deviation else ""
        tier_marker = f" [{self.risk_tier}]" if self.risk_tier != "MEDIUM" else ""
        return f"[{self.step_number}] {symbol} {self.chosen_tool} ({conf}){tier_marker}{deviation_marker}: {self.specific_goal}"


@dataclass
class ReasoningTrace:
    """
    Complete reasoning trace for a design session.

    Captures all reasoning steps, providing a complete audit trail
    for transparency and reproducibility.

    Attributes:
        session_id: Unique identifier for this session
        goal: The original design goal
        steps: List of reasoning steps taken
        start_time: When the session started
        end_time: When the session ended (if complete)
        metadata: Additional session metadata
    """
    session_id: str
    goal: str
    steps: List[ReasoningStep] = field(default_factory=list)
    start_time: str = field(default_factory=lambda: datetime.now().isoformat())
    end_time: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_step(self, step: ReasoningStep) -> None:
        """Add a reasoning step to the trace."""
        self.steps.append(step)

    def complete(self) -> None:
        """Mark the trace as complete."""
        self.end_time = datetime.now().isoformat()

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "session_id": self.session_id,
            "goal": self.goal,
            "steps": [s.to_dict() for s in self.steps],
            "start_time": self.start_time,
            "end_time": self.end_time,
            "metadata": self.metadata,
        }

    def to_json(self, indent: int = 2) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), indent=indent)

    def save(self, path: Path) -> None:
        """Save reasoning trace to a JSON file."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'w') as f:
            f.write(self.to_json())

    @classmethod
    def load(cls, path: Path) -> "ReasoningTrace":
        """Load reasoning trace from a JSON file."""
        with open(path) as f:
            data = json.load(f)

        trace = cls(
            session_id=data["session_id"],
            goal=data["goal"],
            start_time=data.get("start_time", ""),
            end_time=data.get("end_time"),
            metadata=data.get("metadata", {}),
        )

        for step_data in data.get("steps", []):
            alternatives = [
                AlternativeConsidered(**a)
                for a in step_data.get("alternatives_considered", [])
            ]
            deviation = None
            if step_data.get("deviation"):
                deviation = DeviationRecord(**step_data["deviation"])

            step = ReasoningStep(
                step_number=step_data["step_number"],
                task_category=TaskCategory(step_data["task_category"]),
                specific_goal=step_data["specific_goal"],
                chosen_tool=step_data["chosen_tool"],
                tool_rationale=step_data["tool_rationale"],
                alternatives_considered=alternatives,
                confidence=Confidence(step_data["confidence"]),
                success_criteria=step_data.get("success_criteria", ""),
                fallback_plan=step_data.get("fallback_plan", ""),
                is_deviation=step_data.get("is_deviation", False),
                deviation=deviation,
                outcome=step_data.get("outcome", "pending"),
                outcome_details=step_data.get("outcome_details", ""),
                timestamp=step_data.get("timestamp", ""),
                risk_tier=step_data.get("risk_tier", "MEDIUM"),
            )
            trace.add_step(step)

        return trace

    def summary(self) -> str:
        """
        Generate a human-readable reasoning summary.

        Returns:
            Multi-line string summarizing the reasoning trace
        """
        lines = [
            "=" * 60,
            "REASONING TRACE SUMMARY",
            "=" * 60,
            f"Session: {self.session_id}",
            f"Goal: {self.goal}",
            f"Steps: {len(self.steps)}",
            "-" * 60,
        ]

        for step in self.steps:
            lines.append(step.summary_line())
            if step.outcome_details:
                lines.append(f"    → {step.outcome_details}")

        lines.append("-" * 60)

        # Statistics
        n_success = sum(1 for s in self.steps if s.outcome == "success")
        n_failure = sum(1 for s in self.steps if s.outcome == "failure")
        n_deviations = sum(1 for s in self.steps if s.is_deviation)

        lines.extend([
            f"Success rate: {n_success}/{len(self.steps)} steps",
            f"Failures: {n_failure}",
            f"Deviations: {n_deviations}",
            "=" * 60,
        ])

        return "\n".join(lines)

    def generate_methods_summary(self) -> str:
        """
        Generate a methods-style summary suitable for publication.

        This produces text suitable for the Methods section of a paper,
        describing the computational workflow in a reproducible manner.

        Returns:
            Methods section text
        """
        if not self.steps:
            return "No reasoning steps recorded."

        # Group steps by category
        design_steps = [s for s in self.steps if s.task_category == TaskCategory.DESIGN]
        analysis_steps = [s for s in self.steps if s.task_category == TaskCategory.ANALYSIS]
        validation_steps = [s for s in self.steps if s.task_category == TaskCategory.VALIDATION]
        exploration_steps = [s for s in self.steps if s.task_category == TaskCategory.EXPLORATION]

        paragraphs = []

        # Opening
        paragraphs.append(
            f"The regulatory element design workflow consisted of {len(self.steps)} steps "
            f"to achieve the goal: \"{self.goal}\""
        )

        # Exploration phase
        if exploration_steps:
            tool_list = ", ".join(s.chosen_tool for s in exploration_steps)
            paragraphs.append(
                f"Initial exploration used {tool_list} to identify target cell types "
                "and establish optimization parameters."
            )

        # Design phase
        if design_steps:
            for step in design_steps:
                conf = step.confidence.value if isinstance(step.confidence, Confidence) else step.confidence
                paragraphs.append(
                    f"Sequence optimization was performed using {step.chosen_tool} "
                    f"({conf} confidence). {step.tool_rationale}"
                )

        # Analysis phase
        if analysis_steps:
            tools = set(s.chosen_tool for s in analysis_steps)
            paragraphs.append(
                f"Post-design analysis employed {', '.join(tools)} for biological interpretation."
            )

        # Validation phase
        if validation_steps:
            tools = set(s.chosen_tool for s in validation_steps)
            paragraphs.append(
                f"Quality control was performed using {', '.join(tools)} to verify design specificity."
            )

        # Note deviations if any
        deviations = [s for s in self.steps if s.is_deviation]
        if deviations:
            paragraphs.append(
                f"Note: {len(deviations)} step(s) deviated from the standard workflow "
                f"with documented justification."
            )

        return " ".join(paragraphs)

    def to_transcript_markdown(self) -> str:
        """
        Generate a detailed markdown transcript of the reasoning.

        Suitable for saving to a transcript.md file for audit.

        Returns:
            Markdown-formatted transcript
        """
        lines = [
            f"# Reasoning Transcript",
            f"",
            f"**Session ID:** {self.session_id}",
            f"**Goal:** {self.goal}",
            f"**Started:** {self.start_time}",
            f"**Completed:** {self.end_time or 'In progress'}",
            f"",
            f"---",
            f"",
        ]

        for step in self.steps:
            lines.extend([
                f"## Step {step.step_number}: {step.chosen_tool}",
                f"",
                f"**Category:** {step.task_category.value if isinstance(step.task_category, TaskCategory) else step.task_category}",
                f"**Confidence:** {step.confidence.value if isinstance(step.confidence, Confidence) else step.confidence}",
                f"**Timestamp:** {step.timestamp}",
                f"",
                f"### Goal",
                f"{step.specific_goal}",
                f"",
                f"### Rationale",
                f"{step.tool_rationale}",
                f"",
            ])

            if step.alternatives_considered:
                lines.extend([
                    f"### Alternatives Considered",
                    f"",
                ])
                for alt in step.alternatives_considered:
                    lines.append(f"- **{alt.tool_name}**: {alt.reason_not_chosen}")
                lines.append("")

            if step.success_criteria:
                lines.extend([
                    f"### Success Criteria",
                    f"{step.success_criteria}",
                    f"",
                ])

            if step.fallback_plan:
                lines.extend([
                    f"### Fallback Plan",
                    f"{step.fallback_plan}",
                    f"",
                ])

            if step.is_deviation and step.deviation:
                lines.extend([
                    f"### ⚠️ Deviation from Standard Workflow",
                    f"",
                    f"- **Standard Step:** {step.deviation.standard_step}",
                    f"- **Actual Action:** {step.deviation.actual_action}",
                    f"- **Justification:** {step.deviation.justification}",
                    f"- **Risk Assessment:** {step.deviation.risk_assessment}",
                    f"",
                ])

            outcome_emoji = {"success": "✅", "failure": "❌", "partial": "⚠️", "pending": "⏳"}
            lines.extend([
                f"### Outcome",
                f"{outcome_emoji.get(step.outcome, '?')} **{step.outcome.upper()}**",
                f"",
            ])

            if step.outcome_details:
                lines.append(f"{step.outcome_details}")
                lines.append("")

            lines.append("---")
            lines.append("")

        return "\n".join(lines)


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
    reasoning_trace: List[str] = field(default_factory=list)  # Legacy: raw text trace
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    reasoning: Optional["ReasoningTrace"] = None  # Structured reasoning trace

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
            "reasoning": self.reasoning.to_dict() if self.reasoning else None,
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

        # Reasoning information
        if self.reasoning and self.reasoning.steps:
            n_success = sum(1 for s in self.reasoning.steps if s.outcome == "success")
            n_deviations = sum(1 for s in self.reasoning.steps if s.is_deviation)
            lines.append(f"\nReasoning steps: {len(self.reasoning.steps)} ({n_success} successful)")
            if n_deviations > 0:
                lines.append(f"  Workflow deviations: {n_deviations}")
        else:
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
