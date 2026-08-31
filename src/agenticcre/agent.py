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
from typing import Any, AsyncIterator, Dict, List, Optional, Set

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

from agenticcre.data import paths
from agenticcre.sdk_agents import (
    get_all_agents,
    get_baseline_prompt_for_sdk,
    get_orchestrator_prompt_for_sdk,
)
from agenticcre.hooks import FileLoggingHooks, ReasoningCaptureHooks, _strip_mcp_prefix
from agenticcre.mcp.server_runner import get_stdio_mcp_configs
from agenticcre.ism_guard import detect_uncollected_ism, ISM_WAIT_SENTINEL
from agenticcre.sdk.prompts import (
    TOOL_RISK_CLASSIFICATION,
    apply_celltype_resolution_mode,
)
from agenticcre.sdk.result import (
    BiologistReport,
    DesignResult,
    InterpretationReport,
    MasterReport,
    MLPredictionReport,
    ReasoningTrace,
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


def _pick_field(d: Dict[str, Any], *keys: str) -> Any:
    """First non-None value among ``keys``.

    The live agents write the same quantity under several names
    (``target_mean`` / ``best_target_mean``, ``sequence`` /
    ``final_sequence``, ``sequence_id`` / ``label`` / ``seed_index_or_id``),
    so every reader of a role report goes through this.
    """
    for k in keys:
        v = d.get(k)
        if v is not None:
            return v
    return None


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

    # Explicit override
    override = os.environ.get("AGENTICCRE_CLAUDE_BIN")
    if override and os.path.isfile(override) and os.access(override, os.X_OK):
        return override

    # Check if already on PATH
    found = shutil.which("claude")
    if found:
        return found

    # Check known install locations (set AGENTICCRE_CLAUDE_BIN for custom paths)
    candidates = [
        os.path.expanduser("~/claude-code/bin/claude"),
        os.path.expanduser("~/.local/bin/claude"),
    ]
    for path in candidates:
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path

    return None  # Let SDK try its bundled version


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
        enable_sdk_hooks: Register live Claude SDK hooks. Interactive
            ``ClaudeSDKClient`` mode can use them, but one-shot ``query()``
            mode often emits non-fatal "Stream closed" hook IPC errors. Batch
            runs disable live hooks and rely on the message-stream fallback
            reconstruction, which is already the authoritative path for
            role-agent reasoning review.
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
        small_fast_model: Optional[str] = None,
        role_agent_model: Optional[str] = None,
        enable_sdk_hooks: bool = True,
        headless_auto_answer: bool = True,
        interactive: bool = False,
        effort: Optional[str] = "xhigh",
        thinking: Optional[Dict[str, Any]] = None,
    ):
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
        self.small_fast_model = small_fast_model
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
        """Which `claude` build actually ran. Recorded because the CLI resolves
        per-model effort defaults itself, so the same code can run at a
        different reasoning depth after an upgrade."""
        try:
            path = Path(self.cli_path or _find_claude_cli() or "").resolve()
        except Exception:
            return None
        # Installs are laid out as .../versions/<semver>/<binary>.
        for part in (path.name, *(p.name for p in path.parents)):
            if part and part[0].isdigit() and part.count(".") >= 2:
                return part
        return str(path) or None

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
        # ${SESSION_DIR} in role agent prompts (M6.3 surfaced that
        # leaving it as a literal placeholder caused role agents to
        # write their reports to cwd / the worktree root instead of
        # session_dir, which broke master-report assembly).
        from pathlib import Path
        session_dir: Optional[Path] = None
        if isinstance(self._hooks, FileLoggingHooks) and self._hooks.session_dir:
            session_dir = Path(self._hooks.session_dir)

        # Build env dict: clear CLAUDECODE to allow SDK to spawn CLI
        # (inherited from parent Claude Code sessions via srun/ssh).
        # Set SESSION_DIR for any Bash tool calls that prefer shell
        # expansion (belt-and-suspenders alongside prompt interpolation
        # below).
        env = {"CLAUDECODE": ""}
        if session_dir is not None:
            env["SESSION_DIR"] = str(session_dir)

        # Cross-provider routing: inject proxy env only when configured.
        # Non-Claude conditions route through the sam.clusternet proxy via
        # these vars; Claude-native runs leave them unset (no routing).
        if self.base_url:
            env["ANTHROPIC_BASE_URL"] = self.base_url
        if self.auth_token:
            env["ANTHROPIC_AUTH_TOKEN"] = self.auth_token
        if self.small_fast_model:
            env["ANTHROPIC_SMALL_FAST_MODEL"] = self.small_fast_model
        # Preserve tool-data and reference-path configuration for MCP server
        # subprocesses.  Claude Agent SDK's env overlay is explicit; without
        # forwarding these, motif scans can silently degrade to tiny fallback
        # databases and genome extraction can miss lab-local references.
        import os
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
            # MCP_TOOL_IDLE_TIMEOUT (default 1800s) — shorter than a real ISM
            # run, so decima_optimize_seeds_wait gets killed mid-optimization
            # and the agent falls back to hand-polling the output files with
            # dozens of Bash calls. That flailing, not the ISM itself, is what
            # made a P1 cell cost $23.08.
            "MCP_TOOL_TIMEOUT",
            "MCP_TOOL_IDLE_TIMEOUT",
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
            orchestrator_prompt = get_orchestrator_prompt_for_sdk(
                self.organism,
                confirm_design_plan=self.confirm_design_plan,
                clarify_at_start=self.clarify_at_start,
            )
            role_agents = get_all_agents(self.organism)
            if self.role_agent_model:
                for agent_def in role_agents.values():
                    agent_def.model = self.role_agent_model
            allowed_tools = list(HARNESS_TOOLS)
        else:
            orchestrator_prompt = get_baseline_prompt_for_sdk(self.organism)
            role_agents = {}
            allowed_tools = list(BASELINE_TOOLS)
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

        options = ClaudeAgentOptions(
            system_prompt=orchestrator_prompt,
            model=self.model,
            mcp_servers=get_stdio_mcp_configs(),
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
            hooks=self._hooks.as_sdk_hooks() if self.enable_sdk_hooks else None,
            allowed_tools=allowed_tools,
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
            permission_mode="bypassPermissions",
            env=env,
            cli_path=self.cli_path or _find_claude_cli(),
            stderr=self._handle_stderr,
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

    async def run_once(self, goal: str) -> DesignResult:
        """Instance one-shot run: populates this instance and returns the
        DesignResult.

        Transport depends on ``self.headless_auto_answer``:

        - **True (default)** — drives a bidirectional ``ClaudeSDKClient`` and,
          whenever the agent calls ``AskUserQuestion`` (e.g. the Census
          disambiguation gate fires), auto-injects ``HEADLESS_ASKUSER_SENTINEL``
          as the next user turn. Without this, the one-shot ``query()`` path
          returns an empty AskUserQuestion answer and the agent stalls mid-plan
          (observed 2/5 in the neutral headless baseline). The sentinel hands
          the agent an honest "no interactive user — decide and document"
          signal so its own reasoning carries it to a complete plan.
        - **False** — legacy one-shot ``query()`` (no AskUserQuestion recovery).

        Unlike the run() staticmethod, this leaves the populated instance
        available to the caller — the benchmark runner reads
        ``self.final_text`` and ``self.get_design_result()`` afterwards.
        """
        options = self._build_options(goal)
        if self.headless_auto_answer:
            await self._run_once_bidirectional(goal, options)
        else:
            async for msg in query(prompt=goal, options=options):
                self._ingest_message(msg)
        self._result.metadata["cost_breakdown"] = self._compute_cost_breakdown()
        # Reproducibility block. Effort and thinking are resolved by the CLI
        # when unset, and its per-model defaults change between CLI releases
        # (2.1.220 was replaced by 2.1.223 mid-study), so record the pinned
        # values AND the CLI build that ran them.
        self._result.metadata["run_config"] = {
            "model": self.model,
            "role_agent_model": self.role_agent_model,
            "effort": self.effort,
            "thinking": self.thinking,
            "cli_version": self._resolve_cli_version(),
            "reasoning_provenance": dict(self._reasoning_provenance),
        }
        if self.verbose:
            print(self._format_cost_breakdown(self._result.metadata["cost_breakdown"]))
        result = self.get_design_result(user_goal=goal)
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
            for _turn in range(self.max_turns + 5):
                asked = False
                async for msg in client.receive_response():
                    self._ingest_message(msg)
                    if self._msg_has_askuserquestion(msg):
                        asked = True
                if asked:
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
        small_fast_model: Optional[str] = None,
        role_agent_model: Optional[str] = None,
    ) -> DesignResult:
        """Run a one-shot design workflow and return results. (See run_once.)"""
        """
        Run a one-shot design workflow and return results.

        This is the simplest way to use AgenticCREAgent. Creates a new
        session, runs to completion, and returns the DesignResult.

        Uses ``query()`` streaming one-shot mode and disables live SDK hooks
        to avoid non-fatal hook IPC "Stream closed" noise. Reasoning and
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
            small_fast_model=small_fast_model,
            role_agent_model=role_agent_model,
            enable_sdk_hooks=False,
        )
        return await agent.run_once(goal)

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
        obs["success"] = not is_error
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
                        # ToolResultBlock arrives. This mirrors the sibling
                        # observation record, which _finalize_observation
                        # already completes with success = not is_error.
                        # The call record never got it, so is_error reached
                        # only _direct_log and the bench consumer's
                        # assume-success default
                        # (scripts/cre-designbench/bench_schema.py:347,
                        # ok = bool(tc.get("success", True)) and not
                        # tc.get("error")) graded a 1800 s MCP abort or a
                        # Python traceback as a clean call.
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
                # Don't overwrite a payload or an outcome already
                # captured via the content blocks above.
                self._record_call_outcome(
                    tool_use_id, content, is_error, overwrite=False
                )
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
        but used to reach only ``_direct_log``, so a consumer computing ok
        from ``success``/``error`` saw an unbroken run of successes.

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
        return None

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
        provenance = dict(c.get("provenance") or {})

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

        source = c.get("source") or c.get("anchor_type") or "literature"
        if source not in {"atac_peak", "tss_proximal", "literature"}:
            source = "literature" if "literature" in str(source).lower() else "tss_proximal"

        # Keep the original identifiers and non-canonical fields available to
        # downstream reviewers in provenance.
        for key in (
            "candidate_id", "id", "source_gene", "marker_gene", "anchor_gene",
            "source_detail", "anchor_type", "genomic_coords",
            "genomic_coordinates", "sequence_note", "baseline_prediction",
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
        out["de_genes"] = list(out.get("de_genes") or out.get("marker_genes_consulted") or [])
        out["atac_available"] = bool(out.get("atac_available", False))
        out["candidates"] = [
            cls._coerce_candidate_for_schema(c)
            for c in out.get("candidates", [])
            if isinstance(c, dict)
        ]
        note_parts = [out.get("notes"), out.get("caveats"), out.get("model_notes")]
        out["notes"] = "\n".join(cls._stringify_notes(p) for p in note_parts if p)
        return out

    @classmethod
    def _coerce_ml_report_data(cls, data: Dict[str, Any]) -> Dict[str, Any]:
        """Return data compatible with MLPredictionReport.from_dict()."""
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
                    "seed_index_or_id": run.get("seed") or run.get("seed_index_or_id"),
                    "final_sequence": run.get("final_sequence") or run.get("best_sequence"),
                    "final_score": run.get("final_score") or run.get("best_score"),
                    "trajectory_csv": run.get("trajectory_csv") or run.get("output_csv"),
                    "n_rounds": run.get("n_rounds") or run.get("max_iterations"),
                    **run,
                })
        de_novo = out.get("de_novo_ism")
        if isinstance(de_novo, dict):
            final_summary = de_novo.get("final_summary") or {}
            designs.append({
                "seed_source": de_novo.get("seed_source", "random_seed"),
                "seed_index_or_id": de_novo.get("seed"),
                "final_sequence": de_novo.get("final_sequence") or de_novo.get("best_sequence"),
                "final_score": (
                    de_novo.get("final_score")
                    or de_novo.get("best_score")
                    or de_novo.get("optimizer_internal_best_score_log_gap_eps_0p1")
                    or final_summary.get("log_gap_vs_bg_mean_eps_0p1")
                    or final_summary.get("log_gap_vs_bg_mean_eps_1e6")
                ),
                "trajectory_csv": de_novo.get("trajectory_csv") or de_novo.get("output_csv"),
                "n_rounds": de_novo.get("n_rounds_completed") or de_novo.get("max_iterations"),
                **de_novo,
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
                f"{len(new_ml.ism_designs)} ISM run(s)"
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
                f"ISM design(s) with objective `{ml.objective_function}` "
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
            "objective": "log_gap",
        }

    # Guard for the target_mean fall-back join in _join_ml_sequences.
    # Measured on the 22 run3 sessions that hold a role report:
    #  - the interpretation report sometimes rounds a score to 4 decimals,
    #    so the same molecule can differ by up to 5e-5 between the two
    #    reports (worst observed absolute distance 4.66e-05, relative 9.3e-4);
    #  - the closest wrong row is at least 20.9x further away than the right
    #    one across every accepted join (11.9x if donors are not claimed).
    # ATOL/RTOL decide "could be the same molecule"; MIN_SEPARATION decides
    # "and nothing else could be".
    _JOIN_ATOL = 1e-4
    _JOIN_RTOL = 1e-3
    _JOIN_MIN_SEPARATION = 10.0

    # ML id fields, most specific first. `label` and `seed_index_or_id` are
    # the agent-authored design names; the interpretation report reuses them
    # verbatim as its sequence_id (7 of 7 ISM rows in P2 via `label`, 5 of 5
    # in L4 via `seed_index_or_id`).
    _ML_ID_KEYS = ("label", "seed_index_or_id", "sequence_id", "seq_id",
                   "id", "candidate_id")

    @staticmethod
    def _join_ml_sequences(union: List[Dict[str, Any]], ml) -> int:
        """Copy the DNA, and only the DNA, from the ML report onto union rows
        that carry scores but no sequence. Returns the number joined.

        The comp-biologist re-score is the authoritative scoring, but it
        often omits the ``sequence`` field, and the ai-ml-scientist report
        then holds the only copy of the 200bp. Scores must NOT come across
        with it: the two reports score against different background panels,
        and in X4 the ML background for the same molecule is 11.4x lower
        (0.0007990 against 0.0090890), which reverses both simple_gap and
        log_gap and moves max_log_gap to a different molecule.

        Two passes. First an exact id join on the ML design name, which is
        the interpretation ``sequence_id`` verbatim for ISM rows. Then a
        target_mean join for the rest, refused unless one ML row is both
        close enough to be the same molecule and clearly closer than every
        other. Refusing leaves the row without DNA, which is the pre-existing
        behaviour; attaching the wrong 200bp to a wet-lab-bound candidate
        would be worse than an empty file.

        An ML row donates to at most one union row.
        """
        if ml is None:
            return 0
        donors: List[Dict[str, Any]] = []
        for rows in (getattr(ml, "candidate_predictions", []) or [],
                     getattr(ml, "ism_designs", []) or []):
            for r in rows:
                seq = _pick_field(r, "sequence", "final_sequence")
                if not seq:
                    continue
                raw_t = _pick_field(r, "target_mean", "best_target_mean")
                try:
                    t = None if raw_t is None else float(raw_t)
                except (TypeError, ValueError):
                    t = None
                donors.append({"row": r, "sequence": seq, "target_mean": t})
        if not donors:
            return 0

        by_id: Dict[str, List[int]] = {}
        for i, d in enumerate(donors):
            for k in AgenticCREAgent._ML_ID_KEYS:
                v = d["row"].get(k)
                if isinstance(v, str) and v and i not in by_id.setdefault(v, []):
                    by_id[v].append(i)

        claimed: Set[int] = set()
        joined = 0

        def _adopt(u, donor):
            u["sequence"] = donor["sequence"]
            if u.get("gene") is None:
                u["gene"] = donor["row"].get("gene")
            if u.get("coords") is None:
                u["coords"] = _pick_field(donor["row"], "coords", "coordinates")

        pending = []
        for u in union:
            if u.get("sequence"):
                continue
            cands = [i for i in by_id.get(u["seq_id"], []) if i not in claimed]
            if len(cands) == 1:
                claimed.add(cands[0])
                _adopt(u, donors[cands[0]])
                joined += 1
            else:
                pending.append(u)

        for u in pending:
            t = u["target_mean"]
            scored = sorted(
                (abs(t - d["target_mean"]), i)
                for i, d in enumerate(donors)
                if i not in claimed and d["target_mean"] is not None
            )
            if not scored:
                continue
            best_d, best_i = scored[0]
            second_d = scored[1][0] if len(scored) > 1 else float("inf")
            tol = max(AgenticCREAgent._JOIN_ATOL,
                      AgenticCREAgent._JOIN_RTOL * abs(t))
            if best_d > tol:
                continue
            cutoff = AgenticCREAgent._JOIN_MIN_SEPARATION * best_d
            if second_d <= cutoff:
                # Ambiguous, unless every tied row carries the same DNA, in
                # which case which one donates cannot matter.
                tied = {donors[i]["sequence"] for d_, i in scored if d_ <= cutoff}
                if len(tied) != 1:
                    continue
            claimed.add(best_i)
            _adopt(u, donors[best_i])
            joined += 1
        return joined

    @staticmethod
    def _build_candidate_union(ml, interp=None) -> List[Dict[str, Any]]:
        """Flatten uniformly re-scored sequences into one population for
        pareto_rank. PREFERS the comp-biologist interpretation_report
        per_sequence (the uniform re-score is the authoritative, cross-
        comparable scoring); falls back to the ML report streams. Tolerant of
        the live-agent key variants (best_target_mean, sequence_id, etc.).

        When that re-score carries scores but no ``sequence`` at all, the ML
        report holds the only copy of the DNA. _join_ml_sequences then copies
        the DNA across and nothing else, so the interpretation stream stays
        authoritative for every score and no pick moves. Before that join the
        function returned the sequence-less rows and _write_final_sequences
        skipped all of them, shipping a 0-byte final_sequences.fasta.
        """
        union: List[Dict[str, Any]] = []
        per_seq = getattr(interp, "per_sequence", None) if interp is not None else None
        if per_seq:
            for r in per_seq:
                t = _pick_field(r, "target_mean", "best_target_mean")
                b = _pick_field(r, "background_mean", "best_background_mean")
                if t is None or b is None:
                    continue
                union.append({
                    "seq_id": (_pick_field(r, "sequence_id", "seq_id", "id")
                               or f"seq_{len(union)}"),
                    "sequence": _pick_field(r, "sequence", "final_sequence") or "",
                    "target_mean": float(t),
                    "background_mean": float(b),
                    "source": _pick_field(r, "source") or "unknown",
                    "objective": _pick_field(r, "objective", "objective_mode"),
                    "gene": _pick_field(r, "gene"),
                    "coords": _pick_field(r, "coords", "coordinates"),
                })
            if union:
                # A stream that carries some DNA is a different report-schema
                # condition; only back-fill when it carries none.
                if not any(u["sequence"] for u in union):
                    AgenticCREAgent._join_ml_sequences(union, ml)
                return union

        if ml is None:
            return union
        for src, rows in (("endogenous", getattr(ml, "candidate_predictions", []) or []),
                          ("ism", getattr(ml, "ism_designs", []) or [])):
            for r in rows:
                t = _pick_field(r, "target_mean", "best_target_mean")
                b = _pick_field(r, "background_mean", "best_background_mean")
                if t is None or b is None:
                    continue
                union.append({
                    # `label` last, so it only replaces the positional
                    # placeholder. No run3 ML-branch session carries one.
                    "seq_id": (_pick_field(r, "sequence_id", "seq_id", "id",
                                           "candidate_id", "label")
                               or f"{src}_{len(union)}"),
                    "sequence": _pick_field(r, "sequence", "final_sequence") or "",
                    "target_mean": float(t),
                    "background_mean": float(b),
                    "source": _pick_field(r, "source") or src,
                    "objective": _pick_field(r, "objective", "objective_mode"),
                    "gene": _pick_field(r, "gene"),
                    "coords": _pick_field(r, "coords", "coordinates"),
                })
        return union

    @staticmethod
    def _write_final_sequences(session_dir, ranked_candidates, final_picks):
        """Persist final designed sequences (endogenous + ISM) as FASTA + a
        ranked CSV next to the master report, so designs survive on disk
        independent of the JSON report (Output-persistence requirement)."""
        import csv as _csv
        pick_role = {p["seq_id"]: p.get("role", "") for p in (final_picks or [])}
        cols = ["seq_id", "source", "objective", "target_mean", "background_mean",
                "simple_gap", "log_gap", "on_pareto_simple", "on_pareto_log",
                "below_floor", "mhb_score", "pick_role"]
        with (session_dir / "ranked_candidates.csv").open("w", newline="") as f:
            w = _csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for r in ranked_candidates:
                row = dict(r)
                row["pick_role"] = pick_role.get(r["seq_id"], "")
                w.writerow(row)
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
        union = self._build_candidate_union(ml, interp)
        if union:
            try:
                from agenticcre.sdk.tools.pareto_tools import rank_pareto
                res = rank_pareto(union)
                ranked_candidates = res["ranked"]
                pareto_front = [r for r in res["ranked"]
                                if r.get("on_pareto_log") or r.get("on_pareto_simple")]
                final_picks = [{"seq_id": sid, "role": role}
                               for role, sid in res["picks"].items() if sid]
            except Exception as e:  # never let ranking break report assembly
                import sys
                print(f"[master-report] pareto_rank failed: {e}", file=sys.stderr)

        audit_json: Dict[str, Any] = {
            "biologist": biologist.to_dict() if biologist else None,
            "ml": ml.to_dict() if ml else None,
            "interpretation": interp.to_dict() if interp else None,
            "revise_history": list(revise_history),
            "missing_reports": [
                name for name, present in [
                    ("biologist", biologist is not None),
                    ("ml", ml is not None),
                    ("interpretation", interp is not None),
                ] if not present
            ],
        }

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
            if ranked_candidates:
                self._write_final_sequences(session_dir, ranked_candidates, final_picks)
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
            if not self._hooks.observation_log_file.exists() or \
               self._hooks.observation_log_file.stat().st_size == 0:
                self._hooks.rebuild_observation_log_from_tool_calls(
                    self._result.tool_calls
                )
        return self._hooks.get_trace()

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

        Args:
            user_goal: The original user goal. Used to populate
                ``MasterReport.user_goal``. May be empty for legacy
                callers — master report assembly still works (the
                user_goal field will simply be empty).
            clarifications: Captured 4-question clarification answers
                (D-6). When None and the role-based pipeline produced
                reports, falls back to ``_default_clarifications()``.
        """
        # Try extracting from tool outputs
        self._extract_results_from_tool_calls()

        # Fallback: try extracting from text
        self._extract_sequence_from_text()

        # Attach reasoning trace
        self._result.reasoning = self.get_reasoning_trace()

        # DEFECT-1: hand the orchestrator's final SDK text to the hooks so
        # ``end_session`` persists it as ``final_text.md``. Done here (the
        # single result-assembly path called before every ``end_session``)
        # rather than in each ``end_session`` caller.
        if isinstance(self._hooks, FileLoggingHooks):
            self._hooks.set_final_text(self._final_text)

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
                self._result.status = "designed"
                self._result.success = True
            elif self._result.tool_calls:
                self._result.status = "completed"
                self._result.success = True
            else:
                self._result.status = "completed"

        return self._result
