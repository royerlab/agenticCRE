# Objective Harness: Definitions and Assumptions

**Status**: reference for the Methods section
**Scope**: the zebrafish Decima design path (`decima_optimize` / `optimize_sequence(model='decima')`)
**Written**: 2026-08-27

This document states what the objective function computes, what the harness assumes, and
which choices are policy rather than necessity. Every number below was measured or read
from the code. The file records the decisions so the Methods section can cite one source.

Related: [objective function evaluation protocol](../lessons/objective-function-evaluation-protocol.md)
(mandatory per-celltype analysis after any run) and
[objective function reference](../research/objective-functions/OBJECTIVE_FUNCTION_REFERENCE.md)
(the 8-way MHB benchmark).

---

## 1. The oracle task axis

The Zebrahub Decima checkpoint predicts one value per task head. Measured by reading
`data_out_..._Human_Decima_0.h5ad` on 2026-08-27:

| Property | Value |
|---|---|
| Task heads | 304 |
| Distinct anatomy labels | 154 |
| Timepoints | 10 (`10hpf 12hpf 14hpf 16hpf 19hpf 24hpf 2dpf 3dpf 5dpf 10dpf`) |
| Heads per (label, timepoint) pair | exactly 1, for all 304 pairs |
| Occupancy | 304 of 1540 possible pairs (19.7%) |

Three consequences follow, and they shape every choice in this document.

**A target is one head.** The harness filters on both label and timepoint, so a target
resolves to a single head. `target_mean` is therefore a mean over one value. It has no
averaging to suppress that head's noise. The background at 16hpf averages 24 heads.

**Most labels exist at one timepoint only.** 80 of 154 labels (52%) appear at exactly one
timepoint. No label appears at all ten. The widest coverage is `notochord` with 8.

| Timepoints present | 1 | 2 | 3 | 4 | 5 | 6 | 8 |
|---|---|---|---|---|---|---|---|
| Labels | 80 | 33 | 22 | 9 | 6 | 3 | 1 |

**The menu at one timepoint is small.** 25 of 154 labels exist at 16hpf. A multi-target
request that names arbitrary cell types will often include absent ones.

Labels with the widest temporal coverage, which are the only ones where a temporal
objective is mostly real data:

| Label | Timepoints |
|---|---|
| notochord | 10, 12, 14, 16, 19, 24 hpf, 2dpf, 5dpf |
| neural crest | 12, 14, 16, 19, 24 hpf, 3dpf |
| periderm | 12, 14, 16, 19, 24 hpf, 5dpf |
| epidermal cell | 14, 19, 24 hpf, 3dpf, 5dpf, 10dpf |
| paraxial mesoderm, tail bud, somite, myotome, pharyngeal arch, otic vesicle | 5 each |

The DanioCell checkpoint uses different obs columns (`identity.super`, `stage.group`) and a
different head space. Never quote a number from one checkpoint against the other. Name the
checkpoint in every figure caption.

---

## 2. Single-target objectives

`T` is the mean prediction over target heads. `B` is the mean over background heads.
`ε = ratio_epsilon = 0.1`. Higher is better in every mode.

| Mode | Formula | Notes |
|---|---|---|
| `log_gap` (default) | `log(T+ε) − log(B+ε)` | Default for imaging and transgenic reporters |
| `simple` | `T − B` | Largest raw gap, weaker specificity |
| `target_only` | `T` | Ignores background |
| `hybrid_ratio` | `T / (B+ε)` | Also accepted as `hybrid_weighted_ratio` |
| `min_gap` | `T − max_k(B)` | Worst-offender penalty |
| `two_phase` | `simple`, then `hybrid_ratio` after `phase_switch_round` | Two scales in one run |
| `bent_min_gap` / `bent_mean_gap` / `bent_offtarget_gap` | bending function `g(x) = x − factor·(exp(−x)−1)` | CODA-style bending |
| `similarity_weighted` | `T − w·B`, `w` from a cell type similarity matrix | |

Background is every head at the target timepoint that is not a target. Off-target activity
at *other* timepoints is not scored in this mode. A sequence specific at 16hpf and bright
everywhere at 24hpf receives the same score as one that stays clean. Use the temporal
objective when cross-timepoint leakage matters.

**Epsilon dominates the low end.** At endogenous activity (`T≈0.2`, `B≈0.05`),
`log_gap = log(0.3) − log(0.15) = 0.69`. With `ε=0.01` the same predictions give `1.25`.
At synthetic activity (`T≈7`) the epsilon is negligible. Endogenous and synthetic `log_gap`
values are therefore compressed by different amounts. State this wherever both appear on
one axis.

**An unrecognised mode raises.** The scoring cascade ends in a branch that computes `T − B`,
which is also the legitimate `simple` branch. The harness validates the mode name against a
whitelist before loading the model, so a typo cannot produce a `simple` run labelled as
something else. Every result carries `objective_mode`.

---

## 3. Multi-target objectives

A multi-target design asks for one sequence active in K cell types at one timepoint.
Supported for `log_gap`, `simple` and `target_only`. The other modes fold the off-target set
in ways that are not separable per target, so the harness refuses them for K>1 rather than
approximating.

### 3.1 Aggregation: soft-min

Each target gets its own gap against its OWN background mean. For a target keyed
(cell type, stage) that background is the other cell types AT THAT SAME STAGE:

```
gap_k = log(T_k + ε) − log(B_k + ε)        # log_gap
gap_k = T_k − B_k                           # simple
gap_k = T_k                                 # target_only
```

`B_k` is the mean over `background_groups[k]`, which `resolve_targets` returns keyed exactly
like the target groups. With one stage, or with cell-type-keyed groups and no
`background_groups`, every `B_k` is the same pooled mean and the arithmetic is the
single-target one head for head.

**Corrected 2026-09-17.** Until that date every `gap_k` used one pooled `B` averaged across
all requested stages. Expression level carries a global stage trend, so the per-stage gaps
then differed by that trend rather than by specificity, and the soft-min reported the
earliest bin as the worst target even where specificity was identical in every bin.

The size of the change, on the four DanioCell bins of the 10-48 hpf request (` 10-12` /
` 14-21` / ` 24-34` / ` 36-46`). Read the table with its provenance in hand: the head
indices and the background head counts are real, 12 / 73 / 90 / 95 against a pooled 270,
read off the rep0 DanioCell head table. The prediction VALUES are not. They are a synthetic
background ladder spanning 20x (`B` = 0.1 / 0.5 / 1.0 / 2.0) with the target held at exactly
5x its own bin's background, chosen to make the effect legible at one glance. The real stage
trend is smaller, and section 5 item 9 measures the same thing on real predictions.

| Background rule | ε | Four gaps | Spread | Soft-min names |
|---|---|---|---|---|
| Pooled, all stages | 0.1 | −0.7551 / +0.7113 / +1.3850 / +2.0683 | 2.8234 | ` 10-12` |
| Same-stage (current) | 0.1 | +1.0986 / +1.4663 / +1.5339 / +1.5706 | 0.4720 | ` 10-12` |
| Same-stage (current) | 0.0 | +1.6094 in all four bins | 0.0000 | tie |

Uniform 5x specificity is the case where the four gaps ought to be equal, and at ε=0 they
are, at log 5 = 1.6094. The same-stage rule cuts the spread by 5.98x. The epsilon accounts
for the 0.4720 that survives at ε=0.1: `log(5B+ε) − log(B+ε)` still depends on `B`, and ε
bites hardest where `B` is smallest. Section 5 item 9 measures that residual on real
predictions and gives the epsilon that removes it.

**How to tell whether a stored result predates the fix.** Every multi-target result carries
`per_target`, one entry per group, each with `background_mean` and `n_background`. Read those:

- Post-fix, a multi-stage result has `n_background` differing across the stage keys (12 / 73
  / 90 / 95 for the four-bin request) and none of them equal to the pooled 270. The
  `background_mean` values differ too.
- Pre-fix, every group carries the identical `background_mean`, equal to the top-level
  `background_mean`, and the identical `n_background`, equal to the pooled count.

Any four-bin result recorded before 2026-09-17 was scored against the pooled mean. Its
`best_score` and its ranking of which bin is worst both need re-deriving before they go into
a figure or a selection. Single-stage and single-target results are unaffected, because
there the pooled and same-stage background sets are the same heads.

The gaps combine with a soft-min (log-sum-exp), sharpness `β = softmin_beta`, default 4.0 (swept — see section 5 item 7):

```
score = −(1/β) · log( Σ_k exp(−β · gap_k) )
```

`β → 0` approaches the mean. `β → ∞` approaches a hard minimum. For K=1 the expression
returns `gap_1` exactly, so single-target runs are numerically identical to the
single-target path. The implementation shifts by the maximum before exponentiating, so
large negative gaps do not overflow.

**Why not a mean.** A mean cannot distinguish a balanced design from one that abandoned a
target. With two targets, background 0.05 and `simple` gaps:

| Design | Per-target T | Gaps | Mean | Soft-min (β=6, as measured) |
|---|---|---|---|---|
| Balanced | 1.0, 1.0 | 0.95, 0.95 | 0.950 | 0.835 |
| Lopsided | 1.9, 0.1 | 1.85, 0.05 | 0.950 | 0.050 |

The mean scores both at 0.950. The soft-min separates them by a factor of 17. Because the
optimizer maximises the score, a mean lets it abandon a hard target and go tall in an easy
one; the soft-min makes the worst target drive the gradient. This is the same lesson the
[evaluation protocol](../lessons/objective-function-evaluation-protocol.md) records as
failure mode 4, "aggregate metric deception", applied to the target axis instead of the
background axis.

### 3.2 Background excludes every target

With K targets, background is every head at that timepoint that belongs to no target group.

Keeping the single-target rule (all heads except the one target) would place the other K−1
targets inside the background set, and the objective would push them up as targets and down
as background at once. If the background were aggregated with a maximum, the background
maximum would be one of the targets, giving
`score ≈ log(mean(T)) − log(max(T)) ≤ 0` regardless of sequence quality. A degenerate
default of this shape is already on record for the CATlas path, where an all-other-tracks
background pinned T=B and returned `-0.0000` as a success.

The harness also refuses a run where no background head remains after the exclusion. A
specificity objective needs at least one off-target head.

### 3.3 Degraded mode: report and proceed

A requested cell type that has no head at the requested timepoint is **dropped from the
objective**. It is never scored as zero. An absent head is missing data; a zero would be a
fabricated measurement, and the optimizer would treat it as a real trough.

Resolution runs once, before the first forward pass:

1. Resolve every requested name to head indices. Matching is exact, not substring.
2. If zero targets resolve, refuse. The error carries the timepoint's full vocabulary, so
   the caller can correct a name without another tool call.
3. If some targets resolve, optimize those and report the rest.
4. If no background head remains, refuse.
5. Stamp the payload so a downstream summary cannot claim more than happened:
   `n_targets_requested`, `n_targets_optimized`, `targets_requested`, `targets_optimized`,
   `targets_dropped`, `targets_dropped_reason`, `per_target_T`, `multitarget`,
   `softmin_beta`, and where applicable `targets_substituted`, `targets_duplicate`,
   `needs_biological_judgement`, `near_misses`.

Per-target activity is obtained by re-scoring the peak sequence in one extra forward pass
after the optimization finishes. That pass is guarded: if it fails, `best_sequence` and
`best_score` are still returned and `per_target_error` records why per-target activity and
the dark-target check are unavailable. A completed run is never discarded for a reporting
failure.

This is consistent with the repository's commit-never-defer rule. That rule forbids
stalling to ask the user which cell type they meant. Here the vocabulary answer is already
known, so there is nothing to ask: dropping and reporting is a commitment, and refusing
under rules 2 or 4 reports a determinate finding.

### 3.3.1 Near-miss handling: orthographic only

An unresolved name gets a ranked near-miss list (`difflib` string similarity against the
timepoint vocabulary). The harness applies an automatic rename only when the top candidate
scores at least 0.85 **and** leads the runner-up by at least 0.10. Those renames appear in
`targets_substituted`, never inside `targets_optimized` alone: a substitution is a
different experiment from the one requested.

Every other unresolved name is returned in `needs_biological_judgement`, for a caller with
domain knowledge to decide. Names appear there **whether or not they have a similar-looking
candidate**, and `candidates` may be an empty list. Gating that field on the suggestion
cutoff would use string distance to decide which names deserve biological attention, which
is the one thing string distance cannot do: in the table below `kidney`, `eye` and `blood`
all score below the cutoff while `cardiomyocyte` scores above it and points at the wrong
tissue.

A second spelling of a label already in the target set is reported in `targets_duplicate`,
not `needs_biological_judgement`. It is a duplicate, not a biology question.

**The threshold is set where it is because string similarity does not track biology.**
Measured against the real 16hpf vocabulary on 2026-08-27:

| Requested | Top string match | Score | Correct label | Verdict |
|---|---|---|---|---|
| `notocord` | `notochord` | 0.941 | `notochord` | typo, safe to apply |
| `neural tubes` | `neural tube` | 0.957 | `neural tube` | safe |
| `somites` | `somite` | 0.923 | `somite` | safe |
| `midbrain-hindbrain boundary` | `midbrain hindbrain boundary` | 0.963 | same | safe |
| `cardiomyocyte` | `myotome` | 0.500 | `heart` | heart vs skeletal muscle |
| `cardiac muscle cell` | `adaxial cell` | 0.645 | `heart` | adaxial is slow-muscle precursor |
| `pancreas` | `neural crest` | 0.500 | none exists | must drop |
| `kidney` | `periderm` | 0.429 | `pronephros` | correct label does not rank |
| `eye` | — | 0.286 | `optic vesicle` | not found by similarity |
| `blood` | — | — | `hematopoietic system` | not found by similarity |
| `MHB` | `heart` | 0.250 | `midbrain hindbrain boundary` | abbreviation, scores near zero |

A threshold low enough to catch the synonyms (0.5–0.65) would silently substitute skeletal
muscle for heart. Do not lower `AUTO_SUBSTITUTE_MIN_SCORE` to cover synonyms. Synonym
resolution needs biological knowledge or an ontology crosswalk, not string distance. The
zebrafish checkpoint uses ZFA-style anatomy labels rather than CL terms, so the existing
mammalian cell-type crosswalk does not apply to it.

Agent-facing behavior is specified in `MULTITARGET_RESOLUTION_PROTOCOL`
(`src/agenticcre/sdk/prompts.py`): headless runs commit to a decision and record the
reasoning (requested name, whether an equivalent label exists, substitute-or-drop, and what
the design can no longer claim); interactive runs may fire one `AskUserQuestion` with the
real candidate labels as options, but only for genuine ambiguity.

### 3.4 The activity gate

`rank_pareto` applies a hard floor on target activity before ranking. The floor is
`target_floor = 0.5`, tested against the **aggregate** `target_mean`.

This is a deliberate choice, not an oversight. The multi-target case that motivates the
feature is closely related cell types — `neural tube` and `spinal cord neural tube` are both
in the 16hpf menu — which co-express by construction. Requiring every target to clear the
floor independently would reject designs for no biological reason.

An aggregate hides zeros, so the harness reports per-target activity alongside it and sets
a non-blocking flag:

```
cutoff = max(0.5 · mean(T_k), 0.2)
dark_targets = [k for k in targets if T_k < cutoff]
```

The `0.2` term is the endogenous activity ceiling on both checkpoints; a target below it
would be invisible in a reporter assay. The flag does not change `below_floor` or Pareto
membership. It exists so the 0.95/0.10 case cannot pass unnoticed:

| K | Per-target T | Aggregate | Gate | `dark_targets` |
|---|---|---|---|---|
| 2 | 0.95, 0.10 | 0.525 | passes | `["dark"]` |
| 4 | 1.60, 0.15, 0.15, 0.15 | 0.513 | passes | 3 flagged |
| 2 | 1.05, 0.95 | 1.000 | passes | none |

---

## 4. Reported scores

`best_score` and `best_sequence` are the **trajectory peak**, not the final round. The ISM
loop applies its best per-round mutation unconditionally, so a run that plateaus or drifts
after peaking would otherwise return a worse sequence than it found. The final round is
preserved separately as `final_round_score` and `final_round_sequence`.

For `two_phase`, the peak is tracked only after the phase switch. Rounds before the switch
were scored by a different objective, and the two scales are not comparable.

`start_score` uses the same objective as the run. Where the objective does not support the
mode, `start_score` and `improvement` are `None` rather than a number that mixes scales.

`optimize_sequence` dispatches to two backends whose keyword sets differ. Neither accepts
`**kwargs`, so a forwarded stray key would raise an unexpected-keyword `TypeError` that the
tool registry turns into a soft `{"error": ...}` dict — a partial-looking result rather than
a rejected call. The dispatcher therefore drops the other backend's keys and reports them in
`ignored_args`. Decima-only keys include `softmin_beta`, `timepoint` and the scaffold and
temporal parameters; gReLU-only keys include `seed`, `organism`, `off_target_celltypes`,
`element_window` and `batch_size`. Notably `seed` passed to Decima is dropped and reported,
because Decima has no RNG seed (see item 5 below).

**Scores are not comparable across:** objectives, reporter scaffolds, or checkpoints.
`decima_optimize_seeds_wait` enforces the first case: when its arms used different
objectives it returns `best_seed: null` plus `best_seed_per_objective`, because ranking a
log-ratio against a raw difference would crown whichever objective has the larger numeric
range.

---

## 5. Assumptions and limitations

State these in the Methods section.

1. **One head per target.** No noise averaging on the target side. Background averages
   24 heads at 16hpf. Target and background estimates therefore have different variance.
2. **Exact name matching.** A label from the other checkpoint's vocabulary, or a colloquial
   name, resolves to nothing. The harness reports the available vocabulary; it does not
   guess.
3. **Same-timepoint background only.** Cross-timepoint leakage is unscored outside the
   temporal objective.
4. **`ε = 0.1` compresses the low end**, non-linearly and unequally between endogenous and
   synthetic activity.
5. **Random starts are not varied.** `generate_random_sequence` is seeded at 42 and
   `decima_optimize` does not expose a seed, so every random-start arm in a grid is the
   same molecule. Arms differ by objective or by start sequence, not by random draw. Do not
   describe such a grid as replicate seeds.
6. **The temporal objective refuses partial coverage.** It validates up front and raises if
   the target is missing at any requested timepoint, listing the available timepoints. Given
   that 52% of labels exist at one timepoint only, most multi-timepoint requests will be
   refused. That is refuse-all, not proceed-on-survivors: a deliberate difference from the
   multi-target rule in 3.3, because a trajectory with holes has no defined shape.
7. **Soft-min `β = 4.0` is the swept default.** It was originally set to 6.0 to sit
   between a mean and a hard minimum, without measurement. It has since been swept
   against design outcomes: 33 ISM runs, `β ∈ {1, 2, 4, 6, 10, 20, exact minimum}` ×
   three target-pair conflict regimes at 16hpf, plus a K=3 block and a three-start
   replication block, all `log_gap`, real reporter scaffold, 40 rounds each at an
   identical 24,001 oracle calls (`analysis/multitarget-beta-sweep/`).

   Arms were scored on `min_k T_k`, never on the soft-min value itself: at fixed
   predictions the soft-min falls monotonically in β, so ranking on it orders the arms by
   β and would have concluded "the exact minimum wins everywhere" from an aggregation
   constant. That is the same failure the `best_seed` fix removed.

   Paired over three start sequences on the hardest pair (`notochord` + `heart`):

   | contrast | per-start Δ min(T_k) | mean | 95% CI | same sign |
   |---|---|---|---|---|
   | `β=4` − `β=6` | +0.154, +0.113, +0.069 | **+0.112** | [+0.007, +0.218] | 3/3 |
   | `β=4` − `β=1` | +0.225, +0.210, +0.157 | **+0.197** | [+0.110, +0.285] | 3/3 |
   | `β=6` − `β=1` | +0.071, +0.096, +0.088 | +0.085 | [+0.053, +0.117] | 3/3 |

   `β=4` wins on every start and more than doubles the gain that had justified `β=6` over
   a near-mean aggregation. The plateau rule independently selected `β=4` on two of the
   three difficulty levels, including the hardest.

   β rebalances rather than lifts: on the conflicting pairs the strong target *falls* as β
   rises while the weak one rises. All targets stay above the 0.5 gate here, so the trade
   is acceptable, but it is a trade.

   What this does not establish. The `β=4` − `β=6` interval's lower bound is **+0.007 at
   n=3** — supported, not settled. **Nothing above `β=6` is resolved**: the exact minimum
   minus `β=6` is +0.108 [−0.172, 0.388], sign-unstable across starts, needing 18 starts
   per arm to separate. The exact minimum is also the least reproducible arm (across-start
   SD 0.085 against 0.013 at `β=6`) and the only one that stalled — 5 non-improving rounds
   at K=3, the flat-gradient-on-a-tie case (`soft_min([0.7,0.7], β=6)` = 0.584 against an
   exact minimum of 0.700).

   Measured at **40 ISM rounds, which is not convergence** (log_gap rises to ~50 on this
   scaffold). One objective, one timepoint, one scaffold, Zebrahub only.

   `β` is inert for K=1, so no single-target design or figure is affected by this default.
   If you change it, re-run the sweep: the value is evidence, not taste.
   `tests/unit/test_multitarget_objective.py` pins all five declarations.
8. **The `dark_target` cutoff is a heuristic**, not a calibrated detection threshold.
9. **`ratio_epsilon` biases the stage ranking, and the package default 0.1 is not the right
   value for a four-bin request.** With same-stage backgrounds the gap is
   `log(T+ε) − log(B+ε)`, which equals `log(T/B)` only at ε=0. For ε>0 the gap of a bin with
   a small `B` is pulled down further than the gap of a bin with a large `B`, so the soft-min
   can name the dimmest bin rather than the least specific one.

   Measured on the rep0 DanioCell prediction table, all 28,201 gene columns, using real
   notochord `T` and the real same-stage background `B` in each of the four bins. Ground
   truth is the bin with the smallest `T/B`; a correct objective names that bin.

   | ε | soft-min names the least-specific bin | full four-bin order preserved | bright/dim |
   |---|---|---|---|
   | 0.0 | 1.0000 | 1.0000 | 1.00 |
   | 0.001 | 0.9984 | 0.9945 | 1.05 |
   | 0.003 | 0.9946 | 0.9853 | 1.14 |
   | **0.01** | **0.9856** | **0.9618** | **1.46** |
   | 0.02 | 0.9766 | 0.9393 | 1.88 |
   | 0.03 | 0.9702 | 0.9238 | 2.29 |
   | 0.05 | 0.9614 | 0.9014 | 3.07 |
   | 0.1 (default) | 0.9458 | 0.8637 | 4.95 |
   | 0.3 | 0.9168 | 0.7957 | 11.58 |

   The `bright/dim` column is the second half of the trade. It is the ratio of the `log_gap`
   of a bright window (`T`=5.0, `B`=1.0) to that of a dim window (`T`=0.05, `B`=0.01). Both
   are exactly 5x specific, so 1.00 means the objective cannot tell a design a microscope
   will see from one it will not. A nonzero ε is what makes absolute brightness count, and
   that is why ε=0 is not simply better.

   At the default ε=0.1 the soft-min names the wrong bin for 5.42% of gene columns and gets
   the full four-bin order wrong for 13.63%. At ε=0.01 those fall to 1.44% and 3.82%, a 3.8x
   and 3.6x reduction, while a 1.46x preference for the bright design survives.

   A worked single case, the real `noto` column at ε=0.1. True specificity rises across the
   bins, 1.51x / 3.02x / 3.37x / 5.56x, so the gaps should rise too. They read
   +0.4078 / +1.0343 / +1.0296 / +1.2635: bins two and three are inverted, because
   ` 24-34` carries `B`=0.3138 against ` 14-21` at `B`=0.8872. At ε=0.01 the same column
   reads +0.4132 / +1.0970 / +1.1940 / +1.6535, in the correct order.

   **Measure the residual as a ratio, not as a spread.** `max(gap) / min(gap)`
   is 1.0 at ε=0 under uniform specificity and rises with ε without ever falling
   back, up to a ceiling of the largest background mean over the smallest. The
   absolute spread does not behave that way: it peaks near the scale of the
   background levels and then narrows again, because a large ε drives every gap
   toward zero. A spread that narrows at large ε reports a vanishing gap, and the
   ratio keeps rising through the same range.

   **Which bins a batch task actually occupies matters less than it looks.** Nine of the 12
   wet-lab tasks have no target head in ` 10-12` at all, the thinnest and dimmest bin, so they
   score three groups rather than four (verified from `daniocell_target_heads` in
   the batch's `tasks.jsonl` (not tracked); the exceptions are G07-pacsin3, T02 and T03).
   That only moves the ε=0.1 hit rate from 0.9458 to 0.9552 and the order rate from 0.8637 to
   0.9239, so the recommendation is the same for both shapes.

   **ε=0 is not numerically safe.** The runtime refuses a group whose background set is
   empty, and `MIN_GROUP_BACKGROUND_HEADS` flags a group below 5 heads, but neither covers a
   non-empty background whose mean is exactly zero. At ε=0 that group yields
   `log(T) − log(0)` = `+inf`, which the soft-min reads as perfect specificity and therefore
   never selects, so the bin becomes invisible to the objective. A numpy `RuntimeWarning` is
   the only notice, and it is not an exception. If `T` is zero as well the gap is `inf − inf`
   = `nan`, the soft-min returns `nan`, and the run reports that as its score with no error
   at all. Both were reproduced through `_compute_multitarget_objective` on 2026-09-17. The
   smallest four-bin background mean on the real table is 7.227e-04 and the smallest single
   head prediction is 5.999e-06, so neither case occurs on the endogenous table; ε=0 rests
   on the model head staying strictly positive for designed sequences, which is unguarded.

   **Recommendation for the 12-task wet-lab batch: pass `ratio_epsilon=0.01`.** Do not change
   the package default of 0.1, which single-stage and single-target runs and every stored
   figure depend on. Scores at ε=0.01 are not comparable with scores at ε=0.1, so state the
   epsilon beside every reported gap, the same way the checkpoint and the scaffold are
   stated. `tests/unit/test_ratio_epsilon_stage_bias.py` pins the mechanism behind this
   table: equal gaps at ε=0 under uniform specificity, a residual bounded by `log` of the
   specificity and monotone in ε when measured as a ratio, and correct bin selection at
   ε=0.01 where the default gets it wrong.

---

## 6. Audit signatures

Checks for whether a recorded run hit a known defect, all of which are now fixed.

| Signature | Means |
|---|---|
| Result requested `log_gap` or `hybrid_ratio` but carries no `objective_mode` | Ran before the fix; may have scored as `simple` |
| Temporal trajectory contains exact `0.0` entries | Fabricated missing head (unreachable through the constructor, which validates first) |
| `best_seed` equals the first submitted arm every time | Ranked on the absent `final_score` key |
| `improvement` large and negative on a `log_gap` run | `start_score` computed with the `simple` formula |
| Multi-target result with no `targets_dropped` field | Predates the coverage contract |
| Multi-stage result whose `per_target` entries all carry the same `background_mean` and `n_background` | Scored against one pooled background across stages; predates the 2026-09-17 same-stage fix (section 3.1) |
| Multi-target result with no `ratio_epsilon` recorded | Epsilon unknown, so the gap cannot be re-derived and is not comparable with a run at a different epsilon (section 5 item 9) |
