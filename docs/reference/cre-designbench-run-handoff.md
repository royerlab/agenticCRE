# CRE-DesignBench run: handoff brief

**For**: the session that launches the ~30-task CRE-DesignBench array.
**Written**: 2026-08-31.
**Status of this doc**: preflight checklist, not a runbook. It records the traps that
have actually fired in this repo, with the evidence. Read section 1 before you submit
anything.

---

## 1. The four things that silently invalidate a whole array

Each of these has happened here. All four produce runs that exit 0 and look healthy.

### 1.1 Wrong tree — the highest-severity failure

A wrong `PYTHONPATH` does not raise. It looks like a suite with failures in it, or like
results that are merely surprising. On 2026-08-31 about **450 failures were reported as
real regressions across six branches, twice each with identical counts**, and every one
was an artifact; the true numbers were 0-3. It entered through instructions given to 37
agents at once — the same shape as a 30-task array.

Required, as **three separate commands**:

```bash
cd <the worktree you intend to test>
source ./scripts/activate_grelu.sh        # RELATIVE path. No pipe. No redirect.
./scripts/assert_agenticcre_tree.sh       # exits 1 if the tree is wrong
```

Three ways to get it wrong: sourcing another worktree's script by absolute path (the
shadow defaults to the worktree *containing the script*); wrapping the source in a pipe
or `$( )`, which makes it a subshell so every export dies while the success banner still
prints; and measuring against a stale base ref.

Put the assertion **inside the sbatch script**, not just in the submitting shell. Each
array task is a fresh process.

If `assert_agenticcre_tree.sh` is absent on your branch point, assert inline:

```bash
python -c "import agenticcre,sys; p=agenticcre.__file__; \
  sys.exit(0 if '<expected-worktree>' in p else 1)" || { echo "WRONG TREE"; exit 1; }
```

Full write-up: `docs/reference/trusting-test-results.md`.

### 1.2 Unpinned code under a moving branch

As of 2026-08-31 there were **23 open PRs stacked on `cre-designbench`**. An array
launched against a branch with an active stack cannot be attributed afterwards: you will
not know which code produced which result.

Before launching, pin and record:

```bash
git rev-parse HEAD                       # write this into every run's manifest
git status --porcelain                   # must be empty, or record the diff
git rev-list --count HEAD..origin/main   # how far behind main
```

Write the SHA into each task's output directory. A result you cannot attribute to a
commit is not a result.

### 1.3 Shared-filesystem races

`~/.cache` is symlinked to lustre scratch, and **lustre has no POSIX file locking**.
Concurrent array cells corrupt a shared cache. Set a per-task cache on node scratch:

```bash
export XDG_CACHE_HOME="${TMPDIR:-/tmp}/xdg_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
```

`AGENTICCRE_SLURM_OUTPUT_DIR` must be a **shared NFS path**: the login node polls it
while GPU nodes write to it. It defaults to `.` and fails silently if unset.

### 1.4 Checks that cannot fail

Recorded failures of this exact shape in this repo: a missing data config returning
`ok: True`; an ISM cap (`AGENTICCRE_MAX_OPT_INITS`) that was inert; wait loops that never
waited; a verify gate defaulting to `refuted=true` that dropped **20 of 24 real defects
unanimously**; a test asserting a prose token that kept passing after the claim it
protected was retracted.

Before reading any measurement, ask: **what would this look like if everything were
fine?** If that matches what you are looking at, the measurement is telling you nothing.

For a 30-task array, the concrete version is: know in advance what a *failed* task looks
like in your output tree, and make sure it does not look like a successful one.

---

## 2. SLURM settings, measured

From a 33-arm ISM array run 2026-08-27 to 08-31 (40 rounds, 24,001 oracle calls each).

| Setting | Use | Why |
|---|---|---|
| `--mem` | **6G** | peak host RAM 3.03 GB over 33 tasks; 16G was 5.7-19% utilised |
| `--time` | **3h** for a 40-round arm | slowest observed 02:18 |
| `--cpus-per-task` | **2** | ~51% of 2 cores; 1 would serialise host work against the GPU |
| `--gres` | `gpu:1` | peak GPU 24.31 GB; needs a ≥32 GB card |
| exclude | `--exclude=gpu-i-1` | pro6000 (sm_120) breaks the gReLu torch build |
| concurrency | `%10`-`%12` | the cluster was fully allocated at submission; expect hours of queueing |

**Wall clock varied 2.85× across seven GPU models on identical work** — H200 70.8 s/round
against A40 201.6 s/round. Budget from the slowest, not the mean, or tasks die on the
time limit non-deterministically. And never read wall clock as a property of an arm.

Detail: `analysis/multitarget-beta-sweep/README.md` §7.

---

## 3. Objective-layer state the bench depends on

Seven defects in the zebrafish Decima objective path were fixed in PR #282 (merged
2026-08-28). If any bench task was run before that date, do not compare it to a new run.
The ones that changed reported numbers:

- an unrecognised `objective_mode` used to run `simple` silently while being labelled the
  requested objective (`hybrid_ratio` was such a name);
- `best_score` / `best_sequence` used to be the **final** round, not the trajectory peak;
- `best_seed` was keyed on a field `decima_optimize` never returns, so it always returned
  the **first** arm;
- `improvement` mixed a log ratio with a raw difference.

Audit signatures for older runs are in `docs/reference/objective-harness.md` §6.

**`decima_optimize` still has no RNG seed.** `generate_random_sequence` is pinned at 42,
so every random-start arm in a grid is the *same molecule*. If a bench task has "N random
seeds" arms, they are one molecule N times and will look like perfect reproducibility. Do
not report seed-variance from them. Documented at `objective-harness.md` §5 item 5;
deliberately not fixed, because changing it breaks comparability with existing runs.

**Multi-target designs** (a list in `target_celltype`) are new. Soft-min `β` default is
**4.0** as of the sweep in PR #313. `β` is inert for K=1, so single-target bench tasks are
unaffected. If the bench has multi-cell-type prompts, read `objective-harness.md` §3 first
— particularly that the activity gate is on the **aggregate** target mean, so check
`dark_targets` before claiming a design is active in all its targets.

**Cell-type names must match the checkpoint vocabulary exactly.** Only **25 of 154 labels
exist at 16hpf**, and **80 of 154 labels exist at exactly one timepoint**. Unresolved names
are reported in `targets_dropped` / `needs_biological_judgement`, never scored as zero.
Near-miss suggestions are string similarity and **do not track biology**: `cardiomyocyte`
ranks highest against `myotome` — heart against skeletal muscle. Auto-substitution is
restricted to orthographic matches (≥0.85).

---

## 4. Do not

- **Do not rebase, or switch a worktree's branch, while jobs are queued or running.**
  Rebasing destroys gitignored `results/` and can kill running jobs. Switching a branch
  under a working agent broke a verify run on 2026-08-31. Check `squeue` first.
- **Do not give two concurrent agents the same worktree.** One worktree per agent.
- **Do not delete worktrees or branches.** They hold gitignored CSVs and logs.
- **Do not pipe `git status` under a hard timeout.** `git status` takes `.git/index.lock`;
  a `SIGKILL` mid-refresh leaves a zero-byte lock that blocks every later commit until
  someone removes it by hand. Two occurred in `agenticCRE` in a week. Use
  `git --no-optional-locks status` in any probe or monitor.

---

## 5. Preflight checklist

```
[ ] worktree is the one you intend, asserted by a separate command, inside the sbatch script
[ ] HEAD SHA pinned and written into every task's output dir
[ ] working tree clean, or the diff recorded
[ ] the 23-PR cre-designbench stack: frozen, merged, or explicitly accepted as a moving base
[ ] AGENTICCRE_SLURM_OUTPUT_DIR on shared NFS
[ ] XDG_CACHE_HOME per task, on node scratch
[ ] --exclude=gpu-i-1
[ ] --time budgeted from the SLOWEST GPU, not the mean
[ ] you can state what a failed task looks like, and it differs from a successful one
[ ] no rebase / branch switch scheduled while the array is live
[ ] a small pilot (2-3 tasks) has completed and been inspected before the full array
```

Run the pilot. Three tasks that complete and are read is worth more than thirty that queue
overnight against a bad assumption.

---

## 6. After the run

Per the workspace convention, run `seff <jobid>` on completed jobs and record
CPU/memory/time efficiency against what you requested, in `slurm-resources.md`. The
numbers in section 2 came from doing exactly that and are worth keeping current.

For artifacts: committed `analysis/<theme>/` content is summaries only — HTML, `.md`,
curated figures, `final_sequences.fasta`, small ranked CSVs. Raw logs, trajectories and
`*.jsonl` stay gitignored on HPC. Add a row to `docs/artifact-index.md` mapping the effort
to both its committed artifacts and its gitignored HPC path, so the run is findable later
by someone who does not know the worktree exists.
