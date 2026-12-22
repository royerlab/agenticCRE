#!/bin/bash
# One round of the self-driving HPC test loop (issue #856).
#
#   sbatch scripts/hpc_loop/round.sbatch <round_dir> <git_sha> <goal_file>
#
# Installs agenticCRE into a fresh venv from the named SHA, gates the install,
# runs one design task under the resource sampler, and collects everything.
# It never deletes anything: <round_dir> must not already exist.
#
# Required in the environment: AGENTICCRE_LOOP_REPO, ANTHROPIC_API_KEY.
# Optional: DECIMA_CHECKPOINT_DIR, AGENTICCRE_LOOP_MODEL, AGENTICCRE_LOOP_MAX_TURNS.
#SBATCH --job-name=hpcloop
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
# 3 h was not enough: rounds 6 and 7 both reached the wall mid-design. The
# agent picks its own iteration budget and cannot see the wall clock (#862),
# so the round must be long enough for a budget it may choose badly.
#SBATCH --time=06:00:00
#SBATCH --exclude=gpu-i-1
#SBATCH --output=%x_%j.out
# Warn the BATCH shell (B:) 300 s before the wall limit, so stage 5 can run.
# Rounds 6 and 7 were killed mid-design and wrote no round.json at all: the
# collect stage never ran, so two rounds of real work produced no report.
#SBATCH --signal=B:USR1@300

set -uo pipefail

ROUND_DIR=${1:?usage: round.sbatch <round_dir> <git_sha> <goal_file>}
SHA=${2:?usage: round.sbatch <round_dir> <git_sha> <goal_file>}
GOAL_FILE=${3:?usage: round.sbatch <round_dir> <git_sha> <goal_file>}
# Defaulted rather than required: round 5 died at line 26 because the
# submitting shell had not exported it. Use launch.sh, which pins it.
REPO=${AGENTICCRE_LOOP_REPO:-/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE}
if [ ! -d "$REPO/.git" ]; then
    echo "FATAL: not a git checkout: $REPO" >&2
    exit 2
fi

# The Zebrahub Decima checkpoint, V2 task schema, 304 heads. Named here so
# the loop does not depend on the submitting shell. This is NOT the DanioCell
# checkpoint; the two are not interchangeable and their numbers do not
# transfer.
LOOP_DEFAULT_CHECKPOINT="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

# --- trap 6 -----------------------------------------------------------------
# Stage 1 does `cd "$SRC"`, into an export of the commit under test. The goal
# file lives in THIS loop's checkout, which that export does not contain, so a
# relative path read after the cd returns nothing. The script does not run
# under `set -e`, so `agenticcre design ""` was reached and refused in 2.7 s
# with a blank-goal error that reads like a CLI defect. Resolve the path now,
# read the text now, and refuse to start without it.
GOAL_FILE=$(cd "$(dirname "$GOAL_FILE")" && pwd)/$(basename "$GOAL_FILE")
if [ ! -s "$GOAL_FILE" ]; then
    echo "FATAL: goal file is missing or empty: $GOAL_FILE" >&2
    exit 2
fi
GOAL_TEXT=$(cat "$GOAL_FILE")
if [ -z "$GOAL_TEXT" ]; then
    echo "FATAL: goal file read as empty: $GOAL_FILE" >&2
    exit 2
fi

if [ -e "$ROUND_DIR" ]; then
    echo "FATAL: $ROUND_DIR exists. This loop never overwrites a round." >&2
    exit 2
fi
mkdir -p "$ROUND_DIR/env" "$ROUND_DIR/wheel" "$ROUND_DIR/run"
mkdir -p "$ROUND_DIR/resource" "$ROUND_DIR/logs"
LOG="$ROUND_DIR/logs/round.log"

echo "=== round starting" | tee -a "$LOG"
date -Is | tee -a "$LOG"
echo "sha       $SHA" | tee -a "$LOG"
echo "node      $(hostname)" | tee -a "$LOG"
echo "round_dir $ROUND_DIR" | tee -a "$LOG"
echo "goal_file $GOAL_FILE (${#GOAL_TEXT} chars)" | tee -a "$LOG"

# --- trap 2 -----------------------------------------------------------------
# A bundled Claude CLI below 2.1.335 exits 0 reporting $0.00 after about
# 13 seconds. The round would record a clean, cheap, empty run.
CLAUDE_BIN=$(command -v claude || true)
if [ -z "$CLAUDE_BIN" ]; then
    echo "FATAL: no claude on PATH; the SDK-bundled CLI fakes a clean exit" | tee -a "$LOG" >&2
    exit 3
fi
CLAUDE_VER=$("$CLAUDE_BIN" --version 2>/dev/null | cut -d' ' -f1)
echo "claude    $CLAUDE_VER at $CLAUDE_BIN" | tee -a "$LOG"
# SLURM copies this script to /var/spool, so BASH_SOURCE is wrong here. The
# floor check lives beside this file in the directory the job was submitted
# from, which may be a branch that main does not carry yet.
HERE=${SLURM_SUBMIT_DIR:-$PWD}
# SLURM_SUBMIT_DIR is where sbatch was INVOKED, not what --chdir names. A
# round submitted from another directory resolved $HERE to a tree without
# these files, python3 could not open the check, and the next line reported
# that as "the CLI is below the floor" -- a false statement about the CLI,
# from a check that never ran. Separate the two before reading either.
for f in check_cli_floor.py collect.py; do
    if [ ! -f "$HERE/scripts/hpc_loop/$f" ]; then
        echo "FATAL: the loop's own $f is not under $HERE" | tee -a "$LOG" >&2
        echo "       run sbatch FROM the loop checkout; --chdir does not" \
             "set SLURM_SUBMIT_DIR" | tee -a "$LOG" >&2
        exit 3
    fi
done
if [ ! -f "$HERE/scripts/run_with_resource_log.py" ]; then
    echo "FATAL: run_with_resource_log.py is not under $HERE" | tee -a "$LOG" >&2
    exit 3
fi
if ! python3 "$HERE/scripts/hpc_loop/check_cli_floor.py" "$CLAUDE_VER"; then
    echo "FATAL: claude $CLAUDE_VER is below the 2.1.335 floor" | tee -a "$LOG" >&2
    exit 3
fi
export AGENTICCRE_CLAUDE_BIN="$CLAUDE_BIN"

# --- credentials pass by NAME, never echoed, never written into the round ---
if [ -z "${ANTHROPIC_API_KEY:-}" ]; then
    echo "FATAL: ANTHROPIC_API_KEY is not set in the job environment" | tee -a "$LOG" >&2
    exit 4
fi
echo "ANTHROPIC_API_KEY present (${#ANTHROPIC_API_KEY} chars, value not logged)" | tee -a "$LOG"

# --- trap 6 -----------------------------------------------------------------
# The manifest's legacy_default path does not exist, so a genuinely fresh
# install cannot resolve the weights. They are bound in: the room is clean of
# software, not of data. Every report must say so.
# The loop runs unattended, so it carries its own default rather than
# depending on whichever shell submitted it. Round 2 died in 3 s because the
# submitting shell had lost the variable between calls. An explicit
# DECIMA_CHECKPOINT_DIR in the environment still wins.
DECIMA_CHECKPOINT_DIR=${DECIMA_CHECKPOINT_DIR:-$LOOP_DEFAULT_CHECKPOINT}
export DECIMA_CHECKPOINT_DIR
if [ -z "${DECIMA_CHECKPOINT_DIR:-}" ]; then
    echo "FATAL: DECIMA_CHECKPOINT_DIR is not set" | tee -a "$LOG" >&2
    exit 5
fi
if [ ! -d "$DECIMA_CHECKPOINT_DIR" ]; then
    echo "FATAL: checkpoint dir missing: $DECIMA_CHECKPOINT_DIR" | tee -a "$LOG" >&2
    exit 5
fi
# Round 3 ran 11 minutes against a directory that existed, held the h5ad and
# the attribution files, and had an EMPTY checkpoints/ subdirectory. Every
# model call failed with "No epoch checkpoint files found" and the agent
# carried on scoring nothing. A directory test is not a weights test.
if ! ls "$DECIMA_CHECKPOINT_DIR"/checkpoints/*.ckpt >/dev/null 2>&1; then
    echo "FATAL: no .ckpt under $DECIMA_CHECKPOINT_DIR/checkpoints" | tee -a "$LOG" >&2
    echo "       the directory exists but carries no weights" | tee -a "$LOG" >&2
    exit 5
fi
echo "weights   $(ls "$DECIMA_CHECKPOINT_DIR"/checkpoints/*.ckpt | wc -l) ckpt file(s)" | tee -a "$LOG"
echo "checkpoint $DECIMA_CHECKPOINT_DIR (bound read-only; data is not fresh)" | tee -a "$LOG"

# --- Lustre has no POSIX locking. Every cache stays node-local and per job. --
export XDG_CACHE_HOME="/tmp/hpcloop-$USER-$SLURM_JOB_ID"
export HF_HOME="$XDG_CACHE_HOME/hf"
mkdir -p "$HF_HOME"

module load anaconda 2>/dev/null || true

# The system python3 on this cluster is 3.6.8 and agenticcre needs >=3.10, so
# `python3 -m venv` would build an environment the package cannot install into.
# Use uv with an explicit interpreter, as the 2026-12-02 receipt did.
if ! command -v uv > /dev/null; then
    echo "FATAL: uv is not on PATH" | tee -a "$LOG" >&2
    exit 8
fi
PYVER=${AGENTICCRE_LOOP_PYTHON:-3.11.3}
echo "uv        $(uv --version)  python $PYVER" | tee -a "$LOG"

# --- stage 1: build a wheel from the SHA under test -------------------------
echo "=== stage 1 build" | tee -a "$LOG"
date -Is | tee -a "$LOG"
SRC="$ROUND_DIR/src"
git clone -q --no-checkout --shared "$REPO" "$SRC"
git -C "$SRC" checkout -q "$SHA"
echo "source at $(git -C "$SRC" rev-parse HEAD)" | tee -a "$LOG"

cd "$SRC"
umask 0022   # the receipt's condition for byte-identical wheels
uv build --wheel --out-dir "$ROUND_DIR/wheel" \
    > "$ROUND_DIR/logs/build.log" 2>&1
WHEEL=$(ls "$ROUND_DIR"/wheel/*.whl 2>/dev/null | head -1)
if [ -z "$WHEEL" ]; then
    echo "FATAL: no wheel built; see logs/build.log" | tee -a "$LOG" >&2
    tail -25 "$ROUND_DIR/logs/build.log" | tee -a "$LOG"
    exit 7
fi
echo "wheel     $(basename "$WHEEL")" | tee -a "$LOG"
sha256sum "$WHEEL" > "$ROUND_DIR/logs/wheel-sha256.txt"

# --- stage 2: fresh install -------------------------------------------------
# trap 7: torch has no upper pin. The 2026-12-02 receipt's command names
# torch 2.6.0 and the two runtimes explicitly, so the resolver cannot take
# torch 2.15.0 and leave the round testing something nobody runs.
echo "=== stage 2 install" | tee -a "$LOG"
date -Is | tee -a "$LOG"
VENV="$ROUND_DIR/env/run"
INSTALL_RC=0
uv venv --python "$PYVER" "$VENV" >> "$ROUND_DIR/logs/install.log" 2>&1 || INSTALL_RC=$?
if [ "$INSTALL_RC" -eq 0 ]; then
    uv pip install --python "$VENV/bin/python" --torch-backend=cu124 \
        'torch==2.6.0' "$WHEEL" 'grelu==1.1.0' 'ledidi==2.2.0' \
        >> "$ROUND_DIR/logs/install.log" 2>&1 || INSTALL_RC=$?
fi
echo "install rc $INSTALL_RC" | tee -a "$LOG"
uv pip freeze --python "$VENV/bin/python" > "$ROUND_DIR/logs/pip-freeze.txt" 2>&1 || true
uv pip check --python "$VENV/bin/python" > "$ROUND_DIR/logs/pip-check.txt" 2>&1 || true

# --- stage 3: install gate --------------------------------------------------
# trap 1: check_clean_install.py asserts per-server tool counts as a literal,
# which is correct. A merge that adds a tool makes it fail; collect.py labels
# that as drift so triage can tell it from a defect.
# The wheel is a POSITIONAL argument here, not --wheel.
echo "=== stage 3 install gate" | tee -a "$LOG"
date -Is | tee -a "$LOG"
GATE_RC=0
# The gate requires --work-dir to exist already; it does not create it.
mkdir -p "$ROUND_DIR/env/gate" "$ROUND_DIR/logs/gate-artifacts"
"$VENV/bin/python" "$SRC/scripts/check_clean_install.py" "$WHEEL" \
    --work-dir "$ROUND_DIR/env/gate" \
    --artifact-dir "$ROUND_DIR/logs/gate-artifacts" \
    --torch-source pytorch-cpu \
    > "$ROUND_DIR/logs/clean-install.log" 2>&1 || GATE_RC=$?
echo "gate rc   $GATE_RC" | tee -a "$LOG"

# --- stage 5, defined before stage 4 so a kill can still reach it ------------
# Rounds 6 and 7 each ran a real design for three hours and wrote no
# round.json, because collect lived after the design call and the wall limit
# killed the job before it. A report that only exists when the run finishes
# cleanly is missing exactly when it is most needed.
COLLECTING=0
collect_round() {
    local rc=$1 why=$2
    # Re-entrant, not idempotent. The warning path writes a PARTIAL report so a
    # killed round still has one; the normal path then overwrites it with the
    # final one. Making this idempotent would keep the partial report for a run
    # that finished inside the last 300 s, which is the wrong way round. The
    # flag only stops the trap from running collect on top of itself.
    if [ "$COLLECTING" -eq 1 ]; then return 0; fi
    COLLECTING=1
    echo "=== stage 5 collect ($why)" | tee -a "$LOG"
    date -Is | tee -a "$LOG"
    # sacct and seff cannot report figures while the job is still running,
    # as it is for every collect inside the job; sstat on the batch step can.
    sacct -j "$SLURM_JOB_ID" --format=JobID,State,Elapsed,MaxRSS,MaxVMSize,TotalCPU \
        > "$ROUND_DIR/logs/sacct.txt" 2>&1 || true
    seff "$SLURM_JOB_ID" > "$ROUND_DIR/logs/seff.txt" 2>&1 || true
    sstat -j "$SLURM_JOB_ID.batch" --format=JobID,MaxRSS,AveCPU,AveRSS,MaxVMSize \
        > "$ROUND_DIR/logs/sstat.txt" 2>&1 || true
    echo "$why" > "$ROUND_DIR/logs/collect_trigger.txt"
    "$VENV/bin/python" "$HERE/scripts/hpc_loop/collect.py" \
        --round-dir "$ROUND_DIR" --sha "$SHA" --job-id "$SLURM_JOB_ID" \
        --install-rc "$INSTALL_RC" --gate-rc "$GATE_RC" --design-rc "$rc" \
        --claude-version "$CLAUDE_VER" \
        > "$ROUND_DIR/logs/collect.log" 2>&1 \
        || echo "WARNING: collect failed; see logs/collect.log" | tee -a "$LOG"
    COLLECTING=0
}

# SLURM sends USR1 to this shell 300 s before the wall limit. Collect what the
# run has produced so far, then let the design keep working with the time that
# is left: a partial report is the point, not an early stop.
on_time_warning() {
    echo "=== wall limit in ~300 s; collecting now" | tee -a "$LOG"
    collect_round 124 "wall-limit-warning"
}
trap on_time_warning USR1

# --- stage 4: the design run ------------------------------------------------
echo "=== stage 4 design" | tee -a "$LOG"
date -Is | tee -a "$LOG"
export AGENTICCRE_EXECUTION_MODE=direct
export AGENTICCRE_SLURM_OUTPUT_DIR="$ROUND_DIR/run"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader \
    > "$ROUND_DIR/logs/gpu.txt" 2>&1
# nvidia-smi exits 0 on a node with no device; require a parsed row.
if ! grep -q "," "$ROUND_DIR/logs/gpu.txt"; then
    echo "WARNING: nvidia-smi printed no row; the GPU may be absent" | tee -a "$LOG"
fi

RUN_RC=0
# Backgrounded so the USR1 trap can run while the design is still going. A
# foreground child defers the trap until it returns, which is exactly when the
# wall limit has already killed the job.
"$VENV/bin/python" "$HERE/scripts/run_with_resource_log.py" \
    --out "$ROUND_DIR/resource" --interval 2 --label "hpcloop $SHA" -- \
    "$VENV/bin/agenticcre" design "$GOAL_TEXT" \
    --no-ui \
    -O "$ROUND_DIR/run" \
    --model "${AGENTICCRE_LOOP_MODEL:-claude-opus-4-7}" \
    --max-turns "${AGENTICCRE_LOOP_MAX_TURNS:-60}" \
    > "$ROUND_DIR/logs/design.log" 2>&1 &
DESIGN_PID=$!
# `wait` returns 128+n when a trapped signal interrupts it, so retry until the
# child is genuinely reaped. Without the loop, one USR1 looks like the design
# exiting.
while kill -0 "$DESIGN_PID" 2>/dev/null; do
    wait "$DESIGN_PID"
    RUN_RC=$?
done
echo "design rc $RUN_RC" | tee -a "$LOG"
collect_round "$RUN_RC" "normal"

echo "=== round done install=$INSTALL_RC gate=$GATE_RC design=$RUN_RC" | tee -a "$LOG"
date -Is | tee -a "$LOG"
