"""Public temporal optimization regressions using committed heads and a CPU oracle."""
import json
from pathlib import Path
from unittest.mock import Mock

import numpy as np
import pandas as pd
import pytest

from tests.grelu_stub import ensure_grelu

ensure_grelu()

from agenticcre.design.temporal_objective import (  # noqa: E402
    PatternConfig, TemporalPattern, TemporalSpecificityObjective,
)
from agenticcre.sdk.tools import decima_tools as sdk  # noqa: E402
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools  # noqa: E402


@pytest.fixture
def oracle(monkeypatch):
    root = Path(__file__).resolve().parents[2]
    mapping = json.loads((root / 'data/task_to_celltype_mapping.json').read_text())
    tools = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    tools.task_df = pd.DataFrame.from_dict(mapping, orient='index').rename(
        columns={'celltype': 'cell_type'}
    )
    tools.task_df.index = tools.task_df.index.astype(int)
    tools._load_model = Mock()
    tools.tss_offset = 0
    tools._place_sequence = lambda seq, offset: seq
    base = np.linspace(0.1, 2.0, len(mapping))
    tools.predict_activity = Mock(side_effect=lambda element_sequence, cargo_seq: (
        base + element_sequence.count('G') * 0.02
    ))
    monkeypatch.setattr(sdk, 'get_tools_instance', lambda **kwargs: tools)
    return tools


def run_sdk(tmp_path, **kwargs):
    return sdk.decima_optimize(
        start_sequence='ACGT', max_iterations=1, verbose=False,
        output_csv=str(tmp_path / 'trajectory.csv'), **kwargs,
    )


def test_pulse_sdk_completes_and_retains_peak(oracle, tmp_path):
    stages = ['16hpf', '19hpf', '24hpf']
    weights = dict(lambda_offtarget=1.7, lambda_pattern=0.8,
                   lambda_smooth=0.4, lambda_magnitude=0.2)
    result = run_sdk(tmp_path, target_celltype='myotome', temporal_pattern='pulse',
                     timepoints=stages, peak_timepoint='19hpf', **weights)
    objective = TemporalSpecificityObjective(
        'myotome', stages,
        PatternConfig(pattern_type=TemporalPattern.PULSE, peak_timepoint='19hpf'),
        **weights,
    )
    assert result['num_iterations'] == 1
    assert result['temporal_diagnostics']['peak_timepoint'] == '19hpf'
    assert result['temporal_diagnostics']['pattern_type'] == 'pulse'
    assert result['start_score'] == pytest.approx(objective(oracle.predict_activity('ACGT', '')))
    assert result['best_score'] == pytest.approx(objective(oracle.predict_activity(result['best_sequence'], '')))
    assert result['improvement'] == pytest.approx(result['best_score'] - result['start_score'])


def test_temporal_target_absent_at_unused_single_stage(oracle, tmp_path):
    oracle.resolve_targets = Mock(side_effect=AssertionError('single-stage resolution'))
    stages = ['2dpf', '3dpf']
    objective = TemporalSpecificityObjective('blood cell', stages)
    assert objective.target_tasks_by_timepoint == {'2dpf': [146], '3dpf': [185]}
    result = run_sdk(tmp_path, target_celltype='blood cell',
                     temporal_pattern='increasing', timepoints=stages)
    diag = objective.get_diagnostics(oracle.predict_activity('ACGT', ''))
    assert result['start_score'] == pytest.approx(diag['total_score'])
    assert result['start_target_mean'] == pytest.approx(np.mean(diag['target_means']))
    assert result['start_background_mean'] == pytest.approx(np.mean(diag['offtarget_means']))
    assert result['timepoints'] == stages
    oracle.resolve_targets.assert_not_called()


@pytest.mark.parametrize('extra,match', [
    ({'peak_timepoint': None}, 'requires peak_timepoint'),
    ({'peak_timepoint': '5dpf'}, 'not in timepoints'),
    ({'timepoints': None}, 'at least 2 timepoints'),
    ({'timepoints': ['19hpf']}, 'at least 2 timepoints'),
    ({'target_celltype': 'not a cell type'}, 'not found at timepoints'),
    # 18hpf is the PHANTOM timepoint: it is in no Zebrahub vocabulary, so the
    # checkpoint-aware stage gate now refuses it by name before anything looks
    # for a head. That is a better error than the old "celltype not found at
    # timepoints", which reported a missing head for a stage that does not
    # exist. The case is kept because the refusal still has to happen before
    # prediction; only the message it carries has changed.
    ({'timepoints': ['16hpf', '18hpf']}, 'not in the stage vocabulary'),
])
def test_invalid_temporal_request_fails_before_prediction(oracle, tmp_path, extra, match):
    args = dict(target_celltype='myotome', temporal_pattern='pulse',
                timepoints=['16hpf', '19hpf', '24hpf'], peak_timepoint='19hpf')
    args.update(extra)
    with pytest.raises(ValueError, match=match):
        run_sdk(tmp_path, **args)
    oracle.predict_activity.assert_not_called()
    oracle._load_model.assert_not_called()


@pytest.mark.parametrize('peak,match', [(None, 'requires peak_timepoint'), ('5dpf', 'not in timepoints')])
def test_low_level_invalid_pulse_fails_before_model_load(oracle, peak, match):
    with pytest.raises(ValueError, match=match):
        oracle.optimize_sequence('ACGT', 'myotome', temporal_pattern='pulse',
            timepoints=['16hpf', '19hpf', '24hpf'], peak_timepoint=peak, verbose=False)
    oracle._load_model.assert_not_called()


@pytest.mark.parametrize('peak', ['19hpf', None, '5dpf'])
def test_mcp_pulse_routes_peak_to_sdk(oracle, tmp_path, monkeypatch, peak):
    import asyncio
    pytest.importorskip('claude_agent_sdk')
    from agenticcre.mcp import optimization_server

    async def execute_on_cpu(name, args):
        assert name == 'decima_optimize'
        return sdk.decima_optimize(**args)

    monkeypatch.setattr(optimization_server, 'execute_with_slurm', execute_on_cpu)
    args = dict(target_celltype='myotome', temporal_pattern='pulse',
                timepoints=['16hpf', '19hpf', '24hpf'], peak_timepoint=peak,
                start_sequence='ACGT', max_iterations=1, verbose=False,
                output_csv=str(tmp_path / 'mcp.csv'))
    with pytest.warns(DeprecationWarning):
        if peak != '19hpf':
            with pytest.raises(ValueError, match='peak_timepoint'):
                asyncio.run(optimization_server.decima_optimize_mcp.handler(args))
            oracle.predict_activity.assert_not_called()
        else:
            payload = asyncio.run(optimization_server.decima_optimize_mcp.handler(args))
            result = json.loads(payload['content'][0]['text'])
            assert result['temporal_diagnostics']['peak_timepoint'] == peak


@pytest.fixture(autouse=True)
def _declare_zebrahub_checkpoint(monkeypatch):
    """Every stage in this module is a Zebrahub label ("19hpf", "5dpf", "2dpf").

    The stage gate validates against the CONFIGURED checkpoint, which this
    machine resolves from `configs/paths.yaml` and which may be either
    checkpoint. Declared here so the file states which vocabulary it means
    instead of inheriting one: the DanioCell files in this suite declare the
    other, and before this the suite could only pass under one configuration.
    `$AGENTICCRE_ZEBRAFISH_CHECKPOINT` is the documented first precedence
    source (see `sdk.prompts.detect_zebrafish_checkpoint`).
    """
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_CHECKPOINT", "zebrahub")
