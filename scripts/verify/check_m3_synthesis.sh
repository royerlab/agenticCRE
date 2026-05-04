#!/usr/bin/env bash
# M3 verifier — confirms synthesis server is wired and tested.
#
# Pass criteria:
#   1. agenticcre.mcp.synthesis_server imports cleanly
#   2. report_subagent + verification_subagent registered as MCP tools
#   3. synthesis is in get_stdio_mcp_configs()
#   4. create_all_servers includes synthesis
#   5. tests/unit/test_synthesis_server.py passes (>= 19 tests)
#   6. End-to-end synthesis: given a fake session dir with all artifacts,
#      report_subagent produces design_report.md with all sections,
#      verification_subagent returns a valid verdict.
#
# Returns 0 on pass, non-zero on fail.

set -e

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

fail() { echo "FAIL: $*" >&2; exit 1; }
pass() { echo "PASS: $*"; }

set +e
source /etc/profile.d/modules.sh 2>/dev/null
module load anaconda 2>/dev/null
module load data.science 2>/dev/null
conda activate gReLu 2>/dev/null
set -e
unset PYTHONPATH

# 1. Module surface
python -c "
from agenticcre.mcp.synthesis_server import (
    create_synthesis_server, report_subagent_mcp, verification_subagent_mcp,
    _build_design_report, _verify_design,
)
" || fail "synthesis_server module surface"
pass "synthesis_server.py exports tools and builders"

# 2. MCP tools registered with correct names
python -c "
from agenticcre.mcp.synthesis_server import report_subagent_mcp, verification_subagent_mcp
assert report_subagent_mcp.name == 'report_subagent'
assert verification_subagent_mcp.name == 'verification_subagent'
assert 'session_dir' in report_subagent_mcp.input_schema.get('required', [])
assert 'session_dir' in verification_subagent_mcp.input_schema.get('required', [])
" || fail "MCP tool registration"
pass "report_subagent + verification_subagent registered with session_dir required"

# 3. Server runner has synthesis in stdio configs
python -c "
from agenticcre.mcp.server_runner import get_stdio_mcp_configs
cfg = get_stdio_mcp_configs()
assert 'synthesis' in cfg, 'synthesis missing from stdio MCP configs'
" || fail "synthesis missing from get_stdio_mcp_configs"
pass "synthesis is in get_stdio_mcp_configs()"

# 4. create_all_servers includes synthesis
python -c "
from agenticcre.mcp import create_all_servers
servers = create_all_servers()
assert 'synthesis' in servers, 'synthesis missing from create_all_servers()'
" || fail "synthesis missing from create_all_servers"
pass "create_all_servers includes synthesis"

# 5. agent.py allows mcp__synthesis__* tools
grep -q 'mcp__synthesis__' src/agenticcre/agent.py \
  || fail "agent.py allowed_tools does not include mcp__synthesis__*"
pass "agent.py allowed_tools includes mcp__synthesis__*"

# 6. Tests pass
pytest tests/unit/test_synthesis_server.py -q --no-header > /tmp/m3_test.out 2>&1 \
  || { cat /tmp/m3_test.out; fail "test_synthesis_server.py tests"; }
TESTS_PASSED=$(grep -E '^[0-9]+ passed' /tmp/m3_test.out | awk '{print $1}')
[ "${TESTS_PASSED:-0}" -ge 19 ] || fail "expected >=19 tests, got ${TESTS_PASSED}"
pass "test_synthesis_server.py: ${TESTS_PASSED} tests passed"

# 7. End-to-end smoke: build a fake session dir and run both tools
TMPDIR_LOG=$(mktemp -d)
python - <<PY
import asyncio
import json
from pathlib import Path
from agenticcre.mcp.synthesis_server import (
    report_subagent_mcp, verification_subagent_mcp,
)

session = Path("${TMPDIR_LOG}")
session.mkdir(parents=True, exist_ok=True)
(session / "metadata.json").write_text(json.dumps({
    "session_id": "verifier",
    "goal": "Design MHB enhancer at 16hpf",
    "model": "claude-sonnet",
    "start_time": "2026-05-04T12:00:00",
    "end_time": "2026-05-04T12:30:00",
}))

obs = [
    {"step": 1, "timestamp": "T1", "tool": "decima_filter_tasks",
     "args_summary": '{"celltype": "MHB"}', "result_summary": '{"target_count": 3}',
     "reasoning": "verifying celltype",
     "risk_tier": "LOW", "success": True, "duration_s": 0.4, "artifacts": []},
    {"step": 2, "timestamp": "T2", "tool": "decima_optimize",
     "args_summary": '{"target": "MHB"}', "result_summary": '{"best_score": 1.31}',
     "reasoning": "log_gap is best per MHB-benchmark.md",
     "risk_tier": "HIGH", "success": True, "duration_s": 1820.5, "artifacts": []},
]
with open(session / "observation_log.jsonl", "w") as f:
    for r in obs:
        f.write(json.dumps(r) + "\n")

# Trajectory CSV (required for ACCEPT)
(session / "trajectory_seed42.csv").write_text("round,score\n0,0.1\n100,1.31")

(session / "qc_report.json").write_text(json.dumps({
    "overall_status": "PASS", "composite_score": 0.85,
    "metrics": {"target_mean": 1.5, "background_mean": 0.3, "log_gap": 1.61,
                "n_off_targets": 24, "off_targets_above_50pct_target": 2,
                "off_targets_above_target": 0, "naturalness": 0.7,
                "gc_content": 0.52, "longest_homopolymer": 4,
                "expected_motifs": [], "motifs_found": [],
                "motifs_missing": [], "sequence_length": 200,
                "repeat_fraction": 0.1},
    "blocking_issues": [], "warnings": [], "recommendations": [],
    "target_celltype": "MHB", "timepoint": "16hpf",
    "component_scores": {"expression": 0.75, "specificity": 1.0,
                         "ot_safety": 0.92, "naturalness": 0.7,
                         "motif": None, "complexity": 1.0},
}))

# 7a. Report
res = asyncio.run(report_subagent_mcp.handler({"session_dir": str(session)}))
payload = json.loads(res["content"][0]["text"])
assert "report_path" in payload, payload
report = (session / "design_report.md").read_text()
for s in ("# Design Report", "## Executive Summary", "## Methods", "## Results",
          "## Quality Control", "## Reasoning Trace", "## Artifacts"):
    assert s in report, f"missing {s}"
assert "log_gap is best per MHB-benchmark.md" in report, "reasoning not quoted"

# 7b. Verification
res = asyncio.run(verification_subagent_mcp.handler({"session_dir": str(session)}))
payload = json.loads(res["content"][0]["text"])
assert payload["verdict"] in ("ACCEPT", "REVISE", "MAJOR_REVISION")
assert payload["verdict"] == "ACCEPT", f"expected ACCEPT, got {payload['verdict']}: {payload}"

print("end-to-end synthesis OK")
PY
[ $? -eq 0 ] || fail "end-to-end synthesis"
pass "end-to-end: report_subagent + verification_subagent on fake session"

rm -rf "$TMPDIR_LOG"

echo
echo "M3 verifier: ALL CHECKS PASSED"
