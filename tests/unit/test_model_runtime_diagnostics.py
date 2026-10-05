"""Import-only probes must report failures without reading model weights."""
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from agenticcre import model_runtime


@pytest.mark.parametrize('check', [model_runtime.require_grelu_resources,
                                   lambda: model_runtime.require_daniodecima_class(None)])
@pytest.mark.parametrize('exc', [ValueError('numpy.dtype size changed'),
                                 RuntimeError('operator torchvision::nms does not exist'),
                                 AttributeError('dependency API removed')])
def test_import_initialization_errors_preserve_cause(monkeypatch, check, exc):
    monkeypatch.setattr(model_runtime.importlib, 'import_module', Mock(side_effect=exc))
    with pytest.raises(model_runtime.ModelRuntimeUnavailable, match=str(exc)) as caught:
        check()
    assert caught.value.__cause__ is exc


@pytest.mark.parametrize('name', ['decima_model', 'loss'])
@pytest.mark.parametrize('origin', ['/unrelated/source.py', None])
def test_cached_sibling_collision_stops_before_import(monkeypatch, tmp_path, name, origin):
    (tmp_path / 'lightning.py').touch()
    (tmp_path / f'{name}.py').touch()
    monkeypatch.delitem(sys.modules, 'lightning', raising=False)
    cached = SimpleNamespace(__file__=origin)
    monkeypatch.setitem(sys.modules, name, cached)
    importer = Mock(side_effect=AssertionError('implementation must not execute'))
    monkeypatch.setattr(model_runtime.importlib, 'import_module', importer)
    original_path = sys.path[:]
    with pytest.raises(model_runtime.ModelRuntimeUnavailable, match=f'different {name} module'):
        model_runtime.require_daniodecima_class(str(tmp_path))
    importer.assert_not_called()
    assert sys.modules[name] is cached
    assert sys.path == original_path


def run_probe(tmp_path, *args, env_source=None):
    package_root = Path(model_runtime.__file__).resolve().parents[1]
    code = '''
import runpy, sys
sys.path.insert(0, sys.argv.pop(1))
sys.path.insert(0, sys.argv.pop(1))
runpy.run_module('agenticcre.model_runtime', run_name='__main__')
'''
    env = {'PATH': os.environ['PATH']}
    if env_source:
        env['DECIMA_SRC_DIR'] = str(env_source)
    return subprocess.run([sys.executable, '-I', '-c', code, str(package_root),
                           str(tmp_path), *args], capture_output=True, text=True, env=env, timeout=30)


@pytest.mark.parametrize('from_env', [False, True])
def test_diagnostic_reports_source_without_constructing_model(tmp_path, from_env):
    (tmp_path / 'lightning.py').write_text('''
print('dependency import chatter')
from decima_model import DecimaModel
from loss import Loss
class LightningModel:
    def __init__(self, *args):
        raise AssertionError('model constructed')
''')
    (tmp_path / 'decima_model.py').write_text('class DecimaModel: pass\n')
    (tmp_path / 'loss.py').write_text('class Loss: pass\n')
    args = ['--runtime', 'daniodecima']
    if not from_env:
        args.extend(['--source-dir', str(tmp_path)])
    result = run_probe(tmp_path, *args, env_source=tmp_path if from_env else None)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report['status'] == 'importable'
    assert report['scope'] == 'import-only'
    assert report['checkpoint_loaded'] is False
    assert report['inference_tested'] is False
    assert report['modules'] == {name: str(tmp_path / f'{name}.py')
                                 for name in ('lightning', 'decima_model', 'loss')}
    assert 'dependency import chatter' in result.stderr
    assert 'torch' in report['versions']


def test_grelu_diagnostic_never_calls_model_zoo_loader(tmp_path):
    package = tmp_path / 'grelu'
    package.mkdir()
    (package / '__init__.py').touch()
    (package / 'resources.py').write_text('''
def load_model(*args):
    raise AssertionError('model download attempted')
''')
    result = run_probe(tmp_path, '--runtime', 'grelu')
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)['modules']['grelu.resources'] == str(package / 'resources.py')


def test_diagnostic_missing_source_returns_nonzero_json(tmp_path):
    result = run_probe(tmp_path, '--runtime', 'daniodecima', '--source-dir', str(tmp_path))
    assert result.returncode == 1
    report = json.loads(result.stdout)
    assert report['status'] == 'unavailable'
    assert 'Missing' in report['error']
    assert report['checkpoint_loaded'] is False


def test_diagnostic_native_import_failure_returns_nonzero_json(tmp_path):
    (tmp_path / 'lightning.py').write_text("raise ValueError('numpy.dtype size changed')\n")
    result = run_probe(tmp_path, '--runtime', 'daniodecima', '--source-dir', str(tmp_path))
    assert result.returncode == 1
    report = json.loads(result.stdout)
    assert report['status'] == 'unavailable'
    assert 'numpy.dtype size changed' in report['error']


def test_cached_siblings_from_configured_source_remain_usable(monkeypatch, tmp_path):
    implementation = Mock()
    for name in ('lightning', 'decima_model', 'loss'):
        path = tmp_path / f'{name}.py'
        path.touch()
        monkeypatch.setitem(sys.modules, name, SimpleNamespace(__file__=str(path)))
    module = sys.modules['lightning']
    module.LightningModel = implementation
    monkeypatch.setattr(model_runtime.importlib, 'import_module', lambda name: module)
    monkeypatch.syspath_prepend(str(tmp_path))
    assert model_runtime.require_daniodecima_class(str(tmp_path)) is implementation
    implementation.assert_not_called()


@pytest.mark.parametrize('name', ['decima_model', 'loss'])
def test_real_import_rejects_cached_sibling_before_source_executes(tmp_path, name):
    configured = tmp_path / 'configured'
    unrelated = tmp_path / 'unrelated'
    configured.mkdir()
    unrelated.mkdir()
    marker = tmp_path / 'implementation-executed'
    (configured / 'lightning.py').write_text(
        f'from pathlib import Path\nPath({str(marker)!r}).touch()\n'
        f'import {name}\nclass LightningModel: pass\n'
    )
    (configured / f'{name}.py').write_text("SENTINEL = 'configured'\n")
    (unrelated / f'{name}.py').write_text("SENTINEL = 'unrelated'\n")
    package_root = Path(model_runtime.__file__).resolve().parents[1]
    code = '''
import importlib, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
sys.path.insert(0, sys.argv[2])
from agenticcre.model_runtime import ModelRuntimeUnavailable, require_daniodecima_class
name = sys.argv[4]
cached = importlib.import_module(name)
assert cached.SENTINEL == 'unrelated'
try:
    require_daniodecima_class(sys.argv[3])
except ModelRuntimeUnavailable as exc:
    assert f'different {name} module' in str(exc)
else:
    raise AssertionError('wrong cached implementation accepted')
assert not Path(sys.argv[5]).exists(), 'configured implementation executed'
assert sys.modules[name] is cached
assert cached.SENTINEL == 'unrelated'
'''
    result = subprocess.run(
        [sys.executable, '-I', '-c', code, str(package_root), str(unrelated),
         str(configured), name, str(marker)],
        capture_output=True, text=True, env={'PATH': os.environ['PATH']}, timeout=30,
    )
    assert result.returncode == 0, result.stderr
