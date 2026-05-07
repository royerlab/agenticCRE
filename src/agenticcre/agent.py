"""
AgenticCREAgent — Claude Agent SDK client for regulatory element design.

Replaces the custom AgenticCREClient agent loop with the Claude Agent SDK,
gaining native sub-agent orchestration, in-process MCP servers, hooks,
and interactive UX for free.

Usage (batch mode):
    from agenticcre.agent import AgenticCREAgent

    result = await AgenticCREAgent.run(
        "Design a muscle-specific enhancer at 16hpf",
        organism="zebrafish",
    )
    print(result.designed_sequence)
    print(result.reasoning.summary())

Usage (interactive mode):
    async with AgenticCREAgent(organism="zebrafish") as agent:
        await agent.start("Design a muscle-specific enhancer at 16hpf")
        async for msg in agent.stream():
            print(msg)
        result = agent.get_design_result()
"""

import json
import re
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, AsyncIterator, Dict, List, Optional

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    ResultMessage,
    TextBlock,
    ThinkingBlock,
    ToolResultBlock,
    UserMessage,
    ToolUseBlock,
    query,
)

from agenticcre.sdk_agents import get_all_specialists, get_orchestrator_prompt_for_sdk
from agenticcre.hooks import FileLoggingHooks, ReasoningCaptureHooks, _strip_mcp_prefix
from agenticcre.mcp.server_runner import get_stdio_mcp_configs
from agenticcre.sdk.prompts import TOOL_RISK_CLASSIFICATION
from agenticcre.sdk.result import DesignResult, ReasoningTrace


# ---------------------------------------------------------------------------
# M2 helpers — observation log summarization
# ---------------------------------------------------------------------------

def _summarize_args(args: Any, max_len: int = 500) -> str:
    """One-line summary of tool args for the observation log."""
    if not args:
        return ""
    try:
        s = json.dumps(args, default=str, sort_keys=True)
    except (TypeError, ValueError):
        s = str(args)
    return s if len(s) <= max_len else s[: max_len - 3] + "..."


def _summarize_result(content: Any, max_len: int = 1000) -> str:
    """One-line summary of tool result for the observation log."""
    if content is None:
        return ""
    if isinstance(content, list):
        text_parts = []
        for item in content:
            if isinstance(item, dict) and "text" in item:
                text_parts.append(str(item.get("text", "")))
            elif hasattr(item, "text"):
                text_parts.append(str(item.text))
            else:
                text_parts.append(str(item))
        s = " | ".join(text_parts)
    elif isinstance(content, dict):
        try:
            s = json.dumps(content, default=str)
        except (TypeError, ValueError):
            s = str(content)
    elif isinstance(content, str):
        s = content
    else:
        s = str(content)
    return s if len(s) <= max_len else s[: max_len - 3] + "..."


def _find_claude_cli() -> Optional[str]:
    """Find the Claude CLI binary, checking common HPC locations."""
    import shutil
    import os

    # Check if already on PATH
    found = shutil.which("claude")
    if found:
        return found

    # Check known HPC locations
    candidates = [
        os.path.expanduser("~/claude-code/bin/claude"),
        "/hpc/mydata/yang-joon.kim/claude-code/bin/claude",
    ]
    for path in candidates:
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path

    return None  # Let SDK try its bundled version


class AgenticCREAgent:
    """
    Main agent client for regulatory element design using Claude Agent SDK.

    Replaces AgenticCREClient with SDK-native orchestration:
    - 4 in-process MCP servers (prediction, optimization, analysis, discovery)
    - 3 specialist subagents (design, analysis, validation)
    - Reasoning capture via SDK hooks
    - File-based audit logging

    Args:
        organism: Target organism ("zebrafish", "human", "mouse")
        model: Claude model ID (default: "claude-sonnet-4-5")
        verbose: Print progress during execution
        log_dir: Directory for reasoning logs (None to disable)
        max_turns: Maximum agent turns before stopping
        cli_path: Path to Claude CLI binary (auto-detected if None)
        confirm_design_plan: When True (default), the orchestrator prompt
            includes the DESIGN_PLAN_CONFIRMATION block — the agent must
            present its plan via AskUserQuestion before launching
            optimization. In ``query()`` one-shot mode this returns an
            empty answer and the agent stops, so non-interactive runs
            (M6 SLURM batch, autoresearch) should pass False. The
            AMBIGUITY_TRIGGERS block stays either way so the agent can
            still clarify genuine ambiguity when needed.
        clarify_at_start: When True (default, per D-6 in
            docs/design/role-based-agent-refactor-DECISIONS.md), the
            orchestrator opens the session with a single
            ``AskUserQuestion`` call asking four questions (organism /
            celltype + timepoint / downstream experiment / specificity
            tolerance). Same gate semantics as ``confirm_design_plan`` —
            in one-shot ``query()`` mode the answer is empty, so set to
            False for non-interactive runs. When False, the orchestrator
            falls back to documented defaults (zebrafish, transgenic
            reporter, balanced, log_gap) and announces them in its first
            reasoning turn.
    """

    def __init__(
        self,
        organism: str = "zebrafish",
        model: str = "claude-sonnet-4-5",
        verbose: bool = True,
        log_dir: Optional[str] = None,
        max_turns: int = 50,
        cli_path: Optional[str] = None,
        confirm_design_plan: bool = True,
        clarify_at_start: bool = True,
    ):
        self.organism = organism
        self.model = model
        self.verbose = verbose
        self.log_dir = log_dir
        self.max_turns = max_turns
        self.cli_path = cli_path
        self.confirm_design_plan = confirm_design_plan
        self.clarify_at_start = clarify_at_start

        # Session state
        self._session_id = str(uuid.uuid4())[:8]
        self._client: Optional[ClaudeSDKClient] = None
        self._result = DesignResult()
        self._final_text = ""
        self._messages: List[Any] = []

        # M2: reasoning + observation log state
        # _pending_reasoning_blocks: text/thinking emitted since the last tool call;
        #   attached to the next ToolUseBlock as that tool's reasoning.
        # _pending_obs: tool_use_id -> partial observation record awaiting result.
        # _obs_step_counter: monotonic step counter for observation entries.
        self._pending_reasoning_blocks: List[str] = []
        self._pending_obs: Dict[str, Dict[str, Any]] = {}
        self._obs_step_counter: int = 0

        # Stderr capture for debugging CLI issues
        self._stderr_lines: List[str] = []

        # Hooks
        if log_dir:
            self._hooks = FileLoggingHooks(
                log_dir=log_dir,
                session_id=self._session_id,
            )
        else:
            self._hooks = ReasoningCaptureHooks(session_id=self._session_id)

    def _handle_stderr(self, line: str) -> None:
        """Capture CLI stderr for debugging."""
        self._stderr_lines.append(line)
        if self.verbose:
            import sys
            print(f"[CLI] {line}", file=sys.stderr, end="")

    def _build_options(self, goal: str = "") -> ClaudeAgentOptions:
        """Build ClaudeAgentOptions with MCP servers, agents, and hooks."""
        # Initialize hooks session
        if isinstance(self._hooks, FileLoggingHooks):
            self._hooks.start_session(self._session_id, goal, self.model)
        else:
            self._hooks._trace.goal = goal

        # Build env dict: clear CLAUDECODE to allow SDK to spawn CLI
        # (inherited from parent Claude Code sessions via srun/ssh)
        env = {"CLAUDECODE": ""}

        options = ClaudeAgentOptions(
            system_prompt=get_orchestrator_prompt_for_sdk(
                self.organism,
                confirm_design_plan=self.confirm_design_plan,
                clarify_at_start=self.clarify_at_start,
            ),
            model=self.model,
            mcp_servers=get_stdio_mcp_configs(),
            agents=get_all_specialists(self.organism),
            hooks=self._hooks.as_sdk_hooks(),
            allowed_tools=[
                # Built-in tools for orchestration
                "Task",
                "AskUserQuestion",
                "Read",
                # All MCP tools
                "mcp__prediction__*",
                "mcp__optimization__*",
                "mcp__analysis__*",
                "mcp__discovery__*",
                "mcp__synthesis__*",  # M3 (2026-05-04)
            ],
            max_turns=self.max_turns,
            permission_mode="bypassPermissions",
            env=env,
            cli_path=self.cli_path or _find_claude_cli(),
            stderr=self._handle_stderr if self.verbose else None,
        )

        return options

    # -----------------------------------------------------------------
    # Interactive mode (context manager)
    # -----------------------------------------------------------------

    async def __aenter__(self) -> "AgenticCREAgent":
        """Enter async context: connect the SDK client."""
        self._client = ClaudeSDKClient()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Exit async context: disconnect and save logs."""
        if self._client:
            await self._client.disconnect()
            self._client = None

        # Finalize logging
        result = self.get_design_result()
        if isinstance(self._hooks, FileLoggingHooks):
            self._hooks.end_session(result)

    async def start(self, goal: str) -> None:
        """
        Start an interactive session with the given goal.

        Args:
            goal: Design goal (e.g., "Design a muscle-specific enhancer at 16hpf")
        """
        if not self._client:
            raise RuntimeError("Use 'async with AgenticCREAgent() as agent:' for interactive mode")

        options = self._build_options(goal)
        self._client = ClaudeSDKClient(options=options)
        await self._client.connect(prompt=goal)

    async def followup(self, message: str) -> None:
        """
        Send a follow-up message in the current session.

        Args:
            message: Follow-up message text
        """
        if not self._client:
            raise RuntimeError("Call start() first")
        await self._client.query(message)

    async def stream(self) -> AsyncIterator[Any]:
        """
        Stream messages from the current session.

        Yields:
            Message objects (AssistantMessage, ResultMessage, etc.)
        """
        if not self._client:
            raise RuntimeError("Call start() first")

        async for msg in self._client.receive_response():
            self._messages.append(msg)
            self._process_message(msg)
            yield msg

    # -----------------------------------------------------------------
    # Batch mode (one-shot)
    # -----------------------------------------------------------------

    @staticmethod
    async def run(
        goal: str,
        organism: str = "zebrafish",
        model: str = "claude-sonnet-4-5",
        verbose: bool = True,
        log_dir: Optional[str] = None,
        max_turns: int = 50,
        cli_path: Optional[str] = None,
        confirm_design_plan: bool = True,
        clarify_at_start: bool = True,
    ) -> DesignResult:
        """
        Run a one-shot design workflow and return results.

        This is the simplest way to use AgenticCREAgent. Creates a new
        session, runs to completion, and returns the DesignResult.

        Uses ClaudeSDKClient (bidirectional mode) instead of query() to
        ensure hooks work correctly (hooks require bidirectional IPC).

        Args:
            goal: Design goal
            organism: Target organism
            model: Claude model ID
            verbose: Print progress
            log_dir: Logging directory (None to disable)
            max_turns: Maximum turns
            cli_path: Path to Claude CLI
            confirm_design_plan: Set False to suppress the
                DESIGN_PLAN_CONFIRMATION gate (use for one-shot
                ``query()`` runs where ``AskUserQuestion`` returns empty).
            clarify_at_start: Set False to suppress the D-6
                CLARIFICATION_AT_START 4-question gate (same one-shot
                rationale).

        Returns:
            DesignResult with designed sequence, scores, and reasoning trace
        """
        agent = AgenticCREAgent(
            organism=organism,
            model=model,
            verbose=verbose,
            log_dir=log_dir,
            max_turns=max_turns,
            cli_path=cli_path,
            confirm_design_plan=confirm_design_plan,
            clarify_at_start=clarify_at_start,
        )

        options = agent._build_options(goal)

        # Use query() (streaming one-shot) — terminates cleanly after ResultMessage.
        # ClaudeSDKClient.receive_response() was observed to hang on compute nodes.
        # Hooks via IPC were already failing ("Stream closed") so no regression.
        async for msg in query(prompt=goal, options=options):
            agent._messages.append(msg)
            agent._process_message(msg)

            if verbose and isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if isinstance(block, TextBlock):
                        print(block.text[:200])

        # Finalize
        result = agent.get_design_result()
        if isinstance(agent._hooks, FileLoggingHooks):
            agent._hooks.end_session(result)

        return result

    # -----------------------------------------------------------------
    # Result assembly
    # -----------------------------------------------------------------

    def _direct_log(self, record: Dict[str, Any]) -> None:
        """Write a record directly to tool_calls.jsonl (bypasses hook IPC)."""
        if not isinstance(self._hooks, FileLoggingHooks):
            return
        jsonl_path = self._hooks.tool_calls_file
        if jsonl_path is None:
            return
        try:
            Path(jsonl_path).parent.mkdir(parents=True, exist_ok=True)
            with open(jsonl_path, "a") as f:
                f.write(json.dumps(record, default=str) + "\n")
        except Exception as e:
            import sys
            print(f"[logging] _direct_log failed: {e}", file=sys.stderr)

    def _start_observation(self, tool_use_id: str, tool_name: str, tool_input: Any) -> None:
        """Begin an observation log record. Finalized on ToolResultBlock.

        The reasoning is taken from accumulated text/thinking blocks emitted
        since the previous tool call. After binding, the buffer is cleared.
        """
        self._obs_step_counter += 1
        bare_name = _strip_mcp_prefix(tool_name)
        reasoning = " \n\n".join(b.strip() for b in self._pending_reasoning_blocks if b and b.strip())
        self._pending_obs[tool_use_id] = {
            "step": self._obs_step_counter,
            "timestamp": datetime.now().isoformat(),
            "tool": bare_name,
            "args_summary": _summarize_args(tool_input),
            "reasoning": reasoning,
            "risk_tier": TOOL_RISK_CLASSIFICATION.get(bare_name, "MEDIUM"),
            "success": None,
            "duration_s": None,
            "result_summary": None,
            "artifacts": [],
            "_start_time": time.monotonic(),
            "_tool_use_id": tool_use_id,
        }
        # Clear the buffer — these reasoning blocks belong to this tool call.
        self._pending_reasoning_blocks = []

    def _finalize_observation(self, tool_use_id: str, content: Any, is_error: bool = False) -> None:
        """Complete an in-flight observation record and write to disk."""
        if tool_use_id is None:
            return
        obs = self._pending_obs.pop(tool_use_id, None)
        if obs is None:
            return
        start_time = obs.pop("_start_time", None)
        obs.pop("_tool_use_id", None)
        duration_s = None
        if start_time is not None:
            duration_s = round(time.monotonic() - start_time, 3)
        obs["success"] = not is_error
        obs["duration_s"] = duration_s
        obs["result_summary"] = _summarize_result(content)
        if isinstance(self._hooks, FileLoggingHooks):
            self._hooks.write_observation(obs)

    def _process_message(self, msg: Any) -> None:
        """Process a message and extract results.

        Handles ToolResultBlock to capture tool outputs (needed for result
        extraction). Also writes directly to tool_calls.jsonl as a fallback
        when hook IPC callbacks fail (Stream closed errors).
        """
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, TextBlock):
                    self._final_text = block.text
                    # M2: accumulate text as candidate reasoning for next tool call
                    if block.text and block.text.strip():
                        self._pending_reasoning_blocks.append(block.text)
                elif isinstance(block, ToolUseBlock):
                    # M2: bind accumulated reasoning to this tool call
                    reasoning = " \n\n".join(
                        b.strip() for b in self._pending_reasoning_blocks if b and b.strip()
                    )
                    self._result.tool_calls.append({
                        "tool_name": block.name,
                        "tool_input": block.input,
                        "tool_use_id": block.id,
                        "reasoning": reasoning,
                    })
                    self._direct_log({
                        "event": "tool_start",
                        "timestamp": datetime.now().isoformat(),
                        "tool_name": block.name,
                        "tool_use_id": block.id,
                    })
                    # Start observation log entry (clears pending buffer)
                    self._start_observation(block.id, block.name, block.input)
                elif isinstance(block, ThinkingBlock):
                    self._result.reasoning_trace.append(block.thinking)
                    # M2: thinking blocks are also reasoning candidates
                    if block.thinking and block.thinking.strip():
                        self._pending_reasoning_blocks.append(block.thinking)
                elif isinstance(block, ToolResultBlock):
                    # Capture tool output — match back to the originating tool call
                    tool_use_id = getattr(block, "tool_use_id", None)
                    content = getattr(block, "content", None)
                    is_error = getattr(block, "is_error", False)
                    for call in self._result.tool_calls:
                        if call.get("tool_use_id") == tool_use_id:
                            call["tool_output"] = content
                            break
                    self._direct_log({
                        "event": "tool_end",
                        "timestamp": datetime.now().isoformat(),
                        "tool_use_id": tool_use_id,
                        "is_error": is_error,
                    })
                    self._finalize_observation(tool_use_id, content, is_error)

        elif isinstance(msg, ToolResultBlock):
            # ToolResultBlock may also appear as a top-level message in some SDK versions
            tool_use_id = getattr(msg, "tool_use_id", None)
            content = getattr(msg, "content", None)
            is_error = getattr(msg, "is_error", False)
            for call in self._result.tool_calls:
                if call.get("tool_use_id") == tool_use_id:
                    call["tool_output"] = content
                    break
            self._direct_log({
                "event": "tool_end",
                "timestamp": datetime.now().isoformat(),
                "tool_use_id": tool_use_id,
                "is_error": is_error,
            })
            self._finalize_observation(tool_use_id, content, is_error)

        elif isinstance(msg, UserMessage):
            # Primary path: SDK delivers tool results as ToolResultBlock inside
            # UserMessage.content (confirmed behaviour in claude-agent-sdk >= 0.1.x).
            for block in (getattr(msg, "content", None) or []):
                if isinstance(block, ToolResultBlock):
                    tool_use_id = getattr(block, "tool_use_id", None)
                    content = getattr(block, "content", None)
                    is_error = getattr(block, "is_error", False)
                    for call in self._result.tool_calls:
                        if call.get("tool_use_id") == tool_use_id:
                            call["tool_output"] = content
                            break
                    self._direct_log({
                        "event": "tool_end",
                        "timestamp": datetime.now().isoformat(),
                        "tool_use_id": tool_use_id,
                        "is_error": is_error,
                    })
                    self._finalize_observation(tool_use_id, content, is_error)

            # Fallback: older SDK format with tool_use_result dict attribute
            result_data = getattr(msg, "tool_use_result", None)
            if result_data and isinstance(result_data, dict):
                tool_use_id = result_data.get("tool_use_id")
                content = result_data.get("content")
                is_error = result_data.get("is_error", False)
                for call in self._result.tool_calls:
                    if call.get("tool_use_id") == tool_use_id:
                        # Don't overwrite if already captured via content blocks above
                        if "tool_output" not in call:
                            call["tool_output"] = content
                        break
                self._direct_log({
                    "event": "tool_end",
                    "timestamp": datetime.now().isoformat(),
                    "tool_use_id": tool_use_id,
                    "is_error": is_error,
                })

        elif isinstance(msg, ResultMessage):
            self._result.metadata["total_cost_usd"] = getattr(msg, "total_cost_usd", None)
            self._result.metadata["num_turns"] = getattr(msg, "num_turns", None)
            self._result.metadata["duration_ms"] = getattr(msg, "duration_ms", None)
            self._result.metadata["session_id"] = getattr(msg, "session_id", None)

    def _parse_tool_output(self, raw: Any) -> Optional[Dict[str, Any]]:
        """Parse raw tool output into a dict.

        The SDK delivers MCP tool results in three forms depending on version:
        - dict  — already parsed (used in unit tests / older SDK versions)
        - str   — JSON string (most common in real query() runs)
        - list  — content blocks [{"type": "text", "text": "...JSON..."}]
                  or [TextBlock(text="...JSON...")]
        """
        if isinstance(raw, dict):
            return raw
        if isinstance(raw, str):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    return parsed
            except (json.JSONDecodeError, ValueError):
                pass
            return None
        if isinstance(raw, list):
            for item in raw:
                text = None
                if isinstance(item, dict):
                    text = item.get("text")
                elif hasattr(item, "text"):
                    text = item.text
                if text and isinstance(text, str):
                    try:
                        parsed = json.loads(text)
                        if isinstance(parsed, dict):
                            return parsed
                    except (json.JSONDecodeError, ValueError):
                        pass
        return None

    def _extract_results_from_tool_calls(self) -> None:
        """Extract key results from recorded tool calls into DesignResult."""
        for call in self._result.tool_calls:
            tool_name = _strip_mcp_prefix(call.get("tool_name", ""))
            raw_output = call.get("tool_output")
            if raw_output is None:
                continue
            tool_output = self._parse_tool_output(raw_output)
            if tool_output is None:
                continue
            if "error" in tool_output:
                continue
            self._extract_tool_result(tool_name, tool_output)

    def _extract_tool_result(self, tool_name: str, output: Dict[str, Any]) -> None:
        """Extract results from a single tool output into the DesignResult."""
        if tool_name in ("decima_optimize", "ledidi_optimize"):
            self._result.designed_sequence = output.get("best_sequence")
            self._result.target_celltype = output.get("target_celltype")
            self._result.timepoint = output.get("timepoint")
            self._result.scores.update({
                "specificity": output.get("best_score", 0),
                "start_score": output.get("start_score", 0),
                "improvement": output.get("improvement", 0),
                "target_mean": output.get("target_mean", 0),
                "background_mean": output.get("background_mean", 0),
            })
            self._result.status = "designed"
            self._result.success = True

        elif tool_name == "similarity_optimize":
            self._result.designed_sequence = output.get("best_sequence")
            self._result.target_celltype = output.get("target_celltype")
            self._result.timepoint = output.get("timepoint")
            self._result.scores.update({
                "specificity": output.get("best_score", 0),
                "start_score": output.get("start_score", 0),
                "improvement": output.get("improvement", 0),
                "sequence_similarity": output.get("similarity", 0),
            })
            self._result.metadata["optimization_method"] = "similarity_weighted"
            self._result.status = "designed"
            self._result.success = True

        elif tool_name == "multi_init_optimize":
            self._result.designed_sequence = output.get("best_sequence")
            self._result.target_celltype = output.get("target_celltype")
            self._result.timepoint = output.get("timepoint")
            self._result.scores.update({
                "specificity": output.get("best_score", 0),
            })
            self._result.metadata["optimization_method"] = "multi_init"
            self._result.status = "designed"
            self._result.success = True

        elif tool_name == "coda_optimize":
            self._result.designed_sequence = output.get("best_sequence")
            self._result.target_celltype = output.get("target_celltype")
            self._result.scores.update({
                "specificity": output.get("best_score", 0),
            })
            self._result.status = "designed"
            self._result.success = True

        elif tool_name == "ledidi_edit":
            self._result.designed_sequence = output.get("edited_sequence")
            self._result.scores.update({
                "final_score": output.get("final_score", 0),
                "num_edits": output.get("num_edits", 0),
            })
            self._result.status = "designed"
            self._result.success = True

        elif tool_name == "decima_predict":
            self._result.metadata["last_prediction"] = {
                "mean": output.get("mean"),
                "max": output.get("max"),
                "min": output.get("min"),
            }

        elif tool_name == "jaspar_scan":
            self._result.metadata["jaspar_motifs"] = output.get("motifs", [])
            self._result.metadata["n_motifs_found"] = output.get("n_motifs", 0)

        elif tool_name == "polygraph_score":
            scores = output.get("scores", [])
            if scores:
                self._result.scores["naturalness"] = scores[0].get("naturalness", 0)

        elif tool_name == "compute_qc_score":
            # M3: persist the QC report to disk so synthesis_server can read it
            self._result.metadata["qc_report"] = output
            if isinstance(self._hooks, FileLoggingHooks) and self._hooks.session_dir:
                qc_path = self._hooks.session_dir / "qc_report.json"
                try:
                    qc_path.write_text(json.dumps(output, indent=2, default=str))
                except Exception as e:
                    import sys
                    print(f"[logging] qc_report write failed: {e}", file=sys.stderr)

    def _extract_sequence_from_text(self) -> None:
        """Try to extract a designed sequence from the final agent text."""
        if self._result.designed_sequence:
            return  # Already have one from tool calls

        # Look for DNA sequences in the final text (200+ bp of ATCG)
        pattern = r"[ATCG]{100,}"
        matches = re.findall(pattern, self._final_text)
        if matches:
            # Take the longest match
            longest = max(matches, key=len)
            self._result.designed_sequence = longest

    def get_reasoning_trace(self) -> ReasoningTrace:
        """Get the structured reasoning trace from hooks.

        If IPC hooks didn't fire (query() one-shot mode), reconstructs the
        trace from the tool call records captured directly from SDK messages.
        Also rebuilds ``observation_log.jsonl`` (M2) for the same reason.
        """
        self._hooks.rebuild_from_tool_calls(self._result.tool_calls)
        # M2: ensure observation_log.jsonl is populated even when live
        #     emission was incomplete (e.g. log_dir set after some tool calls,
        #     or a previous SDK quirk dropped events).
        if isinstance(self._hooks, FileLoggingHooks) and self._hooks.observation_log_file:
            if not self._hooks.observation_log_file.exists() or \
               self._hooks.observation_log_file.stat().st_size == 0:
                self._hooks.rebuild_observation_log_from_tool_calls(
                    self._result.tool_calls
                )
        return self._hooks.get_trace()

    def get_design_result(self) -> DesignResult:
        """
        Assemble and return the final DesignResult.

        Combines information from:
        - Tool call results (sequences, scores)
        - Agent text output (if no tool-extracted sequence)
        - Reasoning trace from hooks
        """
        # Try extracting from tool outputs
        self._extract_results_from_tool_calls()

        # Fallback: try extracting from text
        self._extract_sequence_from_text()

        # Attach reasoning trace
        self._result.reasoning = self.get_reasoning_trace()

        # Set status if still pending
        if self._result.status == "pending":
            if self._result.designed_sequence:
                self._result.status = "designed"
                self._result.success = True
            elif self._result.tool_calls:
                self._result.status = "completed"
                self._result.success = True
            else:
                self._result.status = "completed"

        return self._result
