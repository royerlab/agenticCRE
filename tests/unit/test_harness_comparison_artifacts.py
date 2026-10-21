import importlib.util
from pathlib import Path
import tempfile

SCRIPT = Path(__file__).resolve().parents[2] / 'scripts/harness-comparison/artifact_capture.py'
spec = importlib.util.spec_from_file_location('artifact_capture', SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_capture_retains_partial_trajectory_after_source_removed(tmp_path):
    run = tmp_path / 'attempt'
    run.mkdir()
    with tempfile.TemporaryDirectory() as scratch:
        path = Path(scratch) / 'trajectory.csv'
        path.write_text('round,score\n1,0.5\n')
        calls = [{'tool_input': {'output_csv': str(path)}}]
        record = module.capture_artifacts(run, calls)[str(path)]
        assert record['status'] == 'copied'
        durable = Path(record['path'])
        assert durable.read_bytes() == path.read_bytes()
    assert durable.read_text() == 'round,score\n1,0.5\n'
    record = module.capture_artifacts(run, calls)[str(path)]
    assert record['status'] == 'copied' and record['path'] == str(durable)


def test_capture_reads_paths_from_nested_mcp_result_json(tmp_path):
    import json
    run = tmp_path / 'attempt'
    run.mkdir()
    path = tmp_path / 'seed.csv'
    path.write_text('round\n1\n')
    calls = [{'tool_output': {'content': [{'type': 'text', 'text': json.dumps({'csv_paths': [str(path)]})}]}}]
    assert module.capture_artifacts(run, calls)[str(path)]['status'] == 'copied'
    assert list(module.referenced_paths({'unrelated_string': str(path)})) == []


def test_capture_preserves_exact_native_cli_spill_from_configured_home(tmp_path, monkeypatch):
    import hashlib
    home = tmp_path / 'isolated-home'
    spill = home / '.claude/projects/session/tool-results/result.txt'
    spill.parent.mkdir(parents=True)
    spill.write_text('{"seeds": [1, 2]}')
    monkeypatch.setattr(module.Path, 'home', lambda: home)
    run = tmp_path / 'attempt'
    run.mkdir()
    output = (
        '<persisted-output>\nOutput too large (117KB). Full output saved to: '
        f'{spill}\n\nPreview (first 2KB):\n{{"seeds": []}}\n</persisted-output>'
    )
    record = module.capture_artifacts(run, [{'tool_output': output}])[str(spill)]
    assert record['status'] == 'copied'
    assert record['original_path'] == str(spill)
    assert Path(record['path']).read_bytes() == spill.read_bytes()
    assert record['sha256'] == hashlib.sha256(spill.read_bytes()).hexdigest()
    assert record['size_bytes'] == spill.stat().st_size


def test_capture_does_not_copy_unrecognized_home_paths_or_scrape_prose(tmp_path, monkeypatch):
    home = tmp_path / 'isolated-home'
    spill = home / '.claude/projects/session/tool-results/private.txt'
    spill.parent.mkdir(parents=True)
    spill.write_text('should not be copied')
    monkeypatch.setattr(module.Path, 'home', lambda: home)
    run = tmp_path / 'attempt'
    run.mkdir()
    ordinary = f'The output was too large; a file might be at {spill}. This is ordinary prose.'
    records = module.capture_artifacts(run, [{'tool_output': ordinary}])
    assert str(spill) not in records
    assert [path.name for path in (run / 'captured_artifacts').iterdir()] == ['manifest.json']


def test_capture_records_missing_native_spill_source(tmp_path, monkeypatch):
    home = tmp_path / 'isolated-home'
    spill = home / '.claude/projects/session/tool-results/gone.txt'
    spill.parent.mkdir(parents=True)
    monkeypatch.setattr(module.Path, 'home', lambda: home)
    run = tmp_path / 'attempt'
    run.mkdir()
    output = (
        'Error: result (54,873 characters across 1,133 lines) exceeds maximum allowed tokens. '
        f'Output has been saved to {spill}.\n'
        'Format: Plain text\n'
        'Use offset and limit parameters to read specific portions of the file, search within it '
        'for specific content, and jq to make structured queries.\n'
        'REQUIREMENTS FOR SUMMARIZATION/ANALYSIS/REVIEW:\n'
        f'- You MUST read the content from the file at {spill} in sequential chunks until 100% of the content has been read.\n'
    )
    record = module.capture_artifacts(run, [{'tool_output': output}])[str(spill)]
    assert record['status'] == 'missing_or_not_regular_file'
