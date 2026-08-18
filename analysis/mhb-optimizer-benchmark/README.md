# MHB unified optimizer benchmark (seed42, log_gap)

Head-to-head of **six** sequence-optimization methods on **one matched problem** — only the
optimizer varies. Answers "which optimizer is best for CRE design?" with an apples-to-apples figure.

**Figure:** `figures/unified_optimizer_mhb.{png,pdf}` (2×2) — (A) final log_gap bars **+ ISM seed-spread
overlay**, (B) convergence vs native step, (C) convergence vs **wall-clock** (comparable cost axis),
(D) final target-vs-background scatter.

## Result (final hard-sequence log_gap, ε=0.1)

| Method | log_gap | T | B | wall-clock |
|---|---|---|---|---|
| **SA (1 proposal)** — simulated annealing | **1.23** | 2.03 | 0.52 | ~2.3 h |
| **ISM** (greedy) | 0.99 | 1.29 | 0.42 | ~5.1 h |
| **Ledidi** (gradient editing) | 0.98 | 1.25 | 0.41 | ~11 min |
| **FastSeqProp-STE** (gradient) | 0.98 | 1.10 | 0.35 | **~2.2 min** |
| SA (best-of-32) — batched greedy hill climbing | 0.38 | 0.27 | 0.15 | ~39 min |
| FastSeqProp-Gumbel (single-sample) | 0.06 | 0.18 | 0.17 | ~2.3 min |
| **AdaLead** (rollout + κ, 60k calls) | **1.19** | **2.08** | 0.56 | ~2.1 h |

> **Of six arms, only ISM's original number survived re-derivation.** Ledidi
> −0.0174 → 0.9809 (one-hot decode permuted 155 of 200 positions). FastSeqProp-STE
> 0.5352 → 0.8612 and Gumbel 0.0600 → 0.0185 (both scored through a train-mode
> oracle). AdaLead's 0.0414 was measured at 240 oracle calls against ISM's 60,000,
> and both defining mechanisms of the method were absent from the implementation —
> rerunning. SA's number is real but "simulated annealing" is not a defensible name
> for the shipped best-of-32 configuration. **Five of six.** Every correction came
> from recomputing a number against the artifact that produced it, not from reading
> the table. See `docs/reviews/optimizer-implementation-audit-2026-08-11.md`.

**Every row is n=1** — one seed (42), one target (MHB @ 16 hpf), one scaffold (legacy chr4 + EBFP).
No arm has a replicate at the matched configuration. Read the ISM/Ledidi separation of 0.0085 as
"effectively tied", not as "Ledidi matches ISM".

**The wall-clock column is each method at its own natural configuration. The compute budgets are NOT
matched, and for the gradient methods they cannot be made so** — a gradient step is not a
forward-pass equivalent, which is why panel (c) of the figure omits them from the oracle-call axis.
Do not read any wall-clock ratio in this table as a like-for-like speedup. Where budgets *can* be
matched (the three discrete methods) the ladder in `budget_sweep/` is the comparison to use.

⚠ **AdaLead's 1.19 is real but its CAUSE is open.** Same method, seed and target as the
published 0.0414, which used 240 oracle calls against this run's 59,993 — so "0.0414 was starvation"
is confirmed 29-fold. But **neither newly implemented mechanism fired**: the greedy rollout stopped at
depth 1 in 97.6% of generations (mean depth 1.03), and κ=0.05 admitted all 8 of 8 parents in 98.2%,
which is what the legacy `top_k=min(10,8)=8` already did. So the +0.305 over the ladder's own 60k GA
run (0.888) is **not attributable to the rollout or the threshold**. Unseparated candidates: different
hyperparameters from that ladder run, or RNG-path divergence (the rewritten loop draws from `rng` in a
different order, so seed 42 gives a different trajectory). n=1.

**SA appears twice because the two configurations are different methods.** "Simulated annealing" is
defensible only at `proposals_per_step=1`, where the Metropolis test governs — that run accepts 8.0% of
steps uphill and its acceptance of worse moves falls from 0.494 at T=0.020 to 0.027 at T=0.0075 in a
fixed delta band. The shipped best-of-32 configuration takes the argmax of 32 draws and applies
Metropolis to that maximum, which breaks the symmetric-proposal assumption; its temperature moves the
outcome by 0.039 across a 100,000-fold sweep against 0.740 at one proposal. **Do not call the batched
configuration annealing.** The ladder in `budget_sweep/` is all the batched variant.

**SA (1 proposal) spent ~32,000 oracle calls against the batched arm's ~8,000**, so 1.23 against 0.38 is
not like-for-like. The comparison that carries weight is against the ladder: batched SA reaches 0.957 at
60,000 calls, so single-proposal SA at ~32,000 beats batched SA at 60,000 *and* beats ISM at 60,000, at
roughly half ISM's budget — **on this single seed**.

> **The Ledidi value changed on 2026-08-12, from −0.02 to 0.98.** The old figure was not a measurement
> of Ledidi: `ledidi_tools` decoded one-hot tensors as A,T,C,G while gReLU encodes A,C,G,T, so 155 of
> 200 positions were permuted before scoring, and the "155 edits" in the run log was 21 real edits
> plus 134 permutation artifacts. Three further defects were live in the same run. All four are fixed
> and the arm was rerun at the identical configuration (job 35398445): log_gap 0.9809, T 1.2500,
> B 0.4062, 38 edits, 668 s. Post-fix the final `input_loss` is 38.0, exactly the edit count.
> **Do not cite the old value.** See `docs/reviews/optimizer-implementation-audit-2026-08-11.md`.

**Takeaways.** (1) **ISM and Ledidi are effectively tied** at the top, 0.9894 against 0.9809, and
Ledidi is also closest to ISM on absolute target activity (1.25 against 1.29) — the axis panel (d)
argues actually matters for a lightsheet reporter. Each ran at its own natural configuration, Ledidi
668 s and ISM 18,273 s; **the budgets are not matched and cannot be on the oracle-call axis**, so this
is not a like-for-like speedup. Both are n=1, so "effectively tied" is the claim the data supports.
(1b) On ISM's wall-clock specifically, quote one operating point and say which: its score was taken at
round 55 (10,049 s) while the ~5.1 h in the table is the full 100-round run, so the earlier
"~55× slower than the runner-up" divided a round-55 score by a round-100 time. Among the three
*discrete* methods at a matched 60k-call budget, ISM is in fact the fastest to its best (10,049 s
vs SA 13,735 s vs AdaLead 14,802 s).
(2) **FastSeqProp-STE is a cheap mid-table result** (54% of ISM's log_gap). Its wall-time advantage
is a budget difference, not a per-call speedup: wall-clock tracks oracle calls.
(3) FastSeqProp-Gumbel is weak on this landscape. **AdaLead's 0.04 is a budget artifact, not a
property of the method** — it ran at 240 oracle calls against ISM's 60,000. At matched budget it
reaches 0.888, and below 20k calls it *beats* ISM (0.328 vs 0.020 at ~2k). See the ladder in
`budget_sweep/`. (4) **ISM is robust across seeds**: an existing 8-seed ISM/MHB/log_gap sweep
(5 random + 3 endogenous starts, `seed-exploration`) spans **1.06–1.18 (mean 1.14)** — overlaid on the
ISM bar in panel A. NB those seeds used *varied* starts, so the matched seed42 bar (0.99) is one
specific (low-end) start, not the seed mean; only ISM is multi-seeded here, the other methods are
single-seed42. Source: `sequences/ism_seed_distribution.csv`.

> **⚠ Panel B vs Panel C.** Panel B's x-axis is each method's *native step* (ISM round ≠ SA iter ≠
> AdaLead generation ≠ gradient step) — **not comparable**, and it makes ISM look fast (100 rounds)
> when it is the **slowest in wall-clock (~5 h)**. **Panel C plots the same convergence vs wall-clock
> time** (log scale) — the comparable cost axis: in the 10²–10³ s window FastSeqProp-STE dominates,
> and ISM only overtakes after hours. The rigorous comparisons are panels A + C and the table.

## Matched configuration (held constant; only the optimizer varies)

target `midbrain hindbrain boundary` @ 16hpf · objective **log_gap** ε=0.1 · background = mean of all
other 16hpf cell types · **seed42** 200 bp start (read from the canonical `config_ism.json`) · 200 bp
element + **EBFP** (717 bp) cargo · locus chr4:29,480,218 · Zebrahub DanioDecima checkpoint. ISM/SA/
AdaLead trajectories are reused from `agenticCRE-auto-design/auto_design/benchmark/seed42_mhb/`.

## Layout

- `run_optimizer.py` — runs one method (`fastseqprop_ste|fastseqprop_gumbel|ledidi`) on the matched config.
- `submit_jobs.sh` — SLURM submit (GPU; `--exclude=gpu-i-1` to avoid the sm_120 pro6000 the env's torch can't run).
- `harmonize.py` → `outputs/{combined_trajectories,final_scores}.csv`.
- `make_panel.py` → `figures/unified_optimizer_mhb.{png,pdf}` (styled via the **figure-style** skill —
  `apply_style` + `get_palette` + `save_figure`; passes 17/17 quality checks, editable-text PDF).
- `sequences/final_scores.csv`, `sequences/final_sequences.fasta` — committed deliverables (6 methods).
- `sequences/ism_seed_distribution.csv` — per-seed ISM finals (n=8, varied starts) for the panel-A overlay.
- `outputs/` — raw per-method `trajectory.csv` / `summary.json` / SLURM logs (**gitignored**).

## Regenerate

```bash
# 1. run the 3 new methods on GPU (ISM/SA/AdaLead reused from auto-design):
bash analysis/mhb-optimizer-benchmark/submit_jobs.sh
# 2. once done:
python analysis/mhb-optimizer-benchmark/harmonize.py
python analysis/mhb-optimizer-benchmark/make_panel.py
```

## Caveats

- **⚠ The ISM ≫ SA ≫ AdaLead scores are at each method's *default* oracle budget — NOT iso-compute** (ISM ~60k calls, SA ~8k, AdaLead ~240). At *matched* budget the gap nearly closes: SA→0.957, AdaLead→0.888 at 60k vs ISM 0.989, and SA/AdaLead even slightly exceed ISM at ~20k. Don't read these as an intrinsic method ranking — see the budget ladder `budget_sweep/README.md` + `figures/budget_vs_score_mhb.{png,pdf}` (figure-index **E0b**).
- **Single seed (seed42)** head-to-head; multi-seed replication is a follow-up.
- ISM/SA/AdaLead edit discrete sequences; FastSeqProp/Ledidi optimize a continuous relaxation then
  hard-decode. **All final scores are hard-sequence log_gap evals** at the matched locus (with cargo),
  so endpoints are comparable.
- Ledidi was extended to optimize log_gap + insert the EBFP cargo (it previously did neither) so it
  could join the matched comparison; see `src/agenticcre/sdk/tools/ledidi_tools.py`.
- Ledidi appears as an endpoint (panel B): its library logs a composite loss, not per-step log_gap.

Spec: `docs/superpowers/specs/2026-06-16-mhb-optimizer-benchmark-design.md`.

## SI-3 — why greedy ISM is the default optimizer

`figures/si3_optimizer_choice.{png,pdf,svg}`, generated by `make_si3_panel.py` from committed CSVs in
`sequences/`. **The rendered images are gitignored (local-only)** — rebuild with
`python make_si3_panel.py`, no GPU needed. See `figures/README.md` for the locus, genomic cassette
and CSV→panel map, and `sequences/README.md` for provenance and the caveat ledger.

Four panels: (a) final log_gap per optimizer as **points, not bars** — five of six methods are n=1,
so a bar would imply a distribution that was never measured; (b) the matched compute-budget ladder;
(c) convergence against **cumulative oracle calls**, the only axis comparable across methods; and
(d) target-vs-background at matched 60k, which shows what (b) cannot — equal log_gap does not mean
equal brightness (ISM T=1.29 vs SA T=0.95 at log_gap 0.99 vs 0.96). Panel (a) is explicitly **not**
iso-compute, so it ships alongside the ladder as rule R6 requires.

The honest claim is *not* "ISM dominates" — at ≤8k oracle calls it is the worst of the three
discrete methods. One supporting result lives in the caption rather than a panel: AdaLead cannot
exploit ISM basins (warm-started on 8 ISM optima it never improved on 1.1929 over 300 generations).
The former companion claim, that Ledidi's failure was architectural because its edit penalty spanned
the full 524 kb context, is withdrawn — that penalty's reference was itself in the wrong channel
order, so its 15,173 → 39,184 climb was counting the decode permutation.

Get the caption with `python make_si3_panel.py --print-caption`.

Harness: 16/17 checks pass. The one `text_overlap` WARN is a verified false positive. A
visible-only collision scan (tick labels clipped to their axis view limits) reports **0 real
in-panel collisions**, and the one flagged pair involving the suptitle was measured at a **78 px
gap**. The harness compares label bounding boxes without clipping to the view, so it also counts
tick-label objects for ticks that lie outside the axes and are never drawn.

Design: `docs/superpowers/specs/2026-08-10-si3-optimizer-choice-figure-design.md`
Plan: `docs/superpowers/plans/2026-08-10-si3-optimizer-figure.md`

---

## SI-3 replication (in progress) — 5 shared starts × 5 optimizers on the real reporter

Design: `docs/superpowers/specs/2026-08-12-si3-replication-design.md` (approved).
Replaces every n=1 arm above with n=5 on **matched random start sequences**, so the
ordering either survives replication or is reported as unresolved. **Nothing above
carries over**: those runs are legacy chr4/EBFP and are not comparable to the real
reporter.

### Start sequences

`sequences/si3_start_sequences.fasta` — five 200 bp random starts, shared by all 25
runs. Generated by `make_start_sequences.py` from `numpy.random.default_rng(20260812)`
in one pass; `python make_start_sequences.py --check` reproduces it byte for byte.

```
sha256  b0a966a8cb2c406017c65922f8c9fdb501e02acc11547eaf7112e916f0c62bbc
```

**Random starts only.** Mixing in endogenous starts triples the ISM spread
(SD 0.0147 → 0.0405 on `sequences/ism_seed_distribution.csv`) and would
re-manufacture the "unresolvable" verdict this experiment exists to test.

### What `run_optimizer.py` now does

| flag | effect |
|---|---|
| `--scaffold {legacy,real}` | `real` = pIGLET14a + mouse β-globin minP + mNeonGreen + SV40 polyA, resolved **through `agenticcre.construct`**. `legacy` = EBFP at chr4:29480218, no minimal promoter. |
| `--start-fasta` / `--start-index` | select one of the five shared starts. Omit both for the legacy seed42 start. |
| `--budget N` | target **measured** oracle calls (discrete methods only). |
| `--seed` | optimizer RNG seed; defaults to the start index. |

Methods: `ism`, `sa`, `adalead`, `fastseqprop_ste`, `fastseqprop_gumbel`, `ledidi`.

**Oracle calls are measured, not derived.** Three independent counters run on every
job and are all written to `summary.json`: a counter inside `ZebrafishDecimaTools`
(`oracle_calls`), a wrapper on `predict_activity` / `predict_activity_batch`
(`OracleMeter`), and a row counter at `model.forward` (`ForwardPassCounter`). The
published AdaLead 60k point was computed analytically and is "slightly flattered"
because the formula excludes rollout offspring; nothing here is computed that way.

**Trajectories are keyed on cumulative measured calls** (`trajectory_by_oracle_calls.csv`,
one row per call), so the ladder rungs 1,800 / 7,800 / 19,800 / 60,000 all read off a
single 60k run at n=5 per rung. `summary.json` carries them as
`ladder_rungs_best_so_far`.

**Per-cell-type prediction vectors** are stored for the best and the final sequence,
with the cell-type labels and task indices recorded in order
(`summary.json → celltype_panel`, `best.celltype_predictions`,
`final.celltype_predictions`). MHB @ 16 hpf has **25 heads** on the Zebrahub
checkpoint (1 target + 24 background) out of 304 tasks — the panel is sparse at 19.7%
occupancy, so never assume a label exists at a given timepoint.

### Submitting

`submit_jobs.sh` prints the sbatch lines and exits; `--submit` queues them.

```bash
./submit_jobs.sh                                    # show the 25
./submit_jobs.sh --submit                           # queue the 25 (~78 GPU-h)
./submit_jobs.sh --submit --method ism --start 0 \
    --budget 1800 --time 00:30:00 --tag dryrun      # the section-6 dry-run gate
```

`--cpus-per-task=2 --mem=8G`, from `seff` on this exact workload: a 32,000-call SA
peaked at 0.93 GB and a 60,000-call AdaLead at 1.60 GB. `--time` is 08:00:00 for the
discrete methods (~5 h at 60k) and 01:00:00 for the gradient methods.
`--exclude=gpu-i-1` always: that card is a pro6000 / sm_120 and gReLu's torch has no
kernel for it.

### Verification

```bash
pytest analysis/mhb-optimizer-benchmark/test_si3_replication.py -q   # 28 guards
python analysis/mhb-optimizer-benchmark/verify_legacy_equivalence.py # legacy == HEAD
python analysis/mhb-optimizer-benchmark/make_start_sequences.py --check
```

`testpaths = ["tests"]` in `pyproject.toml`, so a bare `pytest` does **not** collect
`test_si3_replication.py`. Name it explicitly.

`verify_legacy_equivalence.py` imports `git show HEAD:...run_optimizer.py` alongside
the working-tree version, stubs the oracle, drives both through `main()` and compares
the configuration handed to the optimizer. The three pre-existing methods are
stochastic, so comparing one re-run score would settle nothing; comparing the inputs
settles it exactly.

### Known limitation — two of the five arms are scaffold-unaware

`optimize_sequence_gradient` (`_build_gradient_input`) and `ledidi_edit`
(`_build_model_mask`) build their own model input and place `element + cargo` at the
+1. Neither reads `tools.minimal_promoter_seq`. On `--scaffold real` they therefore
**optimize under legacy element-at-TSS placement and are scored under
promoter-anchored placement**. `run_optimizer.py` prints a warning and records
`scaffold_aware_optimizer: false` in `summary.json`. ISM, SA and AdaLead go through
`predict_activity` and are scaffold-aware.

### Dry-run gate — PASSED (job 35595710, 2026-08-18)

One ISM job at 1,800 measured oracle calls on the real scaffold, 10 min 36 s of GPU.

| gate | result |
|---|---|
| **a.** scaffold resolves to the real reporter | `pIGLET14a` · `chr14:32826253` · `beta_globin_min` 129 bp · `mNeonGreen` · cargo 876 bp · leader 30 bp · SV40 polyA — printed by the job from the registry |
| **b.** measured calls == analytic 1,800 | meter **1800** · class counter **1800** · `model.forward` rows **1800**; `measured_minus_analytic: 0` |
| **c.** per-cell-type vector has 25 entries | `n_celltypes: 25` (1 target + 24 background) out of 304 tasks; `len(best.celltype_predictions) == 25` |
| **d.** wall-clock extrapolates to ~5 h at 60k | 590.3 s for 1,800 calls = **0.328 s/call** → **5.47 h** at 60,000 |

`seff`: 2.28 GB / 8 GB (28.5%), CPU 48.7% on 2 cores, 10:36 of a 30:00 request.

The dry run also confirms the **endogenous-ceiling shape carries to the real
scaffold**: after 3 ISM rounds the log_gap is 0.053 (T 0.245, B 0.227). Never compare
that to the legacy chr4/EBFP numbers in the table above — different scaffold,
roughly 10× different absolute T.
