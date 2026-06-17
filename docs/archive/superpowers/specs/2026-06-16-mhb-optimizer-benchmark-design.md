# MHB ISM Optimizer Benchmark — Unified Head-to-Head (Design Spec)

- **Date:** 2026-06-16
- **Status:** Draft (awaiting user review)
- **Worktree/branch:** `agenticCRE-mhb-optimizer-benchmark` / `mhb-optimizer-benchmark` (off `main`)
- **Goal:** One *matched* figure comparing every sequence-optimization method we've tried, all
  optimizing the **same** objective on the **same** MHB design problem — the SI panel that's currently
  missing (each method was previously benchmarked in its own setup).

## Problem

We have strong but **non-comparable** optimizer evidence: ISM-vs-AdaLead-vs-SA (one setup),
FastSeqProp "≈70% of ISM" (another), Ledidi-vs-ISM (a third) — different targets/seeds/objectives.
A reviewer asking "which optimizer is best for CRE design?" has no single apples-to-apples figure.

## Goal / success criteria

A single figure where **only the optimizer varies**; everything else is held fixed. Six methods:
**ISM, SA, AdaLead** (reuse existing seed42 trajectories) + **FastSeqProp-STE, FastSeqProp-Gumbel,
Ledidi** (new matched runs). Success = all six produce a final hard-sequence log_gap at the matched
locus, plotted on common axes.

## Matched configuration (held constant across all 6)

| Knob | Value | Source of truth |
|------|-------|-----------------|
| Target | `"midbrain hindbrain boundary"` @ `16hpf` | existing seed42 benchmark |
| Objective | **log_gap**, ε = 0.1: `log(T+ε) − log(B+ε)` | `zebrafish_decima_tools.py` |
| Background (B) | mean of **all other** 16hpf cell types | `_compute_objective` |
| Start sequence | the **seed42** 200 bp string `GCAGGCAAGTGG…GGTTCAG` (fed explicitly, not regenerated, to guarantee identical start) | `config_ism.json` |
| Element / cargo | 200 bp element + **EBFP** (717 bp) cargo | benchmark configs |
| Locus | chr4:29,480,218 (`MHB_default`) | `constructs.yaml` |
| Oracle | Zebrahub DanioDecima checkpoint (`…pretrained_decima-human_rep0_lr3e-05_seed42/version_0`) | `decima_tools.py` |
| Seed | **42** (single seed, per user) | — |

## Components

### 1. Ledidi: add `log_gap` objective (code change)
`src/agenticcre/sdk/tools/ledidi_tools.py` — `FullSequenceWrapper` currently hardcodes loss
`-(target_mean − background_mean)`. Add an `objective_mode` param (default `"simple"` for
backward-compat) and, when `"log_gap"`, compute `-(log(T+ε) − log(B+ε))` (ε configurable, default 0.1).
T and B are means of differentiable model outputs, so the log form is differentiable. Thread
`objective_mode`/`ratio_epsilon` through `ledidi_edit()` / `ledidi_optimize()`.
- **Test:** unit test asserting (a) `simple` path unchanged, (b) `log_gap` loss value + gradient sign
  correct on a tiny stub oracle (no GPU/real model needed).

### 2. Matched runners (3 short GPU jobs)
A small driver per new method, all consuming the **same** seed42 start string + matched config:
- **FastSeqProp-STE** — `optimize_sequence_gradient(..., objective_mode="log_gap", ratio_epsilon=0.1,
  use_gumbel=False, learning_rate=0.01, temperature_anneal=0.995, max_iterations=500, eval_every=10)`.
- **FastSeqProp-Gumbel** — same, `use_gumbel=True`.
- **Ledidi** — `ledidi_edit(sequence=<seed42 str>, ..., objective_mode="log_gap", ratio_epsilon=0.1,
  learning_rate=0.1, batch_size=1, max_iter=1000, early_stopping_iter=300)` (lr/batch per the tuned
  524 kb-context values; lr≥1.0 NaNs).
Each writes a `trajectory.csv` with at least `step, specificity(=log_gap), target_mean,
background_mean, time_elapsed`, plus a `summary.json` (final hard-seq score + sequence). SLURM:
`gpu:1`, ~4 GB, ~30 min walltime each (runtimes ~6/6/3 min).

### 3. Trajectory harmonizer
A small module that loads all six `trajectory.csv` (3 existing from `agenticCRE-auto-design`, 3 new),
normalizes column names to `{method, step, log_gap, target_mean, background_mean, time_s}`, and emits
one tidy `combined_trajectories.csv` + a `final_scores.csv` (per method: final hard-seq log_gap, T, B,
n_steps, wall_s). Pure pandas; unit-tested on small fixtures.

### 4. The figure (deliverable)
`make_panel.py` → `unified_optimizer_mhb.{png,pdf}`:
- **Panel A — final log_gap per method** (bar chart, 6 bars). The rigorous head-to-head. Annotate each
  with (T, B). This is the load-bearing comparison.
- **Panel B — convergence vs iteration** (one line per method; x = each method's **native** step index,
  axis labeled "optimization step (method-native units)"; explicit caption that units differ — a
  *dynamics* view, not a cross-method speed claim). y = log_gap.
- **Panel C — T vs B scatter** (final point per method) — shows whether a method's log_gap came from
  raising target or suppressing background.
- Wall-clock (`time_s`) is retained in `combined_trajectories.csv`; a wall-clock-x convergence panel
  can be added on request (data already there).

## Data flow

existing 3 trajectories (auto-design worktree) ─┐
new 3 runs (FSP-STE/Gumbel, Ledidi) ────────────┼─► harmonizer ─► combined_trajectories.csv
                                                 └─►              ─► final_scores.csv ─► make_panel.py ─► figure

## Outputs & layout (promotion-ready)

`analysis/mhb-optimizer-benchmark/`:
- `figures/unified_optimizer_mhb.{png,pdf}` (committed)
- `sequences/final_sequences.fasta` (the 3 new optimized seqs; existing 3 already in auto-design) + `final_scores.csv` (committed)
- `README.md` manifest (committed) + raw trajectories/SLURM logs under `outputs/` (gitignored)

## Testing

- Ledidi `log_gap` loss unit test (stub oracle, CPU).
- Harmonizer unit test (small CSV fixtures → tidy frame; column-name robustness).
- `make_panel.py` smoke test (renders from a tiny fixture without error).
- Manual: confirm each new run's start sequence == the seed42 benchmark start string (byte-equal).

## Compute

3 new GPU SLURM jobs (FSP-STE ~6 min, FSP-Gumbel ~6 min, Ledidi ~3 min). ISM/SA/AdaLead **reused**
(no re-run). Total new GPU time ≈ 15 min.

## Non-goals (YAGNI)

- No N-replicate / multi-seed (single seed42 head-to-head, per user; multi-seed is a separate follow-up).
- No new objective modes beyond log_gap. No temporal/threshold objectives.
- No re-running ISM/SA/AdaLead (their seed42 trajectories are authoritative).
- Forward-pass-count axis deferred (not all trajectories log it).

## Risks / caveats

- **Iteration-axis comparability:** native units differ per method — mitigated by labeling + leaning on
  Panel A for the rigorous claim.
- **Different optimization spaces:** ISM/SA/AdaLead edit discrete sequences; FastSeqProp/Ledidi optimize
  a continuous relaxation then hard-decode. All **final scores are hard-sequence evals** at the matched
  locus, so endpoints are comparable; the caption will state the mechanism difference.
- **Ledidi numerics:** lr=0.1, batch_size=1 (524 kb backprop); ε=0.1 keeps `log(B+ε)` well-defined at
  the low B (~0.04) seen for MHB.
