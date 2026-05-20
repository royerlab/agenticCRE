# E2E Validation Plan for AgenticCREAgent

## Context

The AgenticCREAgent was migrated to Claude Agent SDK in March 2026 (PR #26). It has 4 MCP servers wrapping 39 tools, 3 specialist subagents, and reasoning hooks. All unit tests pass with mocks, but **the integrated pipeline has never been tested on real hardware**. The existing E2E test (`tests/e2e/test_muscle_enhancer.py`) still uses the legacy `AgenticCREClient`.

**Goal**: Validate the full pipeline end-to-end on a GPU node, fix any issues, and establish a repeatable E2E test for the new agent.

**Worktree**: `agenticCRE-test-agent` (branch: `manual-run`, rebased onto main 2026-03-17)

## Pre-flight Checks (confirmed 2026-03-17)

- [x] `claude-agent-sdk` v0.1.45 installed in gReLu env
- [x] SDK imports (`ClaudeAgentOptions`, `query`, etc.) work
- [x] `demo_sdk_agent.py` already has 4-level test structure
- [x] Branch is 0 behind main (freshly rebased)
- [x] `agent.py` updated: `run()` now uses `ClaudeSDKClient` (bidirectional) instead of `query()` so hook callbacks work correctly via IPC

## Architecture Summary

```
Claude prompt
    ↓
AgenticCREAgent.run()
    ↓
ClaudeSDKClient (spawns Claude CLI subprocess)
    ↓
ClaudeAgentOptions
    ├── 4 MCP servers (stdio subprocesses)
    │   ├── prediction  (5 tools: decima/coda predict + lookups)
    │   ├── optimization (10 tools: ISM, FastSeqProp, Ledidi, CODA)
    │   ├── analysis    (12 tools: motif, polygraph, tfmodisco)
    │   └── discovery   (12 tools: atlas, ATAC, DE, promoter)
    ├── 3 specialist subagents (design / analysis / validation)
    └── hooks (ReasoningCaptureHooks → FileLoggingHooks)
            ↓
    SLURM routing (optimization_server → slurm_wrapper → sbatch)
            ↓
    GPU model inference (DanioDecima checkpoint)
            ↓
DesignResult (designed_sequence, scores, reasoning trace)
```

## Phase 1: Pre-flight Validation (login node, no GPU)

**Step 1.1** — Verify all imports and MCP config building:

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-test-agent
module load anaconda && module load data.science && conda activate gReLu
pip install -e .
python -c "from agenticcre.agent import AgenticCREAgent; a = AgenticCREAgent(); opts = a._build_options('test'); print('MCP servers:', list(opts.mcp_servers.keys())); print('Specialists:', list(opts.agents.keys()))"
```

Expected output:
```
MCP servers: ['prediction', 'optimization', 'analysis', 'discovery']
Specialists: ['design-specialist', 'analysis-specialist', 'validation-specialist']
```

**Step 1.2** — Verify MCP servers start as stdio subprocesses:

```bash
# Each should start without error and wait on stdin (Ctrl+C to exit)
timeout 5 python -m agenticcre.mcp.server_runner prediction || echo "server started OK (timeout expected)"
timeout 5 python -m agenticcre.mcp.server_runner optimization || echo "server started OK (timeout expected)"
```

**Step 1.3** — Verify Claude CLI is available:

```bash
claude --version
# Or check known HPC locations:
ls ~/claude-code/bin/claude
ls /hpc/mydata/yang-joon.kim/claude-code/bin/claude
```

**Likely failure modes at this phase**:
- Import errors in MCP servers (torch not available on login node — GPU tools should lazy-import)
- `server_runner.py` subprocess crashes immediately
- Claude CLI not on PATH (agent.py has fallback to `/hpc/mydata/yang-joon.kim/claude-code/bin/claude`)

---

## Phase 2: Simple Query Test (login node, API key only)

Run `demo_sdk_agent.py` — Tests 0, 1, and 2 don't need GPU:

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-test-agent
python scripts/e2e-tests/demo_sdk_agent.py
```

**Expected results**:
- Test 0 (CLI health): PASS
- Test 1 (construction): PASS
- Test 2 (simple query — `decima_list_celltypes`): PASS — returns ~304 cell types
- Test 3 (design workflow): SKIP (no GPU)

**Likely failure modes**:
- `CLAUDECODE` env var inherited from parent Claude Code session causes "nested session" crash
  - Fix: already handled in `agent.py` (`env={"CLAUDECODE": ""}`)
- MCP server subprocess crashes on import
  - Debug: run `python -m agenticcre.mcp.server_runner prediction` manually
- Tool schema mismatch (Claude can't parse tool parameters)
  - Debug: check `schema_utils.py` tool descriptions
- Timeout (MCP server hangs before first response)
  - Fix: add startup timeout to `get_stdio_mcp_configs()`

---

## Phase 3: Full GPU Test (interactive GPU node)

**Step 3.1** — Get an interactive GPU node:

```bash
srun --partition=gpu --gres=gpu:1 --mem=32G --time=2:00:00 --pty bash
module load anaconda && module load data.science && conda activate gReLu
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-test-agent
```

**Step 3.2** — Run the full demo script (all 4 tests):

```bash
python scripts/e2e-tests/demo_sdk_agent.py
```

Test 3 uses `decima_optimize` with `max_iterations=10` — should take ~8-10 minutes.

**Step 3.3** — If Test 3 fails, isolate the GPU tool directly (bypass agent):

```python
# Confirm the tool itself works before blaming the agent
from agenticcre.sdk.tools.zebrafish_decima_tools import decima_optimize
result = decima_optimize(target_celltype="myotome", max_iterations=5)
print(result['best_sequence'][:50], result['best_score'])
```

**Likely failure modes at this phase**:

| Failure | Symptom | Fix |
|---------|---------|-----|
| SLURM routing on compute node | `sbatch` errors, timeout | Ensure `ExecutionRouter` detects compute node and runs directly |
| GPU memory contention | OOM when MCP subprocess + optimization both load model | Single-process isolation (verify `slurm_wrapper.py` routing) |
| SDK timeout | Agent loop times out before `decima_optimize` returns | Increase `max_turns` or MCP server timeout config |
| Result extraction missing | `DesignResult.designed_sequence` is None despite optimization | `_process_message()` may miss `ToolResultBlock` — verify SDK message flow |
| Genomepy cache corruption | File lock errors during genome fetch | Set `GENOMEPY_CACHE_DIR=$TMPDIR/genomepy_$SLURM_JOB_ID` |

---

## Phase 4: Update E2E Test File

**File**: `tests/e2e/test_muscle_enhancer.py`

Replace `AgenticCREClient` with `AgenticCREAgent`:

1. `test_list_celltypes_basic()` — `AgenticCREAgent.run()`, `max_turns=5`
2. `test_design_myotome_enhancer_16hpf()` — `AgenticCREAgent.run()`, `max_turns=15`, `max_iterations=10`
3. `test_design_with_validation()` — prompt that asks for motif analysis after design

Also check `tests/run_e2e_slurm.sh` for stale paths (was reorganized in PR #37).

---

## Phase 5: Fix Issues and PR Back to Main

After Phases 2-3 surface issues, fix them in this worktree and open a PR.

**Anticipated fixes**:
- `slurm_wrapper.py`: Add compute-node detection → skip sbatch, run directly
- `agent.py`: Ensure `ToolResultBlock` outputs are captured in `_process_message()`
- `mcp/server_runner.py`: Add startup health check / timeout
- `tests/e2e/test_muscle_enhancer.py`: Migrate to `AgenticCREAgent`
- `scripts/e2e-tests/demo_sdk_agent.py`: Fix stale path in docstring (`_archive/scripts-2026-05/demo_sdk_agent.py` → `scripts/e2e-tests/demo_sdk_agent.py`)

---

## Files to Modify

| File | Change |
|------|--------|
| `tests/e2e/test_muscle_enhancer.py` | Replace `AgenticCREClient` → `AgenticCREAgent` |
| `tests/run_e2e_slurm.sh` | Update paths if needed |
| `scripts/e2e-tests/demo_sdk_agent.py` | Fix issues found during testing |
| `src/agenticcre/agent.py` | Fix result extraction if tool outputs not captured |
| `src/agenticcre/mcp/slurm_wrapper.py` | Fix compute-node detection if needed |

---

## Success Criteria

All 4 tests in `demo_sdk_agent.py` pass on a GPU node:

| Test | Expected |
|------|---------|
| 0. CLI health | PASS — `claude --version` returns version |
| 1. Construction | PASS — 4 MCP servers, 3 specialists, hooks wired |
| 2. Simple query | PASS — `decima_list_celltypes` returns ~304 cell types via MCP |
| 3. Design workflow | PASS — `DesignResult` with sequence, scores, reasoning trace |

Bonus: `pytest tests/e2e/ -v` with `TEST_MODE=full` passes on GPU node.

---

## Execution Order

1. **Phase 1 + 2** — login node, can do now
2. **Phase 3** — GPU node via `srun`
3. **Phase 4** — after confirming what works/breaks
4. **Phase 5** — iteratively as issues surface → PR to main
