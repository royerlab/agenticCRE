#!/usr/bin/env bash
# M2 verifier — confirms observation_log.jsonl is structured per the spec.
#
# Pass criteria:
#   1. FileLoggingHooks has write_observation + rebuild_observation_log_from_tool_calls
#   2. AgenticCREAgent has _start_observation + _finalize_observation
#   3. tests/unit/test_observation_log.py passes (11 tests)
#   4. Mock agent run produces non-empty observation_log.jsonl with required fields
#   5. HIGH-risk tool calls have non-empty reasoning in the mock run
#
# Returns 0 on pass, non-zero on fail.

set -e

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

fail() { echo "FAIL: $*" >&2; exit 1; }
pass() { echo "PASS: $*"; }

# Load env
set +e
source /etc/profile.d/modules.sh 2>/dev/null
module load anaconda 2>/dev/null
module load data.science 2>/dev/null
conda activate gReLu 2>/dev/null
set -e
unset PYTHONPATH

# 1. API surface check
python -c "
from agenticcre.hooks import FileLoggingHooks
assert hasattr(FileLoggingHooks, 'write_observation'), 'missing write_observation'
assert hasattr(FileLoggingHooks, 'rebuild_observation_log_from_tool_calls'), \
    'missing rebuild_observation_log_from_tool_calls'
" || fail "FileLoggingHooks API surface check"
pass "FileLoggingHooks has write_observation + rebuild method"

python -c "
from agenticcre.agent import AgenticCREAgent
assert hasattr(AgenticCREAgent, '_start_observation'), 'missing _start_observation'
assert hasattr(AgenticCREAgent, '_finalize_observation'), 'missing _finalize_observation'
" || fail "AgenticCREAgent API surface check"
pass "AgenticCREAgent has _start_observation + _finalize_observation"

# 2. Tests pass
pytest tests/unit/test_observation_log.py -q --no-header > /tmp/m2_test.out 2>&1 \
  || { cat /tmp/m2_test.out; fail "test_observation_log.py tests"; }
TESTS_PASSED=$(grep -E '^[0-9]+ passed' /tmp/m2_test.out | awk '{print $1}')
[ "${TESTS_PASSED:-0}" -ge 11 ] || fail "expected >=11 tests, got ${TESTS_PASSED}"
pass "test_observation_log.py: ${TESTS_PASSED} tests passed"

# 3. Mock run end-to-end: schema + HIGH-risk reasoning constraint
TMPDIR_LOG=$(mktemp -d)
python - <<PY
import json
from pathlib import Path
from agenticcre.agent import AgenticCREAgent

# Construct a mock run synthetically
class TextBlock:
    def __init__(self, text): self.text = text
class ToolUseBlock:
    def __init__(self, id, name, input_): self.id=id; self.name=name; self.input=input_
class ToolResultBlock:
    def __init__(self, tool_use_id, content, is_error=False):
        self.tool_use_id=tool_use_id; self.content=content; self.is_error=is_error
class AssistantMessage:
    def __init__(self, content): self.content = content
class UserMessage:
    def __init__(self, content): self.content = content

import agenticcre.agent as agent_mod
agent_mod.TextBlock = TextBlock
agent_mod.ToolUseBlock = ToolUseBlock
agent_mod.ToolResultBlock = ToolResultBlock
agent_mod.AssistantMessage = AssistantMessage
agent_mod.UserMessage = UserMessage

agent = AgenticCREAgent(
    organism="zebrafish",
    verbose=False,
    log_dir="${TMPDIR_LOG}",
    cli_path="/bin/true",
)
agent._hooks.start_session(agent._session_id, "verifier mock", "claude-test")

# LOW-risk lookup, no reasoning needed
agent._process_message(AssistantMessage([
    ToolUseBlock("t1", "mcp__prediction__decima_list_celltypes", {}),
]))
agent._process_message(UserMessage([
    ToolResultBlock("t1", {"celltypes": ["MHB", "myotome"]}),
]))

# HIGH-risk tool, reasoning required
agent._process_message(AssistantMessage([
    TextBlock("Per docs/research/MHB-benchmark.md log_gap is the cleanest objective for lightsheet."),
    ToolUseBlock("t2", "mcp__optimization__decima_optimize",
                 {"target_celltype": "MHB", "objective_mode": "log_gap"}),
]))
agent._process_message(UserMessage([
    ToolResultBlock("t2", {"best_score": 1.31}),
]))

# Read back the observation log
obs_files = list(Path("${TMPDIR_LOG}").glob("session_*/observation_log.jsonl"))
assert obs_files, "observation_log.jsonl not created"
records = [json.loads(l) for l in obs_files[0].read_text().splitlines() if l.strip()]
assert len(records) == 2, f"expected 2 records, got {len(records)}"

# Schema check
required = ('step','timestamp','tool','args_summary','result_summary',
            'reasoning','risk_tier','success','duration_s','artifacts')
for r in records:
    missing = [k for k in required if k not in r]
    assert not missing, f"record missing fields {missing}: {r}"

# Risk-tier driven reasoning constraint
HIGH = {'decima_optimize','similarity_optimize','multi_init_optimize',
        'coda_optimize','ledidi_edit','ledidi_optimize','grelu_optimize'}
for r in records:
    if r['tool'] in HIGH:
        assert r['reasoning'].strip(), \
            f"HIGH-risk tool {r['tool']} has empty reasoning"

print("schema + reasoning constraints OK")
PY
[ $? -eq 0 ] || fail "mock run schema check"
pass "mock run produces non-empty observation_log with full schema"
pass "HIGH-risk tool calls have non-empty reasoning"

rm -rf "$TMPDIR_LOG"

echo
echo "M2 verifier: ALL CHECKS PASSED"
