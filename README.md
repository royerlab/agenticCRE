# AgenticCRE

**Agentic Framework for Data-Driven Regulatory Element Design**

AgenticCRE is a multi-agent system that designs synthetic regulatory elements (enhancers, promoters) with precise spatiotemporal control. It learns cell-type regulatory relationships from single-cell atlases and uses autonomous agents to orchestrate design, optimization, and validation.

## Key Features

- 🧬 Data-driven cell-type similarity from scRNA-seq/scATAC-seq
- 🤖 Multi-agent coordination with autonomous tool selection
- ⏱️ Spatiotemporal specificity (tissue + developmental stage)
- 🔧 Built on gReLU and Virtual Lab frameworks
- 🐟 Validated in zebrafish (extensible to other organisms)

---

## Quick Start: Running the Agent

### Environment Setup

```bash
# Load modules and activate environment
module load anaconda
module load data.science
conda activate gReLu

# Set your Anthropic API key
export ANTHROPIC_API_KEY=your_key_here
```

### Basic Commands

```bash
# Design a regulatory element with natural language
agenticcre design "Design an eye-specific enhancer at 24hpf"

# Interactive mode (prompts for goal)
agenticcre design --interactive

# Dry-run mode (no GPU needed - see reasoning flow with mock tools)
agenticcre design --dry-run "Design a muscle enhancer"
```

### Execution Modes

```bash
# Auto-detect environment (default) - uses SLURM on login nodes
agenticcre design "Design a muscle enhancer" --execution auto

# Force SLURM offloading (submit GPU work to compute nodes)
agenticcre design "Design a muscle enhancer" --execution slurm

# Force direct execution (requires GPU allocation)
agenticcre design "Design a muscle enhancer" --execution direct
```

### Full Example

```bash
# From a login node - SLURM offloading happens automatically
agenticcre design "Design a myotome-specific enhancer at 16hpf" \
    --organism zebrafish \
    --output results/myotome_design/ \
    --verbose
```

### Other Commands

```bash
# List available cell types
agenticcre list-celltypes --timepoint 24hpf

# Predict activity for a sequence
agenticcre predict ATCGATCGATCG... --timepoint 24hpf

# Show help
agenticcre --help
agenticcre design --help
```

**See [docs/guides/HOW_TO_RUN_AGENT.md](docs/guides/HOW_TO_RUN_AGENT.md) for complete documentation.**

---

## Project Vision

Build an **autonomous multi-agent system** that designs synthetic regulatory DNA sequences with precise tissue and temporal specificity. Agents use **reasoning** to select and orchestrate appropriate tools, discovering optimal design strategies rather than following rigid workflows.

### Core Concept

Design a regulatory DNA sequence that is:
- **Active** in a specific tissue/cell type (e.g., muscle)
- **At a specific developmental stage** (e.g., 10-12 hours post fertilization)
- **Inactive** in off-target tissues (e.g., neurons)

### Key Innovation

**Agents reason about biology to design biology:**
- Learn cell-type relationships from single-cell data (not just literature)
- Autonomously select tools based on biological context and task complexity
- Use data-driven biological priors to guide sequence optimization

## Architecture

```
User Goal: "Design muscle enhancer active at 10-12 hpf"
    ↓
[Multi-Agent System with Reasoning]
    │
    ├─ REASONING: Agents discuss and plan approach
    ├─ TOOL ORCHESTRATION: Agents autonomously select tools
    ├─ BIOLOGICAL LEARNING: Learn from single-cell atlases
    └─ ADAPTATION: Improve strategies over time
    ↓
Designed Enhancer Sequences + Reasoning Traces
```

### Five Specialized Agents

1. **Atlas Agent** - Queries single-cell atlases, computes cell-type similarities
2. **Similarity Learning Agent** - Meta-learns optimal similarity metrics
3. **Design Agent** - Selects and applies optimization strategies (ISM, MCTS, evolution)
4. **Validation Agent** - Predicts activity, checks biological coherence
5. **Meta-Agent** - Coordinates specialists, makes strategic decisions

---

## AgenticCREClient: How the SDK Works

The `AgenticCREClient` is the main SDK entry point. It uses a **single-agent architecture with tool calling** (not a multi-agent system with sub-agents).

### Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      AgenticCREClient (Claude Opus 4.5)                     │
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │                         AGENTIC LOOP                                │   │
│   │                                                                     │   │
│   │   1. Receive design goal from user                                  │   │
│   │          ↓                                                          │   │
│   │   2. Claude reasons about what to do next                           │   │
│   │          ↓                                                          │   │
│   │   3. Claude selects a tool to call (via Anthropic tool_use API)     │   │
│   │          ↓                                                          │   │
│   │   4. Tool executes locally (Python function on GPU node)            │   │
│   │          ↓                                                          │   │
│   │   5. Tool result returned to Claude                                 │   │
│   │          ↓                                                          │   │
│   │   6. Claude reasons again → back to step 3 (or finish)              │   │
│   │                                                                     │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│   Available Tools (~20 functions):                                          │
│   ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐          │
│   │ de_analysis │ │ similarity_ │ │ jaspar_scan │ │ polygraph_  │          │
│   │             │ │ optimize    │ │             │ │ score       │          │
│   └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘          │
│   ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐          │
│   │ decima_     │ │ validate_   │ │ extract_    │ │ atlas_      │          │
│   │ predict     │ │ motifs      │ │ promoters   │ │ search      │          │
│   └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘          │
│                           ... and more                                      │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Key Characteristics

| Aspect | Description |
|--------|-------------|
| **Single Model** | One Claude instance (Opus 4.5) makes all decisions |
| **Tool Calling** | Uses Anthropic's native `tool_use` API |
| **State Management** | Full conversation history passed each turn |
| **Local Execution** | Tools run as Python functions on the compute node (GPU for Decima) |
| **Termination** | Loop ends when Claude stops calling tools OR max_turns reached |
| **Observability** | Pre/post hooks for logging every tool call |

### What This Is NOT

This is **not** a multi-agent system where:
- ❌ An orchestrator spawns sub-agents
- ❌ Sub-agents have their own context and tools
- ❌ Agents pass messages to each other

Instead, it's a **single agent** that:
- ✅ Reasons about the task
- ✅ Calls tools sequentially based on reasoning
- ✅ Maintains full context across the conversation
- ✅ Decides when the task is complete

### Example: Eye Enhancer Design

```
User: "Design an eye-specific enhancer for optic cup at 24hpf"

Turn 1: Claude reasons → calls de_analysis("optic cup", "24hpf")
Turn 2: Claude sees DE genes → calls similarity_optimize(target="optic cup", ...)
Turn 3: Claude gets sequence → calls jaspar_scan(sequence)
Turn 4: Claude sees motifs → calls validate_motifs(motifs, "optic cup")
Turn 5: Claude validates → calls polygraph_score(sequence)
Turn 6: Claude synthesizes final report → DONE (no more tool calls)
```

### Usage

```python
from agenticcre.sdk import AgenticCREClient

# Initialize client (single Claude instance)
client = AgenticCREClient(
    organism="zebrafish",
    model="claude-opus-4-5-20251101",
    verbose=True
)

# Run design (agentic loop handles tool orchestration)
result = client.design(
    goal="Design a muscle-specific enhancer at 16hpf",
    max_turns=30
)

print(result.designed_sequence)
print(result.scores)
print(result.reasoning.generate_methods_summary())
```

### Guided Workflow vs True Agent

The `AgenticCREClient` can operate in two modes depending on how you write the prompt:

#### Guided Workflow (Prescriptive)

```python
# Explicit steps and tools - Claude follows instructions
goal = """
WORKFLOW (follow these steps):
1. Use `de_analysis` to find DE genes for optic cup
2. Use `similarity_optimize` with similarity_power=2.0
3. Use `jaspar_scan` on the result
...
"""
```

- ❌ Steps are numbered and explicit
- ❌ Tools are pre-specified
- ❌ Parameters are hard-coded
- ❌ Claude justifies preset steps (not true reasoning)

#### True Agent (Autonomous)

```python
# Minimal guidance - Claude discovers approach
goal = """
Design an eye-specific enhancer for optic cup at 24hpf.

Success criteria:
- High specificity for target cell type
- Biologically relevant TF binding sites
- Natural sequence composition

Explore available tools and design your own approach.
"""
```

- ✅ Claude discovers which tools to use
- ✅ Claude chooses parameters based on context
- ✅ Claude adapts when things fail
- ✅ Genuine reasoning and problem-solving

#### Comparison

| Aspect | Guided Workflow | True Agent |
|--------|-----------------|------------|
| Tool selection | Pre-specified | Autonomous |
| Parameters | Hard-coded | LLM chooses |
| Adaptation | Limited | High |
| Reasoning | Justifying steps | Discovering approach |
| Use case | Reproducible pipelines | Exploratory design |

See [docs/design/AGENT_ARCHITECTURE.md](docs/design/AGENT_ARCHITECTURE.md) for detailed documentation.

---

## Command Line Interface (CLI)

AgenticCRE provides a rich terminal interface for interactive CRE design. The CLI automatically handles SLURM job offloading when running from login nodes.

### Basic Usage

```bash
# Run with a design goal
agenticcre design "Design an eye-specific enhancer at 24hpf"

# Interactive mode (prompt for goal)
agenticcre design --interactive

# Predict activity for a sequence
agenticcre predict ATCGATCGATCG... --timepoint 24hpf

# List available cell types
agenticcre list-celltypes --timepoint 16hpf
```

### SLURM Job Offloading

The CLI automatically detects whether you're running on a **login node** or **compute node** and routes GPU-intensive tools accordingly:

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

**SLURM-eligible tools** (automatically offloaded from login nodes):
- `decima_optimize` - Sequence optimization (GPU, 2h, 32GB)
- `decima_predict` - Activity prediction (GPU, 30m, 16GB)
- `multi_init_optimize` - Multi-initialization optimization (GPU, 4h, 48GB)
- `similarity_optimize` - Similarity-weighted optimization (GPU, 2h, 32GB)

**Local-only tools** (always run directly):
- `decima_list_celltypes`, `jaspar_scan`, `motif_scan`, `polygraph_score`, etc.

### Execution Modes

Control how GPU-intensive tools are executed with the `--execution` flag:

```bash
# Auto-detect (default) - SLURM on login nodes, direct on compute nodes
agenticcre design "Design muscle enhancer" --execution auto

# Force SLURM offloading (useful for batch processing)
agenticcre design "Design muscle enhancer" --execution slurm

# Force direct execution (when you have a GPU allocation)
agenticcre design "Design muscle enhancer" --execution direct
```

### CLI Options

```bash
agenticcre design [GOAL] [OPTIONS]

Options:
  -o, --organism TEXT      Target organism (default: zebrafish)
  -m, --model TEXT         Claude model to use
  --max-turns INTEGER      Maximum conversation turns (default: 20)
  -O, --output PATH        Output directory for results
  -i, --interactive        Interactive mode (prompt for goal)
  -v, --verbose            Show verbose output
  --no-ui                  Disable rich UI (plain text output)
  -n, --dry-run            Demo mode with mock tools (no GPU needed)
  -e, --execution TEXT     Execution mode: auto|slurm|direct (default: auto)
  --slurm-poll FLOAT       SLURM job polling interval in seconds (default: 30)
```

### SLURM Status Display

When running from a login node, the CLI shows real-time SLURM job status:

```
╭─ Compute Job ────────────────────────────────────────────╮
│ 🔄 SLURM Job: 12345678                                   │
│ Tool: decima_optimize                                    │
│ Status: running                                          │
│ Elapsed: 3m 45s                                          │
╰──────────────────────────────────────────────────────────╯
```

### Example Workflow

```bash
# 1. SSH to login node
ssh user@login.hpc.example.com

# 2. Activate environment
conda activate gReLu

# 3. Set API key
export ANTHROPIC_API_KEY=your_key_here

# 4. Run design (SLURM offloading happens automatically)
agenticcre design "Design a myotome-specific enhancer at 16hpf" \
    --output results/myotome_design/ \
    --verbose

# The CLI will:
# - Run Claude API calls on the login node
# - Submit decima_optimize to SLURM when needed
# - Poll job status and display progress
# - Return results when complete
```

### Running Directly on Compute Nodes

If you have a GPU allocation (interactive or batch), use `--execution direct`:

```bash
# Request interactive GPU session
srun --partition=gpu --gpus=1 --mem=32G --time=2:00:00 --pty bash

# Run with direct execution
agenticcre design "Design eye enhancer" --execution direct
```

### Dry Run Mode

Test the reasoning flow without GPU or SLURM:

```bash
# Demo mode with mock tool responses
agenticcre design "Design muscle enhancer" --dry-run

# This shows:
# - Claude's reasoning and tool selection
# - Mock tool responses
# - Full chain of thought
# - No actual computations
```

---

## Installation

### Prerequisites

- Python 3.10+
- Conda (for environment management)
- Access to single-cell atlases (e.g., Zebrahub for zebrafish)

### Setup

```bash
# Clone repository
git clone <repository-url>
cd agenticCRE

# Create conda environment (environment.yml to be created)
conda env create -f environment.yml
conda activate agenticcre

# Install package in editable mode
pip install -e .

# Set Anthropic API key (for Claude-based agent reasoning)
export ANTHROPIC_API_KEY=<your_key>

# Optional: Set OpenAI API key (only if using Virtual Lab's meeting functions)
export OPENAI_API_KEY=<your_key>

# ⚠️ SECURITY: These should be in ~/.bashrc, NEVER commit API keys to git!
# See SECURITY.md for best practices

# Install pre-commit hooks
pre-commit install
```

### Dependencies

Core frameworks:
- **virtual-lab**: Multi-agent coordination patterns
- **gReLU**: Sequence modeling and design tools
- **anthropic**: Claude API for agent reasoning
- **scanpy/anndata**: Single-cell data analysis
- **PyTorch**: Neural networks and meta-learning
- **jupytext**: Notebook version control

## Claude Code Plugin

AgenticCRE is available as a **Claude Code Plugin** for interactive CRE design directly in your terminal.

### Launch the Agent Locally

```bash
# Run Claude Code with the AgenticCRE plugin
claude --plugin-dir /path/to/agenticCRE
```

Once launched, your skills will be available with the `agenticcre:` namespace:

```bash
# List available skills
/help

# Use specific skills
/agenticcre:cre-design
/agenticcre:decima-optimize
/agenticcre:decima-predict
```

### Available Skills

| Skill | Description |
|-------|-------------|
| `cre-design` | Natural language CRE design interface |
| `decima-predict` | Predict activity across 304 zebrafish cell types |
| `decima-optimize` | Directed evolution for cell-type specificity |
| `decima-filter-tasks` | Filter tasks by cell type/timepoint |
| `decima-list-celltypes` | Discover available cell types |
| `sequence-analysis` | Motif scanning and TF analysis |
| `sequence-validation` | Quality control for designed sequences |
| `cre-pipeline` | Full automated multi-agent workflow |
| `compute-setup` | SLURM/HPC setup guide |
| `random-sequence` | Generate random DNA sequences |

### Development Workflow

1. Make changes to skill files in `skills/*/SKILL.md`
2. Exit Claude Code (Ctrl+C)
3. Restart with `claude --plugin-dir ...` to pick up changes

### SLURM Execution

**Automatic offloading:** The CLI automatically submits GPU tools to SLURM when running from login nodes. See the [Command Line Interface](#command-line-interface-cli) section above for details.

**Manual SLURM scripts:** For direct job submission without the agent:

```bash
# Optimize a sequence for myotome specificity
sbatch scripts/slurm_decima.sh --action optimize --target myotome --timepoint 16hpf

# Predict activity for a sequence
sbatch scripts/slurm_decima.sh --action predict --sequence "ATCGATCG..."

# List available cell types
sbatch scripts/slurm_decima.sh --action list-celltypes --timepoint 16hpf
```

**Generic tool runner:** For running any tool via SLURM:

```bash
# Create input JSON
echo '{"target_celltype": "myotome", "timepoint": "16hpf"}' > input.json

# Submit job
sbatch --partition=gpu --gpus=1 --mem=32G --time=2:00:00 \
    scripts/slurm_tool_runner.sh \
    --tool decima_optimize \
    --input input.json \
    --output output.json
```

---

## Quick Start

See [`claude.md`](claude.md) for comprehensive development guide.

### Priority 1: Data Foundation (Weeks 1-2)

Load and analyze single-cell atlases:

```python
from agenticcre.data.atlas_loader import load_atlas
from agenticcre.data.profile_computer import compute_profiles

# Load atlas
adata = load_atlas('path/to/zebrahub.h5ad')

# Compute cell-type profiles
profiles = compute_profiles(adata)
```

### Priority 2: Similarity Computation (Weeks 3-4)

Compute data-driven cell-type similarities:

```python
from agenticcre.similarity.similarity_computer import CellTypeSimilarityComputer

computer = CellTypeSimilarityComputer(profiles)
similarity = computer.compute_expression_similarity()

# Validate: muscle-somite > muscle-neuron
assert similarity['muscle', 'somite'] > similarity['muscle', 'neuron']
```

### Priority 3: Agent System (Weeks 5-8)

Implement autonomous agents:

```python
from agenticcre.agents.design_agent import DesignAgent

# Create agent with tools
agent = DesignAgent()

# Agent reasons and selects appropriate tool
result = agent.reason_and_act(
    task="Design muscle-specific enhancer at 10-12 hpf"
)
```

## Project Structure

```
AgenticCRE/
├── claude.md                    # Comprehensive development guide
├── README.md                     # This file
├── pyproject.toml               # Dependencies and metadata
│
├── src/agenticcre/
│   ├── agents/                  # Agent implementations
│   ├── tools/                   # Tool integrations (gReLU, atlases)
│   ├── learning/                # Similarity learning, tool selection
│   ├── data/                    # Atlas loading, preprocessing
│   ├── similarity/              # Similarity computation
│   ├── design/                  # Design algorithms, loss functions
│   └── utils/                   # Utilities
│
├── notebooks/                   # Jupytext format (.py)
├── mcp_servers/                 # MCP server implementations
├── tests/                       # Pytest tests
├── configs/                     # Configuration files
└── data/                        # Data directories (not in repo)
```

## Development Workflow

### Notebooks (Jupytext)

All notebooks are version-controlled as `.py` files:

```bash
# Sync .py to .ipynb
jupytext --sync notebooks/01_data_preprocessing.py

# Execute notebook
jupytext --execute notebooks/01_data_preprocessing.py
```

### Testing

```bash
# Run all tests
pytest tests/

# Run specific test
pytest tests/test_agents.py

# Run with coverage
pytest --cov=agenticcre tests/
```

### Code Quality

```bash
# Format code
make format

# Lint code
make lint

# Pre-commit hooks (run automatically)
pre-commit run --all-files
```

## Framework Integration

### Virtual Lab

Provides agent coordination patterns. We extend their simple Agent class with autonomous tool calling:

```python
from virtual_lab.agent import Agent

class BiologicalAgent(Agent):
    def __init__(self, title, expertise, goal, role, model, tools):
        super().__init__(title, expertise, goal, role, model)
        self.tools = tools  # Our extension
```

### gReLU

Provides sequence design tools. Agents select among:

- `design.in_silico_mutagenesis` - Fast local optimization
- `design.evolve` - Directed evolution for large search spaces
- `resources.load_model` - Enformer, Borzoi for prediction

## Key Concepts

- **Agent**: Metadata (title, expertise, goal, role) + tools + reasoning capability
- **Tool**: Callable function with description that agents can select and use
- **Similarity**: Data-driven metric for cell-type regulatory relationships
- **Design**: Sequence optimization guided by learned biological priors

---

## Loss Functions

AgenticCRE provides several loss functions for optimizing regulatory sequences. All loss functions follow the pattern: **higher scores = better sequences**.

### Available Loss Functions

| Class | Description | Use Case |
|-------|-------------|----------|
| `SimpleLoss` | Basic target vs off-target | Single cell type targeting |
| `SimilarityWeightedLoss` | Similarity-based off-target weighting | Penalize dissimilar tissues more |
| `MultiTissueLoss` | Multi-tissue targeting with weights | Pan-tissue expression (e.g., all muscle) |

### MultiTissueLoss

The `MultiTissueLoss` class enables targeting **multiple tissue groups** with configurable weights. This is useful for designing CREs that are active across related tissues (e.g., pan-muscle expression in both skeletal and cardiac muscle).

#### Basic Usage

```python
from agenticcre.design import MultiTissueLoss

# Target skeletal muscle (weight=1.0) and cardiac (weight=0.5) at 16hpf
loss = MultiTissueLoss(
    target_tissues={"skeletal_muscle": 1.0, "cardiac": 0.5},
    timepoint_filter="16hpf",
)

# Evaluate a sequence
predictions = model.predict(sequence)  # Shape: (304,)
score = loss(predictions)  # Higher is better
```

#### Off-Target Modes

`MultiTissueLoss` supports three modes for handling off-target tissues:

```python
# Mode 1: "all_other" (default) - All non-target tissues penalized equally
loss = MultiTissueLoss(
    target_tissues={"skeletal_muscle": 1.0},
    offtarget_mode="all_other",
)

# Mode 2: "explicit" - Only specified tissues penalized
loss = MultiTissueLoss(
    target_tissues={"skeletal_muscle": 1.0},
    offtarget_tissues={"neural": 2.0, "blood_hematopoietic": 1.5},
    offtarget_mode="explicit",
)

# Mode 3: "similarity_weighted" - Penalty based on celltype dissimilarity
loss = MultiTissueLoss(
    target_tissues={"skeletal_muscle": 1.0},
    offtarget_mode="similarity_weighted",
    similarity_power=2.0,  # Higher = more aggressive weighting
)
```

#### Timepoint Filtering

Filter tasks by developmental stage:

```python
# Single timepoint
loss = MultiTissueLoss(
    target_tissues={"skeletal_muscle": 1.0},
    timepoint_filter="16hpf",
)

# Multiple timepoints
loss = MultiTissueLoss(
    target_tissues={"skeletal_muscle": 1.0},
    timepoint_filter=["14hpf", "16hpf", "19hpf"],
)
```

#### Per-Tissue Specificity Analysis

Evaluate how specific a sequence is to each tissue:

```python
# Compute specificity scores (sum to 1.0)
specificities = loss.compute_tissue_specificities(predictions)
# {'skeletal_muscle': 0.45, 'cardiac': 0.12, 'neural': 0.08, ...}

# Print detailed summary
loss.summary(top_k=10)
```

#### Available Tissue Groups

The 14 validated tissue groups from `data/celltype_tissue_groups_refined.json`:

| Tissue Group | Example Celltypes |
|--------------|-------------------|
| `neural` | brain, neuron, spinal cord, retina |
| `neural_crest_derivatives` | melanocyte, pigment cell, cranial cartilage |
| `epidermis` | epidermal cell, periderm, ionocyte |
| `skeletal_muscle` | myotome, somite, adaxial cell, muscle pioneer |
| `cardiac` | heart, cardiac muscle cell, primitive heart tube |
| `blood_hematopoietic` | blood cell, macrophage, neutrophil |
| `vascular_endothelial` | artery, blood vasculature |
| `kidney_renal` | pronephros, kidney cell, renal glomerulus |
| `appendicular_mesenchyme` | fin, pectoral fin, mesenchymal cell |
| `endoderm_gut` | gut, liver, intestine, pharyngeal arch |
| `sensory` | otic vesicle, olfactory bulb, neuromast, lens |
| `germline` | primordial germ cell |
| `notochord` | notochord |
| `lateral_mesoderm` | lateral plate mesoderm |

#### Mathematical Formulation

```
score = weighted_target_mean - λ × weighted_offtarget_mean

weighted_target_mean = Σ(w_tissue[i] × tissue_mean[i]) / Σ(w_tissue[i])
tissue_mean[i] = mean(predictions[tasks_in_tissue_i])
```

### SimpleLoss

Basic loss function for single cell type targeting:

```python
from agenticcre.design import SimpleLoss, create_task_loss

# Using indices directly
loss = SimpleLoss(
    target_task_indices=[72],      # myotome_16hpf
    offtarget_task_indices=[61, 67],  # brain, heart
    lambda_offtarget=0.5,
)

# Using task names (convenience function)
loss = create_task_loss(
    target_task_names=["muscle"],
    offtarget_task_names=["neuron", "blood"],
    task_name_to_idx=task_mapping,
)
```

### SimilarityWeightedLoss

Weights off-target penalties by celltype similarity:

```python
from agenticcre.design import SimilarityWeightedLoss, load_similarity_data

# Load precomputed similarity data
similarity_matrix, task_to_celltype = load_similarity_data()

# Create loss with similarity weighting
loss = SimilarityWeightedLoss(
    target_task_indices=[72],
    offtarget_task_indices=list(range(304)),
    similarity_matrix=similarity_matrix,
    task_to_celltype=task_to_celltype,
    similarity_power=2.0,  # Quadratic weighting
)
```

See [docs/design/LOSS_FUNCTIONS.md](docs/design/LOSS_FUNCTIONS.md) for detailed documentation.

---

## Implementation Phases

### Phase 1: Foundation (Months 1-2) ← Current Focus
- Load and analyze single-cell atlases
- Compute cell-type profiles and similarities
- Validate biological expectations

### Phase 2: Data-Driven Learning (Months 3-4)
- Multi-modal similarity metrics (expression + ATAC + TFBS)
- Meta-learnable similarity combinations
- Loss functions with learned priors

### Phase 3: Autonomous Optimization (Months 5-6)
- Agent-based tool selection
- Hierarchical multi-task learning
- Comparison with baselines

### Phase 4: Validation (Months 7-18)
- In silico validation
- Zebrafish experimental validation
- Closed-loop learning from experiments

## Documentation

**📚 Complete documentation hub**: [docs/README.md](docs/README.md)

### Quick Start
- **[docs/guides/QUICK_START.md](docs/guides/QUICK_START.md)** - Get started with the Meta-Agent reasoning system in 5 minutes
- **[claude.md](claude.md)** - Comprehensive development guide for Claude Code
- **[docs/guides/HOW_TO_RUN_EXPERIMENTS.md](docs/guides/HOW_TO_RUN_EXPERIMENTS.md)** - Step-by-step guide to designing regulatory sequences

### Key Documentation

**Design & Planning:**
- **[docs/design/REWARD_FUNCTION_DESIGN_DEEP_DIVE.md](docs/design/REWARD_FUNCTION_DESIGN_DEEP_DIVE.md)** - Comprehensive reward function strategies (threshold-based, hierarchical, similarity-weighted)
- **[docs/design/LOSS_FUNCTIONS.md](docs/design/LOSS_FUNCTIONS.md)** - Overview of implemented loss functions
- **[docs/design/TIERED_OPTIMIZATION_STRATEGY.md](docs/design/TIERED_OPTIMIZATION_STRATEGY.md)** - Two-stage hierarchical optimization

**Reference:**
- **[docs/reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md](docs/reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md)** - Validated zebrafish tissue groups (60+ pages, literature-supported)
- **[data/celltype_tissue_groups_refined.json](data/celltype_tissue_groups_refined.json)** - Machine-readable tissue grouping structure
- **[examples/tissue_grouping_reward_functions.py](examples/tissue_grouping_reward_functions.py)** - Code examples for tissue grouping rewards

**Technical:**
- **[docs/technical/ARCHITECTURE.md](docs/technical/ARCHITECTURE.md)** - Complete system architecture
- **[docs/development/EXPERIMENT_LOG.md](docs/development/EXPERIMENT_LOG.md)** - Active experiment tracking

**External:**
- **Virtual Lab paper**: "The Virtual Lab of AI agents designs new SARS-CoV-2 nanobodies" (Nature 2025)
- **gReLU preprint**: https://www.biorxiv.org/content/10.1101/2024.09.18.613778v1

### Documentation Structure

All documentation is organized in the `docs/` directory:
- `guides/` - User-facing guides and tutorials
- `design/` - Design patterns and optimization strategies
- `reference/` - Technical references and explanations
- `technical/` - Architecture and implementation details
- `development/` - Active experiments and development logs
- `archive/` - Historical completion reports

**See [docs/README.md](docs/README.md) for complete navigation and index.**

---

## Development Roadmap

### Priority Follow-Up Tasks

The following tasks were identified during the orchestration improvement implementation (Jan 2025):

#### P0 - Urgent

| Task | Description | Files |
|------|-------------|-------|
| **Integration test with Claude API** | Validate ReasoningParser works with real Claude output | `tests/integration_test_reasoning_with_api.py` |
| **Fix ReasoningParser edge cases** | Handle formatting variations in Claude responses | `src/agenticcre/sdk/client.py` |

#### P1 - High Priority

| Task | Description | Files |
|------|-------------|-------|
| **Update example scripts** | Use new ToolCallHooks and ReasoningLogger | `scripts/eye_enhancer_24hpf_SDK_v1/` |
| **Add reasoning format examples** | Improve few-shot learning in prompts | `src/agenticcre/sdk/prompts.py` |
| **Validate tool schemas** | Ensure all 22 tools have correct Anthropic API schemas | `src/agenticcre/sdk/tools/` |
| **End-to-end integration test** | Full workflow test with mocked tools | `tests/` |

#### P2 - Medium Priority

| Task | Description |
|------|-------------|
| Document ReasoningTrace output format | Guide for using audit trail files |
| Add reasoning quality metrics | Auto-score completeness and clarity |
| Test deviation detection | Verify on_deviation_detected hook fires correctly |
| Update QUICK_START.md | Replace MetaAgent examples with AgenticCREClient |

### Future Automation Ideas

These automation opportunities were identified and validated (no duplicates with existing tools):

| Type | Name | Description | Priority |
|------|------|-------------|----------|
| **Command** | `validate-reasoning` | Validate reasoning block format compliance | High |
| **Skill** | `methods-summary-generator` | Generate publication-ready methods from traces | High |
| **Agent** | `audit-trail-analyzer` | Analyze reasoning quality across sessions | High |
| **Command** | `generate-reasoning-test` | Generate pytest cases for new reasoning features | Medium |
| **Skill** | `session-log-archive` | Organize, index, and search session logs | Medium |

**Implementation notes:**
- `methods-summary-generator` should wrap existing `ReasoningTrace.generate_methods_summary()` method
- `audit-trail-analyzer` consumes output from `ReasoningLogger` (file-based logs)
- See `docs/design/ORCHESTRATION_IMPLEMENTATION.md` for full implementation details

---

## Security

**⚠️ NEVER commit API keys or sensitive data to this repository.**

See [SECURITY.md](SECURITY.md) for:
- API key best practices
- What to do if keys are accidentally committed
- Data security guidelines
- Reporting security issues

## Contributing

This project uses pre-commit hooks for code quality. Before contributing:

```bash
pip install pre-commit
pre-commit install
```

See `CONTRIBUTING.md` for detailed guidelines.

## Citation

(To be added upon publication)

## License

See [LICENSE](LICENSE) for details.

## Contact

(Contact information to be added)

---

**Core Principle:** We're building agents that reason about biology to design biology. Focus on autonomous tool selection and data-driven learning, not rigid workflows.
