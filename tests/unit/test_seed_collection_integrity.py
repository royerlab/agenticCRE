"""Regression coverage for concurrent seed outputs and terminal result ranking."""
import asyncio
import json
from datetime import datetime
from unittest.mock import AsyncMock

import pytest

from agenticcre.mcp import optimization_server as server
from agenticcre.ism_guard import detect_uncollected_ism


def unpack(result):
    return json.loads(result['content'][0]['text'])


@pytest.fixture(autouse=True)
def isolated_runs(monkeypatch, tmp_path):
    monkeypatch.setattr(server, '_pending_seed_tasks', {})
    monkeypatch.setattr(server, '_pending_seed_meta', {})
    monkeypatch.setenv('AGENTICCRE_SLURM_OUTPUT_DIR', str(tmp_path))
    monkeypatch.delenv('AGENTICCRE_MAX_OPT_INITS', raising=False)


async def collect(results, run_id='test'):
    async def result_task(result):
        if isinstance(result, BaseException):
            raise result
        return result

    tasks = [asyncio.create_task(result_task(result)) for result in results]
    server._pending_seed_tasks[run_id] = tasks
    server._pending_seed_meta[run_id] = {
        'n_seeds': len(tasks),
        'csv_paths': [f'seed_{i}.csv' for i in range(len(tasks))],
    }
    return unpack(await server.decima_optimize_seeds_wait_mcp.handler({'run_id': run_id}))


def good(score=1.0, **kwargs):
    return {'best_sequence': 'ACGT', 'best_score': score, 'objective_mode': 'log_gap', **kwargs}


@pytest.mark.asyncio
@pytest.mark.parametrize('count', [1, 3])
async def test_cancelled_seeds_are_terminal_without_a_winner(count):
    out = await collect([asyncio.CancelledError() for _ in range(count)])
    assert len(out['seeds']) == count
    assert all(seed['status'] == 'cancelled' and seed['error'] for seed in out['seeds'])
    assert out['best_seed'] is None
    assert 'test' not in server._pending_seed_tasks
    # Retrieval succeeded even though the submitted jobs did not. Retrying the
    # collection cannot repair a cancelled job and must not loop forever.
    assert detect_uncollected_ism([
        {'tool_name': 'decima_optimize_seeds', 'tool_output': {'run_id': 'test'}},
        {'tool_name': 'decima_optimize_seeds_wait', 'tool_input': {'run_id': 'test'}, 'tool_output': out},
    ]) == []


@pytest.mark.asyncio
async def test_mixed_success_cancellation_and_exception():
    out = await collect([asyncio.CancelledError(), good(2), RuntimeError('CUDA OOM'), good(1)])
    assert out['best_seed']['seed'] == 1
    assert [seed['status'] for seed in out['seeds']] == ['cancelled', 'completed', 'failed', 'completed']
    assert out['seeds'][2]['error'] == 'CUDA OOM'


@pytest.mark.asyncio
@pytest.mark.parametrize('invalid', [
    None, [], 'not a result', {},
    {'best_sequence': '', 'best_score': 99},
    {'best_sequence': 'ACNT', 'best_score': 99},
    {'best_sequence': 'ACGT'},
    {'best_sequence': 'ACGT', 'best_score': '99'},
    {'best_sequence': 'ACGT', 'best_score': True},
    {'best_sequence': 'ACGT', 'best_score': 10 ** 400},
    good(99, objective_mode=['log_gap']),
    {'best_sequence': 'ACGT', 'best_score': float('nan')},
    {'best_sequence': 'ACGT', 'best_score': float('inf')},
    {'best_sequence': 'ACGT', 'best_score': float('-inf')},
    good(99, status='cancelled'), good(99, status='canceled'),
    good(99, status='failed'), good(99, success=False), good(99, isError=True),
    good(99, error='model failed'),
])
async def test_malformed_or_failed_results_never_win(invalid):
    out = await collect([invalid, good(-5)])
    assert out['best_seed']['seed'] == 1
    assert out['seeds'][0]['error']
    assert out['seeds'][0]['status'] in {'failed', 'cancelled'}
    json.dumps(out, allow_nan=False)


@pytest.mark.asyncio
async def test_null_error_and_legacy_final_score_are_valid():
    out = await collect([good(0, error=None), {'best_sequence': 'acgt', 'final_score': 2, 'objective_mode': 'log_gap'}])
    assert all(seed['status'] == 'completed' for seed in out['seeds'])
    assert out['best_seed']['seed'] == 1


@pytest.mark.asyncio
async def test_different_objectives_keep_separate_valid_winners():
    out = await collect([good(1), good(99, status='cancelled'), good(20, objective_mode='simple')])
    assert out['best_seed'] is None
    assert out['best_seed_per_objective']['log_gap']['seed'] == 0
    assert out['best_seed_per_objective']['simple']['seed'] == 2


@pytest.mark.asyncio
@pytest.mark.parametrize('status', ['running', ' running '])
async def test_nonterminal_partial_design_cannot_win_or_clear_guard(status):
    out = await collect([good(99, status=status), good(1)])
    assert out['best_seed']['seed'] == 1
    assert out['seeds'][0]['status'] == 'running'
    assert 'test' in server._pending_seed_tasks
    assert detect_uncollected_ism([
        {'tool_name': 'decima_optimize_seeds', 'tool_output': {'run_id': 'test'}},
        {'tool_name': 'decima_optimize_seeds_wait', 'tool_input': {'run_id': 'test'}, 'tool_output': out},
    ]) == ['test']


@pytest.mark.asyncio
async def test_cancelling_wait_preserves_observers_and_later_collection():
    gate = asyncio.Event()
    started = asyncio.Event()

    async def worker():
        started.set()
        await gate.wait()
        return good()

    task = asyncio.create_task(worker())
    server._pending_seed_tasks['r'] = [task]
    server._pending_seed_meta['r'] = {'n_seeds': 1, 'csv_paths': ['seed.csv']}
    wait = asyncio.create_task(server.decima_optimize_seeds_wait_mcp.handler({'run_id': 'r'}))
    await started.wait()
    await asyncio.sleep(0)
    wait.cancel()
    with pytest.raises(asyncio.CancelledError):
        await wait
    assert not task.cancelled()
    assert 'r' in server._pending_seed_tasks
    gate.set()
    result = unpack(await server.decima_optimize_seeds_wait_mcp.handler({'run_id': 'r'}))
    assert result['best_seed']['best_sequence'] == 'ACGT'
    assert 'r' not in server._pending_seed_tasks


@pytest.mark.asyncio
async def test_two_waiters_can_collect_without_registry_keyerror():
    task = asyncio.create_task(asyncio.sleep(0, result=good()))
    server._pending_seed_tasks['r'] = [task]
    server._pending_seed_meta['r'] = {'n_seeds': 1, 'csv_paths': ['seed.csv']}
    responses = await asyncio.gather(*[
        server.decima_optimize_seeds_wait_mcp.handler({'run_id': 'r'}) for _ in range(2)
    ])
    assert all(unpack(response)['best_seed']['best_sequence'] == 'ACGT' for response in responses)


@pytest.mark.asyncio
async def test_output_paths_include_run_id_even_in_same_second(monkeypatch):
    class FixedClock:
        @staticmethod
        def now():
            return datetime(2026, 10, 1, 12, 0, 0)

    monkeypatch.setattr(server, 'datetime', FixedClock)
    execute = AsyncMock(return_value=good())
    monkeypatch.setattr(server, 'execute_with_slurm', execute)
    params = {'target_celltype': 'CD4+ T cells', 'seeds': [{}, {}]}
    one = unpack(await server.decima_optimize_seeds_mcp.handler(params))
    two = unpack(await server.decima_optimize_seeds_mcp.handler(params))
    assert one['run_id'] != two['run_id']
    assert set(one['csv_paths']).isdisjoint(two['csv_paths'])
    for result in [one, two]:
        assert all(result['run_id'] in path for path in result['csv_paths'])
        await server.decima_optimize_seeds_wait_mcp.handler({'run_id': result['run_id']})
    assert execute.await_count == 4
    assert params['seeds'] == [{}, {}]


@pytest.mark.asyncio
@pytest.mark.parametrize('alias', ['same', 'relative', 'symlink'])
async def test_duplicate_explicit_paths_rejected_before_any_submission(monkeypatch, tmp_path, alias):
    execute = AsyncMock(return_value=good())
    monkeypatch.setattr(server, 'execute_with_slurm', execute)
    output = tmp_path / 'trajectory.csv'
    other = output
    if alias == 'relative':
        other = tmp_path / 'child' / '..' / output.name
    elif alias == 'symlink':
        other = tmp_path / 'alias.csv'
        other.symlink_to(output)
    with pytest.raises(ValueError, match='distinct'):
        await server.decima_optimize_seeds_mcp.handler({
            'target_celltype': 'myotome',
            'seeds': [{'output_csv': str(output)}, {'output_csv': str(other)}],
        })
    execute.assert_not_called()
    assert server._pending_seed_tasks == {}


@pytest.mark.asyncio
async def test_explicit_path_reserved_until_prior_run_is_collected(monkeypatch, tmp_path):
    execute = AsyncMock(return_value=good())
    monkeypatch.setattr(server, 'execute_with_slurm', execute)
    params = {'target_celltype': 'myotome', 'seeds': [{'output_csv': str(tmp_path / 'chosen.csv')}]}
    first = unpack(await server.decima_optimize_seeds_mcp.handler(params))
    with pytest.raises(ValueError, match='reserved'):
        await server.decima_optimize_seeds_mcp.handler(params)
    await server.decima_optimize_seeds_wait_mcp.handler({'run_id': first['run_id']})
    second = unpack(await server.decima_optimize_seeds_mcp.handler(params))
    await server.decima_optimize_seeds_wait_mcp.handler({'run_id': second['run_id']})
    assert execute.await_count == 2


@pytest.mark.asyncio
@pytest.mark.parametrize('seeds', [[], [{'output_csv': ''}], [{'output_csv': None}]])
async def test_invalid_seed_batch_does_not_start_work(monkeypatch, seeds):
    execute = AsyncMock(return_value=good())
    monkeypatch.setattr(server, 'execute_with_slurm', execute)
    with pytest.raises(ValueError):
        await server.decima_optimize_seeds_mcp.handler({'target_celltype': 'myotome', 'seeds': seeds})
    execute.assert_not_called()


@pytest.mark.asyncio
async def test_submitted_objectives_are_used_when_worker_omits_them(monkeypatch):
    execute = AsyncMock(return_value={'best_sequence': 'ACGT', 'best_score': 2})
    monkeypatch.setattr(server, 'execute_with_slurm', execute)
    submitted = unpack(await server.decima_optimize_seeds_mcp.handler({
        'target_celltype': 'myotome',
        'seeds': [{'objective_mode': 'log_gap'}, {'objective_mode': 'simple'}],
    }))
    out = unpack(await server.decima_optimize_seeds_wait_mcp.handler({'run_id': submitted['run_id']}))
    assert out['best_seed'] is None
    assert set(out['best_seed_per_objective']) == {'log_gap', 'simple'}


@pytest.mark.asyncio
async def test_mismatched_worker_objective_is_not_comparable(monkeypatch):
    execute = AsyncMock(return_value=good(99, objective_mode='simple'))
    monkeypatch.setattr(server, 'execute_with_slurm', execute)
    submitted = unpack(await server.decima_optimize_seeds_mcp.handler({
        'target_celltype': 'myotome', 'seeds': [{}], 'objective_mode': 'log_gap',
    }))
    out = unpack(await server.decima_optimize_seeds_wait_mcp.handler({'run_id': submitted['run_id']}))
    assert out['best_seed'] is None
    assert 'expected' in out['seeds'][0]['error']


@pytest.mark.asyncio
@pytest.mark.parametrize('cap', ['0', '-1'])
async def test_nonpositive_seed_cap_cannot_create_uncollectable_run(monkeypatch, cap):
    execute = AsyncMock(return_value=good())
    monkeypatch.setattr(server, 'execute_with_slurm', execute)
    monkeypatch.setenv('AGENTICCRE_MAX_OPT_INITS', cap)
    with pytest.raises(ValueError, match='at least one seed'):
        await server.decima_optimize_seeds_mcp.handler({'target_celltype': 'myotome', 'seeds': [{}, {}]})
    execute.assert_not_called()
    assert server._pending_seed_tasks == {}


@pytest.fixture(autouse=True)
def _pin_zebrahub_checkpoint(monkeypatch):
    """Pin the CONFIGURED checkpoint so a stage default exists at all.

    These tests need A checkpoint, not a particular one. Without one,
    `default_stage()` returns None and every call below raises
    StageCheckpointUndeterminedError, which is the PR #436 guard working
    correctly on a request that never said which checkpoint it meant. CI
    configures no checkpoint, so this file passed only on a machine that
    happened to have one. Zebrahub is the vocabulary this file's stage
    literals are written in.
    """
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_CHECKPOINT", "zebrahub")
