# AutoDesign V4 — Autoresearch-Style Design

*Written after Run 3. Builds on the karpathy/autoresearch paradigm.*

---

## Core Insight: Why V1–V3 Failed

V1–V3 asked agents to **choose a strategy without seeing any data**.
A rational LLM always converges to the safest-looking answer — so all 8 agents
picked the same strategy in every run.

The autoresearch insight (karpathy/autoresearch): an agent that **reads all prior
experiment results before proposing** can make non-trivial choices. It can see what
has been tried, what worked, and what gap is most worth filling.

```
V1-V3 (blind choice):          V4 (data-driven):

 Prompt                          results.tsv (all prior runs)
    │                                  │
    ▼                                  ▼
 LLM → "pick strategy"          LLM → reads data → "I notice X gap → try Y"
    │                                  │
    ▼                                  ▼
 ISM run                          ISM run (targeted)
```

---

## V4 Architecture

### Single shared ledger: `auto_design/results.tsv`

Every experiment appends one row. The agent reads this file before proposing the
next experiment. No more blind guessing.

```
run_id | start_type | start_ref | objective | epsilon | n_steps | log_gap | T | B | n_bright | max_OT | hypothesis
```

### Three start types

| Type | When to use | How |
|------|-------------|-----|
| `random` | Unexplored basin | Generate random 200bp from integer seed |
| `endogenous` | Known-good biology | Extract 200bp around TSS of marker gene |
| `warm` | Refine best result | Continue ISM from `best_sequence.fasta` |

**Endogenous advantage**: MHB marker genes (pax2a, en2a, gbx2) likely have
functional regulatory sequences nearby. These are biologically-primed starting
points — not random.

**Warm advantage**: ISM is deterministic from a given start. After finding a good
basin, warm-start lets you try a different objective (e.g. switch from log_gap to
simple_gap to push expression) without losing the specificity gains.

### The `hypothesis` field

Before the LLM runs an experiment, it must write a 1-2 sentence hypothesis:
- "What gap in results.tsv does this fill?"
- "Why might it work?"

This forces articulated reasoning and creates an audit trail for what the agent
actually learned.

### Fixed program, variable strategy

Inspired by autoresearch's prepare.py / train.py / program.md split:

| Role | File | Status |
|------|------|--------|
| Immutable task | `auto_design/program_mhb.md` | Fixed: goal, metrics, constraints |
| Mutable experiment | `auto_design/strategy.json` | LLM proposes each run |
| Shared ledger | `auto_design/results.tsv` | Append-only; all runs logged |
| Best result | `auto_design/best_sequence.fasta` | Updated when log_gap improves |

---

## Composite Scoring

### Primary metric: log_gap (ε=0.01)

```
log_gap = log(T + 0.01) - log(mean(OT) + 0.01)
```

All strategies are scored on the same scale regardless of which ISM objective
was used to generate them (always computed from raw T and background_mean columns).

ε=0.01 is fixed for **scoring**, even if the ISM run used a different ε.

### Threshold: T_threshold = 1.0

Below 1.0 (log-normalized scRNA-seq units) = below detection threshold for lightsheet.
The expression objective is `T > 1.0`.

### Also log (for future composite)

- `T` — absolute target expression
- `B` — mean background
- `n_bright` — count of off-targets with prediction > 1.0 (optional; separate predict call)
- `max_OT` — max off-target prediction (optional)

**Acceptable**: ~2-5 bright off-targets (10-20% of 25 celltypes) if they're biologically
distant from MHB (e.g. fin mesenchyme, yolk, etc.)

### Pareto front (for now)

Two axes: specificity (log_gap) + expression (T).
A single composite score will be calibrated after ~20 experiments. For now,
human review of the Pareto front guides selection.

---

## Execution Flow

```bash
# Single experiment (human-driven)
python _archive/scripts-2026-05/auto-design/run_experiment.py \
    --strategy auto_design/strategy.json \
    --run-id exp_001

# SLURM batch (GPU required for ISM)
./_archive/scripts-2026-05/auto-design/submit_experiment.sh \
    --strategy auto_design/strategy.json \
    --run-id exp_001
```

### What `run_experiment.py` does

1. Load `strategy.json` (validate all required fields)
2. Resolve start sequence based on `start_type`:
   - `random` → generate from `start_seed`
   - `endogenous` → look up gene TSS from GRCz11 GTF, extract 200bp via samtools faidx
   - `warm` → read `auto_design/best_sequence.fasta`
3. Write a V3-compatible config (adding `start_sequence` field)
4. Run `run_strategy.py` as subprocess → writes `trajectory.csv`
5. Score from last row of trajectory (log_gap, T, B)
6. Optionally compute `n_bright` via a separate `decima_predict` call
7. Append row to `auto_design/results.tsv`
8. Update `auto_design/best_sequence.fasta` if log_gap improved

---

## Expected Improvements Over V3

| Metric | V3 actual | V4 expected |
|--------|-----------|-------------|
| Objective diversity | 1/8 unique (all log_gap ε=0.1) | Varies per hypothesis |
| Start type diversity | random only | random + endogenous + warm |
| Best log_gap | 0.972 (73% of baseline) | >1.0 (goal: match baseline 1.324) |
| LLM reasoning quality | Blind guess | Data-informed via results.tsv |
| Hypotheses documented | 0 | 1 per run |

---

## Priority Experiments (First 5)

Based on existing findings, these have the highest expected value:

| # | start_type | start_ref | objective | epsilon | Rationale |
|---|-----------|-----------|-----------|---------|-----------|
| 1 | random | 73 | log_gap | 0.01 | V3 best seed + optimal ε (5× gap!) |
| 2 | endogenous | pax2a | log_gap | 0.01 | Biology-primed; pax2a is MHB master TF |
| 3 | endogenous | en2a | log_gap | 0.01 | en2a engrailed, another MHB marker |
| 4 | warm | best_v3 | log_gap | 0.01 | Warm-start from V3 best, better ε |
| 5 | random | 512 | log_gap | 0.01 | V3 2nd best seed, ε=0.01 untested |

Experiment 1 (seed=73 + ε=0.01) is the single highest-priority validation.
The V3 result (seed=73, ε=0.1) was 73% of baseline. Given the 5× ε effect
seen on seed=42, this could plausibly reach log_gap ~1.1–1.3.

---

## Open Questions

1. **Do endogenous seeds perform better?** pax2a and en2a regulatory sequences
   contain functional MHB-specific enhancers. Do they provide better ISM starting
   points than random seeds? We don't know yet.

2. **Does warm-starting converge to a local optimum?** The best V3 sequence
   (seed=73, ε=0.1, log_gap=0.972) may be stuck. A warm start with ε=0.01 might
   escape via the tighter specificity gradient.

3. **What's the right n_bright threshold?** T_threshold=1.0 is conservative.
   Lightsheet detection depends on noise floor and exposure time.

4. **Can we beat the baseline (log_gap=1.324)?** The baseline used seed=42, ε=0.01.
   Seed=73 is a different basin — with ε=0.01, it might reach log_gap ~1.1–1.3.
   A warm-start from that result could push further.
