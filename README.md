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
    +-- 4 MCP Servers (41 tools)
    |   +-- prediction:   decima_predict, coda_predict, list_celltypes, ...
    |   +-- optimization: decima_optimize, coda_optimize, ledidi, ... (SLURM-routed)
    |   +-- analysis:     jaspar_scan, tfmodisco, polygraph, ...
    |   +-- discovery:    de_analysis, extract_promoters, atlas_search, ...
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

### Environment Setup

```bash
# On CZ Biohub HPC
module load anaconda && module load data.science
conda activate gReLu
echo $ANTHROPIC_API_KEY  # verify it's set
```

### Python API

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
print(result.reasoning.generate_methods_summary())  # for papers
```

### Terminal UI

```bash
# Stream agent with full UI (reasoning, tool calls, ISM viewer)
agenticcre stream "Design a muscle-specific enhancer at 16hpf"

# Watch a running ISM optimization
agenticcre watch results/optimization_history.csv

# Replay an optimization round-by-round
agenticcre ism-demo --csv results/evolved_promoter.csv --speed 5

# Multi-seed comparison
agenticcre seeds-demo results/seed-exploration/ --speed 10 --metric log_gap
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for full Terminal UI documentation.

### Claude Code Skills

```bash
claude --plugin-dir /path/to/agenticCRE

# Available skills
/agenticcre:cre-design
/agenticcre:decima-predict
/agenticcre:decima-optimize
```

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
- **Claude Agent SDK**: [docs.claude.com](https://docs.claude.com/en/agent-sdk/overview)

## Documentation

- **[docs/](docs/README.md)** — Full documentation index
- **[CONTRIBUTING.md](CONTRIBUTING.md)** — Developer guide (project structure, tools, CLI, testing)
- **[CLAUDE.md](CLAUDE.md)** — Development context for AI assistants

## License

See [LICENSE](LICENSE) for details.
