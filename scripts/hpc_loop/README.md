# Self-driving HPC test loop

One round installs AgenticCRE into a fresh environment from a named commit, gates the install,
runs one design task under the resource sampler, and writes everything a reader needs into two
files. Issue #856.

A round never deletes anything. `round.sbatch` refuses to start if its round directory already
exists.

## Run one round

```bash
export AGENTICCRE_LOOP_REPO=/path/to/agenticCRE
export DECIMA_CHECKPOINT_DIR=/path/to/.../version_0
export ANTHROPIC_API_KEY=...        # already set in most shells here

sbatch scripts/hpc_loop/round.sbatch \
    /path/to/runs/round-01 \
    "$(git -C "$AGENTICCRE_LOOP_REPO" rev-parse origin/main)" \
    scripts/hpc_loop/goal_notochord_24hpf.txt
```

Optional: `AGENTICCRE_LOOP_MODEL` (default `claude-opus-4-7`), `AGENTICCRE_LOOP_MAX_TURNS`
(default 60), `AGENTICCRE_LOOP_PYTHON` (default 3.11.3).

## What a round writes

| path | holds |
|---|---|
| `round.json` | the whole round: stage return codes, cost, per-role tool counts, the slowest ten steps, every failure, resource figures with their source (the wrapper's summary or derived from samples), and the caveats |
| `steps.csv` | one row per finished tool call, joined to the resource samples taken during it |
| `run/session_*/` | the agent's own session directory |
| `resource/` | `resource_samples.jsonl`; the wrapper writes `resource_summary.json` only when the run ends, and a killed round's figures are derived from the samples |
| `logs/` | build, install, pip freeze, pip check, the install gate, the design run, `seff`, `sacct` |
| `src/` | the checkout the wheel was built from |
| `env/` | the build, run and gate environments |

Read `samples_in_window` in `steps.csv` before reading a peak. A step shorter than the two-second
sampling interval contains no sample, so an empty peak means not measured, not zero.

## Conditions that would make a round lie

Each of these produces a run that looks fine and is not. The script fails on the first four and
labels the fifth.

1. **A Claude CLI below 2.1.335** exits 0 reporting $0.00 after about 13 seconds. The round
   refuses to start without a CLI at or above that floor; `check_cli_floor.py` holds the test.
2. **The system `python3` here is 3.6.8** and the package needs 3.10 or newer, so `python3 -m venv`
   would build an environment the wheel cannot install into. The round uses `uv` with an explicit
   interpreter, as the 2026-12-02 receipt did.
3. **`torch` has no upper pin.** The install names `torch==2.6.0`, `grelu==1.1.0` and
   `ledidi==2.2.0` explicitly, so the resolver cannot take torch 2.15.0 and leave the round
   testing something nobody runs.
4. **`nvidia-smi` exits 0 on a node with no device**, printing its complaint on stdout. The round
   requires a parsed row rather than a return code.
5. **`check_clean_install.py` pins the per-server tool counts as a literal**, which is right: a
   count read from the code under test could never fail. A merge that adds an MCP tool therefore
   fails the next round's gate. `collect.py` reports that as `tool_count_drift` rather than a
   defect, and says what to do about it.

## What a clean room here is, and is not

The Decima checkpoint is bound in read-only, because the manifest's `legacy_default` path does not
exist and nothing can fetch the weights. A round is clean of installed **software**. It is not
clean of **data**. `round.json` repeats this in its `caveats` field so a reader cannot miss it.

Two further limits recorded there: the per-role cost split is an estimate, not billing data, and
GPU figures are whole-device, so another job on the same GPU raises them.

## Two loops, one main

A second loop runs the same task on a macOS laptop. The two find different defects because they
exercise different optimizers — Ledidi on the laptop, ISM here — and they must land their fixes on
one `main` without colliding.

**One base.** Both loops branch from `origin/main` and nothing else. Neither branches from the
other's work, and neither merges the other's branch into its own. A fix that needs the other
loop's fix waits for it to land and then rebases.

**One merger.** The laptop loop opens pull requests; this side merges them. Two mergers racing on
one `main` is how a stack of pull requests eats itself.

**The issue is the shared register.** Neither loop can see the other's working tree, so issues are
the only place they meet. File the issue before the branch and put its number in the branch name
as `<type>/<slug>-<issue>`. That number is the only join key between `gh issue list` and
`git branch -a`.

**Search by symptom before fixing.** Identifiers find code; prose finds issues. Run
`gh issue list --state all --search "<the symptom in plain words>"` before writing anything, and
again right before starting. A defect the other loop already filed takes new evidence on the
existing issue, not a second issue — two issues for one defect become two branches and a conflict.

**Record the commit each round ran.** `round.json` carries `sha`. When the two loops' results are
compared later, the first question is which fixes each round carried.

**Rebase and re-run before opening the pull request, not after.** A suite is evidence only for the
tree as it stood when the run started.
