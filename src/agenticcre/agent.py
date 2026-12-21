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
import math
import os
import re
import sys
import tempfile
import time
import uuid
import warnings
from datetime import datetime
from pathlib import Path
from typing import Any, AsyncIterator, Dict, List, Optional, Tuple
from urllib.parse import urlsplit, urlunsplit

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
)

from agenticcre.auth import (
    RUN_SETTING_SOURCES, AuthResolution, auth_metadata, resolve_auth, resolve_claude_binary,
    resolve_mode,
)
from agenticcre.auth import find_claude_cli as _find_claude_cli
from agenticcre.tool_results import parse_tool_output, tool_call_error, tool_call_outcome
from agenticcre.task_outcome import goal_requests_design
from agenticcre.sdk.sequence_evidence import (
    OPTIMIZER_SOURCES, PREDICTION_TOOLS, final_answer_sequence,
    reconcile_candidate_sources, sequence_evidence,
)
from agenticcre.data import paths
from agenticcre.construct.reporter_import import (
    CASSETTE_LEDIDI_OBJECTIVE_ENV,
    CASSETTE_LEDIDI_SCORES,
    REPORTER_CASSETTE_ENV,
    ReporterCassette,
    resolve_cassette_ledidi_objective,
)
from agenticcre.sdk_agents import (
    get_all_agents,
    get_baseline_prompt_for_sdk,
    get_orchestrator_prompt_for_sdk,
)
from agenticcre.hooks import FileLoggingHooks, ReasoningCaptureHooks, _strip_mcp_prefix
from agenticcre.mcp.server_runner import get_stdio_mcp_configs
from agenticcre.ism_guard import detect_uncollected_ism, ISM_WAIT_SENTINEL
from agenticcre.sdk.headless_guard import (
    HEADLESS_DELEGATION_INSTRUCTION,
    deny_background_delegation,
    headless_completion,
)
from agenticcre.sdk.prompts import (
    TOOL_RISK_CLASSIFICATION,
    apply_celltype_resolution_mode,
)
from agenticcre.sdk.result import (
    sdk_error_message,
    MISSING_TOOL_SEQUENCE_MESSAGE,
    ORPHANED_SCORES_MESSAGE,
    STATUS_UNVERIFIED_SEQUENCE,
    UNKNOWN_PROVENANCE_MESSAGE,
    UNVERIFIED_SEQUENCE_MESSAGE,
    BiologistReport,
    DesignResult,
    InterpretationReport,
    MasterReport,
    MLPredictionReport,
    ReasoningTrace,
    SequenceProvenance,
)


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


def _redact_base_url(base_url: str) -> str:
    """Drop gateway userinfo so credentials never enter saved run metadata."""
    parts = urlsplit(base_url)
    return urlunsplit(parts._replace(netloc=parts.netloc.rsplit("@", 1)[-1]))


HARNESS_TOOLS = [
    "Task",
    "AskUserQuestion",
    "Read",
    "mcp__prediction__*",
    "mcp__optimization__*",
    "mcp__analysis__*",
    "mcp__discovery__*",
    "mcp__synthesis__*",
    "mcp__mammalian__*",
]

# Baseline = core scientific tools only. No Task (no sub-agents), no
# AskUserQuestion (non-interactive), no synthesis (report/verify/record_step
# are harness scaffolding, not science). See spec §5.1.
BASELINE_TOOLS = [
    "Read",
    "mcp__prediction__*",
    "mcp__optimization__*",
    "mcp__analysis__*",
    "mcp__discovery__*",
    "mcp__mammalian__*",
]


# Tools whose output can populate ``DesignResult.designed_sequence``. A run
# that called one of these was trying to produce a design, whether or not the
# call returned a sequence or raised an error. Keep in sync with the branches
# of ``AgenticCREAgent._extract_tool_result`` that call
# ``_set_designed_sequence``.
SEQUENCE_PRODUCING_TOOLS = frozenset(OPTIMIZER_SOURCES)

# Keys in ml_prediction_report.json that hold the AI/ML role's design runs.
# The role writes one of these only when the plan sent it to design a
# sequence, so a report carrying any of them is a recorded design objective.
# Read by ``AgenticCREAgent._ml_report_declares_design``; kept in sync with
# ``_coerce_ml_report_data``, which merges all three into ``ism_designs``.
ML_REPORT_DESIGN_KEYS = ("ism_designs", "ism_runs", "de_novo_ism")


# Injected as the next user turn when the agent calls AskUserQuestion during a
# headless (non-interactive) run_once. In query()/one-shot mode AskUserQuestion
# returns an empty answer and the agent stalls mid-plan; this hands it an honest
# "no human available — decide and document" signal so its own reasoning carries
# it to a complete, auditable plan instead of hanging on the unanswered question.
HEADLESS_ASKUSER_SENTINEL = (
    "No interactive user is available to answer (this is a headless, automated "
    "run). Do not ask again. Proceed with the most scientifically defensible "
    "choice for the question(s) you just raised, using the Census/atlas evidence "
    "you already gathered. Explicitly record, in your final plan, (a) the "
    "assumption you made, (b) the alternatives you considered, and (c) what you "
    "would have asked a human — so the decision is auditable. Then complete the "
    "full design plan."
)


# The ceiling the CLI puts on one MCP tool call, in milliseconds.
#
# The CLI aborts a tool that sends no response or progress for
# CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT, whose own default is 1800000 ms, and it
# clamps that ceiling to MCP_TOOL_TIMEOUT. Both keys have to be set, which
# scripts/harness-comparison/probe_cli_timeout.py measured against the pinned
# CLI binary: with the idle key at 14400000 and the hard key at 120000, the
# effective ceiling is 120000.
#
# An optimizer call runs longer than 1800000 ms. Measured on macOS on
# 2026-12-18, ledidi_optimize at 500 bp was aborted after 2381 s against a
# predicted 85 min, and the run produced no sequence (issue #765).
# decima_optimize_seeds_wait takes about 93 min, and a P1 cell cost $23.08
# hand-polling output files after the same abort.
#
# 14400000 ms is 4 hours. scripts/harness-comparison/prepare_repeats.py
# already pins that value, so the product and the benchmark now agree.
MCP_IDLE_CEILING_MS = 14400000

#: The hard key is NOT set to the idle value. The two keys have different
#: defaults, and writing 4 hours into the hard one is a reduction on at least
#: one CLI. Read out of the bundled CLI 2.1.63:
#:
#:     function du1(){return parseInt(process.env.MCP_TOOL_TIMEOUT||"",10)||pu1}
#:     pu1 = 1e8
#:
#: 1e8 ms is 27.8 hours, so setting 14400000 there would have cut the hard
#: ceiling by a factor of 6.9. mammalian_optimize is recorded at about 216
#: minutes, which is 60% of 4 hours, leaving 11% of headroom on a machine 11%
#: slower. The CLI this repository actually runs is 2.1.352 (the bundled 2.1.63
#: cannot run Opus 5), and 2.1.352 is a compiled binary whose default could not
#: be read, so the safe value is the largest default known rather than a guess.
#: Writing 1e8 raises the hard ceiling on any CLI whose default is lower and
#: leaves 2.1.63 exactly where it was.
MCP_HARD_CEILING_MS = 100000000

MCP_IDLE_TIMEOUT_ENV = "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"
MCP_HARD_TIMEOUT_ENV = "MCP_TOOL_TIMEOUT"

#: Each key's own ceiling. The effective limit is min(idle, hard), so the idle
#: key at 4 hours is what governs and the hard key only has to stay above it.
MCP_CEILINGS = {
    MCP_IDLE_TIMEOUT_ENV: MCP_IDLE_CEILING_MS,
    MCP_HARD_TIMEOUT_ENV: MCP_HARD_CEILING_MS,
}


def _apply_mcp_idle_ceiling(env: Dict[str, str]) -> None:
    """Raise the CLI's MCP tool ceilings, unless the caller already chose one.

    Each key is decided on its own, and each gets its own value. A person who
    exports only the hard key keeps that choice, and the idle key still rises.

    A chosen value must be a positive integer of milliseconds. The CLI reads
    these with ``parseInt(...)||<default>``, so ``4h`` and ``14400000ms``
    silently restore the default the export meant to remove, and ``0`` restores
    it rather than disabling the timeout. A value that cannot do what it says
    is not a choice, so it is replaced and the caller is told.
    """
    for key, ceiling in MCP_CEILINGS.items():
        chosen = (env.get(key, "") or os.environ.get(key, "")).strip()
        if chosen:
            if chosen.isdigit() and int(chosen) > 0:
                continue
            warnings.warn(
                f"{key}={chosen!r} is not a positive whole number of "
                f"milliseconds. The CLI would read it as its own default, so "
                f"{ceiling} is used instead.",
                RuntimeWarning,
                stacklevel=2,
            )
        env[key] = str(ceiling)


#: The variable every auto-named trajectory CSV is written under.
#: ``decima_optimize`` and ``ledidi_optimize`` have read it for longer than
#: ``ledidi_edit``, and all three fall back to the current directory, which
#: is wherever the MCP server was started.
TRAJECTORY_OUTPUT_DIR_ENV = "AGENTICCRE_SLURM_OUTPUT_DIR"


def _apply_trajectory_output_dir(env: Dict[str, str], log_dir) -> None:
    """Point auto-named trajectory CSVs at the run's log directory.

    A run with a log directory has a better answer than the current
    directory, so the variable is set from it. A caller who exported a
    path keeps that path: the passthrough copied it into ``env`` already,
    and this function never replaces a value that is there (issue #832).

    Measured on a laptop on 2026-12-20: a 10-hour run wrote its only
    trajectory into the launch directory. Every collector that reads the
    session directory missed it.

    Setting this variable also turns on ``mcp_diagnostics.log`` and gives
    ``optimization_server``'s seed output directory a real path. Both are
    silent no-ops while it is unset.
    """
    if not log_dir:
        return
    if env.get(TRAJECTORY_OUTPUT_DIR_ENV):
        return
    # Resolved, never taken as given. ``--output`` accepts a relative path,
    # and this variable addresses files ACROSS processes: ``slurm_executor``
    # creates a job directory under it and embeds the resulting input.json
    # and output.json paths in the submitted script, where a relative path
    # means "relative to whichever cwd that process happens to have". An MCP
    # server or an sbatch job started elsewhere would then read and write a
    # different directory of the same name, and the call would time out with
    # nothing naming the cause. ``session_dir`` is resolved for the same
    # reason a few lines into ``_build_options``.
    env[TRAJECTORY_OUTPUT_DIR_ENV] = str(Path(log_dir).resolve())


class AgenticCREAgent:
    """
    Main agent client for regulatory element design using Claude Agent SDK.

    Replaces AgenticCREClient with SDK-native orchestration:
    - 6 MCP servers (prediction, optimization, analysis, discovery, synthesis, mammalian)
    - 3 specialist subagents (design, analysis, validation)
    - Reasoning capture via SDK hooks
    - File-based audit logging

    Args:
        organism: Target organism ("zebrafish", "human", "mouse")
        model: Claude model ID (default: "claude-opus-4-7")
        verbose: Print progress during execution
        log_dir: Directory for reasoning logs (None to disable verbose logs).
            Harness runs still retain a private temporary workflow workspace;
            its location is returned in result.metadata["session_dir"].
        max_turns: Maximum agent turns before stopping
        cli_path: Path to Claude CLI binary (auto-detected if None)
        execution_profile: "tool-only" (default) exposes scientific MCP tools and
            scoped report I/O without generic shell/file tools. "trusted-shell"
            explicitly restores unrestricted SDK shell tools and bypassPermissions.
            Neither profile is an OS sandbox for the scientific implementations.
        reporter_cassette: Parsed local reporter from
            ``agenticcre.construct.load_reporter_cassette``, with the editable
            interval and zebrafish site pinned for prediction and optimization.
        cassette_optimizer: Optimizer for the imported reporter, either "ism" or "ledidi".
        cassette_ledidi_objective: Training score for Ledidi on an imported reporter.
            Defaults to "simple". "log_gap" uses natural logs and epsilon 0.1.
        confirm_design_plan: When True (default), the orchestrator prompt
            includes the DESIGN_PLAN_CONFIRMATION block — the agent must
            present its plan via AskUserQuestion before launching
            optimization. In ``query()`` one-shot mode this returns an
            empty answer and the agent stops, so non-interactive runs
            (SLURM batch, autoresearch) should pass False. The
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
        enable_sdk_hooks: Register optional logging/reasoning SDK hooks.
            Headless delegation correctness hooks remain enabled regardless.
            Message-stream reconstruction remains available when optional
            logging hooks are disabled.
    """

    def __init__(
        self,
        organism: str = "zebrafish",
        model: str = "claude-opus-4-7",
        verbose: bool = True,
        log_dir: Optional[str] = None,
        max_turns: int = 50,
        cli_path: Optional[str] = None,
        confirm_design_plan: bool = True,
        clarify_at_start: bool = True,
        use_harness: bool = True,
        base_url: Optional[str] = None,
        auth_token: Optional[str] = None,
        auth_mode: Optional[str] = None,
        small_fast_model: Optional[str] = None,
        role_agent_model: Optional[str] = None,
        enable_sdk_hooks: bool = True,
        headless_auto_answer: bool = True,
        interactive: bool = False,
        can_use_tool: Optional[Any] = None,
        effort: Optional[str] = "xhigh",
        thinking: Optional[Dict[str, Any]] = None,
        execution_profile: str = "tool-only",
        reporter_cassette: Optional[ReporterCassette] = None,
        cassette_optimizer: str = "ism",
        cassette_ledidi_objective: Optional[str] = None,
        disable_prompt_caching: bool = False,
    ):
        from agenticcre.sdk.execution_profile import EXECUTION_PROFILES
        if execution_profile not in EXECUTION_PROFILES:
            raise ValueError(f"execution_profile must be one of {EXECUTION_PROFILES}")
        if reporter_cassette is not None:
            if cassette_optimizer not in {"ledidi", "ism"}:
                raise ValueError("Choose ledidi or ism for the imported reporter.")
            if organism != "zebrafish" or not use_harness or execution_profile != "tool-only":
                raise ValueError("Reporter cassette design requires the zebrafish tool-only SDK workflow.")
            if interactive and (not confirm_design_plan or can_use_tool is None):
                raise ValueError("Interactive reporter cassette design requires a plan approval callback.")
        self.reporter_cassette = reporter_cassette
        self.cassette_optimizer = cassette_optimizer
        self.cassette_ledidi_objective = resolve_cassette_ledidi_objective(
            cassette_ledidi_objective, enabled=reporter_cassette is not None and cassette_optimizer == "ledidi",
        )
        self.execution_profile = execution_profile
        self.organism = organism
        self.model = model
        self.verbose = verbose
        self.log_dir = log_dir
        self.max_turns = max_turns
        self.cli_path = cli_path
        self.confirm_design_plan = confirm_design_plan
        self.clarify_at_start = clarify_at_start
        self.use_harness = use_harness
        self.base_url = base_url
        self.auth_token = auth_token
        self.auth_mode = resolve_mode(auth_mode)
        self.small_fast_model = small_fast_model
        # Some gateways (e.g. Gemini) reject cached prefixes below their minimum token count.
        self.disable_prompt_caching = disable_prompt_caching
        # Sub-agents otherwise inherit the literal string model="opus" from
        # their AgentDefinitions — an ALIAS, not a pinned version. The role
        # agents do most of the turns (on one benchmark cell: ai-ml-scientist
        # 148 vs orchestrator 82), so leaving them on an alias means the bulk
        # of the reasoning ran on an unrecorded model version. Default them to
        # the orchestrator's pinned model so both are reproducible.
        self.role_agent_model = role_agent_model or model
        # Reasoning depth. The CLI resolves its own per-model default_effort
        # when this is unset, and that default is version- and model-specific:
        # in CLI 2.1.223 Opus 4.7 declares "xhigh" while Opus 4.8 declares
        # nothing and inherits the API default "high". Pin it explicitly so a
        # CLI upgrade cannot silently change reasoning depth mid-study.
        self.effort = effort
        # thinking: {"type": "adaptive"} guarantees thinking is ON. On Opus
        # 4.8/4.7, OMITTING thinking runs WITHOUT it (unlike Opus 5, where it
        # is on by default), so relying on the default is not safe.
        # CAVEAT: this SDK (0.1.45) resolves `thinking` to a bare
        # --max-thinking-tokens and DISCARDS `display`
        # (subprocess_cli.py:300-313), so `display: "summarized"` cannot be
        # requested through it. Thinking text may therefore stay empty; see
        # `reasoning_provenance` in the trace to tell thinking from prose.
        self.thinking = thinking if thinking is not None else {"type": "adaptive"}
        self.enable_sdk_hooks = enable_sdk_hooks
        # When True, run_once() drives a bidirectional ClaudeSDKClient and
        # auto-answers any AskUserQuestion with HEADLESS_ASKUSER_SENTINEL
        # instead of letting the one-shot query() path return an empty answer
        # (which makes the agent stall mid-plan). See run_once().
        self.headless_auto_answer = headless_auto_answer
        # Whether a human can actually answer AskUserQuestion this run. Drives
        # the mode-aware celltype-resolution strategy (interactive=substring +
        # gate with real candidate labels as options; headless=fetch-all-then-map).
        # The streaming CLI sets this True; batch/headless runs leave it False.
        self.interactive = interactive
        self.can_use_tool = can_use_tool
        self._ran_headless = False
        self._headless_guard_error: Optional[str] = None

        # Session state
        self._session_id = str(uuid.uuid4())[:8]
        self._runtime_session_dir: Optional[Path] = None
        self._gateway_config_dir: Optional[Path] = None
        self._provider_routing: Optional[Dict[str, str]] = None
        self._auth_resolution: Optional[AuthResolution] = None
        self._auth_announced = False
        self._tool_failure_error: Optional[str] = None
        self._sequence_explanation: Optional[str] = None
        self._oracle_failure_error: Optional[str] = None
        self._report_export_error: Optional[str] = None
        self._client: Optional[ClaudeSDKClient] = None
        self._result = DesignResult()
        self._last_user_goal = ""
        self._final_text = ""
        self._messages: List[Any] = []

        # M2: reasoning + observation log state
        # _pending_reasoning_blocks: text/thinking emitted since the last tool call;
        #   attached to the next ToolUseBlock as that tool's reasoning.
        # _pending_obs: tool_use_id -> partial observation record awaiting result.
        # _obs_step_counter: monotonic step counter for observation entries.
        # _subagent_pending_reasoning: parent_tool_use_id -> reasoning blocks buffer,
        #   used to route sub-agent text/thinking into the right call's reasoning
        #   field (instead of leaking into the orchestrator's buffer). The SDK's
        #   query() mode does NOT fire SubagentStart/Stop hooks reliably, but it
        #   does tag sub-agent messages with parent_tool_use_id — so we use that
        #   as the live signal. PR #134 follow-up (2026-05-10).
        # _subagent_role_by_parent: parent_tool_use_id -> role name (e.g.
        #   "biologist"), captured when the orchestrator emits the Task tool_use.
        self._pending_reasoning_blocks: List[str] = []
        # Counts how much of reasoning_trace is genuine ThinkingBlock content
        # vs TextBlock prose. thinking_nonempty == 0 with thinking_blocks > 0
        # means thinking ran but its text was withheld (display "omitted"),
        # so anything read as "reasoning" is actually user-facing narration.
        self._reasoning_provenance: Dict[str, int] = {
            "thinking_blocks": 0, "thinking_nonempty": 0, "text_blocks": 0,
        }
        self._pending_obs: Dict[str, Dict[str, Any]] = {}
        self._obs_step_counter: int = 0
        self._subagent_pending_reasoning: Dict[str, List[str]] = {}
        self._subagent_role_by_parent: Dict[str, str] = {}

        # Per-role token-volume ESTIMATE for cost attribution (the SDK bills
        # only an aggregate in one-shot query() mode). role -> {out_tokens,
        # result_tokens, turns}. Tokens approximated as chars/4.
        self._role_usage_est: Dict[str, Dict[str, int]] = {}

        # Stderr capture for debugging CLI issues
        self._stderr_lines: List[str] = []

        # PR-F (D-4, D-5): role-based pipeline output. Populated by
        # _assemble_master_report() during get_design_result() iff the
        # session produced any of biologist_report.json /
        # ml_prediction_report.json / interpretation_report.json on
        # disk under session_dir. Stays None for legacy non-role-based
        # runs (analysis-only, mock tests, etc.).
        self._master_report: Optional[MasterReport] = None

        # Hooks
        if log_dir:
            self._hooks = FileLoggingHooks(
                log_dir=log_dir,
                session_id=self._session_id,
            )
        else:
            self._hooks = ReasoningCaptureHooks(session_id=self._session_id)

    @property
    def final_text(self) -> str:
        """Final assistant text captured during the run (read-only)."""
        return self._final_text

    def _handle_stderr(self, line: str) -> None:
        """Capture CLI stderr for debugging."""
        self._stderr_lines.append(line)
        if self.verbose:
            import sys
            print(f"[CLI] {line}", file=sys.stderr, end="")

    def _resolve_cli_version(self) -> Optional[str]:
        """Return the selected CLI's reported version without a model call."""
        import subprocess
        try:
            selected = resolve_claude_binary(self.cli_path)
            if selected is None:
                return None
            completed = subprocess.run(
                [str(selected), "--version"], capture_output=True,
                text=True, timeout=5, check=False,
            )
            if completed.returncode != 0:
                return None
            return (completed.stdout or completed.stderr).strip() or None
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return None

    def _resolve_routing(self) -> Tuple[Optional[str], Optional[str]]:
        """Return the gateway URL and its source, or (None, None) for a native run."""
        if self.base_url:
            return self.base_url, "argument"
        base_url = os.environ.get("ANTHROPIC_BASE_URL", "").strip()
        if base_url:
            return base_url, "environment"
        return None, None

    def _build_options(self, goal: str = "") -> ClaudeAgentOptions:
        """Build ClaudeAgentOptions with MCP servers, agents, and hooks."""
        # Select the mammalian celltype-resolution strategy for this run BEFORE
        # the orchestrator/role prompts are assembled (they read ORGANISM_CONTEXT
        # at call time). Mode-aware: interactive -> substring+gate; headless ->
        # fetch-all-then-map. Env var override wins (head-to-head experiments).
        apply_celltype_resolution_mode(self.interactive)

        # Initialize hooks session — this resolves session_dir on disk.
        if isinstance(self._hooks, FileLoggingHooks):
            self._hooks.start_session(self._session_id, goal, self.model)
        else:
            self._hooks._trace.goal = goal

        # Resolve the session directory path so we can interpolate
        # ${SESSION_DIR} in role agent prompts (an earlier run showed that
        # leaving it as a literal placeholder caused role agents to
        # write their reports to cwd / the worktree root instead of
        # session_dir, which broke master-report assembly).
        from pathlib import Path
        session_dir: Optional[Path] = None
        if isinstance(self._hooks, FileLoggingHooks) and self._hooks.session_dir:
            session_dir = Path(self._hooks.session_dir).resolve()
        elif self.use_harness:
            if self._runtime_session_dir is None:
                self._runtime_session_dir = Path(tempfile.mkdtemp(prefix="agenticcre-session-"))
                (self._runtime_session_dir / "metadata.json").write_text(json.dumps({
                    "session_id": self._session_id, "goal": goal, "model": self.model,
                }, indent=2))
            session_dir = self._runtime_session_dir
        if session_dir is not None:
            self._result.metadata["session_dir"] = str(session_dir)

        # Build env dict: clear CLAUDECODE to allow SDK to spawn CLI
        # (inherited from parent Claude Code sessions via srun/ssh).
        # Set SESSION_DIR for any Bash tool calls that prefer shell
        # expansion (belt-and-suspenders alongside prompt interpolation
        # below).
        env = {"CLAUDECODE": ""}
        if session_dir is not None:
            env["SESSION_DIR"] = str(session_dir)
            env["AGENTICCRE_SESSION_DIR"] = str(session_dir)

        # The CLI subprocess inherits ANTHROPIC_BASE_URL even when the Python
        # caller omits base_url. Checking only the argument would silently
        # label a gateway run as Claude-native and leave its aliases unmapped.
        base_url, source = self._resolve_routing()
        self._provider_routing = None
        if base_url and source:
            # Capture the actual route before the environment can change during the run.
            self._provider_routing = {"source": source, "base_url": _redact_base_url(base_url)}
            env["ANTHROPIC_BASE_URL"] = base_url
            env["ANTHROPIC_DEFAULT_OPUS_MODEL"] = self.role_agent_model
            env["ANTHROPIC_DEFAULT_SONNET_MODEL"] = self.role_agent_model
            env["ANTHROPIC_DEFAULT_HAIKU_MODEL"] = self.small_fast_model or self.role_agent_model
            # Withdraw inherited credentials so a fallback to the first-party endpoint
            # cannot silently succeed with the parent's key or OAuth token.
            env["ANTHROPIC_API_KEY"] = ""
            env["CLAUDE_CODE_OAUTH_TOKEN"] = ""
            # An interactive claude login on a developer laptop leaves a usable
            # credential in ~/.claude that outranks an empty ANTHROPIC_API_KEY.
            # An explicitly exported config directory is the caller's choice; an
            # empty export is not one, because the CLI reads that as ~/.claude.
            if not os.environ.get("CLAUDE_CONFIG_DIR", "").strip():
                if self._gateway_config_dir is None:
                    config_dir = Path(tempfile.mkdtemp(prefix="agenticcre-gateway-config-"))
                    config_dir.chmod(0o700)
                    self._gateway_config_dir = config_dir
                env["CLAUDE_CONFIG_DIR"] = str(self._gateway_config_dir)
        if self.auth_token:
            env["ANTHROPIC_AUTH_TOKEN"] = self.auth_token
        if self.small_fast_model:
            env["ANTHROPIC_SMALL_FAST_MODEL"] = self.small_fast_model
        if self.disable_prompt_caching:
            env["DISABLE_PROMPT_CACHING"] = "1"

        resolution = resolve_auth(
            self.auth_mode,
            gateway_configured=bool(base_url and source),
            env={**os.environ, **env},
            cli_path=self.cli_path,
        )
        self._auth_resolution = resolution
        if not self._auth_announced:
            self._auth_announced = True
            print(resolution.message, file=sys.stderr, flush=True)
        if resolution.withdraw_api_key:
            # An empty value in options.env withdraws the parent's key from the spawned CLI.
            env["ANTHROPIC_API_KEY"] = ""

        # Preserve tool-data and reference-path configuration for MCP server
        # subprocesses.  Claude Agent SDK's env overlay is explicit; without
        # forwarding these, motif scans can silently degrade to tiny fallback
        # databases and genome extraction can miss lab-local references.
        passthrough_env = [
            "AGENTICCRE_CISBP_PWM_DIR",
            "AGENTICCRE_HOCOMOCO_V12_PWM_DIR",
            "AGENTICCRE_VIERSTRA_V2_PWM_DIR",
            "AGENTICCRE_HUMAN_FASTA",
            "AGENTICCRE_HUMAN_GTF",
            "AGENTICCRE_HG38_FASTA",
            "AGENTICCRE_HG38_GTF",
            "AGENTICCRE_MOUSE_FASTA",
            "AGENTICCRE_MOUSE_GTF",
            "AGENTICCRE_GRCM39_FASTA",
            "AGENTICCRE_GRCM39_GTF",
            "AGENTICCRE_MM10_FASTA",
            "AGENTICCRE_MM10_GTF",
            "AGENTICCRE_SLURM_OUTPUT_DIR",
            "AGENTICCRE_SLURM_CONSTRAINT",
            "AGENTICCRE_SLURM_EXCLUDE",
            "AGENTICCRE_BORZOI_EVOLVE_BATCH",
            "AGENTICCRE_EXECUTION_MODE",
            "AGENTICCRE_REPO_ROOT",
            "AGENTICCRE_CENSUS_VERSION",
            # Benchmark cost ceilings. The optimizer tools run inside the MCP
            # subprocess, so without these two the clamps in _opt_cap.py are
            # silently inert no matter what the submitting job exported — a
            # P1 smoke run took 10 seeds x 100 iters (2h27m, $18.59) with
            # MAX_OPT_INITS=2 / MAX_OPT_ITERS=20 set in its SLURM script.
            "AGENTICCRE_MAX_OPT_ITERS",
            "AGENTICCRE_MAX_OPT_INITS",
            # MCP client timeouts. The CLI aborts any tool that is silent for
            # CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT (default 1800s) — shorter than
            # a real ISM
            # run, so decima_optimize_seeds_wait gets killed mid-optimization
            # and the agent falls back to hand-polling the output files with
            # dozens of Bash calls. That flailing, not the ISM itself, is what
            # made a P1 cell cost $23.08.
            "MCP_TOOL_TIMEOUT",
            "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT",
            "MCP_TIMEOUT",
            "MCP_TIMEOUT_MS",
            # The MCP subprocess is what opens the HDF5 checkpoints, so the
            # locking override has to reach IT, not just the SLURM shell.
            # On Lustre without this, concurrent readers fail with
            # "locking protocol".
            "HDF5_USE_FILE_LOCKING",
        ]
        for key in passthrough_env:
            if os.environ.get(key):
                env[key] = os.environ[key]
        _apply_mcp_idle_ceiling(env)
        _apply_trajectory_output_dir(env, self.log_dir)
        _cd = paths.resolve("cisbp_pwm_dir")
        cisbp_default = Path(_cd) if _cd else None
        if (
            cisbp_default
            and "AGENTICCRE_CISBP_PWM_DIR" not in env
            and cisbp_default.is_dir()
        ):
            env["AGENTICCRE_CISBP_PWM_DIR"] = str(cisbp_default)

        # Build the orchestrator prompt + role agent definitions, then
        # substitute ${SESSION_DIR} placeholders with the concrete path.
        # This is required because Write / Read tools take literal path
        # strings — they do NOT shell-expand env vars. Without this
        # interpolation, role agents fall back to writing to cwd.
        if self.use_harness:
            cassette_optimizer = self.cassette_optimizer if self.reporter_cassette else None
            orchestrator_prompt = get_orchestrator_prompt_for_sdk(
                self.organism,
                confirm_design_plan=self.confirm_design_plan,
                clarify_at_start=self.clarify_at_start,
                cassette_optimizer=cassette_optimizer,
                cassette_ledidi_objective=self.cassette_ledidi_objective,
            )
            role_agents = get_all_agents(self.organism, optimizer=cassette_optimizer)
            if self.role_agent_model:
                for agent_def in role_agents.values():
                    agent_def.model = self.role_agent_model
            allowed_tools = list(HARNESS_TOOLS)
        else:
            orchestrator_prompt = get_baseline_prompt_for_sdk(self.organism)
            role_agents = {}
            allowed_tools = list(BASELINE_TOOLS)
        # Resolve optional discovery data before the first planning turn.
        # The same snapshot reaches every role and survives in result metadata.
        from agenticcre.data_capabilities import data_preflight, format_data_preflight

        data_status = data_preflight(self.organism)
        data_context = format_data_preflight(data_status)
        self._result.metadata["data_preflight"] = data_status
        if data_context:
            orchestrator_prompt += "\n\n" + data_context
            for agent_def in role_agents.values():
                agent_def.prompt += "\n\n" + data_context

        if session_dir is not None:
            session_dir_str = str(session_dir)
            orchestrator_prompt = orchestrator_prompt.replace(
                "${SESSION_DIR}", session_dir_str
            )
            for agent_name, agent_def in role_agents.items():
                # AgentDefinition is frozen-style; mutate via field
                # assignment (it's a stdlib dataclass, mutable).
                agent_def.prompt = agent_def.prompt.replace(
                    "${SESSION_DIR}", session_dir_str
                )

        from agenticcre.sdk.execution_profile import (
            TOOL_ONLY_BUILTINS, BLOCKED_BUILTINS, BLOCKED_REPORT_TOOLS,
            SESSION_REPORT_TOOLS, TOOL_ONLY_WORKFLOW, TOOL_ONLY_BASELINE_WORKFLOW,
        )
        restricted = self.execution_profile == "tool-only"
        builtin_tools = None
        disallowed_tools = []
        if restricted:
            builtin_tools = list(TOOL_ONLY_BUILTINS) if self.use_harness else ["ToolSearch"]
            disallowed_tools = list(BLOCKED_BUILTINS) + list(BLOCKED_REPORT_TOOLS)
            allowed_tools = [
                name for name in allowed_tools
                if (name.startswith("mcp__") and not name.startswith("mcp__synthesis__"))
                or name in builtin_tools
            ]
            allowed_tools.append("ToolSearch")
            if self.use_harness:
                allowed_tools.extend(["mcp__synthesis__record_step", *SESSION_REPORT_TOOLS])
                orchestrator_prompt += "\n\n" + TOOL_ONLY_WORKFLOW
            else:
                disallowed_tools.append("mcp__synthesis__*")
                orchestrator_prompt += "\n\n" + TOOL_ONLY_BASELINE_WORKFLOW
            for agent_def in role_agents.values():
                agent_def.tools = [
                    name for name in (agent_def.tools or [])
                    if name.startswith("mcp__") and name not in BLOCKED_REPORT_TOOLS
                ]
                for report_tool in SESSION_REPORT_TOOLS:
                    if report_tool not in agent_def.tools:
                        agent_def.tools.append(report_tool)
                agent_def.prompt += "\n\n" + TOOL_ONLY_WORKFLOW
        self._result.metadata["execution_profile"] = self.execution_profile

        if self.reporter_cassette is not None:
            imported = self.reporter_cassette.metadata
            self._result.metadata["reporter_cassette"] = imported
            self._result.metadata["cassette_optimizer"] = self.cassette_optimizer
            if self.cassette_ledidi_objective is None:
                optimizer_plan = "Use Decima ISM for every requested objective."
            else:
                objective = self.cassette_ledidi_objective
                self._result.metadata["cassette_ledidi_objective"] = objective
                optimizer_plan = (
                    "Run ledidi_optimize once from the supplied editable interval with n_restarts=1 "
                    f"and objective_mode={objective}. Its score is {CASSETTE_LEDIDI_SCORES[objective]}. "
                    "The training loss is squared distance to a specificity setpoint plus a linear "
                    "edit penalty. Record the returned objective_mode and report other metrics separately."
                )
            cassette_context = (
                "\n\n## Imported zebrafish reporter cassette\n"
                f"Verified run settings (file coordinates are 1-based inclusive): {json.dumps(imported)}\n"
                f"Starting enhancer bases: {self.reporter_cassette.element}\n"
                "Use the imported editable interval as the single starting sequence. The backend supplies "
                "it when start_sequence is omitted. Record the seed source as the imported cassette. "
                "Keep its length, genomic site, and all fixed flanks "
                "for prediction, optimization and rescoring. The Biologist grounds the cell type and stage "
                "and records that the user supplied the starting material. For this run, skip "
                "endogenous candidate discovery and its default candidate count. The AI/ML Scientist "
                "scores the imported element first and records its baseline score. "
                f"{optimizer_plan} "
                "Omit cargo_seq, fp_name and legacy_scaffold. Explain that the model uses the "
                "selected linear cassette in genomic context. Report file intervals and the cassette "
                "hash alongside the checkpoint, target stage and optimized element. In the ranked "
                f"export, completed designs are named cassette_{self.cassette_optimizer}_1, "
                f"cassette_{self.cassette_optimizer}_2, etc. in verified tool-result order."
            )
            orchestrator_prompt += cassette_context
            if self.interactive:
                orchestrator_prompt += (
                    "\nUse AskUserQuestion for the biological clarification and the design plan. "
                    "Confirm the editable interval, modeled cassette bounds, insertion site, target "
                    "and objective before delegating optimization. If the file or interval needs "
                    "changing, stop so the user can supply revised import settings."
                )
            for definition in role_agents.values():
                definition.prompt += cassette_context

        # Correctness hooks remain enabled independently of logging, including
        # trusted-shell/bypassPermissions. An empty return preserves other
        # permission decisions; this guard never auto-approves a tool.
        sdk_hooks = self._hooks.as_sdk_hooks() if self.enable_sdk_hooks else {}
        if self.can_use_tool is not None:
            from claude_agent_sdk import HookMatcher

            async def guard_interactive_controls(input_data, tool_use_id, context):
                name = str(input_data.get("tool_name") or "")
                args = input_data.get("tool_input") or {}
                if self._result.metadata.get("user_declined_plan") or self._result.metadata.get("user_cancelled"):
                    reason = "The user declined or cancelled the interactive question. Stop this run."
                elif (self.use_harness and self.clarify_at_start
                      and not self._result.metadata.get("user_clarification_complete")
                      and name not in {"AskUserQuestion", "ToolSearch"}):
                    reason = self._clarification_denial_reason()
                elif (self.use_harness and self.confirm_design_plan
                      and not self._result.metadata.get("user_approved_plan")
                      and (name.startswith("mcp__optimization__")
                           or name.startswith("mcp__mammalian__") and "optimize" in name
                           or name in {"Task", "Agent"} and isinstance(args, dict)
                           and args.get("subagent_type") == "ai-ml-scientist-agent")):
                    reason = "Obtain design-plan approval before optimization."
                else:
                    return {}
                return {"hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }}

            sdk_hooks.setdefault("PreToolUse", []).insert(0, HookMatcher(hooks=[guard_interactive_controls]))
            # An allow rule can resolve AskUserQuestion before can_use_tool
            # sees it, so expose the builtin without pre-approving it.
            allowed_tools = [name for name in allowed_tools if name != "AskUserQuestion"]
        if not self.interactive or self._ran_headless:
            from claude_agent_sdk import HookMatcher
            sdk_hooks.setdefault("PreToolUse", []).insert(0, HookMatcher(
                matcher="^(Task|Agent)$", hooks=[deny_background_delegation],
            ))
            orchestrator_prompt += "\n\n" + HEADLESS_DELEGATION_INSTRUCTION
            for agent_def in role_agents.values():
                agent_def.prompt += "\n\n" + HEADLESS_DELEGATION_INSTRUCTION

        # The SDK overlays env on the CLI's parent environment. Filter the same
        # merge so motif scans get the AGENTICCRE_CISBP_PWM_DIR default from
        # paths.resolve and the constructor's ANTHROPIC_BASE_URL wins over stale exports.
        mcp_servers = get_stdio_mcp_configs(env={**os.environ, **env})
        # The SDK overlays the parent environment. Keep imported settings local
        # to this session's MCP workers and mask any inherited session values.
        cassette_env = {}
        for name in (REPORTER_CASSETTE_ENV, CASSETTE_LEDIDI_OBJECTIVE_ENV):
            if name in os.environ:
                env[name] = ""
                cassette_env[name] = ""
        if self.reporter_cassette is not None:
            cassette_env[REPORTER_CASSETTE_ENV] = self.reporter_cassette.to_env()
            cassette_env["AGENTICCRE_DEFAULT_OPTIMIZER"] = self.cassette_optimizer
            if self.cassette_ledidi_objective is not None:
                cassette_env[CASSETTE_LEDIDI_OBJECTIVE_ENV] = self.cassette_ledidi_objective
        if cassette_env:
            for config in mcp_servers.values():
                if isinstance(config, dict):
                    config["env"] = {**config.get("env", {}), **cassette_env}
        if session_dir is not None:
            # Per-client snapshots avoid cross-session process-global routing,
            # including when another FileLoggingHooks session owns os.environ.
            for config in mcp_servers.values():
                if isinstance(config, dict):
                    config["env"] = {**config.get("env", {}),
                                     "SESSION_DIR": str(session_dir),
                                     "AGENTICCRE_SESSION_DIR": str(session_dir)}

        options = ClaudeAgentOptions(
            system_prompt=orchestrator_prompt,
            model=self.model,
            mcp_servers=mcp_servers,
            # PR-C / D-3 / 2026-05-09: bind the role-based agents
            # (biologist / ai-ml-scientist / comp-biologist) into
            # ClaudeAgentOptions. Previously this called
            # get_all_specialists() (legacy compat shim that returns
            # the retired design/analysis/validation specialists with
            # a DeprecationWarning) — that meant the orchestrator only
            # saw the legacy agents at runtime. Fix: get_all_agents()
            # so the SDK's Task tool can dispatch to the role-based
            # AgentDefinitions.
            agents=role_agents,
            # Merge fix (eeacf36/#177): keep main's enable_sdk_hooks gate AND
            # our use_harness-driven allowed_tools variable. The merge had
            # duplicated both kwargs (one per side) → SyntaxError.
            hooks=sdk_hooks or None,
            allowed_tools=allowed_tools,
            tools=builtin_tools,
            disallowed_tools=disallowed_tools,
            max_turns=self.max_turns,
            # The SDK buffers one CLI stdout JSON message at a time and aborts
            # above _DEFAULT_MAX_BUFFER_SIZE (1 MB). Long agentic runs exceed
            # that: 5 of 37 benchmark cells died with "JSON message exceeded
            # maximum buffer size of 1048576 bytes" after 440-804 tool calls.
            # No single tool return was large (max observed 56 KB) — it is the
            # accumulated message that overflows. Env-overridable; None keeps
            # the SDK default.
            max_buffer_size=int(os.environ.get(
                "AGENTICCRE_MAX_BUFFER_BYTES", 32 * 1024 * 1024)),
            # Reasoning depth and thinking, both pinned rather than inherited.
            # NOTE on "xhigh": ClaudeAgentOptions types `effort` as
            # Literal["low","medium","high","max"] in SDK 0.1.45 — xhigh is
            # MISSING from the annotation even though the CLI supports it.
            # Python does not enforce Literal at runtime and the SDK forwards
            # the value verbatim (`cmd.extend(["--effort", ...])`,
            # subprocess_cli.py:315), so "xhigh" reaches the CLI correctly.
            # A type checker will flag it; that is a stale annotation, not a bug.
            effort=self.effort,
            thinking=self.thinking,
            permission_mode="default" if restricted or self.can_use_tool else "bypassPermissions",
            can_use_tool=self.can_use_tool,
            env=env,
            cli_path=self.cli_path or _find_claude_cli(),
            stderr=self._handle_stderr,
            # Issue #733: the CLI subprocess loads the user's own settings by
            # default. A design run then inherits the operator's global
            # CLAUDE.md, their SessionStart hooks, their agent definitions and
            # every MCP server of their login. Measured on 2026-12-17: one
            # `agenticcre design` run carried 24 KB of operator instructions
            # and 44 KB of connector tool schemas into the orchestrator
            # context, and the hooks ran. None of that is part of this agent,
            # and it makes two runs on two machines different experiments.
            # `[]` loads no settings source. `strict-mcp-config` keeps the six
            # MCP servers this call passes as the only ones. The flag goes through
            # `extra_args` because `ClaudeAgentOptions` gained the field after
            # the SDK version some environments still run; the CLI accepts it
            # from both. `scripts/validation/cassette_agent_dry_run.py` sets
            # the same pair.
            # `RUN_SETTING_SOURCES` is shared with the auth probe (issue #738).
            setting_sources=list(RUN_SETTING_SOURCES),
        )
        options.extra_args["strict-mcp-config"] = None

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

        # Finalize logging. We don't have the user's original goal at
        # this layer (interactive mode passes it via start()), so the
        # master report's user_goal will be empty. Callers that want
        # a populated goal field should call get_design_result(goal)
        # explicitly before exiting the context.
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
    def _msg_has_askuserquestion(msg: Any) -> bool:
        """True if an AssistantMessage contains an AskUserQuestion tool use.

        Mirrors ``StreamingUI._should_handle_question`` so the headless
        driver detects the gate the same way the interactive UI does.
        """
        if not isinstance(msg, AssistantMessage):
            return False
        for block in getattr(msg, "content", []) or []:
            if isinstance(block, ToolUseBlock) and block.name == "AskUserQuestion":
                return True
        return False

    def _ingest_message(self, msg: Any) -> None:
        """Shared per-message handling for both run_once transports."""
        self._messages.append(msg)
        self._process_message(msg)
        if self.verbose and isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, TextBlock):
                    print(block.text[:200])

    def _build_run_config(self) -> Dict[str, Any]:
        # Effort and thinking are resolved by the CLI when unset, and its
        # per-model defaults change between CLI releases (2.1.220 was replaced
        # by 2.1.223 mid-study), so record the pinned values AND the CLI build.
        config = {
            "model": self.model,
            "role_agent_model": self.role_agent_model,
            "effort": self.effort,
            "thinking": self.thinking,
            "cli_version": self._resolve_cli_version(),
            "reasoning_provenance": dict(self._reasoning_provenance),
        }
        if self._provider_routing is not None:
            config["provider_routing"] = self._provider_routing
        if self._auth_resolution is not None:
            config["auth"] = auth_metadata(self._auth_resolution)
        return config

    async def run_once(self, goal: str) -> DesignResult:
        """Instance one-shot run: populates this instance and returns the
        DesignResult.

        Always uses a bidirectional ``ClaudeSDKClient`` so delegation hooks
        retain a writable control channel. ``headless_auto_answer=True`` also
        injects ``HEADLESS_ASKUSER_SENTINEL`` after an AskUserQuestion; False
        disables only that recovery, not delegation or ISM correctness guards.

        Unlike the run() staticmethod, this leaves the populated instance
        available to the caller — the benchmark runner reads
        ``self.final_text`` and ``self.get_design_result()`` afterwards.
        """
        self._ran_headless = True
        options = self._build_options(goal)
        await self._run_once_bidirectional(goal, options)
        # get_design_result sets cost_breakdown and run_config for every
        # caller (#784), so this path no longer computes them itself.
        result = self.get_design_result(user_goal=goal)
        # Read with .get: a caller that replaces get_design_result, as the CLI
        # tests do, reaches this line with no cost record, and a verbose print
        # must not be what fails the run.
        breakdown = self._result.metadata.get("cost_breakdown")
        if self.verbose and breakdown is not None:
            print(self._format_cost_breakdown(breakdown))
        if isinstance(self._hooks, FileLoggingHooks):
            self._hooks.end_session(result)
        return result

    async def _run_once_bidirectional(self, goal: str, options: Any) -> None:
        """Drive a bidirectional ``ClaudeSDKClient`` for one headless run,
        auto-answering any ``AskUserQuestion`` with ``HEADLESS_ASKUSER_SENTINEL``.

        One loop iteration per agent turn (mirrors ``StreamingUI.run_agent``'s
        turn loop, minus the human prompt). A turn that ends having called
        AskUserQuestion gets the sentinel injected as the next user turn;
        otherwise the run is complete. Bounded by ``max_turns`` as a backstop.
        """
        async with ClaudeSDKClient(options=options) as client:
            await client.query(goal)
            ism_recovery_attempts: Dict[str, int] = {}
            for _turn in range(self.max_turns + 5):
                asked = False
                async for msg in client.receive_response():
                    self._ingest_message(msg)
                    if self._msg_has_askuserquestion(msg):
                        asked = True
                if self._result.metadata.get("sdk_result", {}).get("is_error"):
                    break  # A terminal SDK failure cannot be answered away.
                if asked and self.headless_auto_answer:
                    if self.verbose:
                        print("[headless] AskUserQuestion raised — injecting "
                              "no-human sentinel and continuing.")
                    await client.query(HEADLESS_ASKUSER_SENTINEL)
                    continue
                # Async-ISM guard: never let the run complete while an ISM job
                # submitted via decima_optimize_seeds is still uncollected. This
                # headless runtime has NO background-completion notification, so a
                # fire-and-forget submit + turn-end would terminate the run before
                # the ISM finishes (observed on MHB@16hpf job 34667013). Inject a
                # blocking-wait directive and keep going until it is collected.
                uncollected = detect_uncollected_ism(self._result.tool_calls)
                if uncollected:
                    if any(ism_recovery_attempts.get(rid, 0) >= 3 for rid in uncollected):
                        break  # Server state may be lost; preserve an explicit incomplete result.
                    for rid in uncollected:
                        ism_recovery_attempts[rid] = ism_recovery_attempts.get(rid, 0) + 1
                    if _turn == self.max_turns + 4:
                        break
                    if self.verbose:
                        print(f"[headless] uncollected ISM run(s) {uncollected} — "
                              "injecting decima_optimize_seeds_wait directive.")
                    await client.query(ISM_WAIT_SENTINEL.format(run_ids=uncollected))
                    continue
                break

    @staticmethod
    async def run(
        goal: str,
        organism: str = "zebrafish",
        model: str = "claude-opus-4-7",
        verbose: bool = True,
        log_dir: Optional[str] = None,
        max_turns: int = 50,
        cli_path: Optional[str] = None,
        confirm_design_plan: bool = True,
        clarify_at_start: bool = True,
        use_harness: bool = True,
        base_url: Optional[str] = None,
        auth_token: Optional[str] = None,
        auth_mode: Optional[str] = None,
        small_fast_model: Optional[str] = None,
        role_agent_model: Optional[str] = None,
        execution_profile: str = "tool-only",
        reporter_cassette: Optional[ReporterCassette] = None,
        cassette_optimizer: str = "ism",
        cassette_ledidi_objective: Optional[str] = None,
        effort: Optional[str] = "xhigh",
        thinking: Optional[Dict[str, Any]] = None,
        disable_prompt_caching: bool = False,
    ) -> DesignResult:
        """Run a one-shot design workflow and return results. (See run_once.)"""
        """
        Run a one-shot design workflow and return results.

        This is the simplest way to use AgenticCREAgent. Creates a new
        session, runs to completion, and returns the DesignResult.

        Uses a bidirectional client with mandatory delegation guards and
        disables optional logging SDK hooks. Reasoning and
        observation logs are rebuilt from the message stream and direct
        ``record_step`` artifacts.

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
            use_harness=use_harness,
            base_url=base_url,
            auth_token=auth_token,
            auth_mode=auth_mode,
            small_fast_model=small_fast_model,
            role_agent_model=role_agent_model,
            enable_sdk_hooks=False,
            execution_profile=execution_profile,
            reporter_cassette=reporter_cassette,
            cassette_optimizer=cassette_optimizer,
            cassette_ledidi_objective=cassette_ledidi_objective,
            effort=effort,
            thinking=thinking,
            disable_prompt_caching=disable_prompt_caching,
        )
        return await agent.run_once(goal)

    # -----------------------------------------------------------------
    # Result assembly
    # -----------------------------------------------------------------

    def _direct_log(self, record: Dict[str, Any]) -> None:
        """Write a record to tool_calls.jsonl (bypasses hook IPC).

        This is the fallback for the runs where hook IPC dies and the hooks
        write nothing. It writes through ``FileLoggingHooks.append_tool_record``,
        which keeps one ``tool_start`` and one closing record per tool call
        however many writers call it. Before that gate existed a healthy run
        logged every call about four times, because this path and the hooks
        both appended (issue #745).
        """
        if not isinstance(self._hooks, FileLoggingHooks):
            return
        jsonl_path = self._hooks.tool_calls_file
        if jsonl_path is None:
            return
        try:
            Path(jsonl_path).parent.mkdir(parents=True, exist_ok=True)
            self._hooks.append_tool_record(record)
        except Exception as e:
            import sys
            print(f"[logging] _direct_log failed: {e}", file=sys.stderr)

    def _tool_name_for(self, tool_use_id: Any) -> Optional[str]:
        """Return the tool a call id names, from the record its start wrote.

        A closing record from this path used to carry no tool name, so a
        reader that saw that record and not the hook's own had a row it
        could not label. The agent already holds the name, so the record
        can carry it.
        """
        if tool_use_id is None:
            return None
        for call in self._result.tool_calls:
            if call.get("tool_use_id") == tool_use_id:
                return call.get("tool_name")
        return None

    def _start_observation(
        self,
        tool_use_id: str,
        tool_name: str,
        tool_input: Any,
        *,
        reasoning: Optional[str] = None,
        agent_role: str = "",
        agent_id: str = "",
    ) -> None:
        """Begin an observation log record. Finalized on ToolResultBlock.

        ``reasoning`` is bound to this tool call directly. If not supplied,
        falls back to the orchestrator's pending buffer (legacy single-agent
        path). ``agent_role`` and ``agent_id`` tag the record with the
        sub-agent that emitted the call (empty for orchestrator-level calls).
        """
        self._obs_step_counter += 1
        bare_name = _strip_mcp_prefix(tool_name)
        if reasoning is None:
            reasoning = " \n\n".join(
                b.strip() for b in self._pending_reasoning_blocks if b and b.strip()
            )
            # Legacy callers expect the buffer to be cleared on bind.
            self._pending_reasoning_blocks = []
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
            "agent_role": agent_role,
            "agent_id": agent_id,
            "_start_time": time.monotonic(),
            "_tool_use_id": tool_use_id,
        }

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
        obs["success"] = tool_call_error({"tool_output": content, "is_error": is_error}) is None
        obs["duration_s"] = duration_s
        obs["result_summary"] = _summarize_result(content)
        self._tally(obs.get("agent_role", ""), result=self._est_tokens(str(content)))
        if isinstance(self._hooks, FileLoggingHooks):
            self._hooks.write_observation(obs)

    # -----------------------------------------------------------------
    # Cost / token instrumentation
    # -----------------------------------------------------------------

    @staticmethod
    def _est_tokens(text: Any) -> int:
        """Rough token estimate (~4 chars/token). Used only for relative
        per-role cost attribution, not billing."""
        if not text:
            return 0
        return (len(str(text)) + 3) // 4

    def _tally(self, role: str, *, out: int = 0, result: int = 0, turn: bool = False) -> None:
        rec = self._role_usage_est.setdefault(
            role or "orchestrator", {"out_tokens": 0, "result_tokens": 0, "turns": 0}
        )
        rec["out_tokens"] += out
        rec["result_tokens"] += result
        if turn:
            rec["turns"] += 1

    _COST_OUT_WEIGHT = 5.0   # opus output:input price ratio ~ 5:1
    _COST_IN_WEIGHT = 1.0

    def _compute_cost_breakdown(self) -> Dict[str, Any]:
        total = self._result.metadata.get("total_cost_usd")
        weights = {
            r: self._COST_OUT_WEIGHT * v.get("out_tokens", 0) + self._COST_IN_WEIGHT * v.get("result_tokens", 0)
            for r, v in self._role_usage_est.items()
        }
        wsum = sum(weights.values()) or 1.0
        per_role = {}
        for r, v in self._role_usage_est.items():
            share = weights[r] / wsum
            per_role[r] = {
                "turns": v.get("turns", 0),
                "est_output_tokens": int(v.get("out_tokens", 0)),
                "est_result_tokens": int(v.get("result_tokens", 0)),
                "volume_share": round(share, 4),
                "est_cost_usd": round(total * share, 4) if isinstance(total, (int, float)) else None,
            }
        return {
            "total_cost_usd": total,
            "aggregate_usage": self._result.metadata.get("usage"),
            "attribution_note": (
                "ESTIMATED per-role: the SDK bills only an aggregate in one-shot "
                "query() mode. Shares = weighted token volume (output x5 + result-input x1, "
                "~opus price ratio); tokens approximated as chars/4. total_cost_usd is exact."
            ),
            "per_role": per_role,
        }

    @staticmethod
    def _format_cost_breakdown(cb: Dict[str, Any]) -> str:
        lines = [f"COST BREAKDOWN (total ${cb.get('total_cost_usd')}):"]
        u = cb.get("aggregate_usage") or {}
        if u:
            lines.append(f"  aggregate tokens: in={u.get('input_tokens')} out={u.get('output_tokens')} "
                         f"cache_read={u.get('cache_read_input_tokens')} cache_write={u.get('cache_creation_input_tokens')}")
        for role, v in sorted(cb.get("per_role", {}).items(), key=lambda kv: -(kv[1].get('volume_share') or 0)):
            lines.append(f"  {role:16s} turns={v['turns']:>4} out~{v['est_output_tokens']:>8} "
                         f"res~{v['est_result_tokens']:>9} share={v['volume_share']*100:5.1f}% est=${v['est_cost_usd']}")
        lines.append("  (per-role is ESTIMATED; total is exact)")
        return "\n".join(lines)

    def _process_message(self, msg: Any) -> None:
        """Process a message and extract results.

        Handles ToolResultBlock to capture tool outputs (needed for result
        extraction). Also writes directly to tool_calls.jsonl as a fallback
        when hook IPC callbacks fail (Stream closed errors).
        """
        if isinstance(msg, AssistantMessage):
            # PR #134 follow-up: route reasoning by parent_tool_use_id. When
            # set, this AssistantMessage was emitted by a sub-agent (Task tool
            # delegation); its text/thinking belong to *that* sub-agent's
            # reasoning buffer, not the orchestrator's.
            parent_id = getattr(msg, "parent_tool_use_id", None)
            is_subagent_msg = parent_id is not None
            if is_subagent_msg:
                buf = self._subagent_pending_reasoning.setdefault(parent_id, [])
                msg_role = self._subagent_role_by_parent.get(parent_id, "subagent")
                msg_agent_id = parent_id
            else:
                buf = self._pending_reasoning_blocks
                msg_role = ""
                msg_agent_id = ""

            # DEFECT-1 (2026-06) — parallel-batch follower reasoning.
            # A single AssistantMessage may carry preceding thinking/text
            # then MULTIPLE ToolUseBlocks (a parallel tool batch). All of
            # those calls share ONE block of model reasoning — the text the
            # model emitted before deciding to fire the batch.
            #
            # Chosen semantics: CARRY. We snapshot the reasoning the first
            # time a ToolUseBlock is hit in this message and reuse that same
            # snapshot for every subsequent ToolUseBlock in the same message,
            # so followers are not reason_len=0. We do NOT re-emit it into
            # the next message's buffer (it is consumed by this batch), and
            # we do NOT double-count: each call records the snapshot once.
            #
            # The buffer is cleared via ``buf.clear()`` (mutate in place) so
            # the snapshot/clear works identically for the orchestrator's
            # ``_pending_reasoning_blocks`` and a sub-agent's buffer — the
            # previous code relied on a subtle list-aliasing side-effect of
            # rebinding ``self._pending_reasoning_blocks = []`` while ``buf``
            # still pointed at the old list, which happened to carry the
            # reasoning to followers but was fragile and undocumented.
            batch_reasoning: Optional[str] = None
            self._tally(msg_role, turn=True)

            for block in msg.content:
                if isinstance(block, TextBlock):
                    # Only let the orchestrator's text define the final-text
                    # summary — sub-agent trailing text is internal monologue.
                    if not is_subagent_msg:
                        self._final_text = block.text
                    if block.text and block.text.strip():
                        buf.append(block.text)
                        self._reasoning_provenance["text_blocks"] += 1
                    self._tally(msg_role, out=self._est_tokens(block.text))
                elif isinstance(block, ToolUseBlock):
                    # If the orchestrator is emitting a Task/Agent tool_use,
                    # capture the sub-agent role from its `subagent_type`
                    # input so we can tag downstream sub-agent messages
                    # with the right role.
                    if not is_subagent_msg:
                        bare_name = _strip_mcp_prefix(block.name)
                        if bare_name in ("Task", "Agent") and isinstance(block.input, dict):
                            subtype = block.input.get("subagent_type") or ""
                            child_role = (
                                subtype[: -len("-agent")]
                                if subtype.endswith("-agent") else subtype
                            ) or "subagent"
                            self._subagent_role_by_parent[block.id] = child_role

                    # Snapshot the accumulated reasoning ONCE per message
                    # (the lead's reasoning) and reuse it for all followers.
                    if batch_reasoning is None:
                        batch_reasoning = " \n\n".join(
                            b.strip() for b in buf if b and b.strip()
                        )
                        # Clear in place so the snapshot isn't re-consumed by
                        # the next message; works for both buffer kinds.
                        buf.clear()
                    reasoning = batch_reasoning

                    self._result.tool_calls.append({
                        "tool_name": block.name,
                        "tool_input": block.input,
                        "tool_use_id": block.id,
                        "reasoning": reasoning,
                        "agent_role": msg_role,
                        "agent_id": msg_agent_id,
                        # Outcome fields, declared here and filled by
                        # _record_call_outcome() when the matching
                        # ToolResultBlock arrives. The sibling observation
                        # record already does this: _finalize_observation
                        # sets obs["success"] = not is_error. The call
                        # record never did, so the bench consumer's
                        # assume-success default
                        # (scripts/cre-designbench/bench_schema.py, ok =
                        # bool(tc.get("success", True)) and not
                        # tc.get("error")) graded a 1800 s MCP abort or a
                        # Python traceback as a clean call. Issue #503.
                        #
                        # success starts as None, not True, so a call that
                        # never receives a result stays visibly unfinished
                        # rather than defaulting to ok.
                        "timestamp": datetime.now().isoformat(),
                        "success": None,
                        "error": None,
                        "duration_ms": None,
                    })
                    self._direct_log({
                        "event": "tool_start",
                        "timestamp": datetime.now().isoformat(),
                        "tool_name": block.name,
                        "tool_use_id": block.id,
                        "agent_role": msg_role,
                        "agent_id": msg_agent_id,
                    })
                    # Pass reasoning + role explicitly so _start_observation
                    # doesn't double-bind from the wrong buffer.
                    self._start_observation(
                        block.id,
                        block.name,
                        block.input,
                        reasoning=reasoning,
                        agent_role=msg_role,
                        agent_id=msg_agent_id,
                    )
                elif isinstance(block, ThinkingBlock):
                    # Thinking blocks: tag the parent reasoning trace only
                    # for orchestrator-level thoughts; sub-agent thinking
                    # is already attributed via its buffer below.
                    if not is_subagent_msg:
                        self._result.reasoning_trace.append(block.thinking)
                    if block.thinking and block.thinking.strip():
                        buf.append(block.thinking)
                    # Provenance: reasoning_trace mixes ThinkingBlock text and
                    # TextBlock prose with no marker, so a downstream
                    # faithfulness/grounding analysis cannot tell model
                    # reasoning from user-facing narration. With
                    # thinking.display defaulting to "omitted" (and the SDK
                    # unable to request "summarized" — see __init__), a
                    # ThinkingBlock's text is often EMPTY, which means a
                    # trace that looks like reasoning may be entirely prose.
                    # Count both so the ratio is auditable per run.
                    self._reasoning_provenance["thinking_blocks"] += 1
                    if block.thinking and block.thinking.strip():
                        self._reasoning_provenance["thinking_nonempty"] += 1
                    self._tally(msg_role, out=self._est_tokens(block.thinking))
                elif isinstance(block, ToolResultBlock):
                    # Capture tool output — match back to the originating tool call
                    tool_use_id = getattr(block, "tool_use_id", None)
                    content = getattr(block, "content", None)
                    is_error = getattr(block, "is_error", False)
                    self._record_call_outcome(tool_use_id, content, is_error)
                    self._direct_log({
                        "event": "tool_end",
                        "timestamp": datetime.now().isoformat(),
                        "tool_name": self._tool_name_for(tool_use_id),
                        "tool_use_id": tool_use_id,
                        "is_error": is_error,
                    })
                    self._finalize_observation(tool_use_id, content, is_error)

        elif isinstance(msg, ToolResultBlock):
            # ToolResultBlock may also appear as a top-level message in some SDK versions
            tool_use_id = getattr(msg, "tool_use_id", None)
            content = getattr(msg, "content", None)
            is_error = getattr(msg, "is_error", False)
            self._record_call_outcome(tool_use_id, content, is_error)
            self._direct_log({
                "event": "tool_end",
                "timestamp": datetime.now().isoformat(),
                "tool_name": self._tool_name_for(tool_use_id),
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
                    self._record_call_outcome(tool_use_id, content, is_error)
                    self._direct_log({
                        "event": "tool_end",
                        "timestamp": datetime.now().isoformat(),
                        "tool_name": self._tool_name_for(tool_use_id),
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
                # Don't overwrite a payload or an outcome already captured
                # via the content blocks above.
                self._record_call_outcome(
                    tool_use_id, content, is_error, overwrite=False
                )
                self._direct_log({
                    "event": "tool_end",
                    "timestamp": datetime.now().isoformat(),
                    "tool_name": self._tool_name_for(tool_use_id),
                    "tool_use_id": tool_use_id,
                    "is_error": is_error,
                })

        elif isinstance(msg, ResultMessage):
            previous = self._result.metadata.get("sdk_result", {})
            is_error = getattr(msg, "is_error", False) is True
            if previous.get("is_error") and not is_error:
                previous_error = previous.get("result") or str(previous.get("subtype") or "SDK run failed")
                if self._result.status == "failed" and self._result.error_message == previous_error:
                    self._result.status = "pending"
                    self._result.error_message = None
            self._result.metadata["sdk_result"] = {
                "is_error": is_error,
                "subtype": getattr(msg, "subtype", None),
                "result": sdk_error_message(msg) if is_error else getattr(msg, "result", None),
            }
            if is_error:
                self._result.metadata.setdefault("sdk_failures", []).append(
                    dict(self._result.metadata["sdk_result"])
                )
            self._result.metadata["total_cost_usd"] = getattr(msg, "total_cost_usd", None)
            self._result.metadata["num_turns"] = getattr(msg, "num_turns", None)
            self._result.metadata["duration_ms"] = getattr(msg, "duration_ms", None)
            self._result.metadata["session_id"] = getattr(msg, "session_id", None)
            usage = getattr(msg, "usage", None)
            if usage is not None:
                if not isinstance(usage, dict):
                    usage = {k: getattr(usage, k) for k in
                             ("input_tokens", "output_tokens",
                              "cache_creation_input_tokens", "cache_read_input_tokens")
                             if hasattr(usage, k)}
                self._result.metadata["usage"] = dict(usage)

    def _record_call_outcome(
        self,
        tool_use_id: Any,
        content: Any,
        is_error: Any,
        *,
        overwrite: bool = True,
    ) -> None:
        """Bind a tool result back onto its ``tool_calls`` record.

        Stores the payload AND the outcome: success, error text and the
        elapsed wall time. ``is_error`` is bound at all four result handlers
        but reached only ``is_error`` and ``_direct_log``, so a consumer
        computing ok from ``success``/``error`` saw an unbroken run of
        successes (issue #503).

        A tool_use_id can receive more than one delivery: the primary
        ``UserMessage.content`` block and the legacy ``tool_use_result``
        dict come from the same payload, and the second one carries
        ``is_error=None``. ``not None`` is True, so the outcome must sit
        inside the same guard that protects the payload. Otherwise the
        second bind flips a recorded failure back to success.
        """
        if tool_use_id is None:
            return
        for call in self._result.tool_calls:
            if call.get("tool_use_id") != tool_use_id:
                continue
            if overwrite or "tool_output" not in call:
                call["tool_output"] = content
                call["is_error"] = is_error is True
                call["success"] = not is_error
                # Keep error text truthy whenever the tool reported a
                # failure, so a consumer reading only ``error`` still sees it.
                call["error"] = (
                    (_summarize_result(content)
                     or "tool reported is_error with no result content")
                    if is_error else None
                )
                started = call.get("timestamp")
                if started:
                    try:
                        elapsed = datetime.now() - datetime.fromisoformat(started)
                        call["duration_ms"] = round(
                            elapsed.total_seconds() * 1000, 3
                        )
                    except (TypeError, ValueError):
                        pass
            return

    def _clarification_denial_reason(self) -> str:
        """Say which start-of-run topics the gate is still waiting for.

        A run on 2026-12-18 printed "Answer the start-of-run clarification
        before scientific work." 154 times. The person had answered, and
        neither they nor the model could tell which topic the batch missed
        (issue #753). The reason now names the topics the last batch carried
        and the ones it did not.
        """
        from agenticcre.cli.stream import (STARTUP_TOPIC_HEADERS,
                                            STARTUP_TOPICS_REQUIRED)

        seen = self._result.metadata.get("clarification_topics_seen")
        if not seen:
            return ("Ask the four start-of-run clarification questions in one "
                    "AskUserQuestion call before scientific work.")
        missing = sorted(STARTUP_TOPICS_REQUIRED - set(seen))
        if not missing:
            return "Answer the start-of-run clarification before scientific work."
        # Name the pinned header, not the internal key. The model has to write
        # the header, and "target_timepoint" is not a header it should write.
        headers = [STARTUP_TOPIC_HEADERS.get(topic, topic) for topic in missing]
        covered = [STARTUP_TOPIC_HEADERS.get(topic, topic) for topic in seen]
        return (f"The start-of-run batch covered {', '.join(covered)}. "
                f"Ask the four questions again in one AskUserQuestion call. "
                f"Give each missing topic its own question, under this header: "
                f"{', '.join(headers)}.")

    def _parse_tool_output(self, raw: Any) -> Optional[Dict[str, Any]]:
        """Compatibility wrapper for the shared SDK/MCP normalization."""
        return parse_tool_output(raw)

    def _reset_qc_report_log(self) -> None:
        """Drop the per-call QC log so one assembly rebuilds it whole.

        A side channel never fails a run, so a failure here is reported
        and swallowed.
        """
        if not (isinstance(self._hooks, FileLoggingHooks) and self._hooks.session_dir):
            return
        path = self._hooks.session_dir / "qc_reports.jsonl"
        try:
            if path.exists():
                path.unlink()
        except Exception as e:  # noqa: BLE001
            import sys
            print(f"[logging] qc_reports reset failed: {e}", file=sys.stderr)

    def _extract_results_from_tool_calls(self) -> None:
        """Extract key results from recorded tool calls into DesignResult."""
        errors = []
        # Rebuild the QC history instead of adding to it, the way
        # ``tool_errors`` below is rebuilt. This method replays every
        # recorded call, and ``get_design_result`` can run more than once:
        # ``__aexit__`` calls it again after a caller already has. Nothing
        # in this repository enters the agent as a context manager, so
        # that path is reached only by a user following the class
        # docstring. Appending gave six records for three QC calls,
        # so the audit artifact over-reported how often QC ran and the
        # exit line said "read 6 reports" for three measurements (#844).
        self._result.metadata.pop("qc_reports", None)
        self._result.metadata.pop("scores_not_for_designed_sequence", None)
        self._result.metadata.pop("failed_design_calls", None)
        self._reset_qc_report_log()
        for call in self._result.tool_calls:
            tool_name = _strip_mcp_prefix(call.get("tool_name", ""))
            error = tool_call_error(call)
            if error is not None:
                errors.append({"tool_name": tool_name, "tool_use_id": call.get("tool_use_id"), "error": error})
                continue
            raw_output = call.get("tool_output")
            if raw_output is None:
                continue
            tool_output = self._parse_tool_output(raw_output)
            if tool_output is None:
                continue
            self._extract_tool_result(tool_name, tool_output)
        self._result.metadata["tool_errors"] = errors

        # A design can supersede a quoted endogenous candidate on a retry.
        # Match Polygraph to the design even when it was scored in an earlier batch.
        if self._result.sequence_is_tool_derived and self._result.designed_sequence:
            calls = [call for call in self._result.tool_calls
                     if _strip_mcp_prefix(call.get("tool_name", "")) == "polygraph_score"]
            if calls:
                evidence = sequence_evidence(self._result.designed_sequence.upper(), calls)
                unbound = self._result.metadata.get("scores_not_for_designed_sequence", {})
                unbound.pop("naturalness", None)
                previous = self._result.scores.pop("naturalness", None)
                if previous is not None and not evidence.first_polygraph_row_matches:
                    unbound["naturalness"] = previous
                if unbound:
                    self._result.metadata["scores_not_for_designed_sequence"] = unbound
                else:
                    self._result.metadata.pop("scores_not_for_designed_sequence", None)
                if evidence.naturalness is not None:
                    self._result.scores["naturalness"] = evidence.naturalness

    def _apply_report_export_status(self, master) -> None:
        """Persisted export failures remain failures for CLI and SDK callers."""
        export = master.audit_json.get("sequence_export", {}) if master is not None else {}
        if master is not None:
            self._result.metadata["sequence_export"] = dict(export)
            self._result.metadata["report_claims"] = master.audit_json.get("report_claims", {})
        error = None
        if export.get("status") == "failed":
            error = "Final sequence export failed: " + str(export.get("error") or "no usable FASTA")
        previous_error = self._report_export_error
        self._report_export_error = error
        if (not error and previous_error and self._result.status == "failed"
                and self._result.error_message == previous_error):
            self._result.status = "designed" if self._result.sequence_is_tool_derived else "completed"
            self._result.success = True
            self._result.error_message = None
        if error:
            self._result.success = False
            # Preserve a more specific pre-existing failure, even if it has no
            # message. The export audit remains available in metadata. Only
            # an error installed by this helper may be replaced or recovered.
            if self._result.status not in ("failed", "error", "unverified_sequence"):
                self._result.status = "failed"
                if not self._result.error_message or self._result.error_message == previous_error:
                    self._result.error_message = error
            elif previous_error and self._result.error_message == previous_error:
                self._result.error_message = error

    def _apply_tool_failure_status(self) -> None:
        """A successful retry can recover a design; unrelated calls cannot."""
        calls = self._result.tool_calls
        design_calls = [c for c in calls if _strip_mcp_prefix(c.get("tool_name", "")) in SEQUENCE_PRODUCING_TOOLS]
        error = None
        if design_calls:
            latest = design_calls[-1]
            error = tool_call_error(latest)
            if latest.get("tool_output") is None and not error:
                error = "Design tool has not returned a result"
            elif not error and parse_tool_output(latest.get("tool_output")) is None:
                error = "Design tool returned no usable structured result"
        elif calls and all(tool_call_outcome(c) == "failure" for c in calls):
            error = tool_call_error(calls[-1])
        previous_error = self._tool_failure_error
        self._tool_failure_error = error
        if not error and previous_error and self._result.status == "failed" and self._result.error_message == previous_error:
            self._result.status = "designed" if self._result.sequence_is_tool_derived else "completed"
            self._result.success = True
            self._result.error_message = None
        if error:
            self._result.success = False
            # Preserve the established prose-provenance verdict. Its actual
            # tool failure remains available in metadata.tool_errors.
            if self._result.sequence_provenance not in (
                SequenceProvenance.PROSE_SCRAPE, SequenceProvenance.DISCOVERY
            ):
                self._result.status = "failed"
                self._result.error_message = error

    def _apply_unrecovered_oracle_failure(self) -> None:
        """A failed scientific oracle cannot be cleared by a report or lookup."""
        oracle_calls = []
        for call in self._result.tool_calls:
            bare = _strip_mcp_prefix(call.get("tool_name", ""))
            if (bare in SEQUENCE_PRODUCING_TOOLS or bare in PREDICTION_TOOLS
                    or bare == "quick_ood_score"):
                oracle_calls.append(call)
        failures = [c for c in oracle_calls if tool_call_outcome(c) == "failure"]
        successes = [c for c in oracle_calls if tool_call_outcome(c) == "success"]
        error = None
        if failures and not successes and not self._result.sequence_is_tool_derived:
            last = failures[-1]
            error = (f"Scientific oracle failed ({_strip_mcp_prefix(last.get('tool_name', ''))}): "
                     f"{tool_call_error(last) or 'unknown error'}")
        previous = self._oracle_failure_error
        self._oracle_failure_error = error
        if not error and previous and self._result.status == "failed" and self._result.error_message == previous:
            self._result.status = "designed" if self._result.sequence_is_tool_derived else "completed"
            self._result.success = True
            self._result.error_message = None
        elif error and (self._result.status in {"pending", "completed", "designed", "incomplete"}
                        or (previous and self._result.error_message == previous)):
            # Preserve an existing, more specific terminal diagnosis (for
            # example an uncollected job, SDK error, or prose provenance).
            self._result.status = "failed"
            self._result.success = False
            self._result.error_message = error

    def _set_designed_sequence(
        self,
        sequence: Optional[str],
        provenance: SequenceProvenance,
    ) -> None:
        """Assign ``designed_sequence`` together with where it came from.

        Every assignment site goes through here so the provenance record
        always describes the sequence currently held. A falsy sequence
        resets the provenance to "unknown" rather than leaving a stale
        claim behind.

        ``DesignResult.sequence_provenance`` is the only record. Nothing
        copies it into ``metadata``: a second copy can disagree with the
        field, and a reader cannot tell which half to believe. Every
        serializer reads the field — ``to_dict``, ``summary``,
        ``to_fasta``, ``cli._save_results`` and the master report's
        ``audit_json``.

        Args:
            sequence: The sequence to record. May be None when a tool
                returned no sequence.
            provenance: Where the sequence came from.
        """
        self._result.set_designed_sequence(sequence, provenance)

    def _record_design_outcome(self, tool_name: str) -> None:
        """Record the status a design tool's output earns.

        Call after ``_set_designed_sequence``, so the sequence in the
        result is the one this tool just reported.

        Each branch of ``_extract_tool_result`` used to set
        ``status="designed"`` and ``success=True`` unconditionally,
        including when ``output.get("best_sequence")`` was absent. That
        left a success-looking result holding no sequence. A tool in
        ``SEQUENCE_PRODUCING_TOOLS`` exists to return a sequence, so an
        output without one is that tool failing.

        Args:
            tool_name: Bare tool name, named in the error message.
        """
        if self._result.designed_sequence:
            self._result.status = "designed"
            self._result.success = True
            self._result.error_message = None
            self._result.metadata["design_selection_required"] = False
            return

        self._result.status = "failed"
        self._result.success = False
        if not self._result.error_message:
            self._result.error_message = MISSING_TOOL_SEQUENCE_MESSAGE.format(
                tool=tool_name
            )

    def _assign_design_scores(self, scores: Dict[str, Any]) -> None:
        """Replace the design's scores, keeping the one key no optimizer owns.

        An optimizer branch reports only its own metrics, so assigning its
        dict is what keeps an earlier call's numbers off this sequence
        (#845). ``naturalness`` is not an optimizer metric. The Polygraph
        branch writes it, and the reconciliation at the end of assembly
        either binds it to the delivered design or moves it to
        ``scores_not_for_designed_sequence``. That reconciliation reads the
        value out of ``scores``, so dropping it here loses the orphan
        before anything can quarantine it.

        Args:
            scores: The metrics this optimizer call reported.
        """
        naturalness = self._result.scores.get("naturalness")
        self._result.scores = dict(scores)
        if naturalness is not None:
            self._result.scores["naturalness"] = naturalness

    def _optimizer_output_is_usable(self, tool_name: str, sequence: Any) -> bool:
        """Whether an optimizer branch may apply its output to the result.

        A non-blank string lets the branch record the new design as usual.
        Without a usable sequence or an existing design, retain #803's
        failure path: this run designed nothing. Without a usable sequence
        but with a design already held, only the call failed (#840). Keep
        the design and its associated fields. Record every failed call
        in order, whether or not a design is held. Both missing-sequence
        cases return False: callers quarantine the reported numbers in
        ``scores_not_for_designed_sequence`` and skip the remaining fields.

        Args:
            tool_name: Bare tool name, recorded for a failed call.
            sequence: The sequence reported by this optimizer call.
        """
        if isinstance(sequence, str) and sequence.strip():
            return True
        if self._result.designed_sequence:
            self._result.metadata.setdefault("failed_design_calls", []).append(tool_name)
        else:
            self._result.metadata.setdefault("failed_design_calls", []).append(tool_name)
            self._set_designed_sequence(None, SequenceProvenance.TOOL)
            # Clear, because a result with no sequence must not keep scores
            # that describe one. The seeds_wait branch cleared them before
            # this helper existed, and the optimizer branches used to
            # overwrite them with the zeros of `output.get(key, 0)`.
            self._result.scores.clear()
            self._record_design_outcome(tool_name)
        return False

    def _extract_tool_result(self, tool_name: str, output: Dict[str, Any]) -> None:
        """Extract results from a single tool output into the DesignResult."""
        if tool_name == "decima_optimize_seeds_wait":
            # Keep every arm and its objective: different objectives do not
            # share a score scale, so the server may deliberately omit a winner.
            candidates = [
                dict(seed, sequence_provenance=SequenceProvenance.TOOL.value)
                for seed in output.get("seeds", [])
                if isinstance(seed, dict) and seed.get("best_sequence")
                and not tool_call_error({"tool_output": seed})
                and str(seed.get("status", "")).lower() not in {"pending", "running", "submitted", "queued", "in_progress"}
            ]
            self._result.metadata["design_candidates"] = candidates
            self._result.metadata["seed_optimization_result"] = output
            winner = output.get("best_seed")
            if (isinstance(winner, dict) and winner.get("best_sequence")
                    and not tool_call_error({"tool_output": winner})
                    and str(winner.get("status", "")).lower() not in {"pending", "running", "submitted", "queued", "in_progress"}):
                self._extract_tool_result("optimize_sequence", {
                    "target_celltype": output.get("target_celltype"), **winner,
                })
            elif candidates and output.get("best_seed_per_objective"):
                self._set_designed_sequence(None, SequenceProvenance.TOOL)
                self._result.scores.clear()
                self._result.metadata["design_selection_required"] = True
                self._result.status = "completed"
                self._result.success = True
                self._result.error_message = None
            else:
                self._optimizer_output_is_usable(tool_name, None)
                if not self._result.designed_sequence:
                    self._result.scores.clear()

        elif tool_name in ("optimize_sequence", "grelu_optimize", "mammalian_optimize"):
            # Do not fabricate missing metrics or label gReLU's *_final
            # measurements as scores of its (possibly earlier) best_sequence.
            scores = {
                key: output[key] for key in (
                    "best_score", "start_score", "improvement", "target_mean", "background_mean"
                ) if output.get(key) is not None
            }
            if self._optimizer_output_is_usable(tool_name, output.get("best_sequence")):
                self._set_designed_sequence(output.get("best_sequence"), SequenceProvenance.TOOL)
            else:
                # No sequence means these numbers describe no delivered design,
                # even on the first call. Keep them only in the quarantine.
                self._result.metadata.setdefault("scores_not_for_designed_sequence", {}).update(scores)
                return
            self._result.metadata["design_selection_required"] = False
            self._result.metadata["optimization_result"] = output
            self._result.target_celltype = output.get("target_celltype") or output.get("target_celltypes")
            self._result.timepoint = output.get("timepoint")
            self._assign_design_scores(scores)
            self._record_design_outcome(tool_name)

        elif tool_name in ("decima_optimize", "ledidi_optimize"):
            scores = {
                score_key: output[output_key] for score_key, output_key in (
                    ("specificity", "best_score"), ("start_score", "start_score"),
                    ("improvement", "improvement"), ("target_mean", "target_mean"),
                    ("background_mean", "background_mean"),
                ) if output.get(output_key) is not None
            }
            if self._optimizer_output_is_usable(tool_name, output.get("best_sequence")):
                self._set_designed_sequence(
                    output.get("best_sequence"), SequenceProvenance.TOOL
                )
            else:
                # No sequence means these numbers describe no delivered design,
                # even on the first call. Keep them only in the quarantine.
                self._result.metadata.setdefault("scores_not_for_designed_sequence", {}).update(scores)
                return
            self._result.target_celltype = output.get("target_celltype")
            self._result.timepoint = output.get("timepoint")
            self._assign_design_scores(scores)
            self._record_design_outcome(tool_name)

        elif tool_name == "similarity_optimize":
            scores = {
                score_key: output[output_key] for score_key, output_key in (
                    ("specificity", "best_score"), ("start_score", "start_score"),
                    ("improvement", "improvement"), ("sequence_similarity", "similarity"),
                ) if output.get(output_key) is not None
            }
            if self._optimizer_output_is_usable(tool_name, output.get("best_sequence")):
                self._set_designed_sequence(
                    output.get("best_sequence"), SequenceProvenance.TOOL
                )
            else:
                # No sequence means these numbers describe no delivered design,
                # even on the first call. Keep them only in the quarantine.
                self._result.metadata.setdefault("scores_not_for_designed_sequence", {}).update(scores)
                return
            self._result.target_celltype = output.get("target_celltype")
            self._result.timepoint = output.get("timepoint")
            self._assign_design_scores(scores)
            self._result.metadata["optimization_method"] = "similarity_weighted"
            self._record_design_outcome(tool_name)

        elif tool_name == "multi_init_optimize":
            scores = {
                score_key: output[output_key] for score_key, output_key in (
                    ("specificity", "best_score"),
                ) if output.get(output_key) is not None
            }
            if self._optimizer_output_is_usable(tool_name, output.get("best_sequence")):
                self._set_designed_sequence(
                    output.get("best_sequence"), SequenceProvenance.TOOL
                )
            else:
                # No sequence means these numbers describe no delivered design,
                # even on the first call. Keep them only in the quarantine.
                self._result.metadata.setdefault("scores_not_for_designed_sequence", {}).update(scores)
                return
            self._result.target_celltype = output.get("target_celltype")
            self._result.timepoint = output.get("timepoint")
            self._assign_design_scores(scores)
            self._result.metadata["optimization_method"] = "multi_init"
            self._record_design_outcome(tool_name)

        elif tool_name == "ledidi_edit":
            scores = {
                key: output[key] for key in ("final_score", "num_edits")
                if output.get(key) is not None
            }
            if self._optimizer_output_is_usable(tool_name, output.get("edited_sequence")):
                self._set_designed_sequence(
                    output.get("edited_sequence"), SequenceProvenance.TOOL
                )
            else:
                # No sequence means these numbers describe no delivered design,
                # even on the first call. Keep them only in the quarantine.
                self._result.metadata.setdefault("scores_not_for_designed_sequence", {}).update(scores)
                return
            self._assign_design_scores(scores)
            self._record_design_outcome(tool_name)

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
            if isinstance(scores, list) and scores and isinstance(scores[0], dict):
                naturalness = scores[0].get("naturalness")
                if type(naturalness) in (float, int) and math.isfinite(naturalness):
                    self._result.scores["naturalness"] = naturalness

        elif tool_name == "compute_qc_score":
            # M3: persist the QC report to disk so synthesis_server can read it
            self._result.metadata["qc_report"] = output
            self._result.metadata.setdefault("qc_reports", []).append(output)
            if isinstance(self._hooks, FileLoggingHooks) and self._hooks.session_dir:
                qc_path = self._hooks.session_dir / "qc_report.json"
                try:
                    qc_path.write_text(json.dumps(output, indent=2, default=str))
                except Exception as e:
                    import sys
                    print(f"[logging] qc_report write failed: {e}", file=sys.stderr)
                try:
                    with (self._hooks.session_dir / "qc_reports.jsonl").open("a") as f:
                        f.write(json.dumps(output, default=str) + "\n")
                except Exception as e:
                    import sys
                    print(f"[logging] qc_reports write failed: {e}", file=sys.stderr)

    def _run_attempted_design(self) -> bool:
        """Report whether this run tried to produce a sequence.

        Read from what the run recorded, never from how the goal was
        worded. Either signal is enough:

        1. ``tool_calls`` holds a call to a tool in
           ``SEQUENCE_PRODUCING_TOOLS``. The call is recorded by name
           before its output is read, so a design tool that errored or
           returned no sequence still counts as an attempt.
        2. ``ml_prediction_report.json`` declares at least one design
           run (see ``_ml_report_declares_design``). That report is the
           plan's design objective in recorded form.

        The goal text is not a signal. A keyword list cannot separate
        "design an enhancer" from "analyse the design of this
        enhancer", and it misses every design verb nobody thought to
        add ("create", "build", "mutate", a noun-only goal). Both
        errors are silent, and the false positive is the worse one: it
        writes a sequence the run only quoted into
        ``designed_sequence``.

        A run with neither signal attempted no design and claims none.
        ``_extract_sequence_from_text`` parks any sequence in the prose
        under ``metadata`` instead of reporting it as this run's
        output.
        """
        for call in self._result.tool_calls:
            bare_name = _strip_mcp_prefix(call.get("tool_name", ""))
            if bare_name in SEQUENCE_PRODUCING_TOOLS:
                return True
        return self._ml_report_declares_design()

    _goal_requests_design = staticmethod(goal_requests_design)

    def _requested_design(self, user_goal: str) -> bool:
        requested = self._result.metadata.get("requested_task")
        if requested is not None:
            return requested == "design"
        return (self._result.metadata.get("user_approved_plan") is True
                or self._goal_requests_design(user_goal or self._last_user_goal)
                or self._run_attempted_design())

    def _ml_report_declares_design(self) -> bool:
        """Report whether the AI/ML role's report declares a design run.

        Reads ``${SESSION_DIR}/ml_prediction_report.json`` as the role
        wrote it, without schema coercion: this runs before
        master-report assembly and only needs to know whether any of
        ``ML_REPORT_DESIGN_KEYS`` carries content. A missing,
        unreadable or malformed report reads as "no design declared".
        """
        session_dir = self._session_dir()
        if session_dir is None:
            return False
        report_path = session_dir / "ml_prediction_report.json"
        if not report_path.exists():
            return False
        data = self._safe_load_json(report_path)
        if not isinstance(data, dict):
            return False
        return any(data.get(key) for key in ML_REPORT_DESIGN_KEYS)

    def _extract_sequence_from_text(self, attempted_design: bool) -> None:
        """Resolve the final quoted sequence against this run's tool records."""
        result = self._result
        if result.designed_sequence or result.metadata.get("design_selection_required"):
            return
        sequence = final_answer_sequence(self._final_text)
        if sequence is None:
            return
        evidence = sequence_evidence(sequence, result.tool_calls)
        if not attempted_design and not evidence.source:
            result.metadata["unattributed_final_text_sequence"] = sequence
            return

        evidence_record = {"scoring_calls": evidence.scoring_calls}
        if evidence.source:
            evidence_record["source"] = evidence.source
        candidate_scores = {} if evidence.naturalness is None else {"naturalness": evidence.naturalness}
        # The collector initially copies optimizer summaries and the first
        # Polygraph row. Only an indexed score for this candidate belongs here.
        unrelated = {
            **result.metadata.get("scores_not_for_designed_sequence", {}),
            **dict(result.scores),
        }
        if evidence.first_polygraph_row_matches:
            unrelated.pop("naturalness", None)
        if unrelated:
            result.metadata.setdefault("scores_not_for_designed_sequence", {}).update(unrelated)

        if not attempted_design and not self._requested_design(""):
            result.metadata["endogenous_candidate"] = {
                "sequence": sequence, **evidence_record, "scores": candidate_scores,
            }
            result.scores.clear()
            return

        result.scores = candidate_scores
        result.metadata["final_sequence_evidence"] = evidence_record
        if evidence.source:
            self._set_designed_sequence(sequence, SequenceProvenance.DISCOVERY)
            explanation = (
                f"{evidence.source['tool']} returned the sequence quoted in the final answer. "
                "No optimized sequence was returned."
            )
        else:
            self._set_designed_sequence(sequence, SequenceProvenance.PROSE_SCRAPE)
            explanation = UNVERIFIED_SEQUENCE_MESSAGE
        if evidence.scoring_calls:
            scorers = dict.fromkeys(call["tool"] for call in evidence.scoring_calls)
            explanation += " Scored in this run by " + ", ".join(scorers) + "."
        else:
            explanation += " No matching successful scoring call was found in the recorded evidence."
        if unrelated:
            explanation += " " + ORPHANED_SCORES_MESSAGE
        if result.status in ("pending", "designed", "completed") or result.success:
            result.status = STATUS_UNVERIFIED_SEQUENCE
        result.success = False
        self._sequence_explanation = explanation
        result.error_message = " ".join(filter(None, [result.error_message, explanation]))

    # -----------------------------------------------------------------
    # PR-F (D-4, D-5): role-based pipeline — master report assembly
    # -----------------------------------------------------------------

    def _session_dir(self) -> Optional[Path]:
        """Return session_dir from FileLoggingHooks, or None.

        Helper used by the master-report assembly path. Mirrors the
        ``${SESSION_DIR}`` env var the sub-agent prompts reference so
        on-disk artifacts the agents wrote line up with what we read.
        """
        if isinstance(self._hooks, FileLoggingHooks) and self._hooks.session_dir:
            return self._hooks.session_dir
        return self._runtime_session_dir

    def _safe_load_json(self, path: Path) -> Optional[Dict[str, Any]]:
        """Best-effort JSON loader returning None on any failure.

        Failures are logged to stderr but never raised — graceful
        degradation is required because role reports are written by
        sub-agents we don't fully control.
        """
        try:
            with open(path) as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, OSError) as e:
            import sys
            print(
                f"[master-report] failed to load {path}: {e}",
                file=sys.stderr,
            )
            return None

    @staticmethod
    def _stringify_notes(value: Any) -> str:
        """Normalize role-report notes/caveats into a plain string."""
        if value is None:
            return ""
        if isinstance(value, str):
            return value
        if isinstance(value, list):
            return "\n".join(str(v) for v in value)
        if isinstance(value, dict):
            return json.dumps(value, indent=2, default=str)
        return str(value)

    @staticmethod
    def _coerce_candidate_for_schema(candidate: Dict[str, Any]) -> Dict[str, Any]:
        """Map common agent-emitted candidate aliases to CandidateSequence.

        Live role agents sometimes emit richer, task-specific candidate JSON
        (``source_gene``, ``marker_gene``, ``genomic_coords``) instead of the
        strict dataclass fields (``gene``, ``coords``).  Master-report assembly
        should preserve these reports rather than treating them as missing.
        """
        c = dict(candidate)
        raw_provenance = c.get("provenance")
        source = c.get("source") or c.get("anchor_type") or c.get("candidate_type")
        if isinstance(raw_provenance, str) and raw_provenance and not source:
            raise ValueError("A candidate with descriptive provenance needs an explicit source")
        provenance = (
            {"description": raw_provenance} if isinstance(raw_provenance, str)
            else dict(raw_provenance or {})
        )

        gene = (
            c.get("gene")
            or c.get("source_gene")
            or c.get("marker_gene")
            or c.get("anchor_gene")
            or c.get("gene_symbol")
            or provenance.get("gene")
            or provenance.get("source_gene")
            or provenance.get("marker_gene")
            or provenance.get("anchor_gene")
        )
        coords = (
            c.get("coords")
            or c.get("genomic_coords")
            or c.get("genomic_coordinates")
            or c.get("coordinate")
        )
        if not coords and all(k in c for k in ("chrom", "start", "end")):
            coords = f"chr{str(c['chrom']).removeprefix('chr')}:{c['start']}-{c['end']}"

        source = source or "literature"
        if source in {"encode_screen", "ncbi_rfe"}:
            provenance.setdefault("annotation_provider", source)
            source = "annotated_cre"
        elif source not in {"atac_peak", "annotated_cre", "tss_proximal", "literature"}:
            source = "literature" if "literature" in str(source).lower() else "tss_proximal"

        # Keep the original identifiers and non-canonical fields available to
        # downstream reviewers in provenance.
        for key in (
            "candidate_id", "id", "source_gene", "marker_gene", "anchor_gene",
            "source_detail", "anchor_type", "genomic_coords",
            "genomic_coordinates", "sequence_note", "baseline_prediction",
            "assembly", "coordinate_convention", "cre_id", "annotation_provider",
        ):
            if key in c and key not in provenance:
                provenance[key] = c[key]

        out: Dict[str, Any] = {
            "sequence": c.get("sequence") or "",
            "source": source,
            "gene": gene,
            "coords": coords,
            "provenance": provenance,
        }
        if c.get("full_length_sequence") is not None:
            out["full_length_sequence"] = c.get("full_length_sequence")
        if c.get("chopped_500bp_windows") is not None:
            out["chopped_500bp_windows"] = c.get("chopped_500bp_windows")
        peak_meta_keys = (
            "peak_id", "peak_type", "distance_to_tss", "tss_position",
            "atac_top1_celltype", "atac_top1_z", "top1_celltype", "top1_z",
        )
        peak_metadata = dict(c.get("peak_metadata") or {})
        for key in peak_meta_keys:
            if key in c:
                peak_metadata[key] = c[key]
        if peak_metadata:
            out["peak_metadata"] = peak_metadata
        return out

    @classmethod
    def _coerce_biologist_report_data(cls, data: Dict[str, Any]) -> Dict[str, Any]:
        """Return data compatible with BiologistReport.from_dict()."""
        out = dict(data)
        out["organism"] = out.get("organism") or out.get("species") or "unknown"
        out["celltype"] = out.get("celltype") or out.get("target_celltype") or out.get("target") or "unknown"
        out["timepoint"] = out.get("timepoint") or out.get("stage") or "unknown"
        out["de_genes"] = list(out.get("de_genes") or [])
        out["atac_available"] = bool(out.get("atac_available", False))
        # Older role reports put the input seed in the discovery list. Keep
        # its stated provenance without counting it as an endogenous locus.
        candidates = []
        supplied_inputs = list(out.get("supplied_inputs") or [])
        for candidate in out.get("candidates", []):
            if not isinstance(candidate, dict):
                continue
            origin = (candidate.get("source") or candidate.get("anchor_type")
                      or candidate.get("candidate_type") or candidate.get("provenance"))
            if isinstance(origin, dict):
                origin = origin.get("source") or origin.get("description")
            if isinstance(origin, str) and re.match(r"user[ _-](?:supplied|provided)(?:\b|_)", origin, re.I):
                supplied_inputs.append(candidate)
            else:
                candidates.append(cls._coerce_candidate_for_schema(candidate))
        out["candidates"] = candidates
        out["supplied_inputs"] = supplied_inputs
        note_parts = [out.get("notes"), out.get("caveats"), out.get("model_notes")]
        if out.get("marker_genes_consulted"):
            note_parts.append({"marker_genes_consulted": out["marker_genes_consulted"]})
        out["notes"] = "\n".join(cls._stringify_notes(p) for p in note_parts if p)
        return out

    @classmethod
    def _coerce_ml_report_data(cls, data: Dict[str, Any]) -> Dict[str, Any]:
        """Return data compatible with MLPredictionReport.from_dict()."""
        def first_present(*values):
            # Zero is a valid score, seed, and executed-round count. Only
            # missing/null values should fall through to another alias.
            return next((value for value in values if value is not None), None)

        out = dict(data)
        out["model_used"] = out.get("model_used") or out.get("model") or "unknown"
        out["objective_function"] = (
            out.get("objective_function")
            or out.get("objective_used")
            or out.get("objective")
            or (out.get("de_novo_ism") or {}).get("objective")
            or "unknown"
        )
        out["candidate_predictions"] = list(out.get("candidate_predictions") or [])

        designs = list(out.get("ism_designs") or [])
        for run in out.get("ism_runs") or []:
            if isinstance(run, dict):
                designs.append({
                    "seed_source": run.get("seed_source", "random_seed"),
                    "final_sequence": run.get("final_sequence") or run.get("best_sequence"),
                    "trajectory_csv": run.get("trajectory_csv") or run.get("output_csv"),
                    **run,
                    "seed_index_or_id": first_present(run.get("seed_index_or_id"), run.get("seed")),
                    "final_score": first_present(run.get("final_score"), run.get("best_score")),
                    "n_rounds": first_present(run.get("n_rounds"), run.get("max_iterations")),
                })
        de_novo = out.get("de_novo_ism")
        if isinstance(de_novo, dict):
            final_summary = de_novo.get("final_summary") or {}
            designs.append({
                "seed_source": de_novo.get("seed_source", "random_seed"),
                "final_sequence": de_novo.get("final_sequence") or de_novo.get("best_sequence"),
                "trajectory_csv": de_novo.get("trajectory_csv") or de_novo.get("output_csv"),
                **de_novo,
                "seed_index_or_id": first_present(de_novo.get("seed_index_or_id"), de_novo.get("seed")),
                "final_score": first_present(
                    de_novo.get("final_score"),
                    de_novo.get("best_score"),
                    de_novo.get("optimizer_internal_best_score_log_gap_eps_0p1"),
                    final_summary.get("log_gap_vs_bg_mean_eps_0p1"),
                    final_summary.get("log_gap_vs_bg_mean_eps_1e6"),
                ),
                "n_rounds": first_present(
                    de_novo.get("n_rounds"), de_novo.get("n_rounds_completed"), de_novo.get("max_iterations"),
                ),
            })
        out["ism_designs"] = designs

        note_parts = [
            out.get("notes"), out.get("summary"), out.get("caveats"),
            out.get("bounded_run_notes"), out.get("disclosure_text"),
            out.get("methodology_notes"), out.get("tool_layer_limitations"),
        ]
        out["notes"] = "\n".join(cls._stringify_notes(p) for p in note_parts if p)
        return out

    @classmethod
    def _coerce_interpretation_report_data(cls, data: Dict[str, Any]) -> Dict[str, Any]:
        """Return data compatible with InterpretationReport.from_dict()."""
        out = dict(data)
        per_sequence = out.get("per_sequence")
        if isinstance(per_sequence, dict):
            out["per_sequence"] = [
                ({"sequence_id": key, **value} if isinstance(value, dict) else {"sequence_id": key, "value": value})
                for key, value in per_sequence.items()
            ]
        elif per_sequence is None:
            out["per_sequence"] = []
        else:
            normalized = []
            for idx, item in enumerate(per_sequence):
                if isinstance(item, dict):
                    normalized.append(item)
                else:
                    normalized.append({"sequence_id": str(idx), "value": item})
            out["per_sequence"] = normalized

        naturalness = out.get("naturalness_per_sequence") or {}
        out["naturalness_per_sequence"] = naturalness if isinstance(naturalness, dict) else {}
        out["has_blocking_issues"] = bool(out.get("has_blocking_issues", False))
        out["blocking_issues"] = list(out.get("blocking_issues") or [])
        note_parts = [
            out.get("notes"), out.get("summary_notes"), out.get("coverage_caveat"),
            out.get("disclosure_text"), out.get("tool_layer_limitations"),
        ]
        out["notes"] = "\n".join(cls._stringify_notes(p) for p in note_parts if p)
        return out

    def _read_role_reports(
        self,
    ) -> tuple[
        Optional[BiologistReport],
        Optional[MLPredictionReport],
        Optional[InterpretationReport],
    ]:
        """Read the three sub-agent reports from session_dir.

        Returns ``(biologist, ml, interpretation)``, each Optional so
        the master report can still assemble when a sub-agent didn't
        run or failed to write its report. Schema-validation errors
        are caught and surface as None (graceful degradation); the
        ``audit_json`` flags missing reports.
        """
        session_dir = self._session_dir()
        if session_dir is None:
            return (None, None, None)

        biologist: Optional[BiologistReport] = None
        ml: Optional[MLPredictionReport] = None
        interp: Optional[InterpretationReport] = None

        bio_path = session_dir / "biologist_report.json"
        if bio_path.exists():
            data = self._safe_load_json(bio_path)
            if data is not None:
                try:
                    biologist = BiologistReport.from_dict(
                        self._coerce_biologist_report_data(data)
                    )
                except (KeyError, TypeError, ValueError) as e:
                    import sys
                    print(
                        f"[master-report] biologist_report.json failed "
                        f"schema validation after alias coercion: {e}",
                        file=sys.stderr,
                    )

        ml_path = session_dir / "ml_prediction_report.json"
        if ml_path.exists():
            data = self._safe_load_json(ml_path)
            if data is not None:
                try:
                    ml = MLPredictionReport.from_dict(
                        self._coerce_ml_report_data(data)
                    )
                except (KeyError, TypeError, ValueError) as e:
                    import sys
                    print(
                        f"[master-report] ml_prediction_report.json "
                        f"failed schema validation after alias coercion: {e}",
                        file=sys.stderr,
                    )

        interp_path = session_dir / "interpretation_report.json"
        if interp_path.exists():
            data = self._safe_load_json(interp_path)
            if data is not None:
                try:
                    interp = InterpretationReport.from_dict(
                        self._coerce_interpretation_report_data(data)
                    )
                except (KeyError, TypeError, ValueError) as e:
                    import sys
                    print(
                        f"[master-report] interpretation_report.json "
                        f"failed schema validation after alias coercion: {e}",
                        file=sys.stderr,
                    )

        return (biologist, ml, interp)

    def _track_revise_round(
        self,
        round_num: int,
        prior_interp: Optional[InterpretationReport],
        new_ml: Optional[MLPredictionReport],
    ) -> Dict[str, Any]:
        """Build a single ``revise_history`` entry from snapshot data.

        Per D-4, each revise round records the issues that triggered
        the revision (read from the previous interpretation report
        snapshot) plus a delta summary of what the ML scientist
        changed.

        Args:
            round_num: 1-based round index (1 or 2 per D-4 cap).
            prior_interp: The interpretation snapshot from BEFORE the
                revise — provides ``trigger_issues``. May be None if
                the snapshot is missing or malformed (graceful: the
                entry is still emitted with an empty trigger list).
            new_ml: The fresh ML prediction report after the revise.
                Used to extract a short ``delta_summary`` (count of
                designs, objective). May be None.

        Returns:
            Dict suitable for appending to ``MasterReport.revise_history``.
        """
        trigger_issues: List[Dict[str, Any]] = []
        if prior_interp is not None:
            trigger_issues = list(prior_interp.blocking_issues)

        delta_parts: List[str] = []
        if new_ml is not None:
            delta_parts.append(
                f"{len(new_ml.ism_designs)} optimization run(s)"
            )
            if new_ml.objective_function:
                delta_parts.append(f"objective={new_ml.objective_function}")
            if new_ml.candidate_predictions:
                delta_parts.append(
                    f"{len(new_ml.candidate_predictions)} candidate "
                    "prediction(s)"
                )
        delta_summary = "; ".join(delta_parts) if delta_parts else (
            "ML scientist did not produce a fresh report this round"
        )

        return {
            "round": round_num,
            "trigger_issues": trigger_issues,
            "delta_summary": delta_summary,
        }

    def _reconstruct_revise_history(
        self,
        session_dir: Path,
    ) -> List[Dict[str, Any]]:
        """Reconstruct ``revise_history`` from on-disk snapshot files.

        Sub-agents snapshot the previous report to ``round_<N>.json``
        before overwriting on a revise (per the snapshot rule added
        to AI_ML_SCIENTIST and COMP_BIOLOGIST prompts). This method
        scans for those snapshots and rebuilds the history.

        Two sources of truth combine to form each round entry:
        - ``interpretation_report.round_<N>.json`` — issues that
          triggered the revise (the Nth round was triggered by the
          Nth snapshot).
        - ``ml_prediction_report.round_<N>.json`` — what the ML
          scientist had AT round N (we don't actually need this for
          the entry, since ``delta_summary`` uses the current report).

        Returns up to 2 entries per the D-4 cap.
        """
        history: List[Dict[str, Any]] = []
        # Read the current ML report once for the delta_summary of the
        # final round entry.
        current_ml_path = session_dir / "ml_prediction_report.json"
        current_ml: Optional[MLPredictionReport] = None
        if current_ml_path.exists():
            data = self._safe_load_json(current_ml_path)
            if data is not None:
                try:
                    current_ml = MLPredictionReport.from_dict(data)
                except (KeyError, TypeError, ValueError):
                    current_ml = None

        for round_num in (1, 2):
            interp_snap_path = (
                session_dir
                / f"interpretation_report.round_{round_num}.json"
            )
            if not interp_snap_path.exists():
                break  # No more rounds — D-4 caps at 2.
            data = self._safe_load_json(interp_snap_path)
            prior_interp: Optional[InterpretationReport] = None
            if data is not None:
                try:
                    prior_interp = InterpretationReport.from_dict(data)
                except (KeyError, TypeError, ValueError):
                    prior_interp = None
            history.append(
                self._track_revise_round(round_num, prior_interp, current_ml)
            )
        return history

    def _compose_summary_markdown(
        self,
        user_goal: str,
        biologist: Optional[BiologistReport],
        ml: Optional[MLPredictionReport],
        interp: Optional[InterpretationReport],
        revise_history: List[Dict[str, Any]],
    ) -> str:
        """Compose a fallback markdown summary when the orchestrator
        didn't emit one (e.g. legacy run, mock tests).

        For real role-based runs the orchestrator's final assistant
        text *is* the summary — captured by ``_process_message`` into
        ``self._final_text`` and used directly. This helper is the
        deterministic fallback when no orchestrator text is available.
        """
        lines: List[str] = ["# AgenticCRE design — master report", ""]
        lines.append(f"**User goal:** {user_goal or '(unspecified)'}")
        lines.append("")

        if biologist is not None:
            lines.append(
                f"**Biologist:** proposed {len(biologist.candidates)} "
                f"endogenous candidate(s) for "
                f"{biologist.celltype} @ {biologist.timepoint} "
                f"({biologist.organism}). "
                f"ATAC available: {biologist.atac_available}."
            )
        else:
            lines.append("**Biologist:** report missing.")
        lines.append("")

        if ml is not None:
            lines.append(
                f"**AI/ML scientist:** ran {len(ml.ism_designs)} "
                f"optimization run(s) with objective `{ml.objective_function}` "
                f"using model `{ml.model_used}`. "
                f"{len(ml.candidate_predictions)} candidate "
                "prediction(s)."
            )
        else:
            lines.append("**AI/ML scientist:** report missing.")
        lines.append("")

        if interp is not None:
            n_blocking = len(interp.blocking_issues)
            status = (
                "BLOCKING ISSUES" if interp.has_blocking_issues
                else "no blocking issues"
            )
            lines.append(
                f"**Comp-biologist:** interpreted "
                f"{len(interp.per_sequence)} sequence(s); "
                f"{status} ({n_blocking} issue(s) noted in total)."
            )
            if interp.notes:
                lines.append("")
                lines.append(f"> {interp.notes}")
        else:
            lines.append("**Comp-biologist:** report missing.")
        lines.append("")

        lines.append(f"**Revise rounds:** {len(revise_history)} (D-4 cap: 2).")
        if revise_history:
            for entry in revise_history:
                lines.append(
                    f"- Round {entry['round']}: "
                    f"{len(entry.get('trigger_issues', []))} "
                    f"trigger issue(s); {entry.get('delta_summary', '')}"
                )
        return "\n".join(lines)

    def _default_clarifications(self) -> Dict[str, str]:
        """Documented defaults when ``clarify_at_start=False``.

        Mirrors the fallback table in CLARIFICATION_AT_START so the
        master report's ``clarifications`` field is populated even
        when the orchestrator didn't go through the 4-question gate.
        """
        return {
            "organism": self.organism,
            "experiment": "transgenic_reporter",
            "specificity_tolerance": "balanced",
            "objective": self.cassette_ledidi_objective or "log_gap",
        }

    @staticmethod
    def _build_candidate_union(ml, interp=None, sequence_sources=()) -> List[Dict[str, Any]]:
        """Flatten uniformly re-scored sequences into one population for
        pareto_rank. PREFERS the comp-biologist interpretation_report
        per_sequence (the uniform re-score is the authoritative, cross-
        comparable scoring); falls back to the ML report streams. Tolerant of
        the live-agent key variants (best_target_mean, sequence_id, etc.)."""
        def _pick(d, *keys):
            for k in keys:
                v = d.get(k)
                if v is not None:
                    return v
            return None

        def _number(value):
            try:
                return float(value)
            except (TypeError, ValueError, OverflowError):
                return float("nan")

        from agenticcre.report_integrity import recover_sequences
        sources = list(getattr(interp, "per_sequence", None) or []) + list(sequence_sources)
        for stream in ("candidate_predictions", "endogenous_predictions", "ism_designs"):
            sources.extend(getattr(ml, stream, None) or [])
        union: List[Dict[str, Any]] = []
        per_seq = getattr(interp, "per_sequence", None) if interp is not None else None
        if per_seq:
            for r in per_seq:
                if not isinstance(r, dict):
                    continue
                t = _pick(r, "target_mean", "best_target_mean")
                b = _pick(r, "background_mean", "best_background_mean")
                if t is None or b is None:
                    continue
                union.append({
                    "seq_id": _pick(r, "sequence_id", "seq_id", "id", "candidate_id") or f"seq_{len(union)}",
                    "sequence": _pick(r, "sequence", "final_sequence") or "",
                    "target_mean": _number(t),
                    "background_mean": _number(b),
                    "metric_input_valid": all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (t, b)),
                    "source": _pick(r, "source") or "unknown",
                    "objective": _pick(r, "objective", "objective_mode"),
                })
            if union:
                return recover_sequences(union, sources)

        if ml is None:
            return union
        for src, rows in (("endogenous", getattr(ml, "candidate_predictions", []) or []),
                          ("ism", getattr(ml, "ism_designs", []) or [])):
            for r in rows:
                if not isinstance(r, dict):
                    continue
                t = _pick(r, "target_mean", "best_target_mean")
                b = _pick(r, "background_mean", "best_background_mean")
                if t is None or b is None:
                    continue
                union.append({
                    "seq_id": _pick(r, "sequence_id", "seq_id", "id", "candidate_id") or f"{src}_{len(union)}",
                    "sequence": _pick(r, "sequence", "final_sequence") or "",
                    "target_mean": _number(t),
                    "background_mean": _number(b),
                    "metric_input_valid": all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (t, b)),
                    "source": _pick(r, "source") or src,
                    "objective": _pick(r, "objective", "objective_mode"),
                })
        return recover_sequences(union, sources)

    @staticmethod
    def _write_final_sequences(session_dir, ranked_candidates, final_picks):
        """Persist final designed sequences (endogenous + ISM) as FASTA + a
        ranked CSV next to the master report, so designs survive on disk
        independent of the JSON report (Output-persistence requirement)."""
        import csv as _csv
        pick_role = {p["seq_id"]: p.get("role", "") for p in (final_picks or [])}
        cols = ["seq_id", "sequence", "sequence_error", "source", "objective", "target_mean", "background_mean",
                "simple_gap", "log_gap", "on_pareto_simple", "on_pareto_log",
                "below_floor", "mhb_score", "pick_role"]
        with (session_dir / "ranked_candidates.csv").open("w", newline="") as f:
            w = _csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for r in ranked_candidates:
                row = dict(r)
                row["pick_role"] = pick_role.get(r["seq_id"], "")
                w.writerow(row)
        import re
        problems = []
        seen = set()
        for row in ranked_candidates:
            sid = row.get("seq_id")
            if not isinstance(sid, str) or not sid or any(c.isspace() for c in sid) or ">" in sid or sid in seen:
                problems.append(f"{sid!r}: missing, unsafe, or duplicate sequence ID")
            seen.add(str(sid))
            seq = row.get("sequence")
            if row.get("sequence_error") or not isinstance(seq, str) or not re.fullmatch("[ACGTacgt]+", seq):
                problems.append(f"{sid!r}: {row.get('sequence_error') or 'missing or malformed DNA'}")
        if not ranked_candidates:
            problems.append("no ranked candidates")
        if problems:
            (session_dir / "final_sequences.fasta").unlink(missing_ok=True)
            reason = "; ".join(problems)
            (session_dir / "final_sequences.MISSING").write_text(reason + "\n")
            raise ValueError(reason)
        (session_dir / "final_sequences.MISSING").unlink(missing_ok=True)
        with (session_dir / "final_sequences.fasta").open("w") as f:
            for r in ranked_candidates:
                seq = r.get("sequence") or ""
                if not seq:
                    continue
                f.write(
                    f">{r['seq_id']} source={r.get('source')} "
                    f"objective={r.get('objective')} "
                    f"T={float(r.get('target_mean', 0)):.4f} "
                    f"B={float(r.get('background_mean', 0)):.4f} "
                    f"log_gap={float(r.get('log_gap', 0)):.4f} "
                    f"on_pareto_log={r.get('on_pareto_log')} "
                    f"pick={pick_role.get(r['seq_id'], '')}\n"
                )
                f.write(seq + "\n")

    def _assemble_master_report(
        self,
        user_goal: str,
        clarifications: Optional[Dict[str, str]] = None,
    ) -> Optional[MasterReport]:
        """Read sub-reports, populate MasterReport, persist to disk.

        Per D-4 + D-5, this is the orchestrator's terminal step
        executed by the parent process. Walks ``session_dir`` for
        per-role reports (and revise-round snapshots) and composes
        the structured ``MasterReport``. Persists to
        ``session_dir/master_report.json`` and
        ``session_dir/master_report.md``.

        Returns the assembled MasterReport, or None when no role
        reports were produced (legacy non-role-based run — mock
        tests, analysis-only sessions). Callers should treat None
        as "no master report this run."

        Args:
            user_goal: The original user prompt.
            clarifications: Captured clarification answers.
                Defaults to ``_default_clarifications()`` when None
                (one-shot ``query()`` mode where AskUserQuestion
                returns empty).
        """
        session_dir = self._session_dir()
        if session_dir is None:
            # No persistent log_dir → no role reports → nothing to
            # assemble. This is the legacy non-role-based path.
            return None

        biologist, ml, interp = self._read_role_reports()
        if biologist is None and ml is None and interp is None:
            # Session ran but no role agents wrote anything. Treat
            # as a legacy run (analysis-only, mock test) and skip
            # master report assembly entirely.
            return None

        revise_history = self._reconstruct_revise_history(session_dir)

        # Caller-supplied clarifications win; fall back to documented
        # defaults so the master report always has a populated
        # clarifications dict (audit transparency).
        clar = (
            dict(clarifications)
            if clarifications is not None
            else self._default_clarifications()
        )

        # Prefer the orchestrator's final text as the user-facing
        # summary. Fall back to a deterministic recap when it didn't
        # emit one (mock tests, errored sessions).
        summary_md = self._final_text.strip() if self._final_text else ""
        if not summary_md:
            summary_md = self._compose_summary_markdown(
                user_goal, biologist, ml, interp, revise_history
            )

        # Step 4 (MHB demo): cross-sequence Pareto + ranked picks.
        pareto_front: List[Dict[str, Any]] = []
        ranked_candidates: List[Dict[str, Any]] = []
        final_picks: List[Dict[str, Any]] = []
        raw_ml = self._safe_load_json(session_dir / "ml_prediction_report.json") or {}
        raw_biologist = self._safe_load_json(session_dir / "biologist_report.json") or {}
        sequence_sources = []
        for document, keys in ((raw_ml, ("candidate_predictions", "endogenous_predictions", "ism_designs")),
                               (raw_biologist, ("candidates",))):
            if not isinstance(document, dict):
                continue
            for key in keys:
                rows = document.get(key, [])
                if isinstance(rows, list):
                    sequence_sources.extend(row for row in rows if isinstance(row, dict))
        if self.reporter_cassette is None:
            union = self._build_candidate_union(ml, interp, sequence_sources)
            reconcile_candidate_sources(union, self._result.tool_calls, user_goal)
            # #864: name the objective the tools ran, not the one the agent
            # wrote. reconcile_candidate_sources corrects the source label only.
            # Without this a report can name log_gap for a design the optimizer
            # produced under simple, which is what #863 and #768 together do.
            executed, refused = self._objective_modes_from_tool_calls()
            if refused:
                self._result.metadata["refused_objective_modes"] = refused
            if executed:
                objectives = ", ".join(executed)
                self._result.metadata["executed_objective_modes"] = executed
                if ml is not None:
                    reported = getattr(ml, "objective_function", None)
                    if reported and reported != objectives:
                        # Keep the disagreement visible instead of silently
                        # overwriting it.
                        self._result.metadata["reported_objective_function"] = reported
                    ml.objective_function = objectives
                summary_md = (f"Executed objective modes: {objectives}.\n\n"
                              + summary_md)
        else:
            # The imported seed and protected context are authoritative. A role
            # report can describe the result with other labels or include the
            # baseline as a candidate. Only verified optimizer records are designs.
            union = [
                {
                    "seq_id": f"cassette_{self.cassette_optimizer}_{index}",
                    "sequence": entry["best_sequence"],
                    "source": self.cassette_optimizer,
                    "objective": entry.get("objective_mode"),
                    **({"ratio_epsilon": entry["ratio_epsilon"]} if "ratio_epsilon" in entry else {}),
                    "checkpoint_provenance": entry.get("checkpoint_provenance"),
                    "target_mean": entry.get("target_mean"),
                    "background_mean": entry.get("background_mean"),
                }
                for index, entry in enumerate(self._verified_cassette_designs(), start=1)
            ]
            modes = sorted({row["objective"] for row in union if row["objective"]})
            if modes:
                objectives = ", ".join(modes)
                if ml is not None:
                    # Preserve the agent-authored file. The consolidated report
                    # names the objective(s) the verified tool results actually used.
                    ml.objective_function = objectives
                summary_md = (f"Verified cassette optimizer: {self.cassette_optimizer}. "
                              f"Executed objective modes: {objectives}.\n\n" + summary_md)
        ranking_audit: Dict[str, Any] = {"status": "not_applicable"}
        if union:
            try:
                from agenticcre.sdk.tools.pareto_tools import rank_pareto
                from agenticcre.report_integrity import validated_metrics
                invalid = []
                for row in union:
                    try:
                        validated_metrics(row)
                    except (KeyError, TypeError, ValueError, OverflowError) as exc:
                        invalid.append({"seq_id": row.get("seq_id"), "error": str(exc)})
                if invalid:
                    ranking_audit = {"status": "failed", "invalid_candidates": invalid}
                    raise ValueError(f"Invalid ranking metrics for {len(invalid)} candidate(s); entire population rejected")
                res = rank_pareto(union)
                ranking_audit = {"status": "passed", "candidates": len(union)}
                ranked_candidates = res["ranked"]
                pareto_front = [r for r in res["ranked"]
                                if r.get("on_pareto_log") or r.get("on_pareto_simple")]
                final_picks = [{"seq_id": sid, "role": role}
                               for role, sid in res["picks"].items() if sid]
            except Exception as e:  # never let ranking break report assembly
                import sys
                ranking_audit.update(status="failed", error=str(e))
                print(f"[master-report] pareto_rank failed: {e}", file=sys.stderr)

        audit_json: Dict[str, Any] = {
            "ranking": ranking_audit,
            "biologist": biologist.to_dict() if biologist else None,
            "ml": ml.to_dict() if ml else None,
            "interpretation": interp.to_dict() if interp else None,
            "revise_history": list(revise_history),
            # Provenance of DesignResult.designed_sequence, so a reader
            # of the persisted master_report.json can tell a
            # tool-derived design from a string scraped out of the
            # agent's own text.
            "sequence_provenance": self._result.sequence_provenance,
            "designed_sequence_present": bool(self._result.designed_sequence),
            "missing_reports": [
                name for name, present in [
                    ("biologist", biologist is not None),
                    ("ml", ml is not None),
                    ("interpretation", interp is not None),
                ] if not present
            ],
        }

        for key in ("final_sequence_evidence", "endogenous_candidate"):
            if key in self._result.metadata:
                audit_json[key] = self._result.metadata[key]
        from agenticcre.report_integrity import validate_claims, claim_banner
        declared = raw_ml.get("optimized_sequence") if isinstance(raw_ml, dict) else None
        selected = self._result.designed_sequence
        tool_confirmed = (self._result.sequence_is_tool_derived and selected
                          and isinstance(declared, str) and declared.upper() == selected.upper())
        claims = validate_claims(summary_md, ranked_candidates,
                                 optimized_sequence=selected if tool_confirmed else None)
        summary_md = claim_banner(claims) + summary_md
        audit_json["report_claims"] = claims
        ranking_requested = bool(union or getattr(interp, "per_sequence", None)
                                 or getattr(ml, "candidate_predictions", None)
                                 or (isinstance(raw_ml, dict) and any(raw_ml.get(key) for key in
                                     ("candidate_predictions", "endogenous_predictions"))))
        try:
            if not ranked_candidates and not ranking_requested and not self._run_attempted_design():
                audit_json["sequence_export"] = {"status": "not_applicable", "reason": "no candidate ranking or recorded design attempt"}
            else:
                self._write_final_sequences(session_dir, ranked_candidates, final_picks)
                audit_json["sequence_export"] = {"status": "passed", "records": len(ranked_candidates)}
        except (ValueError, OSError) as exc:
            import sys
            message = f"Final sequence export failed: {exc}"
            print(f"[master-report] ERROR: {message}", file=sys.stderr)
            audit_json["sequence_export"] = {"status": "failed", "error": str(exc)}
            summary_md = "> **SEQUENCE EXPORT FAILED:** " + str(exc) + "\n\n" + summary_md

        master = MasterReport(
            user_goal=user_goal,
            clarifications=clar,
            biologist=biologist,
            ml=ml,
            interpretation=interp,
            revise_history=revise_history,
            summary_markdown=summary_md,
            pareto_front=pareto_front,
            ranked_candidates=ranked_candidates,
            final_picks=final_picks,
            audit_json=audit_json,
        )

        # Persist alongside per-role reports.
        try:
            (session_dir / "master_report.json").write_text(
                master.to_json()
            )
            (session_dir / "master_report.md").write_text(summary_md)
            (session_dir / "master_report_claims.json").write_text(json.dumps(claims, indent=2))
        except OSError as e:
            import sys
            print(
                f"[master-report] failed to persist master report: {e}",
                file=sys.stderr,
            )

        self._master_report = master
        return master

    def get_master_report(self) -> Optional[MasterReport]:
        """Return the assembled MasterReport for this session.

        Returns None when the session didn't run through the
        role-based pipeline (legacy path). For role-based runs,
        ``get_design_result()`` populates this via
        ``_assemble_master_report()``; calling this method before
        ``get_design_result()`` may also return None.
        """
        return self._master_report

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
            self._repair_observation_log()
        return self._hooks.get_trace()

    def _repair_observation_log(self) -> None:
        """Rebuild observation_log.jsonl when it is INCOMPLETE, not only empty.

        #866. The earlier guard fired only on a missing or empty file, so a log
        that lost some records kept the gap for good: a partial log is
        non-empty, and it looks exactly like a complete one. Measured on a
        gateway run of 2026-12-21, the live path wrote 69 records for 128
        completed calls, and the fallback never ran.

        The expected count is the length of ``DesignResult.tool_calls``, which
        is the same list the rebuild writes from, so the comparison asks the
        one question that matters: would a rebuild produce more than the file
        holds? Both counts go into metadata, so a reader can tell a complete
        log from a repaired one.
        """
        log_file = self._hooks.observation_log_file
        expected = len(self._result.tool_calls)
        try:
            if log_file.exists():
                with open(log_file) as handle:
                    present = sum(1 for line in handle if line.strip())
            else:
                present = 0
        except OSError:
            # Unreadable is not the same as absent. Rebuilding would be a
            # guess, so record what happened and leave the file alone.
            self._result.metadata["observation_log"] = {
                "status": "unreadable", "expected": expected,
            }
            return

        record = {"present": present, "expected": expected, "rebuilt": False}
        if present < expected:
            self._hooks.rebuild_observation_log_from_tool_calls(
                self._result.tool_calls
            )
            record["rebuilt"] = True
        record["status"] = "repaired" if record["rebuilt"] else "complete"
        self._result.metadata["observation_log"] = record

    def _finalize_task_outcome(self, user_goal: str) -> None:
        """A requested design without verified DNA cannot finish as analysis."""
        result = self._result
        requested = self._requested_design(user_goal)
        result.metadata["task_intent"] = "design" if requested else "analysis"
        previous_error = result.metadata.get("incomplete_design_error")
        if result.metadata.get("user_declined_plan"):
            result.status = "declined"
            result.success = False
            result.error_message = "User declined the design plan"
            return
        if result.metadata.get("user_cancelled") or result.status == "cancelled":
            result.status = "cancelled"
            result.success = False
            result.error_message = "Agent stopped by user"
            return
        if not requested:
            return
        if result.designed_sequence and result.sequence_is_tool_derived:
            if result.status == "incomplete" or (previous_error and result.error_message == previous_error):
                result.status = "designed"
                result.success = True
                result.error_message = None
                result.metadata.pop("incomplete_design_error", None)
            return
        if result.metadata.get("design_selection_required") and result.metadata.get("design_candidates"):
            return  # Valid candidate set; the caller still needs to choose a winner.
        if result.status in {"failed", "error", STATUS_UNVERIFIED_SEQUENCE}:
            result.success = False
            return
        errors = result.metadata.get("tool_errors") or []
        if errors:
            last = errors[-1]
            result.status = "failed"
            message = f"Requested design failed after {last['tool_name']}: {last['error']}"
        else:
            result.status = "incomplete"
            message = "Requested design ended without a tool-derived sequence"
        result.success = False
        result.error_message = message
        result.metadata["incomplete_design_error"] = message

    def _record_final_outcome(self, master: Optional[MasterReport]) -> None:
        """Keep trace and persisted report status aligned with the result."""
        result = self._result
        def outcome():
            return {"status": result.status, "success": result.success,
                    "error_message": result.error_message,
                    "task_intent": result.metadata.get("task_intent")}

        if master is not None:
            master.audit_json["task_outcome"] = outcome()
            master.summary_markdown = (
                f"> **Task outcome: {result.status.upper()}**"
                + (f" — {result.error_message}" if result.error_message else "")
                + "\n\n" + master.summary_markdown
            )
            # The report is assembled before all terminal guards have run.
            session_dir = self._session_dir()
            if session_dir is not None:
                try:
                    (session_dir / "master_report.json").write_text(master.to_json())
                    (session_dir / "master_report.md").write_text(master.summary_markdown)
                except OSError as exc:
                    message = f"Final outcome report could not be persisted: {exc}"
                    result.metadata["report_outcome_write_error"] = str(exc)
                    if result.success:
                        result.status = "failed"
                        result.success = False
                        result.error_message = message
                    master.audit_json["task_outcome"] = outcome()
        if result.reasoning is not None:
            result.reasoning.metadata["task_outcome"] = outcome()

    #: Every tool that can produce a design. #864 reads the objective each one
    #: executed from its own result, so the report cannot name a different one.
    _OPTIMIZER_TOOLS = frozenset({
        "ledidi_optimize", "ledidi_edit", "decima_optimize",
        "decima_optimize_seeds_wait", "optimize_sequence", "grelu_optimize",
        "mammalian_optimize", "similarity_optimize", "multi_init_optimize",
    })

    def _objective_modes_from_tool_calls(self):
        """Return the objective modes the tools ran, and the ones they refused.

        Both are sorted and deduplicated. A refused mode is read from the call's
        arguments, because a refusal carries no result to read it from.
        """
        executed: set = set()
        refused: set = set()
        for call in self._result.tool_calls:
            tool = _strip_mcp_prefix(call.get("tool_name", ""))
            if tool not in self._OPTIMIZER_TOOLS:
                continue
            if tool_call_outcome(call) != "success":
                tool_input = call.get("tool_input")
                requested = (tool_input or {}).get("objective_mode") \
                    if isinstance(tool_input, dict) else None
                if isinstance(requested, str) and requested:
                    refused.add(requested)
                continue
            output = parse_tool_output(call.get("tool_output"))
            if not isinstance(output, dict):
                continue
            entries = (output.get("seeds", [])
                       if tool == "decima_optimize_seeds_wait" else [output])
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                mode = entry.get("objective_mode")
                if isinstance(mode, str) and mode:
                    executed.add(mode)
        return sorted(executed), sorted(refused)

    def _verified_cassette_designs(self):
        """Yield completed runs of the selected optimizer with exact fixed sequence."""
        cassette = self.reporter_cassette
        objective = self.cassette_ledidi_objective
        required_epsilon = None
        if objective == "log_gap":
            from agenticcre.sdk.tools.decima_tools import LOG_GAP_EPSILON

            required_epsilon = LOG_GAP_EPSILON
        optimizer_tools = ({"ledidi_optimize"} if self.cassette_optimizer == "ledidi" else
                           {"optimize_sequence", "decima_optimize", "decima_optimize_seeds_wait"})
        for call in self._result.tool_calls:
            tool = _strip_mcp_prefix(call.get("tool_name", ""))
            if tool not in optimizer_tools or tool_call_outcome(call) != "success":
                continue
            output = parse_tool_output(call.get("tool_output"))
            if not isinstance(output, dict):
                continue
            entries = output.get("seeds", []) if tool == "decima_optimize_seeds_wait" else [output]
            for entry in entries:
                if (not isinstance(entry, dict) or tool_call_error({"tool_output": entry})
                        or entry.get("status", "completed") != "completed"):
                    continue
                if objective is not None and entry.get("objective_mode") != objective:
                    continue
                if required_epsilon is not None and entry.get("ratio_epsilon") != required_epsilon:
                    continue
                seq = entry.get("best_sequence")
                if not isinstance(seq, str) or entry.get("reporter_cassette") != cassette.metadata:
                    continue
                if (len(seq) == len(cassette.element) and not set(seq) - set("ACGT")
                        and entry.get("optimized_cassette_sequence") == cassette.with_element(seq)):
                    yield entry

    def _verify_cassette_outcome(self) -> None:
        """Export only a result from the selected optimizer with verified fixed bases."""
        cassette = self.reporter_cassette
        result = self._result
        result.metadata.pop("optimized_cassette_sequence", None)
        result.metadata.pop("cassette_objective_modes", None)
        if not result.success:
            return
        requested = {result.designed_sequence} if result.sequence_is_tool_derived else set()
        if not requested and result.metadata.get("design_selection_required"):
            requested = {seed["best_sequence"] for seed in result.metadata.get("design_candidates", [])}
        entries = list(self._verified_cassette_designs())
        verified = {entry["best_sequence"] for entry in entries}
        if requested and requested.issubset(verified):
            result.metadata["cassette_objective_modes"] = sorted({
                entry["objective_mode"] for entry in entries
                if entry["best_sequence"] in requested and entry.get("objective_mode")
            })
            if result.designed_sequence in verified:
                result.metadata["optimized_cassette_sequence"] = cassette.with_element(result.designed_sequence)
        else:
            result.status = "failed"
            result.success = False
            result.error_message = f"No {self.cassette_optimizer} result verified the imported cassette and editable interval."

    def get_design_result(
        self,
        user_goal: str = "",
        clarifications: Optional[Dict[str, str]] = None,
    ) -> DesignResult:
        """
        Assemble and return the final DesignResult.

        Combines information from:
        - Tool call results (sequences, scores)
        - Agent text output (if no tool-extracted sequence)
        - Reasoning trace from hooks
        - PR-F: master report assembled from on-disk per-role reports
          (no-op when no role reports were produced — legacy path).

        When the final answer quotes a candidate, exact matches to genomic
        extraction and scoring records establish its provenance. A design
        request ending with a quoted candidate stays unverified. An
        analysis-only run exposes its native candidate in metadata.

        Args:
            user_goal: The original user goal. Used to populate
                ``MasterReport.user_goal``. May be empty for legacy
                callers — master report assembly still works (the
                user_goal field will simply be empty). It does not
                decide whether the run attempted a design.
            clarifications: Captured 4-question clarification answers
                (D-6). When None and the role-based pipeline produced
                reports, falls back to ``_default_clarifications()``.
        """
        if user_goal:
            self._last_user_goal = user_goal
        # Assembly can run again after further tool calls. Rebuild the quoted
        # candidate and its scores from the current trace, including retries.
        if self._result.metadata.pop("endogenous_candidate", None) is not None:
            self._result.metadata.pop("scores_not_for_designed_sequence", None)
        self._result.metadata.pop("unattributed_final_text_sequence", None)
        if self._sequence_explanation is not None:
            previous = self._sequence_explanation
            if self._result.error_message and self._result.error_message.endswith(previous):
                self._result.error_message = self._result.error_message[:-len(previous)].rstrip() or None
            if self._result.status == STATUS_UNVERIFIED_SEQUENCE:
                self._result.status = "pending"
            self._set_designed_sequence(None, SequenceProvenance.UNKNOWN)
            self._result.scores.clear()
            self._result.metadata.pop("final_sequence_evidence", None)
            self._result.metadata.pop("scores_not_for_designed_sequence", None)
            self._sequence_explanation = None
        # Try extracting from tool outputs
        self._extract_results_from_tool_calls()

        # Resolve a sequence quoted in the answer against the recorded tools.
        self._extract_sequence_from_text(self._run_attempted_design())

        # Attach reasoning trace
        self._result.reasoning = self.get_reasoning_trace()

        # DEFECT-1: hand the orchestrator's final SDK text to the hooks so
        # ``end_session`` persists it as ``final_text.md``. Done here (the
        # single result-assembly path called before every ``end_session``)
        # rather than in each ``end_session`` caller.
        if isinstance(self._hooks, FileLoggingHooks):
            self._hooks.set_final_text(self._final_text)

        # #784: the cost record belongs on this same single assembly path.
        # ``end_session`` writes cost_breakdown.json only when
        # ``result.metadata["cost_breakdown"]`` is set (hooks.py), and that
        # key used to be written by ``run_once`` alone. The ``design`` and
        # ``stream`` CLIs and ``__aexit__`` reach ``end_session`` without
        # going through ``run_once``, so every interactive run recorded no
        # cost at all. Computing it here is idempotent: it reads
        # ``total_cost_usd`` and the per-role accumulator, and assembly may
        # run more than once.
        self._result.metadata["cost_breakdown"] = self._compute_cost_breakdown()
        self._result.metadata["run_config"] = self._build_run_config()

        # PR-F (D-4, D-5): assemble master report from on-disk per-role
        # reports. Returns None when the session didn't produce any
        # role reports (legacy path) — DesignResult.master_report
        # stays None in that case.
        master = self._assemble_master_report(user_goal, clarifications)
        if master is not None:
            self._result.master_report = master

        # Set status if still pending
        if self._result.status == "pending":
            if self._result.designed_sequence:
                # Only a tool-derived sequence is a design. A sequence
                # with no provenance behind it was assigned by someone
                # who bypassed _set_designed_sequence, and this is the
                # line that would turn it into a reported design.
                if self._result.sequence_is_tool_derived:
                    self._result.status = "designed"
                    self._result.success = True
                else:
                    self._result.status = STATUS_UNVERIFIED_SEQUENCE
                    self._result.success = False
                    if not self._result.error_message:
                        self._result.error_message = UNKNOWN_PROVENANCE_MESSAGE
            elif self._result.tool_calls:
                self._result.status = "completed"
                self._result.success = True
            else:
                self._result.status = "completed"

        self._apply_tool_failure_status()
        self._apply_report_export_status(master)
        uncollected = detect_uncollected_ism(self._result.tool_calls)
        self._result.metadata["uncollected_ism_runs"] = uncollected
        if uncollected:
            self._result.status = "failed"
            self._result.success = False
            self._result.error_message = f"ISM results were not collected for run(s): {', '.join(uncollected)}"

        if not self.interactive or self._ran_headless:
            completion = headless_completion(self._result.tool_calls)
            self._result.metadata["headless_completion"] = completion
            pending = completion["unresolved_delegations"]
            error = None
            if pending:
                error = "Headless delegation did not complete synchronously: " + ", ".join(pending)
            elif completion["failed_delegations"] and not completion["completed_delegations"]:
                # Every delegation died. One unrelated scientific call used to
                # be enough to clear orchestration_only and report success.
                error = ("Every headless delegation failed: "
                         + ", ".join(completion["failed_delegations"]))
            elif completion["orchestration_only"]:
                error = "Headless run performed no completed work beyond orchestration"
            previous_error = self._headless_guard_error
            if (not error and previous_error and self._result.status == "failed"
                    and self._result.error_message == previous_error):
                self._result.status = "designed" if self._result.sequence_is_tool_derived else "completed"
                self._result.success = True
                self._result.error_message = None
            self._headless_guard_error = error
            if error:
                self._result.success = False
                # Keep a more specific diagnosis (for example, unverified
                # sequence provenance). The completion metadata still records
                # the incomplete delegation or orchestration-only result.
                if self._result.status in {"pending", "completed", "designed"}:
                    self._result.status = "failed"
                    self._result.error_message = error

        # Partial sequences remain inspectable, but they do not turn a
        # failed SDK run (turn limit, budget, execution error) into success.
        terminal = self._result.metadata.get("sdk_result", {})
        if terminal.get("is_error"):
            self._result.status = "failed"
            self._result.success = False
            self._result.error_message = terminal.get("result") or str(
                terminal.get("subtype") or "SDK run failed"
            )

        # A successful report write cannot conceal a failed oracle. The
        # requested-design check then distinguishes incomplete work from it.
        self._apply_unrecovered_oracle_failure()
        # Explicit refusal and cancellation take precedence over a terminal
        # transport verdict; all other design outcomes use that verdict.
        self._finalize_task_outcome(user_goal)
        if self.reporter_cassette is not None:
            self._verify_cassette_outcome()
            if master is not None:
                master.audit_json["reporter_cassette"] = self.reporter_cassette.metadata
        self._record_final_outcome(master)

        return self._result
