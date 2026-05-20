---
name: compute-setup
description: >
  Setup guide for SLURM/HPC compute environments. Configures GPU access,
  environment variables, and dependencies for AgenticCRE.
license: MIT
category: orchestration
tags: [setup, slurm, hpc, configuration]
compute_required: false
---

# Compute Setup - HPC Configuration

Setup guide for running AgenticCRE on SLURM/HPC systems.

## Overview

The `compute-setup` skill provides comprehensive guidance for configuring AgenticCRE on high-performance computing (HPC) systems with SLURM job scheduling.

## Prerequisites

| Requirement | Status |
|-------------|--------|
| SLURM cluster access | Required |
| GPU partition access | Required |
| Python 3.10+ | Required |
| Conda/Mamba | Recommended |
| Anthropic API key | For pipeline skill |

## Quick Start

### 1. Load Required Modules
```bash
module load cuda/12.1
module load python/3.11
```

### 2. Create Conda Environment
```bash
conda create -n agenticcre python=3.11
conda activate agenticcre
pip install torch --index-url https://download.pytorch.org/whl/cu121
pip install -e /path/to/agenticcre
```

### 3. Set Environment Variables
```bash
export DECIMA_CHECKPOINT_DIR="/path/to/decima/checkpoint"
export ANTHROPIC_API_KEY="sk-ant-..."  # For pipeline skill
```

### 4. Test Installation
```bash
python -c "from agenticcre.sdk.tools.decima_tools import decima_list_celltypes; print(decima_list_celltypes())"
```

## SLURM Configuration

### Basic GPU Job
```bash
#!/bin/bash
#SBATCH --job-name=agenticcre
#SBATCH --partition=gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --gpus=1
#SBATCH --mem=32G
#SBATCH --time=2:00:00
#SBATCH --output=logs/%j.out
#SBATCH --error=logs/%j.err

module load cuda/12.1
conda activate agenticcre

python your_script.py
```

### High-Memory GPU Job (for optimization)
```bash
#!/bin/bash
#SBATCH --job-name=agenticcre-opt
#SBATCH --partition=gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --gpus=1
#SBATCH --gres=gpu:l40s:1  # Request L40S specifically
#SBATCH --mem=64G
#SBATCH --time=4:00:00
#SBATCH --output=logs/%j.out
#SBATCH --error=logs/%j.err

module load cuda/12.1
conda activate agenticcre

export DECIMA_CHECKPOINT_DIR="/path/to/checkpoint"

python -c "
from agenticcre.sdk.tools.decima_tools import decima_optimize
result = decima_optimize(
    target_celltype='myotome',
    timepoint='16hpf',
    max_iterations=50
)
print(f'Best score: {result[\"best_score\"]:.4f}')
print(f'Sequence: {result[\"best_sequence\"]}')
"
```

## GPU Requirements

### By Task
| Task | Min VRAM | Recommended |
|------|----------|-------------|
| decima_predict | 16GB | 24GB |
| decima_optimize | 24GB | 48GB |
| decima_filter_tasks | 8GB | 16GB |
| decima_list_celltypes | 8GB | 16GB |
| cre_pipeline | 24GB | 48GB |

### GPU Options
| GPU | VRAM | Best For |
|-----|------|----------|
| T4 | 16GB | Predictions only |
| A10G | 24GB | Standard optimization |
| L40S | 48GB | Heavy optimization |
| A100 | 40-80GB | Large batches |

## Environment Variables

### Required
```bash
# Decima model checkpoint path
export DECIMA_CHECKPOINT_DIR="/hpc/scratch/.../decima/version_0"
```

### Optional
```bash
# For cre-pipeline skill
export ANTHROPIC_API_KEY="sk-ant-..."

# CUDA device selection
export CUDA_VISIBLE_DEVICES=0

# Logging level
export AGENTICCRE_LOG_LEVEL="INFO"

# Custom model
export AGENTICCRE_MODEL="claude-sonnet-4-20250514"
```

## Directory Structure

Recommended project structure on HPC:

```
/hpc/projects/your-project/
├── agenticcre/              # Cloned repository
│   ├── src/
│   ├── skills/
│   └── scripts/
├── checkpoints/             # Model checkpoints
│   └── decima/
│       └── version_0/
├── results/                 # Output directory
│   ├── designs/
│   └── logs/
└── envs/                    # Conda environments
    └── agenticcre/
```

## Common Issues

### CUDA Out of Memory
```
RuntimeError: CUDA out of memory
```
**Solution**: Request more GPU memory or use smaller batch size
```bash
#SBATCH --gres=gpu:l40s:1  # Use L40S (48GB)
```

### Module Not Found
```
ModuleNotFoundError: No module named 'agenticcre'
```
**Solution**: Install in editable mode
```bash
pip install -e /path/to/agenticcre
```

### Checkpoint Not Found
```
FileNotFoundError: Checkpoint directory not found
```
**Solution**: Set correct path
```bash
export DECIMA_CHECKPOINT_DIR="/correct/path/to/checkpoint"
```

### SLURM Job Timeout
```
slurmstepd: error: *** JOB CANCELLED DUE TO TIME LIMIT ***
```
**Solution**: Increase time limit
```bash
#SBATCH --time=4:00:00  # 4 hours instead of 2
```

## Batch Job Submission

### Submit Single Job
```bash
sbatch scripts/slurm_decima.sh --action optimize --target myotome
```

### Submit Job Array
```bash
#!/bin/bash
#SBATCH --array=0-9

celltypes=("myotome" "neural_crest" "notochord" "epidermis" "neural_tube"
           "blood_progenitors" "lateral_mesoderm" "heart" "lens" "otic")

target=${celltypes[$SLURM_ARRAY_TASK_ID]}
python optimize_celltype.py --target $target
```

### Monitor Jobs
```bash
# Check job status
squeue -u $USER

# View job output
tail -f logs/JOBID.out

# Cancel job
scancel JOBID
```

## Interactive GPU Session

For development and debugging:
```bash
# Request interactive GPU session
srun --partition=gpu --gpus=1 --mem=32G --time=2:00:00 --pty bash

# Load environment
module load cuda/12.1
conda activate agenticcre

# Test interactively
python
>>> from agenticcre.sdk.tools.decima_tools import decima_predict
>>> result = decima_predict("ATCG" * 50)
>>> print(result)
```

## Performance Optimization

### Data Loading
- Keep checkpoint on fast storage (SSD/NVMe)
- Use local scratch for temporary files

### GPU Utilization
- Monitor with `nvidia-smi`
- Batch multiple sequences when possible

### Memory Management
```python
import torch
torch.cuda.empty_cache()  # Clear GPU memory between runs
```

## Verification Checklist

After setup, verify each component:

```bash
# 1. Check CUDA access
nvidia-smi

# 2. Check PyTorch GPU support
python -c "import torch; print(f'CUDA: {torch.cuda.is_available()}')"

# 3. Check checkpoint path
ls $DECIMA_CHECKPOINT_DIR

# 4. Test prediction
python -c "
from agenticcre.sdk.tools.decima_tools import decima_predict
result = decima_predict('ATCG' * 50)
print(f'Mean activity: {result[\"mean\"]:.4f}')
"

# 5. Test optimization (short)
python -c "
from agenticcre.sdk.tools.decima_tools import decima_optimize
result = decima_optimize('myotome', max_iterations=5)
print(f'Score: {result[\"best_score\"]:.4f}')
"
```

## See Also

- `cre-pipeline` - Full automated workflow
- `decima-optimize` - Optimization skill
- `scripts/slurm_decima.sh` - Example SLURM script
