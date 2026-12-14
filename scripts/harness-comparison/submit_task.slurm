#!/usr/bin/env bash
#SBATCH --job-name=cre-harness
#SBATCH --partition=gpu
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --time=06:00:00
#SBATCH --no-requeue
#SBATCH --exclude=gpu-i-1
#SBATCH --signal=B:USR1@60
# Supply --output=<study>/slurm/<task>_%j.out and --error=... at submission.
# Required environment: STUDY_ROOT, TASK_ID, a Claude credential (stored login or ANTHROPIC_API_KEY).
# Submit this frozen script, with --chdir=<study>, never a changing worktree.
set -euo pipefail

: "${STUDY_ROOT:?Set STUDY_ROOT to the frozen study directory}"
: "${TASK_ID:?Set TASK_ID to one frozen task id}"
[[ "$TASK_ID" =~ ^[A-Za-z][A-Za-z0-9_-]*$ ]] || exit 64
[[ -f "$STUDY_ROOT/study.json" ]] || exit 66
STUDY_ROOT="$(cd "$STUDY_ROOT" && pwd)"
export STUDY_ROOT TASK_ID
mkdir -p "$STUDY_ROOT/slurm"
JOB_LABEL="${SLURM_JOB_ID:-local}"
SENTINEL="$STUDY_ROOT/slurm/${TASK_ID}_${JOB_LABEL}.lifecycle.json"
export SENTINEL
RUNNER_PID=""
ARM="${ARM:-off}"
REP="${REP:-0}"
ATTEMPT="${ATTEMPT:-1}"
[[ "$ARM" =~ ^(on|off)$ && "$REP" =~ ^[0-9]+$ && "$ATTEMPT" =~ ^[1-9][0-9]*$ ]] || exit 64
export ARM REP ATTEMPT
EXIT_REASON="wrapper_exit"

write_lifecycle() {
    EXIT_RC="$1" EXIT_REASON="$EXIT_REASON" python3 - <<'PY'
from datetime import datetime, timezone
import json, os
from pathlib import Path
path = Path(os.environ['SENTINEL'])
record = {
    'task_id': os.environ['TASK_ID'], 'job_id': os.environ.get('SLURM_JOB_ID'),
    'node': os.environ.get('SLURMD_NODENAME'),
    'updated_at': datetime.now(timezone.utc).isoformat(),
    'exit_code': int(os.environ['EXIT_RC']), 'reason': os.environ['EXIT_REASON'],
    'arm': os.environ['ARM'], 'rep': int(os.environ['REP']), 'attempt': int(os.environ['ATTEMPT']),
    'attempt_path': str(Path(os.environ['STUDY_ROOT']) / os.environ['TASK_ID'] / os.environ['ARM'] / f"rep{os.environ['REP']}" / f"attempt{int(os.environ['ATTEMPT']):04d}"),
}
if path.exists():
    record['started_at'] = json.loads(path.read_text()).get('started_at')
else:
    record['started_at'] = record['updated_at']
record['state'] = 'running' if record['reason'] == 'started' else 'exited'
temporary = path.with_suffix('.tmp')
temporary.write_text(json.dumps(record, indent=2) + '\n')
temporary.replace(path)
PY
}

on_exit() {
    local rc=$?
    trap - EXIT
    if (( rc != 0 )) && [[ -n "${SNAPSHOT_ROOT:-}" ]]; then
        local run_dir="$STUDY_ROOT/$TASK_ID/$ARM/rep$REP/attempt$(printf '%04d' "$ATTEMPT")"
        if [[ -d "$run_dir" && -f "$SNAPSHOT_ROOT/scripts/harness-comparison/finalize_attempt.py" ]]; then
            python3 "$SNAPSHOT_ROOT/scripts/harness-comparison/finalize_attempt.py" \
                --run-dir "$run_dir" --reason "Runner exited abruptly with code $rc" || true
        fi
    fi
    write_lifecycle "$rc" || true
    exit "$rc"
}
runner_alive() {
    local state
    kill -0 "$RUNNER_PID" 2>/dev/null || return 1
    state="$(ps -o stat= -p "$RUNNER_PID" 2>/dev/null || true)"
    [[ -n "$state" && "$state" != Z* ]]
}
on_signal() {
    EXIT_REASON="$1"
    if [[ -n "$RUNNER_PID" ]]; then
        # Signal the Python runner only, allowing its asyncio finalizer to flush
        # current calls/text/meta. Keep MCP descendants alive during this grace.
        kill -TERM "$RUNNER_PID" 2>/dev/null || true
        for _ in $(seq 1 45); do
            runner_alive || break
            sleep 1
        done
        if runner_alive; then
            kill -KILL "$RUNNER_PID" 2>/dev/null || true
            wait "$RUNNER_PID" 2>/dev/null || true
        fi
        # Clean descendants even if the runner exited during its grace period.
        kill -TERM -- "-$RUNNER_PID" 2>/dev/null || true
        for _ in $(seq 1 5); do
            kill -0 -- "-$RUNNER_PID" 2>/dev/null || break
            sleep 1
        done
        kill -KILL -- "-$RUNNER_PID" 2>/dev/null || true
        RUN_DIR="$STUDY_ROOT/$TASK_ID/$ARM/rep$REP/attempt$(printf '%04d' "$ATTEMPT")"
        python3 "$SNAPSHOT_ROOT/scripts/harness-comparison/finalize_attempt.py" \
            --run-dir "$RUN_DIR" --reason "$EXIT_REASON" || true
    fi
    exit 124
}
trap on_exit EXIT
trap 'on_signal scheduler_time_limit_warning' USR1
trap 'on_signal scheduler_terminated' TERM
trap 'on_signal interrupted' INT
EXIT_REASON=started
write_lifecycle 0
EXIT_REASON=wrapper_setup_failed

# Parse and validate the frozen settings; no credentials or environment dump.
mapfile -t SETTINGS < <(python3 - <<'PY'
import json, os
from pathlib import Path
root = Path(os.environ['STUDY_ROOT'])
study = json.loads((root / 'study.json').read_text())
assert os.environ['TASK_ID'] in study['tasks'], 'Task not in frozen study'
arms = study.get('arms', [study.get('arm')])
assert os.environ['ARM'] in arms, 'Arm not in frozen study'
assert int(os.environ['REP']) in study['replicates'], 'Replicate not in frozen study'
assert int(os.environ['ATTEMPT']) == study['attempt'], 'Attempt differs from frozen study'
snapshot = Path(study['snapshot_root']).resolve()
assert snapshot == root / 'snapshot', 'Snapshot outside frozen study'
for key in ('snapshot_root', 'model', 'effort', 'max_turns', 'max_budget_usd', 'timeout_seconds'):
    print(study[key])
cli = study['cli_executable']
print(cli['path'])
print(cli['sha256'])
execution = study['execution']
assert execution['CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT'] == execution['mcp_timeout_ms']
assert execution['MAX_MCP_OUTPUT_TOKENS'] == execution['max_mcp_output_tokens'] == 100000, 'Output token limit differs from the frozen pilot contract'
assert execution['mcp_max_result_size_chars'] == 200000, 'MCP result-size cap differs from the frozen pilot contract'
print(execution['mcp_timeout_ms'])
print(execution['max_opt_iters'])
print(execution['max_opt_inits'])
print(execution['MAX_MCP_OUTPUT_TOKENS'])
print(execution['mcp_max_result_size_chars'])
PY
)
[[ "${#SETTINGS[@]}" == 13 ]] || exit 78
SNAPSHOT_ROOT="${SETTINGS[0]}"
CLI_PATH="${SETTINGS[6]}"
CLI_SHA256="${SETTINGS[7]}"
MCP_TIMEOUT_MS="${SETTINGS[8]}"
MAX_OPT_ITERS="${SETTINGS[9]}"
MAX_OPT_INITS="${SETTINGS[10]}"
MAX_MCP_OUTPUT_TOKENS="${SETTINGS[11]}"
MCP_MAX_RESULT_SIZE_CHARS="${SETTINGS[12]}"
python3 - "$CLI_PATH" "$CLI_SHA256" <<'PY'
import hashlib, pathlib, sys
path = pathlib.Path(sys.argv[1]).resolve(strict=True)
assert path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == sys.argv[2], "Pinned Claude CLI hash changed"
PY
# activate_grelu first; then override its generic XDG cache with a private one.
source "$SNAPSHOT_ROOT/scripts/activate_grelu.sh" "$SNAPSHOT_ROOT"
export PYTHONPATH="$SNAPSHOT_ROOT/src"
export PYTHONDONTWRITEBYTECODE=1
python "$SNAPSHOT_ROOT/scripts/harness-comparison/prepare_study.py" --verify "$STUDY_ROOT"
export AGENTICCRE_REPO_ROOT="$SNAPSHOT_ROOT"
export AGENTICCRE_PATHS_FILE="$SNAPSHOT_ROOT/configs/paths.yaml"
export AGENTICCRE_EXECUTION_MODE=direct
export AGENTICCRE_MAX_OPT_ITERS="$MAX_OPT_ITERS"
export AGENTICCRE_MAX_OPT_INITS="$MAX_OPT_INITS"
export HDF5_USE_FILE_LOCKING=FALSE
export XDG_CACHE_HOME="${TMPDIR:-/tmp}/agenticcre-harness-${SLURM_JOB_ID:-local}-${TASK_ID}"
mkdir -p "$XDG_CACHE_HOME"
export HF_HOME="${HF_HOME:-/hpc/scratch/group.data.science/yang-joon.kim/.cache/huggingface}"
export CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT="${SETTINGS[8]}"
export MCP_TOOL_TIMEOUT="$MCP_TIMEOUT_MS"
export MAX_MCP_OUTPUT_TOKENS
export AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS="$MCP_MAX_RESULT_SIZE_CHARS"
export AGENTICCRE_SLURM_OUTPUT_DIR="$STUDY_ROOT/$TASK_ID/$ARM/rep$REP/attempt$(printf '%04d' "$ATTEMPT")/tool_jobs"
unset CLAUDECODE
# A stored claude.ai/Console login or ANTHROPIC_API_KEY will do (#689); the
# printed line names which credential this job bills.
if ! AGENTICCRE_CLAUDE_BIN="$CLI_PATH" python -m agenticcre.cli auth status; then
    echo "ERROR: no Claude credential resolved — run 'agenticcre auth login' or export ANTHROPIC_API_KEY." >&2
    exit 78
fi
cd "$STUDY_ROOT"
python - "$SNAPSHOT_ROOT" <<'PY'
import pathlib, sys
import agenticcre, torch
source = pathlib.Path(agenticcre.__file__).resolve()
assert source.is_relative_to(pathlib.Path(sys.argv[1]) / 'src'), source
assert torch.cuda.is_available(), 'No CUDA GPU available'
print(f'AgenticCRE source: {source}')
print(f'GPU: {torch.cuda.get_device_name(0)}')
PY
EXIT_REASON=runner_exit
# The runner must persist its partial state before MCP descendants are killed.
setsid python3 -u "$SNAPSHOT_ROOT/scripts/harness-comparison/run_task.py" \
    --tasks "$SNAPSHOT_ROOT/tasks.jsonl" \
    --out "$STUDY_ROOT" \
    --task-id "$TASK_ID" --arm "$ARM" --rep "$REP" --attempt "$ATTEMPT" \
    --model "${SETTINGS[1]}" --cli-path "$CLI_PATH" --mcp-timeout-ms "$MCP_TIMEOUT_MS" \
    --max-mcp-output-tokens "$MAX_MCP_OUTPUT_TOKENS" \
    --mcp-max-result-size-chars "$MCP_MAX_RESULT_SIZE_CHARS" --effort "${SETTINGS[2]}" \
    --max-turns "${SETTINGS[3]}" --max-budget-usd "${SETTINGS[4]}" \
    --timeout-seconds "${SETTINGS[5]}" &
RUNNER_PID=$!
wait "$RUNNER_PID"
