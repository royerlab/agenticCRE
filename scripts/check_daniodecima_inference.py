#!/usr/bin/env python3
"""Opt-in pretrained DanioDecima CPU smoke with verified weights and synthetic DNA.

This checks installed production loading/prediction, not biological accuracy or
reference-genome retrieval. Run with the clean environment's Python in isolated
mode. The large 524,288-base model can require substantial CPU RAM.
"""
import argparse
from contextlib import redirect_stdout
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import re
import subprocess
import sys
import tempfile
import time


def file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def verify_checkpoint(path, expected):
    if not re.fullmatch(r'[a-f0-9]{64}', expected):
        raise ValueError('checkpoint SHA256 must contain 64 lowercase hexadecimal characters')
    observed = file_sha256(path)
    if observed != expected:
        raise ValueError(f'Checkpoint SHA256 mismatch: expected {expected}, observed {observed}')
    return observed


def check_predictions(first, repeated, changed, expected_heads):
    vectors = [[float(value) for value in vector] for vector in (first, repeated, changed)]
    if expected_heads <= 0 or any(len(vector) != expected_heads for vector in vectors):
        raise ValueError('Prediction size does not match the expected checkpoint task count')
    if not all(math.isfinite(value) for vector in vectors for value in vector):
        raise ValueError('Predictions contain NaN or infinity')
    if not all(math.isclose(a, b, rel_tol=1e-5, abs_tol=1e-8)
               for a, b in zip(vectors[0], vectors[1])):
        raise ValueError('Repeated CPU prediction is not stable within rtol=1e-5, atol=1e-8')
    delta = max(abs(a - b) for a, b in zip(vectors[0], vectors[2]))
    if delta <= 1e-8:
        raise ValueError('Changing the input produced no measurable prediction change')
    return {'finite_output': True, 'output_shape': [expected_heads],
            'repeatability': True, 'input_sensitivity': True, 'max_abs_change': delta}


def check_target_selection(tool, celltype, timepoint):
    """Verify the requested pilot target through the loaded production task table."""
    target, background = tool.filter_celltypes(celltype, timepoint)
    if target.empty or background.empty:
        raise ValueError('Pilot target and background must both resolve in the loaded checkpoint')
    target_indices = [int(index) for index in target.index]
    background_indices = [int(index) for index in background.index]
    if set(target_indices) & set(background_indices):
        raise ValueError('Pilot target and background overlap')
    return {'celltype': celltype, 'timepoint': timepoint,
            'target_indices': target_indices, 'background_indices': background_indices,
            'task_metadata_sha256': hashlib.sha256(
                tool.task_df.to_json(orient='records').encode('utf-8')).hexdigest()}


def verify_source(source, expected_commit):
    if not re.fullmatch(r'[a-f0-9]{40}', expected_commit):
        raise ValueError('Runtime source commit must be a full lowercase Git SHA')
    prefix = ['git', '-C', str(source)]
    revision = subprocess.check_output(prefix + ['rev-parse', 'HEAD'], text=True).strip()
    if revision != expected_commit:
        raise ValueError(f'Runtime source commit mismatch: {revision}')
    state = subprocess.check_output(
        prefix + ['status', '--porcelain', '--untracked-files=all', '--', '.'], text=True)
    if state.strip():
        raise ValueError('Runtime source contains modified or untracked files')
    ignored = subprocess.check_output(
        prefix + ['ls-files', '--others', '--ignored', '--exclude-standard', '--', '.'],
        text=True).splitlines()
    importable_suffixes = {'.py', '.pyc', '.so', '.pyd'}
    ignored_importables = [
        name for name in ignored
        if Path(name).suffix.lower() in importable_suffixes
        and not (Path(name).suffix.lower() == '.pyc'
                 and '__pycache__' in Path(name).parts)
    ]
    if ignored_importables:
        raise ValueError(
            'Runtime source contains ignored importable code files: '
            + ', '.join(sorted(ignored_importables))
        )
    subprocess.run(prefix + ['ls-files', '--error-unmatch', 'lightning.py', 'decima_model.py', 'loss.py'],
                   check=True, stdout=subprocess.DEVNULL)
    return revision


def run_with_private_pycache(args, execute):
    """Keep Python from reading or writing bytecode inside the runtime source."""
    previous_prefix = sys.pycache_prefix
    with tempfile.TemporaryDirectory(prefix='agenticcre-danio-pycache-') as cache_dir:
        sys.pycache_prefix = cache_dir
        try:
            return execute(args)
        finally:
            sys.pycache_prefix = previous_prefix


def run(args):
    checkpoint = args.checkpoint.resolve(strict=True)
    source = args.source_dir.resolve(strict=True)
    verified = verify_checkpoint(checkpoint, args.checkpoint_sha256)
    revision = verify_source(source, args.source_commit)
    # Configure before importing the installed package's path resolver.
    os.environ['DECIMA_SRC_DIR'] = str(source)
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['WANDB_MODE'] = 'offline'
    import agenticcre
    import torch
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    origin = Path(agenticcre.__file__).resolve()
    if not origin.is_relative_to(Path(sys.prefix).resolve()) or sys.prefix == sys.base_prefix:
        raise ValueError(f'AgenticCRE must be installed inside a separate environment: {origin}')
    torch.set_num_threads(args.threads)
    torch.set_num_interop_threads(1)
    tool = ZebrafishDecimaTools(checkpoint_dir=str(checkpoint.parent), device='cpu')
    # Require the production directory selector to choose the verified file.
    if Path(tool._find_checkpoint_file()).resolve() != checkpoint:
        raise ValueError('Production checkpoint selection chose a different file')
    context = ''.join(random.Random(1729).choices('ACGT', k=tool.window_size))
    # This is an explicit deterministic input fixture, not a genomic-reference
    # download. The production scaffold, encoding, loader and forward run intact.
    tool.full_sequence = context
    first_input, changed_input = 'ACGT' * 50, 'G' * 200
    first = tool.predict_activity(first_input)
    repeated = tool.predict_activity(first_input)
    changed = tool.predict_activity(changed_input)
    if any(vector.ndim != 1 for vector in (first, repeated, changed)):
        raise ValueError('Prediction must be a one-dimensional task vector')
    if len(tool.task_df) != args.expected_heads:
        raise ValueError(f'Checkpoint contains {len(tool.task_df)} tasks, expected {args.expected_heads}')
    checks = check_predictions(first, repeated, changed, args.expected_heads)
    target_resolution = None
    if args.target_celltype is not None:
        target_resolution = check_target_selection(tool, args.target_celltype, args.timepoint)
    if tool.oracle_calls != 3:
        raise ValueError('Expected exactly three production prediction calls')
    return {
        'status': 'passed', 'scope': 'pretrained_inference', 'scientific_validation': 'not_assessed',
        'package_origin': str(origin), 'python': platform.python_version(),
        'platform': platform.platform(), 'architecture': platform.machine(), 'device': 'cpu',
        'torch': torch.__version__, 'source_commit': revision,
        'checkpoint_sha256': verified, 'checkpoint': checkpoint.name,
        'input_type': 'deterministic synthetic DNA in a 524288-base context',
        'input_sha256': hashlib.sha256((context + first_input + changed_input).encode('ascii')).hexdigest(),
        'context_seed': 1729, 'context_length': len(context), 'threads': args.threads,
        'expected_heads': args.expected_heads, 'source_clean': True,
        'checks': checks, 'oracle_calls': tool.oracle_calls,
        'target_resolution': target_resolution,
        'predictions': {'first': first.tolist(), 'repeat': repeated.tolist(), 'changed': changed.tolist()},
        'limits': ['Reference-genome retrieval and biological accuracy were not tested.',
                   'Checkpoint acquisition is staged; inspect its separate provenance record.'],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkpoint', type=Path, required=True)
    parser.add_argument('--checkpoint-sha256', required=True)
    parser.add_argument('--source-dir', type=Path, required=True)
    parser.add_argument('--source-commit', required=True)
    parser.add_argument('--expected-heads', type=int, default=304)
    parser.add_argument('--threads', type=int, default=4)
    parser.add_argument('--target-celltype', help='Optional pilot target to resolve against the loaded tasks')
    parser.add_argument('--timepoint', help='Required with --target-celltype')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    if bool(args.target_celltype) != bool(args.timepoint):
        parser.error('--target-celltype and --timepoint must be supplied together')
    if args.threads < 1 or args.expected_heads < 1:
        parser.error('threads and expected-heads must be positive')
    started = time.monotonic()
    try:
        with redirect_stdout(sys.stderr):
            result = run_with_private_pycache(args, run)
    except Exception as exc:
        result = {'status': 'failed', 'scope': 'pretrained_inference',
                  'scientific_validation': 'not_assessed', 'error': f'{type(exc).__name__}: {exc}'}
    result['elapsed_seconds'] = time.monotonic() - started
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps(result, allow_nan=False))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
