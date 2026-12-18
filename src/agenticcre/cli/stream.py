"""
Agent streaming bridge — connects AgenticCREAgent to Rich terminal display.

Processes SDK messages (ThinkingBlock, TextBlock, ToolUseBlock, ResultMessage)
and routes them to the appropriate Rich display components. Detects ISM
optimization CSV paths from tool outputs and automatically starts the
ISM viewer.

Usage:
    from agenticcre.cli.stream import StreamingUI

    ui = StreamingUI(show_reasoning=True, interactive=True)
    await ui.run_agent(prompt="Design a muscle enhancer", organism="zebrafish")
"""

import asyncio
import json
import math
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

if TYPE_CHECKING:
    from agenticcre.construct.reporter_import import ReporterCassette

# Lock in the "lead" seed (full render) once it reaches this many rounds.
# Before this threshold all seeds show compact; after it the best at that
# point is expanded and the choice is permanent for the rest of the run.
LEAD_LOCK_ROUND = 10

#: Epsilons used to rank ISM seeds for the lead-panel pick. Equal to the ones
#: agenticcre.cli.ism_viewer displays, so the enlarged seed is the one the
#: displayed curve favours. Asserted equal by
#: tests/regression/test_log_gap_canonical.py.
ISM_LOG_GAP_EPSILON = 0.1
ISM_RATIO_EPSILON = 0.01

# Background polling interval for ISM viewers (seconds).
_VIEWER_POLL_INTERVAL = 2.0

#: the four start-of-run topics, each with the markers that name it. The
#: orchestrator prompt pins a header per topic, and the first marker of each
#: topic is that header, casefolded. The rest catch a header the model reworded.
#: Order decides which topic a question claims when it names more than one.
#:
#: Every marker must be specific to its topic. A bare "target" was here and it
#: broke the gate two ways, both measured: an "Insertion site" question asking
#: about a target site claimed the timepoint slot and opened the gate on a batch
#: that never asked the timepoint, and the prompt's own "off-target tolerance"
#: claimed it too, so four correct questions left the gate shut when the
#: specificity question came first.
STARTUP_TOPIC_MARKERS = {
    "organism": ("organism", "species"),
    "target_timepoint": ("target timepoint", "timepoint", "time point",
                         "celltype", "cell type", "stage"),
    "experiment": ("experiment", "assay", "readout"),
    "specificity": ("specificity", "tolerance"),
}

#: the header the orchestrator prompt tells the model to write, per topic
STARTUP_TOPIC_HEADERS = {
    "organism": "Organism",
    "target_timepoint": "Target timepoint",
    "experiment": "Experiment",
    "specificity": "Specificity",
}

#: the topics the gate needs before scientific work starts
STARTUP_TOPICS_REQUIRED = frozenset(STARTUP_TOPIC_MARKERS)

#: Marker that identifies the design-plan question. The orchestrator prompt
#: pins it on the question header. The gate reads this marker and the option
#: order, never the option wording, because the model writes the labels.
#: Asserted equal to the prompt text by tests/unit/test_plan_gate_structure.py.
PLAN_QUESTION_MARKER = "design plan"

#: the two signals that may open or close the gate. The question text is a
#: log-only signal: the model writes it, and the prompt seeds the phrase
#: "design plan" in several passages, so a question that merely names the plan
#: must not approve the run from its first option.
PLAN_APPROVAL_SIGNALS = ("header", "labels")

from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.prompt import Prompt
from rich.rule import Rule
from rich.text import Text

from agenticcre.cli import dashboard
from agenticcre.cli.questions import print_question, read_answer
from agenticcre.cli.theme import make_console
from agenticcre.sdk.result import sdk_error_message


# Risk tier styling
RISK_STYLES = {
    "HIGH": ("agcre.risk.high", "agcre.bad"),
    "MEDIUM": ("agcre.risk.med", "agcre.warn"),
    "LOW": ("agcre.risk.low", "agcre.ok"),
}


def tool_result_text(content: Any) -> str:
    """The text of a tool result, whatever shape the SDK delivered it in.

    The Claude Agent SDK delivers a tool result as a ``str``, as a ``dict``, or
    as a list of content blocks ``[{"type": "text", "text": "..."}]``. Reading
    only the ``str`` shape drops the other two without an error, which is how a
    denial reached the screen as an empty cell (issue #760).

    A block may be a dict or an object with a ``.text`` attribute, so both are
    read. Anything with no text contributes nothing rather than its repr.
    """
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        text = content.get("text")
        if isinstance(text, str):
            return text
        return json.dumps(content, default=str)
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
                continue
            text = block.get("text") if isinstance(block, dict) else getattr(block, "text", None)
            if isinstance(text, str) and text:
                parts.append(text)
        return "\n".join(parts)
    return ""


class ToolEvent:
    """A tool call event for display."""

    def __init__(self, tool_name: str, tool_input: Dict[str, Any]):
        from agenticcre.hooks import _strip_mcp_prefix
        from agenticcre.sdk.prompts import TOOL_RISK_CLASSIFICATION

        self.tool_name = tool_name
        self.bare_name = _strip_mcp_prefix(tool_name)
        self.tool_input = tool_input
        self.risk_tier = TOOL_RISK_CLASSIFICATION.get(self.bare_name, "LOW")
        self.status = "running"  # running, success, failure
        self.start_time = time.time()
        self.end_time: Optional[float] = None
        self.result_summary: Optional[str] = None
        # The whole text of a failed result. result_summary is cut to fit a
        # cell; this is what gets printed when the turn ends.
        self.error_text: str = ""

    @property
    def elapsed(self) -> float:
        end = self.end_time or time.time()
        return end - self.start_time

    @property
    def elapsed_str(self) -> str:
        s = self.elapsed
        if s < 60:
            return f"{s:.1f}s"
        return f"{int(s // 60)}m {int(s % 60)}s"


class StreamingUI:
    """
    Streaming terminal UI for AgenticCRE agent.

    Connects the AgenticCREAgent message stream to Rich display components:
    - Reasoning panel (extended thinking)
    - Tool call stream with risk tier colors
    - ISM optimization viewer (auto-detected)
    - Interactive question handler
    """

    def __init__(
        self,
        console: Optional[Console] = None,
        show_reasoning: bool = True,
        interactive: bool = True,
        layout: str = "auto",
    ):
        self.console = console or make_console()
        self.show_reasoning = show_reasoning
        self.interactive = interactive
        # Streaming layout mode: auto|dashboard|adaptive|calm.
        #   auto      -> compact until a wide terminal has work to display
        #   dashboard -> always the mission-control Layout
        #   adaptive  -> single-column transcript with tool activity
        #   calm      -> focus on the current reply or activity
        self.layout = layout

        self._reset_turn_display("")
        self._lock = threading.Lock()
        self._live = None
        self._agent = None
        self._allowed_tools: List[str] = []
        self._user_answers: List[Dict[str, str]] = []
        self._clarifications: Dict[str, str] = {}

    def _reset_turn_display(self, prompt: str) -> None:
        """Start a fresh preview between Live contexts. Keep the conversation and answers."""
        self._reasoning_text: List[str] = []
        self._agent_text: str = ""
        self._turn_error: Optional[str] = None
        self._tool_events: List[ToolEvent] = []
        self._pending_tools: Dict[str, ToolEvent] = {}  # tool_use_id -> ToolEvent
        # (tool name, reason) for every failed tool call of this turn.
        self._tool_failures: List[Tuple[str, str]] = []
        self._cost_usd: Optional[float] = None
        self._num_turns: int = 0
        # Multi-viewer support: label -> ISMViewer
        self._ism_viewers: Dict[str, Any] = {}
        self._ism_lead_label: Optional[str] = None  # label of seed shown in full render
        self._done = False
        self._goal = prompt

    @staticmethod
    def _prompt_label(*, follow_up: bool = False) -> Text:
        label = Text()
        label.append("❯ " if follow_up else "agenticcre ❯ ", style="agcre.accent")
        label.append("Enter a follow-up" if follow_up else "Goal", style="agcre.ok")
        if follow_up:
            label.append(" (Enter to quit)", style="agcre.dim")
        return label

    async def run_agent(
        self,
        prompt: Optional[str] = None,
        organism: str = "zebrafish",
        model: Optional[str] = None,
        max_turns: int = 50,
        log_dir: Optional[str] = None,
        repl: bool = True,
        execution_profile: str = "tool-only",
        reporter_cassette: Optional["ReporterCassette"] = None,
        cassette_optimizer: str = "ism",
        cassette_ledidi_objective: Optional[str] = None,
        base_url: Optional[str] = None,
        auth_token: Optional[str] = None,
        auth_mode: Optional[str] = None,
        small_fast_model: Optional[str] = None,
        role_agent_model: Optional[str] = None,
        effort: Optional[str] = None,
        thinking: Optional[Dict[str, Any]] = None,
        disable_prompt_caching: bool = False,
    ):
        """Run the agent with streaming UI, Claude-Code-style.

        Uses ClaudeSDKClient (bidirectional) to return AskUserQuestion answers
        through the SDK permission callback. When ``repl=True`` (default), keeps
        the same session open and prompts for follow-up messages after each
        task completes — Ctrl-D / empty line / "exit" / "quit" exits cleanly.

        Args:
            prompt: Initial goal. If None, prompts at startup.
            organism: Target organism.
            model: Model override. If None, the AgenticCREAgent default applies.
            max_turns: Max agent turns per task.
            log_dir: If set, FileLoggingHooks writes session_<ts>_<id>/ with
                tool_calls.jsonl, reasoning_trace.json, transcript.md, etc.
            repl: If True, after the agent finishes, prompt for follow-ups
                in the same session (preserves agent context).

        """
        # Prompt for goal at startup if not provided (Claude-Code-like UX)
        if not prompt:
            if not self.interactive:
                self.console.print(
                    "[agcre.warn]Batch mode requires a prompt; exiting.[/agcre.warn]"
                )
                return None
            self.console.print(
                "[agcre.warn]Live prompts can incur charges.[/agcre.warn] "
                "[agcre.dim]Press Enter or type 'quit' to leave.[/agcre.dim]"
            )
            try:
                prompt = Prompt.ask(self._prompt_label(), console=self.console).strip()
            except (EOFError, KeyboardInterrupt):
                prompt = ""
            if not prompt:
                self.console.print("[agcre.warn]No goal entered — exiting.[/agcre.warn]")
                return
            if prompt.casefold() in {"exit", "quit", ":q"}:
                return
        else:
            self.console.print(self._prompt_label().append(f": {prompt}"))

        # Let the user enter or cancel the first prompt before loading the SDK.
        from agenticcre.agent import AgenticCREAgent
        from claude_agent_sdk import ClaudeSDKClient

        # The model kwarg is omitted, not passed as None, when the caller chose
        # nothing: AgenticCREAgent's own default is the single source of truth
        # for what `agenticcre stream` runs, so a second default cannot be
        # pinned here and drift away from it.
        model_kwarg = {"model": model} if model is not None else {}

        agent = AgenticCREAgent(
            organism=organism,
            verbose=False,
            max_turns=max_turns,
            log_dir=log_dir,
            interactive=self.interactive,
            confirm_design_plan=self.interactive,
            clarify_at_start=self.interactive,
            can_use_tool=self._can_use_tool if self.interactive else None,
            execution_profile=execution_profile,
            reporter_cassette=reporter_cassette,
            cassette_optimizer=cassette_optimizer,
            cassette_ledidi_objective=cassette_ledidi_objective,
            base_url=base_url,
            auth_token=auth_token,
            auth_mode=auth_mode,
            small_fast_model=small_fast_model,
            role_agent_model=role_agent_model,
            disable_prompt_caching=disable_prompt_caching,
            **model_kwarg,
            **({"effort": effort} if effort is not None else {}),
            **({"thinking": thinking} if thinking is not None else {}),
        )

        self._agent = agent
        # Name the model that will actually be billed, before the first query.
        self.console.print(Text(f"Model: {agent.model}", style="agcre.dim"))
        options = agent._build_options(prompt)
        self._allowed_tools = list(options.allowed_tools)
        if log_dir:
            self.console.print(
                f"[agcre.dim]Logging session to: {agent._hooks.session_dir}[/agcre.dim]\n"
            )

        interrupted = False
        try:
            async with ClaudeSDKClient(options=options) as client:
                current_prompt = prompt
                while current_prompt:
                    self._reset_turn_display(current_prompt)
                    # Keep live previews out of scrollback when waiting for
                    # keyboard input or printing the complete reply.
                    with Live(self._render(), console=self.console, refresh_per_second=4, transient=True) as live:
                        self._live = live
                        poll_task = asyncio.create_task(self._poll_viewers_background(live))
                        try:
                            # Approval belongs to this task's plan, never a prior
                            # REPL turn in the same SDK conversation.
                            agent._result.metadata.pop("user_approved_plan", None)
                            await client.query(current_prompt)

                            # Interactive questions resolve inside the SDK callback.
                            # The noninteractive stream keeps its headless recovery
                            # turn for unexpected AskUserQuestion calls.
                            for _turn in range(max_turns + 5):
                                with self._lock:
                                    self._agent_text = ""
                                    self._turn_error = None
                                pending_headless_answer = False
                                async for msg in client.receive_response():
                                    agent._messages.append(msg)
                                    agent._process_message(msg)
                                    self._process_ui_message(msg)
                                    self._check_for_ism_csv(msg)
                                    if not self.interactive and self._should_handle_question(msg):
                                        pending_headless_answer = True
                                    live.update(self._render())
                                if pending_headless_answer:
                                    from agenticcre.agent import HEADLESS_ASKUSER_SENTINEL
                                    await client.query(HEADLESS_ASKUSER_SENTINEL)
                                else:
                                    break
                        finally:
                            self._live = None
                            poll_task.cancel()
                            try:
                                await poll_task
                            except asyncio.CancelledError:
                                pass

                    self.console.print()
                    if self._turn_error:
                        self.console.print(Text(self._turn_error, style="agcre.bad"))
                    elif self._agent_text:
                        self.console.print(Text(self._agent_text))
                    self._print_tool_failures()
                    if self._num_turns or self._cost_usd is not None:
                        self.console.print(self._turn_footer())

                    if (not repl or not self.interactive
                            or agent._result.metadata.get("user_declined_plan")
                            or agent._result.metadata.get("user_cancelled")):
                        break

                    self.console.print()
                    try:
                        next_prompt = Prompt.ask(self._prompt_label(follow_up=True), console=self.console).strip()
                    except (EOFError, KeyboardInterrupt):
                        next_prompt = ""

                    if not next_prompt or next_prompt.casefold() in {"exit", "quit", ":q"}:
                        break
                    current_prompt = next_prompt
                    self.console.print()

        except KeyboardInterrupt:
            interrupted = True

        # Final result + log dir reminder
        from agenticcre.hooks import FileLoggingHooks

        if interrupted:
            agent._result.metadata["user_cancelled"] = True
        result = agent.get_design_result(
            user_goal=prompt,
            clarifications=self._clarifications,
        )
        if self._user_answers:
            result.metadata["user_answers"] = list(self._user_answers)
        if interrupted:
            # Finalization can promote a pending result to completed. Preserve
            # the actual interruption before logging or returning to the CLI.
            result.status = "cancelled"
            result.success = False
            result.error_message = "Agent stopped by user"
        if log_dir and isinstance(agent._hooks, FileLoggingHooks):
            agent._hooks.end_session(result)
        self._print_final_result(result)
        if log_dir and getattr(agent._hooks, "session_dir", None):
            self.console.print(
                f"[agcre.dim]Session logs: {agent._hooks.session_dir}[/agcre.dim]"
            )
        # Return the result so callers (e.g. `agenticcre design --engine sdk`)
        # can persist flat artifacts and propagate terminal status to the shell.
        return result

    async def _poll_viewers_background(self, live) -> None:
        """Background task: polls all ISM viewers every 2s regardless of SDK messages.

        This is what makes the ISM viewer show live progress while a long-running
        SLURM job is executing — the SDK produces no messages during that time,
        so without this task the viewer would never update.
        """
        while not self._done:
            await asyncio.sleep(_VIEWER_POLL_INTERVAL)
            any_new = False
            for viewer in self._ism_viewers.values():
                new_rounds = viewer.poll_once()
                if new_rounds:
                    any_new = True
            if any_new:
                # _render() takes self._lock for its own snapshot; holding it here
                # re-acquires a non-reentrant lock on one thread and deadlocks (#504).
                live.update(self._render())

    def _process_ui_message(self, msg: Any) -> None:
        """Process a message for UI display."""
        from claude_agent_sdk import (
            AssistantMessage,
            ResultMessage,
            TextBlock,
            ThinkingBlock,
            ToolResultBlock,
            ToolUseBlock,
            UserMessage,
        )

        # The SDK normally sends tool results as UserMessage blocks.
        if isinstance(msg, (AssistantMessage, UserMessage)) and isinstance(msg.content, list):
            if isinstance(msg, AssistantMessage) and getattr(msg, "parent_tool_use_id", None) is None:
                # Fallback for SDK responses without a terminal result string.
                # Only the top-level assistant speaks to the user.
                with self._lock:
                    self._agent_text = "\n".join(
                        block.text for block in msg.content if isinstance(block, TextBlock)
                    )
            for block in msg.content:
                if isinstance(block, ThinkingBlock) and block.thinking.strip():
                    with self._lock:
                        self._reasoning_text.append(block.thinking)

                elif isinstance(block, ToolUseBlock):
                    if self.interactive and block.name == "AskUserQuestion":
                        # The callback renders this input itself, one question
                        # at a time. Never preview later questions as tool data.
                        continue
                    event = ToolEvent(block.name, block.input)
                    with self._lock:
                        self._tool_events.append(event)
                        self._pending_tools[block.id] = event

                elif isinstance(block, ToolResultBlock):
                    with self._lock:
                        tool_id = getattr(block, "tool_use_id", None)
                        if tool_id and tool_id in self._pending_tools:
                            event = self._pending_tools.pop(tool_id)
                            event.end_time = time.time()
                            is_error = getattr(block, "is_error", False)
                            event.status = "failure" if is_error else "success"

                            # Try to extract a brief summary
                            text = tool_result_text(getattr(block, "content", ""))
                            if len(text) > 100:
                                event.result_summary = text[:97] + "..."
                            else:
                                event.result_summary = text
                            if is_error and text.strip():
                                event.error_text = text.strip()
                                self._tool_failures.append(
                                    (event.bare_name, event.error_text)
                                )

        elif isinstance(msg, ResultMessage):
            with self._lock:
                if msg.is_error:
                    self._turn_error = sdk_error_message(msg)
                elif msg.result:
                    self._agent_text = msg.result
                self._cost_usd = getattr(msg, "total_cost_usd", None)
                self._num_turns = getattr(msg, "num_turns", 0) or 0
                self._done = True

    def _check_for_ism_csv(self, msg: Any) -> None:
        """Check tool results for ISM optimization CSV paths.

        Handles two cases:
        - Single tool (decima_optimize): result has "output_csv" string → one viewer labelled "ISM"
        - Multi-seed tool (decima_optimize_seeds): result has "csv_paths" list → N viewers labelled "Seed 0", "Seed 1", ...
        """
        from claude_agent_sdk import AssistantMessage, ToolResultBlock

        if not isinstance(msg, AssistantMessage):
            return

        for block in msg.content:
            if not isinstance(block, ToolResultBlock):
                continue

            content = getattr(block, "content", "")
            if not isinstance(content, str):
                continue

            try:
                data = json.loads(content)
            except (json.JSONDecodeError, TypeError):
                continue

            if not isinstance(data, dict):
                continue

            from agenticcre.cli.ism_viewer import ISMViewer

            # Case 1: multi-seed result with csv_paths list
            if "csv_paths" in data:
                csv_paths = data["csv_paths"]
                if isinstance(csv_paths, list):
                    for i, csv_path in enumerate(csv_paths):
                        if not csv_path:
                            continue
                        label = f"Seed {i}"
                        if label not in self._ism_viewers:
                            self._ism_viewers[label] = ISMViewer(
                                csv_path,
                                poll_interval=2.0,
                                label=label,
                                compact=True,
                                initial_timeout=300.0,
                                stale_timeout=60.0,
                            )
                    # Reset lead label so best seed is recomputed each render cycle
                    self._ism_lead_label = None

            # Case 2: single-seed result with output_csv string
            elif "output_csv" in data:
                csv_path = data["output_csv"]
                if csv_path and "ISM" not in self._ism_viewers:
                    self._ism_viewers["ISM"] = ISMViewer(
                        csv_path,
                        poll_interval=2.0,
                        label="",
                        compact=False,
                        initial_timeout=300.0,
                        stale_timeout=60.0,
                    )
                    self._ism_lead_label = "ISM"

    @staticmethod
    def _should_handle_question(msg: Any) -> bool:
        from claude_agent_sdk import AssistantMessage, ToolUseBlock
        return (isinstance(msg, AssistantMessage) and any(
            isinstance(block, ToolUseBlock) and block.name == "AskUserQuestion"
            for block in msg.content
        ))

    @staticmethod
    def _question_items(tool_input: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Normalize canonical batched and legacy singular question payloads."""
        questions = tool_input.get("questions")
        if isinstance(questions, list):
            items = [question for question in questions if isinstance(question, dict)]
            if items:
                return items

        return [{
            "header": tool_input.get("header", ""),
            "question": tool_input.get("question", "The agent has a question:"),
            "options": tool_input.get("options", []),
            "multiSelect": tool_input.get("multiSelect", False),
        }]

    @classmethod
    def _startup_topics(cls, questions: List[Dict[str, Any]]) -> set:
        """Identify the four required start-of-run fields in one SDK batch.

        Each question claims at most one topic, and it claims it from the
        header first. The model writes the question text for a person to read.
        A sentence that named two topics used to fill two slots. In a live run
        on 2026-12-18 the "Experiment" question claimed both `experiment` and
        `specificity`. The "Timepoint" question claimed nothing, because the
        old rule wanted a target word and a time word in one string. The gate
        never cleared and the run called no scientific tool (issue #753).

        Pass one reads the header, which the orchestrator prompt pins. Pass two
        reads the header and the question together, for a question whose header
        claimed nothing. A topic already claimed is not claimed twice.
        """
        topics = set()
        unmatched = []
        for item in questions:
            header = str(item.get("header") or "").casefold()
            topic = cls._topic_of(header, topics)
            if topic is None:
                unmatched.append(item)
            else:
                topics.add(topic)
        for item in unmatched:
            label = (str(item.get("header") or "") + " " +
                     str(item.get("question") or "")).casefold()
            topic = cls._topic_of(label, topics)
            if topic is not None:
                topics.add(topic)
        return topics

    @staticmethod
    def _topic_of(label: str, claimed: set) -> Optional[str]:
        """Return the first unclaimed topic whose marker is in ``label``."""
        for topic, markers in STARTUP_TOPIC_MARKERS.items():
            if topic in claimed:
                continue
            if any(marker in label for marker in markers):
                return topic
        return None

    @staticmethod
    def _plan_choice(label: str) -> str:
        """Normalize the SDK's recommendation suffix when matching plan decisions."""
        return label.strip().casefold().removesuffix(" (recommended)")

    @staticmethod
    def _option_labels(item: Dict[str, Any]) -> List[str]:
        """Return the option labels in the order ``print_question`` numbers them."""
        labels = []
        for number, option in enumerate(item.get("options") or [], 1):
            if isinstance(option, dict):
                labels.append(str(option.get("label") or number))
            else:
                labels.append(str(option))
        return labels

    @classmethod
    def _plan_question_signal(cls, item: Dict[str, Any]) -> Optional[str]:
        """Name the signal that identifies this item as the design-plan question.

        The model writes the option labels, so their wording cannot decide the
        gate. The marker in :data:`PLAN_QUESTION_MARKER` is pinned by the
        orchestrator prompt, and the gate reads it from the header. The old
        label match stays as a second signal, so a plan question that omits the
        marker still opens the gate. Both names are in
        :data:`PLAN_APPROVAL_SIGNALS`, and the gate reads them in that order.
        A marker that appears only in the question text returns ``"question"``,
        which the caller records and never acts on. Returns ``None`` when no
        signal fires.

        Duplicate labels fire no signal. The answer names a label, so the same
        label in two positions cannot say which position the user chose, and
        the gate must not read a decline as a proceed.
        """
        labels = cls._option_labels(item)
        if len(labels) < 2 or len(set(labels)) != len(labels):
            return None
        if PLAN_QUESTION_MARKER in str(item.get("header") or "").casefold():
            return "header"
        choices = {cls._plan_choice(label) for label in labels}
        if "proceed" in choices and choices & {"modify", "decline"}:
            return "labels"
        if PLAN_QUESTION_MARKER in str(item.get("question") or "").casefold():
            return "question"
        return None

    @classmethod
    def _is_plan_question(cls, item: Dict[str, Any]) -> bool:
        """Report whether this item can open or close the gate.

        A question that names the plan only in its text is not one of them, so
        it keeps the free-text prompt and its answer stays in the record.
        """
        return cls._plan_question_signal(item) in PLAN_APPROVAL_SIGNALS

    @classmethod
    def _plan_decision(cls, item: Dict[str, Any], answer: str) -> Optional[str]:
        """Read a plan answer by its position in the option list.

        The first option proceeds and the last option declines, whatever the
        model called them. Any option between them modifies the plan. Two
        options carry the same semantics as three. Returns ``None`` when the
        answer names no option, which the prompt loop treats as a retry.
        """
        labels = cls._option_labels(item)
        if answer not in labels:
            return None
        index = labels.index(answer)
        if index == 0:
            return "proceed"
        if index == len(labels) - 1:
            return "decline"
        return "modify"

    def _plan_gate_armed(self) -> bool:
        """Report whether this run is at the step that expects the plan question."""
        agent = self._agent
        if agent is None or not getattr(agent, "confirm_design_plan", True):
            return False
        metadata = agent._result.metadata
        if (metadata.get("user_approved_plan") or metadata.get("user_declined_plan")
                or metadata.get("user_cancelled")):
            return False
        if getattr(agent, "clarify_at_start", True):
            return bool(metadata.get("user_clarification_complete"))
        return True

    def _record_plan_gate(self, record: Dict[str, Any]) -> None:
        """Append one gate decision to the run metadata and the session log."""
        agent = self._agent
        if agent is None:
            return
        agent._result.metadata.setdefault("plan_gate_log", []).append(record)
        session_dir = getattr(getattr(agent, "_hooks", None), "session_dir", None)
        if session_dir is None:
            return
        try:
            with open(Path(session_dir) / "plan_gate.jsonl", "a") as handle:
                handle.write(json.dumps(record) + "\n")
        except OSError:
            pass

    def _handle_question(self, tool_input: Dict[str, Any]) -> Dict[str, str]:
        """Prompt on the terminal and return SDK question-text -> actual answer."""
        questions = self._question_items(tool_input)
        answers: Dict[str, str] = {}
        for question_index, item in enumerate(questions, 1):
            labels = print_question(self.console, item, question_index, len(questions))
            is_plan = self._is_plan_question(item)
            while True:
                answer = read_answer(self.console, labels, multi=bool(item.get("multiSelect")), label_only=is_plan)
                if is_plan and self._plan_decision(item, answer) is None:
                    self.console.print(
                        f"[agcre.warn]Choose one of the {len(labels)} options by number or label."
                        "[/agcre.warn]"
                    )
                    continue
                break
            question = str(item.get("question") or f"Question {question_index}")
            answers[question] = answer
            self._user_answers.append({"question": question, "answer": answer})
            if not is_plan:
                self._clarifications[question] = answer
        self.console.print()
        return answers

    async def _can_use_tool(self, tool_name: str, input_data: Dict[str, Any], context: Any):
        """Return a structured SDK answer before AskUserQuestion completes."""
        from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny

        agent = self._agent
        if agent is None:
            return PermissionResultDeny(message="No interactive agent is active", interrupt=True)
        if agent._result.metadata.get("user_declined_plan") or agent._result.metadata.get("user_cancelled"):
            return PermissionResultDeny(message="The user stopped this run", interrupt=True)
        if tool_name != "AskUserQuestion":
            # Tool-only scientific tools are in the SDK inventory; an
            # unanticipated permission request is never silently approved.
            if agent.execution_profile == "tool-only":
                from fnmatch import fnmatchcase
                if any(fnmatchcase(tool_name, pattern) for pattern in self._allowed_tools):
                    return PermissionResultAllow(updated_input=input_data)
                return PermissionResultDeny(message=f"Unapproved tool request: {tool_name}")
            if self._live is not None:
                self._live.stop()
            try:
                decision = Prompt.ask(
                    f"Allow {tool_name}? [y/N]", default="n", console=self.console,
                ).strip().casefold()
            except (EOFError, KeyboardInterrupt):
                agent._result.metadata["user_cancelled"] = True
                return PermissionResultDeny(message="User cancelled", interrupt=True)
            finally:
                if self._live is not None:
                    self._live.start()
            if decision in {"y", "yes"}:
                return PermissionResultAllow(updated_input=input_data)
            return PermissionResultDeny(message="User denied tool permission")

        if self._live is not None:
            self._live.stop()
        try:
            cassette = getattr(agent, "reporter_cassette", None)
            if cassette is not None and any(self._is_plan_question(q) for q in self._question_items(input_data)):
                settings = cassette.metadata
                from agenticcre.construct.reporter_import import CASSETTE_LEDIDI_SCORES

                objective = agent.cassette_ledidi_objective
                ledidi_score = (
                    f"Ledidi objective: {objective} ({CASSETTE_LEDIDI_SCORES[objective]}).\n"
                    if objective else ""
                )
                self.console.print(Text(
                    f"Imported reporter • {settings['insertion_site']} • {agent.cassette_optimizer}\n"
                    f"{ledidi_score}"
                    f"Modeled cassette {settings['cassette_interval']} • editable bases "
                    f"{settings['editable_interval']} (1-based inclusive in the input file)\n"
                    f"{settings['minimal_promoter']} → {settings['spacer_bp']} bp spacer → "
                    f"{settings['fluorescent_protein']} → {settings['reporter_to_polya_bp']} bp linker → "
                    f"{settings['polyadenylation_signal']} ({settings['polya_strand']})\n"
                    f"All other cassette bases stay fixed. Cassette SHA-256: {settings['cassette_sha256']}"
                ))
            answers = self._handle_question(input_data)
        except (EOFError, KeyboardInterrupt):
            agent._result.metadata["user_cancelled"] = True
            return PermissionResultDeny(message="User cancelled question", interrupt=True)
        finally:
            if self._live is not None:
                self._live.start()

        for item in self._question_items(input_data):
            question = str(item.get("question") or "The agent has a question:")
            answer = answers.get(question, "")
            signal = self._plan_question_signal(item)
            if signal not in PLAN_APPROVAL_SIGNALS:
                # Neither a question the gate cannot classify nor one that
                # names the plan in its text alone counts as approval. Record
                # it where the run expects the plan question, so the next miss
                # is findable with the labels the model wrote.
                if self._plan_gate_armed():
                    record = {
                        "decision": "unclassified" if signal is None else "text-only",
                        "header": str(item.get("header") or ""),
                        "question": question,
                        "labels": self._option_labels(item),
                    }
                    if signal is not None:
                        record["signal"] = signal
                    self._record_plan_gate(record)
                continue
            choice = self._plan_decision(item, answer)
            self._record_plan_gate({
                "decision": choice or "unanswered",
                "signal": signal,
                "question": question,
                "labels": self._option_labels(item),
                "answer": answer,
            })
            if choice is not None:
                if choice == "decline":
                    agent._result.metadata["user_declined_plan"] = True
                    return PermissionResultDeny(message="User declined the design plan", interrupt=True)
                if choice == "proceed":
                    agent._result.metadata["user_approved_plan"] = True
                    if cassette is not None:
                        agent._result.metadata["approved_cassette_sha256"] = cassette.metadata["cassette_sha256"]
                        agent._result.metadata["approved_cassette_optimizer"] = agent.cassette_optimizer
                        if agent.cassette_ledidi_objective is not None:
                            agent._result.metadata["approved_cassette_objective_mode"] = agent.cassette_ledidi_objective
        questions = self._question_items(input_data)
        if len(questions) == 4:
            topics = self._startup_topics(questions)
            if topics == STARTUP_TOPICS_REQUIRED:
                agent._result.metadata["user_clarification_complete"] = True
            else:
                # The hook names what is missing, so the next denial is
                # actionable. A run on 2026-12-18 printed the same unactionable
                # line 154 times and called no scientific tool (issue #753).
                agent._result.metadata["clarification_topics_seen"] = sorted(topics)
        return PermissionResultAllow(updated_input={**input_data, "answers": answers})

    def _resolve_layout_mode(self) -> str:
        """Resolve the effective layout branch for :meth:`_render`.

        Auto expands only for tool activity on a wide interactive terminal.
        Explicit choices are independent of the current terminal width.
        """
        mode = (self.layout or "auto").lower()
        if mode in ("dashboard", "adaptive", "calm"):
            return mode
        if (self.console.is_interactive and self.console.size.width >= dashboard.NARROW_THRESHOLD
                and (self._tool_events or self._ism_viewers)):
            return "dashboard"
        return "adaptive"

    def _lead_ism_viewer(self):
        """Return the ISMViewer whose state should feed the dashboard ISM slice.

        Mirrors the lead choice used by :meth:`_render_ism_viewers`: the single
        viewer when there is exactly one, else the locked-in lead label if any,
        else the first viewer. Returns ``None`` when no viewer exists.
        """
        viewers = self._ism_viewers
        if not viewers:
            return None
        if len(viewers) == 1:
            return next(iter(viewers.values()))
        if self._ism_lead_label and self._ism_lead_label in viewers:
            return viewers[self._ism_lead_label]
        return next(iter(viewers.values()))

    def _dashboard_snapshot(self) -> "dashboard.RunState":
        """Build a :class:`dashboard.RunState` from the current display state.

        Called under ``self._lock``. Maps StreamingUI's existing fields onto the
        shared dashboard contract; the ISM slice comes from the lead ISMViewer's
        ``.state`` (empty-safe when no optimization is running yet).
        """
        # Reasoning: latest thinking block, capped to the last ~12 lines.
        reasoning = ""
        if self.show_reasoning and self._reasoning_text:
            reasoning = "\n".join(self._reasoning_text[-1].splitlines()[-12:])

        # Tool events -> dashboard tool rows.
        tools: List[dict] = []
        for event in self._tool_events:
            if event.status == "running":
                state = "running"
            else:  # success / failure
                state = "done"
            detail = event.result_summary or ""
            if not detail and event.tool_input:
                detail = str(event.tool_input)
            if len(detail) > 60:
                detail = detail[:57] + "..."
            tools.append(dict(
                name=event.bare_name,
                risk=event.risk_tier.lower(),
                state=state,
                detail=detail,
                duration=event.elapsed_str,
            ))

        # Status breadcrumb: name of the currently running tool, if any.
        status = ""
        running = [e for e in self._tool_events if e.status == "running"]
        if running:
            status = running[-1].bare_name

        snap = dashboard.RunState(
            goal=self._goal,
            status=status,
            reasoning=reasoning,
            tools=tools,
            tasks=[],  # TODO(follow-up): StreamingUI has no task plan yet.
            turns=self._num_turns,
            cost=f"${self._cost_usd:.4f}" if self._cost_usd else "",
            # The startup line above scrolls out of view once the Live dashboard
            # fills a tall terminal, so carry the resolved model into the footer
            # too: that is the one surface on screen for the whole run. Empty
            # until the agent exists; the footer skips a blank model.
            model=self._agent.model if self._agent is not None else "",
            done=self._done,
        )

        # ISM slice from the lead viewer's accumulated state.
        viewer = self._lead_ism_viewer()
        if viewer is not None and viewer.state.rounds:
            state = viewer.state
            last = state.rounds[-1]
            snap.sequence = state.current_sequence or ""
            snap.mutated_positions = set(state.mutated_positions)
            snap.current_pos = last.position
            snap.target = last.target_mean
            snap.background = last.background_mean
            snap.gap_history = [
                r.target_mean - r.background_mean for r in state.rounds
            ]
            snap.mutation_log = [
                dict(round=r.round_num, pos=r.position, old=r.old_base,
                     new=r.base, delta=r.delta_specificity)
                for r in state.rounds
            ]

        return snap

    def _turn_footer(self) -> Text:
        """Show the active model and only the usage the SDK has reported."""
        footer = Text()
        if self._turn_error:
            footer.append("● failed", style="agcre.bad")
        elif self._done:
            # A completed SDK turn need not mean a successful task.
            footer.append("● usage", style="agcre.accent")
        else:
            footer.append("● live", style="agcre.foot.live")
        if self._num_turns:
            footer.append("  Turns: ", style="agcre.dim")
            footer.append(str(self._num_turns))
        if self._cost_usd is not None:
            footer.append("  Cost: ", style="agcre.dim")
            footer.append(f"${self._cost_usd:.4f}")
        if self._agent is not None:
            footer.append("  Model: ", style="agcre.dim")
            footer.append(self._agent.model)
        return footer

    def _render(self):
        """Render the dashboard, adaptive transcript, or a single calm focus."""
        if self._turn_error:
            return Text("Request failed", style="agcre.bad")
        mode = self._resolve_layout_mode()
        if mode == "dashboard":
            with self._lock:
                snapshot = self._dashboard_snapshot()
            layout = dashboard.render_dashboard(
                snapshot, width=self.console.size.width
            )
            layout["reasoning"].visible = bool(snapshot.reasoning.strip())
            return layout

        calm = mode == "calm"
        components: List[Any] = []

        with self._lock:
            # Reasoning panel
            if self.show_reasoning and self._reasoning_text:
                # Show last reasoning block, truncated
                latest = self._reasoning_text[-1]
                if len(latest) > 500:
                    latest = "..." + latest[-497:]

                components.append(
                    Panel(
                        Text(latest, style="agcre.reason"),
                        title="[agcre.title]Reasoning[/agcre.title]",
                        border_style="agcre.border.accent",
                        padding=(0, 1),
                    )
                )

            # Calm shows a single activity instead of stacking the transcript.
            if self._tool_events:
                components.append(self._render_tool_stream(calm=calm))

            # ISM viewer(s)
            if self._ism_viewers:
                viewers = self._render_ism_viewers()
                if viewers:
                    components.append(Group(*viewers))

            # Agent text output
            if self._agent_text and not self._done:
                # Show last 300 chars of agent text
                text = self._agent_text
                if len(text) > 300:
                    text = "..." + text[-297:]
                # Match the literal reply printed to scrollback after Live exits.
                components.append(Text(text))

            if calm:
                components = components[-1:]

            if not self._done:
                if not components:
                    components.append(Text("Waiting for agent response…", style="agcre.dim"))
                components.append(Rule(style="agcre.border"))
                components.append(self._turn_footer())

        return Group(*components)

    def _render_ism_viewers(self) -> List[Any]:
        """Render ISM viewer(s): best seed in full, others compact.

        Single viewer: always full render.
        Multiple viewers:
          - Before any seed reaches LEAD_LOCK_ROUND (10): all compact.
          - Once a seed hits round 10, lock in the best-scoring seed at that
            moment as the permanent lead (full render). This prevents the
            display from jumping between seeds as scores fluctuate.
        """
        viewers = self._ism_viewers

        if len(viewers) == 1:
            only = next(iter(viewers.values()))
            return [only.render()] if only.state.rounds else []

        def _spec(v) -> float:
            if not v.state.rounds:
                return -999.0
            r = v.state.rounds[-1]
            try:
                # Same epsilon the viewer displays and the optimizer
                # maximises. This value only picks which seed panel renders in
                # full, but picking it with a different epsilon from the one on
                # screen could enlarge a seed the displayed curve does not
                # favour.
                if v.metric == "log_gap":
                    return (
                        math.log(r.target_mean + ISM_LOG_GAP_EPSILON)
                        - math.log(r.background_mean + ISM_LOG_GAP_EPSILON)
                    )
                elif v.metric == "ratio":
                    return r.target_mean / (r.background_mean + ISM_RATIO_EPSILON)
                return r.target_mean - r.background_mean
            except Exception:
                return -999.0

        # Lock in lead once any seed reaches LEAD_LOCK_ROUND
        if self._ism_lead_label is None:
            mature = [(lbl, v) for lbl, v in viewers.items()
                      if len(v.state.rounds) >= LEAD_LOCK_ROUND]
            if mature:
                self._ism_lead_label = max(mature, key=lambda lv: _spec(lv[1]))[0]

        # Before lock-in: all compact (not enough data to judge)
        if self._ism_lead_label is None:
            return [v.render_compact() for v in viewers.values()]

        # After lock-in: lead in full, others compact
        components: List[Any] = []
        for label, viewer in viewers.items():
            if label == self._ism_lead_label:
                components.append(viewer.render())
            else:
                components.append(viewer.render_compact())
        return components

    def _render_tool_stream(self, *, calm: bool = False):
        """Keep name, risk, and duration visible even when details won't fit."""
        from rich.table import Table

        show_details = not calm and self.console.width >= 60
        table = Table.grid(padding=(0, 1), expand=True)
        table.add_column("status", width=1)
        if show_details:
            table.add_column("tool", width=25, no_wrap=True, overflow="ellipsis")
        else:
            table.add_column("tool", ratio=1, no_wrap=True, overflow="ellipsis")
        table.add_column("risk", width=6)
        table.add_column("time", width=8, justify="right")
        if show_details:
            table.add_column("detail", ratio=1, no_wrap=True, overflow="ellipsis")

        limit = 1 if calm else 8
        recent = self._tool_events[-limit:]
        # A slow operation can outlive more recent, already finished calls.
        if not any(event.status == "running" for event in recent):
            running = next((event for event in reversed(self._tool_events) if event.status == "running"), None)
            if running is not None:
                recent = [running, *recent[1:]]
        for event in recent:
            # Status icon
            if event.status == "running":
                icon = Text("⣾", style="agcre.info")
            elif event.status == "success":
                icon = Text("✓", style="agcre.ok")
            else:
                icon = Text("✗", style="agcre.bad")

            # Tool name
            tool_text = Text(event.bare_name, style="agcre.txt")

            # Risk tier
            risk_style, _ = RISK_STYLES.get(event.risk_tier, ("agcre.dim", "agcre.dim"))
            risk_text = Text(event.risk_tier, style=risk_style)

            # Elapsed time
            time_text = Text(event.elapsed_str, style="agcre.dim")
            if not show_details:
                table.add_row(icon, tool_text, risk_text, time_text)
                continue

            # Detail: brief input summary
            detail = Text()
            if event.bare_name in ("decima_optimize", "similarity_optimize"):
                target = event.tool_input.get("target_celltype", "?")
                detail.append(f"target={target}", style="agcre.dim")
            elif event.bare_name == "decima_optimize_seeds":
                n_seeds = event.tool_input.get("n_seeds", len(event.tool_input.get("seeds", [])) or 3)
                target = event.tool_input.get("target_celltype", "?")
                detail.append(f"{n_seeds} seeds, target={target}", style="agcre.dim")
            elif event.bare_name == "decima_predict":
                seq = event.tool_input.get("sequence", "")
                detail.append(f"seq={seq[:20]}...", style="agcre.dim") if seq else None
            elif event.result_summary:
                detail.append(event.result_summary[:40], style="agcre.dim")

            detail.plain = " ".join(detail.plain.splitlines())
            table.add_row(icon, tool_text, risk_text, time_text, detail)

        return table

    def _print_tool_failures(self) -> None:
        """Print the reason for each failed tool call of the turn, once.

        A reason that reaches only the live table is cut to 40 characters and
        is gone at the next frame, so a person sees a tool start and vanish
        with nothing to read. A plan-gate denial of an ``Agent`` call left no
        trace at all in a 14.3 MB terminal capture, and an aborted
        ``ledidi_optimize`` left none either (issue #760).

        Identical reasons are counted rather than repeated. One run printed the
        same denial 154 times.
        """
        if not self._tool_failures:
            return
        counts: Dict[Tuple[str, str], int] = {}
        for pair in self._tool_failures:
            counts[pair] = counts.get(pair, 0) + 1
        self.console.print()
        for (name, reason), count in counts.items():
            line = f"{name}: {reason}"
            if count > 1:
                line = f"{line}  (x{count})"
            self.console.print(Text(line, style="agcre.warn"))

    def _print_final_result(self, result) -> None:
        """Print the final design result."""
        self.console.print()
        self.console.print(Rule("[agcre.title]Result[/agcre.title]", style="agcre.border.ok"))

        self.console.print(f"[bold]Status:[/bold] {result.status}")
        if result.error_message and result.error_message != self._turn_error:
            self.console.print(Text(result.error_message, style="agcre.bad"))
        if result.designed_sequence:
            self.console.print(f"[bold]Sequence:[/bold] ({len(result.designed_sequence)} bp)")

            # Color-coded sequence display
            from agenticcre.cli.ism_viewer import BASE_COLORS
            seq_text = Text()
            for i, base in enumerate(result.designed_sequence):
                color = BASE_COLORS.get(base.upper(), "agcre.txt")
                seq_text.append(base, style=color)
                if (i + 1) % 60 == 0:
                    seq_text.append("\n")
            self.console.print(seq_text)

            if result.scores:
                self.console.print()
                for key, val in result.scores.items():
                    if isinstance(val, float):
                        self.console.print(f"  {key}: [agcre.accent2]{val:.4f}[/agcre.accent2]")
                    else:
                        self.console.print(f"  {key}: [agcre.accent2]{val}[/agcre.accent2]")
        self.console.print()
