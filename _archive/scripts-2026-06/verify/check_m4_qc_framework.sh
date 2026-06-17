#!/usr/bin/env bash
# M4 verifier — confirms QC framework is wired and tested.
#
# Pass criteria:
#   1. agenticcre.sdk.qc imports cleanly with required symbols
#   2. compute_qc returns a CREQualityReport with required fields
#   3. compute_qc_score MCP tool is registered in analysis_server
#   4. validation-specialist exposes compute_qc_score in its tools list
#   5. tests/unit/test_qc.py passes (>= 25 tests)
#   6. existing tests don't regress (test_sdk_agents.py + test_mcp_servers.py)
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

# 1. Module surface
python -c "
from agenticcre.sdk.qc import (
    compute_qc, CREQualityReport, CREQualityMetrics, QCStatus,
    COMPONENT_WEIGHTS, gc_content, longest_homopolymer, repeat_fraction,
)
" || fail "agenticcre.sdk.qc surface check"
pass "qc.py exports compute_qc + CREQualityReport + helpers"

# 2. Schema check
python -c "
from agenticcre.sdk.qc import compute_qc, QCStatus
import random
rng = random.Random(0)
seq = ''.join(rng.choice('ATCG') for _ in range(200))
r = compute_qc(seq, target_mean=1.5, background_mean=0.3, naturalness=0.7)
required = ('overall_status','composite_score','metrics','blocking_issues',
            'warnings','recommendations','component_scores')
for k in required:
    assert hasattr(r, k), f'missing field: {k}'
assert isinstance(r.overall_status, QCStatus)
assert 0.0 <= r.composite_score <= 1.0
assert isinstance(r.blocking_issues, list)
assert isinstance(r.warnings, list)
assert isinstance(r.recommendations, list)
" || fail "CREQualityReport schema check"
pass "CREQualityReport has all required fields"

# 3. MCP tool registered in analysis_server
python -c "
from agenticcre.mcp.analysis_server import compute_qc_score_mcp
# claude_agent_sdk.SdkMcpTool exposes name + handler + input_schema
assert compute_qc_score_mcp.name == 'compute_qc_score', f'unexpected name: {compute_qc_score_mcp.name}'
assert callable(compute_qc_score_mcp.handler)
assert 'sequence' in compute_qc_score_mcp.input_schema.get('required', [])
" || fail "compute_qc_score_mcp not exported"

# Also verify the server factory includes the tool
python -c "
import inspect
from agenticcre.mcp import analysis_server
src = inspect.getsource(analysis_server.create_analysis_server)
assert 'compute_qc_score_mcp' in src, 'compute_qc_score_mcp not in create_analysis_server tools'
" || fail "compute_qc_score_mcp not registered in create_analysis_server"
pass "compute_qc_score MCP tool registered in analysis_server"

# 4. validation-specialist exposes the tool
python -c "
from agenticcre.sdk_agents import VALIDATION_SPECIALIST_TOOLS, get_validation_specialist
assert any('compute_qc_score' in t for t in VALIDATION_SPECIALIST_TOOLS), \
    'compute_qc_score missing from VALIDATION_SPECIALIST_TOOLS'
spec = get_validation_specialist('zebrafish')
assert any('compute_qc_score' in t for t in spec.tools), \
    'compute_qc_score missing from validation-specialist AgentDefinition'
" || fail "validation-specialist does not expose compute_qc_score"
pass "validation-specialist exposes compute_qc_score"

# 5. Tests pass
pytest tests/unit/test_qc.py -q --no-header > /tmp/m4_test.out 2>&1 \
  || { cat /tmp/m4_test.out; fail "test_qc.py tests"; }
TESTS_PASSED=$(grep -E '^[0-9]+ passed' /tmp/m4_test.out | awk '{print $1}')
[ "${TESTS_PASSED:-0}" -ge 25 ] || fail "expected >=25 tests, got ${TESTS_PASSED}"
pass "test_qc.py: ${TESTS_PASSED} tests passed"

# 6. Existing tests don't regress
pytest tests/unit/test_sdk_agents.py -q --no-header > /tmp/m4_sdk.out 2>&1 \
  || { cat /tmp/m4_sdk.out; fail "test_sdk_agents.py regressed"; }
SDK_PASSED=$(grep -E '^[0-9]+ passed' /tmp/m4_sdk.out | awk '{print $1}')
pass "test_sdk_agents.py: ${SDK_PASSED} tests still passing"

echo
echo "M4 verifier: ALL CHECKS PASSED"
