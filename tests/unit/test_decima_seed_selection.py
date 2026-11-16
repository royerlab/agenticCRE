"""Numeric seeds select the initial DNA; explicit DNA always takes precedence.

Exercise the real SDK wrapper and greedy ISM loop with a small CPU oracle. No
checkpoint, genome, GPU, scheduler job, or external service is involved.
"""

import asyncio
import json

import numpy as np
import pandas as pd
import pytest

from agenticcre.sdk.tools import decima_tools
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools


class _SequenceOracle(ZebrafishDecimaTools):
    def __init__(self, stage):
        self.task_df = pd.DataFrame({
            "cell_type": ["target", "background_a", "background_b", "background_c"],
            "timepoint": [stage] * 4,
        })
        self.tss_offset = 0
        self.minimal_promoter_seq = ""
        self.device = "cpu"
        self.scored_sequences = []
        self.placed_sequences = []

    def _load_model(self):
        pass

    def _place_sequence(self, sequence, *args, **kwargs):
        self.placed_sequences.append(sequence)
        return sequence

    def predict_activity(self, element_sequence, cargo_seq=""):
        self.scored_sequences.append(element_sequence)
        # Position-weighted A count makes the deterministic one-round search
        # sequence dependent without using a model or an RNG.
        target = 1 + sum(i + 1 for i, base in enumerate(element_sequence) if base == "A")
        return np.array([target, 0.5, 0.75, 1.0], dtype=float)


SYNTHETIC_STAGE = "16hpf"


@pytest.fixture(autouse=True)
def synthetic_checkpoint(monkeypatch):
    # The fake oracle uses a Zebrahub-style task table. Never infer its stage
    # vocabulary from the developer's configured checkpoint or HPC paths.
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_CHECKPOINT", "zebrahub")


@pytest.fixture
def run_args(monkeypatch, tmp_path):
    stage = SYNTHETIC_STAGE
    oracle = _SequenceOracle(stage)
    monkeypatch.setattr(decima_tools, "get_tools_instance", lambda **kw: oracle)
    args = {
        "target_celltype": "target", "timepoint": stage,
        "element_length": 16, "max_iterations": 1, "verbose": False,
        "legacy_scaffold": True, "cargo_seq": "",
        "output_csv": str(tmp_path / "trajectory.csv"),
    }
    return oracle, args


def _optimize(oracle, args, **kwargs):
    oracle.scored_sequences.clear()
    oracle.placed_sequences.clear()
    result = decima_tools.decima_optimize(**{**args, **kwargs})
    # Start-score prediction and real low-level ISM placement must agree.
    initial = oracle.scored_sequences[0]
    assert oracle.placed_sequences == [initial]
    return initial, result


@pytest.mark.parametrize("seed", [0, 42, 777])
def test_numeric_seed_reproduces_initial_dna_and_cpu_trajectory(run_args, seed):
    oracle, args = run_args
    initial, first = _optimize(oracle, args, seed=seed)
    repeated_initial, repeated = _optimize(oracle, args, seed=seed)

    assert initial == decima_tools.generate_random_sequence(16, seed=seed)
    assert repeated_initial == initial
    assert repeated["best_sequence"] == first["best_sequence"]
    assert repeated["best_score"] == first["best_score"]
    assert repeated["start_score"] == first["start_score"]


def test_different_numeric_seeds_select_different_initial_dna(run_args):
    oracle, args = run_args
    first, _ = _optimize(oracle, args, seed=42)
    second, _ = _optimize(oracle, args, seed=777)
    assert first != second


def test_omitting_seed_preserves_the_legacy_seed_42_start(run_args):
    oracle, args = run_args
    initial, _ = _optimize(oracle, args)
    assert initial == decima_tools.generate_random_sequence(16, seed=42)


@pytest.mark.parametrize("seed", [0, 777])
def test_explicit_start_dna_takes_precedence_over_seed_and_length(run_args, monkeypatch, seed):
    oracle, args = run_args
    supplied = "TGCTAGAC"

    def must_not_generate(*args, **kwargs):
        pytest.fail("Explicit starting DNA must bypass random generation")

    monkeypatch.setattr(decima_tools, "generate_random_sequence", must_not_generate)
    initial, result = _optimize(oracle, args, start_sequence=supplied, seed=seed)
    assert initial == supplied
    assert len(result["best_sequence"]) == len(supplied)


def test_legacy_registry_advertises_and_executes_numeric_seed(run_args):
    from agenticcre.sdk.tools.registry import ToolRegistry

    oracle, args = run_args
    registry = ToolRegistry()
    registry.register_decima_tools()
    schema = registry.get_tool("decima_optimize").schema["input_schema"]
    assert schema["properties"]["seed"]["type"] == "integer"
    assert schema["properties"]["seed"]["default"] == 42

    result = registry.handle_tool_call("decima_optimize", {**args, "seed": 777})
    assert "error" not in result
    expected = decima_tools.generate_random_sequence(16, seed=777)
    assert oracle.scored_sequences[0] == expected
    assert oracle.placed_sequences == [expected]


@pytest.mark.parametrize("model", [None, "decima", "daniodecima"])
@pytest.mark.parametrize("start_sequence", [None, "TGCTAGAC"])
def test_mcp_seed_reaches_real_sdk_and_low_level_optimizer(run_args, monkeypatch, model, start_sequence):
    from agenticcre.mcp import optimization_server

    oracle, args = run_args

    async def execute(tool_name, payload):
        assert tool_name == "decima_optimize"
        return decima_tools.decima_optimize(**payload)

    monkeypatch.setattr(optimization_server, "execute_with_slurm", execute)
    payload = {**args, "seed": 0}
    if start_sequence is not None:
        payload["start_sequence"] = start_sequence
    if model is None:
        tool = optimization_server.decima_optimize_mcp
    else:
        tool = optimization_server.optimize_sequence_mcp
        payload["model"] = model
    response = asyncio.run(tool.handler(payload))
    result = json.loads(response["content"][0]["text"])

    expected = start_sequence or decima_tools.generate_random_sequence(16, seed=0)
    assert oracle.scored_sequences[0] == expected
    assert oracle.placed_sequences == [expected]
    assert "seed" not in result.get("ignored_args", [])
    assert tool.input_schema["properties"]["seed"]["type"] == "integer"


def test_parallel_seed_configs_forward_each_numeric_seed(monkeypatch, tmp_path):
    from agenticcre.mcp import optimization_server

    received = []

    async def execute(tool_name, payload):
        assert tool_name == "decima_optimize"
        received.append(payload)
        return {"best_sequence": "ACGT", "best_score": 1.0}

    monkeypatch.setattr(optimization_server, "execute_with_slurm", execute)
    monkeypatch.setattr(optimization_server, "_pending_seed_tasks", {})
    monkeypatch.setattr(optimization_server, "_pending_seed_meta", {})

    async def submit_and_wait():
        response = await optimization_server.decima_optimize_seeds_mcp.handler({
            "target_celltype": "target",
            "timepoint": SYNTHETIC_STAGE,
            "seeds": [
                {"seed": 0, "output_csv": str(tmp_path / "zero.csv")},
                {"seed": 777, "output_csv": str(tmp_path / "other.csv")},
            ],
        })
        run = json.loads(response["content"][0]["text"])
        await optimization_server.decima_optimize_seeds_wait_mcp.handler({"run_id": run["run_id"]})

    asyncio.run(submit_and_wait())
    assert [payload["seed"] for payload in received] == [0, 777]
    assert all(payload["timepoint"] == SYNTHETIC_STAGE for payload in received)
    schema = optimization_server.decima_optimize_seeds_mcp.input_schema
    assert schema["properties"]["seeds"]["items"]["properties"]["seed"]["type"] == "integer"
