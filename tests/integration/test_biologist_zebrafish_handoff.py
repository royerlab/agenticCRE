"""Live Zebrahub DE → linked peak → endogenous DanioCell prediction.

Run with TEST_MODE=full, Claude and CELLxGENE access, the Zebrahub V3 cache
and marker utility, GRCz11 FASTA/GTF, and DECIMA_CHECKPOINT_DIR pointing
to the recorded DanioCell epoch checkpoint. The worker needs the compatible
DanioDecima source and danRer11 model context. The predictor can run on CPU.
A login-node coordinator submitting jobs needs a shared checkout and
AGENTICCRE_SLURM_OUTPUT_DIR visible on the worker.
"""
import asyncio
import hashlib
import json
import math
from pathlib import Path

import pytest

from agenticcre.tool_results import parse_tool_output, tool_call_outcome


def _role_results(calls, role, *tools):
    parents = {
        call["tool_use_id"] for call in calls
        if call["tool_name"] in {"Agent", "Task"}
        and call["tool_input"].get("subagent_type") == role + "-agent"
    }
    for call in calls:
        if (call["tool_name"] in tools and call.get("agent_role") == role
                and call.get("agent_id") in parents and tool_call_outcome(call) == "success"):
            result = parse_tool_output(call.get("tool_output"))
            if result is not None:
                yield call, result


def _reported_windows(report):
    windows = set()
    for c in report.get("candidates", []):
        provenance = c.get("provenance") or {}
        assembly = c.get("assembly") or provenance.get("assembly")
        convention = c.get("coordinate_convention") or provenance.get("extraction_coordinate_convention")
        if assembly == "GRCz11" and convention == "0-based half-open":
            windows.add((str(c["chrom"]), c["start"], c["end"], c["sequence"]))
    return windows


def assert_native_handoff(discovery_calls, scoring_calls):
    """Accept a score only for a peak-centered sequence read by both roles."""
    def biologist(tool):
        return _role_results(discovery_calls, "biologist", "mcp__discovery__" + tool)

    de_genes = set()
    for _, result in biologist("zebrahub_de_genes"):
        # All cells in this public single-stage release are 16 hpf; the tool
        # records timepoint=None when the caller selects the whole dataset.
        stage = result.get("timepoint")
        observed_16hpf = stage == "16hpf" or (
            stage is None and result.get("dataset_id") == "e6930ca8-0ae9-4282-939e-538d27343d30"
            and result.get("dataset_title") == "zf_atlas_16hpf_v4_release"
        )
        if (result.get("data_source") == "CELLxGENE Discover"
                and result.get("dataset_version_id") and observed_16hpf
                and result.get("target_celltype") == "heart"
                and result.get("off_target_celltypes") == ["myotome"]
                and result.get("method") == "wilcoxon"
                and 0 < result["n_cells_target"] and 0 < result["n_cells_off"]
                and result["n_cells_target"] + result["n_cells_off"] == result["n_cells_used"] <= 100):
            de_genes.update(g["feature_name"].casefold() for g in result["top_genes"]
                            if math.isfinite(g["log2fc"]) and 0 <= g["adj_pval"] <= 1)
    assert de_genes, "No delegated public 16 hpf comparison with observed heart and myotome cells"

    windows = set()
    for call, result in biologist("peaks_from_de_genes"):
        queried = {g.casefold() for g in call["tool_input"]["genes"]}
        for peak in result["peaks"]:
            if peak["via_linked"] and peak["gene"].casefold() in de_genes & queried:
                center = (peak["start"] + peak["end"]) // 2
                windows.add((str(peak["chrom"]), center - 100, center + 100))
    assert windows, "No linked peak for a DE gene"

    extracted = set()
    for _, result in biologist("extract_genomic_sequences"):
        if result.get("assembly") == "GRCz11" and result.get("coordinate_convention") == "0-based half-open":
            extracted.update((str(row["chrom"]), row["start0"], row["end0"], row["sequence"])
                             for row in result["sequences"]
                             if len(row["sequence"]) == 200 and
                             (str(row["chrom"]), row["start0"], row["end0"]) in windows)
    assert extracted, "No centered 200-bp sequence from the matching GRCz11 interval"

    written = set()
    for call, result in _role_results(discovery_calls, "biologist", "mcp__synthesis__write_session_report"):
        if result.get("report_name") == "biologist_report.json" and result.get("status") in {"written", "unchanged"}:
            written.update(_reported_windows(call["tool_input"]["report"]))
    read = set()
    for _, result in _role_results(discovery_calls, "ai-ml-scientist", "mcp__synthesis__read_session_report"):
        if result.get("report_name") == "biologist_report.json":
            read.update(_reported_windows(result["report"]))
    handed = {w[-1] for w in extracted & written & read}
    assert handed, "The AI/ML Scientist did not read the same window and DNA written by the Biologist"

    for call, result in _role_results(scoring_calls, "ai-ml-scientist",
                                     "mcp__prediction__predict_activity", "mcp__prediction__decima_predict"):
        args = call["tool_input"]
        stage = result.get("timepoint")
        canonical_stages = [s.strip() for s in (stage if isinstance(stage, list) else [stage]) if s]
        if (args["sequence"] in handed and result.get("num_tasks") == 1047
                and result.get("target_celltype") in ("cardiac muscle", ["cardiac muscle"])
                and canonical_stages == ["14-21"]
                and result.get("target_count") == 1 and math.isfinite(result["target_mean"])):
            return call
    pytest.fail("No delegated DanioCell forward score for the same sequence and cardiac muscle track")


def test_recorded_zebrafish_native_handoff():
    path = Path(__file__).resolve().parents[2] / "docs/validation/biologist-zebrahub-handoff-2026-11-24.json"
    receipt = json.loads(path.read_text())
    first = receipt["discovery_session"]
    second = receipt["scoring_session"]
    assert first["sdk_session_id"] != second["sdk_session_id"]
    assert_native_handoff(first["calls"], second["calls"])
    checkpoint = second["checkpoint"]
    task = checkpoint["task_from_checkpoint"]
    assert checkpoint["n_tasks"] == 1047 and task["index"] == 45
    assert task["stage.group"].strip() == "14-21" and task["identity.super"] == "cardiac muscle"
    score, _ = next(_role_results(second["calls"], "ai-ml-scientist", "mcp__prediction__predict_activity"))
    assert hashlib.sha256(score["tool_input"]["sequence"].encode()).hexdigest() == receipt["reference_check"]["sequence_sha256"]
    attempted = first["initial_prediction"]
    assert attempted["agent_id"] in {c["tool_use_id"] for c in first["calls"]
                                     if c["tool_input"].get("subagent_type") == "ai-ml-scientist-agent"}
    assert attempted["tool_name"] == score["tool_name"] and attempted["agent_role"] == "ai-ml-scientist"
    assert attempted["tool_input"]["sequence"] == score["tool_input"]["sequence"]
    assert tool_call_outcome(attempted) == "failure"

    continuous = receipt["continuous_session"]
    assert continuous["sdk_session_id"] not in {first["sdk_session_id"], second["sdk_session_id"]}
    assert continuous["worker"]["checkpoint_sha256"] == checkpoint["sha256"]
    assert continuous["worker"]["weight_file"] == checkpoint["weight_file"]
    scored = assert_native_handoff(continuous["calls"], continuous["calls"])
    assert scored["tool_use_id"] == continuous["worker"]["tool_use_id"]
    digest = hashlib.sha256(scored["tool_input"]["sequence"].encode()).hexdigest()
    assert digest == continuous["independent_fasta_sequence_sha256"]
    assert any(
        call["agent_id"] == scored["agent_id"]
        and selection.get("checkpoint") == "daniocell"
        and selection.get("target_indices") == [task["index"]]
        for call, selection in _role_results(
            continuous["calls"], "ai-ml-scientist", "mcp__prediction__decima_filter_tasks",
            "mcp__prediction__filter_celltypes",
        )
    )


@pytest.mark.e2e
@pytest.mark.slow
def test_delegated_zebrafish_native_handoff(tmp_path):
    from agenticcre.agent import AgenticCREAgent
    from agenticcre.cli.fetch_data import _sha256
    from agenticcre.sdk.prompts import detect_zebrafish_checkpoint
    from agenticcre.sdk.tools.decima_tools import get_tools_instance

    assert detect_zebrafish_checkpoint()["n_tasks"] == 1047, "Configure the DanioCell scoring checkpoint"
    weight = Path(get_tools_instance()._find_checkpoint_file())
    assert _sha256(weight) == "68432abb8a77a3e0916d1b9be102f94161300d28bd66aba020d3df0347d41fa5"
    result = asyncio.run(AgenticCREAgent.run(
        goal=(
            "Delegate to the Biologist. In the public Zebrahub Discover dataset zf_atlas_16hpf_v4_release, "
            "compare annotated heart cells against myotome, using at most 100 cells total. "
            "If this two-group comparison is unavailable, report the failure. "
            "Select one real linked Zebrahub Multiome ATAC peak "
            "from the DE genes and extract its unmodified centered 200 bp from GRCz11. Write the "
            "candidate in the Biologist report. Ask the AI/ML Scientist to read that report and "
            "forward-score that exact DNA on the DanioDecima-DanioCell cardiac muscle track at "
            "14–21 hpf. Stop at the native prediction. No optimization or mutation."
        ),
        organism="zebrafish", model="claude-opus-4-7", max_turns=26, log_dir=str(tmp_path),
        confirm_design_plan=False, clarify_at_start=False,
    ))
    # Keep the inputs and outputs needed to generate a compact validation receipt.
    observed = [
        {k: c[k] for k in ("tool_name", "tool_use_id", "tool_input", "tool_output",
                            "agent_id", "agent_role", "success", "is_error") if k in c}
        for c in result.tool_calls if c["tool_name"] in {
            "Agent", "Task", "mcp__discovery__zebrahub_de_genes",
            "mcp__discovery__peaks_from_de_genes", "mcp__discovery__extract_genomic_sequences",
            "mcp__synthesis__write_session_report", "mcp__synthesis__read_session_report",
            "mcp__prediction__filter_celltypes", "mcp__prediction__predict_activity",
            "mcp__prediction__decima_filter_tasks", "mcp__prediction__decima_predict",
        }
    ]
    (tmp_path / "handoff-calls.json").write_text(json.dumps(
        {"sdk_session_id": result.metadata.get("session_id"), "calls": observed}, default=str,
    ))
    assert_native_handoff(result.tool_calls, result.tool_calls)
