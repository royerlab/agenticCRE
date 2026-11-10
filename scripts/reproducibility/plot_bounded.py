"""Plot bounded replay coverage and structured checks with all planned denominators."""
from __future__ import annotations
import argparse
import json
from pathlib import Path


def plot(summary_path, output_prefix):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch

    summary = json.loads(Path(summary_path).read_text())
    rows = summary['attempt_rows']
    tasks = list(summary['tasks'])
    fig, (ax, matrix) = plt.subplots(1, 2, figsize=(13, 8), gridspec_kw={'width_ratios': [1.2, 1]})
    colors = ['#3B6E8F', '#7C85A8', '#CE9B42', '#3B9474']
    measures = ['Normal completion', 'Valid JSON answer', 'Any prediction received', 'Complete evidence coverage']
    for i, task in enumerate(tasks):
        group = [r for r in rows if r['task_id'] == task]
        n = len(group)
        counts = [sum(r['model_normal_completion'] for r in group),
                  sum(r['answer_status'] == 'valid' for r in group),
                  sum(bool(o['evidence']['observed_candidate_ids']) for o in summary['outcomes'] if o['task_id'] == task),
                  sum(r['evidence_complete'] for r in group)]
        for j, (label, count, color) in enumerate(zip(measures, counts, colors)):
            y = i * 5 + j
            ax.barh(y, count / n, height=.72, color=color)
            ax.text(min(count / n + .025, 1.03), y, f'{count}/{n}', va='center', fontsize=10)
            ax.text(-.035, y, label, va='center', ha='right', fontsize=9, transform=ax.get_yaxis_transform())
        ax.text(0, i * 5 - .9, task + ' — ' + {'R1': 'Specificity', 'R2': 'Activity', 'R3': 'Future-fate assessment'}[task], fontsize=11, weight='bold')
    ax.set_xlim(0, 1.14)
    ax.set_ylim(len(tasks) * 5 - 1, -1.7)
    ax.set_xticks([0, .25, .5, .75, 1], ['0%', '25%', '50%', '75%', '100%'])
    ax.set_yticks([])
    ax.set_xlabel('Fraction of all 10 scheduled attempts per task')
    ax.set_title('A   Coverage before performance', loc='left', fontsize=13, pad=17)
    ax.spines[['top', 'right', 'left']].set_visible(False)

    fields = ['model_normal_completion', 'answer_status', 'decision_correct', 'scores_correct', 'evidence_complete']
    labels = ['Normal\ncompletion', 'Valid\nJSON', 'Decision\ncorrect', 'Score\ncontract', 'Evidence\ncoverage']
    cells = []
    for row in rows:
        values = []
        for field in fields:
            value = row[field]
            if field == 'answer_status': value = True if value == 'valid' else False if value == 'invalid' else None
            values.append(0 if value is None else 2 if value is True else 1)
        cells.append(values)
    matrix.imshow(cells, aspect='auto', interpolation='none', cmap=ListedColormap(['#E2E5E8', '#CC8068', '#55A48A']), vmin=0, vmax=2)
    matrix.set_xticks(range(len(labels)), labels, fontsize=9)
    matrix.xaxis.tick_top()
    matrix.set_yticks(range(len(rows)), [r['task_id'] + ' · ' + (r['replicate_id'] or '?') for r in rows], fontsize=8)
    for i in range(1, len(rows)):
        if rows[i]['task_id'] != rows[i-1]['task_id']: matrix.axhline(i - .5, color='white', lw=3)
    matrix.set_title('B   Every scheduled attempt retained', loc='left', fontsize=13, pad=42)
    matrix.tick_params(length=0)
    matrix.spines[:].set_visible(False)
    matrix.legend(handles=[Patch(color='#55A48A', label='Check passed'), Patch(color='#CC8068', label='Check not met'), Patch(color='#E2E5E8', label='Unavailable')], loc='upper center', bbox_to_anchor=(.5, -.03), ncol=3, fontsize=8, frameon=False)
    fig.suptitle('Frozen replay feasibility: 30 sessions; decision agreement unavailable', fontsize=15, x=.51, y=.98)
    fig.text(.04, .035, 'One shared candidate panel; reduced single-agent loop; Zebrahub Decima observations replayed without new inference.\nCache misses describe exact-request coverage. Decision correctness is separate from score checks and evidence coverage.\nR3 allows empty scores and correct abstention without tool calls. No causal decision-tree or biological validation claim.', fontsize=9, va='bottom')
    fig.subplots_adjust(left=.22, right=.97, bottom=.18, top=.83, wspace=.55)
    prefix = Path(output_prefix)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    outputs = [prefix.with_suffix(s) for s in ['.png', '.pdf', '.svg']]
    if any(p.exists() for p in outputs): raise ValueError('Figure output already exists')
    for p in outputs: fig.savefig(p, dpi=200, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    return [str(p) for p in outputs]

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--summary', type=Path, required=True)
    parser.add_argument('--output-prefix', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(plot(args.summary, args.output_prefix)))
