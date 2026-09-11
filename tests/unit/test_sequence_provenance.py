"""Provenance of ``DesignResult.designed_sequence``.

``AgenticCREAgent._extract_sequence_from_text`` scrapes any run of 100+
ATCG characters out of the orchestrator's own final prose when no tool
returned a sequence. Before provenance existed, that string became
``status="designed"``, ``success=True``, indistinguishable from a
sequence an oracle produced.

These tests pin:
1. The scrape path records provenance "prose_scrape" and the run does
   not report success.
2. The tool path records provenance "tool" and still reports success.
3. The default provenance is "unknown" — never readable as "tool".
4. Every serializer a reader sees carries the provenance through.
"""

from __future__ import annotations

import json
from pathlib import Path

from agenticcre.agent import AgenticCREAgent
from agenticcre.sdk.result import (
    STATUS_UNVERIFIED_SEQUENCE,
    DesignResult,
    SequenceProvenance,
)

# A model-invented sequence: 100+ ATCG characters in the final text.
PROSE_SEQUENCE = "ATCGATCG" * 30
TOOL_SEQUENCE = "ACGT" * 50


def _tool_call(payload: dict, tool: str = "mcp__optimization__decima_optimize") -> dict:
    """Build a recorded tool call whose output is a JSON string."""
    return {
        "tool_name": tool,
        "tool_input": {},
        "tool_output": json.dumps(payload),
    }


class TestDefaultProvenance:
    """The default must not read as "a tool produced this"."""

    def test_default_is_unknown(self):
        assert DesignResult().sequence_provenance == "unknown"

    def test_default_is_not_tool(self):
        result = DesignResult()
        assert result.sequence_provenance != SequenceProvenance.TOOL.value
        assert result.sequence_is_tool_derived is False

    def test_default_construction_still_works_without_the_new_field(self):
        """Callers who do not know about provenance keep working."""
        result = DesignResult(
            designed_sequence=TOOL_SEQUENCE,
            target_celltype="myotome",
            status="designed",
            success=True,
        )
        assert result.designed_sequence == TOOL_SEQUENCE
        assert result.sequence_provenance == "unknown"


class TestProseScrapeIsNotSuccess:
    """A sequence scraped from the agent's own text is not a design."""

    def test_scrape_path_does_not_report_success(self):
        agent = AgenticCREAgent()
        agent._final_text = f"The designed sequence is {PROSE_SEQUENCE}"

        result = agent.get_design_result()

        assert result.success is False
        assert result.status == STATUS_UNVERIFIED_SEQUENCE
        assert result.status != "designed"

    def test_scrape_path_records_prose_scrape_provenance(self):
        agent = AgenticCREAgent()
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result()

        assert result.sequence_provenance == "prose_scrape"
        assert result.sequence_is_prose_scraped is True
        assert result.sequence_is_tool_derived is False

    def test_scraped_sequence_is_kept_for_inspection(self):
        agent = AgenticCREAgent()
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result()

        assert result.designed_sequence == PROSE_SEQUENCE

    def test_scrape_path_explains_itself_in_error_message(self):
        agent = AgenticCREAgent()
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result()

        assert result.error_message is not None
        assert "prose_scrape" in result.error_message

    def test_malformed_tool_output_plus_prose_is_not_success(self):
        """A tool that sets status but returns no sequence closes no door.

        ``decima_optimize`` sets ``status="designed"`` before it reads
        ``best_sequence``, so a malformed output leaves a success-looking
        result with no sequence. The scrape then fills the gap. The
        guard must still refuse the run.
        """
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({"best_score": 0.72}))
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result()

        assert result.designed_sequence == PROSE_SEQUENCE
        assert result.sequence_provenance == "prose_scrape"
        assert result.success is False
        assert result.status == STATUS_UNVERIFIED_SEQUENCE

    def test_guard_does_not_mask_an_existing_error_status(self):
        """An unrelated failure keeps its status; success still clears."""
        agent = AgenticCREAgent()
        agent._result.status = "error"
        agent._result.error_message = "GPU node died"
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result()

        assert result.status == "error"
        assert result.error_message == "GPU node died"
        assert result.success is False
        assert result.sequence_provenance == "prose_scrape"


class TestToolPathStillSucceeds:
    """The tool-derived path is unchanged apart from the new record."""

    def test_tool_path_reports_success_with_tool_provenance(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({
            "best_sequence": TOOL_SEQUENCE,
            "best_score": 0.72,
            "target_celltype": "myotome",
            "timepoint": "16hpf",
        }))

        result = agent.get_design_result()

        assert result.designed_sequence == TOOL_SEQUENCE
        assert result.sequence_provenance == "tool"
        assert result.sequence_is_tool_derived is True
        assert result.status == "designed"
        assert result.success is True

    def test_tool_sequence_survives_prose_in_the_final_text(self):
        """The scrape must not relabel a real design."""
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({
            "best_sequence": TOOL_SEQUENCE,
            "best_score": 0.72,
        }))
        agent._final_text = f"For reference: {PROSE_SEQUENCE}"

        result = agent.get_design_result()

        assert result.designed_sequence == TOOL_SEQUENCE
        assert result.sequence_provenance == "tool"
        assert result.success is True

    def test_ledidi_edit_records_tool_provenance(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call(
            {"edited_sequence": TOOL_SEQUENCE, "final_score": 0.4},
            tool="mcp__optimization__ledidi_edit",
        ))

        result = agent.get_design_result()

        assert result.sequence_provenance == "tool"
        assert result.success is True

    def test_similarity_optimize_records_tool_provenance(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call(
            {"best_sequence": TOOL_SEQUENCE, "best_score": 0.5},
            tool="mcp__optimization__similarity_optimize",
        ))

        result = agent.get_design_result()

        assert result.sequence_provenance == "tool"
        assert result.success is True

    def test_multi_init_optimize_records_tool_provenance(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call(
            {"best_sequence": TOOL_SEQUENCE, "best_score": 0.5},
            tool="mcp__optimization__multi_init_optimize",
        ))

        result = agent.get_design_result()

        assert result.sequence_provenance == "tool"
        assert result.success is True

    def test_tool_output_without_a_sequence_resets_provenance(self):
        """Provenance always describes the sequence currently held."""
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({"best_score": 0.72}))

        agent._extract_results_from_tool_calls()

        assert agent._result.designed_sequence is None
        assert agent._result.sequence_provenance == "unknown"


class TestSerializersCarryProvenance:
    """A reader of a persisted report must see where the sequence came from."""

    def test_to_dict_carries_prose_scrape(self):
        agent = AgenticCREAgent()
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        payload = agent.get_design_result().to_dict()

        assert payload["sequence_provenance"] == "prose_scrape"
        assert payload["status"] == STATUS_UNVERIFIED_SEQUENCE
        assert payload["success"] is False

    def test_to_dict_carries_tool(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({
            "best_sequence": TOOL_SEQUENCE, "best_score": 0.72,
        }))

        payload = agent.get_design_result().to_dict()

        assert payload["sequence_provenance"] == "tool"

    def test_to_dict_is_json_serializable(self):
        agent = AgenticCREAgent()
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"
        payload = agent.get_design_result().to_dict()

        assert "prose_scrape" in json.dumps(payload, default=str)

    def test_metadata_mirror_reaches_disk_writers(self):
        """``cli._save_results`` writes ``result.metadata`` verbatim."""
        agent = AgenticCREAgent()
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result()

        assert result.metadata["sequence_provenance"] == "prose_scrape"

    def test_summary_names_the_provenance_and_warns(self):
        agent = AgenticCREAgent()
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        text = agent.get_design_result().summary()

        assert "Sequence provenance: prose_scrape" in text
        assert "WARNING" in text
        assert "UNVERIFIED SEQUENCE" in text

    def test_summary_of_a_tool_design_carries_no_warning(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({
            "best_sequence": TOOL_SEQUENCE, "best_score": 0.72,
        }))

        text = agent.get_design_result().summary()

        assert "Sequence provenance: tool" in text
        assert "WARNING" not in text

    def test_fasta_header_carries_provenance(self):
        agent = AgenticCREAgent()
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        fasta = agent.get_design_result().to_fasta()

        assert fasta.splitlines()[0].endswith("_provenance-prose_scrape")

    def test_explicit_fasta_header_is_left_alone(self):
        result = DesignResult(designed_sequence=TOOL_SEQUENCE)

        assert result.to_fasta(header=">mine").splitlines()[0] == ">mine"

    def test_master_report_json_on_disk_carries_provenance(self, tmp_path: Path):
        """The persisted master report names the provenance."""
        (tmp_path / "biologist_report.json").write_text(json.dumps({
            "organism": "zebrafish",
            "target_celltype": "midbrain hindbrain boundary",
            "timepoint": "16hpf",
            "de_genes": ["en2b"],
            "atac_available": True,
            "candidates": [],
        }))
        agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
        agent._hooks.session_dir = tmp_path  # type: ignore[attr-defined]
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal="Design MHB enhancer")

        assert result.master_report is not None
        audit = result.master_report.audit_json
        assert audit["sequence_provenance"] == "prose_scrape"
        assert audit["designed_sequence_present"] is True

        on_disk = json.loads((tmp_path / "master_report.json").read_text())
        assert on_disk["audit_json"]["sequence_provenance"] == "prose_scrape"


class TestPersistedSessionMetadata:
    """Issue #268: a silent no-op run must be visible on disk."""

    def test_session_metadata_json_records_the_unverified_status(
        self, tmp_path: Path
    ):
        """``FileLoggingHooks.end_session`` writes the guarded status.

        A run that produced nothing but prose now leaves
        ``"status": "unverified_sequence"`` in the session metadata,
        instead of a status indistinguishable from a real design.
        """
        agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
        agent._hooks.start_session("sess1", "Design MHB enhancer")
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal="Design MHB enhancer")
        agent._hooks.end_session(result)

        session_dir = agent._hooks.session_dir
        metadata = json.loads((session_dir / "metadata.json").read_text())
        assert metadata["status"] == STATUS_UNVERIFIED_SEQUENCE
