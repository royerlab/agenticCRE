"""Behavioral stdio contracts for model-facing MCP tools, with offline backends.

The child launches the production server runner and factory. Its explicit SDK
fixtures echo received arguments; they do not validate scientific inference.
"""

import asyncio
from contextlib import asynccontextmanager
import json
from pathlib import Path
import sys

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agenticcre.mcp.server_runner import get_stdio_mcp_configs
from agenticcre.tool_results import tool_call_outcome


FIXTURE_RUNNER = Path(__file__).with_name("mcp_model_fixture_runner.py")
ERROR = "MODEL_BACKEND_ERROR"
RAISE = "MODEL_BACKEND_RAISE"


@asynccontextmanager
async def model_session(server, errlog=None):
    config = get_stdio_mcp_configs()[server]
    config["args"] = [str(FIXTURE_RUNNER), server]
    config["env"]["AGENTICCRE_EXECUTION_MODE"] = "direct"
    async with stdio_client(StdioServerParameters(**config), errlog=errlog or sys.stderr) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            yield session


async def call(session, name, args, *, error=False):
    result = await session.call_tool(name, args)
    wire = result.model_dump(by_alias=True)
    assert wire.get("isError", False) is error, (name, wire)
    assert tool_call_outcome({"tool_output": wire}) == ("failure" if error else "success")
    assert result.content and result.content[0].type == "text", (name, wire)
    try:
        return json.loads(result.content[0].text)
    except json.JSONDecodeError:
        return result.content[0].text


# name, non-default wire arguments, expected SDK/executor boundary, forwarded
# arguments. A fresh invocation with an error sentinel follows each success.
PREDICTION = [
    ("decima_predict", {"sequence": "ACGT", "return_full": True}, "decima_predict", {"sequence": "ACGT", "return_full": True}),
    ("decima_filter_tasks", {"target_celltype": "myotome", "timepoint": "24hpf"}, "decima_filter_tasks", {"timepoint": "24hpf"}),
    ("decima_list_celltypes", {"timepoint": "24hpf"}, "decima_list_celltypes", {"timepoint": "24hpf"}),
    ("grelu_predict", {"sequence": "ACGT", "model": "catlas", "device": "cpu", "aggregate_length": "max"}, "grelu_predict", {"model": "catlas", "device": "cpu", "aggregate_length": "max"}),
    ("grelu_list_celltypes", {"model": "borzoi", "organism": "mouse", "contains": "muscle", "max_rows": 7}, "grelu_list_celltypes", {"model": "borzoi", "organism": "mouse", "max_rows": 7}),
    ("predict_activity", {"sequence": "ACGT", "model": "grelu-catlas", "aggregate_length": "mean"}, "grelu_predict", {"model": "catlas", "aggregate_length": "mean"}),
    ("filter_celltypes", {"model": "grelu-borzoi", "contains": "muscle", "organism": "mouse"}, "grelu_list_celltypes", {"model": "borzoi", "organism": "mouse"}),
    ("list_celltypes", {"model": "grelu-mpra-gosai", "contains": "HepG2", "max_rows": 9}, "grelu_list_celltypes", {"model": "mpra-gosai", "max_rows": 9}),
]

OPTIMIZATION = [
    ("decima_optimize", {"target_celltype": "myotome", "max_iterations": 3, "objective_mode": "target_only"}, "decima_optimize", {"max_iterations": 3, "objective_mode": "target_only"}),
    ("similarity_optimize", {"target_celltype": "myotome", "similarity_power": 3.0}, "similarity_optimize", {"similarity_power": 3.0}),
    ("get_similarity_weights", {"target_celltype": "myotome", "similarity_power": 3.0}, "get_similarity_weights", {"similarity_power": 3.0}),
    ("multi_init_optimize", {"target_celltype": "myotome", "start_sequences": [{"gene": "G", "sequence": "ACGT"}], "parallel": True}, "multi_init_optimize", {"parallel": True}),
    ("grelu_optimize", {"target_celltype": "muscle", "model": "catlas", "max_iterations": 3}, "grelu_optimize", {"model": "catlas", "max_iterations": 3}),
    ("ledidi_edit", {"sequence": "ACGT", "target_celltype": "myotome", "max_edits": 2}, "ledidi_edit", {"max_edits": 2}),
    ("ledidi_optimize", {"target_celltype": "myotome", "n_restarts": 2}, "ledidi_optimize", {"n_restarts": 2}),
    ("ledidi_compare_to_ism", {"sequence": "ACGT", "target_celltype": "myotome", "max_iter_ledidi": 4}, "ledidi_compare_to_ism", {"max_iter_ledidi": 4}),
    ("optimize_sequence", {"target_celltype": "myotome", "model": "daniodecima", "objective": "target_only", "seed": 17}, "decima_optimize", {"objective_mode": "target_only", "seed": 17}),
]

MAMMALIAN = [
    ("mammalian_predict", {"sequence": "ACGT", "model": "catlas", "organism": "human", "device": "cpu"}, "mammalian_predict", {"model": "catlas", "device": "cpu"}),
    ("mammalian_optimize", {"target_celltype": "HepG2", "model": "catlas", "objective": "fold_change", "seed": 11}, "grelu_optimize", {"model": "catlas", "objective": "fold_change", "seed": 11}),
    ("mammalian_known_cres", {"gene_symbol": "MYOD1", "species": "mouse", "window_kb": 42}, "mammalian_known_cres", {"species": "mouse", "window_kb": 42}),
    ("mammalian_list_celltypes", {"model": "census", "organism": "mouse", "tissue": "heart", "max_rows": 7}, "mammalian_list_celltypes", {"tissue": "heart", "max_rows": 7}),
]


def _failure_args(name, args):
    changed = dict(args)
    key = {
        "decima_list_celltypes": "timepoint",
        "grelu_list_celltypes": "contains",
        "list_celltypes": "contains",
        "filter_celltypes": "contains",
        "mammalian_list_celltypes": "contains",
    }.get(name)
    if key is None:
        key = next(k for k in ("target_celltype", "sequence", "gene_symbol") if k in args)
    changed[key] = ERROR
    return changed


@pytest.mark.asyncio
@pytest.mark.parametrize("server,cases", [
    ("prediction", PREDICTION), ("optimization", OPTIMIZATION), ("mammalian", MAMMALIAN),
], ids=["prediction", "optimization", "mammalian"])
async def test_model_backend_dispatch_success_and_operational_failure_stdio(server, cases):
    async def check():
        async with model_session(server) as session:
            inventory = {tool.name: tool for tool in (await session.list_tools()).tools}
            expected_names = {case[0] for case in cases}
            if server == "optimization":
                expected_names |= {"decima_optimize_seeds", "decima_optimize_seeds_wait",
                                   "compare_candidates", "rank_candidates"}
            if server == "prediction":
                # list_models takes no arguments and calls no model backend, so
                # the fixture has nothing to echo and no argument to turn into
                # an error sentinel. test_mcp_inventory_stdio.py::
                # test_list_models_real_registry_stdio runs it for real.
                expected_names |= {"list_models"}
            assert set(inventory) == expected_names, (server, set(inventory) ^ expected_names)
            for name, args, boundary, forwarded in cases:
                assert name in inventory
                schema = inventory[name].model_dump(by_alias=True)["inputSchema"]
                assert set(args) <= set(schema["properties"]), name
                success = await call(session, name, args)
                assert success["fixture_boundary"] == boundary, (name, success)
                assert success["status"] == "completed"
                expected_received = {
                    "predict_activity": {"sequence": "ACGT", "model": "catlas", "aggregate_length": "mean"},
                    "filter_celltypes": {"model": "borzoi", "contains": "muscle", "organism": "mouse"},
                    "list_celltypes": {"model": "mpra-gosai", "contains": "HepG2", "max_rows": 9},
                    "optimize_sequence": {"target_celltype": "myotome", "objective_mode": "target_only", "seed": 17},
                    "mammalian_optimize": {"target_celltype": "HepG2", "model": "catlas", "objective": "fold_change", "seed": 11, "organism": "human"},
                }.get(name, args)
                # Several optimizer tools RESOLVE the checkpoint-aware stage
                # default and forward it, so the fixture sees a `timepoint` the
                # caller never passed. Tolerate exactly that: a `timepoint`
                # equal to the default this tool's own schema advertises, and
                # only when the case did not pass one. Any other invented
                # argument, and any stage that is not the advertised default,
                # still fails the equality check below. Written against the
                # live schema rather than a stage literal because the default
                # is Zebrahub's '16hpf' here, DanioCell's ' 14-21' elsewhere,
                # and ABSENT in CI where no checkpoint is configured.
                received = dict(success["received"])
                stage_default = schema["properties"].get("timepoint", {}).get("default")
                if (
                    "timepoint" not in expected_received
                    and stage_default is not None
                    and received.get("timepoint") == stage_default
                ):
                    received.pop("timepoint")
                assert received == expected_received, (name, success)
                for key, value in forwarded.items():
                    assert success["received"][key] == value, (name, key, success)
                if boundary in {"decima_predict", "grelu_predict", "mammalian_predict"}:
                    assert success["summary"] == {"mean": 0.25, "max": 0.5, "min": 0.0, "std": 0.1}
                    assert success["predictions"] == [0.25, 0.5]
                elif boundary == "decima_filter_tasks":
                    assert success["target_indices"] == [1, 3]
                    assert success["background_indices"] == [0, 2]
                elif boundary == "decima_list_celltypes":
                    assert success["celltypes"] == ["myotome", "heart"] and success["count"] == 2
                elif boundary == "grelu_list_celltypes":
                    assert success["tracks"] == [{"index": 1, "celltype": "muscle"}]
                elif boundary == "get_similarity_weights":
                    assert success["weights"] == {"heart": 0.75, "neural": 0.25}
                elif boundary == "mammalian_known_cres":
                    assert success["records"] == [{"chrom": "chr1", "start": 100, "end": 150}]
                elif boundary == "mammalian_list_celltypes":
                    assert success["celltypes"] == [{"name": "cardiomyocyte", "count": 7}]
                else:
                    assert success["best_sequence"] == "ACGT" and success["best_score"] == 1.5
                    assert success["trajectory"][-1] == {"iteration": 1, "score": 1.5}
                if name == "optimize_sequence":
                    assert success["received"]["seed"] == 17
                    assert "seed" not in success.get("ignored_args", [])
                failed = await call(session, name, _failure_args(name, args), error=True)
                assert failed["error"] == f"fixture backend failure: {boundary}", (name, failed)
                if name == "optimize_sequence":
                    assert "seed" not in failed.get("ignored_args", [])
            # A raised backend exception also survives the SDK/factory boundary.
            name, args, boundary, _ = cases[0]
            raised = await call(session, name, {**args, "sequence" if "sequence" in args else "target_celltype": RAISE}, error=True)
            assert f"fixture backend exception: {boundary}" in str(raised)
    await asyncio.wait_for(check(), timeout=90)


@pytest.mark.asyncio
async def test_model_seed_submit_wait_and_cpu_ranking_stdio(tmp_path):
    async def check(errlog):
        async with model_session("optimization", errlog) as session:
            submitted = await call(session, "decima_optimize_seeds", {
                "target_celltype": "myotome", "timepoint": "24hpf",
                "seeds": [{"start_sequence": "ACGT", "max_iterations": 2, "objective_mode": "target_only",
                           "output_csv": str(tmp_path / "model_seed.csv")}],
            })
            assert submitted["status"] == "submitted" and submitted["n_seeds"] == 1
            result = await call(session, "decima_optimize_seeds_wait", {"run_id": submitted["run_id"]})
            # Scientific progress prints belong on the child's stderr. On stdout
            # the SDK instead attempts to parse them as JSON-RPC messages.
            assert "Fixture ISM iteration completed" in Path(errlog.name).read_text()
            assert result["best_seed"]["best_score"] == 1.5
            assert result["seeds"][0]["received"]["timepoint"] == "24hpf"
            assert result["seeds"][0]["received"]["max_iterations"] == 2
            assert result["seeds"][0]["received"]["objective_mode"] == "target_only"
            missing = await call(session, "decima_optimize_seeds_wait", {"run_id": "missing"}, error=True)
            assert "Unknown run_id" in missing["error"]
            duplicate = await call(session, "decima_optimize_seeds", {
                "target_celltype": "myotome", "seeds": [
                    {"output_csv": str(tmp_path / "same.csv")},
                    {"output_csv": str(tmp_path / "same.csv")},
                ],
            }, error=True)
            assert "must be distinct" in str(duplicate)
            candidates = [
                {"gene": "low", "final_score": 1.0, "best_sequence": "ACGT"},
                {"gene": "high", "final_score": 2.0, "best_sequence": "TGCA"},
            ]
            compared = await call(session, "compare_candidates", {"candidates": candidates, "top_k": 1})
            assert compared["best_gene"] == "high" and compared["best_score"] == 2.0
            ranked = await call(session, "rank_candidates", {"candidates": candidates})
            assert ranked[0]["gene"] == "high"
            compare_error = await call(session, "compare_candidates", {"candidates": [{"gene": "missing"}]}, error=True)
            assert "No valid completed candidates" in compare_error["error"]
            rank_error = await call(session, "rank_candidates", {"candidates": [{"gene": "bad", "final_score": 3, "error": "failed"}]}, error=True)
            assert "candidate[0]" in str(rank_error)
    with (tmp_path / "optimizer.stderr").open("w") as errlog:
        await asyncio.wait_for(check(errlog), timeout=90)


@pytest.mark.asyncio
async def test_model_dispatcher_branches_and_zero_required_tools_stdio():
    async def check():
        async with model_session("prediction") as session:
            for name, args, boundary in [
                ("predict_activity", {"sequence": "ACGT", "model": "daniodecima", "return_full": True}, "decima_predict"),
                ("filter_celltypes", {"model": "decima", "target_celltype": "myotome", "timepoint": "24hpf"}, "decima_filter_tasks"),
                ("list_celltypes", {"model": "decima", "timepoint": "24hpf"}, "decima_list_celltypes"),
            ]:
                result = await call(session, name, args)
                assert result["fixture_boundary"] == boundary
            # The optimization dispatcher must map gReLU models and drop Decima controls.
            async with model_session("optimization") as opt_session:
                optimized = await call(opt_session, "optimize_sequence", {
                    "target_celltype": "HepG2", "model": "grelu-catlas",
                    "objective": "fold_change", "timepoint": "24hpf", "seed": 13,
                })
                assert optimized["received"] == {
                    "target_celltype": "HepG2", "model": "catlas",
                    "objective": "fold_change", "seed": 13,
                }
                assert optimized["ignored_args"] == ["timepoint"]
            # These have no required schema fields, but must still invoke the handler.
            for name, boundary in [("decima_list_celltypes", "decima_list_celltypes"),
                                   ("grelu_list_celltypes", "grelu_list_celltypes"),
                                   ("list_celltypes", "decima_list_celltypes")]:
                assert (await call(session, name, {}))["fixture_boundary"] == boundary
            for name in ("decima_list_celltypes", "grelu_list_celltypes", "list_celltypes", "filter_celltypes"):
                error_args = _failure_args(name, {})
                if name in ("filter_celltypes", "list_celltypes"):
                    error_args["model"] = "grelu-catlas"
                failed = await call(session, name, error_args, error=True)
                assert "fixture backend failure" in failed["error"]
        async with model_session("mammalian") as session:
            assert (await call(session, "mammalian_list_celltypes", {}))["fixture_boundary"] == "mammalian_list_celltypes"
            failed = await call(session, "mammalian_list_celltypes", {"contains": ERROR}, error=True)
            assert "fixture backend failure" in failed["error"]
    await asyncio.wait_for(check(), timeout=90)


@pytest.fixture(autouse=True)
def _pin_zebrahub_checkpoint(monkeypatch):
    """Pin the CONFIGURED checkpoint so a stage default exists at all.

    These tests need A checkpoint, not a particular one. Without one,
    `default_stage()` returns None and every call below raises
    StageCheckpointUndeterminedError, which is the PR #436 guard working
    correctly on a request that never said which checkpoint it meant. CI
    configures no checkpoint, so this file passed only on a machine that
    happened to have one. Zebrahub is the vocabulary this file's stage
    literals are written in.
    """
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_CHECKPOINT", "zebrahub")
