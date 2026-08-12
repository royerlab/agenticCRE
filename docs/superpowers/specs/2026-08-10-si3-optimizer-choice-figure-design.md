# SI-3 — "Why greedy ISM is the default optimizer" (figure design)

**Date:** 2026-08-10
**Slot:** SI-3 in `docs/manuscript/si-component-map-2026-08-03.md` (currently rated `assembly_only`)
**Supersedes:** the 2-panel assembly implied by the SI component map. This design keeps both
required panels (rule R6) and adds four that carry the actual argument.

---

## 1. The claim, and why the obvious figure cannot make it

The committed figure `analysis/mhb-optimizer-benchmark/figures/unified_optimizer_mhb.png` leads with
*"ism best but ~55× slower"*. That headline is both an overclaim and self-defeating:

- **Overclaim.** E0b (the budget ladder) shows the E0 ordering was largely a budget artifact. At a
  matched 60k oracle calls the gap nearly vanishes (ISM 0.989 / SA 0.957 / AdaLead 0.888), and at
  ~20k **SA and AdaLead exceed ISM**. `docs/manuscript/v1-plan-2026-08-03.md:178` encodes this as
  risk **R6**: *"Optimizer bars without the budget ladder = overclaim. Ship both panels or neither."*
- **Self-defeating.** "We defaulted to the slowest method for a 0.03 edge" is not a justification.

**The thesis this figure argues instead:**

> ISM is the default not because it dominates — at ≤8k oracle calls it is the *worst* of the three
> discrete methods — but because at the budget a design run actually spends it reaches the highest
> target activity at equal wall-clock, requires no per-target tuning, and is the only optimizer that
> runs on every oracle in the harness.

Three independent legs, each with at least one panel:

| Leg | Claim | Panels |
|---|---|---|
| 1 | At iso-compute ISM is not slower, and it wins on the axis imaging needs (target brightness) | b, c, d |
| 2 | ISM needs no per-target tuning; the gradient methods are HP-fragile and not even reproducible | f |
| 3 | Gradient methods fail *architecturally* on masked large-context oracles; ISM is oracle-agnostic | e + caption |

### The correction that makes Leg 1 work

Wall-clock per budget rung was never written down anywhere. Recovered from the gitignored
`agenticCRE-optimizer-deep-dive` trajectories and **verified 2026-08-10**:

| budget | ISM | SA | AdaLead |
|---|---|---|---|
| ~2k | 499.0 s | 514.9 s | 513.7 s |
| ~8k | 1,810.0 s | — (reused, 2,331 s) | 2,057.5 s |
| ~20k | 5,444.5 s | 5,208.4 s | 5,098.1 s |
| ~60k | 18,273 s (**best reached at 10,049 s**) | 15,314.1 s | 15,197.5 s |

Wall-clock tracks oracle calls almost exactly across all three discrete methods. **"ISM is 55×
slower" is a budget confound** — ISM was given ~120× more calls, not charged more per call. At
matched 60k, cost is within ~1.2×, and ISM reaches its best in 2.8 h versus SA/AdaLead's 4.25 h.

---

## 2. Decisions locked

| Decision | Choice | Rationale |
|---|---|---|
| Thesis | Three-leg decision figure (6 panels) | Assembly-only cannot justify the default |
| Known-unfair arms in panel (a) | **Draw best-of-sweep where we have it**, annotated | Pre-empts "you didn't tune the baselines" |
| Scaffold exposure | **Caption disclosure only**, no new compute | Optimizer choice is a relative claim; the ~10× offset is cross-arm and cannot flip an ordering |
| Portability (Leg 3b) | Caption + SI-Table, **not** a panel | A ✓/✗ matrix would imply we tested FSP on Borzoi and it failed. False. |
| Real-scaffold spot-check | **Out of scope** for SI-3 | Recorded as a known gap (§7) |

---

## 3. Step 0 — data rescue (blocking prerequisite)

Three of six panels depend on data that exists in exactly one place on disk. `agent_test/` has
**0 git-tracked files** and a prior commit (`56e9e62`) already deleted it once.
`combined_trajectories.csv` has **exactly one copy** anywhere on the filesystem.

Rescue as small derived CSVs into `analysis/mhb-optimizer-benchmark/sequences/`. Per the
public-repo rule, commit **derived summaries, not raw run logs**.

| New file | Source | Rows | Panel |
|---|---|---|---|
| `budget_walltime.csv` | 10 × `outputs/budget_sweep/*/trajectory.csv` (`agenticCRE-optimizer-deep-dive`) + 3 reused | 13 | c |
| `gumbel_sweep_scores.csv` | 7 × `outputs/gumbel_sweep/*/trajectory.csv` (same worktree) | 7 | a, f |
| `ledidi_loss_trajectory.csv` | `agent_test/results/ledidi_vs_ism_20260211_001546/ledidi_history_20260211_001546.csv` | 315 | e |
| `ledidi_cross_target.csv` | 3 × `agent_test/results/*/comparison_summary_*.csv` | 3 | e |
| `reproducibility_spread.csv` | `outputs/validate_fsp_ste/summary.json` + committed `final_scores.csv` | 2 | f |
| `combined_trajectories.csv` | `agenticCRE-mhb-optimizer-benchmark` worktree (1 copy) | 1233 | a context |

Verified present 2026-08-10: all 10 budget rungs, all 7 Gumbel runs, 24 Ledidi run dirs.

---

## 4. Panels

2×3 grid, `figsize=(11, 8)` (extend `make_panel.py`'s existing 2×2 idiom), `constrained_layout=True`.
Stable method→color map keyed by name (never by plot order) so a bar and its trajectory line match.

### (a) final log_gap per optimizer — context, and R6 compliance
- **Data:** `final_scores.csv` (6 methods) + `ism_seed_distribution.csv` (n=8) + `gumbel_sweep_scores.csv`
- Bars descending. **Gumbel drawn at its sweep best (0.0976, best of 6 configs)**, with the
  default-HP value (0.0600) drawn as an open marker on the same bar and annotated
  `default HPs: 0.06`. This is the honest number:
  the 6-config sweep *refuted* the mis-tuning hypothesis, so 0.098 is Gumbel's ceiling **on that
  grid** — not evidence it was under-tuned.
- **Ledidi stays at n=1 (−0.0174).** Its other two runs are a different target (myotome) and a
  different objective (`simple`), so they are cross-target evidence for panel (e), *not* a tuned bar
  here. Do not label Ledidi "best of 3".
- ISM n=8 seed overlay (jittered scatter + min–max line, 1.06–1.18). **Annotate that those 8 used
  *varied starts*** — it characterises ISM's seed distribution, not a matched error bar, and its
  `random_seed42` (1.174) is a *different start sequence* than the matched-benchmark seed42 (0.989).
- Axis flag: `each at its own default budget — not iso-compute; see b`.

### (b) log_gap vs oracle calls — the iso-compute ladder
- **Data:** `budget_scores.csv` (13 points), log x
- ISM / SA / AdaLead. ★ markers at the three E0 operating points.
- **Annotate the crossover as a finding, not a footnote:** at ≤8k, AdaLead > SA > ISM.
- Annotate that ISM's rungs are 1,800 / 7,800 / 19,800 (budget quantises as `n_steps × 200 × 3`),
  so "SA/AdaLead beat ISM at 20k" rests on a **1% budget mismatch**.

### (c) wall-clock vs oracle calls — cost parity *(new; kills the "55×" objection)*
- **Data:** `budget_walltime.csv`, log–log
- All three methods collapse onto one trend. Annotate ISM's **time-to-best** (10,049 s) distinctly
  from its run-total (18,273 s).
- This panel is the reason the figure can drop the "~55× slower" framing without hiding anything.

### (d) target vs background at matched 60k — brightness
- **Data:** `budget_scores.csv` filtered to `budget_calls == 60000`
- ISM T=1.290 / B=0.417 · AdaLead T=1.039 / B=0.369 · SA T=0.946 / B=0.302. y=x reference.
- Point: at near-equal log_gap, ISM buys **24–36% higher target activity**. For a fluorescent
  reporter read on a lightsheet, brightness is not a tiebreaker — it is the readout.
- Optionally show E0 operating points as open markers with arrows to the 60k points.

### (e) why gradient editing fails — mechanism
- **Data:** `ledidi_loss_trajectory.csv` (315 rows), twin-y
- `input_loss` climbs 15,173 → 39,184 while `output_loss` collapses 0.991 → 0.013. The edit-distance
  penalty is computed over **all 524 kb**, so it dominates the objective and `total_loss` *rises*
  from its ~0.24 minimum back to 0.404. The optimizer is pulled by the wrong term.
- Annotate the two corroborations: (i) restricting the penalty to the 200 bp element made it
  **marginally worse** (0.01009 vs 0.01044); (ii) identical results at 200 / 300 / 315 iterations
  prove Ledidi was **not budget-starved** — it had already plateaued.
- Annotate n=2 independent failures across two tissues and two objectives (myotome/`simple`
  +0.0104 vs ISM 0.0428; MHB/`log_gap` −0.0174 vs ISM 0.989).
- **Do not** repeat the "no temperature annealing" explanation — `docs/research/fastseqprop-sweep.md:326,386`
  retracts it (Ledidi v2 uses fixed tau=1.0 and is robust to tau; annealing is harmful with `hard=True`).

### (f) spread under what you cannot control — robustness
- **Data:** `ism_seed_distribution.csv` (n=8), `gumbel_sweep_scores.csv` (n=6 Gumbel configs),
  `reproducibility_spread.csv` (n=2)
- **Three strips, each labelled by what varies — not a common variance axis.** These are different
  kinds of variation and must not be collapsed into a fake shared metric:
  - ISM, **start sequence varies** (n=8): 1.06–1.18, never below 1.0
  - Gumbel, **hyperparameters vary** (n=6): 0.043–0.098, never clears 0.10
  - FSP-STE, **nothing varies** (n=2, same config, same seed 42): 0.5352 vs 0.5318, and materially
    different T/B (0.702/0.370 vs 0.586/0.303)
- Point: ISM's spread under the one thing you genuinely cannot control per-target is small and
  entirely above the competition's *tuned best*; STE's spread under literally nothing is non-zero.

---

## 5. Caption (draft)

> **SI-3. Greedy ISM as the default optimizer.** Six optimizers compared on a matched configuration
> (midbrain–hindbrain boundary @ 16 hpf; `log_gap = log(T+ε) − log(B+ε)`, ε = 0.1; background = mean
> of all other 16 hpf cell types; identical 200 bp seed42 start; DanioDecima).
> (a) Final log_gap at each method's default budget — **not iso-compute**. Gumbel shown at its
> best-of-6-config sweep value; ISM overlay = n=8 varied starts (a seed distribution, not a matched
> error bar). (b) At matched oracle budget the ordering largely dissolves: ISM 0.989 / SA 0.957 /
> AdaLead 0.888 at 60k, and **at ≤20k SA and AdaLead exceed ISM** — greedy ISM is sample-inefficient
> early. (c) Wall-clock tracks oracle calls across all three discrete methods, so the apparent "55×
> slower" of panel (a) is a budget confound, not a per-call cost. (d) At matched 60k, ISM reaches
> 24–36% higher target activity at comparable specificity. (e) Ledidi's edit penalty is computed over
> the full 524 kb context and dominates the objective; the failure is architectural, not
> budget-limited. (f) Spread under start sequence (ISM), hyperparameters (Gumbel), and re-running an
> identical config (FastSeqProp-STE).
> **All runs use the legacy scaffold** (chr4:29,480,218, EBFP cargo), under which absolute target
> activity is ~10× higher than the pIGLET14a / β-globin minP / mNeonGreen reporter used for wet-lab
> candidates; optimizer rankings and ratios are scaffold-independent, but **absolute T values here
> are not comparable to real-scaffold figures**. n=1 seed per method except where noted.
> ISM is agent-callable on all five oracles (4 MCP tools); Ledidi on the Decima family only;
> SA, stochastic hill climbing, AdaLead and FastSeqProp are single-oracle research implementations
> with no agent-facing interface.

---

## 6. Caveats ledger — every one goes in the caption or a panel annotation

1. **Legacy scaffold.** Absolute T ~10× inflated. Rankings/ratios safe, absolutes not (rule R3: one
   scaffold per figure, named in the caption).
2. **n=1 seed** for every method except ISM; ISM's n=8 used *varied starts* and is not a matched
   error bar.
3. **The 20k tier is 19,800 vs 20,000** — a 1% mismatch underneath the "SA/AdaLead beat ISM" claim.
4. **AdaLead's 60k excludes offspring**, so its true call count likely exceeds 60k and its top point
   is slightly flattered.
5. **Aggregate log_gap only.** No per-cell-type profile exists for any non-ISM method, which
   `docs/lessons/objective-function-evaluation-protocol.md` declares mandatory. State as a limitation.
6. **Gumbel's ceiling is grid-conditional** — 0.098 is best-of-6; the sweep did not vary
   `entropy_weight`, hard-sampling, or very high lr.
7. **The ladder is not fully crossed** — no ISM point above 60k, no SA point at 240; 3 of 13 cells
   are reused single points rather than fresh ladder runs.

---

## 7. Number-integrity fixes required (bugs in the current figure)

- **`harmonize.py` mixes operating points.** Score is `idxmax` over the trajectory but `wall_s` is
  the run total, so every (score, wall-clock) pair in the existing panel C is a *different* operating
  point. ISM's 0.989 is **round 55**, not round 100, and was reached at 10,049 s — not 18,273 s.
  Panel (c) must plot time-to-best and label the run-total separately.
- **The committed ISM FASTA is the round-55 argmax sequence**, not the round-100 endpoint. Note it in
  `sequences/README` so no one re-derives the wrong sequence.
- **`harmonize.py` is not reproducible from `main`** — it reads absolute paths into
  `agenticCRE-seed-exploration` and `agenticCRE-auto-design`. The new generator must run from `main`
  against committed CSVs only.
- Fix the panel-B legend collision (FSP-STE / FSP-Gumbel entries overlap) and the
  budget-panel legend colliding with the y=0 line.
- `make_panel.py:5` says "18-check harness"; the READMEs say 17/17. Reconcile.

---

## 8. Out of scope

- Real-scaffold spot-check on the pIGLET14a reporter (caption disclosure chosen instead; recorded as
  the SI-wide exposure in `v1-plan-2026-08-03.md:33-43`).
- Per-cell-type profiles for non-ISM methods (caveat 5) — would need 5 new prediction passes.
- Stochastic hill climbing: implemented (`zebrafish_decima_tools.py:1424`) but **never benchmarked**.
  Do not put it on the figure.
- Fully-matched multi-seed across all 6 methods (the standing HANDOFF follow-up).
- Any new GPU compute.

---

## 9. Done-when

1. `analysis/mhb-optimizer-benchmark/make_si3_panel.py` renders PNG + PDF from **committed CSVs
   only**, with no absolute worktree paths.
2. figure-style harness passes with `halt_on_fail=True`; PDF text verified editable.
3. Every number visible in the figure traces to a committed CSV under `sequences/`.
4. A unit test asserts the rescued CSVs reproduce the six committed E0 scores exactly (the existing
   `tests/unit/test_optimizer_benchmark_harmonize.py` is the pattern).
5. All 7 caveats appear in the caption or as panel annotations.
6. `docs/manuscript/si-component-map-2026-08-03.md` SI-3 entry updated from `assembly_only` to
   reflect the 6-panel design, and both untracked manuscript docs committed.

---

## 10. Provenance

- **E0** (6-method head-to-head, PRs #197/#198): `analysis/mhb-optimizer-benchmark/README.md`
- **E0b** (budget ladder): `analysis/mhb-optimizer-benchmark/budget_sweep/README.md`
- **E1** (ISM→AdaLead warm start): `auto_design/benchmark/ism_adalead_mhb/report_ism_adalead.md`
  — 8 ISM basins, 300 generations, 1.1929 → 1.1929, diversity collapse to 1/8
- **E2** (FastSeqProp sweep): `docs/research/fastseqprop-sweep.md` — STE ceiling ≈70% of ISM
- **E3** (Ledidi vs ISM): `analysis/ledidi-vs-ism/` (figures only) + `agent_test/ledidi_vs_ism.md`
  (the substantive write-up, **untracked**)
- **Open threads:** `analysis/mhb-optimizer-benchmark/HANDOFF-optimizer-deep-dive.md`
- **Code facts verified 2026-08-10:** optimizers are class methods at
  `zebrafish_decima_tools.py:434/1188/1424/1612/2034`; zero references in `src/agenticcre/mcp/` for
  SA/SHC/AdaLead/FastSeqProp; `grelu_tools.py:409` confirms `method="ism"`.
