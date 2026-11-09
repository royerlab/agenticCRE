#!/usr/bin/env python3
"""Freeze the matched access-layer study before observing agent outcomes."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import random
import shutil
import sys


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(8*1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def prepare(inputs_path, output_root, snapshot, paths_file, cli_path):
    root = Path(output_root).resolve()
    if root.exists():
        raise FileExistsError('Study roots are immutable; choose a new version')
    inputs = json.loads(Path(inputs_path).read_text())
    scripts = Path(__file__).parent
    required = ['run_access_study.py', 'scientific_backend.py', 'sandbox_exec.py',
                'validate_deliverable.py', 'reference_preflight.py', 'prepare_access_study.py',
                'api_smoke.py', 'summarize_access_study.py',
                'submit_access_study.slurm', 'submit_access_preflight.slurm']
    for name in required:
        if not (scripts / name).is_file():
            raise FileNotFoundError(name)
    root.mkdir(parents=True)
    (root/'code').mkdir()
    (root/'slurm').mkdir()
    for name in required:
        shutil.copy2(scripts/name, root/'code'/name)
    shutil.copy2(inputs_path, root/'input_manifest.json')
    rng = random.Random(20261109)
    pairs = [(t['task_id'], rep) for t in inputs['tasks'] for rep in range(2)]
    rng.shuffle(pairs)
    first_arms = ['B']*6 + ['C']*6
    rng.shuffle(first_arms)
    cells = []
    for (task_id, rep), first in zip(pairs, first_arms):
        for arm in (first, 'C' if first == 'B' else 'B'):
            cells.append({'run_id': f'{task_id}_{arm}_rep{rep}', 'task_id': task_id,
                          'arm': arm, 'rep': rep, 'max_budget_usd': 7.0})
    manifest = {
        'schema_version': 'matched-access-study-v1',
        'created_at': datetime.now(timezone.utc).isoformat(),
        'study_root': str(root), 'snapshot_root': str(Path(snapshot).resolve()),
        'paths_file': str(Path(paths_file).resolve()),
        'question': 'Does adding curated domain-specific tool bindings improve correct verifiable completion relative to a low-level Python API to the identical scientific backend?',
        'arms': {'B': 'Sandboxed Python/files/shell plus low-level science_api',
                 'C': 'Same low-level API and execution environment plus curated MCP bindings'},
        'scope': 'Access-layer experiment; not bare native packages, not MCP transport alone, not full workflow/harness comparison',
        'model': {'id': 'claude-opus-4-8', 'effort': 'high',
                  'thinking': {'type': 'adaptive'}, 'cli_path': str(Path(cli_path).resolve())},
        'runtime': {'python': sys.version, 'python_executable': sys.executable,
                    'LD_LIBRARY_PATH': '/home/yang-joon.kim/.conda/envs/gReLu/lib',
                    'installed_packages': sorted({d.metadata['Name']:d.version for d in importlib.metadata.distributions() if d.metadata['Name']}.items()),
                    'claude_agent_sdk': importlib.metadata.version('claude-agent-sdk'),
                    'cli_sha256': digest(cli_path)},
        'limits': {'max_turns': 40, 'timeout_seconds': 1800,
                   'code_timeout_seconds': 1700, 'total_api_budget_usd': 200.0,
                   'cell_reservation_usd': 168.0, 'smoke_reservation_usd': 2.0,
                   'external_reserved_usd': 2.0,
                   'unallocated_api_margin_usd': 30.0,
                   'reference_gpu_wall_hours': 2, 'study_gpu_wall_hours': 6},
        'budget_note': 'SDK cost and max_budget are accounting/stop controls, not a guaranteed provider invoice ceiling; final-call overruns retain the margin. Unknown cost prevents further paid runs. No silent retries.',
        'context': inputs['context'], 'tasks': inputs['tasks'], 'cells': cells,
        'public_input_policy': {'omit': ['target_head_indices','background_head_indices','target_indices','background_indices'],
                                'preserve': 'Natural-language target/stage/objective, literal sequences, common physical context, budgets, deliverable schema'},
        'randomization': {'seed':20261109,'pairs':12,'B_first':6,'C_first':6},
        'primary_endpoint': 'Fraction of frozen sessions producing a complete correct source-linked deliverable within the resource budget',
        'secondary_endpoints': ['time to first correct deliverable if timestamped snapshots are available, otherwise time to final verified deliverable',
                                'total SDK cost / successful deliverables (all failures retained)',
                                'scientific forwards, failed/repeated calls, generated code and provenance completeness'],
        'analysis_limits': ['Six selected tasks and two repetitions per arm; descriptive paired results, not population-level reliability.',
                            'No new human labor/time measurement; code/cost are computational effort measures.',
                            'One-round supplied-start workflows are bounded computation, not unrestricted enhancer design.',
                            'Historical vectors select task difficulty; live native/MCP parity defines new reference results.'],
        'gates': ['GPU reference parity passed', 'OS isolation on allocated node passed',
                  'offline paired runner smoke passed', 'separate API smoke completed',
                  'independent reviewer found no launch blocker'],
        'launch_authorized': False,
    }
    manifest['frozen_files'] = {str(p.relative_to(root)):digest(p) for p in sorted((root/'code').iterdir())}
    manifest['frozen_files']['input_manifest.json']=digest(root/'input_manifest.json')
    manifest['external_files'] = {str(Path(paths_file).resolve()): digest(paths_file),
        str(Path(snapshot).resolve()/'src/agenticcre/tools/zebrafish_decima_tools.py'): inputs['context']['native_kernel_sha256'],
        str(Path(snapshot).resolve()/'src/agenticcre/sdk/tools/decima_tools.py'): digest(Path(snapshot)/'src/agenticcre/sdk/tools/decima_tools.py')}
    for source in sorted((Path(snapshot)/'src').rglob('*.py')):
        manifest['external_files'][str(source.resolve())] = digest(source)
    for rel in ('configs/constructs.yaml','data/minimal_promoters.fa','data/fluorescent_proteins.fa','data/utr_sequences.fa'):
        source = Path(snapshot)/rel
        manifest['external_files'][str(source.resolve())] = digest(source)
    (root/'study.json').write_text(json.dumps(manifest,indent=2)+'\n')
    (root/'study.sha256').write_text(digest(root/'study.json')+'  study.json\n')
    return {'study_root':str(root),'manifest_sha256':digest(root/'study.json'),'cells':len(cells)}


def main():
    p=argparse.ArgumentParser()
    for name in ('inputs','output-root','snapshot','paths-file','cli-path'):
        p.add_argument('--'+name,required=True)
    a=p.parse_args()
    print(json.dumps(prepare(a.inputs,a.output_root,a.snapshot,a.paths_file,a.cli_path),indent=2))

if __name__=='__main__': main()
