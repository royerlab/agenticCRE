#!/usr/bin/env python3
"""Build a compact evidence report from the completed offline audits."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import html
import json
from pathlib import Path


def table(headers, rows):
    esc = lambda x: html.escape(str(x))
    return '<table><thead><tr>' + ''.join('<th>' + esc(h) + '</th>' for h in headers) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join('<td>' + esc(c) + '</td>' for c in row) + '</tr>' for row in rows) + '</tbody></table>'


def build(root: Path):
    names = ['run4b_inventory.json', 'run4b_calls.json', 'pilot_calls.json', 'pilot_artifacts.json', 'pilot_prediction_arithmetic.json', 'minimal_comparison_protocol.json']
    data = {name: json.loads((root / name).read_text()) for name in names}
    inv, events, calls, artifacts, vectors, protocol = (data[n] for n in names)
    if len(calls['runs']) != 18 or artifacts['run_count'] != 18 or vectors['run_count'] != 18:
        raise ValueError('Incomplete accepted pilot cohort')
    if inv['human_cohort']['task_count'] != 34 or not inv['human_cohort']['portal_membership_exact']:
        raise ValueError('Human cohort has not been reconciled')
    check_counts = {key: dict(Counter(r['checks'][key]['status'] for r in artifacts['runs'])) for key in artifacts['runs'][0]['checks']}
    arms = {}
    for arm in ('on', 'off'):
        rows = [r for r in calls['runs'] if r['arm'] == arm]
        if len(rows) != 9:
            raise ValueError('Incomplete arm')
        costs = [r['sdk_effort']['total_cost_usd'] for r in rows]
        arms[arm] = {'n': len(rows), 'sdk_cost_usd': sum(costs) if all(c is not None for c in costs) else None,
                     'science': dict(sum((Counter({k: r['operational_call_outcomes']['science'][k] for k in ['success', 'failure', 'pending']}) for r in rows), Counter())),
                     'infrastructure_calls': sum(r['operational_call_outcomes']['infrastructure']['total'] for r in rows),
                     'published_normalization_matches': sum(r['published_evaluation_check']['tool_summary_matches'] is True for r in rows)}
    result = {'schema_version': 'tool-access-evidence-summary-v1', 'date': '2026-11-08',
              'scope': 'Offline retrospective evidence; no new agent benchmark or scientific inference runs',
              'run4b': inv['summary'], 'run4b_event_audit': events['summary'],
              'accepted_pilot': {'runs': 18, 'arms': arms, 'artifact_checks': check_counts,
                                 'prediction_vectors': vectors['prediction_vector_calls'],
                                 'arithmetic_states': vectors['arithmetic_states'],
                                 'target_partition_states': vectors['target_partition_states']},
              'prospective': protocol['minimum_schedule'],
              'new_benchmark_api_requests': 0, 'new_gpu_jobs': 0,
              'cost_scope': 'Offline scripts make no API/model calls. This excludes the cost of this interactive Codex session and assisting agents; their charges were not available to these scripts.',
              'input_sha256': {n: hashlib.sha256((root / n).read_bytes()).hexdigest() for n in names}}
    scripts = Path(__file__).resolve().parent
    result['evaluator_sha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(scripts.glob('*.py'))}
    (root / 'summary.json').write_text(json.dumps(result, indent=2) + '\n')
    with (root / 'pilot_per_run.csv').open('w', newline='') as stream:
        fields = ['task_id', 'arm', 'replicate', 'sequence_sha256'] + list(check_counts)
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        for row in artifacts['runs']:
            task, arm, rep, _ = Path(row['run_dir']).parts[-4:]
            writer.writerow(dict(task_id=task, arm=arm, replicate=rep, sequence_sha256=row['primary_sequence_sha256'],
                                 **{k: v['status'] for k, v in row['checks'].items()}))
    nvec = vectors['prediction_vector_calls']
    manuscript = (
        'To assess whether execution records supported retrospective inspection, we audited the archived '
        'CRE-DesignBench cohort and a separate 18-run harness pilot without rerunning the scientific models. '
        'All 34 expert-reviewed task timelines could be uniquely matched to archived execution sessions. '
        'Thirty-three had native structured outputs; one verdict had been recovered after execution. '
        f'In the separate pilot, global summary statistics were consistent with all {nvec} archived prediction vectors. '
        'Exact same-run target and stage filter outputs permitted independent reconstruction of target/background '
        'aggregates for only three of those prediction calls. Primary final-answer sequences could be linked directly '
        'to optimizer returns in 17 of 18 runs; the remaining case was unresolved by this check. '
        'Eight runs contained a disagreement between the primary final-answer sequence and the structured sequence field. '
        'These checks establish inspectability and selected computational consistency, while identifying limitations '
        'in artifact reconciliation. They do not measure biological efficacy or establish an effort advantage over direct package access.'
    )
    (root / 'manuscript_results.tex').write_text('% Retrospective audit; do not describe as a prospective tooling comparison.\n' + manuscript + '\n')
    prospective = (
        'The remaining causal experiment is six prespecified tasks, two access conditions and two repetitions '
        '(24 sessions): two prediction tasks, two candidate-ranking tasks and two bounded supplied-start '
        'optimization/rescoring workflows. B uses native packages and scientific kernels; C has the same capabilities '
        'plus curated interfaces. Both use the same backbone, scientific context, objectives, data, resource caps '
        'and ordinary code/file tools. Curated high-level bindings must be excluded from B to prevent contamination. '
        'The primary endpoint is a correct, retrievable computational deliverable within budget. Measure agent '
        'time/cost to that endpoint, including failures; keep tool-call counts diagnostic. This tests agent integration '
        'and execution effort, not human time saved or unconstrained scientific planning.'
    )
    checks_table = table(['Pilot check', 'Pass', 'Fail', 'Unknown'], [[k, v.get('pass', 0), v.get('fail', 0), v.get('unknown', 0)] for k, v in check_counts.items()])
    cost_table = table(['Accepted pilot arm', 'Runs', 'SDK USD', 'Science success / failure / pending', 'Coordination/infrastructure calls'],
        [[arm.upper(), r['n'], f"{r['sdk_cost_usd']:.2f}", f"{r['science']['success']} / {r['science']['failure']} / {r['science']['pending']}", r['infrastructure_calls']] for arm, r in arms.items()])
    package_table = table(['Evidence needed', 'Minimum work', 'Status'], [
        ['Scientific decision quality', 'Existing five-expert, 34-trace evaluation; preserve original rubric and denominators', 'Completed previously'],
        ['Inspectable computational work', 'Audit original traces plus direct artifact/numeric checks on existing pilot', 'Completed here; limitations below'],
        ['Less agent integration effort', 'Matched native-API versus curated-interface comparison, six tasks × two arms × two repetitions', 'Draft protocol; not launched'],
    ])
    source_links = '<ul>' + ''.join(f'<li><a href="{html.escape(n)}">{html.escape(n)}</a></li>' for n in ['summary.json', 'pilot_per_run.csv', 'manuscript_results.tex'] + names) + '</ul>'
    doc = '<!doctype html><html lang="en"><meta charset="utf-8"><title>Minimal evidence for agenticCRE tooling claims</title><style>body{max-width:1040px;margin:42px auto;padding:0 24px;font:17px/1.5 system-ui;color:#182334}table{border-collapse:collapse;width:100%;font-size:14px}td,th{border:1px solid #ccd3dd;padding:9px;text-align:left}th{background:#eaf0f6}h1{font-size:28px}h2{margin-top:32px;font-size:21px}.note{border-left:4px solid #ad7130;padding-left:14px}a{color:#1263a3}</style><body>'
    doc += '<h1>Minimal evidence for the agenticCRE tooling claim</h1><p>8 November 2026 · Retrospective audits completed; prospective comparison proposed.</p>'
    doc += '<p><strong>Two additions are sufficient to target the claim:</strong> objective audit of existing artifacts, and a small matched access comparison. The human panel already addresses decision quality; no new expert recruitment is required for these computational endpoints.</p>' + package_table
    doc += '<h2>What the existing records establish</h2><p>' + html.escape(manuscript) + '</p>'
    doc += '<p>The run4b inventory retains all 37 attempted task identities, including X4/X5/Z5 outside the human cohort. It finds 41 runlog rows, 38 current sessions and 84 superseded containers. These are archival structures, not counts of independent successful attempts. Retries and recovery must be reconciled before claiming first-attempt reliability.</p>'
    doc += '<p>The 34 matched session event streams contain 4,331 normalized calls and 28 explicit failures. They contain no result bodies, so the other calls remain indeterminate in that event-only audit. Full arguments/returns are available separately in canonical trace records; a complete outcome audit would require their careful linkage. Do not report 0 successes as an execution result, or convert a non-error end event into scientific success.</p>'
    doc += checks_table + '<p class="note">The sequence-field disagreements concern two saved representations of the same run; they do not by themselves establish a fabricated sequence or an invalid prediction. Empty capture manifests (17 cases) are unknown, not proof that no files exist. Optimizer CSV paths were separately checked: one run references two absent files. Direct optimizer linkage and rescoring are distinct checks and have different unresolved runs.</p>'
    doc += '<h2>Costs and tool diagnostics</h2>' + cost_table
    doc += '<p>The accepted 18-run pilot cost $211.10 in SDK-reported charges (total computed before rounding arm totals). These are existing runs, not new expenditure. SDK totals are not reconciled invoices and exclude engineering pilots and separate evaluator/orchestrator costs. Both arms already had curated tools, so their cost difference cannot establish tooling benefit. This audit made zero new benchmark API requests and submitted zero GPU jobs; interactive Codex/assistant charges are not included.</p>'
    doc += '<h2>The smallest remaining comparison</h2><p>' + html.escape(prospective) + '</p>'
    doc += '<p>The draft proposes API ceilings of $5 for each prediction/ranking session and $15 for each bounded workflow session: at most $200 across 24 sessions under those caps. This is a proposed cap, not a cost forecast. Scientific work caps still need a reference dry run. Fixtures, independent validators, exact runtime/model versions and the paired runner must be frozen before execution. A supplied-start workflow tests execution and integration; existing human assessments address broader decision quality on different outputs.</p>'
    doc += '<p>Use scripted reference values and artifact checks, with no answer-key feedback to tested agents. Keep historical checkpoints/cassettes in an isolated snapshot if re-execution is needed. Log-only audits require no rollback. Exact sequence, target, stage and cassette identities still matter for matching reported values to their evidence.</p>'
    doc += '<h2>Manuscript wording</h2><p><strong>Supported now:</strong> “agenticCRE exposes established regulatory-genomics capabilities through natural-language interaction and retains execution records that support retrospective inspection.” Quantify the scope and report the limitations above. The completed expert evaluation supplies separate evidence on decision quality.</p>'
    doc += '<p><strong>If the paired study is positive:</strong> “On six prespecified tasks, curated interfaces [increased verifiable completion / reduced measured agent integration effort] relative to direct package/API access.” Insert the actual paired counts and cost/time differences. Use “reliably” only with an explicit task scope and observed failure rate; 24 sessions across six selected tasks cannot establish general reliability. No human-time-saving claim follows without a human usability comparison.</p>'
    doc += '<p>This contrast follows the general same-backbone, reference-validated access comparison used by <a href="https://pmc.ncbi.nlm.nih.gov/articles/PMC13716825/">Paper2Agent</a>. Here the proposed study isolates curated scientific access while leaving specialist delegation unchanged.</p>'
    doc += '<h2>Remaining work and reproducibility</h2><ol><li>Reconcile the primary-sequence export contract in the next experimental version, preserving original artifacts and verdicts.</li><li>Freeze six inputs and native/MCP reference parity; validate deliberately wrong sequence, context, ranking and missing-artifact cases.</li><li>Run the 24 matched sessions and score every scheduled attempt, including failures.</li><li>Report task-level paired results and retain provenance; deposit shareable raw artifacts before claiming public reproducibility.</li></ol>'
    doc += '<p>The separate fixed-harness replay/repeatability study is coordinated through reproducibility_coordination.json. It does not replace the tooling comparison; cached observations measure conditional reasoning, not live end-to-end execution. No benchmark runs were launched in this session.</p>'
    doc += '<p>Machine-readable outputs carry source hashes. Regeneration requires the local archives and private cohort-membership source; this checkout alone does not contain all raw traces. No private reviewer marks or identities were exported.</p>' + source_links + '</body></html>'
    (root / 'report.html').write_text(doc)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report-dir', type=Path, required=True)
    args = parser.parse_args()
    result = build(args.report_dir)
    print(json.dumps({'report': str(args.report_dir / 'report.html'), 'pilot_artifact_checks': result['accepted_pilot']['artifact_checks']}, indent=2))


if __name__ == '__main__':
    main()
