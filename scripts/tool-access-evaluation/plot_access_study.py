#!/usr/bin/env python3
"""Export a fixed, descriptive two-panel plot from a 24-session study summary.

This report-only tool reads no live run artifacts and makes no model or API calls.
Its output directory must be new. It does not infer reliability or significance.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Rectangle

TASKS = ('S1', 'S2', 'C1', 'C2', 'W1', 'W2')
ARMS = ('B', 'C')
STATUS_COLORS = {'pass': '#009E73', 'fail': '#D55E00',
                 'unknown': '#E69F00', 'pending': '#BDBDBD'}
STATUS_MARKS = {'pass': 'P', 'fail': 'F', 'unknown': '?', 'pending': '-'}
ARM_COLORS = {'B': '#0072B2', 'C': '#CC79A7'}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _terminal(row: dict) -> bool:
    elapsed = row.get('final_elapsed_seconds')
    return (row.get('attempted') is True and
            row.get('run_status') not in (None, 'not_started', 'metadata_missing', 'running', 'unknown') and
            type(elapsed) in (int, float) and math.isfinite(elapsed) and elapsed >= 0)


def _verdict(row: dict) -> str:
    if not _terminal(row):
        return 'pending'
    status = row.get('validation_status')
    if status not in ('pass', 'fail', 'unknown'):
        raise ValueError(f"Invalid terminal verdict for {row.get('run_id')}")
    return status


def _cost(row: dict) -> tuple[str, float | None]:
    status = row.get('cost_status')
    if status == 'known':
        value = row.get('total_cost_usd')
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(f"Invalid known SDK cost for {row.get('run_id')}")
        return 'known', float(value)
    if row.get('attempted') is True:
        return 'unknown', None
    return 'not_started', None


def plot_data(summary: dict, summary_sha256: str) -> dict:
    if summary.get('schema_version') != 'tool-access-study-summary-v1' or summary.get('planned_sessions') != 24:
        raise ValueError('Expected a complete-denominator 24-session summary')
    records = summary.get('runs')
    if not isinstance(records, list) or len(records) != 24:
        raise ValueError('Expected 24 planned run records')
    expected = {(task, rep, arm) for task in TASKS for rep in (0, 1) for arm in ARMS}
    keyed = {}
    for row in records:
        key = (row.get('task_id'), row.get('rep'), row.get('arm'))
        if key in keyed:
            raise ValueError(f'Duplicate planned run record {key}')
        keyed[key] = row
    if set(keyed) != expected:
        raise ValueError('Run records differ from six tasks × two reps × two arms')
    pairs = []
    for task in TASKS:
        for rep in (0, 1):
            item = {'task_id': task, 'rep': rep, 'pair_label': f'{task} r{rep}'}
            for arm in ARMS:
                row = keyed[(task, rep, arm)]
                cost_status, cost = _cost(row)
                item[arm] = {'run_id': row.get('run_id'), 'verdict': _verdict(row),
                             'validator_status': row.get('validation_status'),
                             'attempted': row.get('attempted') is True,
                             'cost_status': cost_status, 'sdk_cost_usd': cost}
            pairs.append(item)
    return {'schema_version': 'tool-access-plot-data-v1',
            'summary_sha256': summary_sha256, 'planned_sessions': 24,
            'pair_count': 12, 'task_count': 6, 'arms': {
                'B': 'Low-level API', 'C': 'Same API + curated MCP'},
            'verdict_policy': 'Pending means no terminal run evidence; terminal pass/fail/unknown preserve validator verdicts.',
            'cost_policy': 'Only known SDK costs are plotted; attempted unknown costs remain null and are marked above the cost axis.',
            'scope': ('Six selected tasks with two repetitions per arm; descriptive paired display only. '
                      'SDK cost excludes human labor. Code-byte diagnostics can include literal data and do not measure human labor.'),
            'pairs': pairs}


def draw(data: dict):
    pairs = data['pairs']
    fig = plt.figure(figsize=(16, 7.8), constrained_layout=False)
    grid = fig.add_gridspec(1, 2, width_ratios=[0.72, 1.5], left=0.06, right=0.97,
                           top=0.84, bottom=0.17, wspace=0.23)
    matrix = fig.add_subplot(grid[0, 0])
    costs = fig.add_subplot(grid[0, 1])

    for y, pair in enumerate(pairs):
        for x, arm in enumerate(ARMS):
            verdict = pair[arm]['verdict']
            matrix.add_patch(Rectangle((x - .46, y - .44), .92, .88,
                                       facecolor=STATUS_COLORS[verdict],
                                       edgecolor='white', linewidth=1.5))
            matrix.text(x, y, STATUS_MARKS[verdict], ha='center', va='center',
                        fontsize=12, color='#202020', weight='bold')
    matrix.set_xlim(-.5, 1.5)
    matrix.set_ylim(len(pairs) - .5, -.5)
    matrix.set_xticks((0, 1), ('B: low-level API', 'C: + curated MCP'))
    matrix.set_yticks(range(len(pairs)), [item['pair_label'] for item in pairs])
    matrix.tick_params(length=0, labelsize=9)
    for spine in matrix.spines.values():
        spine.set_visible(False)
    matrix.set_title('A  Frozen strict-contract verdicts', loc='left', fontsize=12, weight='bold', pad=16)
    legend = [Patch(facecolor=STATUS_COLORS[key], label=label) for key, label in
              (('pass', 'Pass'), ('fail', 'Fail'), ('unknown', 'Unknown'), ('pending', 'Pending'))]
    matrix.legend(handles=legend, loc='lower center', bbox_to_anchor=(.5, -0.13),
                  ncol=4, frameon=False, fontsize=8)

    known_values = [pair[arm]['sdk_cost_usd'] for pair in pairs for arm in ARMS
                    if pair[arm]['cost_status'] == 'known']
    upper = max(1.0, max(known_values, default=0) * 1.18)
    for x, pair in enumerate(pairs):
        b, c = pair['B'], pair['C']
        if b['cost_status'] == c['cost_status'] == 'known':
            costs.plot([x - .13, x + .13], [b['sdk_cost_usd'], c['sdk_cost_usd']],
                       color='#888888', alpha=.6, linewidth=1.1, zorder=1)
        for arm, offset, marker in (('B', -.13, 'o'), ('C', .13, 's')):
            item = pair[arm]
            if item['cost_status'] == 'known':
                costs.scatter(x + offset, item['sdk_cost_usd'], s=43, marker=marker,
                              color=ARM_COLORS[arm], zorder=3)
            elif item['cost_status'] == 'unknown':
                costs.text(x + offset, 1.015, '?', transform=costs.get_xaxis_transform(),
                           ha='center', va='bottom', fontsize=9, weight='bold',
                           color=ARM_COLORS[arm], clip_on=False)
    costs.set_xlim(-.55, len(pairs) - .45)
    costs.set_ylim(0, upper)
    costs.set_xticks(range(len(pairs)), [item['pair_label'] for item in pairs],
                     rotation=45, ha='right')
    costs.set_ylabel('SDK cost per session (USD)')
    costs.set_title('B  Paired SDK costs where known', loc='left', fontsize=12, weight='bold', pad=16)
    costs.grid(axis='y', color='#dddddd', linewidth=.8)
    costs.set_axisbelow(True)
    costs.spines[['top', 'right']].set_visible(False)
    costs.tick_params(labelsize=8)
    costs.scatter([], [], marker='o', color=ARM_COLORS['B'], label='B: low-level API')
    costs.scatter([], [], marker='s', color=ARM_COLORS['C'], label='C: + curated MCP')
    costs.legend(loc='upper right', frameon=False, fontsize=8)
    if not known_values:
        costs.text(.5, .5, 'No known SDK costs', transform=costs.transAxes,
                   ha='center', va='center', color='#555555', fontsize=11)

    fig.suptitle('Matched scientific tool-access study — strict contract and cost',
                 x=.06, ha='left', fontsize=15, weight='bold', y=.965)
    fig.text(.06, .905, '24 prespecified sessions; six selected tasks × two repetitions per arm',
             fontsize=10, color='#444444')
    fig.text(.06, .07,
             'Pending is distinct from a terminal unknown verdict. Above cost panel: ? = attempted session with unknown SDK cost; no point = unattempted.',
             fontsize=8.5, color='#444444')
    fig.text(.06, .04,
             'No significance or population-reliability inference. Code bytes can include literal data; SDK cost and code volume do not measure human labor.',
             fontsize=8.5, color='#444444')
    return fig


def write_plot(summary_path: Path, output_dir: Path) -> dict:
    summary = json.loads(summary_path.read_text())
    data = plot_data(summary, sha256(summary_path))
    output_dir.mkdir(parents=True, exist_ok=False)
    data_path = output_dir / 'plot_data.json'
    data_path.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')
    fig = draw(data)
    try:
        for suffix in ('png', 'pdf', 'svg'):
            fig.savefig(output_dir / f'access_study.{suffix}', dpi=220,
                        bbox_inches='tight', facecolor='white')
    finally:
        plt.close(fig)
    return {'plot_data_sha256': sha256(data_path), 'summary_sha256': data['summary_sha256'],
            'files': {path.name: sha256(path) for path in sorted(output_dir.iterdir())}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--summary', type=Path, required=True, help='Final summary.json from summarize_access_study.py')
    parser.add_argument('--output-dir', type=Path, required=True, help='New immutable output directory')
    args = parser.parse_args()
    print(json.dumps(write_plot(args.summary, args.output_dir), indent=2))


if __name__ == '__main__':
    main()
