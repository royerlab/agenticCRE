"""Inference acceptance must reject unverified weights and false numeric passes."""
import hashlib
from pathlib import Path
import runpy
import subprocess
import sys

import pytest

PROBE = runpy.run_path(str(Path(__file__).resolve().parents[2] /
                           'scripts/check_daniodecima_inference.py'))


def test_checkpoint_identity_is_verified_before_loading(tmp_path):
    path = tmp_path / 'epoch.ckpt'
    path.write_bytes(b'checkpoint bytes')
    expected = hashlib.sha256(path.read_bytes()).hexdigest()
    assert PROBE['verify_checkpoint'](path, expected) == expected
    path.write_bytes(b'different checkpoint')
    with pytest.raises(ValueError, match='mismatch'):
        PROBE['verify_checkpoint'](path, expected)


@pytest.mark.parametrize('vector', [[float('nan'), 2], [float('inf'), 2], [], [1]])
def test_bad_predictions_cannot_pass(vector):
    with pytest.raises(ValueError):
        PROBE['check_predictions'](vector, [1, 2], [2, 3], 2)


def test_nondeterministic_prediction_is_rejected():
    with pytest.raises(ValueError, match='not stable'):
        PROBE['check_predictions']([1, 2], [1, 3], [2, 3], 2)


def test_constant_prediction_is_rejected():
    with pytest.raises(ValueError, match='no measurable'):
        PROBE['check_predictions']([1, 2], [1, 2], [1, 2], 2)


def test_repeatable_finite_sensitive_vectors_pass():
    result = PROBE['check_predictions']([1, 2], [1, 2], [2, 3], 2)
    assert result['output_shape'] == [2]
    assert result['max_abs_change'] == 1


@pytest.mark.parametrize('alteration', [
    'tracked', 'untracked', 'wrong_commit', 'ignored_python', 'sourceless_bytecode',
])
def test_runtime_source_identity_includes_local_modifications(tmp_path, alteration):
    subprocess.run(['git', 'init', '-q', str(tmp_path)], check=True)
    for name in ('lightning.py', 'decima_model.py', 'loss.py'):
        (tmp_path / name).write_text('# source fixture\n')
    (tmp_path / '.gitignore').write_text('shadow.py\n*.pyc\n__pycache__/\n')
    subprocess.run(['git', '-C', str(tmp_path), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(tmp_path), '-c', 'user.name=Validation',
                    '-c', 'user.email=validation@example.invalid', 'commit', '-qm', 'fixture'], check=True)
    commit = subprocess.check_output(['git', '-C', str(tmp_path), 'rev-parse', 'HEAD'], text=True).strip()
    pycache = tmp_path / '__pycache__'
    pycache.mkdir()
    (pycache / 'stale.pyc').write_bytes(b'ignored ordinary cache')
    assert PROBE['verify_source'](tmp_path, commit) == commit
    if alteration == 'tracked':
        (tmp_path / 'lightning.py').write_text('# changed implementation\n')
    elif alteration == 'untracked':
        (tmp_path / 'unexpected.txt').write_text('untracked non-code\n')
    elif alteration == 'wrong_commit':
        commit = '0' * 40
    elif alteration == 'ignored_python':
        (tmp_path / 'shadow.py').write_text('# ignored importable code\n')
    else:
        (tmp_path / 'shadow.pyc').write_bytes(b'ignored sourceless bytecode')
    with pytest.raises(ValueError):
        PROBE['verify_source'](tmp_path, commit)


def test_private_pycache_prefix_is_temporary_and_restored(monkeypatch):
    previous = sys.pycache_prefix
    observed = {}
    original_run = PROBE['run']

    def fake_run(args):
        cache = Path(sys.pycache_prefix)
        assert cache.is_dir()
        observed['cache'] = cache
        return {'status': 'passed'}

    PROBE['run'] = fake_run
    try:
        assert PROBE['run_with_private_pycache'](None, fake_run) == {'status': 'passed'}
    finally:
        PROBE['run'] = original_run

    assert sys.pycache_prefix == previous
    assert not observed['cache'].exists()


@pytest.mark.parametrize('target_indices,background_indices', [([], [1]), ([0], []), ([0], [0])])
def test_pilot_target_selection_rejects_empty_or_overlapping_tasks(target_indices, background_indices):
    import pandas as pd
    from types import SimpleNamespace

    tasks = pd.DataFrame({'celltype': ['target', 'background']})
    tool = SimpleNamespace(task_df=tasks, filter_celltypes=lambda celltype, stage: (
        tasks.loc[target_indices], tasks.loc[background_indices]))
    with pytest.raises(ValueError):
        PROBE['check_target_selection'](tool, 'target', '16hpf')


def test_pilot_target_selection_records_production_task_indices():
    import pandas as pd
    from types import SimpleNamespace

    tasks = pd.DataFrame({'celltype': ['background', 'target', 'background']})
    tool = SimpleNamespace(task_df=tasks, filter_celltypes=lambda celltype, stage: (
        tasks.loc[[1]], tasks.loc[[0, 2]]))
    result = PROBE['check_target_selection'](tool, 'target', '16hpf')
    assert result['target_indices'] == [1]
    assert result['background_indices'] == [0, 2]
    assert len(result['task_metadata_sha256']) == 64
