# Plan: Design CNS Enhancer at 16hpf Using V1 Tissue-Level DanioDecima Model

## Goal
Run the AgenticCRE agent to design a CNS (central nervous system) enhancer at 16hpf using the V1 tissue-level DanioDecima model checkpoint (`umv5p24k`).

## Key Findings

### V1 Checkpoint Information
- **Location**: `/hpc/mydata/mathias.voges/Projects/research/zf-decima/outputs/grelu/decima/lightning_logs/umv5p24k/checkpoints/`
- **Files**: `epoch=12-step=5980.ckpt` (2.06 GB), `last.ckpt`
- **Training date**: March 19, 2025
- **Model type**: Tissue-level granularity (94 tasks across 10 timepoints × cell types)

### Available Cell Types at 16hpf
From the model's hparams.yaml, the following cell types are available at 16hpf:
- **central_nervous_system** (target for CNS enhancer)
- endoderm
- hematopoietic_system
- intermediate_mesoderm
- lateral_mesoderm
- mesenchyme
- neural_crest
- notochord
- paraxial_mesoderm
- periderm

### Checkpoint Permissions Resolution
The checkpoint files have restricted permissions (`-rw-------`), readable only by `mathias.voges`.

**Solution**: Copy checkpoint to a shared location with proper permissions.

## Implementation Plan

### Step 1: Copy Checkpoint to Shared Location ✅ DONE
Checkpoint copied to scratch space:

```bash
/hpc/scratch/group.data.science/yang-joon.kim/zebrahub-decima/checkpoints/daniodecima-v1-tissue/epoch=12-step=5980.ckpt
```

### Step 2: Create Test Script ✅ DONE
Created `agent_test/test_sdk_cns_v1.py` that:
1. Sets `DECIMA_CHECKPOINT_DIR` to the V1 checkpoint path
2. Sets unique cache directory
3. Configures log directory to `/results/agent-daniodecima-v1-tissue-CNS/`
4. Runs design prompt: "Design a CNS enhancer at 16hpf"

### Step 3: Script Configuration
```python
import os
from datetime import datetime
from pathlib import Path

# V1 tissue-level checkpoint (copied to scratch)
os.environ["DECIMA_CHECKPOINT_DIR"] = "/hpc/scratch/group.data.science/yang-joon.kim/zebrahub-decima/checkpoints/daniodecima-v1-tissue/"

# Cache directory
run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
cache_dir = f"/hpc/mydata/yang-joon.kim/cache/genomepy/run_{run_id}"
os.makedirs(cache_dir, exist_ok=True)
os.environ["XDG_CACHE_HOME"] = cache_dir

# Results directory
log_dir = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/agent-daniodecima-v1-tissue-CNS")
log_dir.mkdir(parents=True, exist_ok=True)

from agenticcre.sdk import AgenticCREClient

client = AgenticCREClient(
    organism="zebrafish",
    model="claude-sonnet-4-5-20250929",  # or claude-opus-4-6
    verbose=True,
    log_dir=log_dir  # Reasoning traces saved here
)

goal = """
Design a CNS-specific enhancer at 16hpf for zebrafish.

Target cell type: central_nervous_system
Timepoint: 16hpf

Please complete the following steps:

1. Use decima_optimize to design a 200bp sequence (element_length=200).
   Use max_iterations=100 for thorough optimization.
   The optimization should maximize expression in central_nervous_system
   while minimizing expression in other cell types (background).

2. After the sequence is designed, use motif_interpret to analyze the TF binding
   sites in the designed sequence.
"""

result = client.design(goal, max_turns=15)
```

### Step 4: Submit as SLURM Job
Create/modify SLURM submission script with:
- GPU partition (A100 or similar)
- 6+ hours walltime
- Appropriate memory (32GB+)

## Files to Create/Modify
1. `agent_test/test_sdk_cns_v1.py` - New test script for V1 CNS design
2. `agent_test/submit_cns_v1.sh` - SLURM submission script (optional)

## Output Location
All logs will be saved to:
```
/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/agent-daniodecima-v1-tissue-CNS/
├── session_YYYYMMDD_HHMMSS_{id}/
│   ├── tool_calls.jsonl
│   ├── reasoning_trace.json
│   ├── transcript.md
│   ├── methods_summary.md
│   └── metadata.json
└── optimization_history_*.csv
```

## Verification
1. Check checkpoint is accessible before running
2. Verify model loads correctly with V1 checkpoint
3. Confirm `central_nervous_system` task exists in loaded model
4. Review optimization CSV for specificity improvements
5. Check motif analysis results for CNS-relevant TF motifs (e.g., SOX, PAX, NEUROD)
