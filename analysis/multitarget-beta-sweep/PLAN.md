# Multi-target soft-min `beta`: pre-registered sweep plan

**Written**: 2026-08-27, BEFORE any sweep result existed.
**Status at writing**: no design run had been submitted. The probe job that sizes
the budget had not run either. Everything below is committed first so the
criterion cannot be fitted to the answer.

Target of the measurement: `softmin_beta` in
`ZebrafishDecimaTools._compute_multitarget_objective`
(`src/agenticcre/tools/zebrafish_decima_tools.py:1716`), default `6.0`
(`src/agenticcre/tools/zebrafish_decima_tools.py:776`).
`docs/reference/objective-harness.md` section 5 item 7 records that the default
"has not been swept against design outcomes". This is that sweep.

---

## 1. What `beta` does

K per-target gaps are aggregated by

```
score = -(1/beta) * log( sum_k exp(-beta * gap_k) )     # zebrafish_decima_tools.py:1765
```

`beta -> 0` approaches the mean over targets; `beta -> inf` approaches
`min_k gap_k`. Raising `beta` therefore transfers gradient weight from the mean
onto the worst target. The question is at what point that transfer stops buying
anything.

`soft_min` returns `values[0]` unchanged for K=1
(`zebrafish_decima_tools.py:576`), so `beta` has no effect on any
single-target run and the sweep is only defined for K>1.

---

## 2. Design

### 2.1 Axis 1 — beta

Seven arms: `1, 2, 4, 6, 10, 20, hard`.

`hard` is an **explicit exact minimum**, not a large `beta`. It is installed by
shadowing `soft_min` on the tools instance with `lambda values, beta: float(np.min(values))`,
which the objective picks up because it calls `self.soft_min(...)`. The reason
for an explicit arm rather than `beta=1e6`: the shipped implementation shifts by
the max before exponentiating, so a huge `beta` is *numerically* safe but its
agreement with the exact minimum is an untested claim. The probe job measures
`soft_min(gaps, beta) - min(gaps)` across `beta` on the real baseline gaps and
records where the two become indistinguishable in float64. The sweep then uses
the exact minimum so the arm means what its name says.

### 2.2 Axis 2 — target-pair difficulty

`beta` only matters when targets conflict, so difficulty is the second axis. All
labels are drawn from the measured 16hpf vocabulary (25 labels;
`docs/reference/objective-harness.md` section 1). The probe job asserts each label
resolves to exactly one head before the sweep is submitted.

| Level | Targets | Why |
|---|---|---|
| EASY | `neural tube` + `spinal cord neural tube` | co-expressing by construction; the case section 3.4 names as the motivating use |
| MODERATE | `notochord` + `myotome` | adjacent mesodermal derivatives |
| HARD | `notochord` + `heart` | unrelated germ layers |
| K3 | `notochord` + `myotome` + `heart` | K>2, budget permitting |

### 2.3 Held fixed

| Setting | Value | Note |
|---|---|---|
| `start_sequence` | `s0` from `analysis/mhb-optimizer-benchmark/sequences/si3_start_sequences.fasta` | explicit, 200 bp, documented RNG (`master_seed=20260812`). Passed explicitly because `decima_optimize` exposes no seed and `generate_random_sequence` is seeded at 42, so an omitted start would hand every arm the same molecule *by accident* rather than by design |
| scaffold | `real` — pIGLET14a + `beta_globin_min` + mNeonGreen + SV40 polyA | resolved through `si3_config.resolve_scaffold("real")`, which asserts the registry still yields it |
| `objective_mode` | `log_gap` | |
| `timepoint` | `16hpf` | |
| `ratio_epsilon` | `0.1` | shipped default |
| `max_iterations` | set from the probe's measured s/round; identical across all arms | |
| early stopping | disabled (`early_stopping_patience = max_iterations + 1`) | every arm spends the same budget, so compute is not a confound. Stalling is measured from the trajectory instead |

Element length is 200 bp, so one ISM round costs exactly 600 oracle calls
(200 positions x 3 alternate bases). The measured `tools.oracle_calls` is
recorded per run and checked against `600 * rounds`.

### 2.4 Run list

| Block | Arms | Runs |
|---|---|---|
| Grid | 7 betas x 3 difficulty levels, start `s0` | 21 |
| K3 | betas `1, 6, 20, hard` x K3 level, start `s0` | 4 |
| Replication | betas `1, 6, hard` x HARD level x starts `s1, s2` | 6 |
| **Total** | | **31** |

The replication block exists to make the inconclusiveness rule in section 4
computable. Without it there is one run per cell and no variance estimate of any
kind.

---

## 3. Outcome metrics — none of them is the swept score

`beta` changes the soft-min value by construction: at fixed predictions,
`score(beta=20) < score(beta=1)` whenever the gaps differ. Ranking arms on
`best_score` would therefore rank the aggregation constant, not the design. That
is the same error the `best_seed` fix in this PR's parent removed, so the sweep
never uses `best_score` for a cross-arm comparison. It is recorded only to show
the ordering it *would* have produced.

Measured per run, on the peak-score element:

| Metric | Definition |
|---|---|
| `min_T` | `min_k T_k` — **primary readout** |
| `max_T` | `max_k T_k` |
| `balance` | `min_T / max_T` |
| `max_B` | max prediction over the off-target heads at 16hpf |
| `mean_B` | mean over the off-target heads (the `B` the objective uses) |
| `per_target_T` | every target's own `T`, all K |
| `peak_round` | round whose score is the trajectory peak |
| `n_flat_rounds` | rounds whose best available mutation improved the score by <= 1e-9 |
| `trailing_flat` | length of the trailing run of such rounds |
| `oracle_calls` | measured, from `tools.oracle_calls` |

Per-target `T` per round is reconstructed after the run by re-scoring each
round's element from the trajectory CSV (one extra forward pass per round,
~4% overhead). The shipped CSV carries only the aggregate `target_mean`.

---

## 4. Pre-registered decision rules

### 4.1 Plateau criterion (the recommendation)

Ladder `B = [1, 2, 4, 6, 10, 20, hard]`, in that order. For difficulty level `d`,
let `M_d(b)` be `min_T` and `M*_d = max_b M_d(b)`. Tolerance
`tau_d = 0.05 * M*_d`.

`beta*_d` = the **smallest** `b` in `B` such that

1. `M_d(b) >= M*_d - tau_d`, and
2. no later `b' > b` in the ladder has `M_d(b') > M_d(b) + tau_d`.

Condition 2 stops a local dip from ending the search early. The reported
recommendation is `beta* = max_d beta*_d` over EASY/MODERATE/HARD: a default has
to hold for the conflicting case, not only the friendly one. K3 is reported but
does not enter `beta*` (it is swept at 4 of 7 betas, so its ladder is coarser).

Smallest, not largest: a higher `beta` concentrates the gradient on one target
and discards signal from the others, so it must be paid for with a measured gain.

### 4.2 Mechanism gate — the "rescue" claim

The claim *raising beta rescues the weak target* is admitted only if BOTH hold on
the HARD level:

- **G1** `T_w(beta=6) - T_w(beta=1) > 0.05`, where `w` is the target with the
  lower `T` at `beta=1`. Absolute rise in the weak target's own predicted
  activity. `0.05` is a quarter of the 0.2 endogenous activity ceiling and is the
  smallest rise worth calling real.
- **G2** `balance(beta=6) > balance(beta=1)`. The rise is a rebalancing between
  targets, not a global lift that would also have happened at `beta=1`.

If the soft-min score responds to `beta` but G1 fails, the write-up must state
that the weak target did not rise and that the score moved for another reason.
The gate is on the mechanism because a previous sweep in this repository gated on
a score delta alone, collected mechanism telemetry, never used it, and printed a
conclusion its own telemetry contradicted.

### 4.3 Cost gate — off-target suppression

*Higher beta costs off-target suppression* is admitted only if `max_B` is higher
at `beta >= 10` than at `beta <= 2` on at least 2 of the 3 difficulty levels.
Otherwise: no measurable cost, reported as such.

### 4.4 Stall gate — the practical ceiling

*The hard minimum stalls where beta=6 does not* is admitted only if the `hard`
arm has strictly more `n_flat_rounds` than the `beta=6` arm on at least 2 of the
3 difficulty levels. A flat gradient when two targets tie is the predicted
mechanism; `n_flat_rounds` is the direct observation of it.

### 4.5 Inconclusiveness rule

There is one run per grid cell and ISM is deterministic given its start, so the
only variance available is across start sequences. From the replication block,
let `s_hard` be the SD of `min_T` over starts `{s0, s1, s2}` at fixed `beta`
(pooled over the three replicated betas). Let `R_d` be the range of `M_d(b)`
across the 7 betas.

If `R_HARD <= 2 * s_hard`, the sweep **cannot resolve a beta effect**. In that
case the report states this, gives `s_hard`, and gives the number of starts per
arm needed for 80% power at alpha=0.05 to detect the observed `R_HARD` as a
two-sample difference: `n >= 16 * s_hard^2 / R_HARD^2` per arm. No
recommendation is issued from an unresolved sweep; the existing `beta = 6.0`
default stays, described as unsupported rather than as validated.

### 4.6 What would overturn the default

A result of `beta* = 1` or `beta* = 2` on all three levels means the default is
3-6x higher than it needs to be and is spending gradient signal for nothing. A
result of `beta* = 20` or `hard` means the default is too soft and lets the
optimizer trade away a hard target. Either is a usable finding and is to be
reported as directly as a confirmation would be.

---

## 5. Coverage log

Any arm that is dropped, shortened, or fails is listed in the README with the
reason. Silent truncation reads as full coverage, so the run list in section 2.4
is compared against the collected results row by row and the difference is
printed.
