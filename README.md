# AgenticCRE

**Agentic toolkit for data-driven cis-regulatory element design using Claude AI.**

AgenticCRE designs synthetic regulatory DNA sequences (enhancers, promoters) with precise cell-type specificity and temporal control. It uses Claude as an orchestrating agent that reasons about biology, selects tools autonomously, and delegates to role-based specialist sub-agents for design, prediction, and interpretation.

## Architecture

```
User: "Design a muscle-specific enhancer at 16hpf"
    |
    v
AgenticCREAgent (Claude Agent SDK)
    |
    +-- Orchestrator (Claude Opus, default claude-opus-4-7)
    |       Uses AskUserQuestion to clarify goals
    |       Delegates to role agents via the Task tool, then assembles a MasterReport
    |
    +-- biologist-agent        --> discovery + (read-only) prediction   (BiologistReport)
    +-- ai-ml-scientist-agent  --> prediction + optimization             (MLPredictionReport)
    +-- comp-biologist-agent   --> analysis + (read-only) prediction     (InterpretationReport)
    |
    +-- 6 MCP Servers (58 tools)
    |   +-- prediction (8):   decima_predict, grelu_predict, predict_activity, list_celltypes
    |   +-- optimization (13):optimize_sequence, decima_optimize, grelu_optimize, ledidi_optimize  (SLURM-routed)
    |   +-- analysis (16):    fimo_scan, jaspar_scan, tfmodisco_discover, compute_qc_score, score_motif_windows
    |   +-- discovery (14):   census_browse, de_analysis, peaks_from_de_genes, extract_promoters
    |   +-- synthesis (3):    report_subagent, verification_subagent, record_step
    |   +-- mammalian (4):    mammalian_predict, mammalian_optimize, mammalian_list_celltypes, mammalian_known_cres
    |
    +-- Hooks: ReasoningCapture + FileLogging (audit trail)
    |
    v
DesignResult
    +-- designed_sequence: "ATCGATCG..."
    +-- scores: {specificity: 0.72, target_mean: 0.85, ...}
    +-- reasoning: ReasoningTrace (publication-ready methods)
    +-- master_report: MasterReport assembled from the three per-role JSON reports
                       (biologist_report.json / ml_prediction_report.json /
                        interpretation_report.json) persisted to the session dir
```

## Quick Start

### Environment Setup

AgenticCRE runs on one of three environments depending on what you do (HPC GPU, laptop CPU, or the isolated mammalian HF Decima env). The `make` targets configure all three; run `make doctor` first to see what your machine has.

```bash
# Check your environment (module/conda/GPU/SLURM/API key/Claude CLI/import)
make doctor

# --- On CZ Biohub HPC (full zebrafish + human/mouse support) ---
# One-step helper: module load + conda activate gReLu + LD_LIBRARY_PATH + PYTHONPATH shadow
source scripts/activate_grelu.sh
make env-hpc            # verify the shared gReLu env + (re)install the editable package

# ...or the manual equivalent:
module load anaconda && module load data.science
conda activate gReLu
pip install -e .'[dev]'

# --- On a laptop (CPU: agent planning, discovery, motif analysis, dry-runs, tests) ---
make env-laptop         # creates the 'agenticcre-local' conda env + dev extras + pre-commit

# Set your Claude API key (required for any live, non-dry-run agent call)
export ANTHROPIC_API_KEY=sk-ant-...

# Live agent runs also need the Claude Code CLI on PATH:
#   npm install -g @anthropic-ai/claude-code
```

> **Mammalian (human) native HF Decima** checkpoints use a **separate** conda env, created with
> `make env-decima-hf` (`gReLu-decima-hf`). See [docs/envs/grelu-decima-hf.md](docs/envs/grelu-decima-hf.md)
> and [docs/reference/mammalian-caveats.md](docs/reference/mammalian-caveats.md).
>
> **Laptops have no GPU/SLURM**, so the heavy forward passes and SLURM-routed optimizers
> (`decima_predict`, `decima_optimize`, `grelu_optimize`, `ledidi_*`) must run on HPC. Use a laptop
> for design planning, `--dry-run`, Census discovery, motif analysis, and development/tests.

#### Local Mac (Apple Silicon) — `uv`, no conda

On a Mac without conda, use [`uv`](https://docs.astral.sh/uv/) instead of `make env-laptop`. This
provisions the same **laptop CPU** environment (agent orchestration, Census discovery, motif
analysis, `--dry-run`, tests) — GPU forward passes and SLURM optimizers still require HPC.

```bash
# 0. Prerequisite: uv (https://astral.sh/uv).  Check / install:
uv --version || curl -LsSf https://astral.sh/uv/install.sh | sh

# 1. Create a virtual environment (uv downloads CPython 3.12 automatically if needed)
uv venv --python 3.12 .venv
source .venv/bin/activate

# 2. Editable install with dev extras.
#    NOTE: uv venvs ship no `pip` module — use `uv pip` (not `python -m pip`).
uv pip install --python .venv/bin/python -e '.[dev]'
```

**Authentication.** Live agent runs go through the Claude Code CLI (`claude` on PATH; install with
`npm install -g @anthropic-ai/claude-code` if you don't already have it). On macOS the CLI
authenticates one of two ways:

- **Your logged-in Claude account** — if you already use Claude Code, the SDK-native agent
  (`agenticcre design` / `agenticcre stream`) runs with **no API key** (credentials live in the
  macOS Keychain).
- **An Anthropic API key** — required for `--dry-run` and any direct/programmatic (`anthropic`
  SDK) use. On zsh (the macOS default), add it to `~/.zshrc`:

```bash
echo 'export ANTHROPIC_API_KEY="sk-ant-..."' >> ~/.zshrc   # NOT ~/.bashrc on macOS
chmod 600 ~/.zshrc                                          # keep it private
source ~/.zshrc
```

> For a secret you'd rather not keep in plaintext, store it in the macOS Keychain
> (`security add-generic-password -a "$USER" -s ANTHROPIC_API_KEY -w`) and have `~/.zshrc`
> export it via `security find-generic-password -a "$USER" -s ANTHROPIC_API_KEY -w`.

**Verify the install:**

```bash
source .venv/bin/activate

# Fast unit tests (everything mocked — no API key needed)
env TEST_MODE=fast .venv/bin/python -m pytest tests/unit -q

# Laptop-safe agent smoke test (mock tools; requires ANTHROPIC_API_KEY)
agenticcre design --dry-run "Design an eye-specific enhancer at 24hpf"
```

> `make doctor` is conda-oriented: on a `uv` setup its `conda` / `env` / `agenticcre` lines read
> FAIL even when the install is healthy — rely on the two checks above instead.
>
> **Windows:** native Windows setup is not yet documented (TODO). Use WSL2 and follow these
> Linux/`uv` steps in the meantime.

### Python API

```python
import asyncio
from agenticcre.agent import AgenticCREAgent

# One-shot batch mode
result = asyncio.run(AgenticCREAgent.run(
    "Design a muscle-specific enhancer at 16hpf",
    organism="zebrafish",
    model="claude-opus-4-7",   # default; omit to use it
    log_dir="logs/",
))

print(result.designed_sequence)
print(result.scores)
print(result.reasoning.generate_methods_summary())  # for papers
print(result.master_report.summary_markdown)        # role-based MasterReport
```

### Command-line interface

```bash
# Primary entry: run the full role-based design pipeline
agenticcre design "Design a muscle-specific enhancer at 16hpf" -O results/myotome/
agenticcre design --dry-run "Design an eye enhancer at 24hpf"     # mock tools, no GPU (laptop-safe)

# Predict / browse cell types
agenticcre predict <sequence>
agenticcre list-celltypes

# Stream the SDK-native agent with full terminal UI (reasoning, tool calls, ISM viewer)
agenticcre stream "Design a muscle-specific enhancer at 16hpf"

# Watch / replay optimizations
agenticcre watch results/optimization_history.csv
agenticcre ism-demo --csv results/evolved_promoter.csv --speed 5
agenticcre seeds-demo results/seed-exploration/ --speed 10 --metric log_gap

# Review & replay a completed session
agenticcre review logs/session_.../
agenticcre replay logs/session_.../ --length-seconds 300
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for full Terminal UI documentation. Role/model **skills** under
`src/agenticcre/skills/` are loaded automatically by `AgenticCREAgent` at runtime via the skill registry —
they are not invoked as slash commands (the legacy Claude-Code-plugin distribution was archived to
`_archive/plugin-skills-2026-01/`).

### Running tests

```bash
make test-fast            # fast unit tests, everything mocked (<1s)
make test                 # pre-commit sweep (excludes e2e + slow)
make test-e2e             # full GPU E2E, submitted as a SLURM job (HPC only)
```

## Supported Organisms

| Organism  | Model | Cell Types | Status |
|-----------|-------|------------|--------|
| Zebrafish | Decima (DanioDecima) | 304 per timepoint | Full support (predict + optimize) |
| Human     | mammalian server — gReLU Borzoi / ATAC-CATlas / MPRA-Gosai, plus HF Decima (prediction-only oracle, `gReLu-decima-hf` env) | CZ CELLxGENE Census discovery | Full support (predict + optimize) |
| Mouse     | gReLU Borzoi (`model="borzoi"`) | CZ CELLxGENE Census discovery | Supported (predict + optimize) |

> Note: Census-based cell-type discovery and Borzoi's 524 kb genomic-flank synthesis are not yet fully
> automatic — the construct registry resolves the `AAVS1_human` / `Rosa26_mouse` safe-harbor anchors but
> does not by itself synthesize the flanking sequence.

## References

- **DanioDecima**: Zebrafish regulatory activity prediction from scRNA-seq.
- **MPRA-Gosai (via gReLU)**: Gosai et al., "Machine-guided design of cell-type-targeting cis-regulatory elements." *Nature* 634, 1211–1220 (2024).
- **gReLU**: Sequence design toolkit ([bioRxiv](https://www.biorxiv.org/content/10.1101/2024.09.18.613778v1)).
- **Claude Agent SDK**: [docs.claude.com](https://docs.claude.com/en/agent-sdk/overview).

## Documentation

- **[ONBOARDING.md](ONBOARDING.md)** — New-teammate onboarding guide
- **[docs/](docs/README.md)** — Full documentation index
- **[CONTRIBUTING.md](CONTRIBUTING.md)** — Developer guide (project structure, tools, CLI, testing)
- **[CLAUDE.md](CLAUDE.md)** — Development context for AI assistants

## License

See [LICENSE](LICENSE) for details.
