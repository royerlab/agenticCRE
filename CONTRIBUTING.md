# Contributing to AgenticCRE

This guide covers the project internals for developers and collaborators.

Contributors follow the project’s Contributor Covenant. Send vulnerability reports
privately to security@biohub.org. [Code of conduct](CODE_OF_CONDUCT.md) · [Security reporting](SECURITY.md#reporting-a-vulnerability)

---

## How to contribute

1. Report a bug or request a feature with the issue forms. Report a vulnerability privately, as [SECURITY.md](SECURITY.md#reporting-a-vulnerability) describes.
2. Search for earlier work first with `./scripts/check_prior_work.sh <keyword>`. Use an identifier as the keyword, such as a function, file or tool name.
3. Open an issue before you create a branch.
4. Name the branch `<type>/<slug>-<issue>`, for example `fix/ledidi-zero-edits-517`.
5. Set up the environment and run the tests, as the [Testing](#testing) section describes.
6. Before `git commit`, run `git diff --cached --name-only`. Check that the list matches the commit message.
7. Open a pull request against `main` and fill in the template. Only a merge into `main` closes the issue.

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
├── mcp/                    # 6 stdio MCP servers (68 tools)
│   ├── prediction_server.py
│   ├── optimization_server.py
│   ├── analysis_server.py
│   ├── discovery_server.py
│   ├── synthesis_server.py
│   ├── mammalian_server.py
│   ├── server_runner.py
│   ├── schema_utils.py
│   └── slurm_wrapper.py
├── sdk/
│   ├── result.py           # DesignResult, ReasoningTrace
│   ├── prompts.py          # System prompts, risk classification
│   ├── execution.py        # SLURM routing
│   ├── tools/              # Python wrappers behind MCP and legacy registry
│   └── client.py           # Legacy AgenticCREClient (still works)
├── skills/                 # Status-gated role/model prompt content
└── _retired/               # Superseded infrastructure (reference)
```

### Available Tools (68)

Recount before you quote a number: `grep -rh '@tool(' src/agenticcre/mcp/*.py | wc -l`.

| Server | Tools | Count |
|--------|-------|-------|
| **prediction** | Decima/gReLU prediction plus `predict_activity`, `filter_celltypes`, `list_celltypes` dispatchers | 9 |
| **optimization** | Decima seeds/ISM, similarity, Ledidi, gReLU, ranking, and `optimize_sequence` | 13 |
| **analysis** | Motif/TF analyses, QC, legacy and current OOD scoring, Pareto ranking | 17 |
| **discovery** | Atlas, ATAC, DE, promoter/sequence extraction, Census, peak discovery | 20 |
| **synthesis** | `report_subagent`, `verification_subagent`, `record_step`, `write_session_report`, `read_session_report` | 5 |
| **mammalian** | Prediction, model-dependent optimization, cell types, known CREs | 4 |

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

SLURM-eligible: `decima_optimize`, `decima_predict`, `similarity_optimize`, `multi_init_optimize`,
`grelu_optimize`, `ledidi_edit`, `ledidi_optimize`, and `ledidi_compare_to_ism`.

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

`TEST_MODE` controls marker skipping and the configuration used when a test explicitly requests the
`MockToolRegistry` fixture. It does not globally intercept production tool calls; tests must inject their
mock dependencies explicitly.

### Key Dependencies

- `claude-agent-sdk>=0.1.45` — Claude Agent SDK (spawns Claude Code subprocess)
- `anthropic>=0.39.0` — Claude API client
- `torch>=2.0` — PyTorch (for Decima model)
- `grelu` — External sequence-modeling capability dependency (provided by the documented HPC env)
- `scanpy/anndata` — Single-cell analysis

### Adding a New Tool

1. Implement the tool function in `src/agenticcre/sdk/tools/`
2. Register it in the appropriate MCP server (`mcp/prediction_server.py`, etc.)
3. Add risk classification in `sdk/prompts.py` (`TOOL_RISK_CLASSIFICATION`)
4. If GPU-required, add to `SLURM_ELIGIBLE_TOOLS` in `sdk/execution.py`
5. Add tests in `tests/unit/`

### Adding a New Objective Function

1. Add the mode to `optimize_sequence()` in `tools/zebrafish_decima_tools.py`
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
