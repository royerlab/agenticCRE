"""CPU checks for the fixed, exportable access-study figure."""
import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'scripts/tool-access-evaluation/plot_access_study.py'
spec = importlib.util.spec_from_file_location('tool_access_plot', SOURCE)
plot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plot)


def synthetic_summary():
    rows = []
    for task in plot.TASKS:
        for rep in (0, 1):
            for arm in plot.ARMS:
                rows.append({'run_id': f'{task}_{arm}_rep{rep}', 'task_id': task,
                             'rep': rep, 'arm': arm, 'attempted': True,
                             'run_status': 'completed', 'final_elapsed_seconds': 10.0,
                             'validation_status': 'pass', 'cost_status': 'known',
                             'total_cost_usd': 1.0 + rep})
    by_id = {row['run_id']: row for row in rows}
    by_id['S1_B_rep0'].update(attempted=False, run_status='not_started',
                              final_elapsed_seconds=None, validation_status='unknown',
                              cost_status='not_started', total_cost_usd=None)
    by_id['S1_C_rep0'].update(run_status='time_limit', validation_status='unknown',
                              cost_status='unknown', total_cost_usd=None)
    by_id['S1_B_rep1'].update(validation_status='fail', cost_status='known', total_cost_usd=0.0)
    return {'schema_version': 'tool-access-study-summary-v1',
            'planned_sessions': 24, 'runs': rows}


def test_plot_data_preserves_all_pairs_pending_and_unknown_cost():
    data = plot.plot_data(synthetic_summary(), 'source-hash')
    assert data['pair_count'] == 12
    assert len(data['pairs']) == 12
    first = data['pairs'][0]
    assert first['pair_label'] == 'S1 r0'
    assert first['B']['verdict'] == 'pending'
    assert first['B']['cost_status'] == 'not_started'
    assert first['B']['sdk_cost_usd'] is None
    assert first['C']['verdict'] == 'unknown'
    assert first['C']['cost_status'] == 'unknown'
    assert first['C']['sdk_cost_usd'] is None
    assert data['pairs'][1]['B']['verdict'] == 'fail'
    assert data['pairs'][1]['B']['sdk_cost_usd'] == 0.0
    assert data['arms']['B'] == 'Low-level API'
    assert data['arms']['C'] == 'Same API + curated MCP'


def test_plot_exports_png_pdf_svg_and_data_to_new_directory(tmp_path):
    summary_path = tmp_path / 'summary.json'
    summary_path.write_text(json.dumps(synthetic_summary()))
    output = tmp_path / 'plot'
    metadata = plot.write_plot(summary_path, output)
    assert (output / 'access_study.png').read_bytes().startswith(b'\x89PNG')
    assert (output / 'access_study.pdf').read_bytes().startswith(b'%PDF')
    assert b'<svg' in (output / 'access_study.svg').read_bytes()[:1000]
    data = json.loads((output / 'plot_data.json').read_text())
    assert data['summary_sha256'] == plot.sha256(summary_path)
    assert data['pairs'][0]['C']['sdk_cost_usd'] is None
    assert metadata['files']['plot_data.json'] == plot.sha256(output / 'plot_data.json')
    with pytest.raises(FileExistsError):
        plot.write_plot(summary_path, output)


def test_plot_rejects_missing_or_duplicate_planned_cells():
    summary = synthetic_summary()
    summary['runs'].pop()
    with pytest.raises(ValueError, match='24 planned'):
        plot.plot_data(summary, 'hash')
    summary = synthetic_summary()
    summary['runs'][-1] = dict(summary['runs'][0])
    with pytest.raises(ValueError, match='Duplicate planned'):
        plot.plot_data(summary, 'hash')
