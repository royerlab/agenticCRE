"""Availability checks describe missing sources before any heavyweight work."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from agenticcre import model_runtime
from agenticcre.cli import fetch_data


@pytest.mark.parametrize('exc', [ModuleNotFoundError('grelu'), OSError('libstdc++.so unavailable')])
def test_grelu_error_names_install_and_underlying_cause(monkeypatch, exc):
    monkeypatch.setattr(model_runtime.importlib, 'import_module', Mock(side_effect=exc))
    with pytest.raises(model_runtime.ModelRuntimeUnavailable, match=r'agenticcre\[grelu\]') as info:
        model_runtime.require_grelu_resources()
    assert str(exc) in str(info.value)


def test_grelu_checks_loader_without_calling_it(monkeypatch):
    loader = Mock()
    module = SimpleNamespace(load_model=loader)
    monkeypatch.setattr(model_runtime.importlib, 'import_module', lambda name: module)
    assert model_runtime.require_grelu_resources() is module
    loader.assert_not_called()


def test_daniodecima_rejects_pytorch_lightning_collision(monkeypatch):
    monkeypatch.setattr(model_runtime.importlib, 'import_module', lambda name: SimpleNamespace())
    with pytest.raises(model_runtime.ModelRuntimeUnavailable, match='DECIMA_SRC_DIR') as info:
        model_runtime.require_daniodecima_class(None)
    assert 'no LightningModel' in str(info.value)


def test_daniodecima_absent_source_fails_without_import(monkeypatch, tmp_path):
    importer = Mock()
    monkeypatch.setattr(model_runtime.importlib, 'import_module', importer)
    with pytest.raises(model_runtime.ModelRuntimeUnavailable, match='Missing'):
        model_runtime.require_daniodecima_class(str(tmp_path))
    importer.assert_not_called()


def test_daniodecima_wrong_cached_source_is_not_silently_used(monkeypatch, tmp_path):
    (tmp_path / 'lightning.py').write_text('')
    monkeypatch.syspath_prepend(str(tmp_path))
    module = SimpleNamespace(LightningModel=lambda: None, __file__='/elsewhere/lightning.py')
    monkeypatch.setitem(model_runtime.sys.modules, 'lightning', module)
    importer = Mock(side_effect=AssertionError('unexpected import'))
    monkeypatch.setattr(model_runtime.importlib, 'import_module', importer)
    with pytest.raises(model_runtime.ModelRuntimeUnavailable, match='different lightning module'):
        model_runtime.require_daniodecima_class(str(tmp_path))
    importer.assert_not_called()
    assert model_runtime.sys.modules['lightning'] is module


@pytest.mark.parametrize('symlinked', [False, True])
def test_custom_source_imports_in_fresh_process(tmp_path, symlinked):
    # A tiny synthetic implementation tests source resolution only, not model loading.
    import os
    import subprocess
    import sys
    implementation = tmp_path / 'implementation.py'
    implementation.write_text('class LightningModel: pass\n')
    if symlinked:
        (tmp_path / 'lightning.py').symlink_to(implementation)
    else:
        (tmp_path / 'lightning.py').write_text(implementation.read_text())
    unrelated = tmp_path / 'unrelated'
    unrelated.mkdir()
    (unrelated / 'lightning.py').write_text("raise AssertionError('unrelated module executed')\n")
    package_root = Path(model_runtime.__file__).resolve().parents[1]
    code = '''
import sys
sys.path.insert(0, sys.argv[1])
from agenticcre.model_runtime import require_daniodecima_class
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[2]) / 'unrelated'))
sys.path.append(sys.argv[2])
cls = require_daniodecima_class(sys.argv[2])
assert cls.__name__ == 'LightningModel'
assert require_daniodecima_class(sys.argv[2]) is cls
assert sys.path[0] == sys.argv[2]
'''
    result = subprocess.run([sys.executable, '-I', '-c', code, str(package_root), str(tmp_path)],
                            capture_output=True, text=True, env={'PATH': os.environ['PATH']})
    assert result.returncode == 0, result.stderr


@pytest.fixture
def unavailable_data(monkeypatch, tmp_path):
    rec = dict(kind='atlas', tier=1, source={'type': 'zenodo', 'doi': 'TBD'},
               env_var='AGENTICCRE_TEST_UNPUBLISHED', dest='atlas/test.h5ad')
    monkeypatch.delenv(rec['env_var'], raising=False)
    monkeypatch.setattr(fetch_data.paths, 'artifact', lambda name: rec)
    monkeypatch.setattr(fetch_data.paths, 'cache_path', lambda name: tmp_path / 'test.h5ad')
    return rec


def test_placeholder_data_unavailable_before_download(unavailable_data, monkeypatch):
    status = fetch_data.artifact_status('test')
    assert status['status'] == 'unavailable-source'
    assert 'placeholder' in status['source_error']
    downloader = Mock()
    monkeypatch.setattr(fetch_data, '_download_zenodo', downloader)
    with pytest.raises(RuntimeError, match='requires maintainer publication'):
        fetch_data._download('test')
    downloader.assert_not_called()


def test_local_override_remains_usable_despite_unpublished_source(unavailable_data, monkeypatch, tmp_path):
    local = tmp_path / 'local.h5ad'
    local.touch()
    monkeypatch.setenv(unavailable_data['env_var'], str(local))
    status = fetch_data.artifact_status('test')
    assert status['status'] == 'satisfied-env'
    assert status['source_error']


@pytest.mark.parametrize('source', [
    {'type': 'url', 'url': 'https://example.org/...'},
    {'type': 'url', 'url': 'TBD'},
    {'type': 'hf_model', 'repo_id': 'TBD-org/model', 'filename': 'model.ckpt'},
    {'type': 'external'},
])
def test_other_non_downloadable_source_descriptions(source):
    assert fetch_data.source_unavailability({'source': source})


def test_default_unpublished_atlas_records_are_recognized():
    from agenticcre.data_capabilities import ARTIFACT_KEYS

    manifest = fetch_data.paths.load_manifest()
    for name in ARTIFACT_KEYS:
        record = manifest['artifacts'][name]
        assert record['source']['type'] == 'unpublished'
        assert fetch_data.source_unavailability(record)


def test_shipped_artifacts_have_no_placeholder_download_fields_and_declare_terms():
    artifacts = fetch_data.paths.load_manifest()['artifacts']
    for name, record in artifacts.items():
        assert record['license'], name
        for field in ('checksum', 'sha256', 'dest', 'license', *record['source'].keys()):
            value = str(record['source'].get(field, record.get(field, '')))
            assert 'TBD' not in value.upper() and '...' not in value, (name, field, value)


def test_zebrafish_loader_checks_runtime_before_checkpoint(monkeypatch):
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
    tools = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    tools.model = None
    tools._find_checkpoint_file = Mock(side_effect=AssertionError('checkpoint accessed'))
    monkeypatch.setattr(model_runtime, 'require_daniodecima_class', Mock(
        side_effect=model_runtime.ModelRuntimeUnavailable('runtime missing')
    ))
    with pytest.raises(model_runtime.ModelRuntimeUnavailable, match='runtime missing'):
        tools._load_model()
    tools._find_checkpoint_file.assert_not_called()


def test_grelu_loader_checks_runtime_before_model_download(monkeypatch):
    from agenticcre.tools.grelu_tools import GReLUTools
    tools = GReLUTools(model='mpra-gosai', organism='human', device='cpu')
    assert tools._model is None
    monkeypatch.setattr(model_runtime, 'require_grelu_resources', Mock(
        side_effect=model_runtime.ModelRuntimeUnavailable('runtime missing')
    ))
    with pytest.raises(model_runtime.ModelRuntimeUnavailable, match='runtime missing'):
        tools._load_model()
