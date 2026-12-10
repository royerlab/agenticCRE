import importlib.util
from pathlib import Path


path = Path(__file__).resolve().parents[1] / 'scripts/tool-access-evaluation/resource_accounting.py'
spec = importlib.util.spec_from_file_location('tool_access_resources', path)
resources = importlib.util.module_from_spec(spec)
spec.loader.exec_module(resources)


def test_slurm_counts_allocation_once_not_batch_and_extern():
    raw = ('JobID|State|Elapsed|AllocTRES\n'
           '10|COMPLETED|01:30:00|cpu=8,gres/gpu=1,mem=96G\n'
           '10.batch|COMPLETED|01:30:00|cpu=8,gres/gpu=1\n'
           '10.extern|COMPLETED|01:30:00|cpu=8,gres/gpu=1\n')
    jobs = resources.allocation_rows(raw, {'10': 'study'})
    assert len(jobs) == 1 and len(jobs[0]['step_records']) == 2
    assert jobs[0]['gpu_reservation_hours'] == 1.5
    assert jobs[0]['cpu_reservation_hours'] == 12
    assert resources.elapsed_seconds('1-02:03:04.5') == 93784.5
    cancelled = resources.allocation_rows(raw.replace('COMPLETED', 'CANCELLED by 1000'), {'10': 'study'})
    assert cancelled[0]['terminal'] is True


def test_unknown_cost_and_no_correct_result_do_not_produce_cost_benefit():
    summary = {'cost': {'known_spend_usd_all_attempts': 2, 'unknown_cost_run_ids_all_attempts': ['C1']},
               'attempted_sessions': 24, 'planned_sessions': 24,
               'by_arm': {'B': {'known_cost_usd': 2, 'validation_counts': {'pass': 0}, 'unknown_cost_run_ids': []},
                          'C': {'known_cost_usd': 0, 'validation_counts': {'pass': 1}, 'unknown_cost_run_ids': ['C1']}}}
    smoke = {'known_api_cost_usd': .03, 'cost_complete': True}
    report = resources.reconcile(summary, smoke,
        'JobID|State|Elapsed|AllocTRES\n10|RUNNING|00:30:00|cpu=8,gres/gpu=1\n', {'10': 'study'})
    assert report['api_cost']['cohort_complete'] is False
    assert report['slurm']['final'] is False
    assert all(x['usd_per_verified_deliverable_including_unsuccessful_spend'] is None
               for x in report['api_cost']['by_arm'].values())
