# SLURM Job Offloading Implementation Plan

## Goal
Enable AgenticCRE CLI to run on login nodes while automatically offloading heavy compute (Decima model inference) to SLURM jobs on compute nodes. The orchestration agent monitors jobs and continues when complete.

## Architecture Overview

```
Login Node (Orchestration)          Compute Node (GPU)
┌─────────────────────────┐        ┌─────────────────────────┐
│  agenticcre design      │        │  SLURM Job              │
│  ├─ Claude API calls    │        │  ├─ Load Decima model   │
│  ├─ ExecutionRouter     │───────>│  ├─ Run optimization    │
│  │   └─ SLURMExecutor   │  sbatch│  └─ Write results.json  │
│  ├─ Poll for completion │<───────│                         │
│  └─ Display progress    │  sacct │                         │
└─────────────────────────┘        └─────────────────────────┘
```

## Files to Create

### 1. `src/agenticcre/sdk/environment.py` (NEW)
Environment detection for SLURM vs direct execution.
- `detect_node_type()` → LOGIN | COMPUTE | UNKNOWN
- `is_slurm_available()` → bool
- Detection methods: SLURM_JOB_ID env, hostname patterns, GPU availability

### 2. `src/agenticcre/sdk/execution.py` (NEW)
Execution routing layer.
- `ExecutionMode` enum: AUTO, SLURM, DIRECT
- `ExecutionRouter` class: routes tools to appropriate executor
- `SLURM_ELIGIBLE_TOOLS`: decima_optimize, decima_predict, multi_init_optimize, similarity_optimize
- `LOCAL_ONLY_TOOLS`: decima_list_celltypes, jaspar_scan, etc.

### 3. `src/agenticcre/sdk/slurm_executor.py` (NEW)
SLURM job submission and monitoring.
- `SLURMToolExecutor` class:
  - `execute(tool_name, tool_input)` → submits job, polls, returns result
  - `_submit_job()` → sbatch with tool-specific resources
  - `_check_status()` → squeue/sacct polling
  - `_wait_for_completion()` → blocking poll loop with status callback
  - `_read_results()` → parse output JSON
- `JobState` dataclass: tracks job_id, status, timestamps
- Tool-specific SLURM configs (GPU, memory, time limits)

### 4. `scripts/slurm_tool_runner.sh` (NEW)
Generic SLURM script that runs any tool.
- Arguments: `--tool NAME --input INPUT.json --output OUTPUT.json`
- Loads conda environment and CUDA modules
- Calls `handle_tool_call()` and writes JSON result

## Files to Modify

### 5. `src/agenticcre/sdk/client.py`
- Add `execution_mode`, `slurm_output_dir`, `slurm_poll_interval` params to `__init__`
- Create `ExecutionRouter` instance
- Replace `handle_tool_call()` with `self._execute_tool()` that routes through ExecutionRouter
- Wire status callback to hooks

### 6. `src/agenticcre/cli/display.py`
- Add `slurm_job_status`, `slurm_job_id`, `slurm_elapsed` state
- Add `set_slurm_status()` method
- Add `_render_slurm_panel()` for job status display

### 7. `src/agenticcre/cli/orchestrator.py`
- Wire `_on_slurm_status_update()` callback to display
- Format job status with elapsed time

### 8. `src/agenticcre/cli/main.py`
- Add `--execution` flag: auto | slurm | direct
- Add `--slurm-poll` flag for poll interval
- Pass to `AgenticCREClient`

## Tool-Specific SLURM Configs

| Tool | Partition | GPUs | Memory | Time |
|------|-----------|------|--------|------|
| decima_optimize | gpu | 1 | 32G | 2h |
| decima_predict | gpu | 1 | 16G | 30m |
| multi_init_optimize | gpu | 1 | 48G | 4h |
| similarity_optimize | gpu | 1 | 32G | 2h |

## Execution Flow

1. User runs: `agenticcre design "Design an eye enhancer at 24hpf"`
2. CLI detects login node → sets execution_mode=SLURM
3. Claude requests `decima_optimize` tool call
4. `ExecutionRouter.execute()` checks: tool is SLURM-eligible + on login node
5. `SLURMExecutor.execute()`:
   - Writes `input.json` with tool parameters
   - Submits `sbatch slurm_tool_runner.sh --tool decima_optimize --input input.json --output output.json`
   - Returns job_id immediately
   - Polls every 30s, updating display with status
   - On completion, reads `output.json` and returns to Claude
6. Claude sees normal tool result, continues conversation

## CLI Display During SLURM Job

```
╭─ Compute Job ────────────────────────────────────────────╮
│ 🔄 SLURM Job: 12345678                                   │
│ Status: running                                          │
│ Elapsed: 3m 45s                                          │
╰──────────────────────────────────────────────────────────╯
```

## Verification Steps

1. **Unit tests**: Test environment detection, execution routing logic
2. **Mock test**: Use `--dry-run` to verify tool routing without SLURM
3. **Integration test**: Submit actual SLURM job for `decima_list_celltypes` (fast)
4. **End-to-end test**: Run full design from login node, verify:
   - Job submitted to SLURM
   - Status updates shown in display
   - Results returned correctly
   - Designed sequence in output

## Implementation Order

1. Create `environment.py` - environment detection
2. Create `execution.py` - execution router
3. Create `slurm_executor.py` - SLURM job management
4. Create `slurm_tool_runner.sh` - job runner script
5. Modify `client.py` - integrate ExecutionRouter
6. Modify `display.py` - SLURM status panel
7. Modify `orchestrator.py` - status callback
8. Modify `main.py` - CLI flags
9. Write tests
