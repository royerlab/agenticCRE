"""
AgenticCRE SDK Client - Main Entry Point.

This module provides the primary interface for regulatory element design
using the Claude Agent SDK architecture.

The AgenticCREClient:
1. Accepts natural language design goals
2. Uses Claude to orchestrate specialized subagents
3. Calls tools (Decima, GReLU, Atlas) as needed
4. Returns structured DesignResult with reasoning traces

Enhanced features:
- Pre/Post tool use hooks for observability
- Structured reasoning extraction from Claude's responses
- File-based logging for audit trails
- Automatic methods summary generation for papers

Usage:
    from agenticcre.sdk import AgenticCREClient

    client = AgenticCREClient(organism="zebrafish")
    result = client.design("Design a muscle-specific enhancer at 16hpf")

    print(result.designed_sequence)
    print(result.scores)
    print(result.summary())
    print(result.reasoning.generate_methods_summary())
"""

import json
import re
import uuid
import time
from typing import Any, Callable, Dict, List, Optional, Union
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

# LLM Backend abstraction
from agenticcre.llm import (
    LLMBackend,
    LLMResponse,
    ToolDefinition,
    TextBlock,
    ToolUseBlock,
    create_backend,
    get_backend_from_model,
)

# Local imports
from agenticcre.sdk.agent_definitions import get_all_agents, AgentDefinition
from agenticcre.task_outcome import goal_requests_design
from agenticcre.tool_results import tool_call_error
from agenticcre.sdk.prompts import get_orchestrator_prompt, TOOL_RISK_CLASSIFICATION
from agenticcre.sdk.tools import get_all_tool_schemas, handle_tool_call, get_available_tools
from agenticcre.sdk.result import (
    DesignResult, ToolCallRecord, AgentSession,
    ReasoningStep, ReasoningTrace, AlternativeConsidered,
    DeviationRecord, TaskCategory, Confidence, ErrorCategory,
    SequenceProvenance
)
from agenticcre.sdk.execution import (
    ExecutionRouter,
    ExecutionMode,
    SLURMStatusCallback,
)


# =============================================================================
# TOOL CALL HOOKS
# =============================================================================

@dataclass
class ToolCallHooks:
    """
    Hooks for observability around tool calls.

    These hooks are called before and after every tool execution,
    enabling logging, monitoring, and audit trail generation.

    Attributes:
        pre_tool_use: Called before tool execution
        post_tool_use: Called after tool execution
        on_reasoning_parsed: Called when reasoning block is parsed
        on_deviation_detected: Called when workflow deviation is detected
        on_slurm_status: Called when SLURM job status changes (job_id, status, elapsed_seconds)
    """
    pre_tool_use: Optional[Callable[[str, Dict, Optional[ReasoningStep]], None]] = None
    post_tool_use: Optional[Callable[[str, Dict, bool, float], None]] = None
    on_reasoning_parsed: Optional[Callable[[ReasoningStep], None]] = None
    on_deviation_detected: Optional[Callable[[DeviationRecord], None]] = None
    on_slurm_status: Optional[Callable[[str, str, float], None]] = None

    def trigger_pre_tool_use(
        self,
        tool_name: str,
        tool_input: Dict,
        reasoning_step: Optional[ReasoningStep] = None
    ) -> None:
        """Trigger the pre-tool-use hook."""
        if self.pre_tool_use:
            try:
                self.pre_tool_use(tool_name, tool_input, reasoning_step)
            except Exception as e:
                # Don't let hook failures break the workflow
                pass

    def trigger_post_tool_use(
        self,
        tool_name: str,
        tool_output: Dict,
        success: bool,
        duration: float
    ) -> None:
        """Trigger the post-tool-use hook."""
        if self.post_tool_use:
            try:
                self.post_tool_use(tool_name, tool_output, success, duration)
            except Exception:
                pass

    def trigger_reasoning_parsed(self, step: ReasoningStep) -> None:
        """Trigger the reasoning-parsed hook."""
        if self.on_reasoning_parsed:
            try:
                self.on_reasoning_parsed(step)
            except Exception:
                pass

    def trigger_deviation_detected(self, deviation: DeviationRecord) -> None:
        """Trigger the deviation-detected hook."""
        if self.on_deviation_detected:
            try:
                self.on_deviation_detected(deviation)
            except Exception:
                pass

    def trigger_slurm_status(self, job_id: str, status: str, elapsed_seconds: float) -> None:
        """Trigger the SLURM status hook."""
        if self.on_slurm_status:
            try:
                self.on_slurm_status(job_id, status, elapsed_seconds)
            except Exception:
                pass


# =============================================================================
# REASONING PARSER
# =============================================================================

class ReasoningParser:
    """
    Parser for extracting structured reasoning from Claude's text responses.

    Parses the [REASONING], [TOOL SELECTION], [EXPECTED], and [DEVIATION] blocks
    into structured ReasoningStep objects.
    """

    # Regex patterns for parsing reasoning blocks
    REASONING_PATTERN = re.compile(
        r'\[REASONING\].*?(?=\[TOOL SELECTION\]|\[DEVIATION\]|$)',
        re.DOTALL | re.IGNORECASE
    )
    TOOL_SELECTION_PATTERN = re.compile(
        r'\[TOOL SELECTION\].*?(?=\[EXPECTED\]|\[DEVIATION\]|$)',
        re.DOTALL | re.IGNORECASE
    )
    EXPECTED_PATTERN = re.compile(
        r'\[EXPECTED\].*?(?=\[DEVIATION\]|\[REASONING\]|$)',
        re.DOTALL | re.IGNORECASE
    )
    DEVIATION_PATTERN = re.compile(
        r'\[DEVIATION\].*?(?=\[REASONING\]|\[ERROR ANALYSIS\]|$)',
        re.DOTALL | re.IGNORECASE
    )
    ERROR_PATTERN = re.compile(
        r'\[ERROR ANALYSIS\].*?(?=\[RECOVERY ATTEMPT\]|\[REASONING\]|$)',
        re.DOTALL | re.IGNORECASE
    )

    @classmethod
    def parse_reasoning_block(cls, text: str, step_number: int) -> Optional[ReasoningStep]:
        """
        Parse a reasoning block from Claude's response text.

        Args:
            text: The full text response from Claude
            step_number: The current step number in the workflow

        Returns:
            ReasoningStep if parsing successful, None otherwise
        """
        # Check if there's a reasoning block
        reasoning_match = cls.REASONING_PATTERN.search(text)
        tool_match = cls.TOOL_SELECTION_PATTERN.search(text)

        if not reasoning_match and not tool_match:
            return None

        # Extract task category and specific goal
        task_category = TaskCategory.DESIGN  # default
        specific_goal = ""

        if reasoning_match:
            reasoning_text = reasoning_match.group(0)
            # Parse Task Category
            category_match = re.search(
                r'Task Category:\s*(DESIGN|ANALYSIS|VALIDATION|DISCOVERY|EXPLORATION)',
                reasoning_text, re.IGNORECASE
            )
            if category_match:
                task_category = TaskCategory(category_match.group(1).upper())

            # Parse Specific Goal
            goal_match = re.search(
                r'Specific Goal:\s*(.+?)(?:\n|$)',
                reasoning_text, re.IGNORECASE
            )
            if goal_match:
                specific_goal = goal_match.group(1).strip()

        # Extract tool selection details
        chosen_tool = ""
        tool_rationale = ""
        alternatives = []
        confidence = Confidence.MEDIUM

        if tool_match:
            tool_text = tool_match.group(0)

            # Parse Chosen Tool
            tool_name_match = re.search(
                r'Chosen Tool:\s*(\w+)',
                tool_text, re.IGNORECASE
            )
            if tool_name_match:
                chosen_tool = tool_name_match.group(1)

            # Parse Why This Tool
            why_match = re.search(
                r'Why This Tool:\s*(.+?)(?:\nAlternatives|$)',
                tool_text, re.DOTALL | re.IGNORECASE
            )
            if why_match:
                tool_rationale = why_match.group(1).strip()

            # Parse Alternatives Considered
            alt_section_match = re.search(
                r'Alternatives Considered:\s*(.+?)(?:\nConfidence|$)',
                tool_text, re.DOTALL | re.IGNORECASE
            )
            if alt_section_match:
                alt_text = alt_section_match.group(1)
                # Parse individual alternatives (format: "- tool_name: reason")
                alt_matches = re.findall(
                    r'-\s*(\w+):\s*(.+?)(?:\n|$)',
                    alt_text
                )
                for alt_name, alt_reason in alt_matches:
                    alternatives.append(AlternativeConsidered(
                        tool_name=alt_name.strip(),
                        reason_not_chosen=alt_reason.strip()
                    ))

            # Parse Confidence
            conf_match = re.search(
                r'Confidence:\s*(HIGH|MEDIUM|LOW)',
                tool_text, re.IGNORECASE
            )
            if conf_match:
                confidence = Confidence(conf_match.group(1).upper())

        # Extract expected section
        success_criteria = ""
        fallback_plan = ""

        expected_match = cls.EXPECTED_PATTERN.search(text)
        if expected_match:
            expected_text = expected_match.group(0)

            criteria_match = re.search(
                r'Success Criteria:\s*(.+?)(?:\nFallback|$)',
                expected_text, re.DOTALL | re.IGNORECASE
            )
            if criteria_match:
                success_criteria = criteria_match.group(1).strip()

            fallback_match = re.search(
                r'Fallback Plan:\s*(.+?)(?:\n\[|$)',
                expected_text, re.DOTALL | re.IGNORECASE
            )
            if fallback_match:
                fallback_plan = fallback_match.group(1).strip()

        # Check for deviation
        is_deviation = False
        deviation = None

        deviation_match = cls.DEVIATION_PATTERN.search(text)
        if deviation_match:
            is_deviation = True
            dev_text = deviation_match.group(0)

            standard_match = re.search(
                r'Standard Workflow Step:\s*(.+?)(?:\nActual|$)',
                dev_text, re.IGNORECASE
            )
            actual_match = re.search(
                r'Actual Action:\s*(.+?)(?:\nJustification|$)',
                dev_text, re.IGNORECASE
            )
            justification_match = re.search(
                r'Justification:\s*(.+?)(?:\nRisk|$)',
                dev_text, re.IGNORECASE
            )
            risk_match = re.search(
                r'Risk Assessment:\s*(.+?)(?:\n\[|$)',
                dev_text, re.DOTALL | re.IGNORECASE
            )

            deviation = DeviationRecord(
                standard_step=standard_match.group(1).strip() if standard_match else "",
                actual_action=actual_match.group(1).strip() if actual_match else "",
                justification=justification_match.group(1).strip() if justification_match else "",
                risk_assessment=risk_match.group(1).strip() if risk_match else "",
            )

        # Only create a step if we have a chosen tool
        if not chosen_tool:
            return None

        return ReasoningStep(
            step_number=step_number,
            task_category=task_category,
            specific_goal=specific_goal,
            chosen_tool=chosen_tool,
            tool_rationale=tool_rationale,
            alternatives_considered=alternatives,
            confidence=confidence,
            success_criteria=success_criteria,
            fallback_plan=fallback_plan,
            is_deviation=is_deviation,
            deviation=deviation,
            outcome="pending",
        )

    @classmethod
    def extract_all_reasoning_blocks(cls, text: str, start_step: int = 1) -> List[ReasoningStep]:
        """
        Extract all reasoning blocks from a text response.

        Args:
            text: The full text response
            start_step: Starting step number

        Returns:
            List of parsed ReasoningStep objects
        """
        steps = []
        step_number = start_step

        # Split by [REASONING] blocks
        parts = re.split(r'(?=\[REASONING\])', text, flags=re.IGNORECASE)

        for part in parts:
            if not part.strip():
                continue
            step = cls.parse_reasoning_block(part, step_number)
            if step:
                steps.append(step)
                step_number += 1

        return steps

    @classmethod
    def parse_tiered(
        cls,
        text: str,
        tool_name: str,
        step_number: int,
        risk_classification: Optional[Dict[str, str]] = None,
    ) -> ReasoningStep:
        """
        Parse reasoning with tier-appropriate expectations.

        HIGH-risk tools: Try structured block parsing first, then scan for
        natural language reasoning (goal, rationale, alternatives).
        MEDIUM-risk tools: Extract tool name + brief rationale from context.
        LOW-risk tools: Create minimal step — no reasoning expected.

        Args:
            text: Text preceding the tool call
            tool_name: Name of the tool being called
            step_number: Sequential step number
            risk_classification: Tool risk mapping (defaults to TOOL_RISK_CLASSIFICATION)

        Returns:
            ReasoningStep with appropriate detail level and risk_tier set
        """
        if risk_classification is None:
            risk_classification = TOOL_RISK_CLASSIFICATION

        risk_tier = risk_classification.get(tool_name, "MEDIUM")

        if risk_tier == "LOW":
            # LOW: minimal step, no reasoning expected
            return ReasoningStep(
                step_number=step_number,
                task_category=TaskCategory.EXPLORATION,
                specific_goal=f"Look up {tool_name}",
                chosen_tool=tool_name,
                tool_rationale="Low-risk lookup",
                confidence=Confidence.HIGH,
                risk_tier="LOW",
            )

        # Try structured block parsing first (works for any tier)
        step = cls.parse_reasoning_block(text, step_number)
        if step and step.chosen_tool == tool_name:
            step.risk_tier = risk_tier
            return step

        if risk_tier == "HIGH":
            # HIGH: scan natural language for reasoning elements
            goal = ""
            rationale = ""
            alternatives = []

            # Look for goal-like sentences near the tool name
            # Use [^.!?\n]{5,} to capture multi-word phrases (not just to next period)
            goal_patterns = [
                rf"I'll use {re.escape(tool_name)} to ([^.!?\n]{{5,}})",
                r"I'll use \w+ to ([^.!?\n]{5,})",
                r"(?:goal|objective|aim)(?:\s*:|\s+is)\s*([^.!?\n]{5,})",
                r"[Tt]argeting ([^.!?\n]{5,})",
            ]
            for pattern in goal_patterns:
                m = re.search(pattern, text, re.IGNORECASE)
                if m:
                    goal = m.group(1).strip()
                    break

            # Look for rationale — capture until sentence end (period + space/newline)
            rationale_patterns = [
                r"[Tt]his is the right tool because (.+?)(?:\.\s|\.\n|$)",
                r"(?:because|since) we (.+?)(?:\.\s|\.\n|$)",
                r"(?:I chose|I'm using|I'll use) \w+ (?:because|since|as) (.+?)(?:\.\s|\.\n|$)",
            ]
            for pattern in rationale_patterns:
                m = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
                if m:
                    rationale = m.group(1).strip()
                    break

            # Look for alternatives mentioned
            alt_patterns = [
                r"(?:instead of|rather than|not using)\s+(\w+)",
                r"(\w+)\s+(?:isn't needed|wouldn't work|not appropriate|is not needed)",
            ]
            for pattern in alt_patterns:
                for m in re.finditer(pattern, text, re.IGNORECASE):
                    alt_name = m.group(1).strip()
                    if alt_name != tool_name and alt_name.lower() not in ("so", "and", "the", "this"):
                        alternatives.append(AlternativeConsidered(
                            tool_name=alt_name,
                            reason_not_chosen="(extracted from natural language)",
                        ))

            return ReasoningStep(
                step_number=step_number,
                task_category=TaskCategory.DESIGN,
                specific_goal=goal or f"Execute {tool_name}",
                chosen_tool=tool_name,
                tool_rationale=rationale or "(reasoning in natural language)",
                alternatives_considered=alternatives,
                confidence=Confidence.MEDIUM,
                risk_tier="HIGH",
            )

        # MEDIUM: extract brief rationale
        rationale = ""
        rationale_patterns = [
            rf"(?:I'll|I will|Let me) (?:use |run |call )?{re.escape(tool_name)}\s+(?:to|for|because)\s+([^.!?\n]{{5,}})",
            r"(?:I'll|I will|Let me) (?:use|run|call|verify|check) (?:the |with )?\w+ (?:to|for) ([^.!?\n]{5,})",
        ]
        for pattern in rationale_patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                rationale = m.group(1).strip()
                break

        return ReasoningStep(
            step_number=step_number,
            task_category=TaskCategory.DESIGN,
            specific_goal=rationale or f"Execute {tool_name}",
            chosen_tool=tool_name,
            tool_rationale=rationale or "(brief rationale not parsed)",
            confidence=Confidence.MEDIUM,
            risk_tier="MEDIUM",
        )


# =============================================================================
# FILE-BASED LOGGING
# =============================================================================

class ReasoningLogger:
    """
    File-based logging for reasoning traces.

    Creates structured log files for audit trails and reproducibility.
    """

    def __init__(self, log_dir: Optional[Path] = None):
        """
        Initialize the reasoning logger.

        Args:
            log_dir: Directory for log files. If None, logging is disabled.
        """
        self.log_dir = Path(log_dir) if log_dir else None
        self.session_dir: Optional[Path] = None
        self.tool_calls_file: Optional[Path] = None

    def start_session(self, session_id: str, goal: str, model: Optional[str] = None) -> None:
        """Start a new logging session."""
        if not self.log_dir:
            return

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.session_dir = self.log_dir / f"session_{timestamp}_{session_id}"
        self.session_dir.mkdir(parents=True, exist_ok=True)

        # Initialize tool calls log file
        self.tool_calls_file = self.session_dir / "tool_calls.jsonl"

        # Write session metadata
        metadata = {
            "session_id": session_id,
            "goal": goal,
            "model": model,
            "start_time": datetime.now().isoformat(),
        }
        with open(self.session_dir / "metadata.json", "w") as f:
            json.dump(metadata, f, indent=2)

    def log_tool_call(
        self,
        tool_name: str,
        tool_input: Dict,
        tool_output: Dict,
        success: bool,
        duration: float,
        reasoning_step: Optional[ReasoningStep] = None
    ) -> None:
        """Log a tool call to the JSONL file."""
        if not self.tool_calls_file:
            return

        record = {
            "timestamp": datetime.now().isoformat(),
            "tool_name": tool_name,
            "tool_input": tool_input,
            "tool_output": tool_output,
            "success": success,
            "duration_ms": duration * 1000,
            "reasoning": reasoning_step.to_dict() if reasoning_step else None,
        }

        with open(self.tool_calls_file, "a") as f:
            f.write(json.dumps(record) + "\n")

    def save_reasoning_trace(self, trace: ReasoningTrace) -> None:
        """Save the complete reasoning trace."""
        if not self.session_dir:
            return

        # Save JSON trace
        trace.save(self.session_dir / "reasoning_trace.json")

        # Save markdown transcript
        with open(self.session_dir / "transcript.md", "w") as f:
            f.write(trace.to_transcript_markdown())

        # Save methods summary
        with open(self.session_dir / "methods_summary.md", "w") as f:
            f.write("# Methods Summary\n\n")
            f.write(trace.generate_methods_summary())

    def end_session(self, result: DesignResult) -> None:
        """End the logging session."""
        if not self.session_dir:
            return

        # Update metadata with end time
        metadata_file = self.session_dir / "metadata.json"
        if metadata_file.exists():
            with open(metadata_file) as f:
                metadata = json.load(f)
            metadata["end_time"] = datetime.now().isoformat()
            metadata["status"] = result.status
            metadata["success"] = result.success
            with open(metadata_file, "w") as f:
                json.dump(metadata, f, indent=2)

        # Save result summary
        with open(self.session_dir / "result_summary.txt", "w") as f:
            f.write(result.summary())


class AgenticCREClient:
    """
    Main SDK client for regulatory element design.

    This is the new entry point that uses Claude for orchestration with
    tool calling for Decima/GReLU/Atlas integration.

    Enhanced features:
    - Structured reasoning capture before each tool call
    - Pre/Post tool use hooks for observability
    - File-based logging for audit trails
    - Automatic methods summary generation

    Example:
        >>> client = AgenticCREClient(organism="zebrafish")
        >>> result = client.design("Design muscle enhancer at 16hpf")
        >>> print(result.designed_sequence)
        >>> print(result.specificity_score)
        >>> print(result.reasoning.generate_methods_summary())

    Attributes:
        organism: Target organism (zebrafish, human, mouse)
        model: Claude model to use
        verbose: Print progress during execution
        hooks: Tool call hooks for observability
        log_dir: Directory for reasoning logs (None to disable)
    """

    def __init__(
        self,
        organism: str = "zebrafish",
        model: str = "claude-opus-4-6",
        provider: Optional[str] = None,
        backend: Optional[LLMBackend] = None,
        verbose: bool = True,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        hooks: Optional[ToolCallHooks] = None,
        log_dir: Optional[Path] = None,
        api_timeout: float = 600.0,  # 10 minutes default
        execution_mode: str = "auto",  # auto, slurm, direct
        slurm_output_dir: Optional[Path] = None,
        slurm_poll_interval: float = 30.0,
    ):
        """
        Initialize the AgenticCRE client.

        Args:
            organism: Target organism (zebrafish, human, mouse)
            model: Model identifier (default: claude-opus-4-6)
            provider: LLM provider ("claude", "openai", "ollama"). If not specified,
                auto-detected from model name.
            backend: Optional pre-configured LLMBackend instance. If provided,
                overrides model and provider parameters. Useful for testing.
            verbose: Print progress messages
            max_tokens: Maximum tokens per response
            temperature: Sampling temperature
            hooks: Optional ToolCallHooks for observability
            log_dir: Optional directory for reasoning logs
            api_timeout: Timeout for API calls in seconds (default: 600s = 10 min)
            execution_mode: How to run GPU tools: "auto" (detect environment),
                           "slurm" (always offload), "direct" (always local)
            slurm_output_dir: Directory for SLURM job files
            slurm_poll_interval: How often to poll SLURM job status (seconds)

        Examples:
            # Default (Claude)
            client = AgenticCREClient(organism="zebrafish")

            # Explicit provider
            client = AgenticCREClient(
                organism="zebrafish",
                provider="openai",
                model="gpt-4-turbo",
            )

            # Local Ollama
            client = AgenticCREClient(
                organism="zebrafish",
                provider="ollama",
                model="llama3.1:70b",
            )

            # Injected backend (for testing)
            client = AgenticCREClient(
                organism="zebrafish",
                backend=my_mock_backend,
            )
        """
        self.organism = organism
        self.model = model
        self.provider = provider
        self.verbose = verbose
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.api_timeout = api_timeout
        self.hooks = hooks or ToolCallHooks()
        self.logger = ReasoningLogger(log_dir)
        self.execution_mode = execution_mode

        # Initialize LLM backend
        if backend is not None:
            # Use injected backend (for testing or custom configurations)
            self._backend = backend
            self.model = backend.model
        elif provider is not None:
            # Explicit provider specified
            self._backend = create_backend(
                provider=provider,
                model=model,
                timeout=api_timeout,
            )
        else:
            # Auto-detect from model name
            self._backend = get_backend_from_model(
                model=model,
                timeout=api_timeout,
            )

        # Get available tools and convert to ToolDefinition format
        self._tool_schemas = get_all_tool_schemas()  # Keep raw schemas for reference
        self._available_tools = get_available_tools()
        self._tool_definitions = self._convert_tool_schemas_to_definitions()

        # Create SLURM status callback that routes to hooks
        slurm_callback = SLURMStatusCallback(
            on_submitted=self._on_slurm_submitted,
            on_running=self._on_slurm_running,
            on_completed=self._on_slurm_completed,
        )

        # Initialize ExecutionRouter for SLURM offloading
        self._execution_router = ExecutionRouter(
            mode=ExecutionMode(execution_mode),
            output_dir=slurm_output_dir,
            poll_interval=slurm_poll_interval,
            status_callback=slurm_callback,
            verbose=verbose,
        )

        # Build system prompt (now includes reasoning requirements)
        self._system_prompt = get_orchestrator_prompt(
            organism=organism,
            available_tools=self._available_tools,
            include_reasoning_requirements=True,
            include_decision_tree=True,
            include_deviation_guardrails=True,
            include_error_recovery=True,
        )

        if self.verbose:
            print(f"AgenticCREClient initialized")
            print(f"  Organism: {organism}")
            print(f"  LLM Backend: {self._backend.name}")
            print(f"  Model: {self._backend.model}")
            print(f"  API timeout: {api_timeout}s")
            print(f"  Execution mode: {execution_mode}")
            print(f"  Node type: {self._execution_router._node_type.value}")
            print(f"  SLURM available: {self._execution_router._slurm_available}")
            print(f"  Available tools: {', '.join(self._available_tools)}")
            print(f"  Reasoning logging: {'enabled' if log_dir else 'disabled'}")

    # =========================================================================
    # SLURM Status Callbacks
    # =========================================================================

    def _on_slurm_submitted(self, job_id: str, tool_name: str) -> None:
        """Called when a SLURM job is submitted."""
        if self.verbose:
            print(f"  [SLURM] Job {job_id} submitted for {tool_name}")
        self.hooks.trigger_slurm_status(job_id, "submitted", 0.0)

    def _on_slurm_running(self, job_id: str, status: str, elapsed: float) -> None:
        """Called when a SLURM job status is updated."""
        if self.verbose:
            mins = int(elapsed // 60)
            secs = int(elapsed % 60)
            print(f"  [SLURM] Job {job_id}: {status} ({mins}m {secs}s)")
        self.hooks.trigger_slurm_status(job_id, status, elapsed)

    def _on_slurm_completed(self, job_id: str, success: bool, elapsed: float) -> None:
        """Called when a SLURM job completes."""
        status = "completed" if success else "failed"
        if self.verbose:
            mins = int(elapsed // 60)
            secs = int(elapsed % 60)
            emoji = "✓" if success else "✗"
            print(f"  [SLURM] Job {job_id}: {emoji} {status} ({mins}m {secs}s)")
        self.hooks.trigger_slurm_status(job_id, status, elapsed)

    def _convert_tool_schemas_to_definitions(self) -> List[ToolDefinition]:
        """
        Convert raw tool schemas to ToolDefinition objects.

        The raw schemas from get_all_tool_schemas() are in Claude format.
        We convert them to ToolDefinition for backend-agnostic use.

        Returns:
            List of ToolDefinition objects
        """
        definitions = []
        for schema in self._tool_schemas:
            definitions.append(ToolDefinition(
                name=schema["name"],
                description=schema.get("description", ""),
                parameters=schema.get("input_schema", {}),
            ))
        return definitions

    def _execute_tool(self, tool_name: str, tool_input: Dict) -> Dict[str, Any]:
        """
        Execute a tool, routing through ExecutionRouter for potential SLURM offloading.

        Args:
            tool_name: Name of the tool to execute
            tool_input: Input parameters for the tool

        Returns:
            Tool execution result
        """
        return self._execution_router.execute(
            tool_name=tool_name,
            tool_input=tool_input,
            direct_handler=handle_tool_call,
        )

    def design(
        self,
        goal: str,
        max_turns: int = 20,
        return_session: bool = False,
    ) -> Union[DesignResult, AgentSession]:
        """
        Design a regulatory element from a natural language goal.

        This is the main entry point for design workflows. The method:
        1. Sends the goal to Claude with the orchestrator prompt
        2. Parses reasoning blocks from Claude's responses
        3. Processes tool calls with pre/post hooks
        4. Captures full reasoning trace for transparency
        5. Returns structured DesignResult with reasoning

        Args:
            goal: Natural language design goal
                  (e.g., "Design a muscle-specific enhancer at 16hpf")
            max_turns: Maximum conversation turns (safety limit)
            return_session: If True, return full AgentSession instead of DesignResult

        Returns:
            DesignResult with designed sequence, scores, and reasoning trace
            (or AgentSession if return_session=True)

        Example:
            >>> result = client.design(
            ...     "Design a myotome enhancer at 16hpf with high specificity, "
            ...     "avoiding brain and heart expression"
            ... )
            >>> print(f"Sequence: {result.designed_sequence}")
            >>> print(f"Specificity: {result.specificity_score:.4f}")
            >>> print(result.reasoning.generate_methods_summary())
        """
        # Initialize session tracking
        session = AgentSession(
            session_id=str(uuid.uuid4())[:8],
            goal=goal,
            organism=self.organism,
            model=self.model,
        )

        # Initialize reasoning trace
        reasoning_trace = ReasoningTrace(
            session_id=session.session_id,
            goal=goal,
            metadata={
                "organism": self.organism,
                "model": self.model,
            }
        )

        # Start logging session
        self.logger.start_session(session.session_id, goal, model=self.model)

        if self.verbose:
            print("\n" + "=" * 70)
            print("AGENTICCRE DESIGN SESSION")
            print("=" * 70)
            print(f"Goal: {goal}")
            print(f"Session ID: {session.session_id}")
            print()

        # Initialize conversation
        messages = [{"role": "user", "content": goal}]
        session.add_turn("user", goal)

        # Result tracking
        result = DesignResult(
            metadata={
                "session_id": session.session_id,
                "goal": goal,
                "organism": self.organism,
                "model": self.model,
            }
        )

        # Track step number for reasoning
        step_number = 1

        # Conversation loop
        turn = 0
        while turn < max_turns:
            turn += 1

            if self.verbose:
                print(f"[Turn {turn}/{max_turns}]")

            # Call LLM backend
            response: LLMResponse = self._backend.chat(
                messages=messages,
                system=self._system_prompt,
                tools=self._tool_definitions,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
            )

            # Track token usage
            session.total_tokens += response.usage.total_tokens

            # Process response using unified types
            assistant_content = []
            tool_use_blocks: List[ToolUseBlock] = []
            current_text = ""

            for block in response.content:
                if isinstance(block, TextBlock):
                    assistant_content.append({"type": "text", "text": block.text})
                    result.reasoning_trace.append(block.text)
                    current_text += block.text

                    if self.verbose:
                        # Print full reasoning text (not truncated)
                        print(f"  Assistant:\n{block.text}\n")

                elif isinstance(block, ToolUseBlock):
                    tool_use_blocks.append(block)
                    assistant_content.append({
                        "type": "tool_use",
                        "id": block.id,
                        "name": block.name,
                        "input": block.input,
                    })

                    if self.verbose:
                        print(f"  Tool call: {block.name}")

            # Parse reasoning from the text before tool calls
            parsed_steps = ReasoningParser.extract_all_reasoning_blocks(
                current_text, step_number
            )

            # Add assistant message to conversation
            messages.append({"role": "assistant", "content": assistant_content})
            session.add_turn("assistant", assistant_content)

            # Check if we're done (no tool calls and stop reason is end_turn)
            if response.stop_reason == "end_turn" and not tool_use_blocks:
                if self.verbose:
                    print("  [Design complete]")
                break

            # Process tool calls
            if tool_use_blocks:
                tool_results = []

                for i, tool_block in enumerate(tool_use_blocks):
                    tool_name = tool_block.name
                    tool_input = tool_block.input

                    # Find or create corresponding reasoning step
                    # Use pop() so each parsed block is consumed once — prevents
                    # double-matching when Claude calls the same tool twice or
                    # emits separate [REASONING] blocks for parallel tool calls.
                    reasoning_step = None
                    for j, step in enumerate(parsed_steps):
                        if step.chosen_tool == tool_name:
                            reasoning_step = parsed_steps.pop(j)
                            break

                    # If no structured block found, use tiered parsing
                    # For LOW-risk tools this is the expected path (no reasoning needed).
                    # For HIGH-risk tools it extracts natural language reasoning.
                    if not reasoning_step:
                        reasoning_step = ReasoningParser.parse_tiered(
                            current_text, tool_name, step_number,
                        )
                    else:
                        # Set risk_tier on structured-block steps too
                        reasoning_step.risk_tier = TOOL_RISK_CLASSIFICATION.get(
                            tool_name, "MEDIUM"
                        )

                    # Trigger pre-tool-use hook
                    self.hooks.trigger_pre_tool_use(tool_name, tool_input, reasoning_step)

                    # Trigger deviation hook if applicable
                    if reasoning_step.is_deviation and reasoning_step.deviation:
                        self.hooks.trigger_deviation_detected(reasoning_step.deviation)

                    if self.verbose:
                        print(f"  Executing: {tool_name}...")
                        if reasoning_step.confidence != Confidence.MEDIUM:
                            print(f"    Confidence: {reasoning_step.confidence.value}")

                    # Execute tool with timing (routes through ExecutionRouter for SLURM)
                    start_time = time.time()
                    try:
                        tool_output = self._execute_tool(tool_name, tool_input)
                        success = tool_call_error({"tool_output": tool_output}) is None
                        duration = time.time() - start_time

                        # Update reasoning step outcome
                        reasoning_step.outcome = "success" if success else "failure"
                        if not success:
                            reasoning_step.outcome_details = tool_output.get("error", "Unknown error")

                        # Record tool call
                        record = ToolCallRecord(
                            tool_name=tool_name,
                            tool_input=tool_input,
                            tool_output=tool_output,
                            success=success,
                            error=tool_output.get("error") if not success else None,
                            duration_ms=duration * 1000,
                        )
                        session.add_tool_call(record)
                        result.tool_calls.append(record.__dict__)

                        # Log tool call
                        self.logger.log_tool_call(
                            tool_name, tool_input, tool_output,
                            success, duration, reasoning_step
                        )

                        # Extract key results
                        self._extract_results(tool_name, tool_output, result)

                        # Trigger post-tool-use hook
                        self.hooks.trigger_post_tool_use(tool_name, tool_output, success, duration)

                        if self.verbose:
                            if success:
                                print(f"    ✓ Success ({duration*1000:.0f}ms)")
                            else:
                                print(f"    ✗ Error: {tool_output.get('error')}")

                    except Exception as e:
                        duration = time.time() - start_time
                        tool_output = {"error": str(e)}
                        reasoning_step.outcome = "failure"
                        reasoning_step.outcome_details = str(e)

                        self.hooks.trigger_post_tool_use(tool_name, tool_output, False, duration)

                        if self.verbose:
                            print(f"    ✗ Exception: {e}")

                    # Add reasoning step to trace
                    reasoning_trace.add_step(reasoning_step)
                    self.hooks.trigger_reasoning_parsed(reasoning_step)
                    step_number += 1

                    # Format result for API
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": tool_block.id,
                        "content": json.dumps(tool_output),
                    })

                # Add tool results to conversation
                messages.append({"role": "user", "content": tool_results})
                session.add_turn("tool", tool_results)

        # Finalize reasoning trace
        reasoning_trace.complete()
        result.reasoning = reasoning_trace

        # Finalize result status
        self._finalize_result_status(result)
        reasoning_trace.metadata["task_outcome"] = {
            "status": result.status, "success": result.success,
            "error_message": result.error_message,
            "task_intent": result.metadata.get("task_intent"),
        }

        # Save reasoning trace to log files
        self.logger.save_reasoning_trace(reasoning_trace)
        self.logger.end_session(result)

        session.complete(result)

        if self.verbose:
            print()
            print(result.summary())
            if reasoning_trace.steps:
                print()
                print(reasoning_trace.summary())

        return session if return_session else result

    @staticmethod
    def _finalize_result_status(result: DesignResult) -> None:
        """Decide the status a finished legacy-client run earns.

        Split out of ``design()`` so the decision can be read and tested
        on its own.

        A run reports a design only when it holds a sequence a tool
        returned. The test used to be
        ``result.designed_sequence is not None``, which let an empty
        string out of a tool output through as ``status="designed"``,
        ``success=True`` while ``sequence_provenance`` stayed "unknown".
        ``set_designed_sequence`` resets the provenance on a falsy
        sequence, so reading the provenance here also covers a caller
        that set ``designed_sequence`` directly.
        ``AgenticCREAgent._record_design_outcome`` applies the same two
        conditions, so the two orchestrators now agree.

        Args:
            result: The result to stamp. Modified in place.
        """
        # Check if this was a design task (decima_optimize or similar was called)
        design_tools = {'decima_optimize', 'similarity_optimize', 'multi_init_optimize'}
        optimization_called = any(
            tc.get('tool_name') in design_tools for tc in result.tool_calls
        )
        has_errors = any(
            not tc.get('success', True) or tool_call_error(tc) is not None
            for tc in result.tool_calls
        )
        explicit_task = result.metadata.get("requested_task")
        requested = (explicit_task == "design" if explicit_task is not None
                     else goal_requests_design(result.metadata.get("goal", "")) or optimization_called)
        result.metadata["task_intent"] = "design" if requested else "analysis"

        if result.metadata.get("user_declined_plan"):
            result.status = "declined"
            result.success = False
            result.error_message = "User declined the design plan"
        elif result.designed_sequence and result.sequence_is_tool_derived:
            # Sequence was designed successfully
            result.status = "designed"
            result.success = True
        elif optimization_called and has_errors:
            # Optimization was attempted but failed
            result.status = "failed"
            result.success = False
            if not result.error_message:
                result.error_message = "Optimization failed"
        elif optimization_called:
            # Optimization was called but no sequence returned (shouldn't happen)
            result.status = "failed"
            result.success = False
            if not result.error_message:
                result.error_message = "Optimization completed but no sequence returned"
        elif requested and has_errors:
            result.status = "failed"
            result.success = False
            if not result.error_message:
                last = next((tc for tc in reversed(result.tool_calls)
                             if not tc.get("success", True) or tool_call_error(tc)), {})
                result.error_message = tool_call_error(last) or last.get("error") or "Requested design tool failed"
        elif requested:
            result.status = "incomplete"
            result.success = False
            result.error_message = result.error_message or "Requested design ended without a tool-derived sequence"
        elif len(result.tool_calls) > 0 and not has_errors:
            # Analysis task completed successfully (no design expected)
            result.status = "completed"
            result.success = True
        elif has_errors:
            # Task had errors
            result.status = "error"
            result.success = False
            if not result.error_message:
                result.error_message = "Task encountered errors"
        else:
            # No tools were called
            result.status = "completed"
            result.success = True

    def _extract_results(
        self,
        tool_name: str,
        tool_output: Dict[str, Any],
        result: DesignResult
    ):
        """Extract key results from tool output into DesignResult."""
        if "error" in tool_output:
            return

        if tool_name == "decima_optimize":
            result.set_designed_sequence(
                tool_output.get("best_sequence"), SequenceProvenance.TOOL
            )
            result.target_celltype = tool_output.get("target_celltype")
            result.timepoint = tool_output.get("timepoint")
            result.scores.update({
                "specificity": tool_output.get("best_score", 0),
                "start_score": tool_output.get("start_score", 0),
                "improvement": tool_output.get("improvement", 0),
                "target_mean": tool_output.get("target_mean", 0),
                "background_mean": tool_output.get("background_mean", 0),
            })

        elif tool_name == "similarity_optimize":
            # Similarity-weighted optimization
            result.set_designed_sequence(
                tool_output.get("best_sequence"), SequenceProvenance.TOOL
            )
            result.target_celltype = tool_output.get("target_celltype")
            result.timepoint = tool_output.get("timepoint")
            result.scores.update({
                "specificity": tool_output.get("best_score", 0),
                "start_score": tool_output.get("start_score", 0),
                "improvement": tool_output.get("improvement", 0),
                "sequence_similarity": tool_output.get("similarity", 0),
            })
            result.metadata["optimization_method"] = "similarity_weighted"

        elif tool_name == "multi_init_optimize":
            # Multi-initialization optimization
            result.set_designed_sequence(
                tool_output.get("best_sequence"), SequenceProvenance.TOOL
            )
            result.target_celltype = tool_output.get("target_celltype")
            result.timepoint = tool_output.get("timepoint")
            result.scores.update({
                "specificity": tool_output.get("best_score", 0),
            })
            result.metadata["optimization_method"] = "multi_init"
            result.metadata["n_initializations"] = tool_output.get("n_initializations", 0)
            result.metadata["best_init_index"] = tool_output.get("best_init_index")

        elif tool_name == "decima_filter_tasks":
            result.metadata["target_task_count"] = tool_output.get("target_count")
            result.metadata["background_task_count"] = tool_output.get("background_count")

        elif tool_name == "decima_predict":
            # Store latest prediction stats
            result.metadata["last_prediction"] = {
                "mean": tool_output.get("mean"),
                "max": tool_output.get("max"),
                "min": tool_output.get("min"),
            }

        elif tool_name == "jaspar_scan":
            # Store motif analysis results
            result.metadata["jaspar_motifs"] = tool_output.get("motifs", [])
            result.metadata["n_motifs_found"] = tool_output.get("n_motifs", 0)

        elif tool_name == "polygraph_score":
            # Store naturalness scores
            scores = tool_output.get("scores", [])
            if scores:
                result.scores["naturalness"] = scores[0].get("naturalness", 0)
            result.metadata["polygraph_scores"] = scores

        elif tool_name == "validate_motifs":
            # Store validation results
            result.metadata["validated_motifs"] = tool_output.get("validated_motifs", [])
            result.metadata["unexpected_motifs"] = tool_output.get("unexpected_motifs", [])
            result.metadata["missing_expected"] = tool_output.get("missing_expected", [])

    def predict(
        self,
        sequence: str,
        cargo_seq: Optional[str] = None,
        timepoint: Optional[str] = None,
        target_celltype: Optional[Union[str, List[str]]] = None,
    ) -> Dict[str, Any]:
        """
        Directly predict activity for a sequence (bypasses agent).

        This is a convenience method for quick predictions without
        going through the full agent workflow.

        An argument left as None is OMITTED from the tool payload rather than
        forwarded. That matters for cargo_seq: ``decima_predict`` reads its own
        ``EBFP_CARGO_SEQ`` default as the sentinel for "no explicit cargo", and
        any other value -- an empty string included -- drops the minimal
        promoter and scores the legacy bare element instead of the realistic
        reporter. This method used to default cargo_seq to "" and forward it,
        so every prediction made here scored a construct no other entry point
        scores, and the scores were not comparable (issue #458).

        Args:
            sequence: DNA sequence to predict
            cargo_seq: Cargo sequence. Omit it for the default realistic
                      reporter scaffold. Pass "" to ask for the legacy
                      bare-element placement on purpose.
            timepoint: Developmental stage for the target-vs-background split.
                      Omit it to take the configured checkpoint's default.
            target_celltype: Target cell type, or a list of them. When given,
                      the result carries target_mean / background_mean /
                      log_gap alongside the whole-panel aggregates.

        Returns:
            Prediction results dict
        """
        tool_input: Dict[str, Any] = {"sequence": sequence}
        if cargo_seq is not None:
            tool_input["cargo_seq"] = cargo_seq
        if timepoint is not None:
            tool_input["timepoint"] = timepoint
        if target_celltype is not None:
            tool_input["target_celltype"] = target_celltype
        return self._execute_tool("decima_predict", tool_input)

    def optimize(
        self,
        start_sequence: str,
        target_celltype: str,
        timepoint: str = "16hpf",
        max_iterations: int = 50,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Directly optimize a sequence (bypasses agent).

        This is a convenience method for running optimization without
        going through the full agent workflow.

        Args:
            start_sequence: Starting DNA sequence
            target_celltype: Target cell type
            timepoint: Developmental timepoint
            max_iterations: Maximum optimization rounds
            **kwargs: Additional arguments passed to decima_optimize

        Returns:
            Optimization results dict
        """
        return self._execute_tool("decima_optimize", {
            "start_sequence": start_sequence,
            "target_celltype": target_celltype,
            "timepoint": timepoint,
            "max_iterations": max_iterations,
            **kwargs,
        })

    def list_celltypes_result(self, timepoint: str = "16hpf") -> Dict[str, Any]:
        """The raw ``decima_list_celltypes`` result, including errors and stage details."""
        return self._execute_tool("decima_list_celltypes", {"timepoint": timepoint})

    def list_celltypes(self, timepoint: str = "16hpf") -> List[str]:
        """
        List available cell types at a timepoint.

        Args:
            timepoint: Developmental timepoint

        Returns:
            List of cell type names
        """
        result = self.list_celltypes_result(timepoint=timepoint)
        return result.get("celltypes", [])

    @property
    def available_tools(self) -> List[str]:
        """Get list of available tool names."""
        return self._available_tools

    @property
    def system_prompt(self) -> str:
        """Get the current system prompt."""
        return self._system_prompt

    @property
    def execution_router(self) -> ExecutionRouter:
        """Get the execution router for SLURM offloading."""
        return self._execution_router
