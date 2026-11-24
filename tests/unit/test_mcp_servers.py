"""
Unit tests for MCP server wrappers.

Tests that:
1. Each server creates the correct number of tools
2. Tool functions handle arguments and return proper MCP content format
3. Error propagation works correctly
4. SLURM-routed tools use the async wrapper
"""

import asyncio
import json
import pytest
from unittest.mock import patch, MagicMock, AsyncMock


# ---------------------------------------------------------------------------
# Schema utils tests
# ---------------------------------------------------------------------------

class TestSchemaUtils:
    """Tests for schema_utils.py."""

    def test_get_risk_tier_known_tool(self):
        from agenticcre.mcp.schema_utils import get_risk_tier
        assert get_risk_tier("decima_optimize") == "HIGH"
        assert get_risk_tier("decima_predict") == "MEDIUM"
        assert get_risk_tier("decima_list_celltypes") == "LOW"

    def test_get_risk_tier_unknown_tool(self):
        from agenticcre.mcp.schema_utils import get_risk_tier
        assert get_risk_tier("unknown_tool") == "MEDIUM"

    def test_enrich_description_basic(self):
        from agenticcre.mcp.schema_utils import enrich_description
        result = enrich_description(
            "Predict activity",
            "decima_predict",
        )
        assert "Predict activity" in result
        assert "Risk: MEDIUM" in result

    def test_enrich_description_with_guidance(self):
        from agenticcre.mcp.schema_utils import enrich_description
        result = enrich_description(
            "Predict activity",
            "decima_predict",
            when_to_use="Use FIRST to assess baseline",
            prerequisites="none",
        )
        assert "Use FIRST" in result
        assert "Prerequisites: none" in result
        assert "Risk: MEDIUM" in result

    def test_enrich_description_risk_override(self):
        from agenticcre.mcp.schema_utils import enrich_description
        result = enrich_description(
            "Some tool",
            "some_tool",
            risk_tier="HIGH",
        )
        assert "Risk: HIGH" in result


# ---------------------------------------------------------------------------
# SLURM wrapper tests
# ---------------------------------------------------------------------------

class TestSlurmWrapper:
    """Tests for slurm_wrapper.py."""

    def test_get_router_returns_router(self):
        with patch("agenticcre.mcp.slurm_wrapper.ExecutionRouter") as MockRouter:
            MockRouter.return_value = MagicMock()
            # Reset the module-level singleton
            import agenticcre.mcp.slurm_wrapper as sw
            sw._router = None
            router = sw.get_router()
            assert router is not None
            MockRouter.assert_called_once()
            # Clean up
            sw._router = None

    @pytest.mark.asyncio
    async def test_execute_with_slurm(self):
        mock_router = MagicMock()
        mock_router.execute.return_value = {"best_sequence": "ATCG", "best_score": 0.5}

        with patch("agenticcre.mcp.slurm_wrapper.get_router", return_value=mock_router):
            from agenticcre.mcp.slurm_wrapper import execute_with_slurm
            result = await execute_with_slurm("decima_optimize", {"target_celltype": "myotome"})
            assert result["best_sequence"] == "ATCG"
            mock_router.execute.assert_called_once_with(
                "decima_optimize", {"target_celltype": "myotome"}
            )

    @pytest.mark.asyncio
    async def test_execute_direct(self):
        def mock_func(sequence="ATCG"):
            return {"mean": 0.5, "sequence": sequence}

        from agenticcre.mcp.slurm_wrapper import execute_direct
        result = await execute_direct(mock_func, sequence="GCTA")
        assert result["mean"] == 0.5
        assert result["sequence"] == "GCTA"


# ---------------------------------------------------------------------------
# Prediction server tests
# ---------------------------------------------------------------------------

class TestPredictionServer:
    """Tests for prediction_server.py."""

    @pytest.mark.asyncio
    async def test_decima_predict_mcp(self):
        mock_result = {"mean": 0.5, "max": 0.8, "min": 0.1, "std": 0.2}

        with patch("agenticcre.mcp.prediction_server._get_decima") as mock_get:
            mock_mod = MagicMock()
            mock_mod.decima_predict.return_value = mock_result
            mock_get.return_value = mock_mod

            from agenticcre.mcp.prediction_server import decima_predict_mcp
            result = await decima_predict_mcp.handler({"sequence": "ATCG" * 50})

            assert "content" in result
            assert result["content"][0]["type"] == "text"
            parsed = json.loads(result["content"][0]["text"])
            assert parsed["mean"] == 0.5

    @pytest.mark.asyncio
    async def test_decima_filter_tasks_mcp(self):
        mock_result = {"target_count": 5, "background_count": 299}

        with patch("agenticcre.mcp.prediction_server._get_decima") as mock_get:
            mock_mod = MagicMock()
            mock_mod.decima_filter_tasks.return_value = mock_result
            mock_get.return_value = mock_mod

            from agenticcre.mcp.prediction_server import decima_filter_tasks_mcp
            result = await decima_filter_tasks_mcp.handler({"target_celltype": "myotome"})

            parsed = json.loads(result["content"][0]["text"])
            assert parsed["target_count"] == 5

    @pytest.mark.asyncio
    async def test_decima_list_celltypes_mcp(self):
        mock_result = {"celltypes": ["myotome", "neural_crest"], "count": 2}

        with patch("agenticcre.mcp.prediction_server._get_decima") as mock_get:
            mock_mod = MagicMock()
            mock_mod.decima_list_celltypes.return_value = mock_result
            mock_get.return_value = mock_mod

            from agenticcre.mcp.prediction_server import decima_list_celltypes_mcp
            result = await decima_list_celltypes_mcp.handler({})

            parsed = json.loads(result["content"][0]["text"])
            assert parsed["count"] == 2

    @pytest.mark.asyncio
    async def test_grelu_predict_mcp(self):
        mock_result = {
            "model": "mpra-gosai",
            "organism": "human",
            "summary": {"mean": 0.4, "max": 0.9, "min": 0.0, "std": 0.2},
            "total_tracks": 3,
        }

        with patch("agenticcre.mcp.prediction_server._get_grelu") as mock_get:
            mock_mod = MagicMock()
            mock_mod.grelu_predict.return_value = mock_result
            mock_get.return_value = mock_mod

            from agenticcre.mcp.prediction_server import grelu_predict_mcp
            result = await grelu_predict_mcp.handler(
                {"sequence": "ATCG" * 50, "organism": "human", "model": "mpra-gosai"}
            )

            parsed = json.loads(result["content"][0]["text"])
            assert parsed["model"] == "mpra-gosai"
            assert parsed["organism"] == "human"

    @pytest.mark.asyncio
    async def test_grelu_list_celltypes_mcp(self):
        mock_result = {
            "model": "borzoi",
            "organism": "mouse",
            "total_tracks": 2608,
            "filtered_count": 12,
            "tracks": [{"track_idx": 0, "sample": "cardiomyocyte"}],
        }

        with patch("agenticcre.mcp.prediction_server._get_grelu") as mock_get:
            mock_mod = MagicMock()
            mock_mod.grelu_list_celltypes.return_value = mock_result
            mock_get.return_value = mock_mod

            from agenticcre.mcp.prediction_server import grelu_list_celltypes_mcp
            result = await grelu_list_celltypes_mcp.handler(
                {"organism": "mouse", "model": "borzoi", "contains": "cardio"}
            )

            parsed = json.loads(result["content"][0]["text"])
            assert parsed["total_tracks"] == 2608
            assert parsed["organism"] == "mouse"

    def test_prediction_server_tool_count(self):
        """Verify the server creates with 9 tools.

        Breakdown (D-1 dispatcher additions):
          3 Decima (decima_predict / decima_filter_tasks / decima_list_celltypes)
        + 2 gReLU  (grelu_predict / grelu_list_celltypes)
        + 1 registry lookup (list_models)
        + 3 dispatchers (predict_activity / filter_celltypes / list_celltypes)
        = 9 total.
        """
        with patch("agenticcre.mcp.prediction_server.create_sdk_mcp_server") as mock_create:
            mock_create.return_value = MagicMock()
            from agenticcre.mcp.prediction_server import create_prediction_server
            create_prediction_server()
            args = mock_create.call_args
            assert args[0][0] == "prediction"
            tools = args[1]["tools"]
            assert len(tools) == 9
            assert {tool.name for tool in tools} == {
                "decima_predict",
                "decima_filter_tasks",
                "decima_list_celltypes",
                "grelu_predict",
                "grelu_list_celltypes",
                "list_models",
                "predict_activity",
                "filter_celltypes",
                "list_celltypes",
            }

    @pytest.mark.asyncio
    async def test_predict_activity_dispatcher_decima(self):
        """predict_activity with model='decima' calls Decima."""
        mock_result = {"mean": 0.5, "max": 0.9, "min": 0.1, "std": 0.2}

        with patch("agenticcre.mcp.prediction_server._get_decima") as mock_get:
            mock_mod = MagicMock()
            mock_mod.decima_predict.return_value = mock_result
            mock_get.return_value = mock_mod

            from agenticcre.mcp.prediction_server import predict_activity_mcp
            result = await predict_activity_mcp.handler(
                {"sequence": "ATCG" * 50, "model": "decima"}
            )

            mock_mod.decima_predict.assert_called_once()
            parsed = json.loads(result["content"][0]["text"])
            assert parsed["mean"] == 0.5

    @pytest.mark.asyncio
    async def test_predict_activity_dispatcher_grelu(self):
        """predict_activity with model='grelu-mpra-gosai' calls gReLU."""
        mock_result = {"model": "mpra-gosai", "summary": {"mean": 0.4}}

        with patch("agenticcre.mcp.prediction_server._get_grelu") as mock_get:
            mock_mod = MagicMock()
            mock_mod.grelu_predict.return_value = mock_result
            mock_get.return_value = mock_mod

            from agenticcre.mcp.prediction_server import predict_activity_mcp
            result = await predict_activity_mcp.handler(
                {"sequence": "ATCG" * 50, "model": "grelu-mpra-gosai"}
            )

            # gReLU function called with the suffix-only model name
            mock_mod.grelu_predict.assert_called_once()
            call_kwargs = mock_mod.grelu_predict.call_args.kwargs
            assert call_kwargs.get("model") == "mpra-gosai"

    @pytest.mark.asyncio
    async def test_predict_activity_dispatcher_unknown_model(self):
        """Unknown model raises ValueError."""
        from agenticcre.mcp.prediction_server import predict_activity_mcp
        with pytest.raises(ValueError, match="Unknown model"):
            await predict_activity_mcp.handler(
                {"sequence": "ATCG", "model": "totally-bogus"}
            )

    @pytest.mark.asyncio
    async def test_filter_celltypes_dispatcher_decima(self):
        mock_result = {"target_count": 5, "background_count": 299}
        with patch("agenticcre.mcp.prediction_server._get_decima") as mock_get:
            mock_mod = MagicMock()
            mock_mod.decima_filter_tasks.return_value = mock_result
            mock_get.return_value = mock_mod

            from agenticcre.mcp.prediction_server import filter_celltypes_mcp
            result = await filter_celltypes_mcp.handler(
                {"model": "decima", "target_celltype": "myotome"}
            )
            parsed = json.loads(result["content"][0]["text"])
            assert parsed["target_count"] == 5

    @pytest.mark.asyncio
    async def test_decima_predict_emits_deprecation_warning(self):
        """D-1: legacy decima_predict alias emits DeprecationWarning."""
        import warnings as _w

        with patch("agenticcre.mcp.prediction_server._get_decima") as mock_get:
            mock_mod = MagicMock()
            mock_mod.decima_predict.return_value = {"mean": 0.5}
            mock_get.return_value = mock_mod

            from agenticcre.mcp.prediction_server import decima_predict_mcp
            with _w.catch_warnings(record=True) as caught:
                _w.simplefilter("always")
                await decima_predict_mcp.handler({"sequence": "ATCG"})

            depwarns = [w for w in caught if issubclass(w.category, DeprecationWarning)]
            assert len(depwarns) >= 1
            assert "predict_activity" in str(depwarns[0].message)

    @pytest.mark.asyncio
    async def test_list_celltypes_dispatcher_decima(self):
        mock_result = {"celltypes": ["myotome"], "count": 1}
        with patch("agenticcre.mcp.prediction_server._get_decima") as mock_get:
            mock_mod = MagicMock()
            mock_mod.decima_list_celltypes.return_value = mock_result
            mock_get.return_value = mock_mod

            from agenticcre.mcp.prediction_server import list_celltypes_mcp
            result = await list_celltypes_mcp.handler({"model": "decima"})
            parsed = json.loads(result["content"][0]["text"])
            assert parsed["count"] == 1


# ---------------------------------------------------------------------------
# Optimization server tests
# ---------------------------------------------------------------------------

class TestOptimizationServer:
    """Tests for optimization_server.py."""

    @pytest.mark.asyncio
    async def test_decima_optimize_mcp_uses_slurm(self):
        mock_result = {"best_sequence": "GCTA" * 50, "best_score": 0.7}

        with patch("agenticcre.mcp.optimization_server.execute_with_slurm", new_callable=AsyncMock) as mock_slurm:
            mock_slurm.return_value = mock_result

            from agenticcre.mcp.optimization_server import decima_optimize_mcp
            result = await decima_optimize_mcp.handler({"target_celltype": "myotome"})

            mock_slurm.assert_called_once_with("decima_optimize", {"target_celltype": "myotome"})
            parsed = json.loads(result["content"][0]["text"])
            assert parsed["best_score"] == 0.7

    @pytest.mark.asyncio
    async def test_grelu_optimize_mcp_uses_slurm(self):
        mock_result = {
            "best_sequence": "ATCG" * 50,
            "best_score": 0.6,
            "target_mean_final": 0.9,
            "background_mean_final": 0.3,
            "objective": "log_gap",
            "model": "mpra-gosai",
            "organism": "human",
        }

        with patch("agenticcre.mcp.optimization_server.execute_with_slurm", new_callable=AsyncMock) as mock_slurm:
            mock_slurm.return_value = mock_result

            from agenticcre.mcp.optimization_server import grelu_optimize_mcp
            args = {
                "target_celltype": "HepG2",
                "organism": "human",
                "model": "mpra-gosai",
                "max_iterations": 25,
            }
            result = await grelu_optimize_mcp.handler(args)

            mock_slurm.assert_called_once_with("grelu_optimize", args)
            parsed = json.loads(result["content"][0]["text"])
            assert parsed["model"] == "mpra-gosai"

    @pytest.mark.asyncio
    async def test_ledidi_edit_mcp_uses_slurm(self):
        mock_result = {"edited_sequence": "ATCG" * 50, "num_edits": 5}

        with patch("agenticcre.mcp.optimization_server.execute_with_slurm", new_callable=AsyncMock) as mock_slurm:
            mock_slurm.return_value = mock_result

            from agenticcre.mcp.optimization_server import ledidi_edit_mcp
            result = await ledidi_edit_mcp.handler({"sequence": "GCTA" * 50, "target_celltype": "myotome"})

            mock_slurm.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_similarity_weights_mcp_direct(self):
        """get_similarity_weights is CPU-only, should use execute_direct."""
        mock_result = {"weights": {"neural_crest": 0.8, "notochord": 0.5}}

        with patch("agenticcre.mcp.optimization_server._get_similarity") as mock_get:
            mock_mod = MagicMock()
            mock_mod.get_similarity_weights.return_value = mock_result
            mock_get.return_value = mock_mod

            from agenticcre.mcp.optimization_server import get_similarity_weights_mcp
            result = await get_similarity_weights_mcp.handler({"target_celltype": "myotome"})

            parsed = json.loads(result["content"][0]["text"])
            assert "weights" in parsed

    def test_optimization_server_tool_count(self):
        """Verify the server creates with 13 tools.

        Breakdown: decima_optimize + decima_optimize_seeds + _wait (3) +
        similarity_optimize + get_similarity_weights (2) +
        multi_init_optimize + compare_candidates + rank_candidates (3) +
        grelu_optimize (1, replaces coda_optimize) + ledidi (3) +
        optimize_sequence (D-1 dispatcher, +1) = 13.
        """
        with patch("agenticcre.mcp.optimization_server.create_sdk_mcp_server") as mock_create:
            mock_create.return_value = MagicMock()
            from agenticcre.mcp.optimization_server import create_optimization_server
            create_optimization_server()
            args = mock_create.call_args
            assert args[0][0] == "optimization"
            assert len(args[1]["tools"]) == 13

    @pytest.mark.asyncio
    async def test_optimize_sequence_dispatcher_decima(self):
        """optimize_sequence(model='decima') dispatches to decima_optimize."""
        mock_result = {"best_sequence": "ATCG" * 50, "best_score": 0.7}

        with patch(
            "agenticcre.mcp.optimization_server.execute_with_slurm",
            new_callable=AsyncMock,
        ) as mock_slurm:
            mock_slurm.return_value = mock_result
            from agenticcre.mcp.optimization_server import optimize_sequence_mcp

            await optimize_sequence_mcp.handler(
                {
                    "target_celltype": "myotome",
                    "model": "decima",
                    "objective": "log_gap",
                }
            )

            # Tool routed to decima_optimize, with objective renamed
            # to objective_mode.
            mock_slurm.assert_called_once()
            tool_name, payload = mock_slurm.call_args.args
            assert tool_name == "decima_optimize"
            assert payload.get("objective_mode") == "log_gap"
            assert "model" not in payload  # stripped before dispatch

    @pytest.mark.asyncio
    async def test_optimize_sequence_dispatcher_grelu(self):
        """optimize_sequence(model='grelu-mpra-gosai') -> grelu_optimize."""
        mock_result = {"best_sequence": "GCTA" * 50, "best_score": 0.6}

        with patch(
            "agenticcre.mcp.optimization_server.execute_with_slurm",
            new_callable=AsyncMock,
        ) as mock_slurm:
            mock_slurm.return_value = mock_result
            from agenticcre.mcp.optimization_server import optimize_sequence_mcp

            await optimize_sequence_mcp.handler(
                {
                    "target_celltype": "HepG2",
                    "model": "grelu-mpra-gosai",
                    "organism": "human",
                }
            )

            mock_slurm.assert_called_once()
            tool_name, payload = mock_slurm.call_args.args
            assert tool_name == "grelu_optimize"
            assert payload.get("model") == "mpra-gosai"

    @pytest.mark.asyncio
    async def test_optimize_sequence_dispatcher_unknown_model(self):
        from agenticcre.mcp.optimization_server import optimize_sequence_mcp
        with pytest.raises(ValueError, match="Unknown model"):
            await optimize_sequence_mcp.handler(
                {"target_celltype": "myotome", "model": "totally-bogus"}
            )

    @pytest.mark.asyncio
    async def test_decima_optimize_emits_deprecation_warning(self):
        """D-1: legacy decima_optimize alias emits DeprecationWarning."""
        import warnings as _w

        with patch(
            "agenticcre.mcp.optimization_server.execute_with_slurm",
            new_callable=AsyncMock,
        ) as mock_slurm:
            mock_slurm.return_value = {"best_sequence": "ATCG", "best_score": 0.5}

            from agenticcre.mcp.optimization_server import decima_optimize_mcp
            with _w.catch_warnings(record=True) as caught:
                _w.simplefilter("always")
                await decima_optimize_mcp.handler({"target_celltype": "myotome"})

            depwarns = [w for w in caught if issubclass(w.category, DeprecationWarning)]
            assert len(depwarns) >= 1
            assert "optimize_sequence" in str(depwarns[0].message)


# ---------------------------------------------------------------------------
# Analysis server tests
# ---------------------------------------------------------------------------

class TestAnalysisServer:
    """Tests for analysis_server.py."""

    @pytest.mark.asyncio
    async def test_jaspar_scan_mcp(self):
        mock_result = {"motifs": [{"tf_name": "SOX2"}], "n_motifs": 1}

        with patch("agenticcre.mcp.analysis_server._get_jaspar") as mock_get:
            mock_mod = MagicMock()
            mock_mod.jaspar_scan.return_value = mock_result
            mock_get.return_value = mock_mod

            from agenticcre.mcp.analysis_server import jaspar_scan_mcp
            result = await jaspar_scan_mcp.handler({"sequence": "ATCG" * 50})

            parsed = json.loads(result["content"][0]["text"])
            assert parsed["n_motifs"] == 1

    def test_jaspar_scan_mcp_top_n_says_which_hits_it_keeps(self):
        """The live agent reads this schema and never reads the docstring.

        ``top_n`` keeps the hits with the lowest p-values (#469). Both
        agent-facing schemas of the tool, this one and the SDK one in
        ``jaspar_tools``, must say so. A schema that only says "maximum
        number of hits" leaves the agent to assume the first hits survive.
        """
        from agenticcre.mcp.analysis_server import jaspar_scan_mcp
        from agenticcre.sdk.tools.jaspar_tools import JASPAR_TOOL_SCHEMAS

        sdk = next(s for s in JASPAR_TOOL_SCHEMAS if s["name"] == "jaspar_scan")
        texts = {
            "MCP schema": jaspar_scan_mcp.input_schema["properties"]["top_n"][
                "description"
            ],
            "SDK schema": sdk["input_schema"]["properties"]["top_n"]["description"],
        }

        for layer, text in texts.items():
            assert "ranked by p-value" in text, f"{layer}: {text!r}"
            assert "most significant" in text, f"{layer}: {text!r}"
            assert "n_hits_before_top_n" in text, f"{layer}: {text!r}"

    @pytest.mark.asyncio
    async def test_polygraph_score_mcp(self):
        mock_result = {"scores": [{"naturalness": 0.7}], "mean_naturalness": 0.7}

        with patch("agenticcre.mcp.analysis_server._get_polygraph") as mock_get:
            mock_mod = MagicMock()
            mock_mod.polygraph_score.return_value = mock_result
            mock_get.return_value = mock_mod

            from agenticcre.mcp.analysis_server import polygraph_score_mcp
            # organism is a required field of the schema, so the
            # schema-conformant call shape now carries it.
            result = await polygraph_score_mcp.handler(
                {"sequences": ["ATCG" * 50], "organism": "zebrafish"}
            )

            parsed = json.loads(result["content"][0]["text"])
            assert parsed["mean_naturalness"] == 0.7

    def test_polygraph_score_mcp_reference_set_schema(self):
        """The agent-facing @tool schema must match the real CRE-catalog
        reference sets registered in POLYGRAPH_TOOL_SCHEMAS — Task 5 deleted
        zebrafish_promoters/zebrafish_enhancers, so this schema must not
        still advertise them (they fail closed on every call)."""
        from agenticcre.mcp.analysis_server import polygraph_score_mcp

        ref = polygraph_score_mcp.input_schema["properties"]["reference_set"]
        assert ref["default"] == "zebrafish_cre_catalog"
        assert "zebrafish_cre_catalog" in ref["enum"]
        assert "zebrafish_promoters" not in ref["enum"]
        assert "zebrafish_enhancers" not in ref["enum"]

        # Every set in that enum is zebrafish and there is no mammalian one,
        # so the design's organism must be declared alongside it. A benchmark
        # run called this tool with args {"sequences": [...]} only, and a
        # human design came back with a zebrafish naturalness number labelled
        # reference_available: true.
        organism = polygraph_score_mcp.input_schema["properties"]["organism"]
        assert set(organism["enum"]) == {"zebrafish", "human", "mouse"}
        assert "organism" in polygraph_score_mcp.input_schema["required"]

    def test_polygraph_score_mcp_embedding_model_removed(self):
        """embedding_model is a no-op in the engine-backed adapter (the
        engine always uses k-mer embeddings internally) — it should not be
        advertised as a live knob in the agent-facing schema."""
        from agenticcre.mcp.analysis_server import polygraph_score_mcp

        assert "embedding_model" not in polygraph_score_mcp.input_schema["properties"]

    @pytest.mark.asyncio
    async def test_fimo_scan_mcp(self):
        """PR-E.2: fimo_scan MCP wrapper returns canonical schema."""
        mock_result = {
            "matches": [
                {
                    "motif_id": "HOCOMOCO_v12.MA0512.2",
                    "tf_name": "PAX2",
                    "position": 10,
                    "strand": "+",
                    "score": 12.34,
                    "p_value": 9.5e-5,
                    "matched_sequence": "AGGTTC",
                }
            ],
            "metadata": {
                "motif_db": "hocomoco_v12",
                "p_threshold": 1e-4,
                "organism": "zebrafish",
                "n_motifs_scanned": 1,
                "n_matches": 1,
                "sequence_length": 100,
                "coverage_caveat": "Absence... does NOT mean...",
            },
        }
        with patch("agenticcre.mcp.analysis_server._get_fimo") as mock_get:
            mock_mod = MagicMock()
            mock_mod.fimo_scan.return_value = mock_result
            mock_get.return_value = mock_mod

            from agenticcre.mcp.analysis_server import fimo_scan_mcp
            result = await fimo_scan_mcp.handler({
                "sequence": "ACGT" * 25,
                "motif_db": "hocomoco_v12",
            })

            parsed = json.loads(result["content"][0]["text"])
            assert result.get("isError", False) is False
            assert parsed["matches"][0]["tf_name"] == "PAX2"
            assert "coverage_caveat" in parsed["metadata"]

    @pytest.mark.asyncio
    async def test_fimo_scan_mcp_handles_missing_data(self):
        """PR-E.2: when fimo_scan raises FileNotFoundError, the MCP wrapper
        returns the canonical schema with the error in metadata (instead of
        crashing the agent)."""
        with patch("agenticcre.mcp.analysis_server._get_fimo") as mock_get:
            mock_mod = MagicMock()
            mock_mod.fimo_scan.side_effect = FileNotFoundError(
                "AGENTICCRE_HOCOMOCO_V12_PWM_DIR is unset"
            )
            mock_mod.COVERAGE_CAVEAT = "Absence... NOT mean... bind..."
            mock_get.return_value = mock_mod

            from agenticcre.mcp.analysis_server import fimo_scan_mcp
            result = await fimo_scan_mcp.handler({
                "sequence": "ACGT" * 25,
                "motif_db": "hocomoco_v12",
            })

            parsed = json.loads(result["content"][0]["text"])
            assert result["isError"] is True
            assert parsed["matches"] == []
            assert parsed["metadata"]["motif_db_is_real"] is False
            assert "error" in parsed["metadata"]
            assert "coverage_caveat" in parsed["metadata"]

    @pytest.mark.asyncio
    async def test_classify_tfs_mcp(self):
        """PR-E.2: classify_tfs MCP wrapper returns the canonical schema."""
        mock_result = {
            "classifications": [
                {
                    "tf": "gata1a",
                    "organism": "zebrafish",
                    "class": "celltype-specific",
                    "celltypes": ["erythroid"],
                    # Schema v2: no citation field. Blocker B1(a).
                    "evidence_basis": "uncited_curated_assertion",
                    "evidence_caveat": "UNCITED CURATED ASSERTION. ...",
                    "source": "tf_roles_yaml",
                    "matched_celltype": True,
                    "notes": "",
                }
            ],
            "metadata": {
                "yaml_version": "2",
                "organism": "zebrafish",
                "n_in_yaml": 1,
                "n_pubmed_fallback": 0,
                "n_unknown": 0,
                "citations_available": False,
                "n_citation_fields_dropped": 0,
            },
        }
        with patch(
            "agenticcre.mcp.analysis_server._get_tf_classifier"
        ) as mock_get:
            mock_mod = MagicMock()
            mock_mod.classify_tfs.return_value = mock_result
            mock_get.return_value = mock_mod

            from agenticcre.mcp.analysis_server import classify_tfs_mcp
            result = await classify_tfs_mcp.handler({
                "tf_list": ["gata1a"],
                "organism": "zebrafish",
                "celltype": "erythroid",
            })

            parsed = json.loads(result["content"][0]["text"])
            assert parsed["classifications"][0]["tf"] == "gata1a"
            assert parsed["metadata"]["n_in_yaml"] == 1

    def test_analysis_server_tool_count(self):
        """Verify tool count: 12 base + compute_qc_score (M4) + fimo_scan +
        classify_tfs (PR-E.2) + score_motif_windows (biologist-peaks-distal)
        + pareto_rank (MHB-demo) = 17."""
        with patch("agenticcre.mcp.analysis_server.create_sdk_mcp_server") as mock_create:
            mock_create.return_value = MagicMock()
            from agenticcre.mcp.analysis_server import create_analysis_server
            create_analysis_server()
            args = mock_create.call_args
            assert args[0][0] == "analysis"
            assert len(args[1]["tools"]) == 17  # +pareto_rank (MHB-demo 2026-06-09)


# ---------------------------------------------------------------------------
# Discovery server tests
# ---------------------------------------------------------------------------

class TestDiscoveryServer:
    """Tests for discovery_server.py."""

    @pytest.mark.asyncio
    async def test_atlas_search_forwards_arguments_accepted_by_backend(self, monkeypatch):
        from agenticcre.mcp import discovery_server

        def flexible_search(species, **filters):
            return {"species": species, "filters": filters}

        monkeypatch.setattr(discovery_server._get_atlas(), "atlas_search", flexible_search)
        result = await discovery_server.atlas_search_mcp.handler({"species": "mouse", "query": "heart"})
        assert json.loads(result["content"][0]["text"]) == {"species": "mouse", "filters": {"query": "heart"}}

    @pytest.mark.asyncio
    async def test_de_analysis_mcp(self):
        mock_result = {"de_genes": [{"gene": "myod1", "logfc": 3.2}]}

        with patch("agenticcre.mcp.discovery_server._get_de") as mock_get:
            mock_mod = MagicMock()
            mock_mod.de_analysis.return_value = mock_result
            mock_get.return_value = mock_mod

            from agenticcre.mcp.discovery_server import de_analysis_mcp
            result = await de_analysis_mcp.handler({"celltype": "myotome"})

            parsed = json.loads(result["content"][0]["text"])
            assert parsed["de_genes"][0]["gene"] == "myod1"

    @pytest.mark.asyncio
    async def test_extract_promoters_mcp(self):
        mock_result = {"promoters": [{"gene": "myod1", "sequence": "ATCG" * 50}]}

        with patch("agenticcre.mcp.discovery_server._get_promoter") as mock_get:
            mock_mod = MagicMock()
            mock_mod.extract_promoters.return_value = mock_result
            mock_get.return_value = mock_mod

            from agenticcre.mcp.discovery_server import extract_promoters_mcp
            result = await extract_promoters_mcp.handler({"genes": ["myod1"]})

            parsed = json.loads(result["content"][0]["text"])
            assert len(parsed["promoters"]) == 1

    def test_discovery_server_registers_expression_tools(self):
        with patch("agenticcre.mcp.discovery_server.create_sdk_mcp_server") as mock_create:
            mock_create.return_value = MagicMock()
            from agenticcre.mcp.discovery_server import create_discovery_server
            create_discovery_server()
            args = mock_create.call_args
            assert args[0][0] == "discovery"
            tools = args[1]["tools"]
            assert len(tools) == 20
            # SdkMcpTool exposes the REGISTERED tool name, which is what the
            # agent actually calls -- not the wrapper function's __name__.
            names = {t.name for t in tools}
            for required in (
                "census_browse",
                "census_de_genes",
                "census_validate_expression",
                "zebrahub_list_datasets",
                "zebrahub_list_celltypes",
                "zebrahub_de_genes",
            ):
                assert required in names, (
                    f"{required} is not registered on discovery; registered: {sorted(names)}"
                )


# ---------------------------------------------------------------------------
# MCP package init tests
# ---------------------------------------------------------------------------

class TestMCPInit:
    """Tests for mcp/__init__.py."""

    def test_create_all_servers(self):
        with patch("agenticcre.mcp.create_prediction_server") as mock_pred, \
             patch("agenticcre.mcp.create_optimization_server") as mock_opt, \
             patch("agenticcre.mcp.create_analysis_server") as mock_ana, \
             patch("agenticcre.mcp.create_discovery_server") as mock_disc, \
             patch("agenticcre.mcp.create_synthesis_server") as mock_synth, \
             patch("agenticcre.mcp.create_mammalian_server") as mock_mammalian:

            mock_pred.return_value = MagicMock()
            mock_opt.return_value = MagicMock()
            mock_ana.return_value = MagicMock()
            mock_disc.return_value = MagicMock()
            mock_synth.return_value = MagicMock()
            mock_mammalian.return_value = MagicMock()

            from agenticcre.mcp import create_all_servers
            servers = create_all_servers()

            assert len(servers) == 6  # M3 adds synthesis; mammalian track adds mammalian
            assert "prediction" in servers
            assert "optimization" in servers
            assert "analysis" in servers
            assert "discovery" in servers
            assert "synthesis" in servers
            assert "mammalian" in servers


# ---------------------------------------------------------------------------
# Error propagation tests
# ---------------------------------------------------------------------------

class TestErrorPropagation:
    """Tests that tool errors propagate correctly through MCP wrappers."""

    @pytest.mark.asyncio
    async def test_tool_error_propagates(self):
        """Tool errors should propagate as exceptions, not be silently swallowed."""
        with patch("agenticcre.mcp.prediction_server._get_decima") as mock_get:
            mock_mod = MagicMock()
            mock_mod.decima_predict.side_effect = ValueError("Invalid sequence")
            mock_get.return_value = mock_mod

            from agenticcre.mcp.prediction_server import decima_predict_mcp
            with pytest.raises(ValueError, match="Invalid sequence"):
                await decima_predict_mcp.handler({"sequence": "INVALID"})

    @pytest.mark.asyncio
    async def test_slurm_error_propagates(self):
        """SLURM execution errors should propagate."""
        with patch("agenticcre.mcp.optimization_server.execute_with_slurm", new_callable=AsyncMock) as mock_slurm:
            mock_slurm.side_effect = RuntimeError("SLURM timeout")

            from agenticcre.mcp.optimization_server import decima_optimize_mcp
            with pytest.raises(RuntimeError, match="SLURM timeout"):
                await decima_optimize_mcp.handler({"target_celltype": "myotome"})


@pytest.fixture(autouse=True)
def _direct_prediction_test_router(monkeypatch, tmp_path):
    from agenticcre.mcp import slurm_wrapper
    from agenticcre.sdk.execution import ExecutionMode, ExecutionRouter

    monkeypatch.setattr(slurm_wrapper, "_router", ExecutionRouter(mode=ExecutionMode.DIRECT, output_dir=tmp_path))


@pytest.mark.parametrize("tool_name", ["decima_predict_mcp", "predict_activity_mcp"])
def test_prediction_schema_exposes_construct_and_per_task_controls(tool_name):
    from agenticcre.mcp import prediction_server as ps
    props = getattr(ps, tool_name).input_schema["properties"]
    assert props["legacy_scaffold"]["type"] == "boolean"
    assert props["return_full"]["type"] == "boolean"
    assert "removes minP" in props["cargo_seq"]["description"]


def test_prediction_dispatch_preserves_per_task_request_and_provenance(monkeypatch):
    from agenticcre.mcp import prediction_server as ps
    fake = MagicMock()
    fake.decima_predict.return_value = {"predictions": [2., 1.], "scaffold": "legacy"}
    monkeypatch.setattr(ps, "_get_decima", lambda: fake)
    result = ps._dispatch_predict(dict(sequence="ACGT", model="decima", return_full=True, legacy_scaffold=True))
    fake.decima_predict.assert_called_once_with(sequence="ACGT", return_full=True, legacy_scaffold=True)
    assert result == {"predictions": [2., 1.], "scaffold": "legacy"}


@pytest.mark.parametrize("tool_name", ["decima_optimize_mcp", "decima_optimize_seeds_mcp", "optimize_sequence_mcp"])
def test_optimization_schema_exposes_explicit_legacy_scaffold(tool_name):
    from agenticcre.mcp import optimization_server as os
    props = getattr(os, tool_name).input_schema["properties"]
    assert props["legacy_scaffold"]["type"] == "boolean"
    assert "removes minP" in props["cargo_seq"]["description"]


@pytest.mark.asyncio
@pytest.mark.parametrize("tool_name", ["decima_predict_mcp", "predict_activity_mcp"])
async def test_prediction_mcp_returns_actual_per_task_vector(monkeypatch, tool_name):
    import numpy as np
    from agenticcre.mcp import prediction_server as ps
    from agenticcre.sdk.tools import decima_tools as dt
    class Fake:
        def predict_activity(self, **kwargs):
            return np.array([3., 1., 7.])
    monkeypatch.setattr(dt, "get_tools_instance", lambda **kw: Fake())
    monkeypatch.setattr(ps, "_get_decima", lambda: dt)
    async def direct(name, payload, direct_handler=None, **kwargs):
        return direct_handler(name, payload)
    monkeypatch.setattr(ps, "execute_with_slurm", direct)
    payload = await getattr(ps, tool_name).handler({"sequence": "ACGT", "return_full": True})
    assert json.loads(payload["content"][0]["text"])["predictions"] == [3., 1., 7.]


def test_grelu_prediction_ignores_false_decima_schema_defaults(monkeypatch):
    from agenticcre.mcp import prediction_server as ps
    fake = MagicMock()
    fake.grelu_predict.return_value = {"summary": {"mean": 1.}}
    monkeypatch.setattr(ps, "_get_grelu", lambda: fake)
    result = ps._dispatch_predict(dict(sequence="ACGT", model="grelu-catlas", return_full=False, legacy_scaffold=False))
    fake.grelu_predict.assert_called_once_with(sequence="ACGT", model="catlas")
    assert result == {"summary": {"mean": 1.}}


@pytest.mark.parametrize("flag", ["return_full", "legacy_scaffold"])
def test_grelu_prediction_rejects_explicit_decima_controls(flag):
    from agenticcre.mcp import prediction_server as ps
    with pytest.raises(ValueError, match="supported only for Decima"):
        ps._dispatch_predict(dict(sequence="ACGT", model="grelu-catlas", **{flag: True}))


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
