#!/usr/bin/env python3
"""Build a report-only manuscript bundle from a frozen study and its summary.

The input summary, not this script, reads run artifacts and validates provenance.
This builder makes no scientific or agent calls and never rewrites its inputs.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

STATUSES = {'pass', 'fail', 'unknown'}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def _counts(rows: list[dict]) -> dict[str, int]:
    counted = Counter(row['validation_status'] for row in rows)
    return {status: counted[status] for status in ('pass', 'fail', 'unknown')}


def _money(value: float | None) -> str:
    return 'unknown' if value is None else f'${value:.2f}'


def validate_inputs(summary: dict, study: dict, study_path: Path) -> list[dict]:
    """Refuse stale or incomplete report schemas before drafting prose."""
    if summary.get('schema_version') != 'tool-access-study-summary-v1':
        raise ValueError('Unsupported summary schema')
    if study.get('schema_version') != 'matched-access-study-v1':
        raise ValueError('Unsupported study schema')
    if summary.get('manifest_sha256') != sha256(study_path):
        raise ValueError('Summary was generated from a different frozen study')
    cells = study.get('cells')
    records = summary.get('runs')
    if not isinstance(cells, list) or len(cells) != 24 or not isinstance(records, list) or len(records) != 24:
        raise ValueError('Expected all 24 prespecified cells and run records')
    task_ids = [task.get('task_id', task.get('id')) for task in study.get('tasks', [])]
    if len(task_ids) != 6 or len(set(task_ids)) != 6:
        raise ValueError('Expected six distinct prespecified tasks')
    scheduled = {(cell.get('run_id'), cell.get('task_id'), cell.get('arm'), cell.get('rep'))
                 for cell in cells}
    observed = {(row.get('run_id'), row.get('task_id'), row.get('arm'), row.get('rep'))
                for row in records}
    if len(scheduled) != 24 or len(observed) != 24 or observed != scheduled:
        raise ValueError('Summary run identities differ from frozen schedule')
    if any(row.get('validation_status') not in STATUSES for row in records):
        raise ValueError('Invalid validation status in summary')
    if summary.get('planned_sessions') != 24:
        raise ValueError('Summary denominator differs from frozen schedule')
    expected_attempted = sum(row.get('attempted') is True for row in records)
    expected_attempted += sum(row.get('attempted') is True for row in summary.get('extra_attempt_records', []))
    if summary.get('attempted_sessions') != expected_attempted:
        raise ValueError('Attempt count differs from run records')
    for arm in ('B', 'C'):
        arm_rows = [row for row in records if row['arm'] == arm]
        if len(arm_rows) != 12 or summary.get('by_arm', {}).get(arm, {}).get('validation_counts') != _counts(arm_rows):
            raise ValueError(f'Arm {arm} validation counts differ from per-run records')
    return records


def primary_endpoint_state(row: dict) -> str:
    """A terminal run either delivered a verified artifact or did not."""
    terminal = (row.get('attempted') is True and
                row.get('run_status') not in (None, 'not_started', 'metadata_missing', 'running', 'unknown') and
                isinstance(row.get('final_elapsed_seconds'), (int, float)) and
                row['final_elapsed_seconds'] >= 0)
    if not terminal:
        return 'pending'
    return 'verified' if row['validation_status'] == 'pass' else 'noncompletion'


def paired_task_rows(study: dict, records: list[dict]) -> list[dict]:
    keyed = {(row['task_id'], row['rep'], row['arm']): row for row in records}
    result = []
    for task in study['tasks']:
        task_id = task.get('task_id', task.get('id'))
        b = [keyed[(task_id, rep, 'B')] for rep in (0, 1)]
        c = [keyed[(task_id, rep, 'C')] for rep in (0, 1)]
        categories = Counter()
        primary = Counter()
        for left, right in zip(b, c):
            lp, rp = primary_endpoint_state(left), primary_endpoint_state(right)
            if 'pending' in (lp, rp):
                primary['pending'] += 1
            elif lp == rp == 'verified':
                primary['both_verified'] += 1
            elif lp == rp == 'noncompletion':
                primary['neither'] += 1
            elif lp == 'verified':
                primary['B_only'] += 1
            else:
                primary['C_only'] += 1
            ls, rs = left['validation_status'], right['validation_status']
            if 'unknown' in (ls, rs):
                categories['unresolved'] += 1
            elif ls == rs == 'pass':
                categories['both_pass'] += 1
            elif ls == rs == 'fail':
                categories['both_fail'] += 1
            elif ls == 'pass':
                categories['B_pass_C_fail'] += 1
            else:
                categories['C_pass_B_fail'] += 1
        result.append({
            'task_id': task_id, 'level': task.get('level', 'unknown'),
            'B': _counts(b), 'C': _counts(c),
            'pair_outcomes': {key: categories[key] for key in
                              ('both_pass', 'B_pass_C_fail', 'C_pass_B_fail', 'both_fail', 'unresolved')},
            'primary_endpoint': {
                'B': dict(Counter(primary_endpoint_state(row) for row in b)),
                'C': dict(Counter(primary_endpoint_state(row) for row in c)),
                'pairs': {key: primary[key] for key in
                          ('both_verified', 'B_only', 'C_only', 'neither', 'pending')}},
            'B_known_spend_usd': sum(row['total_cost_usd'] for row in b if row.get('cost_status') == 'known'),
            'C_known_spend_usd': sum(row['total_cost_usd'] for row in c if row.get('cost_status') == 'known'),
            'B_unknown_cost_runs': sum(row.get('cost_status') == 'unknown' for row in b),
            'C_unknown_cost_runs': sum(row.get('cost_status') == 'unknown' for row in c),
            'B_known_forwards': sum(row['oracle_evaluations'] for row in b if row.get('oracle_evaluations') is not None),
            'C_known_forwards': sum(row['oracle_evaluations'] for row in c if row.get('oracle_evaluations') is not None),
            'B_unknown_forwards_runs': sum(row.get('attempted') and row.get('oracle_evaluations') is None for row in b),
            'C_unknown_forwards_runs': sum(row.get('attempted') and row.get('oracle_evaluations') is None for row in c),
        })
    return result


def _table(rows: list[dict]) -> str:
    lines = ['| Task | Level | B pass/fail/unknown | C pass/fail/unknown | Both pass | B only | C only | Both fail | Unresolved |',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for row in rows:
        b, c, p = row['B'], row['C'], row['pair_outcomes']
        lines.append(f"| {row['task_id']} | {row['level']} | "
                     f"{b['pass']}/{b['fail']}/{b['unknown']} | {c['pass']}/{c['fail']}/{c['unknown']} | "
                     f"{p['both_pass']} | {p['B_pass_C_fail']} | {p['C_pass_B_fail']} | "
                     f"{p['both_fail']} | {p['unresolved']} |")
    return '\n'.join(lines)


def _primary_table(rows: list[dict]) -> str:
    lines = ['| Task | B verified/noncompletion/pending | C verified/noncompletion/pending | Both verified | B only | C only | Neither | Pending pair |',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for row in rows:
        p = row['primary_endpoint']
        b, c, pair = p['B'], p['C'], p['pairs']
        lines.append(f"| {row['task_id']} | "
                     f"{b.get('verified', 0)}/{b.get('noncompletion', 0)}/{b.get('pending', 0)} | "
                     f"{c.get('verified', 0)}/{c.get('noncompletion', 0)}/{c.get('pending', 0)} | "
                     f"{pair['both_verified']} | {pair['B_only']} | {pair['C_only']} | "
                     f"{pair['neither']} | {pair['pending']} |")
    return '\n'.join(lines)


def _resource_table(rows: list[dict]) -> str:
    lines = ['| Task | B known spend (unknown runs) | C known spend (unknown runs) | B known forwards (unknown runs) | C known forwards (unknown runs) |',
             '|---|---:|---:|---:|---:|']
    for row in rows:
        lines.append(f"| {row['task_id']} | ${row['B_known_spend_usd']:.2f} ({row['B_unknown_cost_runs']}) | "
                     f"${row['C_known_spend_usd']:.2f} ({row['C_unknown_cost_runs']}) | "
                     f"{row['B_known_forwards']} ({row['B_unknown_forwards_runs']}) | "
                     f"{row['C_known_forwards']} ({row['C_unknown_forwards_runs']}) |")
    return '\n'.join(lines)


def load_infrastructure_designation(path: Path | None) -> dict:
    if path is None:
        return {'designation': 'not_reviewed',
                'reason': 'No controller infrastructure designation was supplied.'}
    value = json.loads(path.read_text())
    if (not isinstance(value, dict) or
        value.get('schema_version') != 'tool-access-infrastructure-designation-v1' or
        value.get('designation') not in
        {'invalid_performance_contrast', 'feasibility_only', 'reviewed_valid'} or
        not isinstance(value.get('reason'), str) or not value['reason'].strip()):
        raise ValueError('Invalid infrastructure designation sidecar')
    return value


def make_bundle(summary: dict, study: dict, study_path: Path,
                controller_continuation_note: str | None = None,
                infrastructure_designation: dict | None = None) -> tuple[str, list[dict]]:
    records = validate_inputs(summary, study, study_path)
    table = paired_task_rows(study, records)
    b = _counts([row for row in records if row['arm'] == 'B'])
    c = _counts([row for row in records if row['arm'] == 'C'])
    pairs = Counter()
    primary_pairs = Counter()
    for row in table:
        pairs.update(row['pair_outcomes'])
        primary_pairs.update(row['primary_endpoint']['pairs'])
    primary_b = Counter(primary_endpoint_state(row) for row in records if row['arm'] == 'B')
    primary_c = Counter(primary_endpoint_state(row) for row in records if row['arm'] == 'C')
    endpoint_verified = primary_b['verified'] + primary_c['verified']
    verdict_passes = b['pass'] + c['pass']
    cost = summary['cost']
    spend = cost.get('known_spend_usd_all_attempts')
    unknown_cost = cost.get('unknown_cost_run_ids_all_attempts', [])
    cpp = cost.get('cost_per_validated_pass_usd_including_failed_spend')
    if endpoint_verified != verdict_passes:
        cost_sentence = ('Verified endpoint and validator-pass counts are not yet reconciled for terminal runs; '
                         'pooled cost per verified completion is unavailable.')
    elif unknown_cost:
        cost_sentence = (f"Known SDK spend was {_money(spend)} across all attempted runs, including failures and "
                         f"unplanned attempts; {len(unknown_cost)} attempted run(s) have unknown cost. "
                         'Total cost per verified completion is therefore unavailable.')
    elif cpp is None:
        cost_sentence = (f"Known SDK spend was {_money(spend)} across all attempted runs, including failures and "
                         'unplanned attempts. Cost per verified completion is undefined because there were no verified completions.')
    else:
        cost_sentence = (f"Known SDK spend was {_money(spend)} across all attempted runs, including failures and "
                         f"unplanned attempts; pooled cost per verified completion was {_money(cpp)}.")
    uptake = summary.get('C_curated_uptake', {})
    if not uptake or sum(uptake.get(key, 0) for key in ('used', 'unused', 'unknown')) != 12:
        raise ValueError('Curated-arm uptake diagnostic is absent or incomplete')
    b_repeats = sum(row['repeated_scientific_call_count'] for row in records
                    if row['arm'] == 'B' and row.get('repeated_scientific_call_count') is not None)
    c_repeats = sum(row['repeated_scientific_call_count'] for row in records
                    if row['arm'] == 'C' and row.get('repeated_scientific_call_count') is not None)
    b_repeat_known = sum(row.get('repeated_scientific_call_count') is not None for row in records if row['arm'] == 'B')
    c_repeat_known = sum(row.get('repeated_scientific_call_count') is not None for row in records if row['arm'] == 'C')
    b_code = sum(row['inline_python_bytes'] for row in records if row['arm'] == 'B' and row.get('inline_python_bytes') is not None)
    c_code = sum(row['inline_python_bytes'] for row in records if row['arm'] == 'C' and row.get('inline_python_bytes') is not None)
    b_code_known = sum(row.get('inline_python_bytes') is not None for row in records if row['arm'] == 'B')
    c_code_known = sum(row.get('inline_python_bytes') is not None for row in records if row['arm'] == 'C')
    sdk_known = sum(row.get('sdk_tool_use_count') is not None for row in records)
    sdk_uses = sum(row['sdk_tool_use_count'] for row in records if row.get('sdk_tool_use_count') is not None)
    sdk_errors = sum(row['sdk_client_tool_error_count'] for row in records
                     if row.get('sdk_client_tool_error_count') is not None)
    sdk_interruptions = sum(row['sdk_client_interruption_count'] for row in records
                            if row.get('sdk_client_interruption_count') is not None)
    handler_known = sum(row.get('tool_call_count') is not None for row in records)
    handler_calls = sum(row['tool_call_count'] for row in records if row.get('tool_call_count') is not None)
    designation = infrastructure_designation or load_infrastructure_designation(None)
    if designation['designation'] == 'reviewed_valid':
        interpretation = ('Controller infrastructure review designated this execution valid for the prespecified '
                          'descriptive comparison. ' + designation['reason'])
    elif designation['designation'] == 'not_reviewed':
        interpretation = ('No controller infrastructure review designation was supplied. These counts are '
                          'descriptive feasibility data and cannot support an arm performance contrast.')
    else:
        interpretation = ('Controller infrastructure designation: ' + designation['designation'].replace('_', ' ') +
                          '. ' + designation['reason'] +
                          ' This execution cannot support an arm performance or curated-access effect claim.')
    first_correct = summary.get('timing', {}).get('first_correct_available_sessions', 0)
    final_time = summary.get('timing', {}).get('final_time_available_sessions', 0)
    model = study.get('model', {})
    limits = study.get('limits', {})
    lines = [
        '# Manuscript draft: matched tool-access study', '',
        '## Interpretation status', '', interpretation, '',
        '## Results', '',
        f"Of 24 prespecified sessions, {summary['attempted_sessions']} were attempted. "
        f"The primary endpoint was verified in {primary_b['verified']}/12 low-level-API sessions "
        f"and {primary_c['verified']}/12 curated-access sessions. Terminal noncompletion occurred in "
        f"{primary_b['noncompletion']}/12 B and {primary_c['noncompletion']}/12 C sessions; "
        f"{primary_b['pending']} B and {primary_c['pending']} C sessions remain pending. "
        'A terminal resource limit or absent artifact is observed endpoint noncompletion, not a biological failure.', '',
        f"Across the 12 matched task–repetition pairs, {primary_pairs['both_verified']} had two verified completions, "
        f"{primary_pairs['B_only']} had B only, {primary_pairs['C_only']} had C only, "
        f"{primary_pairs['neither']} had neither, and {primary_pairs['pending']} remained pending. "
        'The separate validator verdicts were pass/fail/unknown = '
        f"{b['pass']}/{b['fail']}/{b['unknown']} for B and {c['pass']}/{c['fail']}/{c['unknown']} for C. "
        'An unknown scientific or evidence verdict remains unknown even when terminal endpoint noncompletion is observed.', '',
        cost_sentence, '',
        f"The trusted scientific-event log shows curated-tool use in {uptake['used']}/12 C sessions, "
        f"no curated use in {uptake['unused']}/12, and unknown uptake in {uptake['unknown']}/12. "
        f"Exact repeated scientific method/input calls totaled {b_repeats} in {b_repeat_known}/12 B logs "
        f"and {c_repeats} in {c_repeat_known}/12 C logs. Submitted Python code totaled {b_code} bytes "
        f"in {b_code_known}/12 B logs and {c_code} bytes in {c_code_known}/12 C logs. "
        'These diagnostics describe integration behavior and are not independent task successes.', '',
        f"SDK-visible study tool uses totaled {sdk_uses} in {sdk_known}/24 raw message logs; "
        f"controller handler entries totaled {handler_calls} in {handler_known}/24 logs. "
        f"SDK client tool-result errors totaled {sdk_errors}, including {sdk_interruptions} interruption messages. "
        'These client-side errors are distinct from backend scientific errors; attempted tool uses and '
        'backend scientific calls are different units and must not be subtracted as if one-to-one.', '',
        f"Externally timestamped first-correct deliverables were available for {first_correct}/24 sessions; "
        f"final elapsed time was available for {final_time}/24. No human labor or time was measured. "
        'A resource limit or an absent artifact does not establish verified completion.', '',
        '### Primary endpoint by task', '', _primary_table(table), '',
        'Each task had two B/C repetitions. A terminal run with no verified deliverable is noncompletion; '
        'a run still in progress or lacking terminal timing evidence is pending.', '',
        '### Validator verdicts by task', '', _table(table), '',
        'In this secondary table, B only and C only require a pass in one arm and an explicit fail in the other; '
        'any unknown verdict makes the pair unresolved.', '',
        '### Task-level resources', '', _resource_table(table), '',
        'Spend and forwards are observed totals over the two attempts per task and arm. Parentheses count '
        'attempted runs whose corresponding resource measure is unknown; a known subtotal must not be read '
        'as a complete total when that count is nonzero.', '',
        '## Methods', '',
        'Six selected regulatory-genomics tasks comprised two single predictions (S1/S2), two three-candidate '
        'compositions (C1/C2), and two one-round supplied-start optimization workflows (W1/W2). '
        'Each task was run twice per arm in fresh sessions with randomized within-pair arm order. '
        f"The same {model.get('id', 'unspecified model')} agent, scientific checkpoint, 200-bp DNA inputs, "
        'genomic cassette, head order, objective, and task-specific scientific-work cap were fixed across arms. '
        f"Each session allowed at most {limits.get('max_turns', 'unspecified')} agent turns and "
        f"{limits.get('timeout_seconds', 'unspecified')} seconds. "
        'B had sandboxed Python, files and shell plus a shared low-level scientific API. '
        'C had the same access plus curated MCP bindings to the same scientific backend. '
        'This contrast tests the added curated access layer, not bare package installation or MCP transport alone.', '',
        'The primary endpoint was a complete, correct computational deliverable linked to trusted scientific '
        'events and retrievable artifacts within budget. Controller-side validation independently checked '
        'the task identity, DNA, target and stage heads, full prediction vector, arithmetic, workflow lineage, '
        'scientific-work budget and file provenance. A terminal run with no verified artifact is primary-endpoint '
        'noncompletion, even if its validator verdict is unknown. Pass means all required checks passed; fail means a '
        'definite mismatch; unknown means evidence was missing or insufficient. Accurate failure disclosure '
        'does not count as a delivered candidate. For optimization, the selected sequence was independently '
        'rescored; predicted activity was not biological validation.', '',
        'Timing and cost are agent-execution measures. First-correct time is reported only when a hash-verified '
        'timestamped snapshot passed validation; otherwise final elapsed time is a separate field. '
        'SDK cost per verified completion divides all known attempted-run spend, including failed runs, by '
        'verified completions and remains unavailable when any attempted cost is unknown. Queue time, GPU '
        'allocation cost and human integration time are outside this accounting unless separately measured.', '',
        'The task contract required full 304-head prediction vectors in JSON. This representation can favor '
        'in-process array handling through the low-level API over returning large curated tool payloads; '
        'the measured contrast therefore includes representation and integration effects.', '',
        'Controller-only continuation: ' + (controller_continuation_note.strip() if controller_continuation_note
                                        else 'status and scheduling details were not supplied to this report builder; '
                                             'do not infer an agent retry from controller scheduling.') , '',
        'This is a selected six-task mechanistic comparison with two repetitions per arm, not an estimate of '
        'general agent reliability, unrestricted enhancer design, biological efficacy, or human time savings.', '',
    ]
    return '\n'.join(lines), table


def write_bundle(summary_path: Path, study_path: Path, output_dir: Path,
                 controller_continuation_note: str | None = None,
                 infrastructure_sidecar: Path | None = None) -> dict:
    summary = json.loads(summary_path.read_text())
    study = json.loads(study_path.read_text())
    designation = load_infrastructure_designation(infrastructure_sidecar)
    draft, rows = make_bundle(summary, study, study_path, controller_continuation_note,
                              designation)
    output_dir.mkdir(parents=True, exist_ok=False)
    (output_dir / 'results_methods_draft.md').write_text(draft)
    (output_dir / 'paired_task_table.md').write_text(_primary_table(rows) + '\n')
    (output_dir / 'validator_verdict_table.md').write_text(_table(rows) + '\n')
    (output_dir / 'paired_task_table.json').write_text(json.dumps(rows, indent=2) + '\n')
    provenance = {'schema_version': 'tool-access-manuscript-bundle-v1',
                  'summary_sha256': sha256(summary_path), 'study_sha256': sha256(study_path),
                  'source_schema': summary['schema_version'], 'planned_sessions': 24,
                  'controller_continuation_note': controller_continuation_note,
                  'infrastructure_designation': designation,
                  'infrastructure_sidecar_sha256': sha256(infrastructure_sidecar) if infrastructure_sidecar else None,
                  'output_sha256': {name: sha256(output_dir / name) for name in
                                    ('results_methods_draft.md', 'paired_task_table.md',
                                     'validator_verdict_table.md', 'paired_task_table.json')}}
    (output_dir / 'bundle_provenance.json').write_text(json.dumps(provenance, indent=2) + '\n')
    return provenance


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--summary', required=True, type=Path, help='summary.json from summarize_access_study.py')
    parser.add_argument('--study', required=True, type=Path, help='frozen study.json')
    parser.add_argument('--output-dir', required=True, type=Path, help='new immutable bundle directory')
    parser.add_argument('--controller-continuation-note',
                        help='Controller-provided scheduling continuation disclosure; report-only text')
    parser.add_argument('--infrastructure-sidecar', type=Path,
                        help='Controller-provided JSON runtime-audit designation; report-only evidence')
    args = parser.parse_args()
    print(json.dumps(write_bundle(args.summary, args.study, args.output_dir,
                                   args.controller_continuation_note,
                                   args.infrastructure_sidecar), indent=2))


if __name__ == '__main__':
    main()
