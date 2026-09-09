# MHB optimizer-benchmark figures — what they are and how to rebuild them

Four figures live here. **`si3_specificity` is the current SI-3 manuscript figure**; it re-derives
every arm from its own run artifact and replaces `si3_optimizer_choice` for the manuscript.
The remaining two are provenance (E0 / E0b).

| Figure | Role | Generator | Panels |
|---|---|---|---|
| `si3_specificity.{png,pdf}` | **SI-3, manuscript** | `../make_si3_specificity.py` | 6 (a–f) |
| `si3_optimizer_choice.{png,pdf,svg}` | SI-3 predecessor, superseded | `../make_si3_panel.py` | 4 (a–d) |
| `unified_optimizer_mhb.{png,pdf}` | E0 — 6-method head-to-head, superseded | `../make_panel.py` | 4 (a–d) |
| `budget_vs_score_mhb.{png,pdf}` | E0b — budget ladder, folded into SI-3 panel b | `../budget_sweep/make_budget_panel.py` | 1 |

> **The SI-3 images are gitignored — local-only, by design.** `.gitignore` excludes
> `analysis/mhb-optimizer-benchmark/figures/*.png`, `*.pdf` and `*.svg` (same policy as
> `analysis/polygraph-validation/figures/`). The reproduction code and every input CSV are
> committed instead, so `python make_si3_panel.py` rebuilds both files in seconds with no GPU.
> **This README is tracked.** The older E0/E0b images predate the rule and remain tracked.
> If you cloned fresh and `figures/` looks empty apart from this file, that is expected — run the
> commands below.

Rebuild everything from a clean checkout — all three read **only committed CSVs** under `../sequences/`:

```bash
source scripts/activate_grelu.sh          # or: module load anaconda && conda activate gReLu
cd analysis/mhb-optimizer-benchmark

python derive_si3_specificity.py --check-committed          # re-read every run artifact
python make_si3_specificity.py                              # SI-3 (current)
python make_si3_specificity.py --print-caption              # the caption, with all caveats

python make_si3_panel.py                                    # SI-3 predecessor, superseded
python make_si3_panel.py --print-caption

python make_panel.py \
  --combined sequences/combined_trajectories.csv \
  --final    sequences/final_scores.csv \
  --ism-seeddist sequences/ism_seed_distribution.csv \
  --out-png  figures/unified_optimizer_mhb.png              # E0

python budget_sweep/make_budget_panel.py                    # E0b
```

No GPU needed — these are plotting-only. All three go through the figure-style skill
(`apply_style` + `get_palette` + `save_figure`), emitting PNG @300 DPI + editable-text PDF.

---

## The optimization that produced the data

Every score in every panel comes from **one frozen configuration**. Only the optimizer varied.

| Knob | Value | Source |
|---|---|---|
| Target | `midbrain hindbrain boundary` @ **16 hpf** | `run_optimizer.py:35-36` |
| Objective | `log_gap = log(T+ε) − log(B+ε)`, **ε = 0.1** | `run_optimizer.py:41` (`RATIO_EPSILON`) |
| Background (B) | mean over **all other 16 hpf cell types** | — |
| Oracle | **Zebrahub DanioDecima** (Decima fine-tuned on Zebrahub multiome) | `run_optimizer.py:27-30` |
| Genome | **GRCz11** (danRer11) | `run_optimizer.py:60` |
| Seed | **42**, single seed (except ISM's n=8 overlay) | `run_optimizer.py:250` |

### Locus — `MHB_default`

```
chromosome   chr4  (CHROMOSOME = "4")
TSS position 29,480,218            (TSS_START)
context      524,288 bp             (WINDOW_SIZE)  — Decima's receptive field
element off. 163,840 bp from context start (TSS_OFFSET)
```

This is the `MHB_default` insertion site in the construct registry (`configs/constructs.yaml`) — the
original Decima-optimization locus, **not** a safe-harbour attP site.

### Genomic cassette — LEGACY scaffold

```
[ 200 bp designed element ]  +  [ EBFP cargo, 717 bp ]
   ^ this is what the                ^ EBFP_CARGO_SEQ, from the construct registry
     optimizer mutates                 (agenticcre.sdk.tools.decima_tools)
```

The 200 bp element is inserted at chr4:29,480,218 inside the 524 kb context, immediately upstream of
the EBFP cargo, and the whole construct is scored by DanioDecima. `final_sequences.fasta` contains
**only the 200 bp elements** — the cargo is the scoring context, not part of the deliverable sequence.

**⚠ This is NOT the reporter that goes to the wet lab.** The real construct (PR #218, 2026-07-03) is
**pIGLET14a + mouse β-globin minimal promoter + mNeonGreen + SV40 polyA**, and it runs
**T ≈ 0.8–1.1 versus this legacy cassette's T ≈ 10.4 — roughly 10× lower**. Consequences:

- Optimizer **rankings and ratios here are scaffold-independent** and safe to quote.
- **Absolute T and B values are not** comparable to any real-scaffold figure. Never put a legacy T
  next to a real-scaffold T in the same panel or sentence (one scaffold per figure, named in the
  caption — risk R3 in the v1 plan).

### The seed42 start sequence (200 bp)

All arms start from this exact string, read from
`agenticCRE-auto-design/auto_design/benchmark/seed42_mhb/config_ism.json`:

```
GCAGGCAAGTGGGGCACCCGTATCCTTTCCAACTTACAAGGGTCCCCGTTGTGCGCCAGAGGAAGTCACTTTATATCCGCGC
ACGGTACTCCTTTTTCTAGTTCTTTCTGCGCTGCATCACATGACTACCCAAAGAAAGACACCCGGGACGGAGATGTACGACC
TACGGTCAGCCTGGAGAGTGAATGGTGGAGGTTCAG
```

⚠ Do **not** confuse this with `ism_seed_distribution.csv`'s `random_seed42` (final log_gap 1.174),
which is a **different** start sequence from the seed-exploration campaign. The matched-benchmark
seed42 scores **0.989**.

---

## si3_specificity — which input feeds which panel

`make_si3_specificity.py` reads **one** table, `../sequences/si3_rederived.csv`, plus three
committed CSVs. The derived table is written by `../derive_si3_specificity.py`, which reads each
arm's own run artifact and records that file path in the row's `source_file` column — so every
number in the figure traces to the file that produced it, and the script hand-types none of them.

| Panel | Inputs | What it shows |
|---|---|---|
| **a** log_gap per arm (points) | `si3_rederived.csv` (7)<br>`ism_seed_distribution.csv` (8) | one dot per arm; ISM's 8 starts as open circles and a shaded band |
| **b** published → re-derived | `si3_rederived.csv` `prior_log_gap` → `log_gap` | the 1-of-6 survival tally |
| **c** matched budget | `budget_scores.csv` (13)<br>`si3_rederived.csv` off-ladder arms | the ladder, plus SA-1prop @32k and AdaLead @59,993 |
| **d** activity dumbbells | `si3_rederived.csv` `target_mean`, `background_mean` | brightness reorders the arms; AdaLead leads at T 2.081 |
| **e** time-to-best | `si3_rederived.csv` `time_to_best_s`<br>`budget_walltime.csv` (13) | why no speed multiple is printed |
| **f** limits | none (prose) | what the figure does not license |

Two artifact roots are needed by the derivation, because the runs live in the worktrees that
produced them. Both default correctly; override with `--refresh-root` / `--ledidi-root`:

```
agenticCRE-si3-refresh/analysis/mhb-optimizer-benchmark/outputs   SA-1prop, AdaLead 60k, both FSP
agenticCRE-ledidi-fix/analysis/mhb-optimizer-benchmark/outputs    Ledidi post-encoding-fix
```

`--check-committed` asserts that PR #244's committed JSON copies under `../sequences/` still match
the raw runs. They did at 2026-08-12, byte for byte.

> **RETIRED 2026-08-24 — `si3_replication` IS SI-3.** `si3_optimizer_choice` and
> `si3_specificity` are both n=1 on the legacy chr4/EBFP scaffold, kept as the audit
> record only. Their rendered images on disk predate the Ledidi correction; regenerating
> them would not make them current, because the gap is scaffold and n, not rendering.
>
> **SUPERSEDED FOR RANKING (2026-08-20).** Everything in this section describes the n=1
> legacy-scaffold figure. `si3_replication.{png,pdf}` now measures the same five methods from
> five shared starts on the real reporter scaffold, n=5 per arm: AdaLead 1.131, ISM 1.118,
> SA-1prop 1.075, Ledidi 1.068, FSP-STE 1.015. The resolution argument below was CORRECT --
> the leading pair are still unseparated, now by replicates (difference 0.013, SE 0.012) rather
> than by one arm's start spread. But the ORDERING below does not transfer: SA-1prop drops from
> first to third and ISM rises from third to second. Cite the replication, not this.

**ISM ranks third, not fourth.** Two arms sit above it (SA-1prop 1.232, AdaLead 1.193). PR #244's
body and the handoff brief both said "fourth"; the ordering in `si3_rederived.csv` says third, and
`tests/unit/test_si3_specificity.py::test_ism_ranks_third_at_the_matched_start` pins it.

**Panel (a)'s resolution comes from ISM, and it is coarser than the ordering.** ISM's 8 start
sequences span 1.059–1.178 at the same 60,000 calls — a spread of 0.119, which is **3.05x** the gap
between the top two arms (0.039). The matched-benchmark start (0.989) is below all 8. Against ISM's
best start, AdaLead's iso-budget lead falls from 0.203 to **+0.014**. Nothing in this figure
resolves rank.

**Two different things are both called "seed 42".** `ism_seed_distribution.csv`'s `random_seed42`
row scores **1.174** — a random start sequence *generated with* seed 42, one of the 8 in the band.
The ISM arm plotted in every panel scores **0.989** — the fixed 200 bp start string all seven arms
share, from the benchmark's `config_ism.json`. They are not one run disagreeing with itself. Do not
quote 1.174 as the benchmark ISM number. `test_the_two_seed42_numbers_are_distinguishable_in_the_data`
fails if the two ever coincide.

**Ledidi's step count is recorded three ways and only one is right.** `final_scores.csv` stores 38
in an `n_steps` column, but 38 is the *edit count* (`num_edits` in the run summary; the final
`input_loss` is also 38.0). `ledidi_history.csv` has 1,000 iterations. The derivation reads the
history file and reports 1,000 gradient steps; it assigns Ledidi **no** oracle-call budget, because
a gradient step is not a forward-pass equivalent. The "~541 steps" in PR #244's body is the
**retracted** run's iteration count: `outputs/ledidi/ledidi_history.csv` has exactly 541 rows
(early-stopped), against `outputs/ledidi_fixed/ledidi_history.csv`'s 1,000. It was lifted from a
note about the old run and applied to the fixed arm's row.

---

## si3_optimizer_choice (superseded) — which CSV feeds which panel

All under `../sequences/`. Full provenance and the caveat ledger: `../sequences/README.md`.

| Panel | CSVs | Columns used |
|---|---|---|
| **a** final log_gap per optimizer (points) | `final_scores.csv` (6)<br>`ism_seed_distribution.csv` (8)<br>`gumbel_sweep_scores.csv` (7)<br>`reproducibility_spread.csv` (2) | `final_log_gap`; `final_log_gap`; `best_hard_score` where `arm=="Gumbel"`; `log_gap` |
| **b** compute-budget ladder | `budget_scores.csv` (13) | `budget_calls`, `log_gap` |
| **c** convergence vs cumulative oracle calls | `combined_trajectories.csv` (1233) | `method`, `step`, `log_gap` (×`_CALLS_PER_STEP`) |
| **d** T vs B at matched 60k | `budget_scores.csv` filtered `budget_calls==60000` | `target_mean`, `background_mean`, `log_gap` |
| *(caption only)* Ledidi mechanism | `ledidi_loss_trajectory.csv` (315)<br>`ledidi_cross_target.csv` (3) | `input_loss`, `output_loss`; `ledidi_score`, `ism_score` |
| *(caption only)* cost vs budget | `budget_walltime.csv` (13) | `wall_total_s`, `time_to_best_s` |

**Panel a is a dot plot, not a bar chart, on purpose.** Five of the six methods are **n=1** — SA,
AdaLead and Ledidi have no replicate anywhere. A bar implies a summary statistic over a distribution
that was never measured; a single dot asserts a single measurement. Open markers appear only where
additional runs genuinely exist: ISM (8 varied *start sequences* — a seed distribution, not a matched
error bar), FastSeqProp-Gumbel (6 *hyperparameter* configs), FastSeqProp-STE (1 re-run of the
identical config, which lands at 0.5318 vs 0.5352 — this method is not bit-reproducible).
**Real error bars would need a multi-seed run across all six methods** (~24 GPU-h at a matched 20k
budget); that is the standing follow-up in `../HANDOFF-optimizer-deep-dive.md` §5.3.

**Panel c's x-axis conversion is exact, not approximate.** Native steps are not comparable across
methods (an ISM round costs 600 calls, an SA iteration 8), and plotting against them flatters ISM.
`_CALLS_PER_STEP` = {ISM: 600, SA: 8, AdaLead: 8}, verified: 100×600 = 60,000, 1001×8 = 8,008,
30×8 = 240 — matching the E0 budgets. Gradient methods are omitted because a gradient step is not a
forward-pass equivalent (the same reason they are absent from the budget ladder).

Regenerate the six rescued CSVs with `python ../rescue_source_data.py --out-dir ../sequences`
(byte-reproducible; all 13 ladder values reproduce the committed numbers bit-exactly).

---

## Three things to know before quoting these figures

1. **Panel a is not iso-compute.** Each method ran at its own default budget (ISM ~60k oracle calls,
   SA ~8k, AdaLead ~240). Use panel b for any ranking claim. Bars alone = overclaim (rule R6).
2. **"ISM is ~55× slower" is a budget confound** and appears only on the superseded E0 figure.
   Wall-clock tracks oracle calls across all three discrete methods, and at matched 60k ISM reaches
   its best result *first*: **10,049 s** vs SA 13,735 s vs AdaLead 14,802 s. That is panel c.
3. **Scores are best-over-trajectory, not endpoints.** ISM's 0.98937 is **round 55** of 100
   (round 100 = 0.98909), and the ISM entry in `final_sequences.fasta` is that round-55 sequence.
   `harmonize.py` pairs this score with the *run-total* wall-clock, so E0 panel C mixes operating
   points; `budget_walltime.csv` keeps `time_to_best_s` and `wall_total_s` in separate columns.

Design: `@/docs/superpowers/specs/2026-08-10-si3-optimizer-choice-figure-design.md`
Plan: `@/docs/superpowers/plans/2026-08-10-si3-optimizer-figure.md`
