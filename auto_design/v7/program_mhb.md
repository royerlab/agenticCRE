# AutoDesign Program: MHB Specificity @ 16hpf

**Version:** V7 (parallel screening + fixed exploitation template)
**Organism:** Danio rerio (zebrafish)
**Target:** midbrain-hindbrain boundary (MHB) at 16hpf
**Sequence length:** 200bp

---

## Goal

Design a 200bp synthetic DNA sequence for lightsheet fluorescence imaging of the
midbrain-hindbrain boundary (MHB) at 16hpf.

V7 uses a **two-tier approach**:

### Tier 1 — Optimization (what ISM maximizes)
`log_specificity = T - B_mean` is the optimization proxy. It is smooth, stable,
and ε-free. ISM runs use the three-phase objective template (see below) to push
log_specificity as high as possible.

### Tier 2 — Selection (what determines the final sequence for wet lab)
After optimization, candidates are filtered by **biological imaging criteria** that
log_specificity alone cannot capture:

| Criterion | Threshold | Why |
|-----------|-----------|-----|
| T (absolute expression) | > 1.5 | Must be bright enough to detect in lightsheet |
| max_OT (brightest off-target) | < T × 0.5 | No single cell type competes with MHB |
| n_bright (off-targets > 1.0) | ≤ 3 | Few spatially confusing signals |
| Hindbrain / midbrain off-target | < 1.0 ideally | Spatially adjacent structures are worst case |

**Why this separation matters**: B_mean is the geometric mean over ~24 background
cell types. One bright off-target (e.g., hindbrain at B=2.5) can be masked by 23
quiet ones, making log_specificity look good while the microscope image looks bad.
The Tier 2 criteria catch this.

**V7 optimization target**: log_specificity > 2.0 AND T > 1.5 (current best: 1.847).
**V7 selection target**: also passes all Tier 2 criteria above.

---

## Critical Distinction: Evaluation Metric vs. ISM Objective

These are **two different things**. Confusing them was V5's key mistake.

### Evaluation metric (always ε-free)
```
log_specificity = T - B
```
Where T = DanioDecima prediction for MHB, B = mean prediction across all other celltypes.
Both T and B are in log(1+count) units, so T - B = log count fold-change. ε-free.
**Always use this for reporting and comparing results.**

Interpretation:
- log_specificity > 1.0 → fold-change > 2.7× (strong; lightsheet-viable)
- log_specificity > 1.5 → fold-change > 4.5×
- log_specificity > 1.8 → fold-change > 6.0× (current V4/V5 best)
- log_specificity > 2.0 → fold-change > 7.4× (V7 target)

### ISM optimization objective (separate from the metric)
The objective is what ISM maximizes during each round. It can use ε to shape
gradients — this is valid, as long as **results are always reported in log_specificity**.

The objective is **not freely chosen per experiment** in V7. It follows a fixed
three-phase template (see below). This was the empirically validated sequence
from V4 and the key change from V5 (where the LLM chose objectives freely and
wasted runs trying different objectives on already-converged sequences).

---

## V7 Architecture: Two Phases

### Phase 1 — Parallel Screening (40 steps each)

Run all candidate starting sequences **simultaneously** for 40 steps using
`log_gap ε=0.1` (loose objective; bootstraps T without suppressing it).

**Why 40 steps, not 20:** ISM ramps up dramatically between rounds 20–30.
Cutting off at 20 produces false negatives — many viable basins appear flat at
round 20 but hit their inflection point at round 25–35.

**Evaluate each run at round 40:**

| Signature at round 40 | Classification | Action |
|-----------------------|----------------|--------|
| T > 0.3 AND delta_log_spec > 0.1 | **Promising** | Advance to Phase 2 |
| T 0.1–0.3 AND some upward trend | **Borderline** | Run 20 more steps; re-evaluate |
| T < 0.1 AND flat trajectory | **Structural failure** | Discard permanently; record in registry |

**Structural failure means:** the TSS window has no useful MHB regulatory grammar.
No objective or ε value will fix this. Do not retry with different parameters.

### Phase 2 — Three-Stage Exploitation (survivors only)

For each "promising" basin, apply the three-stage template **in order, without skipping:**

```
Stage A: 40 more steps, log_gap ε=0.1   →  grow T; push the basin ceiling
Stage B: warm start, 40 steps, log_gap ε=0.01  →  sharpen specificity; T will drop
Stage C: warm start, 40 steps, hybrid_ratio     →  recover T; maintain specificity
```

**Record global best (by log_specificity) after each stage.**

After Stage C, if log_specificity ≥ 2.0 AND T ≥ 1.5: experiment is successful.
If log_specificity 1.5–2.0: record as secondary result; do not warm-start further.
If log_specificity < 1.5: basin is weaker than V4; record and discard.

---

## Candidate Pool (Phase 1 Screening)

These are the sequences to screen in Phase 1. The column "tried before?" records
whether this candidate has ever received a `log_gap ε=0.1` bootstrap run.

| # | Start type | Gene / Seed | Why include | Tried with ε=0.1 before? |
|---|-----------|-------------|-------------|--------------------------|
| 1 | endogenous | pax2a | Known V4 winning basin (log_spec=1.847) | ✅ Yes — reference; do not skip |
| 2 | endogenous | gbx2 | Only other viable basin in V5 (T=2.18); never got ε=0.1 | ❌ No — V5 tried only simple + ε=0.01 |
| 3 | endogenous | fgf8a | MHB organizer; V5 used simple (T stayed 0.09, stopped_early) | ❌ No |
| 4 | endogenous | en2a | Core MHB marker; V5 used simple (T=0.09, stopped_early) | ❌ No |
| 5 | endogenous | otx2b | Anterior boundary; V5 used simple (T=0.08, stopped_early) | ❌ No |
| 6 | endogenous | pax5 | MHB marker; V5 used simple (T=0.05, stopped_early) | ❌ No |
| 7 | random | seed=73 | Best V3 basin (log_gap=0.972 with ε=0.1, 100 flat steps) | ❌ Never got two-phase template |
| 8 | random | seed=42 | Baseline seed; V3 gave weak result with ε=0.1 alone | ❌ Never got two-phase template |
| 9 | random | seed=108 | Decent V3 basin | ❌ No |
| 10 | random | seed=256 | V3 test basin | ❌ No |

**Key insight:** Candidates 3–6 failed in V5 because `simple` objective gives almost
no gradient when T~0.04 (T and B are both near zero, so T-B ≈ 0 throughout).
`log_gap ε=0.1` provides meaningful gradient signal even at these scales.
We do not know if these genes are structural failures — V5 never tested them with
the right objective.

---

## Your Role as Agent: Diagnose, Don't Enumerate

### What changed from V4/V5

In V4/V5, the agent's job was: "look at results.tsv, identify unexplored (start, ε, objective)
combinations, propose the next one." This led to:
- Trying every ε on already-converged warm sequences (useless)
- Repeating failed basins with marginally different parameters (useless)
- Rediscovering the two-phase template from first principles (slow)

In V7, the three-phase template is **fixed**. You do not choose objectives per-run.
Your job is:

1. **Read the 40-step trajectory** for each screening candidate (not just the final row)
2. **Classify each candidate**: promising / borderline / structural failure
3. **Apply the template** to promising candidates — one at a time, in Stage A → B → C order
4. **Diagnose unexpected failures**: if a Stage B or C run behaves differently than expected,
   describe what the trajectory shows and what it might mean

### Failure classification guide

Read the trajectory CSV for each screening run. Look at the T column over rounds.

| Trajectory shape | Classification | What it means |
|-----------------|----------------|---------------|
| T flat at 0.04–0.09, never moves | Structural failure | No MHB grammar; discard this gene |
| T flat at 0.04–0.09 but rounds 25–35 show slight uptick | Borderline | Run 20 more steps before deciding |
| T starts low but steadily climbs (even slowly) | Promising | The basin is finding signal; continue |
| T climbs then collapses | Parametric failure | ε too tight; try ε=0.1 if not already |
| T oscillates ±0.1 around a value | Plateau / local optimum | Record and move to warm stage |

### What to put in the `hypothesis` field

Instead of "I predict X because Y priors suggest Z," write:
- What you observed in the trajectory
- What failure type this looks like (structural / parametric / plateau)
- Why you are advancing or discarding this candidate

Example:
> "fgf8a screening: T climbed from 0.05 to 0.28 by round 35 (slow but real signal).
> Trajectory has an inflection around round 25. Classifying as borderline → advancing
> 20 more steps. If T > 0.3 at round 60, will proceed to Phase 2 three-stage template."

---

## What You Can Propose

For each experiment, choose from:
- **Phase 1 screening**: pick a candidate from the pool above; use `log_gap ε=0.1`, 40 steps
- **Phase 1 extension**: extend a borderline candidate by 20 more steps (same objective)
- **Phase 2 Stage A**: warm start from best Phase 1 result; `log_gap ε=0.1`, 40 steps
- **Phase 2 Stage B**: warm start from Stage A best; `log_gap ε=0.01`, 40 steps
- **Phase 2 Stage C**: warm start from Stage B best; `hybrid_ratio`, 40 steps

Do **not** propose:
- Different objectives on a sequence that has already plateaued (ineffective)
- Retrying a structural failure with a different ε (structural = no signal at all)
- New random seeds outside the candidate pool (exhaust the pool first)

---

## Results Ledger: `results.tsv`

**Columns:**
```
run_id | timestamp | start_type | start_ref | objective | epsilon | n_steps |
phase | log_specificity | T | B | T_B_ratio | n_bright | max_OT | status | hypothesis
```

The `phase` column is new in V7: `screen_40` / `screen_ext` / `exploit_A` / `exploit_B` / `exploit_C`

**What to look for:**
- Which screening candidates are promising vs structural failures?
- Is the three-stage template producing the expected trajectory (T grows in A, drops in B, recovers in C)?
- Is any basin exceeding log_specificity > 2.0?

---

## Prior Knowledge

### V4 results (8 experiments → best = 1.847)

The pax2a endogenous start with ε=0.1 was the only successful basin. The agent
discovered the three-stage template autonomously. Key lesson: endogenous starts
need `ε=0.1` first — `ε=0.01` suppresses T too aggressively for cold starts.

```
pax2a endogenous, ε=0.1  →  T=0.96, T/B=2.79×   (find basin)
         ↓ warm
ε=0.01                   →  T=0.55, T/B=3.05×   (sharpen)
         ↓ warm
hybrid_ratio              →  T=3.45, log_spec=1.847  (recover T)
```

### V5 results (27 experiments → stuck at 1.847)

- warm+simple repeated 7× → always 1.847 (confirmed local optimum)
- gbx2 endogenous+simple → log_spec=0.938 (only new basin; never got ε=0.1 treatment)
- All other endogenous genes → stopped_early (but all tried with `simple`, never `ε=0.1`)
- Lesson: **changing objective does not escape a local optimum**. The landscape is the constraint.

### Candidate registry (update as experiments complete)

| Gene / Seed | Screening result | log_spec at round 40 | Classification |
|-------------|-----------------|---------------------|----------------|
| pax2a | V4 known | ~0.4+ (extrapolated) | Promising ✅ |
| gbx2 | V5 partial | ~0.2 (simple only) | Likely promising ❓ |
| en2a | V5 failed | 0.04 (simple only) | Unknown with ε=0.1 ❓ |
| fgf8a | V5 failed | 0.04 (simple only) | Unknown with ε=0.1 ❓ |
| otx2b | V5 failed | 0.02 (simple only) | Unknown with ε=0.1 ❓ |
| pax5 | V5 failed | 0.01 (simple only) | Unknown with ε=0.1 ❓ |
| seed=73 | V3 partial | ~0.3 (ε=0.1 flat run) | Likely promising ❓ |
| seed=42 | V3/V4 partial | ~0.1 (ε=0.1 flat run) | Borderline ❓ |
| seed=108 | V3 partial | ~0.1 | Borderline ❓ |
| seed=256 | V3 partial | ~0.1 | Borderline ❓ |

Update this table as Phase 1 screens complete.

---

## Stopping Criteria

Stop when ANY of these is true:
- log_specificity ≥ 2.0 AND T ≥ 1.5 (V7 optimization target achieved)
- All 10 candidates screened AND all Phase 2 exploitations complete
- 30+ total experiments logged (sufficient to map the landscape)

---

## Tier 2 Selection (run after optimization is complete)

Once the loop finishes, apply these steps to select the final candidate(s):

1. **Filter by optimization threshold**: keep only experiments with log_specificity > 1.5 AND T > 1.0
2. **Pull per-celltype profile** for each survivor: run `decima_predict` on the final sequence
   and record the prediction for every cell type at 16hpf
3. **Apply Tier 2 criteria** (in order):
   - max_OT < T × 0.5 (no off-target within 2× of MHB signal)
   - n_bright ≤ 3 (few cell types above detection threshold 1.0)
   - Hindbrain and midbrain off-targets < 1.0 (spatially adjacent — worst case)
4. **Rank survivors** by log_specificity; flag any that fail Tier 2 criteria
5. **Report top 3 candidates** with full per-celltype breakdown for wet-lab hand-off

Note: if no candidate passes all Tier 2 criteria, report the best available with
a note on which criterion was violated. A sequence with log_spec=2.0 but n_bright=5
is still more useful than nothing — the wet lab can decide.
