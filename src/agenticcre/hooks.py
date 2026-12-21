"""
SDK hook implementations for reasoning capture and file logging.

Provides two hook classes that integrate with the Claude Agent SDK's
hook system (PreToolUse, PostToolUse, SubagentStart, SubagentStop):

- ReasoningCaptureHooks: Builds a ReasoningTrace from tool use events
- FileLoggingHooks: Wraps ReasoningCaptureHooks + writes to disk

Usage:
    from agenticcre.hooks import FileLoggingHooks

    hooks = FileLoggingHooks(log_dir="logs/")
    # Pass hooks dict to ClaudeAgentOptions
    options = ClaudeAgentOptions(hooks=hooks.as_sdk_hooks())
"""

import hashlib
import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from agenticcre.tool_results import (
    parse_tool_output,
    tool_call_error,
    tool_call_outcome,
)
from agenticcre.sdk.prompts import TOOL_RISK_CLASSIFICATION
from agenticcre.sdk.result import (
    Confidence,
    DesignResult,
    ReasoningStep,
    ReasoningTrace,
    TaskCategory,
)


def _strip_mcp_prefix(tool_name: str) -> str:
    """
    Strip the MCP server prefix from a tool name.

    Converts 'mcp__prediction__decima_predict' → 'decima_predict'.
    Leaves non-MCP names unchanged.
    """
    if tool_name.startswith("mcp__"):
        parts = tool_name.split("__", 2)
        if len(parts) == 3:
            return parts[2]
    return tool_name


def _categorize_tool(tool_name: str) -> TaskCategory:
    """Infer task category from tool name."""
    name = _strip_mcp_prefix(tool_name)

    optimization_tools = {
        "decima_optimize", "similarity_optimize", "multi_init_optimize",
        "ledidi_edit", "ledidi_optimize", "ledidi_compare_to_ism",
        "mammalian_optimize",
    }
    prediction_tools = {
        "decima_predict", "mammalian_predict",
    }
    analysis_tools = {
        "jaspar_scan", "get_jaspar_motif_info", "summarize_motif_hits",
        "tfmodisco_discover", "interpret_tfmodisco_results",
        "validate_motifs", "get_known_markers", "compare_to_literature",
        "quick_ood_score", "batch_ood_analysis",
        "polygraph_score", "compare_naturalness",
        "motif_scan", "motif_interpret",
        "score_motif_windows",
    }
    discovery_tools = {
        "atlas_search", "atlas_info", "atlas_check_local", "atlas_download",
        "list_available_species", "atac_check_availability", "atac_peaks_near_tss",
        "refine_promoter_boundaries", "de_analysis", "list_available_celltypes",
        "extract_promoters", "extract_genomic_sequences", "get_tss_coordinates", "mammalian_known_cres",
        "peaks_from_de_genes", "zebrahub_list_datasets", "zebrahub_list_celltypes", "zebrahub_de_genes",
    }
    lookup_tools = {
        "decima_list_celltypes", "decima_filter_tasks",
        "mammalian_list_celltypes",
        "get_similarity_weights", "compare_candidates", "rank_candidates",
    }

    if name in optimization_tools:
        return TaskCategory.DESIGN
    elif name in prediction_tools:
        return TaskCategory.VALIDATION
    elif name in analysis_tools:
        return TaskCategory.ANALYSIS
    elif name in discovery_tools:
        return TaskCategory.DISCOVERY
    elif name in lookup_tools:
        return TaskCategory.EXPLORATION
    else:
        return TaskCategory.EXPLORATION


def _load_role_reasoning_queues(
    session_dir: Optional[Path], role: str,
) -> Dict[str, List[str]]:
    """Read ``{role}_reasoning.jsonl`` (the untruncated record-step log
    that the ``record_step`` MCP tool writes directly to disk) and
    build a queue of ``intended_tool -> [reasoning, ...]`` in temporal
    order.

    This is the AUTHORITATIVE source for sub-agent reasoning — far
    better than re-parsing ``observation_log.args_summary`` because:
    (1) it is not truncated to 500 chars, (2) it is written directly
    by the in-process MCP tool with no SDK serialization losses.
    """
    queues: Dict[str, List[str]] = {}
    if session_dir is None:
        return queues
    path = session_dir / f"{role}_reasoning.jsonl"
    if not path.exists():
        return queues
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        intended = (r.get("intended_tool") or "").strip()
        reasoning = (r.get("reasoning") or "").strip()
        if intended and reasoning:
            queues.setdefault(intended, []).append(reasoning)
    return queues


def _extract_reasoning_from_record_step(rec: Dict[str, Any]) -> str:
    """Fallback path: pull ``reasoning`` out of a ``record_step``
    observation_log entry's ``args_summary`` field. Works only when the
    full args (role + reasoning + intended_tool + intended_args_summary)
    serialize to under 500 chars — for longer reasoning this returns ""
    and the caller should fall back to the untruncated
    ``{role}_reasoning.jsonl`` source via ``_load_role_reasoning_queues``.

    Returns empty string on parse failure — never raises.
    """
    args = rec.get("args_summary")
    if not args:
        return ""
    if isinstance(args, dict):
        return str(args.get("reasoning", "") or "")
    if not isinstance(args, str):
        return ""
    try:
        parsed = json.loads(args)
    except (json.JSONDecodeError, TypeError):
        return ""
    if isinstance(parsed, dict):
        return str(parsed.get("reasoning", "") or "")
    return ""


def _merge_record_step_into_next(
    records: List[Dict[str, Any]],
    reasoning_queues: Optional[Dict[str, List[str]]] = None,
) -> List[Dict[str, Any]]:
    """Build a per-role observation log with ``record_step`` entries
    stripped and their reasoning attached to the next sibling tool
    call from the same sub-agent.

    Two paths:

    1. **Queue path (modern, preferred)** — when ``reasoning_queues``
       is non-empty, the per-role ``{role}_reasoning.jsonl`` written
       by the ``record_step`` MCP tool is treated as the authoritative
       (untruncated) source. We match by ``intended_tool`` only —
       never use a "next call gets the pending reasoning" fallback,
       because that would attach a record_step's reasoning to an
       unrelated tool when ``intended_tool`` doesn't match the next
       call (e.g. agent records intent to call ``de_analysis`` but
       calls ``atac_check_availability`` first).

    2. **Inline-args fallback (legacy)** — used when no queue file
       exists at all (older sessions, or sessions where
       ``AGENTICCRE_SESSION_DIR`` was unset). Walks records in order;
       each ``record_step``'s embedded reasoning attaches to the
       next non-``record_step`` entry. Lossy for reasoning over 500
       chars (truncated by ``_summarize_args``), but better than
       nothing.
    """
    queues = reasoning_queues or {}
    has_queue_file = bool(queues)
    merged: List[Dict[str, Any]] = []
    pending_legacy: Optional[str] = None

    for rec in records:
        tool = rec.get("tool", "")
        if tool == "record_step":
            if not has_queue_file:
                extracted = _extract_reasoning_from_record_step(rec)
                if extracted:
                    pending_legacy = extracted
            continue

        existing = (rec.get("reasoning") or "").strip()
        new_reasoning: Optional[str] = None

        if has_queue_file:
            queue = queues.get(tool)
            if queue:
                new_reasoning = queue.pop(0)
        elif pending_legacy is not None:
            new_reasoning = pending_legacy
            pending_legacy = None

        if new_reasoning and not existing:
            rec = dict(rec)
            rec["reasoning"] = new_reasoning

        merged.append(rec)
    return merged


class ReasoningCaptureHooks:
    """
    Captures reasoning information from SDK hook events into a ReasoningTrace.

    Implements SDK hook callbacks for PreToolUse, PostToolUse, SubagentStart,
    and SubagentStop events. Each tool use creates a ReasoningStep with
    risk tier, timing, and outcome information.
    """

    def __init__(self, session_id: str = "", goal: str = ""):
        self._trace = ReasoningTrace(session_id=session_id, goal=goal)
        self._step_counter = 0
        self._pending_steps: Dict[str, ReasoningStep] = {}  # tool_use_id → step
        self._start_times: Dict[str, float] = {}  # tool_use_id → time
        self._steps_by_tool_id: Dict[str, ReasoningStep] = {}

    @property
    def trace(self) -> ReasoningTrace:
        """Get the current reasoning trace."""
        return self._trace

    def get_trace(self) -> ReasoningTrace:
        """Get the current reasoning trace (alias)."""
        return self._trace

    async def pre_tool_use(
        self,
        input_data: Dict[str, Any],
        tool_use_id: Optional[str],
        context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        SDK hook: called before a tool is executed.

        Creates a ReasoningStep with risk tier and records start time.
        """
        tool_name = input_data.get("tool_name", "unknown")
        tool_input = input_data.get("tool_input", {})
        bare_name = _strip_mcp_prefix(tool_name)
        risk_tier = TOOL_RISK_CLASSIFICATION.get(bare_name, "MEDIUM")

        self._step_counter += 1
        step = ReasoningStep(
            step_number=self._step_counter,
            task_category=_categorize_tool(tool_name),
            specific_goal=f"Call {bare_name}",
            chosen_tool=bare_name,
            tool_rationale=f"Tool call via SDK (risk: {risk_tier})",
            risk_tier=risk_tier,
            outcome="pending",
        )

        uid = tool_use_id or str(self._step_counter)
        self._pending_steps[uid] = step
        self._steps_by_tool_id[uid] = step
        self._start_times[uid] = time.monotonic()

        self._trace.add_step(step)

        # Return empty dict — no modifications to the tool call
        return {}

    async def post_tool_use(
        self,
        input_data: Dict[str, Any],
        tool_use_id: Optional[str],
        context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        SDK hook: called after a tool finishes successfully.

        PostToolUseHookInput fields: tool_name, tool_input, tool_response, tool_use_id.
        Note: PostToolUse is only called on success; failures go to PostToolUseFailure.
        """
        uid = input_data.get("tool_use_id", "") or tool_use_id or ""
        step = self._pending_steps.pop(uid, None)
        start_time = self._start_times.pop(uid, None)

        if step is not None:
            step.outcome = "success"

            # Extract brief outcome details from tool_response (SDK v0.1.45 field name)
            tool_response = input_data.get("tool_response", "")
            if isinstance(tool_response, str) and len(tool_response) > 200:
                step.outcome_details = tool_response[:200] + "..."
            elif isinstance(tool_response, str):
                step.outcome_details = tool_response

            if start_time is not None:
                duration_s = time.monotonic() - start_time
                step.outcome_details = (
                    f"[{duration_s:.1f}s] {step.outcome_details}"
                )

        return {}

    async def post_tool_use_failure(
        self,
        input_data: Dict[str, Any],
        tool_use_id: Optional[str],
        context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        SDK hook: called when a tool fails.

        PostToolUseFailureHookInput fields: tool_name, tool_input, tool_use_id, error.
        """
        uid = input_data.get("tool_use_id", "") or tool_use_id or ""
        step = self._pending_steps.pop(uid, None)
        start_time = self._start_times.pop(uid, None)

        if step is not None:
            step.outcome = "failure"
            error_msg = input_data.get("error", "unknown error")
            if isinstance(error_msg, str) and len(error_msg) > 200:
                step.outcome_details = error_msg[:200] + "..."
            else:
                step.outcome_details = str(error_msg)

            if start_time is not None:
                duration_s = time.monotonic() - start_time
                step.outcome_details = (
                    f"[{duration_s:.1f}s] {step.outcome_details}"
                )

        return {}

    async def on_subagent_start(
        self,
        input_data: Dict[str, Any],
        tool_use_id: Optional[str],
        context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """SDK hook: called when a subagent Task is started.

        SubagentStartHookInput fields: agent_id, agent_type.
        """
        agent_type = input_data.get("agent_type", "unknown")
        agent_id = input_data.get("agent_id", tool_use_id or "unknown")
        self._trace.metadata.setdefault("delegations", []).append({
            "agent_type": agent_type,
            "agent_id": agent_id,
            "started_at": datetime.now().isoformat(),
        })
        return {}

    async def on_subagent_stop(
        self,
        input_data: Dict[str, Any],
        tool_use_id: Optional[str],
        context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """SDK hook: called when a subagent Task completes.

        SubagentStopHookInput fields: agent_id, agent_type, agent_transcript_path.

        The ``agent_transcript_path`` is captured so we can parse the
        sub-agent's full conversation later (in
        ``finalize_subagent_observation_logs``) and produce per-role
        observation logs + back-fill the main observation_log's empty
        reasoning fields. Sub-agent text/thinking blocks don't reach
        the parent's hooks, so the transcript file is the only way to
        recover their reasoning.
        """
        agent_id = input_data.get("agent_id", tool_use_id or "")
        agent_transcript_path = input_data.get("agent_transcript_path")
        delegations = self._trace.metadata.get("delegations", [])
        for d in delegations:
            if d.get("agent_id") == agent_id and "completed_at" not in d:
                d["completed_at"] = datetime.now().isoformat()
                if agent_transcript_path:
                    d["agent_transcript_path"] = agent_transcript_path
                break
        return {}

    @staticmethod
    def _has_live_reasoning(tool_calls: list) -> bool:
        """True iff at least one recorded tool call carries non-empty live
        reasoning text captured by ``AgenticCREAgent._process_message``.

        This is the signal the final-text capture hinges on: in ``query()`` one-shot mode
        the SDK IPC hooks fire "Stream closed" so ``self._trace`` is empty,
        but the genuine per-call reasoning was still captured live and lives
        on each ``tool_calls[*]["reasoning"]``. When present we build a
        FAITHFUL trace from it instead of the boilerplate fallback.
        """
        return any(
            (call.get("reasoning") or "").strip() for call in tool_calls
        )

    def build_trace_from_live_tool_calls(self, tool_calls: list) -> None:
        """Merge captured calls, preserving live hook rationale by tool ID."""
        self._merge_tool_calls(tool_calls, faithful=True)

    def _merge_tool_calls(self, tool_calls: list, faithful: bool) -> None:
        for index, call in enumerate(tool_calls):
            uid = call.get("tool_use_id") or f"stream-call-{index}"
            outcome = tool_call_outcome(call)
            step = self._steps_by_tool_id.get(uid)
            if step is not None:
                # A late result must update a reconstructed pending step. A
                # missing streamed result must not erase a completed hook.
                if outcome != "pending":
                    step.outcome = outcome
                    if outcome == "failure":
                        step.outcome_details = tool_call_error(call)
                continue
            tool_name = call.get("tool_name", "unknown")
            bare_name = _strip_mcp_prefix(tool_name)
            risk_tier = TOOL_RISK_CLASSIFICATION.get(bare_name, "MEDIUM")
            rationale = (call.get("reasoning") or "").strip()
            if not rationale:
                rationale = (
                    f"(no reasoning captured for this call; risk: {risk_tier})" if faithful else
                    f"Reconstructed from message stream (IPC hooks inactive, risk: {risk_tier})"
                )
            step = ReasoningStep(
                step_number=len(self._trace.steps) + 1,
                task_category=_categorize_tool(tool_name),
                specific_goal=f"Call {bare_name}", chosen_tool=bare_name,
                tool_rationale=rationale, risk_tier=risk_tier, outcome=outcome,
                outcome_details=tool_call_error(call) or "",
            )
            self._trace.add_step(step)
            self._steps_by_tool_id[uid] = step
        self._step_counter = max(self._step_counter, len(self._trace.steps))

    def rebuild_from_tool_calls(self, tool_calls: list) -> None:
        """Fill gaps and late outcomes without freezing a prior snapshot."""
        self._merge_tool_calls(tool_calls, faithful=self._has_live_reasoning(tool_calls))

    def as_sdk_hooks(self) -> Dict[str, list]:
        """
        Convert to SDK hooks dict format for ClaudeAgentOptions.

        Returns:
            Dict mapping HookEvent strings to lists of HookMatcher-like dicts
        """
        from claude_agent_sdk import HookMatcher

        return {
            "PreToolUse": [HookMatcher(hooks=[self.pre_tool_use])],
            "PostToolUse": [HookMatcher(hooks=[self.post_tool_use])],
            "PostToolUseFailure": [HookMatcher(hooks=[self.post_tool_use_failure])],
            "SubagentStart": [HookMatcher(hooks=[self.on_subagent_start])],
            "SubagentStop": [HookMatcher(hooks=[self.on_subagent_stop])],
        }


DESIGNS_FILE = "designs.jsonl"

# Tools whose return carries a designed sequence.
SEQUENCE_TOOLS = frozenset({
    "decima_optimize",
    "decima_optimize_seeds_wait",
    "similarity_optimize",
    "multi_init_optimize",
    "grelu_optimize",
    "ledidi_edit",
    "ledidi_optimize",
    "optimize_sequence",
})

# The keys a sequence arrives under, in the order they are read. The
# first key that holds DNA wins.
SEQUENCE_KEYS = (
    "edited_sequence",
    "optimized_sequence",
    "best_sequence",
    "sequence",
)

# Score fields copied beside the sequence when the same return has them.
SEQUENCE_SCORE_KEYS = (
    "best_score",
    "final_score",
    "start_score",
    "num_edits",
    "target_activity",
    "background_activity",
    "objective_mode",
)

_DNA_LETTERS = frozenset("ACGTNacgtn")


def find_designed_sequence(payload: Any) -> Optional[tuple]:
    """Return ``(key, sequence)`` from an optimizer payload, else None.

    Reads the first key of ``SEQUENCE_KEYS`` whose value is a non-empty
    string of DNA letters. A payload with no such key returns None.
    """
    if not isinstance(payload, dict):
        return None
    for key in SEQUENCE_KEYS:
        value = payload.get(key)
        if isinstance(value, str) and value and set(value) <= _DNA_LETTERS:
            return key, value
    return None


class FileLoggingHooks:
    """
    File-based logging hooks that wrap ReasoningCaptureHooks.

    Creates a session directory with structured log files:
    - metadata.json: Session metadata
    - tool_calls.jsonl: Streaming tool call event log (start/end events)
    - observation_log.jsonl: Structured per-tool-call records with reasoning
      Each line is a fully-populated record:
        {step, timestamp, tool, args_summary, result_summary, reasoning,
         risk_tier, success, duration_s, artifacts}
      The reasoning field captures the LLM's textual rationale immediately
      preceding the tool call. This is the substrate for biologist
      evaluation of the agent's reasoning quality.
    - reasoning_trace.json: Complete reasoning trace (legacy ReasoningStep)
    - transcript.md: Human-readable transcript
    - methods_summary.md: Publication-ready methods section
    """

    def __init__(
        self,
        log_dir: Optional[str] = None,
        session_id: str = "",
        goal: str = "",
    ):
        self.log_dir = Path(log_dir) if log_dir else None
        self.session_dir: Optional[Path] = None
        self.tool_calls_file: Optional[Path] = None
        self.observation_log_file: Optional[Path] = None
        # Why a sequence an optimizer returned did not reach designs.jsonl.
        # The write is a side channel, so it never raises into the run.
        self._designs_errors: List[str] = []
        self._previous_session_dir_env: Optional[str] = None
        self._had_previous_session_dir_env = False
        self._owns_session_dir_env = False

        # What this session has already written to tool_calls.jsonl, and
        # what it refused. Two writers append to that file: these hooks, and
        # AgenticCREAgent._direct_log, which exists as a fallback for the
        # runs where hook IPC dies ("Stream closed"). Nothing told the
        # fallback to stand down when the hooks work, so a healthy run
        # wrote every call twice. See issue #745.
        self._reset_tool_record_state()

        # The orchestrator's final SDK assistant text.
        # AgenticCREAgent pushes this via ``set_final_text`` before
        # ``end_session`` so the answer survives as ``final_text.md`` even
        # without the matrix runner (which previously was the only writer).
        self.final_text: str = ""

        # Delegate reasoning capture
        self._reasoning = ReasoningCaptureHooks(session_id=session_id, goal=goal)

    @property
    def trace(self) -> ReasoningTrace:
        return self._reasoning.trace

    def get_trace(self) -> ReasoningTrace:
        return self._reasoning.get_trace()

    def start_session(self, session_id: str, goal: str, model: Optional[str] = None):
        """Initialize session directory and metadata."""
        self._reasoning._trace.session_id = session_id
        self._reasoning._trace.goal = goal

        if not self.log_dir:
            return

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.session_dir = self.log_dir / f"session_{timestamp}_{session_id}"
        self.session_dir.mkdir(parents=True, exist_ok=True)
        self.tool_calls_file = self.session_dir / "tool_calls.jsonl"
        self.observation_log_file = self.session_dir / "observation_log.jsonl"
        self._reset_tool_record_state()

        # The `record_step` MCP tool reads this env
        # var to locate where to append the per-role reasoning JSONL.
        # Setting it here means in-process MCP servers see the same dir
        # that observation_log lives in, even when the sub-agent runs in
        # a separate SDK conversation context.
        import os as _os
        if not self._owns_session_dir_env:
            self._had_previous_session_dir_env = "AGENTICCRE_SESSION_DIR" in _os.environ
            self._previous_session_dir_env = _os.environ.get("AGENTICCRE_SESSION_DIR")
            self._owns_session_dir_env = True
        _os.environ["AGENTICCRE_SESSION_DIR"] = str(self.session_dir)

        metadata = {
            "session_id": session_id,
            "goal": goal,
            "model": model,
            "start_time": datetime.now().isoformat(),
        }
        with open(self.session_dir / "metadata.json", "w") as f:
            json.dump(metadata, f, indent=2)

    def _reset_tool_record_state(self) -> None:
        """Forget which tool_calls.jsonl records this session has written."""
        # Call ids that already have a ``tool_start`` in the file.
        self._tool_starts: set = set()
        # Call id -> True when a closing record in the file reports an error.
        self._tool_closes: Dict[str, bool] = {}
        # Call ids that already have a ``tool_failure`` in the file.
        self._tool_failures: set = set()
        # Records refused by ``append_tool_record``, by reason. ``end_session``
        # writes these counts to metadata.json, so a change that starts
        # refusing real records shows as a number and not as clean data.
        # ``merge_declined`` counts refused duplicates whose fields the
        # merge below would not trust the file enough to add. It counts
        # every path that CAN lose a field, which is not the same as the
        # number of fields lost: the no-span and digest-mismatch paths
        # increment before ``extra`` is computed, so some of what they count
        # had nothing to add. Only the fstat path is counted after ``extra``
        # is known non-empty. The point is that a declined merge shows as a
        # number instead of as clean data.
        self.tool_record_drops: Dict[str, int] = {
            "duplicate": 0, "unidentified": 0, "merge_declined": 0,
        }
        # (event, call id) -> (byte offset, byte length, sha256 hex) of that
        # record's line in the file, so a refused duplicate can add its
        # fields to it and the gate can check the bytes are still its own.
        self._tool_record_spans: Dict[tuple, tuple] = {}

    def _is_duplicate_tool_record(self, record: Dict[str, Any]) -> bool:
        """Return True when the file already holds what this record says.

        A record with no ``tool_use_id`` cannot be paired with another
        record, so it is never a duplicate. Otherwise a call gets one
        ``tool_start`` and one closing record, with two exceptions that
        keep information a reader needs:

        - a ``tool_failure`` goes to the file after a ``tool_end`` closed
          the call, because it carries the error text;
        - a ``tool_end`` that reports an error goes to the file after a
          close that reported none, so an earlier success record never
          hides a failure.
        """
        use_id = record.get("tool_use_id")
        if use_id is None:
            return False
        event = record.get("event")
        if event == "tool_start":
            return use_id in self._tool_starts
        if event == "tool_failure":
            return use_id in self._tool_failures
        if event == "tool_end":
            if use_id not in self._tool_closes:
                return False
            reports_new_error = (
                record.get("is_error") is True and not self._tool_closes[use_id]
            )
            return not reports_new_error
        return False

    def _merge_into_written_record(self, record: Dict[str, Any]) -> bool:
        """Add the fields a refused duplicate carries to the line already written.

        Return True when the line changed. A field is added only when the
        written record lacks it or holds None there: the first record keeps
        every value it wrote.

        The line grows, so the lines after it move. The new line and
        everything after it go to the file in one write, and the remembered
        positions of the later records move by the same amount.

        The gate trusts its remembered position only after it reads the
        bytes there and finds the record it wrote. When something else has
        changed the file, the merge does nothing. Losing the extra fields
        is the lesser harm; a merged line written over another record
        would corrupt the log.
        """
        event = record.get("event")
        use_id = record.get("tool_use_id")
        span_key = (event, use_id)
        if event == "tool_end" and span_key not in self._tool_record_spans:
            # The close on file is the failure record.
            span_key = ("tool_failure", use_id)
        span = self._tool_record_spans.get(span_key)
        if span is None:
            self.tool_record_drops["merge_declined"] += 1
            return False
        offset, length, digest = span

        try:
            with open(self.tool_calls_file, "r+b") as f:
                f.seek(offset)
                raw = f.read(length)
                # The exact bytes this gate wrote, not the record's identity.
                # event + tool_use_id + length does NOT single out a record:
                # a clean close and an error close of one call share the
                # event and the id, can be the same length, and disagree on
                # is_error. They are opposites, so adding missing keys to the
                # wrong one is not "still correct" (issue #781).
                #
                # NOT reachable through ``append_tool_record`` today, and two
                # reviewers measured that separately. The span for a key is
                # rewritten on every append with that key, so the clean and
                # error closes never both answer to one live span; and a
                # natural clean/error pair differs by ``false``/``true`` and
                # by timestamp, so it does not share a byte length either.
                # Both arguments are read from the code, which is what a
                # later reader can check. An earlier draft of this comment
                # also cited a 500-trial randomised harness; that harness is
                # not in this tree, so its seed proved nothing to anyone and
                # the citation is gone.
                # Reaching the state needs a writer outside this gate. The
                # check is kept because a span key that CAN collide is worth
                # pinning to bytes, not because it repairs a live fault.
                if hashlib.sha256(raw).hexdigest() != digest:
                    self.tool_record_drops["merge_declined"] += 1
                    return False
                written = json.loads(raw)
                extra = {
                    k: v for k, v in record.items()
                    if v is not None and written.get(k) is None
                }
                if not extra:
                    return False
                written.update(extra)
                new_line = (json.dumps(written, default=str) + "\n").encode("utf-8")
                rest = f.read()
                # Everything after the record, as it was a moment ago. If the
                # file is longer than what has been read, something appended
                # between the two reads and `rest` does not hold it. Writing
                # new_line + rest would end before those bytes, and the
                # truncate that used to follow deleted them -- ALL of them,
                # not "up to the growth": measured, a 136-byte append left 0
                # of 136 and a 10-byte append left 0 of 10, with 0 unparseable
                # lines afterwards, so no reader could tell. Declining is this
                # method's stated policy everywhere else (issue #781).
                #
                # WHAT THIS DOES NOT COVER, measured by review, so that no
                # reader takes the window for closed:
                #   * the WRITE half. fstat runs before the seek and write
                #     below, and an append landing in that gap is lost. HOW it
                #     is lost depends on which way the merged line changes
                #     size, and the two outcomes are not equally visible.
                #
                #     When the line GROWS, the append is overwritten for its
                #     first ``shift`` bytes and the shrink-only truncate
                #     leaves the remainder, so a TORN line stays on disk:
                #     184 -> 301 bytes, 1 unparseable line, append still
                #     present.
                #
                #     When the line SHRINKS, the truncate below fires at the
                #     write position and the append is deleted WHOLE, with no
                #     torn line to find: 184 -> 182 bytes, 0 unparseable, the
                #     135-byte append gone. That is the #781 defect itself,
                #     unchanged in this window. A reader must not take the
                #     torn-line case as the worst residual.
                #
                #     Both measured with two records carrying a null
                #     ``tool_name``, a 135-byte outside append fired from a
                #     patched ``os.fstat``, and a duplicate adding
                #     ``agent_role`` to grow or ``tool_name: ""`` to shrink.
                #
                #     A clean parse count is not evidence of repair, and a
                #     separate measurement on an outside TRUNCATION shows why.
                #     Three points, the outside writer cutting 40 bytes
                #     mid-record the instant ``rest`` is read, same fixture:
                #       this code  184 -> 144 (1 bad) -> 144 (1 bad), declined
                #       old code   184 -> 144 (1 bad) -> 211 (0 bad), merged
                #     The old merge reached 0 by writing its stale
                #     pre-truncation ``rest`` back OVER the damage, which
                #     grows the file past where it started (184 + 27, the
                #     ``agent_role`` shift). The torn line is the outside
                #     writer's; the old code erased the evidence of it, and
                #     this code leaves it.
                #
                #     Consequence to know either way:
                #     `scripts/check_design_acceptance.py` raises
                #     ContractError on a JSONDecodeError, so a logging race
                #     now fails the acceptance gate where it used to pass it
                #     -- on a file that genuinely holds a torn record.
                #   * ``rest``, which is replayed from the read above with no
                #     check. A writer that changes a LATER record at equal
                #     size is invisible to a size comparison and its change is
                #     reverted by the write below.
                # Closing either needs an exclusive lock the appender also
                # takes, or an append-only design that never rewrites.
                if os.fstat(f.fileno()).st_size != offset + length + len(rest):
                    self.tool_record_drops["merge_declined"] += 1
                    return False
                f.seek(offset)
                f.write(new_line + rest)
                # Truncate only when the line SHRANK. This DOES fire:
                # ``extra`` takes a key whose written value is JSON ``null``,
                # and ``written.update`` replaces those four characters with
                # the duplicate's value, which can be shorter. Measured
                # through the public API: 184 -> 182 bytes, both lines still
                # parsing, from a record whose ``tool_name`` was null
                # (``agent.py`` writes null there whenever
                # ``_tool_name_for`` returns None). Real tool names are long,
                # so a real shrink is rare, not impossible. Without this
                # branch such a merge leaves a tail of the old line behind;
                # with the UNCONDITIONAL truncate that used to sit here, the
                # bytes appended above were deleted.
                if len(new_line) < length:
                    f.truncate()
        except (OSError, ValueError, AttributeError):
            # Unreadable file, or bytes that are not the record this gate
            # wrote. Leave the file as it is.
            self.tool_record_drops["merge_declined"] += 1
            return False

        shift = len(new_line) - length
        self._tool_record_spans[span_key] = (
            offset, len(new_line), hashlib.sha256(new_line).hexdigest(),
        )
        for key, (start, size, key_digest) in list(self._tool_record_spans.items()):
            if start > offset:
                self._tool_record_spans[key] = (start + shift, size, key_digest)
        return True

    def append_tool_record(self, record: Dict[str, Any]) -> bool:
        """Append one record to tool_calls.jsonl. Return True when it was written.

        Every writer that appends to that file during a run goes through
        this method, so the file holds one ``tool_start`` and one closing
        record per tool call. ``end_session`` holds one more writer. It
        creates the file only when no record reached it during the run, so
        it cannot write a duplicate.

        The hooks and ``AgenticCREAgent._direct_log`` both write, in an
        order the SDK decides, and the first of the two wins the line.
        Before this gate the file held about four records per call
        (issue #745).

        The second record is refused as a line, but the fields only it
        carries are added to the line already written. The hook record
        names no role and the agent record does, so refusing the agent
        record outright removed ``agent_role`` and ``agent_id`` from every
        sub-agent call.

        A record that names no tool and carries no ``tool_use_id`` tells a
        reader nothing, so it is refused. The exception is such a record
        that reports an error. ``scripts/check_design_acceptance.py`` fails
        a session on any record with ``is_error`` True, with or without an
        id, so that record is written. ``tool_record_drops`` counts each
        refusal by reason.
        """
        if not self.tool_calls_file:
            return False
        if (
            not record.get("tool_use_id")
            and not record.get("tool_name")
            and record.get("is_error") is not True
        ):
            self.tool_record_drops["unidentified"] += 1
            return False
        if self._is_duplicate_tool_record(record):
            self.tool_record_drops["duplicate"] += 1
            self._merge_into_written_record(record)
            return False

        line = (json.dumps(record, default=str) + "\n").encode("utf-8")
        with open(self.tool_calls_file, "ab") as f:
            f.seek(0, 2)
            offset = f.tell()
            f.write(line)

        use_id = record.get("tool_use_id")
        if use_id is not None:
            event = record.get("event")
            self._tool_record_spans[(event, use_id)] = (
                offset, len(line), hashlib.sha256(line).hexdigest(),
            )
            if event == "tool_start":
                self._tool_starts.add(use_id)
            elif event == "tool_failure":
                self._tool_failures.add(use_id)
                self._tool_closes[use_id] = True
            elif event == "tool_end":
                self._tool_closes[use_id] = (
                    self._tool_closes.get(use_id, False)
                    or record.get("is_error") is True
                )
        return True

    async def pre_tool_use(
        self,
        input_data: Dict[str, Any],
        tool_use_id: Optional[str],
        context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Delegate to reasoning capture, then log."""
        result = await self._reasoning.pre_tool_use(input_data, tool_use_id, context)

        # Stream tool call start to JSONL
        self.append_tool_record({
            "event": "tool_start",
            "timestamp": datetime.now().isoformat(),
            "tool_name": input_data.get("tool_name", "unknown"),
            "tool_use_id": tool_use_id,
        })

        return result

    def record_designed_sequence(
        self,
        tool_name: str,
        tool_use_id: Optional[str],
        tool_response: Any,
    ) -> Optional[Path]:
        """Append a sequence an optimizer just returned to ``designs.jsonl``.

        The record reaches the disk before the tool call returns, so a
        later failure cannot discard the design. ``_save_results`` reads
        this file when the finished run carries no sequence of its own.

        Returns the path written, or None when there was nothing to write.
        A failure here is recorded and swallowed. A side-channel write must
        never fail an optimizer call.
        """
        if self.session_dir is None:
            return None
        if _strip_mcp_prefix(tool_name or "") not in SEQUENCE_TOOLS:
            return None
        try:
            payload = parse_tool_output(tool_response)
            found = find_designed_sequence(payload)
            if found is None:
                return None
            key, sequence = found
            record = {
                "timestamp": datetime.now().isoformat(),
                "tool_name": _strip_mcp_prefix(tool_name or ""),
                "tool_use_id": tool_use_id,
                "sequence_key": key,
                "sequence": sequence,
                "length": len(sequence),
                "scores": {
                    name: payload[name]
                    for name in SEQUENCE_SCORE_KEYS
                    if name in payload
                },
            }
            path = self.session_dir / DESIGNS_FILE
            # Flush and fsync before returning. The failure this guards
            # against kills the process with SIGTERM, and a writer that
            # flushes at close loses the record.
            with open(path, "a") as handle:
                handle.write(json.dumps(record, default=str) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            return path
        except Exception as exc:  # noqa: BLE001 - a side channel never fails a run
            self._designs_errors.append(f"record_designed_sequence: {exc}")
            return None

    async def post_tool_use(
        self,
        input_data: Dict[str, Any],
        tool_use_id: Optional[str],
        context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Delegate to reasoning capture, then log."""
        result = await self._reasoning.post_tool_use(input_data, tool_use_id, context)

        # Write a returned sequence to disk before this call returns. The
        # run's own result is written once, after the whole run ends, so a
        # later failure used to discard a finished design (issue #812).
        self.record_designed_sequence(
            input_data.get("tool_name", ""),
            input_data.get("tool_use_id", tool_use_id),
            input_data.get("tool_response"),
        )

        # Stream tool call result to JSONL
        self.append_tool_record({
            "event": "tool_end",
            "timestamp": datetime.now().isoformat(),
            "tool_name": input_data.get("tool_name", "unknown"),
            "tool_use_id": input_data.get("tool_use_id", tool_use_id),
            "is_error": False,
        })

        return result

    async def post_tool_use_failure(
        self,
        input_data: Dict[str, Any],
        tool_use_id: Optional[str],
        context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Delegate to reasoning capture, then log failure."""
        result = await self._reasoning.post_tool_use_failure(input_data, tool_use_id, context)

        # Stream tool call failure to JSONL
        self.append_tool_record({
            "event": "tool_failure",
            "timestamp": datetime.now().isoformat(),
            "tool_name": input_data.get("tool_name", "unknown"),
            "tool_use_id": input_data.get("tool_use_id", tool_use_id),
            "is_error": True,
            "error": input_data.get("error", "unknown"),
        })

        return result

    async def on_subagent_start(
        self,
        input_data: Dict[str, Any],
        tool_use_id: Optional[str],
        context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        return await self._reasoning.on_subagent_start(input_data, tool_use_id, context)

    async def on_subagent_stop(
        self,
        input_data: Dict[str, Any],
        tool_use_id: Optional[str],
        context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        return await self._reasoning.on_subagent_stop(input_data, tool_use_id, context)

    def set_final_text(self, text: Optional[str]) -> None:
        """Record the orchestrator's final SDK assistant text.

        Called by ``AgenticCREAgent`` right before ``end_session`` so the
        final answer is persisted as ``final_text.md``. Safe with None /
        empty (stays empty → no file written).
        """
        if text:
            self.final_text = text

    def save_trace(self):
        """Save reasoning trace and summaries to session directory.

        Also writes a human-readable
        ``reasoning_trace.md``. Because ``get_reasoning_trace`` populates
        ``self._reasoning.trace`` from the LIVE per-call reasoning before
        ``end_session`` runs, both ``reasoning_trace.json`` and
        ``reasoning_trace.md`` are FAITHFUL (real model reasoning), not the
        "Reconstructed from message stream (IPC hooks inactive)" boilerplate
        — unless no live reasoning was captured at all.
        """
        if not self.session_dir:
            return

        trace = self._reasoning.trace
        trace.complete()

        trace.save(self.session_dir / "reasoning_trace.json")

        # Human-readable faithful trace. Reuses the existing
        # markdown renderer so each step shows its real ``tool_rationale``.
        with open(self.session_dir / "reasoning_trace.md", "w") as f:
            f.write(trace.to_transcript_markdown())

        with open(self.session_dir / "transcript.md", "w") as f:
            f.write(trace.to_transcript_markdown())

        with open(self.session_dir / "methods_summary.md", "w") as f:
            f.write("# Methods Summary\n\n")
            f.write(trace.generate_methods_summary())

    def end_session(self, result: Optional[DesignResult] = None):
        """End the logging session and save all files."""
        self.save_trace()

        if not self.session_dir:
            return

        # Update metadata
        metadata_file = self.session_dir / "metadata.json"
        if metadata_file.exists():
            with open(metadata_file) as f:
                metadata = json.load(f)
            metadata["end_time"] = datetime.now().isoformat()
            # How many tool_calls.jsonl records the write gate refused, by
            # reason. A reader of the session sees the count next to the
            # file, so a gate that starts refusing real records is visible.
            metadata["tool_record_drops"] = dict(self.tool_record_drops)
            if result:
                metadata["status"] = result.status
            if result is not None and getattr(result, "metadata", None):
                cb = result.metadata.get("cost_breakdown")
                if cb is not None:
                    metadata["cost_breakdown"] = cb
                    metadata["usage"] = result.metadata.get("usage")
                    try:
                        with open(self.session_dir / "cost_breakdown.json", "w") as f:
                            json.dump(cb, f, indent=2, default=str)
                    except OSError:
                        pass
            with open(metadata_file, "w") as f:
                json.dump(metadata, f, indent=2)

        # Persist the orchestrator's final SDK assistant
        # text so it survives without the matrix runner. Written whenever a
        # non-empty final text was captured (via set_final_text).
        if self.final_text:
            try:
                (self.session_dir / "final_text.md").write_text(self.final_text)
            except OSError as e:
                import sys
                print(
                    f"[logging] final_text.md write failed: {e}",
                    file=sys.stderr,
                )

        # Save result summary
        if result:
            with open(self.session_dir / "result_summary.txt", "w") as f:
                f.write(result.summary())

            # Fallback: write tool_calls.jsonl from result if hook IPC failed to populate it
            # (IPC hooks fire "Stream closed" errors when running as subprocess)
            jsonl_path = self.session_dir / "tool_calls.jsonl"
            if not jsonl_path.exists() and result.tool_calls:
                with open(jsonl_path, "w") as f:
                    for call in result.tool_calls:
                        record = {
                            "event": "tool_call",
                            "tool_name": call.get("tool_name", "unknown"),
                            "tool_use_id": call.get("tool_use_id"),
                            "has_output": call.get("tool_output") is not None,
                        }
                        f.write(json.dumps(record, default=str) + "\n")

        # Sub-agent reasoning capture: parse each delegation's transcript
        # file (captured by on_subagent_stop) and write per-role
        # observation_log files + back-fill empty reasoning fields in
        # the main observation_log. See sdk/subagent_transcript.py for
        # the parser. Best-effort — failures are logged but not raised.
        self.finalize_subagent_observation_logs()

        # M7 auto-review: turn the per-role observation logs into
        # biologist-gradable Markdown + CSV artifacts so they land in
        # the bundle without a second command. Best-effort — a review
        # failure must NOT tank session finalization. Skipped silently
        # when no per-role logs exist (e.g. orchestrator-only runs
        # where ``finalize_subagent_observation_logs`` had nothing to
        # split).
        try:
            from agenticcre.cli.review import review_session
            review_session(self.session_dir)
        except FileNotFoundError:
            # No per-role logs to review — orchestrator-only run.
            pass
        except Exception as e:
            import sys
            print(
                f"[logging] auto-review failed (non-fatal): {e}",
                file=sys.stderr,
            )

        self._restore_session_dir_env()

    def _restore_session_dir_env(self) -> None:
        """Restore the process environment value that preceded this session."""
        if not self._owns_session_dir_env:
            return

        import os as _os
        if self._had_previous_session_dir_env:
            assert self._previous_session_dir_env is not None
            _os.environ["AGENTICCRE_SESSION_DIR"] = self._previous_session_dir_env
        else:
            _os.environ.pop("AGENTICCRE_SESSION_DIR", None)
        self._owns_session_dir_env = False

    def finalize_subagent_observation_logs(self) -> Dict[str, Any]:
        """Emit per-role ``{role}_observation_log.jsonl`` files in
        ``session_dir`` by splitting ``observation_log.jsonl`` on the
        ``agent_role`` field that the live capture path attaches to each
        record.

        Two complementary sources, in priority order:

        1. **Live capture** — preferred,
           always available in ``query()`` mode. ``AgenticCREAgent``
           tags observation records with ``agent_role`` + ``agent_id``
           based on each ``AssistantMessage.parent_tool_use_id``. We
           simply group ``observation_log.jsonl`` by that field.

        2. **Transcript parsing** — used only when
           ``SubagentStop`` hooks captured an ``agent_transcript_path``
           (interactive Claude Code mode). Falls back to parsing the
           per-sub-agent transcript file. In ``query()`` one-shot mode
           those hooks rarely fire, so this branch is usually a no-op.

        Called automatically from ``end_session``. Safe to call multiple
        times — file writes are idempotent (per-role logs are overwritten).

        Returns:
            Summary dict::

                {
                    "subagent_logs_written": [str, ...],   # paths
                    "n_main_log_records_backfilled": int,
                    "errors": [str, ...],
                    "source": "live" | "transcripts" | "none",
                }
        """
        summary: Dict[str, Any] = {
            "subagent_logs_written": [],
            "n_main_log_records_backfilled": 0,
            "errors": [],
            "source": "none",
        }
        if not self.session_dir:
            return summary

        # Path 1: split observation_log.jsonl by agent_role tag.
        if (
            self.observation_log_file is not None
            and self.observation_log_file.exists()
        ):
            try:
                n_written = self._split_observation_log_by_role(summary)
                if n_written > 0:
                    summary["source"] = "live"
            except Exception as e:
                summary["errors"].append(
                    f"_split_observation_log_by_role: {e}"
                )

        if summary["source"] == "live":
            return summary

        # Path 2: transcript-based fallback.
        delegations = self._reasoning._trace.metadata.get("delegations", [])
        if not delegations:
            return summary

        from agenticcre.sdk.subagent_transcript import (
            backfill_main_observation_log,
            parse_subagent_transcript,
            write_role_observation_log,
        )

        records_by_role: Dict[str, list] = {}
        records_by_id: Dict[str, list] = {}

        for d in delegations:
            transcript_path_raw = d.get("agent_transcript_path")
            if not transcript_path_raw:
                continue
            transcript_path = Path(transcript_path_raw)
            agent_type = d.get("agent_type", "unknown")
            agent_id = d.get("agent_id", "unknown")
            role = agent_type.replace("-agent", "")

            try:
                records = parse_subagent_transcript(
                    transcript_path,
                    role=role,
                    agent_id=agent_id,
                    started_at=d.get("started_at"),
                )
            except Exception as e:
                summary["errors"].append(
                    f"parse_subagent_transcript({transcript_path}): {e}"
                )
                continue

            if not records:
                continue
            records_by_role.setdefault(role, []).extend(records)
            records_by_id[agent_id] = records

        for role, records in records_by_role.items():
            try:
                out_path = write_role_observation_log(
                    self.session_dir, role, records
                )
                if out_path is not None:
                    summary["subagent_logs_written"].append(str(out_path))
            except Exception as e:
                summary["errors"].append(
                    f"write_role_observation_log({role}): {e}"
                )

        if self.observation_log_file is not None and records_by_id:
            try:
                n_filled = backfill_main_observation_log(
                    self.observation_log_file, records_by_id
                )
                summary["n_main_log_records_backfilled"] = n_filled
            except Exception as e:
                summary["errors"].append(
                    f"backfill_main_observation_log: {e}"
                )

        if summary["subagent_logs_written"]:
            summary["source"] = "transcripts"
        return summary

    def _split_observation_log_by_role(self, summary: Dict[str, Any]) -> int:
        """Group records in ``observation_log.jsonl`` by ``agent_role`` and
        write each non-empty group to ``{role}_observation_log.jsonl``.

        Records without an ``agent_role`` field, or with an empty role,
        are treated as orchestrator-level and skipped — they already
        live in the main log.

        ``record_step`` entries carry a sub-agent's
        per-tool reasoning in their ``args_summary`` field. They are
        STRIPPED from per-role logs, and their reasoning is propagated
        into the next sibling tool call's ``reasoning`` field. This
        gives biologist evaluators a clean per-role log with one row
        per "real" tool call, each carrying the LLM's plain-language
        rationale for invoking it.

        Returns the number of per-role files written.
        """
        records_by_role: Dict[str, list] = {}
        path = self.observation_log_file
        if path is None or not path.exists():
            return 0

        for raw in path.read_text().splitlines():
            line = raw.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            role = (rec.get("agent_role") or "").strip()
            if not role:
                continue
            records_by_role.setdefault(role, []).append(rec)

        n_written = 0
        for role, records in records_by_role.items():
            queues = _load_role_reasoning_queues(self.session_dir, role)
            merged = _merge_record_step_into_next(records, queues)
            out_path = self.session_dir / f"{role}_observation_log.jsonl"
            try:
                with out_path.open("w") as f:
                    for rec in merged:
                        f.write(json.dumps(rec, default=str) + "\n")
                summary["subagent_logs_written"].append(str(out_path))
                n_written += 1
            except Exception as e:
                summary["errors"].append(
                    f"write {out_path.name}: {e}"
                )

        # Also rewrite the main observation_log.jsonl with reasoning
        # propagated from record_step into the next sibling sub-agent
        # call. This way biologist evaluators get the same back-fill
        # whether they read main or per-role logs.
        try:
            self._backfill_main_log_from_record_steps()
        except Exception as e:
            summary["errors"].append(
                f"backfill main from record_steps: {e}"
            )

        return n_written

    def _backfill_main_log_from_record_steps(self) -> None:
        """Rewrite ``observation_log.jsonl`` in place: drop sub-agent
        ``record_step`` entries and propagate their reasoning into the
        next observation entry from the same role whose ``reasoning``
        field is empty.

        Primary source: per-role ``{role}_reasoning.jsonl`` files
        (untruncated, written directly by the ``record_step`` MCP
        tool). Falls back to the truncated in-line ``args_summary``
        when the role's reasoning file is missing for that tool.

        Orchestrator-level records (empty ``agent_role``) are passed
        through unchanged.
        """
        path = self.observation_log_file
        if path is None or not path.exists():
            return
        entries: List[Dict[str, Any]] = []
        for raw in path.read_text().splitlines():
            line = raw.strip()
            if not line:
                continue
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                continue

        # Build per-role queues once, up-front. Roles with a non-empty
        # queue file use intended_tool matching exclusively (no
        # cross-tool fallback). Roles without a queue file fall back
        # to the in-line truncated args_summary.
        queues_by_role: Dict[str, Dict[str, List[str]]] = {}
        has_queue_by_role: Dict[str, bool] = {}

        def _queues_for(role: str) -> Dict[str, List[str]]:
            if role not in queues_by_role:
                q = _load_role_reasoning_queues(self.session_dir, role)
                queues_by_role[role] = q
                has_queue_by_role[role] = bool(q)
            return queues_by_role[role]

        pending_legacy_by_agent: Dict[str, str] = {}
        rewritten: List[Dict[str, Any]] = []
        for rec in entries:
            tool = rec.get("tool", "")
            role = (rec.get("agent_role") or "").strip()
            agent_id = rec.get("agent_id") or ""
            if role and tool == "record_step":
                _queues_for(role)  # populate has_queue_by_role
                if not has_queue_by_role.get(role, False):
                    extracted = _extract_reasoning_from_record_step(rec)
                    if extracted:
                        pending_legacy_by_agent[agent_id] = extracted
                continue
            if role:
                new_reasoning: Optional[str] = None
                role_queues = _queues_for(role)
                if has_queue_by_role.get(role, False):
                    queue = role_queues.get(tool)
                    if queue:
                        new_reasoning = queue.pop(0)
                else:
                    new_reasoning = pending_legacy_by_agent.pop(agent_id, None)
                if new_reasoning and not (rec.get("reasoning") or "").strip():
                    rec = dict(rec)
                    rec["reasoning"] = new_reasoning
            rewritten.append(rec)

        with path.open("w") as f:
            for rec in rewritten:
                f.write(json.dumps(rec, default=str) + "\n")

    def write_observation(self, record: Dict[str, Any]) -> None:
        """Append a structured observation record to observation_log.jsonl.

        Called by AgenticCREAgent._finalize_observation when a tool call
        completes. The record schema is:

            {step, timestamp, tool, args_summary, result_summary,
             reasoning, risk_tier, success, duration_s, artifacts}

        Bypasses hook IPC — this writes directly so it works in both
        bidirectional `ClaudeSDKClient` mode and one-shot `query()` mode.
        """
        if self.observation_log_file is None:
            return
        try:
            self.observation_log_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.observation_log_file, "a") as f:
                f.write(json.dumps(record, default=str) + "\n")
        except Exception as e:
            import sys
            print(
                f"[logging] write_observation failed: {e}", file=sys.stderr
            )

    def rebuild_observation_log_from_tool_calls(
        self, tool_calls: list
    ) -> None:
        """IPC-free fallback: write observation_log.jsonl from tool_calls list.

        Used when ``_process_message`` couldn't write entries live (e.g. no
        log_dir at start, or hooks misfired). The tool_calls list comes
        from ``DesignResult.tool_calls`` after a run completes.

        Each entry should have ``tool_name``, ``tool_input``, ``tool_use_id``,
        optionally ``tool_output`` and ``reasoning``.
        """
        if self.observation_log_file is None:
            return
        # Local import to avoid circular imports
        from agenticcre.agent import _summarize_args, _summarize_result
        from agenticcre.sdk.prompts import TOOL_RISK_CLASSIFICATION

        # Truncate file before rewriting
        try:
            self.observation_log_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.observation_log_file, "w") as f:
                for i, call in enumerate(tool_calls, start=1):
                    bare_name = _strip_mcp_prefix(call.get("tool_name", ""))
                    record = {
                        "step": i,
                        "timestamp": datetime.now().isoformat(),
                        "tool": bare_name,
                        "args_summary": _summarize_args(call.get("tool_input")),
                        "reasoning": call.get("reasoning", "") or "",
                        "risk_tier": TOOL_RISK_CLASSIFICATION.get(bare_name, "MEDIUM"),
                        "success": {"success": True, "failure": False, "pending": None}[tool_call_outcome(call)],
                        # #866: the recorded duration, not a hardcoded None.
                        # agent.py sets call["duration_ms"]; discarding it left
                        # every rebuilt record without a duration.
                        "duration_s": (
                            round(call["duration_ms"] / 1000.0, 3)
                            if isinstance(call.get("duration_ms"), (int, float))
                            else None
                        ),
                        "result_summary": _summarize_result(call.get("tool_output")),
                        "artifacts": [],
                    }
                    f.write(json.dumps(record, default=str) + "\n")
        except Exception as e:
            import sys
            print(
                f"[logging] rebuild_observation_log_from_tool_calls failed: {e}",
                file=sys.stderr,
            )

    def rebuild_from_tool_calls(self, tool_calls: list) -> None:
        """Delegate to inner ReasoningCaptureHooks (IPC-free fallback)."""
        self._reasoning.rebuild_from_tool_calls(tool_calls)

    def as_sdk_hooks(self) -> Dict[str, list]:
        """Convert to SDK hooks dict format for ClaudeAgentOptions."""
        from claude_agent_sdk import HookMatcher

        return {
            "PreToolUse": [HookMatcher(hooks=[self.pre_tool_use])],
            "PostToolUse": [HookMatcher(hooks=[self.post_tool_use])],
            "PostToolUseFailure": [HookMatcher(hooks=[self.post_tool_use_failure])],
            "SubagentStart": [HookMatcher(hooks=[self.on_subagent_start])],
            "SubagentStop": [HookMatcher(hooks=[self.on_subagent_stop])],
        }
