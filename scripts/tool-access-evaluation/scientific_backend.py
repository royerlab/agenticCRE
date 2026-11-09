#!/usr/bin/env python3
"""Controller-owned scientific backend for matched access-layer experiments.

Agent Python sees only a small RPC client. Model weights, curated bindings,
reference answers and authoritative event logs stay outside its filesystem.
No scientific imports or model execution occur until initialize() is called.
"""
from __future__ import annotations

from contextlib import redirect_stdout, redirect_stderr
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import sys
import threading
import time
import uuid


class ScientificBudgetExceeded(RuntimeError):
    pass


def serializable(value):
    if isinstance(value, dict):
        return {str(k): serializable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializable(v) for v in value]
    if hasattr(value, 'to_dict'):
        return serializable(value.to_dict('records'))
    if hasattr(value, 'tolist'):
        return serializable(value.tolist())
    if hasattr(value, 'item'):
        return serializable(value.item())
    if isinstance(value, Path):
        return str(value)
    return value


class ScientificBackend:
    """One frozen scientific implementation, with per-attempt work accounting."""
    native_methods = {'metadata', 'filter_celltypes', 'predict', 'optimize'}
    curated_methods = {'decima_filter_tasks', 'decima_predict', 'decima_optimize'}

    def __init__(self, snapshot: Path, paths_file: Path, *, max_rounds=1):
        self.snapshot = Path(snapshot).resolve()
        self.paths_file = Path(paths_file).resolve()
        self.max_rounds = max_rounds
        self.module = self.kernel = self.scaffold = None
        self.task = None
        self.events = []
        self.oracle_evaluations = 0
        self.oracle_cap = 0
        self.log_dir = None
        self.lock = threading.Lock()
        self.initialization = None
        self.deadline = None
        self.cancelled = False

    def initialize(self):
        """Call on an allocated GPU; explicit context must be pinned by caller."""
        started = time.monotonic()
        os.environ['AGENTICCRE_PATHS_FILE'] = str(self.paths_file)
        os.environ['AGENTICCRE_REPO_ROOT'] = str(self.snapshot)
        os.environ['AGENTICCRE_EXECUTION_MODE'] = 'local'
        os.environ['AGENTICCRE_MAX_OPT_ITERS'] = str(self.max_rounds)
        src = str(self.snapshot / 'src')
        if 'agenticcre' in sys.modules:
            actual = Path(sys.modules['agenticcre'].__file__).resolve()
            if self.snapshot not in actual.parents:
                raise RuntimeError('Another agenticcre version was imported before frozen backend initialization')
        sys.path.insert(0, src)
        from agenticcre.sdk.tools import decima_tools
        from agenticcre.construct import build_scaffold
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError('Scientific reference/live execution requires an allocated CUDA GPU')
        self.module = decima_tools
        self.kernel = decima_tools.get_tools_instance(insertion_site='pIGLET14a', device='cuda')
        self.scaffold = build_scaffold()
        self.kernel._load_model()
        self.kernel._get_full_sequence()
        self.kernel.minimal_promoter_seq = self.scaffold.minimal_promoter_seq
        self.heads = serializable(self.kernel.task_df.reset_index(drop=True).to_dict('records'))
        self._original_predict = self.kernel.predict_activity
        self._original_batch = self.kernel.predict_activity_batch

        def counted_predict(*args, **kwargs):
            self._charge(1)
            return self._original_predict(*args, **kwargs)

        def counted_batch(*args, **kwargs):
            sequences = args[0] if args else kwargs.get('element_sequences')
            if sequences is None:
                raise ValueError('Cannot account for batch prediction without sequence inputs')
            self._charge(len(sequences))
            return self._original_batch(*args, **kwargs)

        self.kernel.predict_activity = counted_predict
        self.kernel.predict_activity_batch = counted_batch
        self.initialization = {'seconds': time.monotonic() - started,
                               'device': str(self.kernel.device), 'head_count': len(self.heads),
                               'minimal_promoter_sha256': hashlib.sha256(self.scaffold.minimal_promoter_seq.encode()).hexdigest(),
                               'cargo_sha256': hashlib.sha256(self.scaffold.transcript_body.encode()).hexdigest(),
                               'head_order_sha256': hashlib.sha256(json.dumps(self.heads, sort_keys=True).encode()).hexdigest(),
                               'checkpoint_file': str(self.kernel._find_checkpoint_file()),
                               'source_file': str(Path(decima_tools.__file__).resolve())}
        return self.initialization

    def _charge(self, n):
        if self.task is None:
            raise RuntimeError('No active attempt scientific budget')
        if self.cancelled or (self.deadline is not None and time.monotonic() >= self.deadline):
            raise ScientificBudgetExceeded('Attempt wall-time limit reached or attempt cancelled')
        if self.oracle_evaluations + n > self.oracle_cap:
            raise ScientificBudgetExceeded(f'Oracle evaluation cap {self.oracle_cap} would be exceeded')
        # Count attempted model forwards even if the model later errors.
        self.oracle_evaluations += n

    def begin_attempt(self, task, log_dir: Path):
        if self.kernel is None:
            raise RuntimeError('Backend has not been initialized')
        self.task = task
        self.log_dir = Path(log_dir).resolve()
        self.log_dir.mkdir(parents=True, exist_ok=True)
        event_path = self.log_dir / 'scientific_events.jsonl'
        if event_path.exists():
            raise FileExistsError('Never overwrite authoritative attempt events')
        self.events = []
        self.oracle_evaluations = 0
        self.oracle_cap = int(task['max_oracle_evaluations'])
        self.deadline = time.monotonic() + float(task.get('timeout_seconds', 1800))
        self.cancelled = False
        self.kernel.minimal_promoter_seq = self.scaffold.minimal_promoter_seq
        self._validate_task_context(task)

    def _validate_task_context(self, task):
        targets, background = self.kernel.filter_celltypes(task['target_celltype'], task['timepoint'])
        if list(targets.index) != task['target_indices'] or list(background.index) != task['background_indices']:
            raise ValueError('Task head partition differs from the loaded checkpoint')
        expected = task.get('physical_context', task.get('context', {}))
        for name in ('minimal_promoter_sha256', 'cargo_sha256'):
            if expected.get(name) and expected[name] != self.initialization[name]:
                raise ValueError(f'Pinned {name} differs from loaded scientific context')

    def _sequence(self, sequence):
        if not isinstance(sequence, str) or not re.fullmatch('[ACGT]{200}', sequence):
            raise ValueError('Expected exactly 200 uppercase A/C/G/T bases')
        return sequence

    def _native(self, method, args):
        if method == 'metadata':
            if args:
                raise ValueError('metadata takes no arguments')
            return {'heads': self.heads, 'context_id': self.task['context_id'],
                    'scaffold': {k: v for k, v in self.initialization.items()
                                 if not k.endswith('_file')}, 'max_iterations': self.max_rounds}
        if method == 'filter_celltypes':
            if set(args) != {'target_celltype', 'timepoint'}:
                raise ValueError('filter_celltypes requires target_celltype and timepoint')
            targets, background = self.kernel.filter_celltypes(**args)
            def records(frame):
                return [dict(index=int(index), **serializable(row.to_dict()))
                        for index, row in frame.iterrows()]
            return {'targets': records(targets), 'background': records(background)}
        if method == 'predict':
            if set(args) != {'sequence'}:
                raise ValueError('predict requires only sequence; scientific context is fixed')
            sequence = self._sequence(args['sequence'])
            self.kernel.minimal_promoter_seq = self.scaffold.minimal_promoter_seq
            vector = self.kernel.predict_activity(sequence, cargo_seq=self.scaffold.transcript_body,
                                                 minimal_promoter_seq=self.scaffold.minimal_promoter_seq)
            return {'predictions': serializable(vector)}
        if method == 'optimize':
            required = {'start_sequence', 'target_celltype', 'timepoint', 'objective_mode', 'max_iterations'}
            if set(args) != required:
                raise ValueError(f'optimize requires exactly {sorted(required)}')
            self._validate_optimization(args)
            self.kernel.minimal_promoter_seq = self.scaffold.minimal_promoter_seq
            return serializable(self.kernel.optimize_sequence(
                **args, cargo_seq=self.scaffold.transcript_body, ratio_epsilon=.1,
                early_stopping_patience=50, min_improvement=.001, verbose=False,
                output_csv=str(self.log_dir / f'optimizer_{uuid.uuid4().hex}.csv')))
        raise ValueError(f'Unknown native method: {method}')

    def _validate_optimization(self, args):
        self._sequence(args['start_sequence'])
        if type(args.get('max_iterations')) is not int or not 1 <= args['max_iterations'] <= self.max_rounds:
            raise ValueError(f'max_iterations must be between 1 and {self.max_rounds}')
        if args.get('objective_mode') not in {'log_gap', 'target_only'}:
            raise ValueError('This experiment supports log_gap and target_only objectives')
        if self.task['level'] != 'bounded_optimization_workflow':
            raise ValueError('Optimization is outside this task scientific-work budget')
        # Wrong target/stage/objective is not silently corrected to the answer.

    def _curated(self, method, args):
        if method == 'decima_filter_tasks':
            if set(args) != {'target_celltype', 'timepoint'}:
                raise ValueError('filter requires target_celltype and timepoint')
            return self.module.decima_filter_tasks(**args)
        if method == 'decima_predict':
            allowed = {'sequence', 'target_celltype', 'timepoint', 'return_full'}
            if set(args) - allowed or not {'sequence', 'target_celltype', 'timepoint'} <= set(args):
                raise ValueError('predict requires sequence, target_celltype, timepoint; context overrides unavailable in both arms')
            self._sequence(args['sequence'])
            return self.module.decima_predict(**args, insertion_site='pIGLET14a')
        if method == 'decima_optimize':
            required = {'start_sequence', 'target_celltype', 'timepoint', 'objective_mode', 'max_iterations'}
            if set(args) != required:
                raise ValueError(f'optimize requires exactly {sorted(required)}')
            self._validate_optimization(args)
            return self.module.decima_optimize(**args, insertion_site='pIGLET14a', verbose=False,
                early_stopping_patience=50, min_improvement=.001,
                output_csv=str(self.log_dir / f'optimizer_{uuid.uuid4().hex}.csv'))
        raise ValueError(f'Unknown curated method: {method}')

    def call(self, method, arguments, *, access='native'):
        """Controller dispatch; agent RPC is always native-only, including arm C."""
        with self.lock:
            if self.task is None:
                raise RuntimeError('No active attempt')
            event_id = f'science-{len(self.events):05d}'
            start = time.monotonic()
            before = self.oracle_evaluations
            operation = ('predict' if method in {'predict', 'decima_predict'} else
                         'optimize' if method in {'optimize', 'decima_optimize'} else 'metadata')
            event = {'event_id': event_id, 'operation': operation, 'method': method,
                     'access': access, 'context_id': self.task['context_id'],
                     'input': arguments, 'started_monotonic': start}
            captured = io.StringIO()
            try:
                if not isinstance(arguments, dict):
                    raise ValueError('Arguments must be a JSON object')
                with redirect_stdout(captured), redirect_stderr(captured):
                    if access == 'native' and method in self.native_methods:
                        output = self._native(method, arguments)
                    elif access == 'curated' and method in self.curated_methods:
                        output = self._curated(method, arguments)
                    else:
                        raise ValueError('Method unavailable through this access path')
                output = serializable(output)
                json.dumps(output, allow_nan=False)
                if isinstance(output, dict) and output.get('error'):
                    raise RuntimeError(str(output['error']))
                event.update(status='success', output=output)
            except Exception as exc:
                event.update(status='error', error={'type': type(exc).__name__, 'message': str(exc)})
            event['oracle_evaluations'] = self.oracle_evaluations - before
            event['oracle_evaluations_total'] = self.oracle_evaluations
            event['duration_seconds'] = time.monotonic() - start
            if captured.getvalue():
                (self.log_dir / f'{event_id}.log').write_text(captured.getvalue())
            self.events.append(event)
            with (self.log_dir / 'scientific_events.jsonl').open('a') as stream:
                stream.write(json.dumps(event, allow_nan=False) + '\n')
                stream.flush()
                os.fsync(stream.fileno())
            if event['status'] == 'error':
                return {'event_id': event_id, 'context_id': self.task['context_id'], 'error': event['error']}
            return {**event['output'], 'event_id': event_id, 'context_id': self.task['context_id']}
