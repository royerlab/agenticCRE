# Contributing to AgenticCRE

This guide covers the project internals for developers and collaborators.

---

## Agent Backend

### Project Structure

```
src/agenticcre/
├── agent.py               # AgenticCREAgent (primary entry point)
├── sdk_agents.py           # SDK AgentDefinition specialists
├── hooks.py                # ReasoningCaptureHooks, FileLoggingHooks
├── construct/              # FP & insertion site registry
├── cli/                    # Terminal UI
│   ├── main.py             # Typer CLI (design, watch, ism-demo, seeds-demo, stream)
│   ├── display.py          # Rich display components
│   ├── ism_viewer.py       # ISM optimization viewer (DNA coloring, metrics)
│   └── stream.py           # Agent streaming bridge
├── mcp/                    # 4 MCP servers (41 tools)
│   ├── prediction_server.py
│   ├── optimization_server.py
│   ├── analysis_server.py
│   ├── discovery_server.py
│   ├── schema_utils.py
│   └── slurm_wrapper.py
├── sdk/
│   ├── result.py           # DesignResult, ReasoningTrace
│   ├── prompts.py          # System prompts, risk classification
│   ├── execution.py        # SLURM routing
│   ├── tools/              # 14 tool modules
│   └── client.py           # Legacy AgenticCREClient (still works)
├── skills/                 # Claude Code slash commands
└── _retired/               # Superseded infrastructure (reference)
```

### Available Tools (41)

| Server | Tools | Count |
|--------|-------|-------|
| **prediction** | `decima_predict`, `decima_filter_tasks`, `decima_list_celltypes`, `coda_predict`, `coda_list_celltypes` | 5 |
| **optimization** | `decima_optimize`, `decima_optimize_seeds`, `decima_optimize_seeds_wait`, `similarity_optimize`, `multi_init_optimize`, `coda_optimize`, `ledidi_edit`, `ledidi_optimize`, `ledidi_compare_to_ism`, `get_similarity_weights`, `compare_candidates`, `rank_candidates` | 12 |
| **analysis** | `jaspar_scan`, `get_jaspar_motif_info`, `summarize_motif_hits`, `tfmodisco_discover`, `interpret_tfmodisco_results`, `validate_motifs`, `get_known_markers`, `compare_to_literature`, `polygraph_score`, `compare_naturalness`, `motif_scan`, `motif_interpret` | 12 |
| **discovery** | `atlas_search`, `atlas_info`, `atlas_check_local`, `atlas_download`, `list_available_species`, `atac_check_availability`, `atac_peaks_near_tss`, `refine_promoter_boundaries`, `de_analysis`, `list_available_celltypes`, `extract_promoters`, `get_tss_coordinates` | 12 |

### SLURM Integration

GPU-intensive tools are automatically routed through SLURM when running from a login node:

```
Login Node                         Compute Node (GPU)
+------------------------+        +------------------------+
| AgenticCREAgent        |        | SLURM Job              |
|  +-- Claude API calls  |        |  +-- Load Decima model |
|  +-- ExecutionRouter   |------->|  +-- Run optimization  |
|       auto-detects     | sbatch |  +-- Return results    |
|  +-- Poll for results  |<-------|                        |
+------------------------+        +------------------------+
```

SLURM-eligible: `decima_optimize`, `decima_predict`, `similarity_optimize`, `multi_init_optimize`

On a compute node (interactive or batch), tools run directly — no SLURM overhead.

### Testing

```bash
# Fast unit tests (no GPU, no API key)
TEST_MODE=fast pytest tests/unit/ -x -v

# SDK-specific tests
TEST_MODE=fast pytest tests/unit/test_mcp_servers.py tests/unit/test_hooks.py \
    tests/unit/test_agent.py tests/unit/test_sdk_agents.py \
    tests/integration/test_sdk_full_workflow.py -v

# Full test suite (excludes E2E)
pytest tests/ -m "not e2e and not slow" -v

# Full E2E on GPU (submit as SLURM job)
sbatch tests/run_e2e_slurm.sh
```

Test modes (via `TEST_MODE` env var): `fast` (mock everything), `standard` (mock GPU only), `full` (real GPU + API key).

### Key Dependencies

- `claude-agent-sdk>=0.1.45` — Claude Agent SDK (spawns Claude Code subprocess)
- `anthropic>=0.39.0` — Claude API client
- `torch>=2.0` — PyTorch (for Decima model)
- `grelu` — Sequence modeling toolkit
- `scanpy/anndata` — Single-cell analysis

### Adding a New Tool

1. Implement the tool function in `src/agenticcre/sdk/tools/`
2. Register it in the appropriate MCP server (`mcp/prediction_server.py`, etc.)
3. Add risk classification in `sdk/prompts.py` (`TOOL_RISK_CLASSIFICATION`)
4. If GPU-required, add to `SLURM_ELIGIBLE_TOOLS` in `sdk/execution.py`
5. Add tests in `tests/unit/`

### Adding a New Objective Function

1. Add the mode to `optimize_sequence()` in `sdk/tools/zebrafish_decima_tools.py`
2. Document in `docs/research/objective-functions/OBJECTIVE_FUNCTION_REFERENCE.md`
3. Run per-celltype evaluation per the [mandatory protocol](docs/lessons/objective-function-evaluation-protocol.md)

---

## Agent UI

### CLI Commands

| Command | Description |
|---------|-------------|
| `agenticcre stream <goal>` | Run agent with full terminal UI (reasoning, tools, ISM viewer) |
| `agenticcre watch <csv>` | Monitor a running ISM optimization CSV in real-time |
| `agenticcre ism-demo --csv <csv>` | Replay a completed optimization round-by-round |
| `agenticcre seeds-demo <dir>` | Multi-seed comparison replay (compact panels + lead lock) |

### Terminal UI Details

**`agenticcre stream`**: Streams agent reasoning and tool calls with risk-tier coloring (HIGH=red, MEDIUM=yellow, LOW=green). Auto-detects ISM optimization and activates the live viewer. Interactive mode supports `AskUserQuestion`.

**`agenticcre watch`**: Polls a CSV file as a SLURM job writes it. Shows color-coded DNA sequence, mutation highlights, specificity sparkline, and metrics panel.

**`agenticcre ism-demo`**: Replays a completed optimization. Use `--speed N` for playback speed control. Shows unmutated bases in dim grey; mutated positions light up in nucleotide colors (A=red, T=green, G=yellow, C=blue).

**`agenticcre seeds-demo`**: Replays N parallel seed trajectories. All seeds start in compact 3-line panels; the best seed expands to full view at `--lock-round` (default 10). Prints ranked summary after playback.

### ISM Viewer Architecture

- `cli/ism_viewer.py` — `ISMViewer` class: DNA sequence rendering, compact mode, `_COLUMN_MAP` for CSV column normalization
- `cli/stream.py` — `StreamingUI`: manages `_ism_viewers: Dict[str, ISMViewer]`, background polling via `asyncio.create_task()`, lead-lock logic at `LEAD_LOCK_ROUND`

### Adding a New CLI Command

1. Add the command function in `cli/main.py` (Typer app)
2. If it needs Rich rendering, add display components in `cli/display.py`
3. Update this file's CLI Commands table
