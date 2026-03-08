# AgenticCRE

**Agentic toolkit for data-driven cis-regulatory element design using Claude AI.**

AgenticCRE designs synthetic regulatory DNA sequences (enhancers, promoters) with precise cell-type specificity and temporal control. It uses Claude as an orchestrating agent that reasons about biology, selects tools autonomously, and coordinates specialist sub-agents for design, analysis, and validation.

## Architecture

```
User: "Design a muscle-specific enhancer at 16hpf"
    |
    v
AgenticCREAgent (Claude Agent SDK)
    |
    +-- Orchestrator (Claude Sonnet/Opus)
    |       Uses AskUserQuestion to clarify goals
    |       Delegates to specialists via Task tool
    |
    +-- design-specialist        --> prediction + optimization MCP servers
    +-- analysis-specialist      --> analysis + prediction MCP servers
    +-- validation-specialist    --> prediction + analysis MCP servers
    |
    +-- 4 MCP Servers (39 tools)
    |   +-- prediction:   decima_predict, coda_predict, list_celltypes, filter_tasks
    |   +-- optimization: decima_optimize, similarity_optimize, multi_init_optimize,
    |   |                 coda_optimize, ledidi_edit/optimize, ...  (SLURM-routed)
    |   +-- analysis:     jaspar_scan, tfmodisco_discover, validate_motifs,
    |   |                 polygraph_score, ...
    |   +-- discovery:    de_analysis, extract_promoters, atlas_search,
    |                     atac_peaks_near_tss, ...
    |
    +-- Hooks: ReasoningCapture + FileLogging (audit trail)
    |
    v
DesignResult
    +-- designed_sequence: "ATCGATCG..."
    +-- scores: {specificity: 0.72, target_mean: 0.85, ...}
    +-- reasoning: ReasoningTrace (publication-ready methods)
```

## Quick Start

### 1. Environment Setup

```bash
# On CZ Biohub HPC
module load anaconda && module load data.science
conda activate gReLu

# API key should be in ~/.bashrc
echo $ANTHROPIC_API_KEY  # verify it's set
```

### 2. Get an Interactive GPU Node

```bash
srun --partition=gpu --gres=gpu:1 --mem=32G --time=1:00:00 --pty bash
```

Then re-activate inside the node:

```bash
module load anaconda && module load data.science && conda activate gReLu
```

### 3. Run the Demo

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-sdk-migrate
python scripts/demo_sdk_agent.py
```

This runs 3 tests:
1. **Construction** (no API) -- verifies agent builds correctly
2. **Simple query** (API key) -- calls `decima_list_celltypes` via SDK
3. **Design workflow** (API key + GPU) -- runs `decima_optimize` end-to-end

### 4. Python API

```python
import asyncio
from agenticcre.agent import AgenticCREAgent

# One-shot batch mode
result = asyncio.run(AgenticCREAgent.run(
    "Design a muscle-specific enhancer at 16hpf",
    organism="zebrafish",
    model="claude-sonnet-4-5",
    log_dir="logs/",
))

print(result.designed_sequence)
print(result.scores)
print(result.reasoning.summary())
print(result.reasoning.generate_methods_summary())  # for papers
```

```python
# Interactive mode
async with AgenticCREAgent(organism="zebrafish") as agent:
    await agent.start("Design a muscle-specific enhancer at 16hpf")
    async for msg in agent.stream():
        print(msg)
    result = agent.get_design_result()
```

### 5. Claude Code Skills

```bash
# Run Claude Code with AgenticCRE skills
claude --plugin-dir /path/to/agenticCRE-sdk-migrate

# Available skills
/agenticcre:cre-design
/agenticcre:decima-predict
/agenticcre:decima-optimize
```

## Available Tools (39)

| Server | Tools | Description |
|--------|-------|-------------|
| **prediction** (5) | `decima_predict`, `decima_filter_tasks`, `decima_list_celltypes`, `coda_predict`, `coda_list_celltypes` | Predict activity, list cell types |
| **optimization** (10) | `decima_optimize`, `similarity_optimize`, `multi_init_optimize`, `coda_optimize`, `ledidi_edit`, `ledidi_optimize`, `ledidi_compare_to_ism`, `get_similarity_weights`, `compare_candidates`, `rank_candidates` | Sequence optimization (SLURM-routed on login nodes) |
| **analysis** (12) | `jaspar_scan`, `get_jaspar_motif_info`, `summarize_motif_hits`, `tfmodisco_discover`, `interpret_tfmodisco_results`, `validate_motifs`, `get_known_markers`, `compare_to_literature`, `polygraph_score`, `compare_naturalness`, `motif_scan`, `motif_interpret` | Motif analysis, naturalness scoring |
| **discovery** (12) | `atlas_search`, `atlas_info`, `atlas_check_local`, `atlas_download`, `list_available_species`, `atac_check_availability`, `atac_peaks_near_tss`, `refine_promoter_boundaries`, `de_analysis`, `list_available_celltypes`, `extract_promoters`, `get_tss_coordinates` | Data discovery, DE analysis, promoter extraction |

## SLURM Integration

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

On a compute node (interactive or batch), tools run directly -- no SLURM overhead.

## Testing

```bash
# Fast unit tests (no GPU, no API key)
TEST_MODE=fast pytest tests/unit/ -x -v

# New SDK migration tests specifically
TEST_MODE=fast pytest tests/unit/test_mcp_servers.py tests/unit/test_hooks.py \
    tests/unit/test_agent.py tests/unit/test_sdk_agents.py \
    tests/integration/test_sdk_full_workflow.py -v

# Full test suite (excludes E2E)
pytest tests/ -m "not e2e and not slow" -v
```

## Project Structure

```
src/agenticcre/
+-- agent.py               # AgenticCREAgent (primary entry point)
+-- sdk_agents.py           # SDK AgentDefinition specialists
+-- hooks.py                # ReasoningCaptureHooks, FileLoggingHooks
+-- mcp/                    # 4 MCP servers (39 tools)
|   +-- prediction_server.py
|   +-- optimization_server.py
|   +-- analysis_server.py
|   +-- discovery_server.py
|   +-- schema_utils.py
|   +-- slurm_wrapper.py
+-- sdk/
|   +-- result.py           # DesignResult, ReasoningTrace
|   +-- prompts.py          # System prompts, risk classification
|   +-- execution.py        # SLURM routing
|   +-- tools/              # 14 tool modules (unchanged)
|   +-- client.py           # Legacy AgenticCREClient (still works)
+-- skills/                 # Claude Code slash commands
+-- _retired/               # Superseded infrastructure (reference)
```

## Key Dependencies

- `claude-agent-sdk>=0.1.45` -- Claude Agent SDK (spawns Claude Code subprocess)
- `anthropic>=0.39.0` -- Claude API client
- `torch>=2.0` -- PyTorch (for Decima model)
- `grelu` -- Sequence modeling toolkit
- `scanpy/anndata` -- Single-cell analysis

## Supported Organisms

| Organism | Model | Cell Types | Status |
|----------|-------|------------|--------|
| Zebrafish | Decima (DanioDecima) | 304 per timepoint | Full support |
| Human | CODA/Malinois | K562, HepG2, SKNSH | Prediction + optimization |
| Mouse | -- | -- | Planned |

## References

- **DanioDecima**: Zebrafish regulatory activity prediction from scRNA-seq
- **CODA/Malinois**: Gosai et al., "Machine-guided design of cell-type-targeting cis-regulatory elements." Nature 634, 1211-1220 (2024)
- **gReLU**: Sequence design toolkit ([bioRxiv](https://www.biorxiv.org/content/10.1101/2024.09.18.613778v1))
- **Claude Agent SDK**: [platform.claude.com/docs/en/agent-sdk](https://platform.claude.com/docs/en/agent-sdk/overview)

## License

See [LICENSE](LICENSE) for details.
