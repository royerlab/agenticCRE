---
name: cre-pipeline
description: >
  Full automated CRE design workflow with multi-agent orchestration.
  Coordinates DESIGN, ANALYSIS, and VALIDATION agents to produce
  complete, validated regulatory element designs.
license: MIT
category: orchestration
tags: [pipeline, automated, full-workflow, multi-agent]
compute_required: true
gpu_recommended: L40S
requires_api_key: true
---

# CRE Pipeline - Full Automated Workflow

Complete CRE design pipeline with multi-agent orchestration.

## Overview

The `cre-pipeline` skill provides an end-to-end automated workflow for designing cell-type-specific regulatory elements. It coordinates three specialized agents:

1. **DESIGN_AGENT**: Sequence optimization using directed evolution
2. **ANALYSIS_AGENT**: Motif scanning and biological interpretation
3. **VALIDATION_AGENT**: Quality control and off-target assessment

## Architecture

```
User Goal
    │
    ▼
┌─────────────────────────────────┐
│         ORCHESTRATOR            │
│   (parses goal, coordinates)    │
└─────────────────────────────────┘
    │           │           │
    ▼           ▼           ▼
┌────────┐ ┌────────┐ ┌────────┐
│ DESIGN │ │ANALYSIS│ │VALIDATE│
│ AGENT  │ │ AGENT  │ │ AGENT  │
└────────┘ └────────┘ └────────┘
    │           │           │
    ▼           ▼           ▼
 Optimized    Motif      Quality
 Sequence   Analysis    Report
    │           │           │
    └───────────┼───────────┘
                ▼
         Final Report
```

## Prerequisites

| Requirement | Description |
|-------------|-------------|
| Python | 3.10+ with agenticcre package |
| GPU | 24GB+ VRAM (L40S recommended) |
| SLURM | For HPC execution (recommended) |
| Anthropic API Key | For multi-agent orchestration |
| Decima Checkpoint | Zebrafish model |

## Quick Start

**SLURM Execution:**
```bash
export ANTHROPIC_API_KEY="your-api-key"
sbatch scripts/slurm_decima.sh \
  --action pipeline \
  --goal "design myotome-specific enhancer at 16hpf"
```

**Local Python:**
```python
from agenticcre.sdk.client import AgenticCREClient

client = AgenticCREClient(
    organism="zebrafish",
    verbose=True
)

result = client.design(
    goal="Design a myotome-specific enhancer at 16hpf with high specificity"
)

print(f"Designed sequence: {result.sequence}")
print(f"Specificity: {result.specificity_score:.4f}")
print(f"Status: {result.status}")
```

## Parameters

### Goal String Format

The pipeline accepts natural language goals:

```
"Design a [target_celltype] enhancer/promoter at [timepoint] with [constraints]"
```

**Examples:**
- `"Design a myotome-specific enhancer at 16hpf"`
- `"Create a neural crest promoter at 18hpf, avoiding epidermis"`
- `"Optimize an enhancer for notochord at 24hpf with very high specificity"`

### Client Configuration

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `organism` | string | "zebrafish" | Target organism |
| `model` | string | "claude-sonnet-4-20250514" | Claude model ID |
| `max_tokens` | int | 4096 | Max response tokens |
| `temperature` | float | 0.7 | Model temperature |
| `verbose` | bool | False | Print progress |

## Output

Returns a `DesignResult` object with:

| Field | Type | Description |
|-------|------|-------------|
| `sequence` | string | Designed DNA sequence |
| `specificity_score` | float | Target - background activity |
| `target_mean` | float | Mean activity in target cells |
| `background_mean` | float | Mean activity in background |
| `improvement` | float | Score improvement from baseline |
| `status` | string | "designed", "completed", "failed" |
| `reasoning_trace` | list | Agent reasoning steps |
| `tool_calls` | list | All tool calls made |
| `session` | AgentSession | Full session data |

## Pipeline Stages

### Stage 1: Goal Parsing
The orchestrator extracts:
- Target cell type
- Developmental timepoint
- Element type (enhancer/promoter)
- Off-target constraints
- Specificity requirements

### Stage 2: Design (DESIGN_AGENT)
1. List available cell types at timepoint
2. Filter tasks for target/background
3. Generate random starting sequence
4. Run directed evolution optimization
5. Return optimized sequence

### Stage 3: Analysis (ANALYSIS_AGENT)
1. Scan sequence for TF motifs
2. Run ISM for position importance
3. Cross-reference with known markers
4. Provide biological interpretation

### Stage 4: Validation (VALIDATION_AGENT)
1. Check sequence composition (GC, homopolymers)
2. Predict off-target activity
3. Assess synthesis feasibility
4. Generate quality report

### Stage 5: Final Report
Orchestrator synthesizes results into:
- Executive summary
- Designed sequence
- Activity predictions
- Motif analysis
- Validation status
- Recommendations

## Example Usage

### Standard Pipeline
```python
from agenticcre.sdk.client import AgenticCREClient

client = AgenticCREClient(organism="zebrafish", verbose=True)

result = client.design(
    "Design a myotome-specific enhancer at 16hpf"
)

# Access results
print(f"Sequence: {result.sequence}")
print(f"Score: {result.specificity_score:.4f}")

# Access reasoning
for step in result.reasoning_trace:
    print(f"- {step}")

# Access tool calls
for call in result.tool_calls:
    print(f"{call.tool_name}: {call.duration:.1f}s")
```

### With Custom Parameters
```python
result = client.design(
    goal="Design a neural crest enhancer at 18hpf with high specificity",
    max_iterations=100,      # More optimization
    early_stopping=False     # Don't stop early
)
```

### Save Full Session
```python
result = client.design("Design notochord enhancer")

# Save session for debugging
import json
with open("session.json", "w") as f:
    json.dump(result.session.to_dict(), f, indent=2)
```

## Agent Definitions

### DESIGN_AGENT
```
Purpose: Sequence optimization specialist
Tools: decima_predict, decima_filter_tasks, decima_optimize
Workflow:
  1. Understand goal parameters
  2. Set up optimization (list celltypes, filter tasks)
  3. Run directed evolution
  4. Validate improvement
```

### ANALYSIS_AGENT
```
Purpose: Motif and regulatory analysis
Tools: motif_scan, motif_interpret (planned)
Workflow:
  1. Identify important positions via ISM
  2. Search for TF binding motifs
  3. Cross-reference with cell-type markers
  4. Provide biological interpretation
```

### VALIDATION_AGENT
```
Purpose: Quality control specialist
Tools: decima_predict, sequence_validate
Workflow:
  1. Verify predictions
  2. Check off-target activity
  3. Assess sequence quality
  4. Report synthesis readiness
```

## When to Use This Skill

**Use `cre-pipeline` when:**
- You want fully automated design with analysis
- You need comprehensive validation
- You want biological interpretation of results
- You're producing designs for wet-lab testing

**Use `decima-optimize` instead when:**
- You just need the optimized sequence
- You want faster execution
- You have specific parameter requirements
- You're doing exploratory design

## Performance

| Metric | Typical Value |
|--------|---------------|
| Total runtime | 15-45 minutes |
| Design stage | 10-30 minutes |
| Analysis stage | 2-5 minutes |
| Validation stage | 2-5 minutes |
| API calls | 5-15 turns |
| Token usage | 10k-30k tokens |

## Cost Estimation

| Component | Est. Cost |
|-----------|-----------|
| Claude API (per run) | $0.10-0.50 |
| GPU compute (L40S, 30 min) | ~$0.90 |
| **Total per design** | **~$1-1.50** |

## Troubleshooting

| Issue | Solution |
|-------|----------|
| API key error | Set `ANTHROPIC_API_KEY` environment variable |
| Agent timeout | Increase `max_turns` in client config |
| Low specificity | Increase `max_iterations` in goal |
| Missing analysis | Check if ANALYSIS_AGENT tools are configured |

## Environment Variables

```bash
# Required
export ANTHROPIC_API_KEY="sk-ant-..."
export DECIMA_CHECKPOINT_DIR="/path/to/checkpoint"

# Optional
export AGENTICCRE_MODEL="claude-sonnet-4-20250514"
export AGENTICCRE_VERBOSE="true"
```

## See Also

- `cre-design` - Simple natural language interface
- `decima-optimize` - Direct optimization (no agents)
- `sequence-analysis` - Standalone motif analysis
- `sequence-validation` - Standalone validation
- `compute-setup` - Environment setup guide
