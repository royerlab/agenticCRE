# Handoff — Optimizer re-runs deep dive (FastSeqProp / Ledidi / AdaLead / SA / ISM)

**For:** an agent (or future session) picking up the optimizer comparison cold.
**Worktree:** `agenticCRE-optimizer-deep-dive` / branch `optimizer-deep-dive` (off `main`, HEAD = merged benchmark #197/#198/#199).
**Created:** 2026-06-16. **Prereq reading:** this file, then the benchmark `README.md` + spec (paths below).

---

## 1. Mission

The merged "unified optimizer benchmark" answered *"which optimizer wins on one matched MHB problem at the configs we happened to use?"* — a **single-seed42, single-config-per-method snapshot**. It is NOT yet a fair or robust verdict. This deep dive turns that snapshot into a defensible claim by attacking three things, in priority order:

1. **HP tuning & fairness** — the weak methods were run with off-the-shelf / borrowed configs (Gumbel literally inherited STE's hyperparameters), and the methods were given *wildly unequal oracle-call budgets*. Re-run each method tuned and at a matched compute budget; report best-of-sweep.
2. **Mechanism** — *why* do the gradient/population methods stall on this rugged, low-baseline (B≈0.04) landscape? Quantify the relaxation→hard-decode gap and the gradient signal, don't just assert "rugged."
3. **Multi-seed robustness** — replace point estimates with distributions: N seeds × all 6 methods, seed-paired starts.

"Done" = an updated figure + short report where the ranking is stated **with matched budget, tuned configs, and seed distributions** — and any claim that survives those is one a reviewer can't trivially knock down.

(Out of scope for now, per user: generalizing the head-to-head to other targets/adaxial.)

---

## 2. What's already established (don't re-derive)

Merged result (single seed42, MHB@16hpf, log_gap ε=0.1, the configs in §4):

| Method | final log_gap | T | B | wall-clock | ~oracle calls* |
|---|---|---|---|---|---|
| **ISM** (greedy) | **0.99** | 1.29 | 0.42 | ~5.1 h (slowest) | **~60,000** |
| **FastSeqProp-STE** (gradient) | **0.54** | 0.70 | 0.37 | ~5.5 min | ~500 grad steps |
| SA (simulated annealing) | 0.38 | 0.27 | 0.15 | ~39 min | ~8,000 |
| FastSeqProp-Gumbel | 0.06 | 0.13 | 0.12 | ~6.8 min | ~500 grad steps |
| AdaLead (evolutionary) | 0.04 | 0.04 | 0.03 | ~1.2 min | **~240** |
| Ledidi (gradient editing) | −0.02 | 0.045 | 0.048 | ~6.4 min | ~1,000 (155 edits, no gain) |

\* *Approximate, and the crux of the fairness problem — see §5.1.* ISM is multi-seeded already: an 8-seed ISM/MHB/log_gap sweep (varied starts) spans **1.06–1.18 (mean 1.14)**; the matched-seed42 bar (0.99) is one low-end start. All other methods are single-seed42.

**Provenance / artifacts (all in `main`):**
- Figure: `analysis/mhb-optimizer-benchmark/figures/unified_optimizer_mhb.{png,pdf}` (2×2; styled via figure-style skill, 17/17 checks).
- README (results + caveats): `analysis/mhb-optimizer-benchmark/README.md`.
- Spec: `docs/superpowers/specs/2026-06-16-mhb-optimizer-benchmark-design.md`.
- Figure index entry: `docs/manuscript-figure-index.md` → **E0**.
- Memory: `mhb_optimizer_benchmark.md`, `fastseqprop_optimization.md`, `seed-exploration.md`, `autodesign_v9.md`, `hpc_gpu_specs.md`, `slurm-resources.md`.

---

## 3. Matched configuration (FROZEN — keep identical across every new run, or results stop being comparable)

| Knob | Value | Source of truth |
|------|-------|-----------------|
| Target | `"midbrain hindbrain boundary"` @ `"16hpf"` | benchmark |
| Objective | **log_gap**, ε=0.1: `log(T+ε) − log(B+ε)` | `zebrafish_decima_tools._compute_objective` |
| Background (B) | mean of **all other** 16hpf cell types | same |
| Start | the **seed42** 200 bp string, fed explicitly (NOT regenerated) | `agenticCRE-auto-design/auto_design/benchmark/seed42_mhb/config_ism.json["start_sequence"]` |
| Element / cargo | 200 bp element + **EBFP** (717 bp) cargo (`EBFP_CARGO_SEQ`) | `agenticcre.sdk.tools.decima_tools` |
| Locus | chr4:29,480,218 (`MHB_default`); `window_size=524288`, `tss_offset=163840` | `run_optimizer.py` |
| Oracle | Zebrahub DanioDecima `…decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0` | `run_optimizer.py:CHECKPOINT_DIR` |
| Final score | **hard-sequence** log_gap at the matched locus WITH cargo (via `predict_activity` + `_compute_objective`) | authoritative for every method |

The start string is byte-identical across `config_ism.json` / `config_sa.json` / `config_adalead.json` and is read by the FSP/Ledidi runner — verified. Keep it that way.

---

## 4. Exact configs that produced the table (the thing the dive will VARY)

**New runs** (`analysis/mhb-optimizer-benchmark/run_optimizer.py`):
- **FastSeqProp-STE** — `optimize_sequence_gradient(max_iterations=500, learning_rate=0.01, temperature=1.0, temperature_anneal=0.995, logit_normalization=True, entropy_weight=0.01, eval_every=10, early_stopping_patience=50, use_gumbel=False, objective_mode="log_gap", ratio_epsilon=0.1)`.
- **FastSeqProp-Gumbel** — *identical to STE*, only `use_gumbel=True`. ⚠ **This is the #1 fairness bug** — see §5.1.
- **Ledidi** — `ledidi_edit(max_iter=1000, learning_rate=0.1, tau=1.0, l=1e-5, batch_size=1, early_stopping_iter=300, eps=0.01, objective_mode="log_gap", ratio_epsilon=0.1, cargo_seq=EBFP)`. `lr≥1.0` NaNs on the 524 kb context; `batch_size=1` for backprop memory.

**Reused** (from `agenticCRE-auto-design/auto_design/benchmark/seed42_mhb/`, NOT re-run):
- **ISM** — `config_ism.json`: `n_steps=100` (greedy; each step scans 200 pos × 3 alt bases).
- **SA** — `config_sa.json`: `max_iterations=1000, mutations_per_step=3, proposals_per_step=8, temp_init=1.0, temp_exponent=0.5`.
- **AdaLead** — `config_adalead.json`: `n_population=8, n_generations=30, mutations_per_offspring=3, recombination_rate=0.1, top_k=4`.

**Code that was added for the benchmark** (already in `main`/this branch): `src/agenticcre/sdk/tools/ledidi_tools.py` gained `_neg_specificity` + `objective_mode`/`ratio_epsilon`/`cargo_seq` (log_gap + EBFP cargo; defaults preserve legacy `simple`/no-cargo). `optimize_sequence_gradient` in `zebrafish_decima_tools.py` already supports `use_gumbel`/`objective_mode`/`ratio_epsilon`.

---

## 5. Open questions / known limitations (the meat — grouped by the 3 chosen threads)

### 5.1 HP tuning & fairness  ← start here

- **⚠ Unequal compute budgets (the biggest threat to the current ranking).** Oracle-call counts (§2) differ by ~250×: ISM ~60k, SA ~8k, AdaLead ~240. **AdaLead's 0.04 is plausibly starvation, not a verdict.** First experiment: re-run all methods at a **matched oracle-call budget** (pick a budget, e.g. ~10k evals: AdaLead → far more generations/population; ISM → capped; FSP/Ledidi → grad steps to roughly match wall-clock or eval count). Report how the ranking moves. This single change may be the headline of the dive.
- **⚠ Gumbel ran with STE's hyperparameters.** Your own note `fastseqprop_optimization.md`: *"never reuse STE HPs for Gumbel"* (STE ≈70% of ISM, Gumbel ≈62% **when each is tuned**). Gumbel's 0.06 vs the prior ~0.62×ISM expectation screams mis-tuning. Re-tune Gumbel's temperature schedule, `learning_rate`, `entropy_weight`, anneal rate, hard-vs-soft sampling. Hypothesis: tuned Gumbel reaches ~0.4–0.5, not 0.06.
- **Ledidi never beat baseline** (−0.02, 155 edits). Sweep the edit penalty `l` (budget), `learning_rate`, `tau`, `max_iter`. Does it ever clear 0? If not even with a generous budget, that's a real (reportable) negative.
- **FSP-STE: is 0.54 its ceiling or HP-limited?** Sweep `learning_rate`, `max_iterations`, `entropy_weight`, anneal. Can it close toward ISM's 0.99, or is there a gradient-method ceiling on this landscape?
- **Fairness principle to adopt:** each method gets a small HP sweep at a matched budget; report **best-of-sweep** per method, not a single hand-picked config. Document the sweep grid.

### 5.2 Mechanism (diagnostic, may not raise scores)

- **Relaxation→hard-decode gap.** FSP/Ledidi optimize a continuous relaxation then hard-decode. Log BOTH the continuous objective and the hard-decoded eval per step. How much is lost on decode? This is the prime suspect for Gumbel's collapse.
- **Gradient signal at low baseline.** B≈0.04 for MHB; `log(B+ε)` is ε-dominated. Does the gradient through the log term vanish / saturate? Probe gradient norms over training. Compare against `simple` (linear) objective to isolate the log term's effect.
- **Why greedy ISM dominates.** Single-position greedy search exploits the rugged landscape that defeats gradients. Quantify (e.g. acceptance pattern, per-step gain curve) — this is the scientific "why ISM wins" story.
- **Ledidi is endpoint-only in the figure.** Its library logs a *composite* loss, not per-step hard-seq log_gap, so its trajectory is invisible (panel B shows it as a dashed endpoint). Instrument per-step hard-seq log_gap so it has a real convergence curve.

### 5.3 Multi-seed robustness

- Only ISM is currently multi-seeded. Run **all 6 methods × N seeds** with **seed-paired starts** (same start string per seed across methods, so differences are the optimizer, not the start). Suggested: the `seed-exploration` panel of 5 random + 3 endogenous starts.
- **Compute asymmetry:** FSP/Ledidi/AdaLead are cheap (~min); ISM is ~5 h/seed. Budget accordingly — maybe fewer ISM seeds, or run ISM seeds in parallel array jobs. Don't let ISM gate the whole sweep.
- Decide the **winner criterion** under overlapping distributions (mean? median? P(beats ISM)?) before running, so it's not p-hacked after.

---

## 6. Concrete first tasks (suggested order)

1. **Reproduce one cheap run end-to-end** to confirm the env + paths work: `source scripts/activate_grelu.sh`; run FSP-STE (the §4 config) on GPU; confirm final log_gap ≈ 0.54 and the start string is byte-equal to `config_ism.json["start_sequence"]`.
2. **Fix the Gumbel fairness bug** (§5.1): give Gumbel its own HP block in `run_optimizer.py` (do NOT share STE's). Small sweep. TDD any new code (the repo enforces it).
3. **Matched-budget re-run** (§5.1): pick a common oracle-call budget; re-run AdaLead/SA at that budget (edit the auto-design configs or add new ones — keep the FROZEN §3 config). This is likely the highest-impact result.
4. **Instrument the decode gap** (§5.2) for FSP/Ledidi.
5. Only then, if scientifically warranted, the **multi-seed sweep** (§5.3) — it's the most compute-heavy.
6. Re-render the figure (via the **figure-style skill**, see §7) and write a short report; promote artifacts at PR time.

---

## 7. Guardrails (repo rules that apply here)

- **Env:** `source scripts/activate_grelu.sh` (does module + conda `gReLu` + LD_LIBRARY_PATH + PYTHONPATH). Use `python3`/env python, not bare `python`.
- **GPU:** `--exclude=gpu-i-1` — that node is a pro6000 (Blackwell sm_120); gReLu's torch 2.6.0+cu124 supports ≤sm_90 and crashes with "no kernel image". Or request a ≤sm_90 type (a100/h100/h200/a40/a6000/l40s). A transient **Bus error** once killed a job at 30 s → just resubmit.
- **`AGENTICCRE_EXECUTION_MODE=direct`** when the runner already executes on a GPU node (bypasses inner SLURM submission; inner jobs fail on node-local `/tmp`).
- **Right-sizing (seff):** these single-seq MHB FSP/Ledidi runs use ≤8% of 32 GB and ~6–7 min → over-provisioned. `gpu:1 / 2cpu / 8G / 20min` is plenty. ISM is the only ~5 h job.
- **Figures:** MUST go through the **figure-style skill** (`figure-style:figure-style`) — `apply_style()` + `get_palette(n,"qual")` + `save_figure()` (PNG + editable PDF, verification harness). Pattern: `analysis/mhb-optimizer-benchmark/make_panel.py`. User flagged this explicitly once; don't ship plain-matplotlib figures.
- **TDD:** RED→GREEN for any new optimizer/objective code (repo convention; `tests/unit/test_ledidi_log_gap.py` is the template for objective tests).
- **Do NOT re-run ISM/SA/AdaLead's original seed42 trajectories as "authoritative"** — they're the reused baseline. If you re-run them at a *new* budget, treat that as a *new* labeled condition, don't overwrite the merged result.
- **Worktrees are never deleted; never rebase with active SLURM jobs** (`squeue` first). Heavy regenerable data stays gitignored under `analysis/*/outputs/`.
- **Artifact promotion at PR time:** durable docs/figures/bundles → main via this feature branch (`/finish-worktree` + `scripts/sync_worktree_artifacts.py`). Ask before leaving a `.md`/`.pptx` in the worktree.

---

## 8. Pointers

- Reused trajectories + configs: `agenticCRE-auto-design/auto_design/benchmark/seed42_mhb/` (`config_{ism,sa,adalead}.json`, `{ism,sa,adalead}/` output dirs, `slurm_*.out`).
- Benchmark code (this branch): `analysis/mhb-optimizer-benchmark/{run_optimizer,harmonize,make_panel}.py`, `submit_jobs.sh`, `README.md`.
- Regen: `bash analysis/mhb-optimizer-benchmark/submit_jobs.sh` → `python analysis/mhb-optimizer-benchmark/harmonize.py` → `python analysis/mhb-optimizer-benchmark/make_panel.py`.
- Memory (read for prior context): `mhb_optimizer_benchmark.md`, `fastseqprop_optimization.md` (STE/Gumbel HP rule), `seed-exploration.md` (the 8-seed ISM dist + endogenous-vs-random behavior), `autodesign_v9.md`, `hpc_gpu_specs.md`, `slurm-resources.md`.
