# No-Harness Baseline Mode + Cross-Provider Routing — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a `use_harness` on/off toggle to `AgenticCREAgent` (off = fair-minimal prompt + MCP tools, no sub-agents), env-level cross-provider routing through the `sam.clusternet:8000` proxy, and a matrix runner for `{harness on/off} × {model}` that dumps comparable artifacts (no scoring).

**Architecture:** Approach A from the spec — minimal flags on the existing agent so both ablation arms share all execution code; provider routing is pure `ClaudeAgentOptions.env` injection; the runner is a standalone `scripts/` tool. Spec: `docs/superpowers/specs/2026-06-02-no-harness-baseline-design.md`.

**Tech Stack:** Python 3.12, `claude-agent-sdk`, pytest (`TEST_MODE=fast`), argparse. Conda env `gReLu` (`module load anaconda; conda activate gReLu`, or `source scripts/activate_grelu.sh`).

---

## File Structure

| File | Responsibility |
|------|----------------|
| `src/agenticcre/sdk_agents.py` | **Add** `get_baseline_prompt_for_sdk(organism)` — the fair-minimal system prompt (organism context + non-interactive sentence; no orchestration, no curated priors). |
| `src/agenticcre/agent.py` | **Add** `HARNESS_TOOLS`/`BASELINE_TOOLS` module constants; new `__init__`/`run()` params (`use_harness`, `base_url`, `auth_token`, `small_fast_model`, `role_agent_model`); `_build_options()` harness branch + env injection + unconditional `stderr`; read-only `final_text` property; refactor `run()` to delegate to a new instance method `run_once()`. |
| `scripts/no-harness-benchmark/run_matrix.py` | Standalone matrix runner: `Condition` dataclass, `MODEL_REGISTRY` (with `harness_on_supported`), `build_conditions()` (skips harness-on for any non-production-harness model; requires proxy for non-Claude), `scrub_proxy_env()` (prevents proxy leak into Claude-native runs), `redact_condition()`, per-condition run + artifact dump (incl. `run_meta.json` with stderr tail), `write_manifest()`. |
| `scripts/no-harness-benchmark/README.md` | How to run, proxy env, model names, artifact layout. |
| `tests/unit/test_sdk_agents.py` | **Append** `TestBaselinePrompt` (Track 1). |
| `tests/unit/test_no_harness_toggle.py` | **New** — `_build_options()` harness-off/on, env injection, `role_agent_model` retarget, `final_text` property (Track 2). |
| `tests/unit/test_no_harness_runner.py` | **New** — `build_conditions()` skip logic, `redact_condition()` (Track 3). |

## Execution Preamble (run before EVERY command in this plan)

Two environment facts make this mandatory, not optional:
1. The shell resets cwd to the **main** worktree between calls — commands must `cd` into this worktree.
2. The `gReLu` env's editable `agenticcre` install points at a **different** worktree (`agenticCRE-eval-run`). So `import agenticcre` loads the wrong code unless `PYTHONPATH` is shadowed with *this* worktree's `src/`. `source scripts/activate_grelu.sh` (run from this worktree, no arg) does exactly that.

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-no-harness-baseline
source scripts/activate_grelu.sh   # module load anaconda + conda activate gReLu + LD_LIBRARY_PATH + PYTHONPATH shadow (this worktree's src)
# Sanity check — MUST print this worktree's path, else edits under test are NOT loaded:
python -c "import agenticcre, os; print(os.path.dirname(agenticcre.__file__))"
# expected: /hpc/.../agenticCRE-no-harness-baseline/src/agenticcre
```

Every `pytest` / `python` command in the tasks below assumes this preamble has already run **in the same shell**.

## Parallel Execution Map

**Task 1 is a serial prerequisite** (Track 2's `agent.py` imports `get_baseline_prompt_for_sdk`, created in Task 1, and Task 2's tests exercise it — so Track 2 cannot pass without Task 1). After Task 1 lands, two tracks fan out concurrently, then a final integration/smoke phase:

- **Prerequisite — Task 1 (baseline prompt):** `sdk_agents.py` + `test_sdk_agents.py`. Must merge first.
- **Track 2 — agent toggle + routing:** Tasks 2–6. `agent.py` + `test_no_harness_toggle.py`. Depends on Task 1; tasks are sequential *within* the track (same file/method).
- **Track 3 — matrix runner:** Tasks 7–8. `scripts/no-harness-benchmark/*` + `test_no_harness_runner.py`. Genuinely independent (unit tests mock / lazily import the agent), so it can run in parallel with Tracks 1 **and** 2.
- **Integration phase — Task 9:** wire runner → real agent + GPU/proxy smoke. Depends on Tasks 1+2+3.

Dispatch order for a dynamic Workflow: **Task 1 first (barrier)** → fan out {Track 2, Track 3} → Task 9. Files are otherwise disjoint, so Tracks 2 & 3 merge without conflict.

---

## Track 1 — Baseline Prompt

### Task 1: `get_baseline_prompt_for_sdk()`

**Files:**
- Modify: `src/agenticcre/sdk_agents.py` (add function next to `get_orchestrator_prompt_for_sdk`, ~line 1098; `ORGANISM_CONTEXT` is already imported and used there)
- Test: `tests/unit/test_sdk_agents.py` (append a `TestBaselinePrompt` class + add the import)

- [ ] **Step 1: Write the failing test**

Append to `tests/unit/test_sdk_agents.py` (and add `get_baseline_prompt_for_sdk` to the existing `from agenticcre.sdk_agents import (...)` block at the top of the file):

```python
class TestBaselinePrompt:
    """Fair-minimal no-harness baseline prompt (spec §5.2)."""

    def test_includes_organism_context(self):
        prompt = get_baseline_prompt_for_sdk("zebrafish")
        assert "GRCz11" in prompt or "zebrafish" in prompt.lower()

    def test_includes_non_interactive_sentence(self):
        prompt = get_baseline_prompt_for_sdk("zebrafish")
        assert "do not ask clarifying questions" in prompt.lower()

    def test_mentions_tools_and_output(self):
        prompt = get_baseline_prompt_for_sdk("zebrafish")
        assert "tool" in prompt.lower()
        assert "sequence" in prompt.lower()

    def test_excludes_orchestration_blocks(self):
        prompt = get_baseline_prompt_for_sdk("zebrafish")
        # No sub-agents, no gates, no master-report, no curated priors.
        assert "biologist-agent" not in prompt
        assert "Design Plan Confirmation" not in prompt
        assert "Clarification gate" not in prompt
        assert "MASTER" not in prompt.upper()
        assert "log_gap" not in prompt  # REGULATORY_DESIGN_KNOWLEDGE sentinel

    def test_human_context(self):
        prompt = get_baseline_prompt_for_sdk("human")
        assert "human" in prompt.lower() or "hg38" in prompt
```

- [ ] **Step 2: Run test to verify it fails**

Run (after the Execution Preamble): `TEST_MODE=fast pytest tests/unit/test_sdk_agents.py::TestBaselinePrompt -q`
Expected: FAIL — `ImportError: cannot import name 'get_baseline_prompt_for_sdk'`.

- [ ] **Step 3: Write minimal implementation**

Add to `src/agenticcre/sdk_agents.py` immediately above `get_orchestrator_prompt_for_sdk`:

```python
def get_baseline_prompt_for_sdk(organism: str = "zebrafish") -> str:
    """Fair-minimal system prompt for the no-harness baseline arm.

    Gives the model the design task, the *same* organism context the
    harness arm uses (so the gap is not a "didn't know the organism"
    artifact), and a note that MCP tools are available — but NONE of the
    harness scaffolding: no sub-agents, no clarification/confirmation
    gates, no objective tables, no curated design priors
    (``REGULATORY_DESIGN_KNOWLEDGE``), no master-report logic.

    See docs/superpowers/specs/2026-06-02-no-harness-baseline-design.md
    (gap-attribution decision §6.5: full-harness claim).
    """
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])
    return f"""You are designing a cis-regulatory DNA sequence (an enhancer or \
promoter) for the target cell type described in the user's request.

{org_info['context']}

You have access to MCP tools for activity prediction, sequence optimization, \
motif/sequence analysis, and cell-type / genomic-region discovery. Use them as \
you see fit to complete the task.

This is a non-interactive benchmark run; do not ask clarifying questions — make \
reasonable assumptions and state them explicitly.

When finished, output the designed DNA sequence(s) and a brief rationale for \
your design choices.
"""
```

- [ ] **Step 4: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_sdk_agents.py::TestBaselinePrompt -q`
Expected: PASS (5 passed).

- [ ] **Step 5: Commit**

```bash
git add src/agenticcre/sdk_agents.py tests/unit/test_sdk_agents.py
git commit -m "feat(baseline): add get_baseline_prompt_for_sdk fair-minimal prompt"
```

---

## Track 2 — Agent Toggle + Provider Routing (`agent.py`, sequential)

### Task 2: Tool-list constants + `use_harness` param + `_build_options()` branch

**Files:**
- Modify: `src/agenticcre/agent.py` (module constants near top after imports; `__init__` ~162–180; `_build_options` ~267–318; import line for `sdk_agents`)
- Test: `tests/unit/test_no_harness_toggle.py` (new)

- [ ] **Step 1: Write the failing test**

Create `tests/unit/test_no_harness_toggle.py`:

```python
"""Unit tests for the no-harness baseline toggle + provider routing (spec)."""

from unittest.mock import patch, MagicMock

from agenticcre.agent import AgenticCREAgent, HARNESS_TOOLS, BASELINE_TOOLS


def _build(agent):
    """Build options with only the MCP-config factory patched out (it would
    otherwise construct stdio server configs). get_all_agents() runs for real —
    it's pure AgentDefinition/string construction, no GPU/network — so harness-on
    assertions see the actual 3 role agents."""
    with patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}):
        return agent._build_options("Design an enhancer for myotome at 16hpf")


class TestHarnessToggle:
    def test_harness_off_has_no_subagents(self):
        agent = AgenticCREAgent(use_harness=False)
        options = _build(agent)
        assert options.agents == {}

    def test_harness_off_tool_list_is_baseline(self):
        agent = AgenticCREAgent(use_harness=False)
        options = _build(agent)
        assert options.allowed_tools == BASELINE_TOOLS
        # The three leak-prone capabilities are gone:
        assert "Task" not in options.allowed_tools
        assert "AskUserQuestion" not in options.allowed_tools
        assert "mcp__synthesis__*" not in options.allowed_tools
        # Core scientific tools remain:
        assert "Read" in options.allowed_tools
        assert "mcp__prediction__*" in options.allowed_tools
        assert "mcp__mammalian__*" in options.allowed_tools

    def test_harness_off_uses_baseline_prompt(self):
        agent = AgenticCREAgent(use_harness=False)
        options = _build(agent)
        assert "do not ask clarifying questions" in options.system_prompt.lower()
        assert "biologist-agent" not in options.system_prompt

    def test_harness_on_is_unchanged(self):
        agent = AgenticCREAgent(use_harness=True)  # default
        options = _build(agent)
        assert options.allowed_tools == HARNESS_TOOLS
        assert "Task" in options.allowed_tools
        assert "mcp__synthesis__*" in options.allowed_tools
        assert len(options.agents) == 3  # biologist / ai-ml / comp-biologist
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_no_harness_toggle.py::TestHarnessToggle -q`
Expected: FAIL — `ImportError: cannot import name 'HARNESS_TOOLS'`.

- [ ] **Step 3: Write minimal implementation**

(a) Add module-level constants to `src/agenticcre/agent.py` after the imports / before `class AgenticCREAgent` (e.g. just after `_find_claude_cli`):

```python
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
```

(b) Add `get_baseline_prompt_for_sdk` to the existing `agenticcre.sdk_agents` import in `agent.py` (the one that already pulls `get_orchestrator_prompt_for_sdk, get_all_agents`).

(c) Add the `use_harness` param to `__init__` (after `clarify_at_start`) and store it:

```python
        clarify_at_start: bool = True,
        use_harness: bool = True,
    ):
        ...
        self.clarify_at_start = clarify_at_start
        self.use_harness = use_harness
```

(d) Replace the prompt/agents block in `_build_options()` (currently the `orchestrator_prompt = get_orchestrator_prompt_for_sdk(...)` + `role_agents = get_all_agents(...)` lines, ~267–272) with the branch:

```python
        if self.use_harness:
            orchestrator_prompt = get_orchestrator_prompt_for_sdk(
                self.organism,
                confirm_design_plan=self.confirm_design_plan,
                clarify_at_start=self.clarify_at_start,
            )
            role_agents = get_all_agents(self.organism)
            allowed_tools = list(HARNESS_TOOLS)
        else:
            orchestrator_prompt = get_baseline_prompt_for_sdk(self.organism)
            role_agents = {}
            allowed_tools = list(BASELINE_TOOLS)
```

(e) In the `ClaudeAgentOptions(...)` call, replace the inline `allowed_tools=[ ... ]` list literal with `allowed_tools=allowed_tools`.

(The `${SESSION_DIR}` interpolation block that follows stays as-is; with `role_agents == {}` its loop is a no-op.)

- [ ] **Step 4: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_no_harness_toggle.py::TestHarnessToggle tests/unit/test_agent.py -q`
Expected: PASS (existing `TestBuildOptions` still green — `HARNESS_TOOLS` equals today's literal list).

- [ ] **Step 5: Commit**

```bash
git add src/agenticcre/agent.py tests/unit/test_no_harness_toggle.py
git commit -m "feat(baseline): use_harness toggle + HARNESS/BASELINE tool lists in _build_options"
```

### Task 3: Provider-routing env injection

**Files:**
- Modify: `src/agenticcre/agent.py` (`__init__`; `_build_options` env block ~258–260)
- Test: `tests/unit/test_no_harness_toggle.py`

- [ ] **Step 1: Write the failing test**

Append to `tests/unit/test_no_harness_toggle.py`:

```python
class TestProviderRouting:
    def test_no_routing_by_default(self):
        agent = AgenticCREAgent()
        options = _build(agent)
        assert "ANTHROPIC_BASE_URL" not in options.env
        assert "ANTHROPIC_AUTH_TOKEN" not in options.env
        assert "ANTHROPIC_SMALL_FAST_MODEL" not in options.env

    def test_env_injected_when_set(self):
        agent = AgenticCREAgent(
            model="openai/gpt-5",
            base_url="http://sam.clusternet:8000",
            auth_token="sk-anything",
            small_fast_model="openai/gpt-4o-mini",
        )
        options = _build(agent)
        assert options.env["ANTHROPIC_BASE_URL"] == "http://sam.clusternet:8000"
        assert options.env["ANTHROPIC_AUTH_TOKEN"] == "sk-anything"
        assert options.env["ANTHROPIC_SMALL_FAST_MODEL"] == "openai/gpt-4o-mini"
        assert options.model == "openai/gpt-5"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_no_harness_toggle.py::TestProviderRouting -q`
Expected: FAIL — `TypeError: __init__() got an unexpected keyword argument 'base_url'`.

- [ ] **Step 3: Write minimal implementation**

(a) Add params to `__init__` (after `use_harness`) and store them:

```python
        use_harness: bool = True,
        base_url: Optional[str] = None,
        auth_token: Optional[str] = None,
        small_fast_model: Optional[str] = None,
    ):
        ...
        self.use_harness = use_harness
        self.base_url = base_url
        self.auth_token = auth_token
        self.small_fast_model = small_fast_model
```

(b) In `_build_options()`, extend the `env` block (right after `env["SESSION_DIR"] = ...`):

```python
        if self.base_url:
            env["ANTHROPIC_BASE_URL"] = self.base_url
        if self.auth_token:
            env["ANTHROPIC_AUTH_TOKEN"] = self.auth_token
        if self.small_fast_model:
            env["ANTHROPIC_SMALL_FAST_MODEL"] = self.small_fast_model
```

- [ ] **Step 4: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_no_harness_toggle.py::TestProviderRouting -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/agenticcre/agent.py tests/unit/test_no_harness_toggle.py
git commit -m "feat(baseline): env-level provider routing (base_url/auth_token/small_fast_model)"
```

### Task 4: `role_agent_model` retarget for cross-provider harness-on

**Files:**
- Modify: `src/agenticcre/agent.py` (`__init__`; `_build_options` harness branch)
- Test: `tests/unit/test_no_harness_toggle.py`

- [ ] **Step 1: Write the failing test**

Append to `tests/unit/test_no_harness_toggle.py`:

```python
class TestRoleAgentModel:
    def test_default_keeps_opus(self):
        agent = AgenticCREAgent(use_harness=True)
        options = _build(agent)
        assert all(ad.model == "opus" for ad in options.agents.values())

    def test_override_retargets_all_role_agents(self):
        agent = AgenticCREAgent(use_harness=True, role_agent_model="openai/gpt-5")
        options = _build(agent)
        assert options.agents  # non-empty
        assert all(ad.model == "openai/gpt-5" for ad in options.agents.values())
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_no_harness_toggle.py::TestRoleAgentModel -q`
Expected: FAIL — `TypeError: __init__() got an unexpected keyword argument 'role_agent_model'`.

- [ ] **Step 3: Write minimal implementation**

(a) Add `role_agent_model: Optional[str] = None` to `__init__` (after `small_fast_model`) and `self.role_agent_model = role_agent_model`.

(b) In the `if self.use_harness:` branch of `_build_options()`, after `role_agents = get_all_agents(self.organism)`:

```python
            if self.role_agent_model:
                for agent_def in role_agents.values():
                    agent_def.model = self.role_agent_model
```

- [ ] **Step 4: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_no_harness_toggle.py::TestRoleAgentModel -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/agenticcre/agent.py tests/unit/test_no_harness_toggle.py
git commit -m "feat(baseline): role_agent_model override for cross-provider harness-on"
```

### Task 5: Unconditional stderr capture + `final_text` property

**Files:**
- Modify: `src/agenticcre/agent.py` (`ClaudeAgentOptions(...)` stderr line ~317; add property near `__init__`)
- Test: `tests/unit/test_no_harness_toggle.py`

- [ ] **Step 1: Write the failing test**

Append to `tests/unit/test_no_harness_toggle.py`:

```python
class TestStderrAndFinalText:
    def test_stderr_attached_even_when_not_verbose(self):
        agent = AgenticCREAgent(verbose=False)
        options = _build(agent)
        assert options.stderr is not None  # captured for run_meta failure tails

    def test_final_text_property_reads_internal(self):
        agent = AgenticCREAgent()
        assert agent.final_text == ""
        agent._final_text = "DESIGNED SEQUENCE: ATCG"
        assert agent.final_text == "DESIGNED SEQUENCE: ATCG"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_no_harness_toggle.py::TestStderrAndFinalText -q`
Expected: FAIL — `test_stderr_attached_even_when_not_verbose` fails (`options.stderr is None`) and `final_text` raises `AttributeError`.

- [ ] **Step 3: Write minimal implementation**

(a) In `_build_options()`, change the `ClaudeAgentOptions(...)` stderr argument from:

```python
            stderr=self._handle_stderr if self.verbose else None,
```

to:

```python
            stderr=self._handle_stderr,
```

(`_handle_stderr` already gates *printing* on `self.verbose` at `agent.py:228–233`, so non-verbose runs capture without printing.)

(b) Add a read-only property to `AgenticCREAgent` (e.g. immediately after `__init__`):

```python
    @property
    def final_text(self) -> str:
        """Final assistant text captured during the run (read-only)."""
        return self._final_text
```

- [ ] **Step 4: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_no_harness_toggle.py::TestStderrAndFinalText -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/agenticcre/agent.py tests/unit/test_no_harness_toggle.py
git commit -m "feat(baseline): always-attach stderr + public final_text property"
```

### Task 6: `run_once()` instance method + `run()` param parity

**Files:**
- Modify: `src/agenticcre/agent.py` (`run()` staticmethod ~390–460; add `run_once` instance method)
- Test: `tests/unit/test_no_harness_toggle.py`

- [ ] **Step 1: Write the failing test**

Append to `tests/unit/test_no_harness_toggle.py` (drives `run_once` with `query` patched so no CLI/GPU is needed):

```python
import pytest


class TestRunOnce:
    @pytest.mark.asyncio
    async def test_run_once_populates_instance(self):
        agent = AgenticCREAgent(use_harness=False, verbose=False)

        async def fake_query(prompt, options):
            # Simulate the SDK yielding nothing; _process_message untouched.
            agent._final_text = "DESIGNED SEQUENCE: ACGT"
            return
            yield  # make this an async generator

        with patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}), \
             patch("agenticcre.agent.query", side_effect=fake_query):
            result = await agent.run_once("design something")

        assert result is not None
        assert agent.final_text == "DESIGNED SEQUENCE: ACGT"

    def test_run_signature_accepts_new_params(self):
        import inspect
        sig = inspect.signature(AgenticCREAgent.run)
        for p in ("use_harness", "base_url", "auth_token",
                  "small_fast_model", "role_agent_model"):
            assert p in sig.parameters
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_no_harness_toggle.py::TestRunOnce -q`
Expected: FAIL — `AttributeError: 'AgenticCREAgent' object has no attribute 'run_once'`.

- [ ] **Step 3: Write minimal implementation**

(a) Add an instance method (place it just above the `run()` staticmethod):

```python
    async def run_once(self, goal: str) -> DesignResult:
        """Instance one-shot run: drives query(), populates this instance,
        and returns the DesignResult.

        Unlike the run() staticmethod, this leaves the populated instance
        available to the caller — the benchmark runner reads
        ``self.final_text`` and ``self.get_design_result()`` afterwards.
        """
        options = self._build_options(goal)
        async for msg in query(prompt=goal, options=options):
            self._messages.append(msg)
            self._process_message(msg)
            if self.verbose and isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if isinstance(block, TextBlock):
                        print(block.text[:200])
        result = self.get_design_result(user_goal=goal)
        if isinstance(self._hooks, FileLoggingHooks):
            self._hooks.end_session(result)
        return result
```

(b) Replace the body of the `run()` staticmethod's agent-construction + query-loop + finalize (everything after the docstring) with a delegation, and add the new params to its signature:

```python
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
        )
        return await agent.run_once(goal)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_no_harness_toggle.py -q && TEST_MODE=fast pytest tests/unit/test_agent.py -q`
Expected: PASS (both files green; `run()` behavior preserved, now delegating to `run_once`).

- [ ] **Step 5: Commit**

```bash
git add src/agenticcre/agent.py tests/unit/test_no_harness_toggle.py
git commit -m "refactor(agent): extract run_once() instance method; run() param parity"
```

---

## Track 3 — Matrix Runner

### Task 7: `build_conditions()` + `redact_condition()` (pure, unit-tested)

**Files:**
- Create: `scripts/no-harness-benchmark/run_matrix.py`
- Test: `tests/unit/test_no_harness_runner.py`

- [ ] **Step 1: Write the failing test**

Create `tests/unit/test_no_harness_runner.py`:

```python
"""Unit tests for the no-harness matrix runner (pure functions only)."""

import importlib.util
import sys
from pathlib import Path

_SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "scripts" / "no-harness-benchmark" / "run_matrix.py"
)
_spec = importlib.util.spec_from_file_location("run_matrix", _SCRIPT)
run_matrix = importlib.util.module_from_spec(_spec)
# Register BEFORE exec so dataclass / `from __future__ import annotations`
# resolution and any self-reference work reliably.
sys.modules["run_matrix"] = run_matrix
_spec.loader.exec_module(run_matrix)

PROXY = "http://sam.clusternet:8000"


class TestBuildConditions:
    def test_harness_on_only_for_production_model(self):
        # claude-opus-4-8 is the only harness_on_supported entry; gpt-5 (and any
        # non-Opus model) is skipped for harness-on in v1.
        conditions, skips = run_matrix.build_conditions(
            models=["claude-opus-4-8", "gpt-5"],
            harness_modes=[True, False],
            proxy_url=PROXY, proxy_token="sk-anything",
        )
        labels = {(c.model_name, c.use_harness) for c in conditions}
        assert ("claude-opus-4-8", True) in labels
        assert ("claude-opus-4-8", False) in labels
        assert ("gpt-5", False) in labels
        assert ("gpt-5", True) not in labels       # harness-on forbidden in v1
        assert len(conditions) == 3
        assert any("gpt-5" in s and "harness-on" in s for s in skips)

    def test_non_claude_requires_proxy(self):
        # A non-Claude model without proxy config must be skipped + logged,
        # never run against the native Anthropic endpoint.
        conditions, skips = run_matrix.build_conditions(
            models=["gpt-5"], harness_modes=[False],
            proxy_url=None, proxy_token=None,
        )
        assert conditions == []
        assert any("gpt-5" in s and "proxy" in s.lower() for s in skips)

    def test_non_claude_gets_proxy_routing(self):
        conditions, _ = run_matrix.build_conditions(
            models=["gpt-5"], harness_modes=[False],
            proxy_url=PROXY, proxy_token="sk-anything",
        )
        c = conditions[0]
        assert c.model == "openai/gpt-5"
        assert c.base_url == PROXY
        assert c.auth_token == "sk-anything"
        assert c.small_fast_model is not None  # every non-Claude has one (CLI bg calls)

    def test_claude_has_no_routing(self):
        conditions, _ = run_matrix.build_conditions(
            models=["claude-opus-4-8"], harness_modes=[False],
            proxy_url=None, proxy_token=None,
        )
        assert conditions[0].base_url is None
        assert conditions[0].auth_token is None


class TestScrubProxyEnv:
    def test_scrub_removes_proxy_keys(self):
        env = {
            "ANTHROPIC_BASE_URL": "http://x", "ANTHROPIC_AUTH_TOKEN": "sk-x",
            "ANTHROPIC_SMALL_FAST_MODEL": "m", "ANTHROPIC_MODEL": "m",
            "PATH": "/usr/bin",
        }
        run_matrix.scrub_proxy_env(env)
        assert "ANTHROPIC_BASE_URL" not in env
        assert "ANTHROPIC_AUTH_TOKEN" not in env
        assert "ANTHROPIC_SMALL_FAST_MODEL" not in env
        assert "ANTHROPIC_MODEL" not in env
        assert env["PATH"] == "/usr/bin"  # untouched


class TestRedaction:
    def test_redact_omits_token_value(self):
        conditions, _ = run_matrix.build_conditions(
            models=["gpt-5"], harness_modes=[False],
            proxy_url=PROXY, proxy_token="sk-secret",
        )
        meta = run_matrix.redact_condition(conditions[0])
        assert "auth_token" not in meta
        assert meta["auth_token_present"] is True
        assert "sk-secret" not in str(meta)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_no_harness_runner.py -q`
Expected: FAIL — `FileNotFoundError`/`ModuleNotFoundError` for `run_matrix.py`.

- [ ] **Step 3: Write minimal implementation**

Create `scripts/no-harness-benchmark/run_matrix.py` (pure parts only for this task; run loop added in Task 8):

```python
#!/usr/bin/env python3
"""Matrix runner for the no-harness baseline benchmark.

Runs {harness on/off} x {model} over a fixed task and dumps comparable
per-condition artifacts + a manifest. No scoring. See
docs/superpowers/specs/2026-06-02-no-harness-baseline-design.md.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from typing import Optional

# Env keys that route the SDK to the proxy. The runner scrubs these from the
# parent environment so a Claude-native condition can NEVER inherit a proxy
# URL the user exported (the proxy serves no claude-* model — leaking it would
# break/confound the Claude arm). Non-Claude conditions inject them explicitly
# via the agent's base_url/auth_token/small_fast_model params instead.
PROXY_ENV_KEYS = (
    "ANTHROPIC_BASE_URL",
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_SMALL_FAST_MODEL",
    "ANTHROPIC_MODEL",
)

# Friendly name -> provider config. Secrets are NOT stored here; base_url /
# auth_token come from CLI args or env at build time.
#   is_claude:            routes natively (no proxy) when True.
#   harness_on_supported: True ONLY for the production Opus harness. The 3 role
#       agents hardcode model="opus", so harness-on with any other model would
#       silently mix orchestrator!=role-agent models (e.g. "Sonnet orchestrator
#       + Opus role agents"). Until role_agent_model is wired + smoke-tested,
#       harness-on is allowed for this entry only.
#   small_fast_model:     non-Claude MUST set one (the CLI makes background
#       small-model calls that must resolve on the proxy).
MODEL_REGISTRY = {
    "claude-opus-4-8": {"model": "claude-opus-4-8", "is_claude": True,
                        "harness_on_supported": True, "small_fast_model": None},
    "gpt-5":          {"model": "openai/gpt-5", "is_claude": False,
                        "harness_on_supported": False,
                        "small_fast_model": "openai/gpt-4o-mini"},
    "gemini-2.5-pro": {"model": "gemini/gemini-2.5-pro", "is_claude": False,
                        "harness_on_supported": False,
                        "small_fast_model": "gemini/gemini-2.0-flash-lite"},
    "qwen":           {"model": "ollama/qwen2.5-coder:32b", "is_claude": False,
                        "harness_on_supported": False,
                        "small_fast_model": "ollama/qwen2.5-coder:3b"},
}


@dataclass
class Condition:
    id: str
    model_name: str          # friendly registry key
    model: str               # actual model string passed to the SDK
    use_harness: bool
    base_url: Optional[str] = None
    auth_token: Optional[str] = None
    small_fast_model: Optional[str] = None
    role_agent_model: Optional[str] = None
    label: str = ""


def scrub_proxy_env(environ: dict) -> None:
    """Remove all proxy-routing keys from `environ` in place (e.g. os.environ),
    so Claude-native conditions don't inherit an exported ANTHROPIC_BASE_URL."""
    for key in PROXY_ENV_KEYS:
        environ.pop(key, None)


def build_conditions(models, harness_modes, proxy_url=None, proxy_token=None):
    """Return (conditions, skips).

    Skips (logged, never silent):
      - harness-on for any model whose registry entry is not
        ``harness_on_supported`` (v1: production Opus only);
      - any non-Claude model when proxy_url/proxy_token are not both provided
        (would otherwise route a proxy model at the native Anthropic endpoint).
    """
    conditions: list[Condition] = []
    skips: list[str] = []
    have_proxy = bool(proxy_url) and bool(proxy_token)
    for name in models:
        cfg = MODEL_REGISTRY[name]
        is_claude = cfg["is_claude"]
        if not is_claude and not have_proxy:
            skips.append(
                f"SKIP {name}: non-Claude model requires --proxy-url and "
                f"--proxy-token (or $ANTHROPIC_BASE_URL/$ANTHROPIC_AUTH_TOKEN)."
            )
            continue
        for use_harness in harness_modes:
            if use_harness and not cfg["harness_on_supported"]:
                skips.append(
                    f"SKIP {name} harness-on: harness-on is supported only for "
                    f"the production Opus harness in v1 (role agents hardcode "
                    f"model=opus; other models need role_agent_model + smoke gate)."
                )
                continue
            cid = f"{name}__{'harness' if use_harness else 'baseline'}"
            conditions.append(Condition(
                id=cid,
                model_name=name,
                model=cfg["model"],
                use_harness=use_harness,
                base_url=None if is_claude else proxy_url,
                auth_token=None if is_claude else proxy_token,
                small_fast_model=None if is_claude else cfg["small_fast_model"],
                role_agent_model=None,
                label=cid,
            ))
    return conditions, skips


def redact_condition(cond: Condition) -> dict:
    """Condition -> JSON-safe dict with the auth token redacted."""
    d = dataclasses.asdict(cond)
    token = d.pop("auth_token", None)
    d["auth_token_present"] = token is not None
    return d
```

- [ ] **Step 4: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_no_harness_runner.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/no-harness-benchmark/run_matrix.py tests/unit/test_no_harness_runner.py
git commit -m "feat(runner): build_conditions + redact_condition for no-harness matrix"
```

### Task 8: Run loop, artifact dump, manifest, CLI + README

**Files:**
- Modify: `scripts/no-harness-benchmark/run_matrix.py` (add run loop, `write_manifest`, `main`)
- Create: `scripts/no-harness-benchmark/README.md`
- Test: `tests/unit/test_no_harness_runner.py` (add a manifest test)

- [ ] **Step 1: Write the failing test**

Append to `tests/unit/test_no_harness_runner.py`:

```python
import json


class TestManifest:
    def test_write_manifest_creates_json_and_csv(self, tmp_path):
        rows = [
            {"id": "claude-opus-4-8__baseline", "status": "ok",
             "auth_token_present": False, "final_text_path": "x/final_text.txt"},
            {"id": "gpt-5__baseline", "status": "error",
             "auth_token_present": True, "final_text_path": None},
        ]
        run_matrix.write_manifest(tmp_path, rows)
        manifest = json.loads((tmp_path / "manifest.json").read_text())
        assert len(manifest) == 2
        assert (tmp_path / "manifest.csv").exists()
        csv_text = (tmp_path / "manifest.csv").read_text()
        assert "claude-opus-4-8__baseline" in csv_text
        assert "sk-" not in csv_text  # no secrets leaked


class TestDryRun:
    def test_dry_run_writes_planned_manifest_and_runs_no_agents(self, tmp_path):
        run_matrix.main([
            "--task", "design something",
            "--models", "claude-opus-4-8,gpt-5",
            "--harness", "on,off",
            "--out", str(tmp_path),
            "--proxy-url", "http://sam.clusternet:8000",
            "--proxy-token", "sk-secret",
            "--dry-run",
        ])
        manifest = json.loads((tmp_path / "manifest.json").read_text())
        ids = {r["id"] for r in manifest}
        # claude on/off + gpt-5 baseline; gpt-5 harness-on skipped.
        assert ids == {"claude-opus-4-8__harness", "claude-opus-4-8__baseline",
                       "gpt-5__baseline"}
        assert all(r["status"] == "planned" for r in manifest)
        assert "sk-secret" not in (tmp_path / "manifest.json").read_text()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_no_harness_runner.py::TestManifest -q`
Expected: FAIL — `AttributeError: module 'run_matrix' has no attribute 'write_manifest'`.

- [ ] **Step 3: Write minimal implementation**

Append to `scripts/no-harness-benchmark/run_matrix.py`:

```python
import argparse
import asyncio
import csv
import json
import os
import time
import traceback
from pathlib import Path

STDERR_TAIL_LINES = 40
# Slim keys that go into the top-level manifest (stderr_tail stays in run_meta).
_MANIFEST_KEYS = (
    "id", "model_name", "model", "use_harness", "base_url",
    "auth_token_present", "status", "wall_seconds", "num_turns",
    "n_tool_calls", "total_cost_usd", "error", "run_meta_path", "final_text_path",
)


def write_manifest(out_dir: Path, rows: list[dict]) -> None:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "manifest.json").write_text(json.dumps(rows, indent=2, default=str))
    if rows:
        fields = sorted({k for r in rows for k in r})
        with (out_dir / "manifest.csv").open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            for r in rows:
                w.writerow(r)


async def run_condition(cond: Condition, goal: str, organism: str,
                        out_dir: Path, max_turns: int) -> dict:
    """Run one condition; write final_text.txt, design_result.json, run_meta.json
    (incl. stderr tail on failure); return the slim manifest row."""
    from agenticcre.agent import AgenticCREAgent  # lazy: heavy deps

    cond_dir = Path(out_dir) / cond.id
    cond_dir.mkdir(parents=True, exist_ok=True)
    meta = redact_condition(cond)
    meta["status"] = "ok"
    meta["run_meta_path"] = str(cond_dir / "run_meta.json")
    meta["final_text_path"] = None
    agent = None
    t0 = time.monotonic()
    try:
        agent = AgenticCREAgent(
            organism=organism, model=cond.model, verbose=False,
            log_dir=str(cond_dir), max_turns=max_turns,
            confirm_design_plan=False, clarify_at_start=False,
            use_harness=cond.use_harness, base_url=cond.base_url,
            auth_token=cond.auth_token, small_fast_model=cond.small_fast_model,
            role_agent_model=cond.role_agent_model,
        )
        result = await agent.run_once(goal)
        (cond_dir / "final_text.txt").write_text(agent.final_text or "")
        (cond_dir / "design_result.json").write_text(
            json.dumps(result.to_dict(), indent=2, default=str))
        meta["final_text_path"] = str(cond_dir / "final_text.txt")
        meta["num_turns"] = result.metadata.get("num_turns")
        meta["total_cost_usd"] = result.metadata.get("total_cost_usd")
        meta["n_tool_calls"] = len(result.tool_calls)
    except Exception as exc:  # one bad cell never aborts the matrix
        meta["status"] = "error"
        meta["error"] = f"{type(exc).__name__}: {exc}"
        (cond_dir / "error.txt").write_text(traceback.format_exc())
    finally:
        meta["wall_seconds"] = round(time.monotonic() - t0, 1)
        # Full per-condition record (with stderr tail) -> run_meta.json.
        full = dict(meta)
        if agent is not None and getattr(agent, "_stderr_lines", None):
            full["stderr_tail"] = "".join(agent._stderr_lines[-STDERR_TAIL_LINES:])
        (cond_dir / "run_meta.json").write_text(json.dumps(full, indent=2, default=str))
    # Manifest row = slim subset (no stderr_tail, no token).
    return {k: meta[k] for k in _MANIFEST_KEYS if k in meta}


async def run_all(conditions, goal, organism, out_dir, max_turns):
    rows = []
    for cond in conditions:
        print(f"[run] {cond.id} (model={cond.model}, harness={cond.use_harness})")
        rows.append(await run_condition(cond, goal, organism, out_dir, max_turns))
    write_manifest(Path(out_dir), rows)
    return rows


def main(argv=None):
    p = argparse.ArgumentParser(description="No-harness baseline matrix runner")
    p.add_argument("--task", required=True, help="design prompt, or @path/to/file")
    p.add_argument("--organism", default="zebrafish")
    p.add_argument("--models", default="claude-opus-4-8",
                   help="comma-separated registry keys: " + ",".join(MODEL_REGISTRY))
    p.add_argument("--harness", default="on,off", help="comma list of on|off")
    p.add_argument("--out", required=True)
    p.add_argument("--proxy-url", default=os.environ.get("ANTHROPIC_BASE_URL"))
    p.add_argument("--proxy-token", default=os.environ.get("ANTHROPIC_AUTH_TOKEN"))
    p.add_argument("--max-turns", type=int, default=50)
    p.add_argument("--dry-run", action="store_true",
                   help="build matrix + write a 'planned' manifest; run no agents")
    args = p.parse_args(argv)

    # Capture proxy config from args (defaults to env), THEN scrub proxy keys from
    # the parent env so Claude-native conditions cannot inherit an exported
    # ANTHROPIC_BASE_URL. Non-Claude conditions re-inject via the agent's params.
    proxy_url, proxy_token = args.proxy_url, args.proxy_token
    scrub_proxy_env(os.environ)

    goal = args.task
    if goal.startswith("@"):
        goal = Path(goal[1:]).read_text()
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    harness_modes = [h.strip().lower() == "on"
                     for h in args.harness.split(",") if h.strip()]
    conditions, skips = build_conditions(models, harness_modes, proxy_url, proxy_token)
    for s in skips:
        print(s)

    if args.dry_run:
        rows = []
        for c in conditions:
            r = redact_condition(c)
            r["status"] = "planned"
            rows.append({k: r[k] for k in _MANIFEST_KEYS if k in r})
            print(f"[dry-run] {c.id} model={c.model} harness={c.use_harness} "
                  f"base_url={c.base_url or '-'}")
        write_manifest(Path(args.out), rows)
        return

    asyncio.run(run_all(conditions, goal, args.organism, args.out, args.max_turns))


if __name__ == "__main__":
    main()
```

Then create `scripts/no-harness-benchmark/README.md`:

```markdown
# No-Harness Baseline Matrix Runner

Runs `{harness on/off} × {model}` over one fixed design task and writes
comparable per-condition artifacts. No scoring (see the spec for the
separate eval). Design:
`docs/superpowers/specs/2026-06-02-no-harness-baseline-design.md`.

## Env
```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-no-harness-baseline
source scripts/activate_grelu.sh   # module + conda + PYTHONPATH shadow (this worktree's src)
```
Pass the proxy config via CLI args (preferred) so it is applied only to
non-Claude conditions. The runner **scrubs** `ANTHROPIC_BASE_URL` /
`ANTHROPIC_AUTH_TOKEN` / `ANTHROPIC_SMALL_FAST_MODEL` / `ANTHROPIC_MODEL` from
its own environment at startup, so a Claude-native condition can never
accidentally route through the proxy even if you have those vars exported.

## Run
```bash
# Claude harness on/off only (v1 validated path):
python scripts/no-harness-benchmark/run_matrix.py \
  --task "Design an enhancer specific to myotome at 16hpf in zebrafish." \
  --models claude-opus-4-8 --harness on,off --out results/no-harness/run1

# Add baseline-only non-Claude arms (harness-on for non-Opus is auto-skipped;
# non-Claude requires --proxy-url/--proxy-token):
python scripts/no-harness-benchmark/run_matrix.py \
  --task @my_task.txt --models claude-opus-4-8,gpt-5,gemini-2.5-pro \
  --harness on,off --out results/no-harness/run2 \
  --proxy-url http://sam.clusternet:8000 --proxy-token sk-anything

# Inspect the matrix without running (writes a 'planned' manifest):
python scripts/no-harness-benchmark/run_matrix.py --task "..." \
  --models claude-opus-4-8,gpt-5 --harness on,off --out /tmp/x --dry-run \
  --proxy-url http://sam.clusternet:8000 --proxy-token sk-anything
```

Artifacts per condition: `<out>/<id>/{final_text.txt, design_result.json,
run_meta.json, error.txt?}` + session log dir; index in
`<out>/manifest.{json,csv}`. The manifest rows and `run_meta.json` never contain
the auth token (only `auth_token_present`); the stderr tail (on failure) lives in
`run_meta.json`, not the manifest.

Rules enforced by the runner:
- harness-on is allowed only for `claude-opus-4-8` (the production Opus harness);
  any other model + harness-on is skipped and logged.
- non-Claude models require proxy config, else they are skipped and logged.

Available registry keys: `claude-opus-4-8`, `gpt-5`, `gemini-2.5-pro`, `qwen`.
```

- [ ] **Step 4: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_no_harness_runner.py -q`
Expected: PASS. Also verify the CLI dry-run end-to-end:
Run: `python scripts/no-harness-benchmark/run_matrix.py --task "t" --models claude-opus-4-8,gpt-5 --harness on,off --out /tmp/nh --dry-run --proxy-url http://sam.clusternet:8000 --proxy-token sk-anything`
Expected: prints one `SKIP gpt-5 harness-on` line and 3 `[dry-run]` condition lines (claude on/off, gpt-5 baseline); `/tmp/nh/manifest.json` exists with 3 `status: planned` rows and no token string.

- [ ] **Step 5: Commit**

```bash
git add scripts/no-harness-benchmark/run_matrix.py scripts/no-harness-benchmark/README.md tests/unit/test_no_harness_runner.py
git commit -m "feat(runner): run loop + artifacts + manifest + CLI + README"
```

---

## Integration & Smoke (Task 9 — after Tracks 1–3 merged)

> GPU + proxy required. **Not in CI** — run as a SLURM job on a GPU node with `AGENTICCRE_EXECUTION_MODE=direct` (the MCP server already runs on the node). See CLAUDE.md SLURM gotchas. `AGENTICCRE_SLURM_OUTPUT_DIR` must be a shared NFS path.

### Task 9: End-to-end smoke

All commands below assume the **Execution Preamble** has been run in the shell (`cd` into this worktree + `source scripts/activate_grelu.sh`).

- [ ] **Step 1: Full unit suite is green**

Run: `TEST_MODE=fast pytest tests/unit -q`
Expected: PASS (no regressions; new files green).

- [ ] **Step 2: Claude harness-off smoke (proves base-LLM-with-tools path)**

Run (on a GPU node):
```bash
AGENTICCRE_EXECUTION_MODE=direct \
python scripts/no-harness-benchmark/run_matrix.py \
  --task "Design an enhancer specific to myotome at 16hpf in zebrafish." \
  --models claude-opus-4-8 --harness off --out results/no-harness/smoke
```
Expected: `manifest.json` row `status: ok` with `n_tool_calls >= 1`; `design_result.json` `tool_calls` shows ≥1 MCP tool; `final_text.txt` non-empty; `run_meta.json` present.

- [ ] **Step 3: Claude harness-on smoke (regression)**

Run: same as Step 2 with `--harness on`.
Expected: `status: ok`; sub-agent (`Task`) calls present in the session log; master report assembled.

- [ ] **Step 4: Per-provider tool-fidelity gate (gpt-5, then gemini-2.5-pro, then qwen)**

Use a **deterministic** task that names a fixed cell type/timepoint and supplies an exact 200 bp sequence to predict — so success depends on tool-call *translation*, not on the model inventing a sequence. Save as `scripts/no-harness-benchmark/smoke_task.txt`:

```
You are doing a tool-plumbing check. Do exactly two things and report the raw results:
1. List the available zebrafish cell types and confirm "myotome" at 16hpf is present (a discovery/list tool).
2. Predict the activity of this exact 200 bp candidate sequence in myotome at 16hpf (a prediction tool):
GGTACCATGCAAGCTTGGCTCCAGTGAATTCGAGCTCGGTACCCGGGGATCCTCTAGAGTCGACCTGCAGGCATGCAAGCTTGGCACTGGCCGTCGTTTTACAACGTCGTGACTGGGAAAACCCTGGCGTTACCCAACTTAATCGCCTTGCAGCACATCCCCCTTTCGCCAGCTGGCGTAATAGCGAAGAGGCCCGCACC
Make reasonable assumptions and state them. Do not ask clarifying questions.
```
Run (one provider at a time):
```bash
python scripts/no-harness-benchmark/run_matrix.py \
  --task @scripts/no-harness-benchmark/smoke_task.txt \
  --models gpt-5 --harness off --out results/no-harness/smoke-gpt5 \
  --proxy-url http://sam.clusternet:8000 --proxy-token sk-anything
```
Expected (PASS gate): `status: ok`; `design_result.json` `tool_calls` contains **(a)** a `discovery` call (`mcp__discovery__*` — celltype list/filter) **and (b)** a `prediction` call (`mcp__prediction__*`) whose `tool_input` carries the 200 bp sequence, both with non-error outputs. This proves the proxy faithfully translates `tool_use`/`tool_result` blocks for that provider. Only after this passes is the provider trusted for real runs. Repeat for `gemini-2.5-pro` and `qwen`.

- [ ] **Step 5: Commit any fixes + record SLURM efficiency**

Per CLAUDE.md: after the SLURM smoke job, run `seff <jobid>` and record CPU/mem/walltime in the `slurm-resources.md` memory file. Commit any integration fixes:
```bash
git add -A && git commit -m "test(baseline): GPU/proxy smoke verification + fixes"
```

---

## Self-Review (completed during planning; revised after the 2026-06-02 plan review)

- **Spec coverage:** §5.1 toggle+tools → Task 2; §5.1 role-agent confound → Task 4 (+ runner `harness_on_supported` skip, Task 7); §5.2 baseline prompt → Task 1; §5.3 runner/registry/redaction/skip/`run_meta` → Tasks 7–8; §5.4 stderr/final_text/run() parity → Tasks 5–6; §8 proxy-env isolation → `scrub_proxy_env` (Tasks 7–8); §9 unit tests → Tasks 1–8, smoke → Task 9. All sections mapped.
- **Type consistency:** `Condition` fields (`model`, `model_name`, `use_harness`, `base_url`, `auth_token`, `small_fast_model`, `role_agent_model`, `id`, `label`) are consistent across Tasks 7–8 and the tests. `HARNESS_TOOLS`/`BASELINE_TOOLS` match between `agent.py` and `test_no_harness_toggle.py`. `run_once`/`final_text`/`role_agent_model`/`scrub_proxy_env`/`harness_on_supported` names match across tasks and tests. Manifest rows use `_MANIFEST_KEYS`; `run_meta.json` is the superset (adds `stderr_tail`).
- **Placeholders:** none — every code/test step shows full content.
- **Dependencies / parallelism (corrected):** **Task 1 is a serial prerequisite** (Track 2 imports `get_baseline_prompt_for_sdk`). After it lands, Track 2 (`agent.py`) and Track 3 (`scripts/` + own test file) are file-disjoint and run concurrently; Track 2 is internally ordered. Integration (Task 9) follows.
- **Review fixes folded in (2026-06-02):** Track-1 prerequisite (dependency #1); `scrub_proxy_env` prevents proxy leak into Claude-native runs (#2); per-condition `run_meta.json` + stderr tail (#3); `harness_on_supported` flag covers Sonnet + non-Claude harness-on (#4); non-Claude-requires-proxy guard + qwen small-fast-model set (#5); Execution Preamble with PYTHONPATH-shadow sanity check on every command (#6); `sys.modules` insertion before `exec_module`, `--repeats` removed from spec, dry-run writes a manifest, deterministic smoke task with explicit required tool families, fixed `_build` comment (polish).
