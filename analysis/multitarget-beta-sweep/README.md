# Multi-target soft-min `beta`: a sweep against design outcomes

**Status**: runs submitted, results pending. This file records the design, the
pre-registered decision rules and the measured pre-flight facts. The results
table, the verdict and the recommendation are filled in from
`outputs/verdict.json` once the array completes.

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

*Pending. Filled from `outputs/verdict.json`.*

## 6. Recommendation

*Pending.*

---

## 7. Regenerating

Heavy per-run output stays gitignored under `outputs/` (repo rule
`analysis/*/outputs/`). To regenerate everything:

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-beta-sweep

# 0. pre-flight: label resolution, s/round, soft_min convergence  (~1 min GPU)
sbatch analysis/multitarget-beta-sweep/probe.sbatch

# 1. the sweep: 31 arms x 40 ISM rounds                          (~50 GPU-hours)
./analysis/multitarget-beta-sweep/submit_sweep.sh \
    --rounds 40 --sec-per-round 141 --concurrent 12 --submit

# 2. collect + apply the pre-registered rules
source ./scripts/activate_grelu.sh
python analysis/multitarget-beta-sweep/collect.py

# 3. figure (PNG + PDF)
python analysis/multitarget-beta-sweep/make_figure.py

# rule self-tests, no GPU
python analysis/multitarget-beta-sweep/test_collect_rules.py
```

`arms.tsv` is the array-index-to-arm map, regenerated by
`python analysis/multitarget-beta-sweep/make_arms.py > arms.tsv`.

## 8. Files

| Path | What |
|---|---|
| `PLAN.md` | the pre-registration (committed before any run) |
| `arms.tsv` | array index -> (level, beta, start), 31 rows |
| `probe.py` / `probe.sbatch` | pre-flight verification and cost measurement |
| `run_beta_arm.py` | one arm: shipped ISM + the outcome metrics |
| `sweep.sbatch` / `submit_sweep.sh` | array submission |
| `collect.py` | applies the PLAN.md rules mechanically |
| `test_collect_rules.py` | each rule paired with a mutation that must flip it |
| `make_figure.py` | `figures/beta_sweep.png` + `.pdf` |
| `outputs/` | gitignored: per-run trajectories, summaries, logs |
