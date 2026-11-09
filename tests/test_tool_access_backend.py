import importlib.util
from pathlib import Path

p = Path(__file__).parents[1] / 'scripts/tool-access-evaluation/scientific_backend.py'
spec = importlib.util.spec_from_file_location('scientific_backend_tests', p)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def backend(tmp_path):
    b = mod.ScientificBackend(tmp_path, tmp_path / 'paths.yaml')
    b.task = {'context_id': 'frozen-context', 'level': 'bounded_optimization_workflow'}
    b.log_dir = tmp_path
    b.oracle_cap = 2
    return b


def test_raw_rpc_cannot_call_curated_binding(tmp_path):
    b = backend(tmp_path)
    result = b.call('decima_predict', {'sequence': 'A' * 200}, access='native')
    assert 'error' in result
    assert b.oracle_evaluations == 0
    assert b.events[0]['status'] == 'error'


def test_scientific_failure_still_consumes_actual_attempted_forwards(tmp_path):
    b = backend(tmp_path)
    def failing(method, args):
        b._charge(2)
        raise RuntimeError('model error after attempted work')
    b._native = failing
    assert 'error' in b.call('predict', {'sequence': 'A' * 200})
    assert b.events[0]['oracle_evaluations'] == 2
    result = b.call('predict', {'sequence': 'C' * 200})
    assert result['error']['type'] == 'ScientificBudgetExceeded'
    assert b.oracle_evaluations == 2


def test_returned_error_and_nonfinite_data_never_become_success(tmp_path):
    b = backend(tmp_path)
    b._native = lambda method, args: {'error': 'unresolved target'}
    assert 'error' in b.call('predict', {})
    b._native = lambda method, args: {'predictions': [float('nan')]}
    assert 'error' in b.call('predict', {})
    assert all(e['status'] == 'error' for e in b.events)


def test_wrong_objective_is_not_silently_replaced(tmp_path):
    b = backend(tmp_path)
    args = dict(start_sequence='A' * 200, target_celltype='myotome', timepoint='24hpf',
                objective_mode='unrecognized', max_iterations=1)
    result = b.call('optimize', args)
    assert 'error' in result
    assert b.events[0]['input']['objective_mode'] == 'unrecognized'
    assert b.oracle_evaluations == 0


def test_non_workflow_cannot_spend_optimization_compute(tmp_path):
    b = backend(tmp_path)
    b.task['level'] = 'single_operation'
    args = dict(start_sequence='A' * 200, target_celltype='myotome', timepoint='24hpf',
                objective_mode='target_only', max_iterations=1)
    assert 'error' in b.call('optimize', args)
    assert b.oracle_evaluations == 0


def test_forward_is_blocked_after_wall_limit_or_cancellation(tmp_path):
    b = backend(tmp_path)
    b.deadline = 0
    b._native = lambda method, args: b._charge(1)
    assert b.call('predict', {})['error']['type'] == 'ScientificBudgetExceeded'
    assert b.oracle_evaluations == 0
    b.deadline = None
    b.cancelled = True
    assert b.call('predict', {})['error']['type'] == 'ScientificBudgetExceeded'
    assert b.oracle_evaluations == 0


def test_native_exposes_existing_target_resolution_without_forwards(tmp_path):
    b = backend(tmp_path)
    class Row:
        def to_dict(self):
            return {'celltype': 'notochord', 'timepoint': '16hpf'}
    class Frame:
        def __init__(self, indices): self.indices = indices
        def iterrows(self): return [(i, Row()) for i in self.indices]
    class Kernel:
        def filter_celltypes(self, target_celltype, timepoint):
            return Frame([75]), Frame([60, 61])
    b.kernel = Kernel()
    response = b.call('filter_celltypes', {'target_celltype': 'notochord', 'timepoint': '16hpf'})
    assert response['targets'][0]['index'] == 75
    assert [row['index'] for row in response['background']] == [60, 61]
    assert b.oracle_evaluations == 0
