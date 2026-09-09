# Multi-target soft-min `beta`: a sweep against design outcomes

**Status**: complete. 31 of 31 arms COMPLETED (array 35775457), every one
spending exactly 24,001 oracle calls over 40 ISM rounds.

**Headline**: raising `beta` from a near-mean (1) to the shipped default (6)
produces a real, replicated gain in the weak target's activity: paired over three
start sequences on the hardest pair, `min(T_k)` rises **+0.085, 95% CI
[0.053, 0.117]**, same sign on 3 of 3 starts. Raising it further buys nothing the
data can distinguish from zero. **The measurement supports `beta = 6.0` and does
not overturn it.**

**What is being measured**: `softmin_beta` in
`ZebrafishDecimaTools._compute_multitarget_objective`
(`src/agenticcre/tools/zebrafish_decima_tools.py:1716`), default `6.0`
(`src/agenticcre/tools/zebrafish_decima_tools.py:776`).
`docs/reference/objective-harness.md` section 5 item 7 records that the default
"has not been swept against design outcomes".

The full pre-registration is in [PLAN.md](PLAN.md), committed at `c21305d`
before the first arm ran.

---

## 1. The objective

K per-target gaps are aggregated by a soft-min
(`zebrafish_decima_tools.py:1765`):

```
score = -(1/beta) * log( sum_k exp(-beta * gap_k) )
```

`beta -> 0` approaches the mean over targets, `beta -> inf` the exact minimum.
Raising `beta` moves gradient weight from the mean onto the worst target.
`soft_min` returns its single value unchanged for K=1
(`zebrafish_decima_tools.py:576`), so `beta` has no effect on single-target runs.

---

## 2. Design as run

| Axis | Values |
|---|---|
| `beta` | `1, 2, 4, 6, 10, 20`, plus an **explicit exact hard minimum** |
| difficulty | EASY / MODERATE / HARD (K=2), plus a K=3 block |
| start sequence | `s0` for the grid; `s1`, `s2` for the replication block |

| Level | Targets | 16hpf heads | Start `min T` / `max T` | Start balance |
|---|---|---|---|---|
| EASY | `neural tube` + `spinal cord neural tube` | 74, 82 | 0.0372 / 0.0397 | 0.939 |
| MODERATE | `notochord` + `myotome` | 75, 72 | 0.0543 / 0.0814 | 0.667 |
| HARD | `notochord` + `heart` | 75, 67 | 0.0441 / 0.0814 | 0.542 |
| K3 | `notochord` + `myotome` + `heart` | 75, 72, 67 | 0.0441 / 0.0814 | 0.542 |

The difficulty ordering is present in the start sequence itself, before any
optimization: balance falls 0.939 -> 0.667 -> 0.542 across the three levels, and
on HARD the weak target's `log_gap` is **negative** at the start
(`heart` T=0.0441 against mean B=0.0472, gap -0.0213). The axis is a measured
property of the head space, not an assumption about biology.

Held fixed: real reporter scaffold (pIGLET14a + `beta_globin_min` +
mNeonGreen + SV40 polyA, resolved through `si3_config.resolve_scaffold("real")`),
`objective_mode="log_gap"`, `timepoint="16hpf"`, `ratio_epsilon=0.1`,
200 bp element, 40 ISM rounds, early stopping disabled so every arm spends the
same 24,001 oracle calls.

**31 runs**: 21 grid + 4 K3 + 6 replication. The replication block exists so the
inconclusiveness rule has a variance estimate; ISM is deterministic given its
start, so across-start spread is the only variance available.

### Why 40 rounds, and what that cost

40 rounds is 24,000 design oracle calls per arm, 40% of the SI-3 matched budget
of 60,000. The round count was chosen from a **measured** single-target ISM
trajectory on the same scaffold and start family
(`analysis/mhb-optimizer-benchmark/sequences/combined_trajectories.csv`):

| round | 1 | 10 | 20 | 30 | 40 | 50 | 75 | 100 |
|---|---|---|---|---|---|---|---|---|
| T | 0.041 | 0.064 | 0.243 | 0.800 | 1.011 | 1.371 | 1.290 | 1.217 |
| log_gap | 0.003 | 0.127 | 0.429 | 0.771 | 0.894 | 0.967 | 0.989 | 0.989 |

The sweep was first submitted at 20 rounds and **cancelled 90 seconds in**
(job 35775375) after this table was read: at round 20 the single-target
reference has T=0.243, barely off the 0.2 endogenous ceiling, so every arm would
have sat in the noise and a beta effect could not have been separated from a
budget effect. At round 40 the reference reaches T=1.011 and 90% of its
round-100 `log_gap`. That is the operating point where a multi-target trade-off
is a real choice.

What this costs: 40 rounds is not convergence. `log_gap` still rises to round 50.
Any statement below is about beta at 40 rounds, and an arm that would only
separate after round 50 is outside what was measured.

---

## 3. Pre-flight measurements (job 35775307, H200, 50 s)

`outputs/probe/probe.json`.

| Check | Result |
|---|---|
| worktree | `agenticCRE-beta-sweep/src/agenticcre/__init__.py` |
| checkpoint | Zebrahub, 304 heads, `zebrafish_anatomy_ontology_class_fine` + `timepoint` (V2 schema) |
| 16hpf vocabulary | 25 labels, matching `objective-harness.md` section 1 |
| every design label | resolves to **exactly one head**; no auto-substitution fired |
| background heads | 23 for K=2, 22 for K=3 |
| single forward pass | 0.234 s on an H200 -> **140.6 s per ISM round** (600 calls) |
| batched (bs=8) | 0.114 s per sequence, **2.06x** faster than serial |
| batch vs serial predictions | max abs diff **2.0e-5** |
| peak GPU memory | 24.3 GB |

The 2.06x batch speedup, not the 50-100x its docstring claims, is why this sweep
runs the **shipped serial ISM** rather than a batched reimplementation: the
available speedup is small and it is not free — batch and serial predictions
differ by 2e-5, which is enough to flip a near-tied mutation choice. Measuring a
reimplementation would not have measured the default.

### The hard-min arm is explicit, and it did not have to be

`soft_min` shifts by the maximum before exponentiating, so a large `beta` is
numerically safe. Measured against the exact minimum of the real HARD-level start
gaps:

| beta | 1 | 6 | 20 | 50 | 200 | 1000 | 1e6 |
|---|---|---|---|---|---|---|---|
| abs error vs `min(gaps)` | 5.9e-1 | 3.7e-2 | 5.0e-4 | 2.0e-7 | 0.0 | 3.5e-18 | 0.0 |

`soft_min([-800, 0.5], beta=1e6)` returns `-800.0` with no overflow. So
`beta=1e6` would have been a defensible stand-in for infinity. The sweep uses an
explicit `min()` anyway (installed by shadowing `soft_min` on the tools
instance, verified active in the probe: score `-0.0212787477976335` equals
`min(gaps)` exactly) so the arm means what its name says rather than resting on
this table.

The tied case is the one that matters for the stall gate:
`soft_min([0.7, 0.7], beta=6)` = 0.584 against an exact min of 0.7. Two tied
targets leave the soft-min strictly below the min and still responsive; the exact
minimum is flat there. That is the mechanism the stall gate looks for.

---

## 4. Outcome metrics: not the swept score

`beta` changes the soft-min value at fixed predictions, so ranking arms on
`best_score` ranks the aggregation constant. That is the error the parent PR's
`best_seed` fix removed, so no cross-arm comparison here uses it. It is recorded,
and panel d of the figure shows the ordering it would have produced, labelled as
an artifact.

Primary readout is `min_k T_k` on each run's peak element. Also recorded:
`balance = min T / max T`, `max(B)` over the 23 off-target heads, per-target `T`
for every target, the peak round, and the count of rounds whose best available
mutation improved the score by <= 1e-9.

Per-target `T` per round is reconstructed after each run by re-scoring the
trajectory CSV's element for every round (the shipped CSV carries only the
aggregate `target_mean`). The reconstruction is cross-checked against the
`per_target_T` the shipped code reports for the peak element; the smoke test
measured agreement to 0.0.

---

## 5. Results

All 31 arms completed. Every arm spent exactly **24,001** measured oracle calls
(600 per round x 40 rounds, plus the one peak re-score the shipped code performs),
so no arm had a compute advantage. The per-round per-target reconstruction agreed
with the shipped `per_target_T` to **0.0** on every run. Peak GPU memory was
24.31 GB on all 31.

![min(T_k), balance, max(B) and the soft-min score against beta](figures/beta_sweep.png)

### 5.1 EASY - neural tube + spinal cord neural tube

| beta | min(T_k) | max(T_k) | balance | max(B) | peak round | flat rounds | per-target T |
|---|---|---|---|---|---|---|---|
| 1 | 1.524 | 2.283 | 0.668 | 2.052 | 40 | 0 | neural tube 2.283, spinal cord neural tube 1.524 |
| 2 | 1.644 | 2.491 | 0.660 | 2.222 | 40 | 0 | neural tube 2.491, spinal cord neural tube 1.644 |
| 4 | 1.830 | 2.411 | 0.759 | 2.418 | 40 | 0 | neural tube 2.411, spinal cord neural tube 1.830 |
| 6 | 1.876 | 2.450 | 0.766 | 2.339 | 40 | 0 | neural tube 2.450, spinal cord neural tube 1.876 |
| 10 | 1.562 | 1.875 | 0.833 | 1.750 | 40 | 0 | neural tube 1.875, spinal cord neural tube 1.562 |
| 20 | 1.837 | 1.990 | 0.923 | 1.993 | 40 | 0 | neural tube 1.990, spinal cord neural tube 1.837 |
| hard | 1.723 | 1.798 | 0.958 | 1.753 | 40 | 0 | neural tube 1.798, spinal cord neural tube 1.723 |

### 5.2 MODERATE - notochord + myotome

| beta | min(T_k) | max(T_k) | balance | max(B) | peak round | flat rounds | per-target T |
|---|---|---|---|---|---|---|---|
| 1 | 0.668 | 1.306 | 0.512 | 1.616 | 40 | 0 | notochord 0.668, myotome 1.306 |
| 2 | 0.678 | 1.015 | 0.667 | 1.312 | 40 | 0 | notochord 0.678, myotome 1.015 |
| 4 | 0.685 | 0.848 | 0.808 | 1.280 | 40 | 1 | notochord 0.685, myotome 0.848 |
| 6 | 0.849 | 0.921 | 0.922 | 1.641 | 40 | 0 | notochord 0.849, myotome 0.921 |
| 10 | 0.855 | 0.932 | 0.918 | 1.647 | 40 | 0 | notochord 0.855, myotome 0.932 |
| 20 | 0.730 | 0.754 | 0.969 | 1.442 | 40 | 0 | notochord 0.730, myotome 0.754 |
| hard | 0.750 | 0.752 | 0.997 | 1.178 | 39 | 1 | notochord 0.750, myotome 0.752 |

### 5.3 HARD - notochord + heart

| beta | min(T_k) | max(T_k) | balance | max(B) | peak round | flat rounds | per-target T |
|---|---|---|---|---|---|---|---|
| 1 | 0.719 | 1.062 | 0.677 | 1.244 | 40 | 0 | notochord 0.719, heart 1.062 |
| 2 | 0.779 | 1.003 | 0.776 | 1.066 | 40 | 0 | notochord 0.779, heart 1.003 |
| 4 | 0.944 | 1.071 | 0.881 | 1.326 | 40 | 0 | notochord 0.944, heart 1.071 |
| 6 | 0.790 | 0.885 | 0.893 | 1.104 | 40 | 0 | notochord 0.790, heart 0.885 |
| 10 | 0.789 | 0.894 | 0.883 | 1.167 | 40 | 0 | notochord 0.789, heart 0.894 |
| 20 | 0.894 | 0.918 | 0.974 | 1.139 | 40 | 0 | notochord 0.894, heart 0.918 |
| hard | 0.939 | 0.939 | 0.999 | 1.252 | 40 | 0 | notochord 0.939, heart 0.939 |

### 5.4 K=3 - notochord + myotome + heart

| beta | min(T_k) | max(T_k) | balance | max(B) | peak round | flat rounds | per-target T |
|---|---|---|---|---|---|---|---|
| 1 | 0.795 | 1.495 | 0.532 | 3.047 | 40 | 0 | notochord 0.795, myotome 1.491, heart 1.495 |
| 6 | 0.916 | 1.172 | 0.781 | 2.326 | 40 | 0 | notochord 0.916, myotome 1.172, heart 1.065 |
| 20 | 0.864 | 0.936 | 0.923 | 1.935 | 40 | 0 | notochord 0.864, myotome 0.936, heart 0.913 |
| hard | 0.822 | 0.824 | 0.998 | 1.154 | 30 | 5 | notochord 0.822, myotome 0.824, heart 0.822 |

### 5.5 Replication block, HARD level

| start | beta | min(T_k) | balance | max(B) | per-target T |
|---|---|---|---|---|---|
| s1 | 1 | 0.683 | 0.522 | 1.304 | notochord 0.683, heart 1.308 |
| s1 | 6 | 0.779 | 0.881 | 1.181 | notochord 0.779, heart 0.884 |
| s1 | hard | 0.974 | 0.995 | 1.018 | notochord 0.979, heart 0.974 |
| s2 | 1 | 0.743 | 0.605 | 1.248 | notochord 0.743, heart 1.227 |
| s2 | 6 | 0.831 | 0.890 | 1.138 | notochord 0.831, heart 0.934 |
| s2 | hard | 0.812 | 0.997 | 1.088 | notochord 0.812, heart 0.815 |

### 5.6 The plateau rule

Applying PLAN.md 4.1 to `min(T_k)` on each run's peak element:

| level | beta* | best min(T_k) | tolerance | ladder range |
|---|---|---|---|---|
| EASY | **4** | 1.876 | 0.094 | 0.352 |
| MODERATE | **6** | 0.855 | 0.043 | 0.187 |
| HARD | **4** | 0.944 | 0.047 | 0.225 |
| **overall** | **6** | | | |

`beta*` overall is the largest per-level value, because a default has to hold for
the conflicting case. Re-running the identical rule on the **final-round**
element -- selected the same way for every arm, rather than by each arm's own
soft-min score -- returns the same three answers, so the recommendation does not
depend on the peak selection.

### 5.7 Mechanism gate: ADMITTED on all three levels

PLAN.md 4.2 is a HARD-level gate; extending it to EASY and MODERATE is post-hoc
and marked as such in `outputs/posthoc.json`.

| level | weak target at beta=1 | T_weak(1) | T_weak(6) | rise | balance 1 -> 6 | G1 | G2 |
|---|---|---|---|---|---|---|---|
| EASY | spinal cord neural tube | 1.524 | 1.876 | **+0.352** | 0.668 -> 0.766 | pass | pass |
| MODERATE | notochord | 0.668 | 0.849 | **+0.180** | 0.512 -> 0.922 | pass | pass |
| HARD (pre-registered) | notochord | 0.719 | 0.790 | **+0.071** | 0.677 -> 0.893 | pass | pass |

The weak target's own activity rose in every case, by more than the 0.05
threshold, and balance rose with it. This is a rebalancing between targets, not a
global lift: on HARD the strong target **fell** from 1.062 to 0.885 while the weak
one rose. The aggregate did not move on its own -- the mechanism did what the
soft-min is for.

Balance is the cleanest signal in the sweep and is close to monotone in `beta` on
all four levels (panel b): 0.51-0.68 at `beta=1` rising to 0.96-1.00 at the hard
minimum.

### 5.8 Cost gate: NOT admitted

`max(B)` is higher at high `beta` than at low `beta` on 1 of 3 levels, below the
2-level bar. On EASY it *falls* (mean 2.137 -> 1.832) and on MODERATE it is flat
(1.464 -> 1.422); only HARD rises, by 0.031. **Raising `beta` has no measurable
off-target cost in this sweep.** The K=3 block shows the same direction more
strongly: `max(B)` falls 3.047 -> 1.154 from `beta=1` to the hard minimum.

### 5.9 Stall gate: NOT admitted

Only 3 of 31 arms recorded any non-improving round: `k3`/hard-min (5 flat rounds,
peaked at round 30 of 40), `moderate`/hard-min (1), `moderate`/`beta=4` (1). The
hard minimum stalls more than `beta=6` on 1 of 3 K=2 levels, below the 2-level bar.

The signal is weak but it points where the tie argument predicted: 2 of the 3
stalling arms are the hard minimum, and the single clearest stall in the whole
sweep is the hard minimum at K=3, the arm with the most opportunities for two
targets to tie. The probe measured the mechanism directly:
`soft_min([0.7, 0.7], beta=6)` = 0.584 against an exact minimum of 0.700, so the
soft-min stays responsive where the exact minimum is flat. At 40 rounds this
costs the hard-min arm 10 of its rounds at K=3. A longer run is where this would
matter more, and that was not measured.

### 5.10 The swept score would have given a different answer

Ranking the arms by the soft-min score they were each optimizing:

| level | by soft-min score | by min(T_k) |
|---|---|---|
| EASY | hard > 20 > 10 > 6 > 4 > 2 > 1 | 6 > 20 > 4 > hard > 2 > 10 > 1 |
| MODERATE | 10 > hard > 20 > 6 > 4 > 2 > 1 | 10 > 6 > hard > 20 > 4 > 2 > 1 |
| HARD | hard > 20 > 10 > 6 > 4 > 2 > 1 | 4 > hard > 20 > 6 > 10 > 2 > 1 |

On EASY and HARD the soft-min score orders the arms **exactly by `beta`**, because
at fixed predictions the soft-min value falls monotonically as `beta` rises. That
ordering is the aggregation constant, not the design. Ranking on it would have
concluded "the hard minimum wins at every level" from an artifact. This is the
same failure the parent PR's `best_seed` fix removed, and it is why the sweep
never used `best_score` to choose.

### 5.11 Replication: what survives, and what does not

Paired over starts s0/s1/s2 on the HARD level (post-hoc; PLAN.md 4.5 compares the
ladder range against the across-start SD, which answers whether *anything* varies
with `beta`, not whether the argmax is located reliably):

| contrast | per-start differences | mean | 95% CI | same sign on all 3 | starts needed for 80% power |
|---|---|---|---|---|---|
| `beta=6` - `beta=1` | +0.071, +0.096, +0.088 | **+0.085** | **[0.053, 0.117]** | yes | 1 |
| hard-min - `beta=1` | +0.219, +0.291, +0.069 | +0.193 | [-0.088, 0.474] | yes | 6 |
| hard-min - `beta=6` | +0.149, +0.195, -0.019 | +0.108 | [-0.172, 0.388] | **no** | **18** |

**`beta=6` beats `beta=1` robustly.** The gain is small in absolute terms and
tight across starts (SD 0.013).

**Nothing above `beta=6` is resolved.** The hard-min-vs-6 contrast changes sign
between starts and its CI spans zero; separating them at the observed effect size
would need **18 start sequences per arm**, against the 3 run here. The pooled
across-start SD is 0.055, and the hard-min arm alone has SD 0.085 -- three times
the SD at `beta=1` or `beta=6`, so the exact minimum is also the least
reproducible arm.

The single-start ladders are jagged for the same reason. HARD reads
0.719, 0.779, **0.944**, 0.790, 0.789, 0.894, 0.939: the plateau rule picks
`beta=4` because 0.944 is the maximum, but `beta=4` was not replicated and its
neighbours at 2 and 6 both sit near 0.78. **Do not read the argmax of a
single-start ladder as a result.** What replicates is the direction, not the peak.

### 5.12 Two findings that contradict the design's own assumptions

**The weak target swaps identity in 21 of 21 grid arms.** At every level and
every `beta`, the target with the *lower* starting activity ends with the
*higher* final activity:

| level | weak at start | weak at end (all 7 betas) |
|---|---|---|
| EASY | neural tube (0.037) | spinal cord neural tube |
| MODERATE | myotome (0.054) | notochord |
| HARD | heart (0.044) | notochord |

Which target the optimizer can serve is a property of the optimization, not of
the starting activity, and the starting ranking predicts it backwards. The
pre-registered gate is unaffected -- it defines the weak target as the one
`beta=1` ended up abandoning, which is the right definition -- but any future work
that picks targets by their endogenous activity should know this.

**The difficulty axis is not ordered the way it was labelled.** Correlation
between the two targets' activity across the 287 trajectory points at each level
(start-0 arms only, so the levels are comparable):

| level | Pearson r |
|---|---|
| EASY | 0.974 |
| MODERATE | 0.674 |
| HARD | **0.908** |

HARD was chosen as "unrelated germ layers" and MODERATE as "adjacent mesoderm",
and the start sequence supported that ordering (balance 0.939 / 0.667 / 0.542).
Under optimization the ordering breaks: notochord and heart co-vary **more** than
notochord and myotome. The germ-layer reasoning did not predict the oracle's
behaviour. The three levels are still three genuinely different conflict regimes
-- balance at `beta=1` is 0.668 / 0.512 / 0.677 -- but "HARD" names how the pair
was chosen, not a measured ranking of difficulty.

## 6. Recommendation

**Keep `softmin_beta = 6.0`.** The sweep supports it and does not overturn it.

The supporting statements, and only these:

1. `beta=6` is at or inside the plateau on all three difficulty levels
   (`beta* =` 4 / 6 / 4, overall 6), by a rule fixed before the data existed and
   unchanged when re-run on the final-round element.
2. The gain over a near-mean aggregation is real and replicated: `min(T_k)`
   +0.085 [0.053, 0.117] on HARD, same sign on 3 of 3 starts.
3. The mechanism is the intended one on all three levels: the weak target's own
   activity rises and balance rises with it, while the strong target gives ground.
4. There is no measurable off-target cost to `beta=6` (cost gate not admitted).

What the sweep does **not** establish:

- **That 6 is the smallest adequate value.** `beta=4` matched or beat 6 on EASY
  and HARD, but 4 was not replicated and 4-vs-6 is inside the noise. Lowering the
  default to 4 is not supported, and neither is ruling it out.
- **That 6 is better than anything higher.** hard-min minus `beta=6` is
  +0.108 [-0.172, 0.388], sign-unstable across starts, needing 18 starts per arm
  to resolve. The argument for not raising the default is that a higher `beta`
  costs gradient signal for a benefit this sweep cannot demonstrate -- plus the
  weak stall signal at K=3 -- not that 6 was measured to be better.
- **Anything about convergence.** `beta*` was measured at **40 ISM rounds**, which
  is 40% of the SI-3 matched budget and roughly 90% of the round-100 `log_gap` on
  a single-target reference. It is not convergence: the reference is still
  improving at round 50. An arm whose advantage only appears later is outside
  what was measured.
- **Anything about other objectives, other K, other timepoints, or the DanioCell
  checkpoint.** One objective (`log_gap`), one timepoint (16 hpf), one scaffold,
  K=2 with a 4-arm K=3 check, Zebrahub only.

---

## 7. SLURM resource use (array 35775457, 31 tasks)

Requested per task: 1 GPU, 2 CPUs, 16 GB host RAM, 04:08:00.

| Measure | Range over 31 tasks | vs requested |
|---|---|---|
| CPU efficiency | 51.3% - 53.4% (median 51.7%) | 2 cores; ~1.03 busy |
| host memory used | 926 MB - 3.03 GB (median ~1.0 GB) | **5.7% - 19.0% of 16 GB** |
| wall clock | 00:47:05 - 02:18:19 | **19% - 56% of 04:08:00** |
| peak GPU memory | 24.31 GB on all 31 | fits any GPU >= 32 GB |

Wall clock is a property of the GPU, not the arm -- identical code and an
identical 24,001-call budget:

| GPU | tasks | s per ISM round |
|---|---|---|
| H200 | 2 | 70.8 |
| H100 80GB | 2 | 76.9 |
| A100-SXM4-80GB | 4 | 141.8 |
| A100-SXM4-40GB | 1 | 154.2 |
| L40S | 3 | 158.8 |
| RTX A6000 | 9 | 197.0 |
| A40 | 10 | 201.6 |

2.85x between the fastest and slowest. Never read wall clock as a property of a
`beta` arm.

**Right-sizing for the next run of this workload:**

| Setting | Was | Recommend | Why |
|---|---|---|---|
| `--mem` | 16G | **6G** | peak observed 3.03 GB; 6G is ~2x headroom |
| `--cpus-per-task` | 2 | **2** (keep) | 51.7% of 2 cores is the GPU-feeding thread plus the dataloader; 1 core would serialise host work against the GPU |
| `--time` | 04:08:00 | **03:00:00** | slowest task 02:18:19 on an A40; 3 h is ~30% headroom |
| `--gres` | `gpu:1` | `gpu:1` (keep) | 24.31 GB peak; add `--constraint` only if a run must finish fast, since GPU choice sets wall clock 2.85x |

Probe job 35775307 separately: 2.29 GB of 16 GB, CPU 13%, 50 s of 40 min. Drop it
to `--mem=6G --time=00:15:00`.


## 7b. Where everything lives

Committed here (small, durable):

| Path | What |
|---|---|
| `README.md`, `PLAN.md` | this write-up; the pre-registration (`c21305d`, before arm 1 ran) |
| `sweep_results.csv` | one row per arm: beta, level, start, min/max T, balance, max(B), per-target T |
| `sweep_verdict.json` | the mechanical output of every pre-registered gate |
| `sweep_posthoc.json` | contrasts marked post-hoc (the per-level mechanism extension, the paired CIs) |
| `figures/beta_sweep.{png,pdf}` | min(T_k), balance, max(B) and the soft-min score against beta |
| `arms.tsv`, `*.py`, `*.sbatch`, `submit_sweep.sh` | everything needed to re-run |

Gitignored, on the HPC filesystem (regenerable; ~1.3 MB, kept for provenance):

```
/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-beta-sweep/
    analysis/multitarget-beta-sweep/outputs/
        runs/     per-arm per-round trajectories (889 KB)
        logs/     SLURM stdout/stderr, array 35775457 (412 KB)
        probe/    the pre-flight probe, job 35775307
```

Ignored by the `analysis/*/outputs/` rule in `.gitignore`. The worktree is never
deleted, so these persist; `sweep_results.csv` is the collected form and is
enough to re-derive every number in this README without them.

## 8. Regenerating

Heavy per-run output stays gitignored under `outputs/` (repo rule
`analysis/*/outputs/`). To regenerate everything:

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-beta-sweep

# 0. pre-flight: label resolution, s/round, soft_min convergence  (~1 min GPU)
sbatch analysis/multitarget-beta-sweep/probe.sbatch

# 1. the sweep: 31 arms x 40 ISM rounds                          (~50 GPU-hours)
./analysis/multitarget-beta-sweep/submit_sweep.sh \
    --rounds 40 --sec-per-round 141 --concurrent 12 --submit

# 2. collect + apply the pre-registered rules  -> outputs/{results.csv,verdict.json}
source ./scripts/activate_grelu.sh
python analysis/multitarget-beta-sweep/collect.py

# 3. post-hoc analyses (NOT pre-registered)      -> outputs/posthoc.json
python analysis/multitarget-beta-sweep/posthoc.py

# 4. figure (PNG + PDF)
python analysis/multitarget-beta-sweep/make_figure.py

# rule self-tests, no GPU
python analysis/multitarget-beta-sweep/test_collect_rules.py
```

`arms.tsv` is the array-index-to-arm map, regenerated by
`python analysis/multitarget-beta-sweep/make_arms.py > arms.tsv`.

## 9. Files

| Path | What |
|---|---|
| `PLAN.md` | the pre-registration (committed before any run) |
| `arms.tsv` | array index -> (level, beta, start), 31 rows |
| `probe.py` / `probe.sbatch` | pre-flight verification and cost measurement |
| `run_beta_arm.py` | one arm: shipped ISM + the outcome metrics |
| `sweep.sbatch` / `submit_sweep.sh` | array submission |
| `collect.py` | applies the PLAN.md rules mechanically |
| `posthoc.py` | analyses chosen AFTER seeing the data, kept separate on purpose |
| `test_collect_rules.py` | each rule paired with a mutation that must flip it |
| `make_figure.py` | `figures/beta_sweep.png` + `.pdf` |
| `outputs/` | gitignored: per-run trajectories, summaries, logs, `results.csv`, `verdict.json`, `posthoc.json` |
| `figures/beta_sweep.png` / `.pdf` | committed |

## 10. Coverage log

31 of 31 arms in `arms.tsv` produced a `summary.json`. Nothing was dropped,
shortened or truncated. `collect.py` compares the run list against the arm table
row by row and prints the difference; it printed none.

Reductions made against the brief, both stated rather than silent:

- **40 ISM rounds, not a converged run.** Chosen from a measured trajectory
  (section 2), applied identically to every arm.
- **`beta=4` and `beta=2`, `10`, `20` were not replicated across starts.** The
  replication block covers `1`, `6` and `hard` only, which is why section 5.11
  can compare those three and nothing else.
