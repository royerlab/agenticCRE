"""Bounded offline acceptance for analysis, discovery, and synthesis MCP tools.

Fixtures check dispatch and transport contracts, not scientific correctness.
Backend probes replace only costly/external SDK functions in a child process.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import json
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agenticcre.mcp.server_runner import get_stdio_mcp_configs
from agenticcre.tool_results import tool_call_outcome


RUNNER = Path(__file__).with_name("data_mcp_backend_runner.py")
MARKER = "offline boundary failed: "

# Tool, non-default arguments, backend function. Every argument should reach
# its production handler; for compare_to_literature the list is expanded there.
ANALYSIS = [
    ("jaspar_scan", {"sequence": "ACGTACGT", "top_n": 2, "pval_threshold": 0.01}, "jaspar_scan"),
    ("get_jaspar_motif_info", {"motif_id": "MA0004.1"}, "get_jaspar_motif_info"),
    ("summarize_motif_hits", {"motifs": [{"tf_name": "MYOD1"}]}, "summarize_motif_hits"),
    ("tfmodisco_discover", {"sequences": ["ACGT"], "top_n_patterns": 3, "min_seqlets": 2}, "tfmodisco_discover"),
    ("interpret_tfmodisco_results", {"patterns": [{"name": "p0"}], "compare_to_jaspar": False}, "interpret_tfmodisco_results"),
    ("validate_motifs", {"motifs": [{"tf_name": "MYOD1"}], "target_celltype": "myotome", "species": "mouse"}, "validate_motifs"),
    ("get_known_markers", {"target_celltype": "myotome", "species": "mouse"}, "get_known_markers"),
    ("compare_to_literature", {"tf_list": ["MYOD1"], "target_celltype": "myotome", "species": "mouse"}, "compare_to_literature"),
    ("polygraph_score", {"sequences": ["ACGT"], "reference_set": "zebrafish_atac", "organism": "zebrafish"}, "polygraph_score"),
    ("compare_naturalness", {"designed_sequences": ["ACGT"], "reference_sequences": ["TGCA"], "embedding_model": "kmer"}, "compare_naturalness"),
    ("quick_ood_score", {"sequences": ["ACGT"], "reference_set": "fixture.tsv", "k": 3, "organism": "zebrafish"}, "quick_ood_score"),
    ("batch_ood_analysis", {"designed_sequences": ["ACGT"], "reference_set": "fixture.tsv", "output_dir": "/tmp/data-mcp-probe", "k": 3}, "batch_ood_analysis"),
    ("fimo_scan", {"sequence": "ACGT", "p_threshold": 0.01, "organism": "mouse"}, "fimo_scan"),
    ("classify_tfs", {"tf_list": ["MYOD1"], "organism": "mouse", "celltype": "muscle"}, "classify_tfs"),
    ("score_motif_windows", {"sequence": "ACGTACGT", "organism": "mouse", "window": 4, "stride": 2, "top_k": 2}, "score_motif_windows"),
]
DISCOVERY = [
    ("atlas_search", {"species": "mouse", "modality": "ATAC"}, "atlas_search"),
    ("atlas_info", {"atlas_id": "fixture", "species": "mouse"}, "atlas_info"),
    ("atlas_check_local", {"atlas_id": "fixture", "species": "mouse", "modality": "ATAC"}, "atlas_check_local"),
    ("atlas_download", {"atlas_id": "fixture", "species": "mouse", "force": True, "output_dir": "/tmp/data-mcp-probe"}, "atlas_download"),
    ("list_available_species", {}, "list_available_species"),
    ("atac_check_availability", {"atlas_id": "fixture", "timepoint": "15somites"}, "atac_check_availability"),
    ("atac_peaks_near_tss", {"genes": ["myod1"], "timepoint": "15somites", "window": 1500}, "atac_peaks_near_tss"),
    ("refine_promoter_boundaries", {"promoters": [{"gene": "myod1"}], "atac_peaks": [], "extend_to_peak": False}, "refine_promoter_boundaries"),
    ("de_analysis", {"celltype": "myotome", "timepoint": "24hpf", "top_n": 7, "method": "wilcoxon"}, "de_analysis"),
    ("list_available_celltypes", {"timepoint": "24hpf"}, "list_available_celltypes"),
    ("extract_promoters", {"genes": ["myod1"], "species": "mouse", "upstream": 900, "downstream": 100}, "extract_promoters"),
    ("extract_genomic_sequences", {"regions": [{"chrom": "chr1", "start": 1, "end": 5}], "species": "mouse", "one_based": True}, "extract_genomic_sequences"),
    ("get_tss_coordinates", {"genes": ["myod1"], "species": "mouse"}, "get_tss_coordinates"),
    ("census_browse", {"organism": "mouse", "tissue": "muscle tissue", "top_n": 7}, "census_browse"),
    ("census_validate_expression", {"gene_ids": ["Myod1"], "target_celltype": "muscle cell", "organism": "mouse", "max_cells": 7}, "census_validate_expression"),
    ("zebrahub_list_datasets", {}, "zebrahub_list_datasets"),
    ("zebrahub_list_celltypes", {"dataset": "fixture-rna", "timepoint": "16hpf"}, "zebrahub_list_celltypes"),
    ("zebrahub_de_genes", {"dataset": "fixture-rna", "timepoint": "16hpf", "target_celltype": "heart",
                           "off_target_celltypes": ["somite"], "max_cells": 24, "top_n": 3}, "zebrahub_de_genes"),
    ("census_de_genes", {"target_celltype": "muscle cell", "organism": "mouse", "n_genes": 7}, "census_de_genes"),
    ("peaks_from_de_genes", {"genes": ["MYOD1"], "organism": "zebrafish", "min_z": 2.5}, "peaks_from_de_genes"),
]


# Independent public response assertions, one distinctive data field per tool.
RESULT_CONTRACT = {
    "jaspar_scan": ("motifs", 0, "tf_name", "MYOD1"),
    "get_jaspar_motif_info": ("consensus", "ACGT"),
    "summarize_motif_hits": ("n_motifs", 1),
    "tfmodisco_discover": ("patterns", 0, "name", "pattern_0"),
    "interpret_tfmodisco_results": ("interpretations", 0, "pattern", "pattern_0"),
    "validate_motifs": ("validations", 0, "known", True),
    "get_known_markers": ("markers", 0, "MYOD1"),
    "compare_to_literature": ("is_known_marker", True),
    "polygraph_score": ("scores", 0, 0.75),
    "compare_naturalness": ("designed_mean", 0.75),
    "quick_ood_score": ("scores", 0, "ood_percentile", 0.2),
    "batch_ood_analysis": ("n_sequences", 1),
    "fimo_scan": ("matches", 0, "start", 2),
    "classify_tfs": ("classifications", 0, "role", "activator"),
    "score_motif_windows": ("windows", 0, "score", 1.2),
    "atlas_search": ("atlases", 0, "id", "fixture"),
    "atlas_info": ("modalities", 0, "RNA"),
    "atlas_check_local": ("ready_to_use", True),
    "atlas_download": ("status", "download_required"),
    "list_available_species": ("species", 0, "species", "zebrafish"),
    "atac_check_availability": ("timepoint", "15somites"),
    "atac_peaks_near_tss": ("peaks", 0, "end", 200),
    "refine_promoter_boundaries": ("promoters", 0, "start", 100),
    "de_analysis": ("genes", 0, "log_fold_change", 2.0),
    "list_available_celltypes": ("celltypes", 0, "myotome"),
    "extract_promoters": ("promoters", 0, "sequence", "ACGT"),
    "extract_genomic_sequences": ("sequences", 0, "sequence", "ACGT"),
    "get_tss_coordinates": ("coordinates", 0, "position", 100),
    "census_browse": ("celltypes", 0, "n_cells", 42),
    "census_validate_expression": ("genes", 0, "mean", 1.0),
    "zebrahub_list_datasets": ("datasets", 0, "dataset_id", "fixture-rna"),
    "zebrahub_list_celltypes": ("cell_type_counts", "heart", 12),
    "zebrahub_de_genes": ("top_genes", 0, "feature_name", "fixture_gene"),
    "census_de_genes": ("genes", 0, "log_fold_change", 2.0),
    "peaks_from_de_genes": ("peaks", 0, "max_z", 4.0),
}


@asynccontextmanager
async def data_session(server, tmp_path, *, patched=False, failure=False, session_dir=None, backend_mode=None):
    config = get_stdio_mcp_configs()[server]
    config["env"].update({"XDG_CACHE_HOME": str(tmp_path / "cache"),
                          "DATA_MCP_BACKEND_MODE": backend_mode or ("failure" if failure else "success")})
    if session_dir is not None:
        config["env"]["AGENTICCRE_SESSION_DIR"] = str(session_dir)
    if patched:
        config["args"] = [str(RUNNER), server]
    async with stdio_client(StdioServerParameters(**config)) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


def data_payload(result, *, error=False):
    wire = result.model_dump(by_alias=True)
    assert wire.get("isError", False) is error, wire
    assert tool_call_outcome({"tool_output": wire}) == ("failure" if error else "success")
    return json.loads(result.content[0].text)


@pytest.mark.asyncio
@pytest.mark.parametrize("server,cases", [("analysis", ANALYSIS), ("discovery", DISCOVERY)])
async def test_data_backend_dispatch_and_failures_stdio(server, cases, tmp_path):
    async def check():
        async with data_session(server, tmp_path, patched=True) as session:
            inventory = {tool.name: tool for tool in (await session.list_tools()).tools}
            expected_names = {item[0] for item in cases}
            if server == "analysis":
                expected_names |= {"compute_qc_score", "pareto_rank"}
            assert set(inventory) == expected_names
            for name, args, function in cases:
                schema = inventory[name].model_dump(by_alias=True)["inputSchema"]
                assert set(schema.get("required", ())) <= set(args)
                assert set(args) <= set(schema["properties"])
                result = data_payload(await session.call_tool(name, args))
                probe = result["summary"] if name == "batch_ood_analysis" else result
                if name == "compare_to_literature":
                    probe = result["comparisons"][0]
                    assert result["n_comparisons"] == 1
                    assert probe["received"] == {"tf_name": "MYOD1", "target_celltype": "myotome", "species": "mouse"}
                else:
                    assert probe["received"] == args, (name, probe)
                assert probe["boundary_tool"] == function
                *path, expected = RESULT_CONTRACT[name]
                value = probe
                for part in path:
                    value = value[part]
                assert value == expected, (name, probe)
            if server == "discovery":
                for name in ("atlas_search", "list_available_species",
                             "atac_check_availability", "list_available_celltypes", "census_browse"):
                    empty = data_payload(await session.call_tool(name, {}))
                    assert empty["received"] == {} and empty["boundary_tool"] == name
        async with data_session(server, tmp_path, patched=True, failure=True) as session:
            for name, args, function in cases:
                result = await session.call_tool(name, args)
                wire = result.model_dump(by_alias=True)
                assert wire.get("isError", False) is True, (name, wire)
                assert MARKER + function in json.dumps(wire), (name, wire)
                assert tool_call_outcome({"tool_output": wire}) == "failure"
            if server == "discovery":
                for name in ("atlas_search", "list_available_species",
                             "atac_check_availability", "list_available_celltypes", "census_browse"):
                    wire = (await session.call_tool(name, {})).model_dump(by_alias=True)
                    assert wire.get("isError", False), (name, wire)
    await asyncio.wait_for(check(), timeout=120)


@pytest.mark.asyncio
async def test_data_batch_ood_status_failures_stdio(tmp_path):
    args = next(args for name, args, _ in ANALYSIS if name == "batch_ood_analysis")
    for mode, expected in (("failed_status", "failed"), ("cancelled_status", "cancelled")):
        async with data_session("analysis", tmp_path, patched=True, backend_mode=mode) as session:
            result = data_payload(await session.call_tool("batch_ood_analysis", args), error=True)
            assert result["status"] == expected
            assert "error" not in result
    async with data_session("analysis", tmp_path, patched=True, backend_mode="scientific_metric") as session:
        result = data_payload(await session.call_tool("batch_ood_analysis", args))
        assert result["error"] == 0.03 and result["status"] == "completed"
        assert result["summary"]["n_sequences"] == 1


@pytest.mark.asyncio
async def test_data_local_analysis_dispatch_and_errors_stdio(tmp_path):
    async def check():
        async with data_session("analysis", tmp_path) as session:
            inventory = {tool.name for tool in (await session.list_tools()).tools}
            assert {"compute_qc_score", "pareto_rank"} <= inventory
            qc = data_payload(await session.call_tool("compute_qc_score", {
                "sequence": "ACGT" * 10, "target_mean": 2.0, "background_mean": 0.1,
                "target_celltype": "myotome", "timepoint": "24hpf",
            }))
            assert qc["target_celltype"] == "myotome"
            assert qc["metrics"]["target_mean"] == 2.0
            ranked = data_payload(await session.call_tool("pareto_rank", {
                "population": [{"seq_id": "fixture", "target_mean": 2.0, "background_mean": 0.1}],
                "target_floor": 1.0,
            }))
            assert ranked["picks"]["max_activity"] == "fixture"
            for name, args in (("compute_qc_score", {"sequence": "BAD"}),
                               ("pareto_rank", {"population": [{"seq_id": "bad", "target_mean": "NaN", "background_mean": 0.1}]})):
                wire = (await session.call_tool(name, args)).model_dump(by_alias=True)
                assert wire.get("isError", False), (name, wire)
    await asyncio.wait_for(check(), timeout=45)


@pytest.mark.asyncio
@pytest.mark.parametrize("motif_db", ["hocomoco_v12", "vierstra_v2"])
async def test_fimo_database_load_failures_stdio(tmp_path, monkeypatch, motif_db):
    """Real loader failures remain failures across the agent-facing transport."""
    pwm_dir = tmp_path / "pwms"
    pwm_dir.mkdir()
    monkeypatch.setenv(f"AGENTICCRE_{motif_db.upper()}_PWM_DIR", str(pwm_dir))
    args = {"sequence": "C" * 40, "motif_db": motif_db, "p_threshold": 1e-2}

    async def check():
        async with data_session("analysis", tmp_path) as session:
            for malformed, message in (
                (False, "No .meme files"),
                (True, "No readable MEME motifs"),
            ):
                if malformed:
                    (pwm_dir / "broken.meme").write_text("not a MEME motif")
                response = await session.call_tool("fimo_scan", args)
                wire = response.model_dump(by_alias=True)
                assert wire.get("isError") is True, wire
                assert tool_call_outcome({"tool_output": wire}) == "failure"
                assert message in response.content[0].text
                assert str(pwm_dir) in response.content[0].text

            # A readable uniform PWM tests windows but produces no matches
            # at this threshold; it must still be a successful tool call.
            (pwm_dir / "valid.meme").write_text(
                "MEME version 4\nMOTIF fixture FIXTURE_TF\n"
                "letter-probability matrix: alength= 4 w= 2\n"
                "0.25 0.25 0.25 0.25\n0.25 0.25 0.25 0.25\n"
            )
            result = data_payload(await session.call_tool("fimo_scan", args))
            assert result["matches"] == []
            assert result["metadata"]["n_motifs_scanned"] == 1
            assert result["metadata"]["n_tests"] == 78
            assert result["metadata"]["motif_db_is_real"] is True

            filtered = data_payload(await session.call_tool(
                "fimo_scan", {**args, "tf_filter": ["ABSENT_TF"]}
            ))
            assert filtered["matches"] == []
            assert filtered["metadata"]["n_motifs_scanned"] == 0
            assert filtered["metadata"]["n_tests"] == 0

    await asyncio.wait_for(check(), timeout=45)


@pytest.mark.asyncio
async def test_data_synthesis_artifacts_and_errors_stdio(tmp_path):
    session_dir = tmp_path / "session"
    session_dir.mkdir()
    (session_dir / "metadata.json").write_text(json.dumps({"session_id": "offline-fixture", "goal": "transport acceptance"}))
    (session_dir / "observation_log.jsonl").write_text("\n".join(json.dumps(row) for row in (
        {"step": 1, "tool": "optimize_sequence", "risk_tier": "HIGH", "reasoning": "fixture", "success": True},
        {"step": 2, "tool": "compute_qc_score", "risk_tier": "LOW", "reasoning": "fixture", "success": True},
    )) + "\n")
    (session_dir / "qc_report.json").write_text(json.dumps({"overall_status": "PASS", "composite_score": 0.9,
                                                               "target_celltype": "myotome", "metrics": {}}))
    (session_dir / "fixture.fa").write_text(">fixture\nACGT\n")
    (session_dir / "fixture_trajectory.csv").write_text("step,score\n1,1.0\n")

    async def check():
        async with data_session("synthesis", tmp_path, session_dir=session_dir) as session:
            inventory = {tool.name for tool in (await session.list_tools()).tools}
            assert inventory == {"record_step", "report_subagent", "verification_subagent",
                                 "read_session_report", "write_session_report"}
            recorded = data_payload(await session.call_tool("record_step", {
                "role": "biologist", "reasoning": "Check the local fixture", "intended_tool": "report_subagent",
                "intended_args_summary": "session fixture",
            }))
            assert recorded["status"] == "recorded"
            assert Path(recorded["written_to"]) == session_dir / "biologist_reasoning.jsonl"
            assert json.loads((session_dir / "biologist_reasoning.jsonl").read_text())["reasoning"] == "Check the local fixture"
            report_path = session_dir / "nested" / "report.md"
            report = data_payload(await session.call_tool("report_subagent", {
                "session_dir": str(session_dir), "output_path": "nested/report.md",
            }))
            assert report["report_path"] == str(report_path)
            assert report["observation_count"] == 2 and report["qc_present"]
            assert "offline-fixture" in report_path.read_text()
            verified = data_payload(await session.call_tool("verification_subagent", {
                "session_dir": str(session_dir), "output_path": "nested/verification.md",
            }))
            assert verified["verdict"] == "ACCEPT"
            assert Path(verified["report_path"]).is_file()
            saved = data_payload(await session.call_tool("write_session_report", {
                "report_name": "biologist_report.json", "report": {"fixture": "transport"},
            }))
            assert saved["status"] == "written"
            read = data_payload(await session.call_tool("read_session_report", {"report_name": "biologist_report.json"}))
            assert read["report"] == {"fixture": "transport"}
            for name, args, fragment in (
                ("record_step", {"role": "bad/role", "reasoning": "x", "intended_tool": "x"}, "validation"),
                ("report_subagent", {"session_dir": str(session_dir), "output_path": "../escape.md"}, "within session_dir"),
                ("verification_subagent", {"session_dir": str(session_dir), "output_path": "../escape.md"}, "within session_dir"),
                ("write_session_report", {"report_name": "biologist_report.json", "report": "invalid"}, "validation"),
                ("read_session_report", {"report_name": "ml_prediction_report.json"}, "No such file"),
            ):
                wire = (await session.call_tool(name, args)).model_dump(by_alias=True)
                assert wire.get("isError", False), (name, wire)
                assert fragment.lower() in json.dumps(wire).lower(), (name, wire)
            assert not (tmp_path / "escape.md").exists()
    await asyncio.wait_for(check(), timeout=60)
