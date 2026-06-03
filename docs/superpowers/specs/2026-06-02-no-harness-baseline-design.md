# No-Harness Baseline Mode + Cross-Provider Routing — Design Spec

- **Date:** 2026-06-02
- **Branch / worktree:** `no-harness-baseline` @ `agenticCRE-no-harness-baseline`
- **Status:** Draft for review
- **Author:** AgenticCRE session "no-harness-test"

---

## 1. Motivation

For the NeurIPS 2026 paper we need a **baseline** that isolates the scientific
value contributed by the AgenticCRE *harness* — the specialist sub-agents
(biologist / ai-ml-scientist / comp-biologist) plus the decision-tree
scaffolding (clarification gate, objective tables, tiered-reasoning rules,
master-report assembly, deviation guardrails, …). The baseline is a **base LLM
given the same MCP tool registry but none of that scaffolding**. It is required
for the planned `2a` and `2b` comparisons.

A secondary requirement: be able to run the *same* agent on **non-Anthropic
models** (OpenAI GPT-5.x, Google Gemini, Qwen/local) so the comparison can span
providers, not just Claude. The HPC already runs an Anthropic-Messages-API
compatible proxy at `http://sam.clusternet:8000` that fronts those models, which
makes this an **env-level** change rather than a code rewrite.

## 2. Goals / Non-Goals

**Goals**
1. A **harness on/off toggle** on `AgenticCREAgent`. Off = fair-minimal system
   prompt, **no** sub-agents, MCP tool registry retained. (v1 validated on
   Claude.)
2. **Provider-routing plumbing** (env-level) so the agent can be pointed at the
   `sam.clusternet:8000` proxy and run `openai/gpt-5`, `gemini/...`,
   `ollama/...`. Built now because it is cheap; only Claude is *validated* in v1.
3. A **matrix runner** that executes `{harness on, harness off} × {model}` over a
   fixed task and dumps per-run artifacts in a comparable layout. No scoring.

**Non-Goals (explicitly out of scope for this spec)**
- The `2a`/`2b` **task set**, metrics, grading, or analysis. (Separate spec.)
- Reviving the legacy `src/agenticcre/llm/` provider abstraction or wiring
  native non-Anthropic SDKs. We route through the proxy via the existing Claude
  Agent SDK path instead.
- A "bare" baseline prompt variant. Decision: **fair-minimal only** (§6).
- Cross-provider tool-call-fidelity *validation* (smoke-tested per provider as a
  gate when each is first enabled; not a v1 deliverable beyond Claude).

## 3. Findings That Ground the Design

(Verified against `main` @ `60d19a9`, 2026-06-02.)

- **The harness is hard-wired.** `AgenticCREAgent._build_options()`
  (`src/agenticcre/agent.py:235`) always calls `get_all_agents(self.organism)`
  and passes `agents=role_agents`, and always builds the full orchestrator
  prompt via `get_orchestrator_prompt_for_sdk()`. The only existing toggles are
  `confirm_design_plan` and `clarify_at_start`, which flip *gates inside* the
  decision tree, not the harness itself. No `use_harness` / baseline / vanilla
  flag exists anywhere.
- **Provider routing is env-level.** The SDK subprocess transport builds
  `process_env = {**os.environ, **self._options.env, …}`
  (`claude_agent_sdk/_internal/transport/subprocess_cli.py:346`). So anything
  placed in `ClaudeAgentOptions.env` is merged over the inherited shell env. The
  agent already constructs `env = {"CLAUDECODE": ""}` and passes `env=env` plus
  `model=self.model` (`agent.py:285–318`). Injecting `ANTHROPIC_BASE_URL`,
  `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_SMALL_FAST_MODEL` there + setting `model`
  to a proxy name (e.g. `openai/gpt-5`) is sufficient to redirect the model
  backend with **no other code change**.
- **The tool registry is provider-independent.** MCP servers are launched as
  stdio subprocesses via `get_stdio_mcp_configs()`; their tool descriptions are
  identical regardless of which model the CLI talks to. So "base LLM + same
  tools" holds across providers by construction.
- **Confirmed proxy contract** (user-supplied): `export
  ANTHROPIC_BASE_URL=http://sam.clusternet:8000`, `export
  ANTHROPIC_AUTH_TOKEN=sk-anything`, `export ANTHROPIC_MODEL=openai/gpt-5`,
  optional `export ANTHROPIC_SMALL_FAST_MODEL=openai/gpt-4o-mini`. Catalog
  includes `openai/gpt-5*`, `gemini/gemini-2.5-pro*`, `ollama/qwen2.5-coder:*`,
  `ollama/llama3.3:70b`, etc.

## 4. Chosen Approach (Approach A)

**Minimal flags on `AgenticCREAgent` + a standalone matrix runner.** The two
ablation arms (harness on/off) share **all** execution code (query loop, message
parsing, `DesignResult` assembly); the only difference is the branch in
`_build_options()`. This is deliberate: for an ablation, maximizing shared code
guarantees the toggle is the *only* variable, avoiding the confound that a
separate `BaselineAgent` class (Approach B) would introduce. The full
`RunConfig`/registry abstraction (Approach C) is more than v1 needs; we borrow
only its lightweight `Condition` dataclass *inside the runner*.

Rejected alternatives:
- **B — separate `BaselineAgent` class:** duplicates ~hundreds of lines of
  query/parse/result plumbing and risks silent divergence between arms, which
  would confound the comparison. Rejected.
- **C — `RunConfig` threaded through the agent:** premature abstraction (YAGNI).
  Rejected for the agent; the runner keeps a minimal `Condition` dataclass.

## 5. Components

### 5.1 `AgenticCREAgent` changes (`src/agenticcre/agent.py`)

New constructor parameters (all backward-compatible defaults preserve today's
behavior):

| Param | Type | Default | Meaning |
|-------|------|---------|---------|
| `use_harness` | `bool` | `True` | `False` → fair-minimal prompt, no sub-agents, no decision-tree blocks. |
| `base_url` | `str \| None` | `None` | When set, injected as `ANTHROPIC_BASE_URL` (proxy endpoint). |
| `auth_token` | `str \| None` | `None` | When set, injected as `ANTHROPIC_AUTH_TOKEN`. |
| `small_fast_model` | `str \| None` | `None` | When set, injected as `ANTHROPIC_SMALL_FAST_MODEL` (needed so the CLI's background small-model calls resolve on the proxy). |

`_build_options()` branch logic:

```python
if self.use_harness:
    orchestrator_prompt = get_orchestrator_prompt_for_sdk(
        self.organism,
        confirm_design_plan=self.confirm_design_plan,
        clarify_at_start=self.clarify_at_start,
    )
    role_agents = get_all_agents(self.organism)
    allowed_tools = [HARNESS_TOOLS...]            # includes "Task"
else:
    orchestrator_prompt = get_baseline_prompt_for_sdk(self.organism)
    role_agents = {}                               # no sub-agents
    allowed_tools = [BASELINE_TOOLS...]            # NO "Task"
```

- `${SESSION_DIR}` interpolation still runs on `orchestrator_prompt` in both
  branches (the baseline prompt may reference it for any Read/Write paths, and
  interpolating an absent placeholder is a harmless no-op).
- Provider env injection (both branches):
  ```python
  env = {"CLAUDECODE": ""}
  if session_dir is not None:
      env["SESSION_DIR"] = str(session_dir)
  if self.base_url:
      env["ANTHROPIC_BASE_URL"] = self.base_url
  if self.auth_token:
      env["ANTHROPIC_AUTH_TOKEN"] = self.auth_token
  if self.small_fast_model:
      env["ANTHROPIC_SMALL_FAST_MODEL"] = self.small_fast_model
  ```
- `model=self.model` is passed through unchanged; for proxy runs the caller sets
  `model="openai/gpt-5"` etc.

**`allowed_tools` for the baseline arm:** keep `Read` + all `mcp__*__*` globs;
**drop `Task`** (no sub-agents to dispatch to). `AskUserQuestion` is *retained
in the allow-list* but the fair-minimal prompt does not mandate it; in
`query()` one-shot mode it returns empty anyway, so it is effectively inert
during batch runs.

### 5.2 Fair-minimal baseline prompt (`src/agenticcre/sdk_agents.py`)

New function `get_baseline_prompt_for_sdk(organism: str) -> str`, colocated with
`get_orchestrator_prompt_for_sdk` for discoverability. It contains **only**:
- one sentence on the task (design a cis-regulatory DNA sequence for the target
  cell type / organism),
- a one-line statement of the organism context (reuse `ORGANISM_CONTEXT[...]
  ["context"]` so domain *priming* is matched to the harness arm),
- a note that prediction / optimization / analysis / discovery MCP tools are
  available and the model should use them as it sees fit,
- an instruction to output the designed sequence(s) and a short rationale.

It deliberately **excludes**: `CLARIFICATION_AT_START`, `AMBIGUITY_TRIGGERS`,
`DESIGN_PLAN_CONFIRMATION`, sub-agent/`Task` delegation guidance,
`MASTER_REPORT_ASSEMBLY`, `TIERED_REASONING_REQUIREMENTS`, `REASONING_PATTERNS`,
`OUTPUT_QUALITY_REQUIREMENTS`, `DEVIATION_GUARDRAILS`,
`ERROR_RECOVERY_PHILOSOPHY`, `TRANSPARENCY_REQUIREMENTS`,
`REGULATORY_DESIGN_KNOWLEDGE`. (See §6 for why fair-minimal and not bare.)

Because the baseline prompt omits the gate blocks entirely, `confirm_design_plan`
/ `clarify_at_start` are **no-ops in harness-off mode** — documented in the
docstring.

### 5.3 Matrix runner (`scripts/no-harness-benchmark/run_matrix.py`)

A standalone script (not a core CLI subcommand — keeps paper-eval tooling out of
the shipped CLI surface, per the "would this go in Methods?" principle). Owns:

- A `Condition` dataclass: `{id, use_harness, model, base_url, auth_token,
  small_fast_model, label}`.
- A small **model registry** mapping friendly names → provider config, e.g.
  `claude-opus-4-8` → native (no base_url); `gpt-5` →
  `(model="openai/gpt-5", base_url=PROXY, auth_token="sk-anything",
  small_fast_model="openai/gpt-4o-mini")`.
- A loop building the cartesian product `{harness on, off} × {selected models}`.
- For each condition: instantiate `AgenticCREAgent(use_harness=..., model=...,
  base_url=..., …, confirm_design_plan=False, clarify_at_start=False,
  log_dir=<out>/<condition_id>)` and run the one-shot `query()` path
  (`AgenticCREAgent.design(...)` / the existing classmethod entry).
- Artifacts per condition under `<out>/<condition_id>/`: the session log dir,
  `final_text.txt`, `design_result.json` (serialized `DesignResult`), and a
  `run_meta.json` (condition fields, wall-time, exit status, token/usage if the
  SDK `ResultMessage` exposes it, stderr tail on failure).
- A top-level `manifest.json` / `manifest.csv` indexing every condition →
  artifact paths + status, so a later (separate) scoring step has a clean
  comparable table.

CLI surface (argparse): `--task <prompt-or-file>`, `--organism`, `--models
claude-opus-4-8,gpt-5,...`, `--harness on,off`, `--out <dir>`,
`--max-turns`, `--dry-run` (mock mode for plumbing tests), `--repeats N`
(optional, for later N-of-5 consistency).

## 6. Key Decisions (resolved during brainstorming)

1. **Comparison axes:** harness on/off **and** cross-provider. v1 validates
   harness on/off on Claude; provider routing is plumbed but only Claude is
   smoke-tested in v1.
2. **Deliverable boundary:** capability **+** matrix runner. **No** scoring.
3. **Model matrix:** Claude Opus 4.8 native now; GPT-5.x / Gemini / Qwen via the
   `sam.clusternet:8000` proxy, enabled later behind a per-provider smoke test.
4. **Baseline prompt flavor:** **fair-minimal** (matched domain priming, zero
   orchestration) — supports the cleanest "the scaffolding adds X" claim and
   avoids conflating domain priming with orchestration the way a "bare" prompt
   would.

## 7. Data Flow

```
run_matrix.py
  └─ for Condition in {harness∈{on,off}} × {model∈registry}:
       AgenticCREAgent(use_harness, model, base_url?, auth_token?, small_fast_model?,
                       confirm_design_plan=False, clarify_at_start=False,
                       log_dir=<out>/<cond.id>)
         └─ _build_options()  ── harness branch ──▶ ClaudeAgentOptions
              ├─ system_prompt = orchestrator | baseline
              ├─ agents        = role_agents | {}
              ├─ allowed_tools = with "Task" | without "Task"
              └─ env           = {CLAUDECODE, SESSION_DIR, [ANTHROPIC_BASE_URL,
                                  ANTHROPIC_AUTH_TOKEN, ANTHROPIC_SMALL_FAST_MODEL]}
         └─ query(prompt=task, options) ─▶ messages ─▶ DesignResult
       write <out>/<cond.id>/{final_text.txt, design_result.json, run_meta.json}
  └─ write <out>/manifest.{json,csv}
```

## 8. Error Handling

- **Proxy unreachable / model not on proxy:** CLI errors surface through the
  existing `stderr` capture (`_handle_stderr`). The runner catches the
  exception, records `status="error"` + stderr tail in `run_meta.json`, and
  **continues** to the next condition (one bad cell never aborts the matrix).
- **Harness-off + `query()` one-shot:** the baseline prompt mandates no gate, so
  there is no `AskUserQuestion` stall. Runner still sets
  `confirm_design_plan=False, clarify_at_start=False` defensively (no-ops in
  harness-off, required for the harness-on arm in one-shot mode).
- **Missing master report in harness-off:** expected — no role reports are
  written, so `_master_report` stays `None`. `DesignResult` still carries
  `final_text` + captured tool observations. Runner does not treat absent master
  report as failure when `use_harness=False`.
- **Per-condition isolation:** each condition gets its own `log_dir`, so
  artifacts never collide and a crash leaves prior conditions intact.

## 9. Testing

**Unit (TEST_MODE=fast, no GPU/network):**
- `_build_options(use_harness=False)` → `agents == {}`, `"Task" not in
  allowed_tools`, `system_prompt == get_baseline_prompt_for_sdk(organism)`.
- `_build_options(use_harness=True)` → unchanged from today (regression guard:
  `"Task" in allowed_tools`, `agents` has 3 role agents).
- `get_baseline_prompt_for_sdk()` asserts **absence** of each harness block
  marker string (CLARIFICATION_AT_START sentinel, "Available Sub-Agents",
  MASTER_REPORT_ASSEMBLY sentinel, …) and **presence** of organism context.
- Provider env: `_build_options()` with `base_url`/`auth_token`/
  `small_fast_model` set → those keys present in `options.env`; absent when
  unset.
- Runner `--dry-run` builds the expected condition list and writes a manifest
  (mock agent).

**Smoke (GPU + proxy, run as SLURM job, not in CI):**
- Claude harness-**off** run completes end-to-end and invokes ≥1 MCP tool
  (proves base-LLM-with-tools path works).
- Claude harness-**on** run still completes (regression).
- *Gate for enabling each non-Claude provider:* one `gpt-5` (then `gemini`, then
  `qwen`) harness-off run completes and successfully invokes ≥1 MCP tool through
  the proxy — verifies tool-call translation fidelity before any provider's runs
  are trusted.

## 10. File-Change Summary

| File | Change |
|------|--------|
| `src/agenticcre/agent.py` | `__init__` gains `use_harness`, `base_url`, `auth_token`, `small_fast_model`; `_build_options()` branch + env injection. |
| `src/agenticcre/sdk_agents.py` | New `get_baseline_prompt_for_sdk(organism)`. |
| `scripts/no-harness-benchmark/run_matrix.py` | New matrix runner + `Condition` dataclass + model registry. |
| `scripts/no-harness-benchmark/README.md` | How to run, proxy env, model names. |
| `tests/unit/test_no_harness_toggle.py` | Unit tests in §9. |
| `docs/.../this spec` | This file. |

## 11. Risks & Open Questions

- **Tool-call fidelity through the proxy** is the main cross-provider risk; a
  non-Claude model whose tool calls the proxy mangles would produce an *unfair*
  baseline (measuring the proxy, not the model). Mitigated by the per-provider
  smoke gate (§9). v1 does not depend on this since it validates Claude only.
- **Token/cost capture:** depends on whether the SDK `ResultMessage` exposes
  usage when routed through the proxy; runner records it if present, omits
  otherwise (not a blocker).
- **Flag naming:** `use_harness` chosen over `baseline`/`vanilla` for clarity at
  call sites (`use_harness=False` reads unambiguously). Open to change during
  plan review.
- **"pro"/reasoning models** (e.g. an `o3`/`gpt-5-pro`-class endpoint) may have
  different tool-calling behavior through the proxy; treat as a separate enable
  step if needed.

## 12. Isolation

All implementation lives on branch `no-harness-baseline` (worktree
`agenticCRE-no-harness-baseline`), per the project worktree convention. This
spec is committed on that branch and will reach `main` via the feature PR.
