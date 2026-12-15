# Quick Start

Design cell-type-specific regulatory DNA from a natural-language goal. AgenticCRE
runs **Claude as an orchestrating agent** (`AgenticCREAgent`, SDK-native via
`claude-agent-sdk`) that delegates to role sub-agents (biologist / ai-ml-scientist /
comp-biologist) and assembles their findings into a `MasterReport`.

## 1. Environment setup

```bash
# Check what your machine has (install route / module / GPU / SLURM / API key /
# Claude CLI / package import). It detects conda, a uv or plain venv, or neither,
# and never aborts.
make doctor

# --- On CZ Biohub HPC (full zebrafish + human/mouse support) ---
source scripts/activate_grelu.sh   # module load + conda activate gReLu + LD_LIBRARY_PATH + PYTHONPATH
pip install -e .'[dev]'

# --- On a laptop (CPU: planning, discovery, motif analysis, dry-runs, tests) ---
# make env-laptop   # creates the 'agenticcre-local' conda env + dev extras

# A credential is required for any live (non-dry-run) agent call. Either sign in
# through the browser (preferred, bills a Claude subscription):
agenticcre auth login
# or export a key for metered billing (and for --dry-run / --engine legacy,
# which only ever bill a key):
export ANTHROPIC_API_KEY=sk-ant-...
# `agenticcre auth status` says which one a run would bill, without sending anything.
# Live runs also need the Claude Code CLI on PATH:
#   npm install -g @anthropic-ai/claude-code
```

> Laptops have no GPU/SLURM. Heavy forward passes and SLURM-routed optimizers
> (`decima_predict`, `decima_optimize`, `grelu_optimize`, `ledidi_*`) must run on
> HPC; use a laptop for planning, `--dry-run`, discovery, and motif analysis.

## 2. Python API

```python
import asyncio
from agenticcre.agent import AgenticCREAgent

result = asyncio.run(AgenticCREAgent.run(
    "Design a muscle-specific enhancer at 16hpf",
    organism="zebrafish",      # or "human" / "mouse"
    log_dir="logs/",
))

print(result.designed_sequence)                       # final sequence
print(result.scores)                                  # {specificity, target_mean, ...}
print(result.reasoning.generate_methods_summary())    # publication-ready methods
print(result.master_report.summary_markdown)          # role-based MasterReport
```

## 3. Command-line interface

```bash
# Primary entry: run the full role-based design pipeline
agenticcre design "Design a muscle-specific enhancer at 16hpf" -O results/myotome/

# Mock tools, no GPU — laptop-safe dry run
agenticcre design --dry-run "Design an eye enhancer at 24hpf"

# Stream the agent with the full terminal UI (reasoning, tool calls, ISM viewer)
agenticcre stream "Design a muscle-specific enhancer at 16hpf"
```

## 4. Where results land

- `-O results/myotome/` (or the `log_dir` session dir, `logs/session_YYYYMMDD_HHMMSS_<id>/`)
  holds the per-role JSON reports — `biologist_report.json`, `ml_prediction_report.json`,
  `interpretation_report.json` — assembled into the `MasterReport`, plus
  `final_sequences.fasta` and the tool-call audit trail (`tool_calls.jsonl`).
- The default orchestrator model is `claude-opus-4-7`.

## Next steps

- [HOW_TO_RUN_EXPERIMENTS.md](HOW_TO_RUN_EXPERIMENTS.md) — design sequences step by step
- [HOW_TO_RUN_AGENT.md](HOW_TO_RUN_AGENT.md) — run the agentic design system
- [../architecture/sdk-architecture.md](../architecture/sdk-architecture.md) — agent + MCP server architecture
- [../reference/DATA.md](../reference/DATA.md) — external datasets & model checkpoint paths
- [../../README.md](../../README.md) — project overview
