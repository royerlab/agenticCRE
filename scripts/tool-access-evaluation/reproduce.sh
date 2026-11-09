#!/usr/bin/env bash
# Offline only: no model/API calls, no GPU requests, no historical input changes.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
PYTHON_BIN="${PYTHON_BIN:-/home/yang-joon.kim/.conda/envs/gReLu/bin/python}"
REPORT_DIR="${1:-analysis/tool-access-evaluation/20261108}"
PILOT_ROOT=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-harness-comparison/20261008T210217Z-output-fixed-staged
RUN4_ROOT=/hpc/scratch/group.data.science/yangjoon.kim/cre-designbench/run4_ledidi
PORTAL=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-cre-designbench/analysis/designbench-review/runs-run4b.json
MARKS=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-expert-eval/analysis/expert-reviewer-panel/outputs/marks_long.csv
"$PYTHON_BIN" -B scripts/tool-access-evaluation/inventory_run4b.py --source "$RUN4_ROOT" --portal "$PORTAL" --marks "$MARKS" --portal-builder analysis/designbench-review/make_review_v2.py --output "$REPORT_DIR/run4b_inventory.json"
"$PYTHON_BIN" -B scripts/tool-access-evaluation/audit_run4b_calls.py --inventory "$REPORT_DIR/run4b_inventory.json" --output "$REPORT_DIR/run4b_calls.json"
"$PYTHON_BIN" -B scripts/tool-access-evaluation/audit_calls.py --study-root "$PILOT_ROOT" --output "$REPORT_DIR/pilot_calls.json"
"$PYTHON_BIN" -B scripts/tool-access-evaluation/audit_artifacts.py --study-root "$PILOT_ROOT" --output "$REPORT_DIR/pilot_artifacts.json"
"$PYTHON_BIN" -B scripts/tool-access-evaluation/audit_prediction_vectors.py --study-root "$PILOT_ROOT" --output "$REPORT_DIR/pilot_prediction_arithmetic.json"
"$PYTHON_BIN" -B scripts/tool-access-evaluation/build_report.py --report-dir "$REPORT_DIR"
