# How to Run the AgenticCRE Agent

Quick reference guide for running the AgenticCRE command-line agent.

## Environment Setup

```bash
# Load required modules (HPC environment)
module load anaconda
module load data.science

# Activate conda environment
conda activate gReLu

# Set your Anthropic API key
export ANTHROPIC_API_KEY=your_key_here
```

## Quick Start

### Design a Regulatory Element

```bash
# Basic design command
agenticcre design "Design an eye-specific enhancer at 24hpf"

# Interactive mode (prompts for goal)
agenticcre design --interactive

# With output directory
agenticcre design "Design a muscle enhancer" --output results/muscle/
```

### Dry-Run Mode (No GPU Required)

Test the reasoning flow without actual computation:

```bash
agenticcre design --dry-run "Design an eye enhancer at 24hpf"
```

This shows:
- Claude's reasoning and tool selection
- Mock tool responses
- Full chain of thought
- No actual GPU computations

## Execution Modes

Control how GPU-intensive tools are executed:

| Mode | Flag | Description |
|------|------|-------------|
| **Auto** | `--execution auto` | Default. SLURM on login nodes, direct on compute |
| **SLURM** | `--execution slurm` | Force SLURM offloading |
| **Direct** | `--execution direct` | Force local execution (requires GPU) |

### Examples

```bash
# Auto-detect (default)
agenticcre design "Design muscle enhancer" --execution auto

# Force SLURM (useful for batch processing from any node)
agenticcre design "Design muscle enhancer" --execution slurm

# Force direct (when you have a GPU allocation)
agenticcre design "Design muscle enhancer" --execution direct
```

## CLI Options Reference

```bash
agenticcre design [GOAL] [OPTIONS]

Arguments:
  GOAL                   Design goal in natural language

Options:
  -o, --organism TEXT      Target organism (default: zebrafish)
  -m, --model TEXT         Claude model to use (default: claude-opus-4-7 for
                           --engine sdk; claude-opus-4-6 for --engine legacy
                           and --dry-run)
  --max-turns INTEGER      Maximum conversation turns (default: 20)
  -O, --output PATH        Output directory for results
  -i, --interactive        Interactive mode (prompt for goal)
  -v, --verbose            Show verbose output
  --no-ui                  Disable rich UI (plain text output)
  -n, --dry-run            Demo mode with mock tools (no GPU needed)
  -e, --execution TEXT     Execution mode: auto|slurm|direct (default: auto)
  --slurm-poll FLOAT       SLURM job polling interval in seconds (default: 30)
```

## Other Commands

```bash
# List available cell types for a timepoint
agenticcre list-celltypes --timepoint 24hpf
agenticcre list-celltypes --timepoint 16hpf --organism zebrafish

# Predict activity for a DNA sequence
agenticcre predict ATCGATCGATCG... --timepoint 24hpf

# Show version
agenticcre --version

# Show help
agenticcre --help
agenticcre design --help
```

## Complete Workflow Example

### From Login Node (Recommended)

```bash
# 1. SSH to login node
ssh user@login.hpc.example.com

# 2. Setup environment
module load anaconda
module load data.science
conda activate gReLu
export ANTHROPIC_API_KEY=your_key_here

# 3. Run design (SLURM offloading happens automatically)
agenticcre design "Design a myotome-specific enhancer at 16hpf" \
    --organism zebrafish \
    --output results/myotome_design/ \
    --verbose

# The CLI will:
# - Run Claude API calls on the login node
# - Submit decima_optimize to SLURM when needed
# - Poll job status and display progress
# - Return results when complete
```

### From Compute Node (Interactive Session)

```bash
# 1. Request interactive GPU session
srun --partition=gpu --gpus=1 --mem=32G --time=2:00:00 --pty bash

# 2. Setup environment
module load anaconda
module load data.science
conda activate gReLu
export ANTHROPIC_API_KEY=your_key_here

# 3. Run with direct execution
agenticcre design "Design eye enhancer" --execution direct --output results/eye/
```

## SLURM Job Status Display

When running from a login node, the CLI shows real-time SLURM job status:

```
╭─ Compute Job ────────────────────────────────────────────╮
│ 🔄 SLURM Job: 12345678                                   │
│ Tool: decima_optimize                                    │
│ Status: running                                          │
│ Elapsed: 3m 45s                                          │
╰──────────────────────────────────────────────────────────╯
```

## SLURM-Eligible Tools

These GPU-intensive tools are automatically offloaded to SLURM when running from login nodes:

| Tool | Resources | Time Limit |
|------|-----------|------------|
| `decima_optimize` | 1 GPU, 32GB RAM | 2 hours |
| `decima_predict` | 1 GPU, 16GB RAM | 30 minutes |
| `multi_init_optimize` | 1 GPU, 48GB RAM | 4 hours |
| `similarity_optimize` | 1 GPU, 32GB RAM | 2 hours |

## Troubleshooting

### "ANTHROPIC_API_KEY not set"

```bash
export ANTHROPIC_API_KEY=your_key_here
```

### "Module not found" errors

```bash
module load anaconda
module load data.science
conda activate gReLu
```

### SLURM job stuck in pending

Check queue status:
```bash
squeue -u $USER
```

### Force cancel a stuck job

```bash
scancel <job_id>
```

### View SLURM job output

```bash
# Check job output
cat slurm-<job_id>.out

# Check job error
cat slurm-<job_id>.err
```

## Programmatic Usage (SDK)

For Python scripts:

```python
from agenticcre.sdk import AgenticCREClient

# Initialize client
client = AgenticCREClient(
    organism="zebrafish",
    model="claude-opus-4-6",
    execution_mode="auto",  # or "slurm" or "direct"
    verbose=True
)

# Run design
result = client.design(
    goal="Design a muscle-specific enhancer at 16hpf",
    max_turns=30
)

print(result.designed_sequence)
print(result.scores)
```

## See Also

- [README.md](../../README.md) - Project overview
- [SLURM_JOB_OFFLOADING.md](../design/SLURM_JOB_OFFLOADING.md) - SLURM architecture details
- [RICH_CLI_DESIGN.md](../design/RICH_CLI_DESIGN.md) - CLI design documentation
