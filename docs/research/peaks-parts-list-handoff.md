# Handoff — ISM warm-start sweep on parts-list peaks

*For: a fresh Claude Code session continuing the
`peaks-parts-list` branch.*
*Worktree:* `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-peaks-parts-list`

## What was done already

The forward-pass step is **complete**. We forward-passed the top-20
V3 motif-centered 200 bp peaks for **7 tissues** through both Zebrahub
and DanioCell Decima checkpoints. Read
`docs/research/peaks-parts-list-preliminary.md` for the headline
findings; the short version is:

- **Hemangioblasts** is the only tissue whose parts-list peaks score
  positive log-gap in both models (Zebrahub mean +0.16, DanioCell mean
  +0.62, max +2.15). Strongest candidate for ISM seeding.
- **Neural crest** and **hatching gland** sit near zero in both models —
  intermediate.
- **MHB**, **optic cup**, and **hindbrain** are very negative in DanioCell
  and only weakly negative in Zebrahub — probably not worth ISM.

What's left: **run ISM warm-starts** from the parts-list peaks vs
random/endogenous baselines, and ask whether the parts-list seeds reach
higher final log-gap or converge faster. Scripts
`04_submit_ism_sweep.sh` + `05_run_ism_one_seed.py` are written but **not
yet executed**.

## Goal for this session

Priority 1 — **Hemangioblasts ISM sweep on Zebrahub**, 13 conditions:
- 5 random seeds × 100 ISM rounds (arm A)
- 3 endogenous seeds × 100 rounds (arm B; gata2a, etv2, tal1
  upstream-200 bp)
- 5 parts-list peaks × 100 rounds (arm C)

This answers: *do parts-list peaks beat random / endogenous warm-starts
when the starting log-gap is already > 0?*

Priority 2 (stretch) — **Neural crest + hatching gland** on the same
arms; these are tissues where r=0 ≈ 0, the comparison is informative even
if all arms reach similar finals.

Priority 3 (stretch) — Repeat the hemangioblasts sweep on **DanioCell**
(set `DECIMA_CHECKPOINT_DIR` before launching).

Skip MHB / optic cup / hindbrain / epidermis unless the user asks — r=0
is too negative for the seed comparison to be informative.

## Environment

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-peaks-parts-list

# These are needed for any python invocation, including login-node helpers:
module load anaconda
module load data.science
conda activate gReLu
export LD_LIBRARY_PATH="$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}"   # R-libstdc++ shadow fix
export PYTHONPATH="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ISM-design-daniocell/src:${PYTHONPATH:-}"
# (PYTHONPATH carries V3 task-schema support — needed for DanioCell;
#  harmless for Zebrahub.)
```

The SLURM wrappers (`submit_validation.sh`, `04_submit_ism_sweep.sh`)
already set both inside the job, so this only matters for login-node
scripts (06, 08, 09, 10).

## Step-by-step

### Step 1 — Build the endogenous-seed FASTA for hemangioblasts

Required for arm B. Existing file lives in the seed-exploration sibling
worktree. The prep script lives there too:

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration
python _archive/scripts-2026-05/seed_exploration/01_prepare_endogenous_sequences.py \
    --celltype "hematopoietic system" \
    --timepoint "16hpf" \
    --top-n 3 \
    --output endogenous_sequences_hematopoietic_system.json
```

If that script auto-derives genes from DE analysis, double-check the
output JSON contains entries; if it falls back to hardcoded markers,
manually use `["gata2a", "etv2", "tal1"]` from the YAML config (see
`tissue_types.hemangioblasts.marker_genes`).

Then, copy or symlink that file into the peaks-parts-list worktree so
`05_run_ism_one_seed.py` finds it:

```bash
mkdir -p /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-peaks-parts-list/_archive/scripts-2026-05/seed_exploration
cp endogenous_sequences_hematopoietic_system.json \
   /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-peaks-parts-list/_archive/scripts-2026-05/seed_exploration/
```

`_load_endogenous_seeds()` in `05_run_ism_one_seed.py` looks for files
named `endogenous_sequences_{slug}.json` where `slug = celltype.replace(" ", "_")`,
so for Zebrahub `"hematopoietic system"` → `endogenous_sequences_hematopoietic_system.json`.

### Step 2 — Verify conditions

Before launching SLURM jobs, list the conditions to confirm 13 entries:

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-peaks-parts-list
python scripts/peaks_parts_list/05_run_ism_one_seed.py --tissue hemangioblasts --list
```

Expected:
- 5 random_* (arm A)
- 3 endogenous_* (arm B; named after the gene in your JSON)
- 5 parts_list_*  (arm C, top-5 from `decima_validation_zebrahub.csv`)

If arm B shows 0 conditions, Step 1 didn't write the JSON in the right
location.

### Step 3 — Launch the SLURM array

```bash
bash scripts/peaks_parts_list/04_submit_ism_sweep.sh hemangioblasts
```

The script self-submits as a SLURM array (`0..N-1`, one task per
condition). Each task takes ~5–8 minutes on H100/H200 (100 ISM rounds at
~3–5 s/round). 13 tasks × 6 min ≈ 80 min wallclock if SLURM gives all
GPUs at once; longer if the queue throttles.

The first call runs on the login node, computes the array size, and
re-submits itself with `sbatch --array=…`. The second invocation (per
GPU node) runs `05_run_ism_one_seed.py --tissue hemangioblasts
--condition-idx $SLURM_ARRAY_TASK_ID`.

Output csv per condition:
`results/peaks-parts-list/hemangioblasts/ism_sweep/{condition_name}/optimization.csv`
plus a sibling `condition_meta.json` with start/best score and
trajectory length.

SLURM logs:
`results/peaks-parts-list/hemangioblasts/ism_sweep/logs/ism_<JOBID>_<TASKID>.{out,err}`.

### Step 4 — Monitor

Use the `Monitor` tool with a polling loop, or `Bash run_in_background`:

```bash
ARRAY_JOB=<the parent job id sbatch printed>
while [ -n "$(squeue -j $ARRAY_JOB -h -o '%i' 2>/dev/null)" ]; do sleep 60; done
echo DONE
```

Spot-check progress for a single task:

```bash
tail -f results/peaks-parts-list/hemangioblasts/ism_sweep/logs/ism_${ARRAY_JOB}_0.out
```

Expected log lines: `Round X: ...` per round. Failures usually surface
within the first 30 s (model-load errors, missing seeds, schema
mismatches).

### Step 5 — Aggregate and plot

Once the array finishes:

```bash
python scripts/peaks_parts_list/06_analyze_sweep.py --tissue hemangioblasts
```

Produces:
- `results/peaks-parts-list/hemangioblasts/ism_sweep/aggregate.csv`
- `results/peaks-parts-list/hemangioblasts/ism_sweep/trajectories.png`
- `results/peaks-parts-list/hemangioblasts/ism_sweep/final_boxplot.png`
- `results/peaks-parts-list/hemangioblasts/ism_sweep/report.md`

Inspect `report.md` for arm-by-arm mean/std and the winner. Read
`final_boxplot.png` to see whether arm C's distribution sits above arms
A and B at round 100.

### Step 6 — Update the preliminary report

Append a §5 to `docs/research/peaks-parts-list-preliminary.md` (titled
something like "ISM warm-start sweep — hemangioblasts") summarising:
- Final log-gap per arm (mean / std / max)
- Convergence speed (rounds-to-reach-half-max)
- Whether arm C beats arms A and B (paired comparison)
- Pointer to `aggregate.csv` and the figures

If the result is convincing, also update `MEMORY.md` with a one-liner
under "AgenticCRE Memory" (e.g. *"Parts-list peaks beat random by X log-gap on
hemangioblasts when seeded into 100-round ISM"*).

## Optional — Repeat for neural crest, hatching gland

Same recipe; substitute `hemangioblasts` →
`{neural_crest, hatching_gland}` in steps 1–5. For the endogenous-seed
prep, use the corresponding Zebrahub celltype string and gene list
(see `configs/celltype_mapping_parts_list_to_decima.yaml`).

## Optional — Repeat hemangioblasts on DanioCell

Set the checkpoint env var **before** invoking the SLURM script, and
ensure the parts-list arm reads the DanioCell ranking:

```bash
export DECIMA_CHECKPOINT_DIR=/hpc/scratch/group.data.science/yang-joon.kim/daniodecima-daniocell/experiments/daniocell_experiments_20260406_114453/pretrained_decima-human_rep0_lr3e-05_seed42/version_0
# Note: 04_submit_ism_sweep.sh propagates the user environment to SLURM
# tasks via the standard SBATCH default; it does NOT --export an explicit
# subset. If your cluster strips env, edit submit_validation.sh / 04 to
# pass the var or set it inside the script before the python call.

# Also tell 05 to use the daniocell ranking:
# (currently 05's _load_parts_list_seeds() uses decima_validation.csv if
#  present, else V3 z-score. To force daniocell ranking, copy
#  decima_validation_daniocell.csv → decima_validation.csv inside the
#  hemangioblasts dir, OR add a small flag.)
```

This is fiddly enough that it's a stretch goal — Zebrahub run is the
priority because Zebrahub is what wet-lab construct testing is keyed to.

## Common gotchas

1. **Don't `pip install -e` a different worktree** without permission —
   that's a shared-env change. The PYTHONPATH override in the SLURM
   script is the safe alternative.
2. **Genomepy disk-cache races**: if multiple SLURM tasks fail
   simultaneously with `sqlite3.OperationalError: disk I/O error`,
   stagger the array (e.g. submit one job first to warm the cache, then
   the rest).
3. **`task_df` is None**: `decima_filter_tasks` lazy-loads it on first
   call. If you bypass via `get_tools_instance(insertion_site=...)`,
   call `tools._load_model()` explicitly before reading `tools.task_df`.
4. **fp_name vs cargo_seq**: do **not** pass `fp_name="EBFP"` to
   `decima_predict` / `decima_optimize` — `cargo_seq` defaults to
   EBFP_CARGO_SEQ already, and passing both raises
   `"Cannot specify both fp_name and cargo_seq"`. Pass only
   `insertion_site="pIGLET14a"`.
5. **DanioCell celltype strings differ from Zebrahub** — `"midbrain
   hindbrain boundary"` (space) vs `"midbrain-hindbrain boundary"`
   (hyphen); `"16hpf"` vs `"14-21"`. Check
   `configs/celltype_mapping_parts_list_to_decima.yaml` for the per-tissue
   strings — both are defined there.
6. **Pareto plot for hemangioblasts**: there are no Zebrahub or DanioCell
   ISM trajectories for this tissue yet. After Step 5, optionally extend
   `09_pareto_compare_models.py`'s `ZEBRAHUB_DIR_SLUG` /
   `DANIOCELL_DIR_SLUG` to point at the new sweep dir, so the
   2-panel Pareto includes the new ISM trajectories.

## Resources

- **Preliminary report (read first):**
  `docs/research/peaks-parts-list-preliminary.md`
- **Design doc:** `docs/design/peaks-parts-list.md`
- **CLAUDE.md** (parent repo): documents environment setup, SLURM
  routing, hook quirks.
- **MEMORY.md** entries for the `peaks-parts-list` work, the cross-locus
  finding, and the gReLu env gotchas.
- **Existing endogenous prep**:
  `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/_archive/scripts-2026-05/seed_exploration/01_prepare_endogenous_sequences.py`
- **Reference ISM sweep submitter** (template for `04`):
  `_archive/scripts-2026-05/peak_seeds/submit_ism_polishing.sh` in the same worktree.
