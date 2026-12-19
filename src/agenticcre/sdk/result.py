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
from typing import Any, Dict, List, Literal, Optional, Tuple, Union
from datetime import datetime
from enum import Enum
import json
import warnings
from pathlib import Path


def sdk_error_message(message: Any) -> str:
    """Get the diagnostic from a failed SDK ResultMessage, even without result text."""
    if message.result:
        return message.result
    if details := getattr(message, "errors", None):
        return "\n".join(details)
    if status := getattr(message, "api_error_status", None):
        return f"API request failed (HTTP {status})"
    # The SDK can report subtype="success" alongside is_error=True.
    if message.subtype and message.subtype != "success":
        return message.subtype
    return "SDK run failed"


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


class SequenceProvenance(str, Enum):
    """Where ``DesignResult.designed_sequence`` came from.

    The default is ``UNKNOWN``. A reader must never read the absence of
    a provenance record as evidence that a tool produced the sequence.

    Values:
        UNKNOWN: No assignment site recorded a provenance. The sequence
            may come from anywhere, including a caller that set the
            field directly.
        TOOL: A design or optimization tool returned the sequence in its
            output. An oracle scored it.
        DISCOVERY: A successful genomic extraction returned the exact DNA
            quoted in the final answer. The source call is recorded in
            metadata["final_sequence_evidence"].
        PROSE_SCRAPE: The final text supplied the sequence. Successful
            scoring calls for those bases are recorded separately.
        RECOVERED: An optimizer returned the sequence and wrote it to
            ``session_*/designs.jsonl``, but the run died before it
            produced a result. The CLI read the sequence back from that
            file. The sequence is tool-derived, and the run that made it
            did not finish, so no later stage scored or checked it.
    """
    UNKNOWN = "unknown"
    TOOL = "tool"
    DISCOVERY = "discovery"
    PROSE_SCRAPE = "prose_scrape"
    RECOVERED = "recovered_from_optimizer_checkpoint"


# The result keeps a candidate available for inspection without claiming a design.
STATUS_UNVERIFIED_SEQUENCE = "unverified_sequence"

UNVERIFIED_SEQUENCE_MESSAGE = (
    "The final answer supplied this sequence (provenance=prose_scrape). "
    "No design tool returned it."
)

ORPHANED_SCORES_MESSAGE = (
    "Scores without a recorded match to these bases are kept under "
    "metadata['scores_not_for_designed_sequence']."
)

# Error message for a design tool whose output carried no sequence. Such a
# tool exists to return one, so an output without it is that tool failing,
# not a design. Formatted with the bare tool name.
MISSING_TOOL_SEQUENCE_MESSAGE = (
    "{tool} returned no sequence. A tool whose purpose is to produce one "
    "reported none, so this run designed nothing."
)

# Marks the provenance inside a FASTA header written by
# DesignResult.to_fasta. One spelling, so a reader can grep a FASTA file
# for it whether the header was generated or supplied by the caller.
PROVENANCE_HEADER_TOKEN = "_provenance-"

# Error message for a result whose sequence records no provenance at all.
# Distinct from UNVERIFIED_SEQUENCE_MESSAGE: there the scrape is known to
# have produced the sequence, here nothing is known about it.
UNKNOWN_PROVENANCE_MESSAGE = (
    "No assignment site recorded where this sequence came from "
    "(provenance=unknown), so it is not reported as a design. Assign it "
    "through DesignResult.set_designed_sequence."
)

# Raised by DesignResult.__post_init__ when a caller builds a result that
# claims a design and records no provenance for the sequence it holds. A
# result in that shape cannot say who produced its sequence, which is the
# one fact a reader needs.
UNACCOUNTABLE_SUCCESS_MESSAGE = (
    "DesignResult claims a design (success=True or status='designed') for a "
    "sequence whose sequence_provenance is 'unknown'. Pass "
    "sequence_provenance=SequenceProvenance.TOOL.value when a tool returned "
    "the sequence, or leave success False and status unset to hold a "
    "sequence for inspection."
)


def normalize_sequence_provenance(value: Any) -> str:
    """Return the plain string form of a provenance value.

    Accepts a ``SequenceProvenance`` member or a raw string so callers
    that predate the enum keep working.
    """
    if value is None:
        return SequenceProvenance.UNKNOWN.value
    return str(getattr(value, "value", value))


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
        sequence_provenance: Where ``designed_sequence`` came from. One of
            the ``SequenceProvenance`` values ("unknown", "tool",
            "discovery", "prose_scrape",
            "recovered_from_optimizer_checkpoint"). Defaults to
            "unknown", so a caller must
            never read a missing record as "a tool produced it".
            Construction raises ValueError when the result holds a
            sequence, claims a design and records "unknown"; use
            ``set_designed_sequence`` to keep the two in step.
        target_celltype: Target cell type for the design
        timepoint: Developmental timepoint
        scores: Dict of scores (specificity, target_mean, background_mean, etc.)
        reasoning_trace: List of reasoning steps from the agent
        tool_calls: List of tool calls made during the workflow
        status: Task status ("completed", "designed", "unverified_sequence",
            "failed", "error")
        success: Whether the task completed successfully (deprecated, use status)
        error_message: Error message if failed
        metadata: Additional metadata (timestamps, model, etc.)

    Status values:
        - "designed": A sequence was designed/optimized (decima_optimize was called)
        - "completed": Analysis task completed successfully (no design expected)
        - "unverified_sequence": The run returned a candidate for inspection
          without a verified design. A quoted sequence can be traced to a
          discovery tool. Scores linked to these bases stay in ``scores``.
        - "incomplete": A requested design ended without a tool-derived sequence
        - "declined": The user refused the proposed design plan
        - "cancelled": The user stopped the run
        - "failed": Task failed (errors occurred)
        - "error": Critical error prevented completion
    """
    # Core results
    designed_sequence: Optional[str] = None
    # Provenance of designed_sequence. Default "unknown" on purpose: a
    # result that never recorded a provenance must not read as
    # tool-derived.
    sequence_provenance: str = SequenceProvenance.UNKNOWN.value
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

    # PR-F (D-4, D-5): role-based pipeline output. Populated when the
    # session ran through the role-based orchestrator (biologist →
    # ai-ml-scientist → comp-biologist) and AgenticCREAgent assembled
    # a master report from the on-disk per-role reports. Stays None
    # for legacy non-role-based runs (e.g. analysis-only sessions
    # that never produced a biologist_report.json).
    master_report: Optional["MasterReport"] = None

    def __post_init__(self):
        """Set default metadata and refuse an unaccountable success."""
        if "timestamp" not in self.metadata:
            self.metadata["timestamp"] = datetime.now().isoformat()
        if (
            self.designed_sequence
            and self.claims_a_design
            and normalize_sequence_provenance(self.sequence_provenance)
            == SequenceProvenance.UNKNOWN.value
        ):
            raise ValueError(UNACCOUNTABLE_SUCCESS_MESSAGE)

    @property
    def claims_a_design(self) -> bool:
        """True when this result presents itself as a finished design.

        Reads both the authoritative ``status`` and the deprecated
        ``success`` flag, because a caller may set either.
        """
        return self.success or self.status == "designed"

    def set_designed_sequence(
        self,
        sequence: Optional[str],
        provenance: SequenceProvenance,
    ) -> None:
        """Assign ``designed_sequence`` together with where it came from.

        The single assignment point for both orchestrators
        (``AgenticCREAgent`` and the legacy ``AgenticCREClient``), so
        the provenance always describes the sequence currently held. A
        falsy sequence resets the provenance to "unknown" rather than
        leaving a stale claim behind.

        Args:
            sequence: The sequence to record. May be None when a tool
                returned no sequence.
            provenance: Where the sequence came from.
        """
        self.designed_sequence = sequence
        self.sequence_provenance = (
            provenance.value if sequence else SequenceProvenance.UNKNOWN.value
        )

    @property
    def specificity_score(self) -> Optional[float]:
        """Get the specificity score (target - background)."""
        return self.scores.get("specificity") or self.scores.get("best_score")

    @property
    def improvement(self) -> Optional[float]:
        """Get the improvement over baseline."""
        return self.scores.get("improvement")

    @property
    def sequence_is_tool_derived(self) -> bool:
        """True when a design tool returned ``designed_sequence``."""
        return (
            normalize_sequence_provenance(self.sequence_provenance)
            == SequenceProvenance.TOOL.value
        )

    @property
    def sequence_is_prose_scraped(self) -> bool:
        """True when ``designed_sequence`` was scraped from agent text."""
        return (
            bool(self.designed_sequence)
            and normalize_sequence_provenance(self.sequence_provenance)
            == SequenceProvenance.PROSE_SCRAPE.value
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "designed_sequence": self.designed_sequence,
            "sequence_provenance": normalize_sequence_provenance(
                self.sequence_provenance
            ),
            "target_celltype": self.target_celltype,
            "timepoint": self.timepoint,
            "scores": self.scores,
            "reasoning_trace": self.reasoning_trace,
            "tool_calls": self.tool_calls,
            "status": self.status,
            "success": self.success,
            "error_message": self.error_message,
            "metadata": self.metadata,
            "reasoning": self.reasoning.to_dict() if self.reasoning else None,
            "master_report": (
                self.master_report.to_dict() if self.master_report else None
            ),
        }

    def to_fasta(self, header: Optional[str] = None) -> str:
        """
        Format the designed sequence as FASTA.

        A FASTA file is how a sequence leaves this process, so the
        provenance is appended to the header whichever way the header
        was built. A caller-supplied header used to arrive bare, which
        stripped the one fact a later reader needs about a sequence
        scraped from the agent's prose.

        Args:
            header: Optional custom header (auto-generated if not
                provided). The provenance is appended to it. A header
                that already carries the provenance is left as it is,
                so re-serializing does not repeat the suffix.

        Returns:
            FASTA-formatted string
        """
        if not self.designed_sequence:
            return ""

        if header is None:
            label = "endogenous" if self.sequence_provenance == SequenceProvenance.DISCOVERY else "designed"
            header = f">{self.target_celltype}_{self.timepoint}_{label}"
            if self.specificity_score:
                header += f"_score{self.specificity_score:.3f}"

        suffix = (
            f"{PROVENANCE_HEADER_TOKEN}"
            f"{normalize_sequence_provenance(self.sequence_provenance)}"
        )
        if suffix not in header:
            header += suffix

        return f"{header}\n{self.designed_sequence}"

    def summary(self) -> str:
        """Generate a human-readable summary."""
        # Determine display status
        status_display = {
            "designed": "DESIGNED (sequence optimized)",
            "completed": "COMPLETED (analysis task)",
            STATUS_UNVERIFIED_SEQUENCE: "UNVERIFIED SEQUENCE",
            "failed": "FAILED",
            "incomplete": "INCOMPLETE DESIGN",
            "declined": "DECLINED BY USER",
            "cancelled": "CANCELLED BY USER",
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
            provenance = normalize_sequence_provenance(self.sequence_provenance)
            lines.append(f"Sequence provenance: {provenance}")
            if self.sequence_is_prose_scraped:
                lines.append(
                    "  WARNING: no tool returned this sequence as a verified design. "
                    "The final text supplied it."
                )
            elif provenance == SequenceProvenance.UNKNOWN.value:
                lines.append(
                    "  WARNING: no assignment site recorded a provenance "
                    "for this sequence."
                )
            lines.append(f"Sequence: {self.designed_sequence[:50]}...")

        candidate = self.metadata.get("endogenous_candidate")
        if isinstance(candidate, dict) and candidate.get("source"):
            source = candidate["source"]["tool"]
            lines.append(f"Endogenous candidate: {len(candidate['sequence'])} bp from {source}")
            for record in candidate["scoring_calls"]:
                values = ", ".join(f"{key}={value:.4g}" for key, value in record["metrics"].items())
                lines.append(f"  {record['tool']}: {values}")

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


# =============================================================================
# WORKFLOW SCHEMAS — Role-based agent refactor (PR-B)
# =============================================================================
#
# The following dataclasses define the structured outputs exchanged between
# the role-based sub-agents (biologist, ai-ml-scientist, comp-biologist) and
# the master orchestrator. Each report is persisted to disk under
# ``${SESSION_DIR}/{role}_report.json`` (D-5) and assembled into a single
# ``MasterReport`` (D-4, D-5).
#
# These schemas implement the design decisions in
# ``docs/design/role-based-agent-refactor-DECISIONS.md``:
#   - D-4: revise loop, capped at 2 rounds, surfaced via
#     ``InterpretationReport.has_blocking_issues`` and stored in
#     ``MasterReport.revise_history``.
#   - D-5: disk-based I/O — every report has ``to_json()``/``from_json()``.
#   - D-8 to D-14: biologist output spec (10–20 endogenous-anchored
#     candidates, composite ranking, disk-persisted JSON).
#
# These additions are non-breaking: existing classes above are unchanged.
# =============================================================================


# Recommended provenance keys for ``CandidateSequence.provenance`` (D-12).
# Missing keys produce warnings via ``validate_provenance()`` but are not
# enforced at construction time (loose typing for forward compatibility).
RECOMMENDED_PROVENANCE_KEYS: List[str] = [
    "atlas",
    "de_rank",
    "de_rank_norm",
    "literature_hits",
    "literature_support_norm",
    "atac_peak_summit",
    "atac_fold_enrichment",
    "atac_strength_norm",
    "specificity_z_norm",  # V3 z-score (peaks-parts-list)
    "rank_score",
    "literature_citations",
]


def validate_provenance(provenance: Dict[str, Any]) -> List[str]:
    """
    Return human-readable warnings for a CandidateSequence.provenance dict.

    Per D-12 (updated 2026-05-26 for peaks-parts-list), the composite
    ranking score is

        rank_score = 0.40 * de_rank_norm
                   + 0.25 * literature_support_norm
                   + 0.15 * atac_strength_norm     # 0 if no ATAC
                   + 0.20 * specificity_z_norm     # V3 z-score, 0 if no V3

    All components plus the inputs the biologist used to compute them
    (``de_rank``, ``literature_hits``, ``atac_fold_enrichment``,
    ``atac_peak_summit``, ``literature_citations``) and the source atlas
    must be stored on every candidate so downstream agents can audit the
    ranking. This helper enumerates which recommended keys are missing.

    Args:
        provenance: The provenance dict from a CandidateSequence.

    Returns:
        A list of warning strings (empty if all recommended keys present).
    """
    if not isinstance(provenance, dict):
        return [f"provenance must be a dict, got {type(provenance).__name__}"]
    return [
        f"missing recommended provenance key: '{key}'"
        for key in RECOMMENDED_PROVENANCE_KEYS
        if key not in provenance
    ]


@dataclass
class ChoppedWindow:
    """A 500-bp (typically) sub-window of a CandidateSequence's full peak.

    Emitted by ``score_motif_windows`` and attached to
    ``CandidateSequence.chopped_500bp_windows`` so synthesis-ready
    fragments travel alongside the full peak. Current reports record each
    matrix's count and associated factors in ``per_motif``. Their
    ``per_tf_counts`` includes hits with a single TF annotation. Older reports
    omit ``per_motif`` and can attribute shared cisBP matrices to one factor.
    """

    start: int
    end: int
    sequence: str
    motif_hit_count: int
    per_tf_counts: Dict[str, int] = field(default_factory=dict)
    hit_positions: List[Dict[str, Any]] = field(default_factory=list)
    celltype_weighted_count: Optional[int] = None
    per_motif: Optional[Dict[str, Dict[str, Any]]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "start": self.start,
            "end": self.end,
            "sequence": self.sequence,
            "motif_hit_count": self.motif_hit_count,
            "per_tf_counts": dict(self.per_tf_counts),
            "hit_positions": list(self.hit_positions),
            "celltype_weighted_count": self.celltype_weighted_count,
            **({"per_motif": dict(self.per_motif)} if self.per_motif is not None else {}),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ChoppedWindow":
        return cls(
            start=int(data["start"]),
            end=int(data["end"]),
            sequence=str(data["sequence"]),
            motif_hit_count=int(data.get("motif_hit_count", 0)),
            per_tf_counts=dict(data.get("per_tf_counts", {})),
            hit_positions=list(data.get("hit_positions", [])),
            celltype_weighted_count=data.get("celltype_weighted_count"),
            per_motif=data.get("per_motif"),
        )


@dataclass
class CandidateSequence:
    """
    A single endogenous candidate region proposed by the biologist agent.

    Per D-9 and D-10, candidates are typically ~1000 bp (ATAC peak summit
    ±500 bp, or 1 kbp upstream of TSS for the no-ATAC fallback). Length
    is *not* enforced at the dataclass level — the biologist may submit
    shorter or longer regions when justified, and ML scientist re-trims
    before ISM.

    Per D-14, every candidate must be anchored to an endogenous locus:
    ``source`` is one of ``"atac_peak"``, ``"annotated_cre"``,
    ``"tss_proximal"``, or ``"literature"``. For an annotated CRE, record
    the annotation provider, element identifier and genome assembly in
    ``provenance``. Random-seed candidates are the *ML scientist's*
    domain and never appear in a ``BiologistReport``.

    Distal-peak candidates from the Zebrahub-Multiome peaks-parts-list
    (``peaks_from_de_genes``) use ``source="atac_peak"`` with
    ``peak_metadata["source_dataset"] = "peaks_parts_list_v3"``.

    Args:
        sequence: The DNA sequence (variable length). Must be non-empty.
        source: Where the candidate came from. Drives the
            ``BiologistReport`` validity check (a non-literature source
            requires a non-empty ``gene``).
        gene: Anchor gene name (e.g. ``"pax2a"``). Required for
            ``atac_peak``, ``annotated_cre`` and ``tss_proximal``; may be ``None`` only when
            ``source == "literature"``.
        coords: Genomic coordinates (e.g. ``"chr16:25,134,500-25,135,500"``).
            Optional — may be unknown for purely literature-derived
            candidates.
        provenance: Free-form dict storing the biologist's audit trail.
            Recommended keys (per D-12) are listed in
            ``RECOMMENDED_PROVENANCE_KEYS``; ``validate_provenance()``
            returns warnings for missing keys but does not raise.

            Composite-score formula (peaks-parts-list-aware):

                rank_score = 0.40 * de_rank_norm
                           + 0.25 * literature_support_norm
                           + 0.15 * atac_strength_norm     # 0 if no ATAC
                           + 0.20 * specificity_z_norm     # V3 z-score, 0 if no V3

        full_length_sequence: The peak's full sequence at the source
            coordinates (typically 500–1500 bp). ``sequence`` may be a
            chopped view of this (e.g. a top-scoring 500-bp window) or
            equal to it.
        chopped_500bp_windows: Optional list of ``ChoppedWindow``
            entries from ``score_motif_windows``. Synthesis-ready cuts.
        peak_metadata: Optional dict carrying peak-level fields
            (``peak_type``, ``side``, ``top1_celltype``, ``top1_z``,
            ``max_z``, ``distance_to_tss``, ``source_dataset``).

    See ``src/agenticcre/skills/biologist/SKILL.md`` for the field list this mirrors.
    """

    sequence: str
    source: Literal["atac_peak", "annotated_cre", "tss_proximal", "literature"]
    gene: Optional[str] = None
    coords: Optional[str] = None
    provenance: Dict[str, Any] = field(default_factory=dict)
    full_length_sequence: Optional[str] = None
    chopped_500bp_windows: Optional[List[ChoppedWindow]] = None
    peak_metadata: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable dict representation."""
        out: Dict[str, Any] = {
            "sequence": self.sequence,
            "source": self.source,
            "gene": self.gene,
            "coords": self.coords,
            "provenance": dict(self.provenance),
        }
        if self.full_length_sequence is not None:
            out["full_length_sequence"] = self.full_length_sequence
        if self.chopped_500bp_windows is not None:
            out["chopped_500bp_windows"] = [
                w.to_dict() for w in self.chopped_500bp_windows
            ]
        if self.peak_metadata is not None:
            out["peak_metadata"] = dict(self.peak_metadata)
        return out

    def to_json(self, indent: int = 2) -> str:
        """Pretty-printed JSON form."""
        return json.dumps(self.to_dict(), indent=indent)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CandidateSequence":
        """Reconstruct a CandidateSequence from a dict produced by to_dict."""
        windows_data = data.get("chopped_500bp_windows")
        windows = (
            [ChoppedWindow.from_dict(w) for w in windows_data]
            if windows_data is not None
            else None
        )
        return cls(
            sequence=data["sequence"],
            source=data.get("source") or data.get("candidate_type") or "endogenous",
            gene=data.get("gene") or data.get("anchor_gene"),
            coords=data.get("coords"),
            provenance=dict(data.get("provenance", {})),
            full_length_sequence=data.get("full_length_sequence"),
            chopped_500bp_windows=windows,
            peak_metadata=(
                dict(data["peak_metadata"]) if data.get("peak_metadata") else None
            ),
        )

    @classmethod
    def from_json(cls, s: str) -> "CandidateSequence":
        """Inverse of ``to_json``."""
        return cls.from_dict(json.loads(s))


@dataclass
class BiologistReport:
    """
    Output of the biologist sub-agent (D-8 to D-14).

    Persisted to ``${SESSION_DIR}/biologist_report.json`` per D-5 and read
    by the orchestrator via the ``Read`` tool. Hands an endogenous-anchored
    candidate set to the AI/ML scientist agent for forward inference + ISM.

    Args:
        organism: One of ``"zebrafish"``, ``"human"``, ``"mouse"``.
        celltype: Target cell type (free text — biologist may resolve
            ambiguity via the orchestrator's ``AskUserQuestion`` rather
            than guessing).
        timepoint: Developmental timepoint (e.g. ``"16hpf"``,
            ``"E10.5"``).
        de_genes: Anchor gene names from the differential expression
            analysis (typically the top 20–30 marker genes).
        atac_available: Whether ATAC-seq data was available for this
            cell type / timepoint. Drives candidate ``source`` mix.
        candidates: 10–20 endogenous candidates (D-8). A
            ``RuntimeWarning`` is emitted at construction time if the
            count falls outside ``[10, 20]`` so reviewers see the gap.
        notes: Free-form caveats (e.g. ``"ATAC was missing for this
            timepoint, falling back to TSS-proximal"``).
        supplied_inputs: Inputs explicitly supplied by the caller, retained
            with their original provenance separately from discovered loci.
        registry_verification: Role-supplied target-registry evidence in its
            original JSON form, when present.
        no_genome_wide_discovery: Whether the role explicitly scoped out
            genome-wide discovery. Omitted when the role did not specify.

    Validation (in ``__post_init__``, per D-14):
        - Every candidate with ``source != "literature"`` MUST have a
          non-empty ``gene``. Random-seed candidates do NOT belong here
          — those are the ML scientist's domain. Violations raise
          ``ValueError``.
        - Candidate count outside ``[10, 20]`` emits ``RuntimeWarning``.
    """

    organism: str
    celltype: str
    timepoint: str
    de_genes: List[str]
    atac_available: bool
    candidates: List[CandidateSequence]
    notes: str = ""
    motif_db_used: Optional[str] = None  # e.g. "cisBP_v2_danio_rerio" or "JASPAR2024_CORE_vertebrates"
    supplied_inputs: List[Dict[str, Any]] = field(default_factory=list)
    registry_verification: Any = None
    no_genome_wide_discovery: Optional[bool] = None

    def __post_init__(self) -> None:
        # D-14: every non-literature candidate must be anchored to a gene.
        for i, cand in enumerate(self.candidates):
            if cand.source != "literature":
                if cand.gene is None or cand.gene == "":
                    raise ValueError(
                        f"BiologistReport.candidates[{i}] has source="
                        f"{cand.source!r} but no anchor gene. Per D-14, "
                        "endogenous-anchored candidates must specify "
                        "`gene`. Random-seed candidates belong in "
                        "MLPredictionReport.ism_designs, not here."
                    )

        # D-8: target 10–20 candidates; warn (don't raise) when out of range.
        n = len(self.candidates)
        if n < 10 or n > 20:
            warnings.warn(
                f"BiologistReport produced {n} candidates; D-8 targets "
                "10–20. Consider revisiting the candidate set.",
                RuntimeWarning,
                stacklevel=2,
            )

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable dict representation."""
        out: Dict[str, Any] = {
            "organism": self.organism,
            "celltype": self.celltype,
            "timepoint": self.timepoint,
            "de_genes": list(self.de_genes),
            "atac_available": self.atac_available,
            "candidates": [c.to_dict() for c in self.candidates],
            "notes": self.notes,
        }
        if self.motif_db_used is not None:
            out["motif_db_used"] = self.motif_db_used
        if self.supplied_inputs:
            out["supplied_inputs"] = [dict(row) for row in self.supplied_inputs]
        if self.registry_verification is not None:
            out["registry_verification"] = self.registry_verification
        if self.no_genome_wide_discovery is not None:
            out["no_genome_wide_discovery"] = self.no_genome_wide_discovery
        return out

    def to_json(self, indent: int = 2) -> str:
        """Pretty-printed JSON form."""
        return json.dumps(self.to_dict(), indent=indent)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BiologistReport":
        """Reconstruct a BiologistReport from a dict produced by to_dict."""
        candidates = [
            CandidateSequence.from_dict(c) for c in data.get("candidates", [])
        ]
        # Suppress the candidate-count warning during round-trip
        # reconstruction — it has already been emitted on the original.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            return cls(
                organism=data["organism"],
                celltype=data["celltype"],
                timepoint=data["timepoint"],
                de_genes=list(data.get("de_genes", [])),
                atac_available=bool(data["atac_available"]),
                candidates=candidates,
                notes=data.get("notes", ""),
                motif_db_used=data.get("motif_db_used"),
                supplied_inputs=[dict(row) for row in data.get("supplied_inputs", [])],
                registry_verification=data.get("registry_verification"),
                no_genome_wide_discovery=data.get("no_genome_wide_discovery"),
            )

    @classmethod
    def from_json(cls, s: str) -> "BiologistReport":
        """Inverse of ``to_json``."""
        return cls.from_dict(json.loads(s))


@dataclass
class MLPredictionReport:
    """
    Output of the AI/ML scientist sub-agent (revised D-13, 2026-05-07).

    Persisted to ``${SESSION_DIR}/ml_prediction_report.json``.

    The ML Scientist scores each original Biologist candidate and records
    those predictions in ``candidate_predictions``. The task brief can also
    select a candidate as an optimization seed. Each run contributes an
    entry to ``ism_designs``, so the Computational Biologist can evaluate
    both the original candidate and its optimized sequence.

    Args:
        model_used: The model identifier — e.g. ``"decima"``,
            ``"daniodecima"``, ``"grelu-borzoi"``,
            ``"grelu-mpra-gosai"``. Free text so future models slot in
            without schema changes.
        objective_function: Optimization objective name (e.g.
            ``"log_gap"``, ``"similarity_weighted"``). See
            ``optimize_sequence`` for the canonical list.
        candidate_predictions: Per-candidate forward-inference results.
            Each entry has shape::

                {
                    "candidate_index": int,        # index into BiologistReport.candidates
                    "sequence": str,               # the scored window itself
                    "target_mean": float,
                    "background_mean": float,
                    "log_gap": float,
                    "top_off_targets": List[Tuple[str, float]],
                }

        ism_designs: One entry per optimization start and objective.
            Example fields::

                {
                    "seed_source": str,             # atac_peak, endogenous_warmstart, or random_seed
                    "seed_index_or_id": int | str, # RNG seed or unique id of this run
                    "seed_provenance": str,        # genomic locus and gene, or RNG seed
                    "objective": str,
                    "final_sequence": str,
                    "final_score": float,
                    "trajectory_csv": str,         # path
                    "n_rounds": int,
                }

        notes: Free-form caveats about the predictions or optimization runs.

    Schemas of the inner dicts are otherwise documented (not enforced)
    so this report stays forward-compatible with new ISM metrics
    without bumping the schema version.

    Validation (in ``__post_init__``):
        - Every ``candidate_predictions`` entry missing a non-empty
          ``sequence`` emits ``RuntimeWarning``. Downstream motif QC
          reads the window from this report, so an omitted sequence
          silently produces an empty motif list.
    """

    model_used: str
    objective_function: str
    candidate_predictions: List[Dict[str, Any]] = field(default_factory=list)
    ism_designs: List[Dict[str, Any]] = field(default_factory=list)
    notes: str = ""

    def __post_init__(self) -> None:
        # Motif QC downstream needs the bases, not an index into another
        # file. Warn (do not raise) so an otherwise-good report still
        # lands — raising would abort every load of a report written
        # before this field existed.
        missing = [
            i
            for i, p in enumerate(self.candidate_predictions)
            if not (isinstance(p, dict) and str(p.get("sequence") or "").strip())
        ]
        if missing:
            warnings.warn(
                f"MLPredictionReport.candidate_predictions entries {missing} "
                "carry no non-empty `sequence` "
                "(agenticcre.sdk.result.MLPredictionReport.__post_init__ — "
                "no stacklevel is passed here because this fires from a "
                "dataclass-generated __init__, where stacklevel=2 would "
                "resolve to '<string>' and name no real file). Downstream "
                "motif QC reads the scored window from this report, so "
                "those candidates will be reported with empty motif "
                "lists. Copy the scored window into each entry's "
                "`sequence` field.",
                RuntimeWarning,
            )

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable dict representation."""
        return {
            "model_used": self.model_used,
            "objective_function": self.objective_function,
            "candidate_predictions": [
                _normalize_for_json(p) for p in self.candidate_predictions
            ],
            "ism_designs": [_normalize_for_json(d) for d in self.ism_designs],
            "notes": self.notes,
        }

    def to_json(self, indent: int = 2) -> str:
        """Pretty-printed JSON form."""
        return json.dumps(self.to_dict(), indent=indent)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MLPredictionReport":
        """Reconstruct an MLPredictionReport from a dict produced by to_dict."""
        return cls(
            model_used=data["model_used"],
            objective_function=data["objective_function"],
            candidate_predictions=[
                dict(p) for p in data.get("candidate_predictions", [])
            ],
            ism_designs=[dict(d) for d in data.get("ism_designs", [])],
            notes=data.get("notes", ""),
        )

    @classmethod
    def from_json(cls, s: str) -> "MLPredictionReport":
        """Inverse of ``to_json``."""
        return cls.from_dict(json.loads(s))


def _normalize_for_json(value: Any) -> Any:
    """
    Recursively coerce common non-JSON-native types to JSON-friendly forms.

    Handles tuples (→ lists), Path objects (→ str), enums (→ value), and
    nested dicts/lists. Used by ``MLPredictionReport.to_dict`` and
    ``InterpretationReport.to_dict`` to flatten arbitrary tool outputs
    (FIMO matches, off-target lists, etc.) before JSON serialization.
    """
    if isinstance(value, dict):
        return {k: _normalize_for_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalize_for_json(v) for v in value]
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    return value


import math


def make_per_sequence_entry(
    sequence_id: str,
    source: str,                      # "endogenous" | "ism"
    target_mean: float,
    background_mean: float,
    motifs: Optional[List[Dict[str, Any]]] = None,
    tfs: Optional[List[str]] = None,
    tf_roles: Optional[List[Dict[str, Any]]] = None,
    off_target_celltypes: Optional[List[str]] = None,
    ratio_epsilon: float = 0.1,
    sequence: str = "",
) -> Dict[str, Any]:
    """Build one ``InterpretationReport.per_sequence`` entry with first-class
    profile fields so Step 3 produces a uniform, schematized profile for BOTH
    endogenous candidates and ISM designs (not ad-hoc keys on one sequence).

    ``sequence`` is the second copy of the same missing-bases defect that
    ``MLPredictionReport.candidate_predictions`` had: this is the builder
    ``AgenticCREAgent._build_candidate_union`` actually reads (it prefers
    ``InterpretationReport.per_sequence`` over the ML-report streams), and
    the one that feeds ``final_sequences.fasta``. Callers should pass the
    scored window; it defaults to "" for backward compatibility with
    existing call sites."""
    offs = off_target_celltypes or []
    return {
        "sequence_id": sequence_id,
        "source": source,
        "sequence": sequence,
        "motifs": motifs or [],
        "tfs": tfs or [],
        "tf_roles": tf_roles or [],
        "target_mean": float(target_mean),
        "background_mean": float(background_mean),
        "log_gap": math.log(target_mean + ratio_epsilon) - math.log(background_mean + ratio_epsilon),
        "off_target_flag": bool(offs),
        "off_target_celltypes": offs,
    }


@dataclass
class InterpretationReport:
    """
    Output of the comp-biologist sub-agent (D-4).

    Persisted to ``${SESSION_DIR}/interpretation_report.json``.

    Carries the motif/TF analysis of each ML-designed sequence plus the
    revise-loop signal: when ``has_blocking_issues`` is True, the
    orchestrator re-delegates to the ML scientist with the issues
    annotated and increments ``MasterReport.revise_history`` (capped at
    2 revisions per D-4).

    Args:
        per_sequence: Per-design interpretation. Build entries via
            ``make_per_sequence_entry`` so the schema is uniform across
            BOTH endogenous candidates and ISM designs. Each entry has
            shape::

                {
                    "sequence_id": str,
                    "source": str,                   # "endogenous" | "ism"
                    "sequence": str,                 # the interpreted window
                    "motifs": List[Dict],            # FIMO matches
                    "tfs": List[str],                # detected TF names
                    "tf_roles": List[Dict],          # classify_tfs output
                    "target_mean": float,            # re-scored target activity
                    "background_mean": float,        # re-scored background activity
                    "log_gap": float,                # log(T+eps) - log(B+eps)
                    "off_target_flag": bool,
                    "off_target_celltypes": List[str],
                }

        naturalness_per_sequence: Polygraph naturalness score per
            sequence (sequence_id → float).
        has_blocking_issues: Single bool the orchestrator reads to
            decide whether to revise. True iff at least one entry in
            ``blocking_issues`` is severity HIGH AND ``redesign_can_fix``
            is true on that entry. Both conjuncts are required: this
            docstring previously stated the severity half alone, which
            contradicted the deterministic-gate rule in
            ``COMP_BIOLOGIST_AGENT_PROMPT`` that the same sub-agent is
            told to follow. Neither field comes from a tool return —
            ``severity`` is derived from the Step 3 per-celltype
            re-score against the run's declared specificity tolerance,
            ``redesign_can_fix`` from the four-reason rule in Step 5.
        blocking_issues: Structured list when ``has_blocking_issues``
            is True. Each entry has shape::

                {
                    "type": str,         # the vocabulary below
                    "sequence_id": str,
                    "description": str,
                    "severity": str,     # "HIGH" | "MEDIUM" | "LOW"
                    "redesign_can_fix": bool,          # default True
                    "redesign_can_fix_reason": str,    # only when False
                }

            ``type`` is one of ``expression_too_weak``,
            ``off_target_dominant``, ``ood_outlier``,
            ``missing_driver_motifs``, ``synthesis_constraint``,
            ``model_resolution_uniform`` — the vocabulary the
            comp-biologist prompt enumerates. ``redesign_can_fix_reason``
            is one of ``model_resolution_uniform``,
            ``adjacent_lineage_ceiling``, ``revise_cap_reached``,
            ``objective_does_not_require_it``.

        notes: Free-form caveats.

    The schemas of the inner dicts are intentionally documented (not
    enforced) — comp-biologist tools (``fimo_scan``, ``classify_tfs``,
    ``polygraph``, etc.) evolve independently and dropping a key
    shouldn't break the schema round-trip.
    """

    per_sequence: List[Dict[str, Any]] = field(default_factory=list)
    naturalness_per_sequence: Dict[str, float] = field(default_factory=dict)
    has_blocking_issues: bool = False
    blocking_issues: List[Dict[str, Any]] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable dict representation."""
        return {
            "per_sequence": [_normalize_for_json(s) for s in self.per_sequence],
            "naturalness_per_sequence": dict(self.naturalness_per_sequence),
            "has_blocking_issues": self.has_blocking_issues,
            "blocking_issues": [
                _normalize_for_json(i) for i in self.blocking_issues
            ],
            "notes": self.notes,
        }

    def to_json(self, indent: int = 2) -> str:
        """Pretty-printed JSON form."""
        return json.dumps(self.to_dict(), indent=indent)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "InterpretationReport":
        """Reconstruct an InterpretationReport from a dict."""
        return cls(
            per_sequence=[dict(s) for s in data.get("per_sequence", [])],
            naturalness_per_sequence=dict(
                data.get("naturalness_per_sequence", {})
            ),
            has_blocking_issues=bool(data.get("has_blocking_issues", False)),
            blocking_issues=[dict(i) for i in data.get("blocking_issues", [])],
            notes=data.get("notes", ""),
        )

    @classmethod
    def from_json(cls, s: str) -> "InterpretationReport":
        """Inverse of ``to_json``."""
        return cls.from_dict(json.loads(s))


@dataclass
class MasterReport:
    """
    Top-level orchestrator output for a role-based design session
    (D-4, D-5).

    Persisted to ``${SESSION_DIR}/master_report.json``. Assembled by the
    orchestrator after reading each sub-agent's per-role report from
    disk; the user-facing markdown summary lands in
    ``master_report.md`` alongside.

    Args:
        user_goal: The user's original prompt / goal statement.
        clarifications: Answers to the 4-question clarification block
            (organism, celltype + timepoint, locus, objective).
            Mapping of question_id → answer string. May be empty when
            the orchestrator was launched with ``clarify_at_start=False``.
        biologist: BiologistReport (None when the biologist agent was
            skipped — e.g. user supplied candidates directly).
        ml: MLPredictionReport (None when no ML run was requested,
            e.g. analysis-only sessions).
        interpretation: InterpretationReport (None when comp-biologist
            was skipped).
        revise_history: Per D-4, capped at 2 entries. Each entry::

                {
                    "round": int,                      # 1 or 2
                    "trigger_issues": List[str],       # blocking issue types
                    "delta_summary": str,              # what changed in the revision
                }

            Empty list on the happy path; populated only when
            ``InterpretationReport.has_blocking_issues`` triggered a
            revise.
        summary_markdown: User-facing summary persisted as
            ``master_report.md``.
        audit_json: Full machine-readable trace for downstream tools
            (manuscript figure generators, eval harness, etc.).
        master_report_schema_version: Version hook for future schema
            evolution. Bump when adding required fields.
    """

    user_goal: str
    clarifications: Dict[str, str] = field(default_factory=dict)
    biologist: Optional[BiologistReport] = None
    ml: Optional[MLPredictionReport] = None
    interpretation: Optional[InterpretationReport] = None
    revise_history: List[Dict[str, Any]] = field(default_factory=list)
    summary_markdown: str = ""
    audit_json: Dict[str, Any] = field(default_factory=dict)
    pareto_front: List[Dict[str, Any]] = field(default_factory=list)
    ranked_candidates: List[Dict[str, Any]] = field(default_factory=list)
    final_picks: List[Dict[str, Any]] = field(default_factory=list)
    master_report_schema_version: str = "1.1"

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable dict representation."""
        return {
            "user_goal": self.user_goal,
            "clarifications": dict(self.clarifications),
            "biologist": self.biologist.to_dict() if self.biologist else None,
            "ml": self.ml.to_dict() if self.ml else None,
            "interpretation": (
                self.interpretation.to_dict() if self.interpretation else None
            ),
            "revise_history": [
                _normalize_for_json(r) for r in self.revise_history
            ],
            "summary_markdown": self.summary_markdown,
            "pareto_front": [_normalize_for_json(r) for r in self.pareto_front],
            "ranked_candidates": [
                _normalize_for_json(r) for r in self.ranked_candidates
            ],
            "final_picks": [_normalize_for_json(r) for r in self.final_picks],
            "audit_json": _normalize_for_json(self.audit_json),
            "master_report_schema_version": self.master_report_schema_version,
        }

    def to_json(self, indent: int = 2) -> str:
        """Pretty-printed JSON form."""
        return json.dumps(self.to_dict(), indent=indent)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MasterReport":
        """Reconstruct a MasterReport from a dict produced by to_dict."""
        biologist = (
            BiologistReport.from_dict(data["biologist"])
            if data.get("biologist") is not None
            else None
        )
        ml = (
            MLPredictionReport.from_dict(data["ml"])
            if data.get("ml") is not None
            else None
        )
        interpretation = (
            InterpretationReport.from_dict(data["interpretation"])
            if data.get("interpretation") is not None
            else None
        )
        return cls(
            user_goal=data["user_goal"],
            clarifications=dict(data.get("clarifications", {})),
            biologist=biologist,
            ml=ml,
            interpretation=interpretation,
            revise_history=[dict(r) for r in data.get("revise_history", [])],
            summary_markdown=data.get("summary_markdown", ""),
            pareto_front=[dict(r) for r in data.get("pareto_front", [])],
            ranked_candidates=[
                dict(r) for r in data.get("ranked_candidates", [])
            ],
            final_picks=[dict(r) for r in data.get("final_picks", [])],
            audit_json=dict(data.get("audit_json", {})),
            master_report_schema_version=data.get(
                "master_report_schema_version", "1.0"
            ),
        )

    @classmethod
    def from_json(cls, s: str) -> "MasterReport":
        """Inverse of ``to_json``."""
        return cls.from_dict(json.loads(s))
