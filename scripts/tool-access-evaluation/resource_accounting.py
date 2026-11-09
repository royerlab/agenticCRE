#!/usr/bin/env python3
"""Reconcile SDK costs and SLURM allocation time from saved evidence only."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path


def elapsed_seconds(value: str) -> float | None:
    if not value or value in {'Unknown', 'INVALID', 'N/A'}:
        return None
    days, clock = value.split('-', 1) if '-' in value else ('0', value)
    parts = clock.split(':')
    if len(parts) == 3:
        hours, minutes, seconds = parts
    elif len(parts) == 2:
        hours, minutes, seconds = '0', *parts
    else:
        raise ValueError(f'Invalid SLURM duration: {value}')
    return int(days) * 86400 + int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def allocation_rows(raw: str, roles: dict[str, str]) -> list[dict]:
    """Count top-level allocations once; retain steps only as supporting records."""
    records = list(csv.DictReader(io.StringIO(raw), delimiter='|'))
    jobs = []
    for job_id, role in roles.items():
        matching = [row for row in records if row.get('JobID') == job_id]
        if len(matching) != 1:
            raise ValueError(f'Expected exactly one allocation row for {job_id}')
        row = matching[0]
        tres = dict(part.split('=', 1) for part in row.get('AllocTRES', '').split(',') if '=' in part)
        seconds = elapsed_seconds(row.get('Elapsed', ''))
        gpus = int(tres['gres/gpu']) if 'gres/gpu' in tres else None
        cpus = int(tres['cpu']) if 'cpu' in tres else None
        terminal = row.get('State', '').split(' ', 1)[0].rstrip('+') in {'COMPLETED', 'FAILED', 'TIMEOUT', 'CANCELLED', 'OUT_OF_MEMORY', 'NODE_FAIL'}
        jobs.append({
            'job_id': job_id, 'role': role, 'state': row.get('State'), 'terminal': terminal,
            'elapsed_seconds': seconds, 'allocated_gpus': gpus, 'allocated_cpus': cpus,
            'allocated_memory': tres.get('mem'),
            'gpu_reservation_hours': seconds * gpus / 3600 if seconds is not None and gpus is not None else None,
            'cpu_reservation_hours': seconds * cpus / 3600 if seconds is not None and cpus is not None else None,
            'allocation_record': row,
            'step_records': [r for r in records if r.get('JobID', '').startswith(job_id + '.')],
        })
    return jobs


def reconcile(summary: dict, smoke: dict, sacct: str, roles: dict[str, str]) -> dict:
    jobs = allocation_rows(sacct, roles)
    study_cost = summary['cost']['known_spend_usd_all_attempts']
    smoke_cost = smoke['known_api_cost_usd']
    unknown = summary['cost']['unknown_cost_run_ids_all_attempts']
    complete = not unknown and smoke.get('cost_complete') is True
    attempted = summary['attempted_sessions']
    return {
        'schema_version': 'tool-access-resource-accounting-v1',
        'api_cost': {
            'basis': 'SDK terminal cost records; not reconciled against provider invoices',
            'study_known_usd': study_cost, 'study_attempted_sessions': attempted,
            'study_planned_sessions': summary['planned_sessions'],
            'study_unknown_cost_run_ids': unknown,
            'successful_api_smoke_usd': smoke_cost,
            'known_total_study_plus_successful_smoke_usd': study_cost + smoke_cost,
            'cost_complete_for_recorded_attempts': complete,
            'cohort_complete': attempted == summary['planned_sessions'] and complete,
            'excluded': ['Interactive development, orchestration, and review-agent API charges are unavailable.',
                         'Historical harness pilot and separate reproducibility cohorts are reported separately.',
                         'Rejected API smoke attempts have separate zero-cost terminal reconciliation receipts.'],
            'by_arm': {arm: {
                'known_usd': values['known_cost_usd'],
                'verified_deliverables': values['validation_counts']['pass'],
                'usd_per_verified_deliverable_including_unsuccessful_spend':
                    values['known_cost_usd'] / values['validation_counts']['pass']
                    if values['validation_counts']['pass'] and not values['unknown_cost_run_ids'] else None,
            } for arm, values in summary['by_arm'].items()},
        },
        'slurm': {
            'jobs': jobs,
            'total_gpu_reservation_hours': sum(j['gpu_reservation_hours'] for j in jobs)
                if all(j['gpu_reservation_hours'] is not None for j in jobs) else None,
            'final': all(j['terminal'] for j in jobs),
            'by_role_gpu_reservation_hours': {role:
                sum(j['gpu_reservation_hours'] for j in jobs if j['role'] == role)
                if all(j['gpu_reservation_hours'] is not None for j in jobs if j['role'] == role) else None
                for role in sorted(set(roles.values()))},
            'interpretation': 'GPU allocation wall time includes initialization, API waits, and scientific computation. It is not active GPU utilization or a monetary compute charge.',
            'gpu_utilization': 'not recorded',
            'scheduler_timestamp_timezone': 'cluster local time; retained verbatim, not labeled UTC',
            'api_smoke_gpu_use': 'none; API smoke used no scientific inference or GPU allocation',
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study-summary', type=Path, required=True)
    parser.add_argument('--smoke-report', type=Path, required=True)
    parser.add_argument('--sacct-file', type=Path, required=True)
    parser.add_argument('--job-roles', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    report = reconcile(json.loads(args.study_summary.read_text()), json.loads(args.smoke_report.read_text()),
                       args.sacct_file.read_text(), json.loads(args.job_roles.read_text()))
    report['source_sha256'] = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in
        (args.study_summary, args.smoke_report, args.sacct_file, args.job_roles, Path(__file__))}
    args.output_dir.mkdir(parents=True, exist_ok=False)
    (args.output_dir / 'resource_accounting.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print(json.dumps(report['api_cost'], indent=2))


if __name__ == '__main__':
    main()
