"""Behavioral transport checks using real CPU implementations and local inputs."""
import asyncio
import math

import pytest

from tests.integration.test_mcp_contract_stdio import payload, session_for


@pytest.mark.asyncio
async def test_rank_and_compare_real_cpu_stdio():
    async def check():
        async with session_for('optimization') as session:
            candidates = [
                {'gene': 'low', 'final_score': 1.0, 'improvement': 0.2},
                {'gene': 'high', 'final_score': 3.0, 'improvement': 2.0},
            ]
            ranked = payload(await session.call_tool('rank_candidates', {'candidates': candidates}))
            assert [(row['gene'], row['rank']) for row in ranked] == [('high', 1), ('low', 2)]
            compared = payload(await session.call_tool('compare_candidates', {'candidates': candidates, 'top_k': 1}))
            assert compared['n_compared'] == 1
            assert compared['best_gene'] == 'high'
            assert compared['best_score'] == 3.0
            assert compared['top_candidates'][0]['improvement'] == 2.0
            failed = payload(await session.call_tool('compare_candidates', {'candidates': []}), error=True)
            assert 'No candidates' in failed['error']
    await asyncio.wait_for(check(), timeout=45)


@pytest.mark.asyncio
async def test_known_markers_real_cpu_stdio():
    async def check():
        async with session_for('analysis') as session:
            report = payload(await session.call_tool('get_known_markers', {'target_celltype': 'myotome'}))
            assert report['n_markers'] == len(report['markers']) > 0
            assert 'MYOD1' in {name.upper() for name in report['markers']}
            assert report['evidence']
            failed = payload(await session.call_tool('get_known_markers', {
                'target_celltype': 'myotome', 'species': 'unsupported_species',
            }), error=True)
            assert 'not in database' in failed['error']
    await asyncio.wait_for(check(), timeout=45)


@pytest.mark.asyncio
async def test_pareto_metrics_and_target_floor_real_cpu_stdio():
    async def check():
        async with session_for('analysis') as session:
            report = payload(await session.call_tool('pareto_rank', {'population': [
                {'seq_id': 'strong', 'target_mean': 2.0, 'background_mean': 0.2},
                {'seq_id': 'weak', 'target_mean': 0.4, 'background_mean': 0.01},
                {'seq_id': 'middle', 'target_mean': 1.0, 'background_mean': 0.1},
            ]}))
            rows = {row['seq_id']: row for row in report['ranked']}
            assert report['n_total'] == 3 and report['n_above_floor'] == 2
            assert rows['strong']['log_gap'] == pytest.approx(math.log(7.0))
            assert rows['strong']['simple_gap'] == pytest.approx(1.8)
            assert rows['weak']['below_floor'] is True
            assert rows['weak']['on_pareto_log'] is False
            assert report['picks'] == {
                'max_activity': 'strong', 'max_log_gap': 'strong', 'max_simple_gap': 'strong',
            }
    await asyncio.wait_for(check(), timeout=45)
