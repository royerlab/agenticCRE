# AutoDesign with Fanout: Competitive Strategy Search

**Date**: 2026-03-18
**Status**: Implementation Plan
**Branch**: `auto-design`
**Inspiration**: [fanout](https://github.com/dimenwarper/fanout), [Karpathy's autoresearch](https://github.com/karpathy/autoresearch)

---

## Overview

Instead of manually choosing ISM hyperparameters, objective functions, and seed strategies, we use fanout to let N LLM agents competitively propose and evaluate CRE design strategies. The best strategies survive and seed the next round — discovering non-obvious combinations overnight.

**Two-level optimization**:
- **Inner loop** (Level 1): Given a strategy config, run ISM to optimize a DNA sequence
- **Outer loop** (Level 2): fanout agents propose strategy configs, eval scores them, selection keeps the best

---

## Execution Model

AutoDesign slots into the existing AgenticCRE execution model:

```
LOGIN NODE
  fanout run / fanout launch
       │
       ▼  (LLM proposes strategy JSON via Anthropic/OpenAI API)
  eval_strategy.sh <config.json>
       │
       ├─ if on GPU node (SLURM_JOB_ID set or nvidia-smi) → run directly
       │
       └─ if on login node → sbatch → GPU node
              writes trajectory CSV to shared NFS
              eval script polls until done
              reads trajectory CSV → score
              returns score to fanout
```

**Key constraint**: fanout and the eval script run on the **login node**. The actual ISM optimization runs on **GPU nodes via SLURM** (identical to how `decima_optimize` works in the main agent). Both sides share the NFS filesystem.

Set `AGENTICCRE_SLURM_OUTPUT_DIR` to an NFS path so GPU jobs can write CSVs visible from the login node:
```bash
export AGENTICCRE_SLURM_OUTPUT_DIR=/hpc/projects/data.science/yangjoon.kim/results/auto-design/
```

For interactive testing (GPU node via `srun`): set `AGENTICCRE_EXECUTION_MODE=direct` — the eval script runs ISM in-process, no inner SLURM jobs.

See: `docs/architecture/execution-model.md` for the full execution model diagram.

---

## Editable Asset: `design_strategy.json`

The LLM generates strategy config JSON. Each config is the "solution" in fanout's population:

```json
{
  "objective": "log_gap",
  "seed_type": "random",
  "seed_value": 42,
  "n_steps": 30,
  "ratio_epsilon": 0.01,
  "min_gap_top_k": null,
  "bending_factor": null,
  "rationale": "log_gap known best for MHB, low epsilon for sensitivity"
}
```

**Strategy space the agent can explore**:
- `objective`: `log_gap`, `simple_gap`, `min_gap`, `hybrid_ratio`, `bent_min_gap`, `bent_offtarget_gap`
- `seed_type`: `random`, `gc_matched`
- `seed_value`: any integer
- `n_steps`: 20–60 (strategy search budget; 100 for final run)
- `ratio_epsilon`: 0.01–0.5 (for log_gap/hybrid_ratio)
- `min_gap_top_k`: 1–5 (for min_gap)
- `bending_factor`: 0.5–3.0 (for bent_* objectives)

---

## Setup

### 1. Install fanout in gReLu env

```bash
# On HPC (after srun into interactive node or on login node with gReLu active)
module load anaconda && module load data.science && conda activate gReLu

# Install from local clone (already at /hpc/projects/data.science/yangjoon.kim/github_repos/fanout)
pip install -e /hpc/projects/data.science/yangjoon.kim/github_repos/fanout

# Verify
fanout --help
```

### 2. API Key Setup

fanout's `providers/openrouter.py` hardcodes `https://openrouter.ai/api/v1/chat/completions`
and reads only `OPENROUTER_API_KEY`. We have two paths:

**Option A (implemented ✅): Patch fanout to use Anthropic/OpenAI directly**

`../fanout/src/fanout/providers/openrouter.py` was patched to support a `FANOUT_API_BACKEND` env var:
- `anthropic` → `https://api.anthropic.com/v1/messages`, reads `ANTHROPIC_API_KEY`, uses Anthropic messages format (`x-api-key` header, `system` field, `input_tokens`/`output_tokens` usage)
- `openai` → `https://api.openai.com/v1/chat/completions`, reads `OPENAI_API_KEY`, standard OpenAI-compatible format
- `openrouter` (default) → current behavior, reads `OPENROUTER_API_KEY`

Model prefix stripping: `anthropic/claude-sonnet-4-6` → `claude-sonnet-4-6` for direct backends.

Both `ANTHROPIC_API_KEY` and `OPENAI_API_KEY` are already in `.bashrc` — no new keys needed.

**Option B: Get a free OpenRouter key**

Sign up at openrouter.ai/keys — free tier, routes to Anthropic/OpenAI/local models.
Set `OPENROUTER_API_KEY` in `.bashrc`.

**Option C: Local models via Ollama**

If Ollama is running locally (or on a cluster node), configure fanout to point to
`http://localhost:11434/v1/chat/completions` with a local model (e.g., `ollama/qwen2.5-coder:32b`).
Useful for overnight runs without API costs.

**Current plan**: Start with Option A (Anthropic direct), fall back to B if needed.

### 3. Model choices

| Model | Use case | Cost |
|-------|---------|------|
| `claude-sonnet-4-6` | Default — best reasoning for strategy proposal | ~$3/MTok |
| `claude-haiku-4-5` | Budget runs — fast, cheap | ~$0.25/MTok |
| `gpt-4o-mini` | Alternative — good JSON output | ~$0.15/MTok |
| Ollama local | Overnight no-cost runs | free |

---

## Phase 1: `fanout run` (Map-Reduce, No Redis)

### Architecture

```
fanout run <task_prompt>
  │
  ├─ Round 1: LLM generates N strategy configs
  │     ├─ eval_strategy.sh config_1.json → score_1
  │     ├─ eval_strategy.sh config_2.json → score_2
  │     └─ eval_strategy.sh config_N.json → score_N
  │
  ├─ Selection (pareto): keep top configs by (specificity, expression)
  │
  ├─ Round 2: LLM generates new configs informed by surviving parents
  │     └─ ... evaluate ...
  │
  └─ Round R: best config → final sequence + strategy report
```

### Scripts (already implemented)

| File | Purpose |
|------|---------|
| `_archive/scripts-2026-05/auto-design/task_mhb.txt` | fanout task prompt for MHB @ 16hpf |
| `_archive/scripts-2026-05/auto-design/eval_strategy.sh` | SLURM-aware eval: runs ISM, returns 0.0–1.0 score |
| `_archive/scripts-2026-05/auto-design/run_strategy.py` | Python runner: parse strategy config, call `optimize_sequence()` |
| `_archive/scripts-2026-05/auto-design/score_trajectory.py` | Parse trajectory CSV → scalar score for fanout |
| `_archive/scripts-2026-05/auto-design/fanout_run.sh` | Wrapper: invoke fanout with our settings |

### Eval script flow

```
eval_strategy.sh <config_file>
  1. Parse JSON config
  2. Run: python run_strategy.py --config <config_file> --output <out_dir>
     (submits SLURM job or runs directly if SLURM_JOB_ID set / nvidia-smi present)
  3. Wait for trajectory CSV to appear (polls every 30s, max 2h)
  4. Run: python score_trajectory.py <trajectory.csv>
  5. Print score (0.0–1.0) to stdout → fanout reads this
```

### Scoring function

```python
# score_trajectory.py: sigmoid(log_gap_final)
# log_gap=0.0 → 0.50 | log_gap=1.0 → 0.73 | log_gap=1.5 → 0.82 | log_gap=2.0 → 0.88
score = 1.0 / (1.0 + exp(-log_gap_final))
```

Use **pareto selection** (`-s pareto`) with two evaluators:
- Evaluator 1: final specificity (log_gap score)
- Evaluator 2: final target expression (absolute)

### fanout invocation (after API patch)

```bash
export FANOUT_API_BACKEND=anthropic  # use ANTHROPIC_API_KEY directly
./_archive/scripts-2026-05/auto-design/fanout_run.sh --celltype mhb --rounds 4 --agents 5
```

### SLURM latency mitigation

fanout assumes fast eval (seconds). ISM takes 5–30 min on GPU. Mitigations:
1. **Reduce `n_steps` to 20–30** for strategy search (enough to distinguish good vs bad)
2. **Eval script polls** for SLURM job completion (blocking)
3. Use `-p 1` (sequential evals) to avoid SLURM queue pile-up
4. **Interactive GPU mode** for testing: `srun --gpus=1 --pty bash` then run fanout there

---

## Phase 2: `fanout launch` (Competitive Agents, Redis)

### What changes

In `launch` mode, N autonomous agents run concurrently and can **inspect each other's solutions** via a shared pool. This enables:
- Agent A sees Agent B's high-scoring sequence → adapts its strategy
- Agents naturally diverge then reconverge on different Pareto solutions
- Emergent specialization (one agent pursues specificity, another pursues brightness)

### Architecture

```
fanout launch <task_prompt> -n N --max-steps K
  │
  ├─ Agent 1: proposes strategy → runs ISM → submits (sequence, score) → reads pool → adapts
  ├─ Agent 2: proposes strategy → runs ISM → submits (sequence, score) → reads pool → adapts
  └─ Agent N: ...
       │
       └─ Shared Redis pool: sequences + scores, visible to all agents
```

### Additional requirements for launch mode

- Redis: `redis-server` on login node or shared HPC node
  ```bash
  redis-server --port 6379 --daemonize yes
  ```
- `--max-steps 3–5` (each step = one ISM run, ~10–30 min)
- The task prompt includes instructions for agents to read the pool and avoid redundant strategies

### fanout invocation

```bash
export FANOUT_API_BACKEND=anthropic
fanout launch "$(cat _archive/scripts-2026-05/auto-design/task_mhb.txt)" \
  -m claude-sonnet-4-6 \
  -n 3 \
  --max-steps 4 \
  --eval-script _archive/scripts-2026-05/auto-design/eval_strategy.sh \
  -v
```

---

## Testing Roadmap

1. **Dry run** (login node, no SLURM): `AUTODESIGN_DRY_RUN=1 ./fanout_run.sh --rounds 1 --agents 2`
   - Confirms fanout invocation, JSON parsing, mock scoring all work
   - ✅ Already verified: `run_strategy.py --dry-run` + `score_trajectory.py` pipeline works

2. **Single eval** (GPU interactive node):
   ```bash
   srun --partition=gpu --gres=gpu:1 --mem=32G --time=1:00:00 --pty bash
   conda activate gReLu
   AGENTICCRE_EXECUTION_MODE=direct \
     ./_archive/scripts-2026-05/auto-design/eval_strategy.sh /path/to/test_strategy.json
   # Expect: score 0.5–0.85 printed to stdout, trajectory.csv in results/auto-design/
   ```

3. **Mini fanout run** (GPU interactive, 2 agents × 2 rounds × 20 ISM steps):
   ```bash
   AGENTICCRE_EXECUTION_MODE=direct FANOUT_API_BACKEND=anthropic \
     ./_archive/scripts-2026-05/auto-design/fanout_run.sh --rounds 2 --agents 2
   ```
   - Confirms full fanout loop: LLM → JSON → ISM → score → selection → next round

4. **Overnight run** (login node → SLURM, 5 agents × 4 rounds × 30 steps): pending Phase 1 validation

5. **launch mode** (Phase 2): pending Phase 1 results

---

## Evaluation Metrics

| Metric | Formula | Good range |
|--------|---------|-----------|
| Specificity (log_gap) | `log(T+ε) - log(B_mean+ε)` | > 1.0 (MHB baseline: 1.18) |
| T/B ratio | `T / B_mean` | > 2.5x |
| Off-targets >50% | celltypes with activity > 50% of target | < 4/24 |
| Target expression | absolute predicted expression | > 1.5 |

**fanout score** = `sigmoid(log_gap_final)`: maps [0, 2] → [0.50, 0.88]

---

## Known Risks

| Risk | Mitigation |
|------|-----------|
| Agent generates invalid JSON | Validate schema in `eval_strategy.sh`, return score=0.0 on parse error |
| SLURM queue wait inflates fanout wall time | Use interactive GPU node for testing |
| Agent discovers adversarial sequences | Add naturalness check (polygraph, k-mer) as second evaluator |
| Strategy space too large → random walk | `--reflection` enabled; task prompt includes prior results |
| fanout hardcodes OpenRouter API | Patch `providers/openrouter.py` to support `FANOUT_API_BACKEND=anthropic` |
| Redis unavailable for launch mode | Start with `run` mode first; add Redis for launch |

---

## Reference

- fanout repo: https://github.com/dimenwarper/fanout (cloned to `../fanout/`)
- fanout provider source: `../fanout/src/fanout/providers/openrouter.py`
- AutoDesign brainstorm: `docs/design/auto-design-brainstorm.md`
- ISM objective benchmark: `docs/design/MHB_objective_function_benchmark.md`
- Execution model: `docs/architecture/execution-model.md`
- Sequence-length conclusions: `docs/design/sequence-length/sequence-length-comparison-report.md`
