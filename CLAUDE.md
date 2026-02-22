# AgenticCRE Development Context

This file provides context for AI assistants working on this codebase.

## Project Overview

AgenticCRE is an agentic toolkit for cis-regulatory element (CRE) design using Claude AI. It provides:
- **SDK** (`src/agenticcre/sdk/`): Python client for programmatic access
- **Skills** (`src/agenticcre/skills/`): Claude Code slash commands for interactive use
- **Tools**: Decima predictions, motif analysis, sequence optimization

## Key Architecture

```
src/agenticcre/
├── sdk/
│   ├── client.py          # AgenticCREClient - main entry point
│   ├── result.py          # DesignResult, ReasoningStep, ReasoningTrace
│   ├── prompts.py         # System prompts, decision trees, guardrails
│   ├── agent_definitions.py  # Agent configs, coordination patterns
│   └── tools/             # Tool implementations
└── skills/                # Claude Code skills (slash commands)
```

## Environment Setup

```bash
module load anaconda
module load data.science
conda activate gReLu
```

## Reference Data Paths

**Zebrafish Genome (GRCz11):**
```
Base: /hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/
├── genes/genes.gtf.gz    # Gene annotations (Ensembl)
├── fasta/genome.fa       # Genome sequence (with .fai index)
└── reference.json        # Metadata
```

**DanioDecima Model Checkpoint:**
```
/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0
```

## Running Tests

```bash
python -m pytest tests/ -v
# Or directly:
python tests/test_reasoning.py
```

---

## Current Focus (Jan 2025)

### Recently Completed: Orchestration Improvements

Implemented guided autonomy, better tool selection, and transparent reasoning for reproducibility and paper-ready audit trails.

**Documentation**: `docs/design/ORCHESTRATION_IMPLEMENTATION.md`

**Key additions**:
- `ReasoningStep` / `ReasoningTrace` dataclasses in `result.py`
- `ToolCallHooks`, `ReasoningParser`, `ReasoningLogger` in `client.py`
- Tool selection decision tree and deviation guardrails in `prompts.py`
- Coordination patterns (`should_delegate`, `select_agent_for_task`) in `agent_definitions.py`
- Comprehensive test suite in `tests/test_reasoning.py`

### Recently Completed: Architecture Analysis (Jan 2025)

Compared agenticCRE with protein-design-skills framework to identify improvement opportunities.

**Documentation**:
- `docs/claude-designs-proteins-agent-architecture.md` - Comprehensive architecture comparison
- `docs/P0_improvelment_plan_claude_designs_proteins.md` - Prioritized improvement roadmap

**Key insights**:
- protein-design-skills uses documentation-driven orchestration (no central agent code)
- agenticCRE has stronger reasoning infrastructure (ReasoningTrace, hooks) but lacks domain-specific QC intelligence
- Priority gaps identified: QC framework, sample outputs in skills, cross-skill references
- Campaign health assessment deferred to production phase

### Recently Completed: LLM Backend Abstraction (Feb 2025)

Implemented multi-provider LLM support enabling use of open-source models alongside Claude.

**Documentation**: `docs/design/LLM_BACKEND_ABSTRACTION.md`

**Key additions**:
- `src/agenticcre/llm/` - Backend abstraction layer (types, factory, backends, config)
- Supports Claude, OpenAI, Ollama providers
- HPC vLLM endpoint support via `ANTHROPIC_BASE_URL`
- Configuration via env vars and YAML files
- Backend injection for testing

**Usage**:
```python
# Default (Claude)
client = AgenticCREClient(organism="zebrafish")

# OpenAI
client = AgenticCREClient(provider="openai", model="gpt-4-turbo")

# HPC open-source models (LiteLLM proxy - use OpenAI provider)
# export OPENAI_BASE_URL=http://sam.clusternet:8000/v1
from agenticcre.llm import create_backend
backend = create_backend(
    "openai",
    "ollama/qwen2.5-coder:32b",
    base_url="http://sam.clusternet:8000/v1"
)
```

See `configs/hpc_models.yaml` for available HPC models.

### Priority Tasks (P0)

1. **Comprehensive QC Framework** - Create `src/agenticcre/sdk/qc.py` with composite scoring for CRE designs (expression, specificity, motif preservation, synthesis complexity)
2. **Add Sample Outputs to Skills** - Enhance all SKILL.md files with example outputs and interpretation guides
3. **Cross-Skill References** - Add `related_skills` and `next_steps` to SKILL.md frontmatter for workflow awareness
4. **Wire hooks into design() loop** - Infrastructure exists but needs integration in the main agent loop

### Next Up (P1)

1. **Integration tests for ReasoningParser** - Test with actual Claude responses, not just synthetic examples
2. **End-to-end reasoning trace test** - Run full design workflow and verify reasoning trace captures all steps
3. **Create qc-evaluate skill** - Expose QC framework to Claude for interactive use
4. **Interactive deviation approval** - Pause for user confirmation on high-risk deviations
5. **Test HPC open-source models** - Validate tool calling works with Llama/Qwen models on sam.clusternet

### Future Work (P2)

1. **Additional LLM backends** - AWS Bedrock, Azure OpenAI, Google Vertex AI
2. **Model-specific prompt optimization** - Adapt prompts for open-source models with different capabilities
3. **Streaming support** - Add streaming responses for long-running generation

### Key Files to Know

| File | Purpose |
|------|---------|
| `src/agenticcre/sdk/result.py` | ReasoningStep, ReasoningTrace, TaskCategory, Confidence enums |
| `src/agenticcre/sdk/client.py` | ToolCallHooks, ReasoningParser, ReasoningLogger |
| `src/agenticcre/sdk/prompts.py` | TOOL_SELECTION_DECISION_TREE, REASONING_REQUIREMENTS |
| `src/agenticcre/sdk/agent_definitions.py` | should_delegate(), select_agent_for_task(), create_handoff() |
| `src/agenticcre/llm/` | LLM backend abstraction layer |
| `src/agenticcre/llm/config.py` | Configuration from env vars and YAML files |
| `src/agenticcre/llm/backends/` | Claude, OpenAI, Ollama backend implementations |
| `configs/llm.yaml.example` | Sample LLM configuration (copy to llm.yaml) |
| `configs/hpc_models.yaml` | Available models on HPC vLLM endpoint |
| `tests/test_reasoning.py` | Comprehensive test suite for reasoning infrastructure |
| `tests/test_llm_backends.py` | Tests for LLM backend abstraction |
| `tests/test_llm_config.py` | Tests for LLM configuration |
| `docs/design/LLM_BACKEND_ABSTRACTION.md` | Design doc for multi-provider support |

### Development Notes

- Pattern matching in `select_agent_for_task()` is order-sensitive - check validation patterns before design patterns
- ReasoningParser uses regex to extract `[REASONING]`, `[TOOL SELECTION]`, `[EXPECTED]`, `[DEVIATION]` blocks
- File-based logging creates session directories under `logs/session_YYYYMMDD_HHMMSS_{id}/`

---

## Session Learnings (Jan 2025)

### 1. Genomepy Cache Directory
Create per-run cache directories to avoid corruption:
```
/hpc/mydata/yang-joon.kim/cache/genomepy/{run_id}/
```
Each optimization run should use its own subdirectory.

### 2. API Timeout for Long Tools
Set `max_tool_time=600` in `AgenticCREClient`. Tools like `decima_optimize` (100 iterations) can take 10+ minutes.

### 3. SLURM Time Limits
Agentic runs need **6+ hours** (not 2). The agent may try multiple tools, retry with different parameters, and run multiple optimization cycles.

### 4. Optimization History Logging
All optimization tools auto-generate CSV logs (`optimization_history_{tool}_{celltype}_{timestamp}.csv`). Always log intermediate results - essential for debugging and trajectory analysis.
