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

## Editable Asset: `design_strategy.json`

The LLM generates strategy config JSON. Each config is the "solution" in fanout's population:

```json
{
  "objective": "log_gap",
  "seed_type": "random",
  "seed_value": 42,
  "n_steps": 30,
  "optimizer": "ism",
  "lr": null,
  "anneal": null
}
```

**Strategy space the agent can explore**:
- `objective`: `log_gap`, `simple_gap`, `min_gap`, `hybrid_ratio`, `bent_min_gap`, `bent_offtarget_gap`
- `seed_type`: `random`, `endogenous` (specify gene name), `gc_matched`
- `n_steps`: 20–100 (budget tradeoff)
- `optimizer`: `ism`, `fastseqprop`, `hybrid` (ISM warm-start + FSP polish)
- `lr`, `anneal`: FSP-specific hyperparameters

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

### Files to Create

| File | Purpose |
|------|---------|
| `scripts/auto-design/task_mhb.txt` | fanout task prompt for MHB @ 16hpf |
| `scripts/auto-design/eval_strategy.sh` | SLURM-aware eval: runs ISM, returns 0.0–1.0 score |
| `scripts/auto-design/run_strategy.py` | Python runner: parse strategy config, call `optimize_sequence()` |
| `scripts/auto-design/score_trajectory.py` | Parse trajectory CSV → scalar score for fanout |
| `scripts/auto-design/fanout_run.sh` | Wrapper: invoke fanout with our settings |

### Eval Script Flow

```
eval_strategy.sh <config_file>
  1. Parse JSON config
  2. Run: python run_strategy.py --config <config_file> --output <out_dir>
     (submits SLURM job or runs directly if on GPU node)
  3. Wait for trajectory CSV to appear
  4. Run: python score_trajectory.py <trajectory.csv>
  5. Print score (0.0–1.0) to stdout
```

### Scoring Function

```python
# score_trajectory.py
# Final specificity (log_gap or ratio) mapped to [0, 1]
final_score = trajectory[-1]["specificity"]
score = sigmoid(final_score)  # or min-max normalize vs known range
```

Use **pareto selection** (`-s pareto`) with two evaluators:
- Evaluator 1: final specificity (log_gap score)
- Evaluator 2: final target expression (absolute)

This preserves both high-specificity/low-expression AND high-expression/moderate-specificity candidates.

### fanout invocation

```bash
fanout run "$(cat scripts/auto-design/task_mhb.txt)" \
  -m anthropic/claude-sonnet-4-6 \
  -n 5 \
  -s pareto \
  -r 4 \
  --eval-script scripts/auto-design/eval_strategy.sh \
  --materializer file \
  --reflection \
  -v
```

### SLURM Latency Mitigation

fanout assumes fast eval. ISM on GPU takes 5–30 min. Mitigations:
1. **Reduce `n_steps` to 20–30** for strategy search (enough to differentiate good vs bad)
2. **Eval script polls** for SLURM job completion (blocking until done)
3. Use `--parallel-evals 1` (sequential, one GPU job at a time) to avoid queue pile-up
4. Alternatively: run eval directly on a GPU interactive node (`srun --gpus=1 --pty bash`)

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

### Requirements

- Redis running locally (`redis-server`) or on a shared HPC node
- fanout's `launch` command with `--eval-script` and `--max-steps`
- Each agent step = one strategy proposal + ISM run (~10-30 min) → set `--max-steps 3-5`

### fanout invocation

```bash
fanout launch "$(cat scripts/auto-design/task_mhb.txt)" \
  -m anthropic/claude-sonnet-4-6 \
  -n 3 \
  --max-steps 4 \
  --eval-script scripts/auto-design/eval_strategy.sh \
  -v
```

---

## Evaluation Metrics

| Metric | Formula | Good range |
|--------|---------|-----------|
| Specificity (log_gap) | `log(T+ε) - log(B_mean+ε)` | > 1.0 (MHB baseline: 1.18) |
| Target/Background ratio | `T / B_mean` | > 2.5x |
| Off-targets >50% | count of celltypes with activity > 50% of target | < 4/24 |
| Target expression | absolute predicted expression | > 1.5 |

**fanout score** = `sigmoid(log_gap_final)` mapping [0, 2] → [0.5, 0.88]

---

## Validation Plan

1. **Dry run** (login node, no SLURM): `n_steps=5`, mock scoring → confirm fanout invocation works
2. **Single eval** (GPU interactive): one strategy config → full ISM → check score output
3. **Mini run**: 2 agents × 2 rounds × 20 ISM steps → ~4 GPU jobs, ~1h
4. **Overnight run**: 5 agents × 4 rounds × 30 ISM steps → 20 GPU jobs, ~5h

---

## Known Risks

| Risk | Mitigation |
|------|-----------|
| Agent generates invalid JSON | Validate config schema in `eval_strategy.sh`, return score=0 on parse error |
| SLURM queue wait inflates fanout timing | Use interactive GPU node for testing, batch queue for overnight |
| Agent discovers adversarial sequences (exploits model) | Add naturalness checks (polygraph, k-mer profile) as second evaluator |
| Strategy space too large → random walk | Start with `--reflection` enabled to guide exploration |
| fanout not installed in gReLu env | `pip install fanout` or clone + `pip install -e .` |

---

## Reference

- fanout repo: https://github.com/dimenwarper/fanout
- AutoDesign brainstorm: `docs/design/auto-design-brainstorm.md`
- ISM objective benchmark: `docs/design/MHB_objective_function_benchmark.md`
- Sequence-length conclusions: `docs/design/sequence-length/sequence-length-comparison-report.md`
