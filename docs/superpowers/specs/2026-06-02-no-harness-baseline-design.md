# No-Harness Baseline Mode + Cross-Provider Routing — Design Spec

- **Date:** 2026-06-02
- **Branch / worktree:** `no-harness-baseline` @ `agenticCRE-no-harness-baseline`
- **Status:** Revised per 2026-06-02 review (GPT-5.5 pro); pending user sign-off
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
| `role_agent_model` | `str \| None` | `None` | When set, overrides the hardcoded `model="opus"` on **every** role agent (harness-on arm). Fixes the cross-provider confound below; in v1 only Claude harness-on is exercised, so this stays `None` for Claude and the runner forbids harness-on×non-Claude until it is wired + smoke-tested. |

`_build_options()` branch logic:

```python
if self.use_harness:
    orchestrator_prompt = get_orchestrator_prompt_for_sdk(
        self.organism,
        confirm_design_plan=self.confirm_design_plan,
        clarify_at_start=self.clarify_at_start,
    )
    role_agents = get_all_agents(self.organism)
    if self.role_agent_model:                      # cross-provider: retarget sub-agents
        for ad in role_agents.values():
            ad.model = self.role_agent_model
    allowed_tools = HARNESS_TOOLS                  # includes "Task" + mcp__synthesis__*
else:
    orchestrator_prompt = get_baseline_prompt_for_sdk(self.organism)
    role_agents = {}                               # no sub-agents
    allowed_tools = BASELINE_TOOLS                 # NO "Task", NO synthesis, NO AskUserQuestion
```

where the two explicit lists are:

```python
HARNESS_TOOLS = [
    "Task", "AskUserQuestion", "Read",
    "mcp__prediction__*", "mcp__optimization__*", "mcp__analysis__*",
    "mcp__discovery__*", "mcp__synthesis__*", "mcp__mammalian__*",
]   # == today's list, unchanged

BASELINE_TOOLS = [
    "Read",
    "mcp__prediction__*", "mcp__optimization__*", "mcp__analysis__*",
    "mcp__discovery__*", "mcp__mammalian__*",
]   # core scientific tools only — no Task, no synthesis (report/verify/record_step), no AskUserQuestion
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

**`allowed_tools` for the baseline arm:** keep `Read` + the four core scientific
MCP globs (`prediction`, `optimization`, `analysis`, `discovery`) + `mammalian`.
**Drop three** things that would leak harness/orchestration into the "baseline":
- **`Task`** — no sub-agents to dispatch to.
- **`mcp__synthesis__*`** — that server exposes `report_subagent`,
  `verification_subagent`, and `record_step` (`synthesis_server.py:317/524/646`),
  which are scaffold/reporting tools, not core science. Keeping them would make
  the "no-harness" arm able to invoke harness machinery.
- **`AskUserQuestion`** — not inert: in one-shot `query()` mode the model can
  still *call* it, burning a turn and getting an empty answer. Removing it (plus
  the prompt sentence in §5.2) keeps the baseline non-interactive and clean.

**Cross-provider harness-on handling (the model-routing confound).** The three
role agents hardcode `model="opus"` (`sdk_agents.py:346/571/849`). With
`base_url`→proxy and `model="openai/gpt-5"`, the orchestrator runs on GPT-5 but
the sub-agents would request `opus`, which the proxy does not serve — silently
breaking the `harness-on × non-Claude` cells. Resolution:
- **v1:** the runner **forbids and logs** (never silently drops) any
  `harness-on × non-Claude` condition. Claude harness-on is the only validated
  harness-on arm.
- **Forward path:** `role_agent_model` retargets every role agent to the
  condition's model; enabling a non-Claude harness-on condition requires setting
  it *and* passing the per-provider smoke gate (§9).

### 5.2 Fair-minimal baseline prompt (`src/agenticcre/sdk_agents.py`)

New function `get_baseline_prompt_for_sdk(organism: str) -> str`, colocated with
`get_orchestrator_prompt_for_sdk` for discoverability. It contains **only**:
- one sentence on the task (design a cis-regulatory DNA sequence for the target
  cell type / organism),
- **organism facts composed from the structured `ORGANISM_CONTEXT[organism]`
  fields** (`name`, `genome`, `model`, `timepoints`, `cell_types_example`) — **not**
  the free-form `["context"]` prose block. This is *basic organism priming*,
  deliberately matched across arms so the gap is not a trivial "the baseline
  didn't even know the organism" artifact. **Why structured fields, not the prose
  block** (found by the 2026-06-02 implementation review): for `human`/`mouse` the
  `["context"]` prose embeds the **Census clarification gate** (`AskUserQuestion`
  mandate, `ToolSearch`, "Apply this gate", `coverage_summary`/`stage_breakdown`) —
  i.e. orchestration. Interpolating it whole made the human baseline 5430 chars
  that *leaked the gate while also saying "do not ask clarifying questions"* (a
  self-contradiction; zebrafish was clean at 1241). The structured fields are pure
  facts and uniform across organisms, so the baseline is leak-free everywhere. It
  is **not** the curated design priors — see the exclusion of
  `REGULATORY_DESIGN_KNOWLEDGE` below and the claim framing in §6.
- a note that prediction / optimization / analysis / discovery MCP tools are
  available and the model should use them as it sees fit,
- **one operational sentence:** *"This is a non-interactive benchmark run; do not
  ask clarifying questions — make reasonable assumptions and state them
  explicitly."* (Pairs with dropping `AskUserQuestion` from the allow-list.)
- an instruction to output the designed sequence(s) and a short rationale.

It deliberately **excludes**: `CLARIFICATION_AT_START`, `AMBIGUITY_TRIGGERS`,
`DESIGN_PLAN_CONFIRMATION`, sub-agent/`Task` delegation guidance,
`MASTER_REPORT_ASSEMBLY`, `TIERED_REASONING_REQUIREMENTS`, `REASONING_PATTERNS`,
`OUTPUT_QUALITY_REQUIREMENTS`, `DEVIATION_GUARDRAILS`,
`ERROR_RECOVERY_PHILOSOPHY`, `TRANSPARENCY_REQUIREMENTS`, and — per the §6
claim decision — `REGULATORY_DESIGN_KNOWLEDGE` (the curated design priors:
objective-function rationale, 200 bp / 524 kb conventions, seed strategy).

Because the baseline prompt omits the gate blocks entirely, `confirm_design_plan`
/ `clarify_at_start` are **no-ops in harness-off mode** — documented in the
docstring.

### 5.3 Matrix runner (`scripts/no-harness-benchmark/run_matrix.py`)

A standalone script (not a core CLI subcommand — keeps paper-eval tooling out of
the shipped CLI surface, per the "would this go in Methods?" principle). Owns:

- A `Condition` dataclass: `{id, use_harness, model, base_url, auth_token,
  small_fast_model, role_agent_model, label}`.
- A small **model registry** mapping friendly names → provider config, e.g.
  `claude-opus-4-8` → native (no `base_url`); `gpt-5` →
  `(model="openai/gpt-5", base_url=<from --proxy-url or $ANTHROPIC_BASE_URL>,
  small_fast_model="openai/gpt-4o-mini")`. **Secrets are never hardcoded** in the
  registry: `base_url` and `auth_token` come from `--proxy-url` / `--proxy-token`
  CLI args or `$ANTHROPIC_BASE_URL` / `$ANTHROPIC_AUTH_TOKEN`.
- A loop building the cartesian product `{harness on, off} × {selected models}`,
  with two **logged** skips (no silent drops, per §5.1): (a) `harness-on` for any
  model whose registry entry is not `harness_on_supported` — true only for the
  production Opus harness, since the role agents hardcode `model="opus"` (this
  generalizes the old "non-Claude" skip and also catches e.g. Sonnet harness-on);
  (b) any **non-Claude model when no proxy URL/token is available** (it would
  otherwise route a `openai/…`/`gemini/…` model at the native Anthropic endpoint).
- **Proxy-env isolation:** the runner reads proxy URL/token from CLI args
  (defaulting to env) and then **scrubs** `ANTHROPIC_BASE_URL` /
  `ANTHROPIC_AUTH_TOKEN` / `ANTHROPIC_SMALL_FAST_MODEL` / `ANTHROPIC_MODEL` from
  its own environment, so a Claude-native condition (`base_url=None`) can never
  inherit an exported proxy URL through the SDK's `{**os.environ, **options.env}`
  merge (the proxy serves no `claude-*` model — a leak would break/confound the
  Claude arm). Non-Claude conditions re-inject these via the agent's params.
- For each condition: instantiate an `AgenticCREAgent(use_harness=..., model=...,
  base_url=..., role_agent_model=..., confirm_design_plan=False,
  clarify_at_start=False, verbose=False, log_dir=<out>/<condition_id>)` **and
  drive it via the instance one-shot path** (not the `run()` staticmethod alone),
  so the runner can read both the `DesignResult` *and* the assembled final text
  (see §5.4). `run()` is also extended with the new params for parity.
- Artifacts per condition under `<out>/<condition_id>/`: the session log dir,
  `final_text.txt`, `design_result.json` (serialized `DesignResult`), and a
  `run_meta.json` — **redacted condition metadata only**: `auth_token` is never
  written; record `auth_token_present: true|false`. Plus wall-time, exit status,
  token/usage if the SDK `ResultMessage` exposes it, and the stderr tail on
  failure.
- A top-level `manifest.json` / `manifest.csv` indexing every condition →
  artifact paths + status, so a later (separate) scoring step has a clean
  comparable table.

CLI surface (argparse): `--task <prompt-or-file>`, `--organism`, `--models
claude-opus-4-8,gpt-5,...`, `--harness on,off`, `--out <dir>`,
`--proxy-url`, `--proxy-token` (defaulting to the `ANTHROPIC_BASE_URL` /
`ANTHROPIC_AUTH_TOKEN` env vars), `--max-turns`, and `--dry-run` (builds the
matrix and writes a `status:"planned"` manifest without running agents).
(N-of-repeats consistency is **out of scope** here — it belongs to the separate
eval spec.)

### 5.4 Supporting `agent.py` changes (surfaced by review)

- **Always attach `stderr`.** Change `_build_options()` from
  `stderr=self._handle_stderr if self.verbose else None` to
  `stderr=self._handle_stderr` unconditionally. `_handle_stderr` already gates
  *printing* on `self.verbose` (`agent.py:228–233`), so non-verbose batch runs
  still capture stderr lines for the `run_meta.json` failure tail without adding
  console noise.
- **Public final-text accessor.** `_final_text` is private and the `run()`
  staticmethod returns only a `DesignResult`. Add a read-only `final_text`
  property on `AgenticCREAgent` so the runner (driving the instance) can persist
  `final_text.txt` for both arms — including harness-off runs, where no master
  report exists.
- **`run()` param parity.** Thread `use_harness`, `base_url`, `auth_token`,
  `small_fast_model`, `role_agent_model` through the `run()` staticmethod
  (`agent.py:390`) as well as `__init__`, so the simple entry point stays usable
  for one-off baseline runs.

## 6. Key Decisions (resolved during brainstorming)

1. **Comparison axes:** harness on/off **and** cross-provider. v1 validates
   harness on/off on Claude; provider routing is plumbed but only Claude is
   smoke-tested in v1.
2. **Deliverable boundary:** capability **+** matrix runner. **No** scoring.
3. **Model matrix:** Claude Opus 4.8 native now; GPT-5.x / Gemini / Qwen via the
   `sam.clusternet:8000` proxy, enabled later behind a per-provider smoke test.
4. **Baseline prompt flavor:** **fair-minimal**, not "bare" — the baseline gets
   `ORGANISM_CONTEXT` (basic organism facts, matched to the harness arm) so the
   gap is never a trivial "didn't know the organism" artifact.
5. **Gap attribution (full-harness claim):** the baseline gets organism context
   + core tools but **no `REGULATORY_DESIGN_KNOWLEDGE`** (curated design priors)
   and **no orchestration**. The measured gap is therefore *"the full AgenticCRE
   harness — multi-agent orchestration **and** curated priors — beats a generic
   agent with the same tools."* This is the leanest, two-arm design. A future
   third arm (priors-matched, orchestration-stripped) would be needed only if the
   paper later wants to attribute value to *orchestration alone*; the baseline
   prompt builder is structured so that arm can be added without rework.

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
              ├─ allowed_tools = HARNESS_TOOLS | BASELINE_TOOLS (no Task/synthesis/AskUserQuestion)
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
- `_build_options(use_harness=False)` → `agents == {}`; `allowed_tools ==
  BASELINE_TOOLS` — i.e. `"Task"`, `"AskUserQuestion"`, and `"mcp__synthesis__*"`
  are **all absent**, while `Read` + the four core globs + `mcp__mammalian__*`
  are present; `system_prompt == get_baseline_prompt_for_sdk(organism)`.
- `_build_options(use_harness=True)` → unchanged from today (regression guard:
  `"Task"` and `"mcp__synthesis__*"` present, `agents` has 3 role agents).
- `get_baseline_prompt_for_sdk()` asserts **presence** of the organism-context
  block and the non-interactive sentence; **absence** of each harness marker
  string (CLARIFICATION_AT_START sentinel, "Available Sub-Agents",
  MASTER_REPORT_ASSEMBLY sentinel, **and a REGULATORY_DESIGN_KNOWLEDGE sentinel**
  e.g. "log_gap").
- **Role-agent retarget:** `_build_options(use_harness=True,
  role_agent_model="openai/gpt-5")` → every agent in `options.agents` has
  `model == "openai/gpt-5"`. With `role_agent_model=None` (default) the models
  stay `"opus"` (regression guard).
- **Runner guard:** building the matrix with a non-Claude model + `harness=on`
  yields **no** such condition and emits a logged skip line (assert the skip is
  recorded, not silently dropped).
- Provider env: `_build_options()` with `base_url`/`auth_token`/
  `small_fast_model` set → those keys present in `options.env`; absent when
  unset. `stderr` is attached on `options` regardless of `verbose`.
- **`run_meta.json` redaction:** serializer never emits an `auth_token` value;
  it emits `auth_token_present: bool`.
- Runner `--dry-run` builds the expected condition list and writes a manifest
  (mock agent).

**Smoke (GPU + proxy, run as SLURM job, not in CI):**
- Claude harness-**off** run completes end-to-end and invokes ≥1 MCP tool
  (proves base-LLM-with-tools path works).
- Claude harness-**on** run still completes (regression).
- *Gate for enabling each non-Claude provider* (`gpt-5`, then `gemini`, then a
  `qwen`/`ollama` model), **harness-off**, with a **fixed low-risk task**: a
  prompt that should drive (a) one celltype list/filter discovery call (e.g.
  `mammalian_list_celltypes` / an atlas-search tool) **and** (b) one simple
  prediction or analysis call. Pass = both tool calls round-trip through the
  proxy with well-formed args and results. This verifies tool-call *translation
  fidelity* — not just "≥1 tool" — before any of that provider's runs are
  trusted.

## 10. File-Change Summary

| File | Change |
|------|--------|
| `src/agenticcre/agent.py` | `__init__` + `run()` gain `use_harness`, `base_url`, `auth_token`, `small_fast_model`, `role_agent_model`; `_build_options()` harness branch (explicit `HARNESS_TOOLS`/`BASELINE_TOOLS`, role-agent retarget) + env injection; `stderr` attached unconditionally; new read-only `final_text` property. |
| `src/agenticcre/sdk_agents.py` | New `get_baseline_prompt_for_sdk(organism)` (organism context + non-interactive sentence; excludes curated priors). |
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
- **Flag naming:** `use_harness` — **resolved, kept** (reads unambiguously at
  call sites; confirmed in the 2026-06-02 review).
- **"pro"/reasoning models** (e.g. an `o3`/`gpt-5-pro`-class endpoint) may have
  different tool-calling behavior through the proxy; treat as a separate enable
  step if needed.

> **Revision note (2026-06-02):** this spec incorporates an external review
> (GPT-5.5 pro). All claims were re-verified against `main` @ `60d19a9`. Changes:
> baseline tool allow-list tightened (drop `Task`, `mcp__synthesis__*`,
> `AskUserQuestion`); cross-provider harness-on confound documented + guarded
> (`role_agent_model` override; v1 forbids harness-on×non-Claude); auth-token
> redaction in artifacts; unconditional `stderr` capture; `run()` param parity +
> public `final_text`; concrete provider smoke test; gap-attribution decision
> recorded (§6.5, full-harness claim).

## 12. Isolation

All implementation lives on branch `no-harness-baseline` (worktree
`agenticCRE-no-harness-baseline`), per the project worktree convention. This
spec is committed on that branch and will reach `main` via the feature PR.
