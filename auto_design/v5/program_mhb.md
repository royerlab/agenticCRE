# AutoDesign Program: MHB Specificity @ 16hpf

**Version:** V5 (new metric + simple objective)
**Organism:** Danio rerio (zebrafish)
**Target:** midbrain-hindbrain boundary (MHB) at 16hpf
**Sequence length:** 200bp

---

## Goal

Design a 200bp synthetic DNA sequence with:
1. **Maximum specificity** for midbrain-hindbrain boundary cells at 16hpf
2. **Detectable expression** (T > 1.0 in log-normalized scRNA-seq units)

The sequence will be used as a synthetic CRE (cis-regulatory element) for
lightsheet fluorescence imaging. It must light up MHB brightly and minimally
activate off-target cell types.

---

## What You Can Change

Each experiment proposes values for these fields in `strategy.json`:

| Field | Options | Notes |
|-------|---------|-------|
| `start_type` | `random`, `endogenous`, `warm` | See start types below |
| `start_seed` | integer | Used when start_type=random |
| `start_gene` | gene name (e.g. `pax2a`) | Used when start_type=endogenous |
| `objective_mode` | `log_gap`, `simple`, `hybrid_ratio`, `min_gap`, `two_phase` | ISM objective function (see Objective Discussion below) |
| `epsilon` | 0.001, 0.01, 0.05, 0.1, 0.3 | Only used when `objective_mode=log_gap`. Irrelevant for `simple`. |
| `n_steps` | 20 to 100 | ISM optimization steps (100 for full run) |
| `early_stop_checkpoints` | list of [round, min_improvement] | Kill run if log_specificity improvement from start < threshold. Default: [[20,0.05],[40,0.15]] |

## What You CANNOT Change

- Target celltype: `midbrain hindbrain boundary` @ `16hpf`
- Sequence length: 200bp
- Model: DanioDecima (zebrafish single-cell model)

---

## Start Types

### `random` — Cold start
Generate a random 200bp sequence from integer seed. Different seeds explore
different sequence basins. ISM is sensitive to starting sequence — same objective,
different seeds = up to 4× spread in final log_gap (observed in V3).

```json
{"start_type": "random", "start_seed": 73}
```

### `endogenous` — Biology-primed start
Extract 200bp genomic window around the TSS of a known MHB marker gene.
These sequences contain functional regulatory information — they may provide a
biologically-primed starting point for ISM.

Known MHB marker genes: `pax2a`, `en2a`, `gbx2`, `pax5`, `otx2b`, `fgf8a`

```json
{"start_type": "endogenous", "start_gene": "pax2a"}
```

### `warm` — Continue from prior best
Start ISM from the best sequence found so far (stored in `best_sequence.fasta`).
Use this to:
- Apply a different objective to a known-good sequence
- Try a tighter epsilon on a sequence that responded well with a looser one
- Fine-tune after a random/endogenous run finds a good basin

```json
{"start_type": "warm"}
```

---

## Primary Metric: log_specificity (ε-free)

```
log_specificity = T - B
```

Where T and B are DanioDecima predictions in **log-normalized space** (log(1+count)).

`log_specificity = T - B` is the log of the count fold-change between target and background:
```
count fold-change = exp(T - B) = exp(log_specificity)
```

**Why not log_gap?** `log_gap = log(T+ε) - log(B+ε)` takes the log of log-scale values
(double-log), which introduces epsilon bias and is not interpretable as a true ratio.
`log_specificity = T - B` is the correct, epsilon-free measure directly from the model outputs.

**Interpretation:**
- log_specificity > 0 → target brighter than background; fold-change > 1×
- log_specificity > 0.5 → fold-change > 1.6× (moderate)
- log_specificity > 1.0 → fold-change > 2.7× (strong — lightsheet-viable)
- log_specificity > 1.8 → fold-change > 6× (excellent)

**T_B_ratio** = exp(log_specificity) = count fold-change (same information, linear scale).

**Note:** `log_gap` (old metric) is still stored in results.tsv for backward compatibility but
should not be used for comparison across runs with different ε.

---

## Objective Function Discussion

### The objective ≠ the metric (important)

The **evaluation metric** is `log_specificity = T - B` (ε-free, physically correct).
The **ISM optimization objective** is a separate choice — it controls what ISM maximizes
during each experiment.

Currently most runs use `log_gap` as the objective:
```
log_gap objective = log(T + ε) - log(B + ε)
```
But since T and B are already in **log-normalized space** (DanioDecima outputs log(1+count)),
this is taking the log of a log value — a **double-log** with no physical interpretation.
The ε parameter further biases the objective, which is why the same sequence scores
differently under ε=0.01 vs ε=0.1.

### `simple` is the principled objective

`simple` computes `T - B` directly — the same formula as `log_specificity`. This means:
- **No ε needed** (set epsilon to any value; it is ignored)
- **Objective and evaluation metric are identical** — ISM is directly maximizing the reported score
- **Physical meaning**: maximizing log count fold-change between target and background

```
simple objective = T - B = log(count_T / count_B)   ← no double-log, no ε
```

### Why not `exp(T) - exp(B)`?

`exp(T) - exp(B)` is the absolute count difference (target counts minus background counts).
This objective rewards high absolute brightness over contrast ratio:

| Sequence | T | B | exp(T)−exp(B) | T−B (fold-change) |
|----------|---|---|----------------|-------------------|
| Bright, non-specific | 4.0 | 3.9 | ~2.7 | 0.1× fold |
| Dim, highly specific | 2.0 | 0.1 | ~6.4 | **6.7× fold** |

For lightsheet imaging the relevant quantity is **contrast** (signal-to-noise across cell types),
which is a ratio metric. `T - B` is correct; `exp(T) - exp(B)` is not.

### Recommended strategy

- **`simple`** (no ε): principled, directly maximizes the reported metric. Try this.
- **`log_gap` ε=0.01**: empirically strong from baseline benchmarks, but the good results
  may partly reflect ε-induced gradient shaping rather than true specificity optimization.
- The prior baseline table (seed=42, 100 steps) used `log_gap` evaluated as `log(T+0.01)−log(B+0.01)`.
  Those numbers are **not directly comparable** to `log_specificity = T - B`.

---

## Secondary Metrics (logged, not used for keep/discard yet)

- `T` — absolute expression in target (should be > 1.0 for lightsheet detection)
- `B` — mean background expression
- `T_B_ratio` — exp(T − B) = count fold-change (same as exp(log_specificity))
- `n_bright` — count of off-target celltypes with prediction > 1.0 (optional)
- `max_OT` — max off-target prediction (optional)

**Acceptable range**: 0-5 bright off-targets (out of ~24 background celltypes).
Some spatially-distant off-targets are tolerable. High expression in closely-adjacent
structures (e.g. hindbrain, anterior brain) is undesirable.

---

## Results Ledger: `results.tsv`

All experiments append to this file. Read it before proposing a new experiment.

**Columns:**
```
run_id | timestamp | start_type | start_ref | objective | epsilon | n_steps |
log_gap | T | B | T_B_ratio | n_bright | max_OT | status | hypothesis
```

**What to look for:**
- Unexplored start types (no endogenous runs yet? try pax2a)
- Unexplored seeds with promising partial results
- Objectives not yet tested on warm start
- Hypotheses that worked vs failed — update your reasoning accordingly

---

## Experiment Protocol

For each proposed experiment:

1. **Read `results.tsv`** — understand what has been tried and what worked
2. **Identify the gap** — what combination of (start_type, objective, epsilon) fills an unexplored area?
3. **Write a hypothesis** — 1-2 sentences predicting the outcome and why
4. **Propose `strategy.json`** — fill all required fields
5. After the run completes: **reflect on whether the hypothesis was correct**

The `hypothesis` field is mandatory. It forces you to articulate your reasoning
and creates an audit trail for what you learned.

---

## Prior Knowledge

### From ISM baseline benchmarks (seed=42, 100 steps)

| Objective | epsilon | log_gap | T | T/B |
|-----------|---------|---------|---|-----|
| **log_gap** | **0.01** | **1.324** | **1.682** | **3.82×** |
| hybrid_ratio | 0.1 | 1.290 | 1.722 | 3.69× |
| two_phase | — | 0.943 | 2.242 | 2.59× |
| min_gap | top_k=1 | 0.386 | 0.426 | 1.49× |

**Lesson**: Among `log_gap` objectives, ε=0.01 outperforms ε=0.1.
**Caveat**: These scores used `log_gap = log(T+0.01)−log(B+0.01)` (double-log, ε-biased).
They are not directly comparable to `log_specificity = T − B`. `simple` (no ε) has not
been benchmarked yet and may outperform `log_gap` since it directly optimizes the eval metric.

### From AutoDesign V3 (8 random seeds, all log_gap ε=0.1, 100 steps)

| Seed | log_gap | T/B | T |
|------|---------|-----|---|
| **73** | **0.972** | **2.74×** | 0.455 |
| 512 | 0.596 | 1.88× | 0.251 |
| 314 | 0.454 | 1.64× | 0.153 |
| 42 | 0.251 | 1.29× | 0.377 |

**Lessons:**
1. Same objective, different seeds → 4× spread in log_gap. **Seed basin matters most.**
2. seed=42 + ε=0.01 → log_gap=1.324 but seed=42 + ε=0.1 → log_gap=0.251. **5× ε effect.**
3. seed=73 is a promising basin (0.972 with suboptimal ε=0.1). With ε=0.01, could reach ~1.1–1.3.

### V4 Learnings (completed — 8 experiments)

**Best from V4**: warm start from pax2a → ε=0.1 → ε=0.01 → hybrid_ratio ε=0.01
- Final: log_specificity=1.847, T=3.447, B=1.600, T_B_ratio=6.3× (exp_20260323_132413)
- This is the `best_sequence.fasta` warm-start for V5

**Key findings from V4:**
1. **pax2a endogenous start is the winning basin** — random seeds give T~0.04 at start; pax2a TSS
   region contains functional MHB regulatory grammar recognized by DanioDecima
2. **Two-phase ε alternation discovered autonomously**: loose ε → find good basin → tight ε → sharpen
3. **`log_gap` objective is a double-log** — T and B are already log(1+count), so
   `log(T+ε) - log(B+ε)` has no physical meaning. **V5 uses `simple` objective = T - B directly.**
4. **Improvement-based early stopping** replaces absolute thresholds. Old absolute checks killed
   valid runs when ε=0.01 suppressed T while specificity climbed.

### V5 Strategy (update as experiments complete)

**Starting point**: warm from V4 best (log_specificity=1.847, T=3.447)
**Primary goal**: explore `simple` objective (directly optimizes the eval metric)
**Secondary goal**: try other endogenous starts (en2a, gbx2) for basin diversity

**V5 early finding (first 4 experiments):**
- warm + simple ε=0.01 repeated 4× → log_specificity stayed at 1.8386 each time (no improvement).
- **Conclusion**: the V4 best sequence is already a local optimum for the `simple` objective.
  Warm-starting from it with `simple` cannot escape this basin.
- **Next priority**: explore **new starting basins** — endogenous en2a, gbx2, otx2b, or new random seeds.
  Basin diversity is the key variable (as in V3/V4).

**Recommended experiments (updated after early V5 findings):**
1. **endogenous en2a, simple** — new MHB marker basin with correct objective
2. **endogenous gbx2, simple** — another MHB marker basin
3. **endogenous otx2b, simple** — yet another basin
4. **random seed=73, simple** — known good basin from V3 (log_gap=0.972 with old metric)
5. **warm, simple** is now exhausted — do NOT repeat it

---

## Stopping Criteria

Stop when ANY of these is true:
- `log_specificity > 1.5` AND `T > 1.5` (beats baseline on both axes)
- 30+ experiments logged (sufficient for composite score calibration)
- All promising basins are exhausted (diminishing returns visible in results.tsv)
