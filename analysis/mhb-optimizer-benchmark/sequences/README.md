# SI-3 optimizer-benchmark figure source data

Every number in SI-3 traces to a CSV in this directory. Regenerate the derived files with:

```bash
python analysis/mhb-optimizer-benchmark/rescue_source_data.py \
    --out-dir analysis/mhb-optimizer-benchmark/sequences
```

Design spec: `docs/superpowers/specs/2026-08-10-si3-optimizer-choice-figure-design.md`

## Files

| File | Rows | Panel | What it is |
|---|---|---|---|
| `final_scores.csv` | 6 | a | E0 head-to-head: final hard-sequence log_gap per optimizer at each method's **default** budget |
| `ism_seed_distribution.csv` | 8 | a, f | ISM across 8 starts (5 random + 3 endogenous) |
| `gumbel_sweep_scores.csv` | 7 | a, f | 6-config Gumbel HP sweep + 1 STE regression control |
| `budget_scores.csv` | 13 | b | Matched-oracle-call ladder (ISM / SA / AdaLead × {2k, 8k, 20k, 60k}) |
| `budget_walltime.csv` | 13 | c | Same ladder with **time-to-best and run-total kept separate** |
| `ledidi_cross_target.csv` | 3 | e | Ledidi vs ISM across two targets and two objectives |
| `ledidi_loss_trajectory.csv` | 315 | e | Ledidi's per-iteration `input_loss` / `output_loss` / `total_loss` |
| `reproducibility_spread.csv` | 2 | f | FastSeqProp-STE re-run at identical config and seed |
| `combined_trajectories.csv` | 1233 | a | Tidy per-step trajectories for the 5 methods that log one |
| `final_sequences.fasta` | 6 | — | One 200 bp element per optimizer |

## Provenance of the rescued files

Five files were recovered from locations where they existed in exactly one copy. `agent_test/` has
**zero git-tracked files** and was already deleted once by commit `56e9e62`; `combined_trajectories.csv`
had a single copy anywhere on the filesystem.

| File | Recovered from |
|---|---|
| `budget_walltime.csv` | `agenticCRE-optimizer-deep-dive` → `outputs/budget_sweep/*/trajectory.csv` (10) + `agenticCRE-auto-design/auto_design/benchmark/seed42_mhb/*/trajectory.csv` (3 reused) |
| `gumbel_sweep_scores.csv` | `agenticCRE-optimizer-deep-dive` → `outputs/gumbel_sweep/*/trajectory.csv` |
| `ledidi_loss_trajectory.csv`, `ledidi_cross_target.csv` | `agenticCRE/agent_test/results/ledidi_*` (untracked) |
| `reproducibility_spread.csv` | `agenticCRE-optimizer-deep-dive` → `outputs/validate_fsp_ste/summary.json` |
| `combined_trajectories.csv` | `agenticCRE-mhb-optimizer-benchmark` → `outputs/combined_trajectories.csv` |

A raw backup of all upstream sources (8.6 MB, 125 files) is kept outside every worktree at
`github_repos/_rescued_si3_optimizer_data_2026-08-10/`.

**Validation:** all 13 `budget_walltime.csv` log_gap values and the STE regression control reproduce
the committed `budget_scores.csv` / `final_scores.csv` numbers **bit-exactly** (max abs diff 0.0).

## Caveats that must travel with these numbers

1. **Legacy scaffold.** All runs use chr4:29,480,218 + EBFP cargo. Absolute target activity is ~10×
   higher than the pIGLET14a / β-globin minP / mNeonGreen reporter used for wet-lab candidates.
   Rankings and ratios are scaffold-independent; **absolute T values are not** comparable to
   real-scaffold figures.
2. **`final_scores.csv` is not iso-compute.** Each method ran at its own default budget (ISM ~60k
   oracle calls, SA ~8k, AdaLead ~240). Use `budget_scores.csv` for any ranking claim.
3. **Score is best-over-trajectory, not the endpoint.** ISM's 0.9894 is **round 55** of 100, reached
   at 10,049 s — not the round-100 value (0.9891) and not the 18,273 s run total. `budget_walltime.csv`
   keeps `time_to_best_s` and `wall_total_s` in separate columns for exactly this reason;
   `harmonize.py` conflates them, so its (score, wall_s) pairs are different operating points.
4. **The ISM entry in `final_sequences.fasta` is the round-55 argmax sequence**, not the round-100
   endpoint. The two differ.
5. **`ism_seed_distribution.csv` used varied starts** — it characterises ISM's seed distribution, not
   a matched error bar for the other methods. Its `random_seed42` (1.174) is a *different* start
   sequence from the matched-benchmark seed42 (0.989); do not conflate them. All 8 runs have
   `converged=False` at round 100, so 1.06–1.18 is a lower bound.
6. **ISM's ladder rungs are 1,800 / 7,800 / 19,800**, not 2,000 / 8,000 / 20,000 — its budget
   quantises as `n_steps × 200 × 3`. "SA/AdaLead beat ISM at 20k" rests on a 1% budget mismatch.
7. **AdaLead's 60k excludes offspring**, so its true call count likely exceeds 60k and its top point
   is slightly flattered.
8. **n=1 seed** for every method except ISM.
9. **Aggregate log_gap only.** No per-cell-type profile exists for any non-ISM method, which
   `docs/lessons/objective-function-evaluation-protocol.md` declares mandatory.
10. **Gumbel's ceiling is grid-conditional.** 0.0976 is best-of-6; the sweep did not vary
    `entropy_weight`, hard-sampling, or very high learning rates. It does refute the
    "Gumbel was merely mis-tuned" hypothesis on that grid.
