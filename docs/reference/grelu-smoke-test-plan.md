# gReLU Smoke Test Plan

Goal: validate the gReLU integration end-to-end on real models before running the agent.

Scope: **Borzoi human + mouse only**. ATAC-CATlas is a nice-to-have follow-on; MPRA-Gosai is architecturally the same Malinois model CODA already wraps, so it's not a meaningful "does gReLU work" signal.

**Status when this plan was written**: all code merged in the `support-mammalian` worktree; 32/32 unit tests pass against mocked gReLU APIs; no real model has been loaded yet.

---

## What we're validating

1. `grelu.resources.load_model(repo_id="Genentech/borzoi-model", filename=..., device=0)` actually returns a functional model on our H100/H200 hardware.
2. `model.data_params["tasks"]` produces the expected Borzoi tasks DataFrame (~7,611 human or ~2,608 mouse tracks) with discoverable `sample` / `assay` columns.
3. `model.predict_on_seqs([seq], device=0)` accepts a **524,288-bp** string and returns a `(1, N_tasks, length)` array.
4. `grelu.design.evolve(...)` with a `Specificity` prediction transform runs ISM on a restricted `positions` window and returns a DataFrame whose columns actually match what our post-processing expects (`iter`, `seq`, `prediction_score`, `position`, `allele`).
5. The trajectory CSV our code writes is openable in `agenticcre seeds-demo` and renders correctly.

---

## Infrastructure gap we need to close first

For Borzoi, the tool layer currently requires a pre-constructed 524 kb input (it rejects anything shorter). We have the AAVS1 / Rosa26 **coordinates** in the construct registry, but we do **not** have code that fetches flanking genomic sequence from hg38 / mm10 and returns a ready-to-use 524 kb string.

Two options for closing this:

### Option A (recommended): one-off smoke-test script

Write `scripts/smoke_grelu_borzoi.py` that:

1. Calls `genomepy.install_genome("hg38", "UCSC")` or `install_genome("mm10", "UCSC")` once per organism (cached to `$TMPDIR/genomepy_${SLURM_JOB_ID}`).
2. Fetches a 524 kb window centred on AAVS1 (chr19:55,627,143) or Rosa26 (chr6:113,076,028).
3. Passes the sequence to `grelu_predict(...)` and `grelu_optimize(...)` directly — **no agent in the loop**.
4. Writes results to `results/grelu_smoke/{organism}/...`.

This keeps the first GPU test focused on the gReLU side and avoids pulling in the agent loop, Claude API, or SLURM dispatch.

### Option B: proper `build_borzoi_input()` helper + unit tests

Add `agenticcre.construct.build_borzoi_input(element_seq, insertion_site_name, assembly)` that returns a 524 kb string. Unit-tested with a mock genome. Wire into `grelu_predict` / `grelu_optimize` as the `start_sequence` builder when `organism ∈ {human, mouse}` and `model == "borzoi"` and the user passes only a 200 bp element.

This is the right long-term path. It's ~80 LoC + tests + genomepy fixture. **Defer to the post-smoke-test PR** — we want to confirm Borzoi itself works before building scaffolding around it.

---

## Test matrix

| # | Name | Organism | Model | Kind | Expected GPU time |
|---|------|----------|-------|------|-------------------|
| T1 | Borzoi-human predict | human | borzoi | `predict_on_seqs` on 1× 524 kb AAVS1 window | ~2 min |
| T2 | Borzoi-human optimize | human | borzoi | 10 ISM rounds, `element_window=[262044, 262244]`, target="hepatocyte", off="all" | ~20 min |
| T3 | Borzoi-mouse predict | mouse | borzoi | same as T1 but Rosa26 + mm10 | ~2 min |
| T4 | ISM viewer replay | — | — | `agenticcre seeds-demo <T2_csv>` — UI-only, no GPU | ~30 s (login node) |

---

## SLURM parameters (per job)

From `SLURM_TOOL_CONFIGS["grelu_optimize"]`:

```
partition: gpu
gpus: 1            # H100 or H200 required — Borzoi at 524 kb needs ~40 GB VRAM
memory: 80G
time: 6:00:00      # generous; T1/T3 finish in minutes, T2 in < 30 min
cpus_per_task: 8
```

For T1 / T3 the 6h wall time is overkill — can safely be reduced to `1:00:00` when we submit.

---

## Environment setup (inside each SLURM script)

```bash
source /etc/profile.d/modules.sh
module load anaconda
conda activate gReLu

# R libs in LD_LIBRARY_PATH mask conda's libstdc++ on RHEL8 — required fix:
export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib:/usr/lib/jvm/jre/lib/amd64/server:/usr/lib/jvm/jre/amd64"

# Per-run genomepy cache to avoid races
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_${SLURM_JOB_ID:-$$}"
mkdir -p "$GENOMEPY_CACHE_DIR"

# Ensure editable install is this worktree (not a sibling)
export PYTHONPATH="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-support-mammalian/src:$PYTHONPATH"
```

---

## Success criteria

**T1 / T3 (predict)**
- No OOM, no shape mismatch, no library errors.
- Returned dict has `summary.mean`, `summary.max`, `summary.min`, `summary.std` as finite floats.
- `total_tracks == 7611` (human) or `2608` (mouse).
- At least one hepatocyte / cardiomyocyte-matching track discoverable via `grelu_list_celltypes(contains="...")`.

**T2 (optimize)**
- Run completes in wall time; trajectory CSV has 11 rows (iter 0 + 10 mutations).
- CSV columns = `round,position,base,specificity,target_mean,background_mean,sequence,time_elapsed,converged` (exact, lowercase).
- `specificity` strictly non-decreasing across rounds (ISM is greedy; no regressions allowed).
- `best_score` in returned dict ≥ `specificity` at iter 0 (optimization actually improved the sequence).
- `len(best_sequence) == 524288`.

**T4 (ISM viewer)**
- `agenticcre seeds-demo <csv>` renders without exception, shows the 200 bp mutable window with mutation highlights, specificity bars, and sparkline.

---

## Risks and mitigations

| Risk | Likelihood | Mitigation |
|------|-----------|------------|
| Borzoi download times out or hits HF rate limit | low | `HF_HOME` is per-user; first run retries are cheap |
| `model.data_params["tasks"]` shape isn't a records-list (it's a dict) | medium | code already does `pd.DataFrame(...)` which handles both; test will surface it |
| `evolve`'s output columns differ from assumed (`iter/seq/prediction_score/position/allele`) | medium | the `_write_trajectory_csv` code falls back gracefully if `iter`/`position`/`allele` are missing — worst case CSV has blanks, viewer still works |
| `predict_on_seqs` wants a DataFrame not a list | low | dry-run tested signature in Step 0; accepts both |
| genomepy fails to fetch hg38/mm10 on first run | medium | retry with `--force-install`; worst case use a local FASTA |
| Specificity scores are nonsensical due to wrong task indexing | medium | verify by hand that `target_indices` and `off_target_indices` correspond to sensible celltype names before trusting T2 |
| OOM at batch_size=64 on 524 kb | medium | start with `batch_size=8` and scale up if fast |

---

## How to run (once the plan is approved)

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-support-mammalian

# T1 (human predict)
sbatch scripts/smoke_grelu_borzoi.sh human predict

# T2 (human optimize, 10 rounds) — submit AFTER T1 succeeds
sbatch scripts/smoke_grelu_borzoi.sh human optimize

# T3 (mouse predict)
sbatch scripts/smoke_grelu_borzoi.sh mouse predict

# T4 (viewer, login node)
agenticcre seeds-demo results/grelu_smoke/human/optimize_traj.csv --metric log_gap
```

The `scripts/smoke_grelu_borzoi.{py,sh}` pair doesn't exist yet — it's the deliverable for the next session if you approve this plan.

---

## After the smoke test

Once T1–T4 pass:

1. Implement `agenticcre.construct.build_borzoi_input()` properly (Option B above) — promotes the one-off smoke-test fetch into a reusable helper with unit tests.
2. Wire `insertion_site=` kwarg through `grelu_optimize` so the agent can invoke Borzoi without manually building a 524 kb sequence.
3. Run the **full agent validation** (originally Step 9 of the approved plan): `AgenticCREAgent.run("Design a hepatocyte-specific enhancer for human, 200bp")` end-to-end, verify reasoning trace shows `grelu_list_celltypes` → `grelu_optimize`.
4. Repeat for mouse cardiomyocyte.
