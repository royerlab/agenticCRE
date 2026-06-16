#!/usr/bin/env bash
# M1-domain verifier — confirms the orchestrator prompt has a
# domain-knowledge section and that the Standard Workflow section is no
# longer recipe-prescriptive.
#
# Pass criteria:
#   1. REGULATORY_DESIGN_KNOWLEDGE constant exists in sdk/prompts.py
#   2. get_orchestrator_prompt_for_sdk includes a domain knowledge section
#      with required facts and source citations
#   3. The Standard Workflow section's numbered steps do NOT name specific
#      MCP tools (decima_*, jaspar_*, coda_*, polygraph_*, ledidi_*, etc.)
#   4. Existing tests pass
#
# Returns 0 on pass, non-zero on fail.

set -e

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

fail() { echo "FAIL: $*" >&2; exit 1; }
pass() { echo "PASS: $*"; }

# Load env (HPC pattern)
set +e
source /etc/profile.d/modules.sh 2>/dev/null
module load anaconda 2>/dev/null
module load data.science 2>/dev/null
conda activate gReLu 2>/dev/null
set -e

# 1. Constant exists
grep -q '^REGULATORY_DESIGN_KNOWLEDGE = ' src/agenticcre/sdk/prompts.py \
  || fail "REGULATORY_DESIGN_KNOWLEDGE constant missing from prompts.py"
pass "REGULATORY_DESIGN_KNOWLEDGE constant exists"

# 2. Domain section appears in orchestrator prompt with required facts
PYTHONPATH="$REPO_ROOT/src" python -c "
import sys
from agenticcre.sdk_agents import get_orchestrator_prompt_for_sdk
p = get_orchestrator_prompt_for_sdk('zebrafish')

# Section header
heads = [
    '## Regulatory sequence design context',
    'Regulatory sequence design context',
]
assert any(h in p for h in heads), 'missing domain section header'

# Key facts from existing benchmarks
required_facts = ['log_gap', 'lightsheet', '200bp', 'Polygraph', 'ATAC',
                  'pIGLET14a', 'MHB', '524kb']
missing = [f for f in required_facts if f not in p]
assert not missing, f'missing facts: {missing}'

# Source citations
required_sources = [
    'MHB-benchmark', 'peak-seed-analysis', 'polygraph-ood-analysis',
    'objective-function-evaluation-protocol',
]
missing_src = [s for s in required_sources if s not in p]
assert not missing_src, f'missing citations: {missing_src}'

# Anti-recipe sentinel: the knowledge section explicitly says it's not a recipe
assert 'NOT a recipe' in p or 'not a recipe' in p, \
    'missing anti-recipe disclaimer'

print('domain section + facts + citations OK')
" || fail "domain section verification failed"
pass "domain knowledge section + 8 facts + 4 citations + anti-recipe disclaimer"

# 3. Standard Workflow section trimmed: numbered steps must NOT name MCP tools
PYTHONPATH="$REPO_ROOT/src" python -c "
import re
from agenticcre.sdk_agents import get_orchestrator_prompt_for_sdk
p = get_orchestrator_prompt_for_sdk('zebrafish')

m = re.search(r'## Standard Workflow.*?(?=\n## )', p, re.DOTALL)
assert m, 'standard workflow section missing'
workflow = m.group(0)

# Heuristic: no numbered step line should name a specific MCP tool
bad = re.findall(
    r'^\s*\d+\.[^\n]*?(decima_\w+|jaspar_\w+|coda_\w+|polygraph_\w+|ledidi_\w+|tfmodisco_\w+|atlas_\w+|atac_\w+|de_analysis|extract_promoters)',
    workflow, re.M)
assert not bad, f'workflow still prescribes specific tools: {bad[:5]}'
print('Standard Workflow section trimmed OK')
" || fail "standard workflow still prescribes specific tools"
pass "Standard Workflow section trimmed (no MCP tool names in numbered steps)"

# 4. Existing tests pass
PYTHONPATH="$REPO_ROOT/src" pytest tests/unit/test_sdk_agents.py -q --no-header 2>&1 \
  | tail -5
PYTHONPATH="$REPO_ROOT/src" pytest tests/unit/test_sdk_agents.py -q --no-header > /dev/null 2>&1 \
  || fail "tests/unit/test_sdk_agents.py regressed"
pass "existing test_sdk_agents.py tests pass"

echo
echo "M1-domain verifier: ALL CHECKS PASSED"
