# AutoDesign V8 Program: MHB @ 16hpf

**Target**: log_spec ≥ 1.9 AND T ≥ 3.0
**Record to beat**: log_spec=1.847, T=3.447 (V4/V5, pax2a basin, exp_20260323_132413)
**Budget**: 20 experiments maximum
**Model**: DanioDecima, 200bp synthetic sequence at MHB locus

---

## Section 1: Known Basins and Their Status

### en2a — ACTIVE, Stage C pending (TOP PRIORITY)

Three-stage path:
- Stage A (ε=0.1, 100 steps): exp_20260324_142255 — log_spec=0.637, T=0.970 — DONE
- Stage B (ε=0.01, 100 steps): exp_20260324_170132 — log_spec=0.482, T=0.681 — DONE
- Stage C (hybrid_ratio, 100 steps): warm from exp_20260324_170132 — **NOT YET RUN**

Stage A score (0.637) is essentially identical to V4 pax2a Stage A (0.637). If the pax2a
template holds, Stage C should reach log_spec ~1.5-2.0. This is the highest expected value
experiment available. Run it first, always.

Note: exp_20260324_172556 (log_spec=1.546) ran hybrid_ratio from Stage A (en2a r59), not
Stage B. That is an A→C shortcut. The full A→B→C path has never been completed on en2a.

### otx2b — LIKELY EXHAUSTED

- Peak: exp_20260324_144103 (warm from otx2b r95, hybrid_ratio) — log_spec=0.901, T=1.618
- Warm start from hybrid_ratio result with log_gap ε=0.01 degraded to log_spec=0.349 (exps 37, 38)
- Two consecutive warm starts returned identical log_spec=0.349 — EXHAUSTED signal
- Do not propose warm starts from otx2b unless new Stage C path is identified

### pax2a — NEEDS RE-SCREEN (40-step kill was premature)

- V7 exp_20260324_125221: killed at round 40, log_spec=0.021, T=0.055 — stopped_early
- But V4 data shows pax2a with ε=0.1 doesn't cross T=0.1 until round 60-70
- This was a premature kill. pax2a may be a viable basin that was never given enough steps
- Re-screen at 100 steps with checkpoints [60, 0.05] and [80, 0.15]

### gbx2 — NEEDS RE-SCREEN (40-step kill was premature)

- V7 exp_20260324_134606: killed at round 40, log_spec=0.014, T=0.093 — stopped_early
- V5 found gbx2 reached log_spec=0.938 with `simple` objective — a viable basin exists
- V7 used ε=0.1 (correct) but cut off at 40 steps (too early)
- Re-screen at 100 steps with checkpoints [60, 0.05] and [80, 0.15]

### pax2a (V4 basin, exp_20260323_132413) — EXHAUSTED

- V5 ran 7+ warm starts on this sequence; all returned to log_spec=1.847-1.847
- Confirmed exhausted by V5. Do not warm-start from this sequence or any derivative of it.

### fgf8a — STRUCTURAL FAILURE

- exp_20260324_202514: log_gap ε=0.1, 100 steps, T=0.090, log_spec=0.041 — stopped_early
- No ramp at any point in the trajectory. Do not retry.

### pax5 — STRUCTURAL FAILURE

- exp_20260324_140637: log_gap ε=0.1, 100 steps, T=0.094, log_spec=0.033 — stopped_early
- No ramp at any point in the trajectory. Do not retry.

### random seed=42 — STRUCTURAL FAILURE (at this stage)

- exp_20260324_163330: log_gap ε=0.1, 100 steps, T=0.201, log_spec=0.035 — stopped_early
- Note: T=0.201 is borderline. If P0-P2 experiments exhaust, this may be worth a second attempt.

---

## Section 2: Priority Queue

Execute experiments strictly in this order. Do not deviate unless a result changes the analysis.

### P0: en2a Stage B→C (run this first, always)

**Experiment 1** (highest priority):
```json
{
  "start_type": "warm",
  "warm_start_id": "exp_20260324_170132",
  "objective": "hybrid_ratio",
  "epsilon": null,
  "n_steps": 100,
  "rationale": "en2a Stage C — the only remaining untested step in the A→B→C path"
}
```

Expected outcome: log_spec ~1.5-2.0. If log_spec ≥ 1.9 AND T ≥ 3.0, V8 succeeds. Stop and report.

If Experiment 1 reaches log_spec ≥ 1.0 but not the target, run one warm start with log_gap ε=0.01 to further sharpen, then hybrid_ratio again.

If Experiment 1 returns log_spec < 0.5 or degrades from 0.482 (Stage B baseline), mark en2a Stage C EXHAUSTED and proceed to P1.

### P1: pax2a and gbx2 Re-Screens at 100 Steps

**Experiment 2**:
```json
{
  "start_type": "endogenous",
  "start_gene": "pax2a",
  "objective": "log_gap",
  "epsilon": 0.1,
  "n_steps": 100,
  "early_stop_checkpoints": [[60, 0.05], [80, 0.15]],
  "rationale": "pax2a re-screen — 40-step kill in V7 was premature"
}
```

**Experiment 3**:
```json
{
  "start_type": "endogenous",
  "start_gene": "gbx2",
  "objective": "log_gap",
  "epsilon": 0.1,
  "n_steps": 100,
  "early_stop_checkpoints": [[60, 0.05], [80, 0.15]],
  "rationale": "gbx2 re-screen — 40-step kill in V7 was premature; V5 found this basin viable"
}
```

For any gene reaching T > 0.5 at step 60: continue to full 100 steps, then apply the three-stage template (A→B→C).

### P2: Three-Stage Template on P1 Survivors

For each gene from P1 where the 100-step screen reaches log_spec > 0.3 and T > 0.5:

**Experiment N** (Stage B — sharpen):
```json
{
  "start_type": "warm",
  "warm_start_id": "<exp_id of P1 run>",
  "objective": "log_gap",
  "epsilon": 0.01,
  "n_steps": 100,
  "rationale": "Stage B: sharpen specificity after basin found in Stage A"
}
```

**Experiment N+1** (Stage C — recover T):
```json
{
  "start_type": "warm",
  "warm_start_id": "<exp_id of Stage B run>",
  "objective": "hybrid_ratio",
  "epsilon": null,
  "n_steps": 100,
  "rationale": "Stage C: recover T without losing specificity basin"
}
```

### P3: New Endogenous Starts (MHB markers not yet tried)

If budget remains after P0-P2, screen these genes — all are established MHB markers that
have never been tested in any AutoDesign version:

```json
{"start_gene": "wnt1",  "objective": "log_gap", "epsilon": 0.1, "n_steps": 100,
 "early_stop_checkpoints": [[60, 0.05], [80, 0.15]]}
{"start_gene": "her5",  "objective": "log_gap", "epsilon": 0.1, "n_steps": 100,
 "early_stop_checkpoints": [[60, 0.05], [80, 0.15]]}
{"start_gene": "drd1a", "objective": "log_gap", "epsilon": 0.1, "n_steps": 100,
 "early_stop_checkpoints": [[60, 0.05], [80, 0.15]]}
```

Run in parallel if infrastructure allows; otherwise run sequentially and kill any with
T < 0.05 at round 60 (structural failure — do not give them extra steps).

---

## Section 3: Hard Rules

**Local optimum rule** (most important):
If a warm start returns log_spec within ±0.001 of the sequence it warmed from, the base
sequence is at a local optimum. Mark it EXHAUSTED. Do not propose another warm start from
it — not with a different ε, not with a different objective, not repeated. Record its status
as EXHAUSTED in the results log and move on.

This rule applies regardless of how promising the base sequence appeared. The V7 bug that
consumed 18 experiments was equivalent to violating this rule on exp_172556.

**No re-screening structural failures**:
fgf8a and pax5 are confirmed structural failures — T < 0.05 at round 60 with ε=0.1.
Do not retry them under any circumstances.

**Stage ordering for three-stage template** (A→B→C):
- Stage A (ε=0.1 or `simple`): bootstrap T. Run until T > 0.5 or 100 steps, whichever is later.
- Stage B (ε=0.01): sharpen specificity. Warm from Stage A result. Expect T to drop; this is expected.
- Stage C (hybrid_ratio): recover T. Warm from Stage B result. Do not warm from Stage A directly.

The one exception: if Stage B clearly degrades (log_spec falls below 50% of Stage A), it
is acceptable to attempt Stage C from Stage A directly. Document this deviation explicitly.

**warm_start_id must be exact**:
Always specify `warm_start_id` as the full experiment ID (e.g., `"exp_20260324_170132"`).
Round suffixes like `_r59` are also supported (e.g., `"exp_20260324_142255_r59"` for the
round-59 checkpoint). Never rely on `best_sequence.fasta` for warm starts — always name the
specific experiment explicitly. The bug that caused 18 wasted experiments in V7 was that
`best_sequence.fasta` was used instead.

**Checkpoint-based early stopping**:
Use `[[60, 0.05], [80, 0.15]]` for all endogenous re-screens (P1). These mean:
- Kill at round 60 if log_spec < 0.05
- Kill at round 80 if log_spec < 0.15
Do not use more aggressive checkpoints. The 40-step kills in V7 iterations 1-3 were
premature and likely discarded viable basins.

---

## Section 4: Stopping Criteria

**Success** (stop, report results, proceed to selection):
- log_spec ≥ 1.9 AND T ≥ 3.0

**Abandon basin**:
- 2+ consecutive warm starts returning log_spec within ±0.001 of each other
- Mark basin EXHAUSTED; do not revisit

**Experiment budget**:
- Hard limit: 20 experiments
- If budget is exhausted without reaching the target, report the best result achieved
  with full per-celltype DanioDecima profile and flag for wet-lab hand-off

**After success or budget exhaustion** — run selection procedure:
1. Filter all experiments: log_spec > 1.5 AND T > 1.0
2. For each survivor: pull full per-celltype DanioDecima profile at 16hpf
3. Apply imaging criteria:
   - max_OT (brightest off-target) < T × 0.5
   - n_bright (off-targets > 1.0) ≤ 3
   - Hindbrain / midbrain off-target < 1.0
4. Rank by log_spec; report top 3 with profiles; flag Tier 2 violations as caveats
