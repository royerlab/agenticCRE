# AgenticCRE Execution Model

How a design task is distributed across the login node and SLURM compute nodes.

## Overview

```
┌─────────────────────────────────────────────────────────────────┐
│  LOGIN NODE                                                     │
│                                                                 │
│  agenticcre stream "Design MHB enhancer with 3 seeds"          │
│       │                                                         │
│       ▼                                                         │
│  StreamingUI (Python process, asyncio event loop)              │
│       │                                                         │
│       ▼                                                         │
│  AgenticCREAgent ──► Claude API (cloud) ◄── thinking/planning  │
│       │                 returns tool calls                       │
│       │                                                         │
│       ▼                                                         │
│  6 MCP servers (in-process, same Python process)               │
│  ├── prediction_server  ── CPU tools → run HERE directly       │
│  ├── analysis_server    ── CPU tools → run HERE directly       │
│  ├── discovery_server   ── CPU tools → run HERE directly       │
│  ├── mammalian_server                                          │
│  ├── synthesis_server                                          │
│  └── optimization_server                                       │
│         │                                                       │
│         │  ExecutionRouter detects: "I'm on a login node"      │
│         │                                                       │
│         ├─ decima_list_celltypes → run HERE (CPU, fast)        │
│         │                                                       │
│         └─ decima_optimize_seeds → sbatch × N ──────────────► │
│                returns {run_id, csv_paths} IMMEDIATELY          │
│                (non-blocking asyncio.create_task)               │
│                                                                 │
│  StreamingUI background task polls csv_paths every 2s          │
│  (even while Claude is still thinking about the next step)     │
└─────────────────────────┬───────────────────────────────────────┘
                          │ sbatch (one per seed)
                          │
          ┌───────────────┼───────────────────────┐
          ▼               ▼               ▼
   ┌─────────────┐ ┌─────────────┐ ┌─────────────┐
   │ GPU NODE 1  │ │ GPU NODE 2  │ │ GPU NODE 3  │
   │ SLURM job   │ │ SLURM job   │ │ SLURM job   │
   │             │ │             │ │             │
   │ Loads Decima│ │ Loads Decima│ │ Loads Decima│
   │ Runs ISM    │ │ Runs ISM    │ │ Runs ISM    │
   │ Writes CSV  │ │ Writes CSV  │ │ Writes CSV  │
   │ each round  │ │ each round  │ │ each round  │
   └──────┬──────┘ └──────┬──────┘ └──────┬──────┘
          │               │               │
          └───────────────┴───────────────┘
                    shared NFS filesystem
                    (AGENTICCRE_SLURM_OUTPUT_DIR)
                          │
                          ▼
              Login node polls CSV files ──► updates ISM viewer
```

## Where Each Component Runs

| Component | Node | Why |
|-----------|------|-----|
| `AgenticCREAgent` / Claude API calls | Login node | Pure HTTPS — no GPU needed |
| `StreamingUI` / terminal display | Login node | UI process, asyncio event loop |
| 6 MCP servers | Login node (in-process) | Same Python process as the agent |
| CPU tools (`jaspar_scan`, `decima_list_celltypes`, motif analysis, DE analysis, …) | Login node | Fast, no GPU requirement |
| GPU tools (`decima_optimize`, `decima_predict`, …) | SLURM GPU node | Auto-submitted via `sbatch` |
| ISM CSV files | Shared NFS | Both login node (polling) and GPU nodes (writing) access the same path |

## Routing Logic (`ExecutionRouter`)

`ExecutionRouter` in `AUTO` mode makes the GPU-vs-local decision once at startup:

```python
# src/agenticcre/sdk/execution.py

# AUTO mode: use SLURM only on login nodes
return self._node_type == NodeType.LOGIN and self._slurm_available
```

Node type is detected by checking whether `SLURM_JOB_ID` is set in the environment:
- **Absent** → login node → GPU tools go to `sbatch`
- **Present** → inside a SLURM job → GPU tools run directly in-process

Override with the `AGENTICCRE_EXECUTION_MODE` environment variable:

| Value | Behaviour |
|-------|-----------|
| `slurm` (default) | Always submit to SLURM (errors if unavailable) |
| `auto` | SLURM on login nodes, direct on compute nodes |
| `direct` | Always run in-process (use when already on a GPU node) |

## Multi-Seed Non-Blocking Design

`decima_optimize_seeds` is split into two tools to keep the terminal UI live
during the long SLURM queue wait:

```
Agent calls decima_optimize_seeds(target, seeds=[…])
    │
    ▼
optimization_server fires asyncio.create_task() per seed
Returns {run_id, csv_paths} IMMEDIATELY (< 1 second)
    │
    ├─► StreamingUI receives csv_paths, creates ISMViewer per seed
    │   Background asyncio task polls all viewers every 2 s
    │
    └─► Agent continues reasoning (can call other tools while jobs queue)

… SLURM jobs run for 30–90 min …

Agent calls decima_optimize_seeds_wait(run_id)
    │
    ▼
Awaits stored background tasks, collects final scores
Returns ranked {seeds, best_seed} to the agent
```

The non-blocking split means the ISM viewer shows live per-round progress from
the moment a job starts writing its first CSV row — not only after all jobs
finish.

## Running from a GPU Node (Interactive Mode)

If you `srun` into a compute node first and then run `agenticcre stream`,
`ExecutionRouter` detects `SLURM_JOB_ID` and switches to `DIRECT` mode:
tools run in-process on that node, no inner SLURM jobs are submitted.

This is how E2E tests work and is also the recommended workflow for
interactive development:

```bash
# Get an interactive GPU node
srun --partition=gpu --gres=gpu:1 --mem=32G --time=2:00:00 --pty bash

# Inside the compute node — no SLURM routing needed
module load anaconda && module load data.science && conda activate gReLu
agenticcre stream "Design a muscle-specific enhancer at 16hpf"
```

You can also force direct mode from the login node (e.g. for quick testing
without queue wait) via:

```bash
AGENTICCRE_EXECUTION_MODE=direct agenticcre stream "…"
```

## Shared Filesystem Requirement

When running in SLURM mode the login node and GPU nodes must share a filesystem
so both can read/write the same ISM CSV files. Set this to a path on the
project NFS:

```bash
export AGENTICCRE_SLURM_OUTPUT_DIR=<shared NFS directory>/results/
```

If this is not set, CSV paths default to `.` (current directory on the login
node), which may not be visible from inside the SLURM job depending on your
cluster's NFS mount layout.

## SLURM Resource Allocations per Tool

Configured in `src/agenticcre/sdk/execution.py` (`SLURM_TOOL_CONFIGS`):

| Tool | Partition | GPUs | Memory | Time |
|------|-----------|------|--------|------|
| `decima_optimize` | gpu | 1 | 32 GB | 6 h |
| `decima_predict` | gpu | 1 | 16 GB | 30 min |
| `multi_init_optimize` | gpu | 1 | 48 GB | 4 h |
| `similarity_optimize` | gpu | 1 | 32 GB | 2 h |
| `ledidi_edit/optimize` | gpu | 1 | 32 GB | 1–2 h |

`decima_optimize_seeds` submits one `decima_optimize` job per seed, each with
the same per-tool config above.

## Related

- [`src/agenticcre/sdk/execution.py`](../../src/agenticcre/sdk/execution.py) — `ExecutionRouter`, `SLURM_ELIGIBLE_TOOLS`, resource configs
- [`src/agenticcre/mcp/slurm_wrapper.py`](../../src/agenticcre/mcp/slurm_wrapper.py) — async wrapper (`execute_with_slurm`, `execute_direct`)
- [`src/agenticcre/mcp/optimization_server.py`](../../src/agenticcre/mcp/optimization_server.py) — `decima_optimize_seeds_mcp`, non-blocking submit pattern
- [`src/agenticcre/cli/stream.py`](../../src/agenticcre/cli/stream.py) — `StreamingUI`, background viewer polling, lead-lock logic
- [`docs/architecture/sdk-architecture.md`](sdk-architecture.md) — overall agent/MCP architecture
