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
5. Only a run that was trying to produce a design scrapes its prose. An
   analysis run that quotes a sequence keeps its own status.
6. A prose-scraped result carries no score, because no oracle scored the
   sequence it holds.
"""

from __future__ import annotations

import json
from pathlib import Path

from agenticcre.agent import AgenticCREAgent
from agenticcre.sdk.result import (
    ORPHANED_SCORES_MESSAGE,
    STATUS_UNVERIFIED_SEQUENCE,
    DesignResult,
    SequenceProvenance,
)

# A goal whose verb names a design. ``_run_had_design_intent`` reads it, so a
# run with this goal scrapes its own prose when no tool returned a sequence.
DESIGN_GOAL = "Design an MHB enhancer for myotome at 16hpf"

# A goal with no design verb: the run was asked to analyse, not to design.
ANALYSIS_GOAL = "Summarise the ATAC peaks near en2b at 16hpf"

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

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert result.success is False
        assert result.status == STATUS_UNVERIFIED_SEQUENCE
        assert result.status != "designed"

    def test_scrape_path_records_prose_scrape_provenance(self):
        agent = AgenticCREAgent()
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert result.sequence_provenance == "prose_scrape"
        assert result.sequence_is_prose_scraped is True
        assert result.sequence_is_tool_derived is False

    def test_scraped_sequence_is_kept_for_inspection(self):
        agent = AgenticCREAgent()
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert result.designed_sequence == PROSE_SEQUENCE

    def test_scrape_path_explains_itself_in_error_message(self):
        agent = AgenticCREAgent()
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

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

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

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

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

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

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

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

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert result.designed_sequence == TOOL_SEQUENCE
        assert result.sequence_provenance == "tool"
        assert result.success is True

    def test_ledidi_edit_records_tool_provenance(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call(
            {"edited_sequence": TOOL_SEQUENCE, "final_score": 0.4},
            tool="mcp__optimization__ledidi_edit",
        ))

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert result.sequence_provenance == "tool"
        assert result.success is True

    def test_similarity_optimize_records_tool_provenance(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call(
            {"best_sequence": TOOL_SEQUENCE, "best_score": 0.5},
            tool="mcp__optimization__similarity_optimize",
        ))

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert result.sequence_provenance == "tool"
        assert result.success is True

    def test_multi_init_optimize_records_tool_provenance(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call(
            {"best_sequence": TOOL_SEQUENCE, "best_score": 0.5},
            tool="mcp__optimization__multi_init_optimize",
        ))

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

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

        payload = agent.get_design_result(user_goal=DESIGN_GOAL).to_dict()

        assert payload["sequence_provenance"] == "prose_scrape"
        assert payload["status"] == STATUS_UNVERIFIED_SEQUENCE
        assert payload["success"] is False

    def test_to_dict_carries_tool(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({
            "best_sequence": TOOL_SEQUENCE, "best_score": 0.72,
        }))

        payload = agent.get_design_result(user_goal=DESIGN_GOAL).to_dict()

        assert payload["sequence_provenance"] == "tool"

    def test_to_dict_is_json_serializable(self):
        agent = AgenticCREAgent()
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"
        payload = agent.get_design_result(user_goal=DESIGN_GOAL).to_dict()

        assert "prose_scrape" in json.dumps(payload, default=str)

    def test_metadata_mirror_reaches_disk_writers(self):
        """``cli._save_results`` writes ``result.metadata`` verbatim."""
        agent = AgenticCREAgent()
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert result.metadata["sequence_provenance"] == "prose_scrape"

    def test_summary_names_the_provenance_and_warns(self):
        agent = AgenticCREAgent()
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        text = agent.get_design_result(user_goal=DESIGN_GOAL).summary()

        assert "Sequence provenance: prose_scrape" in text
        assert "WARNING" in text
        assert "UNVERIFIED SEQUENCE" in text

    def test_summary_of_a_tool_design_carries_no_warning(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({
            "best_sequence": TOOL_SEQUENCE, "best_score": 0.72,
        }))

        text = agent.get_design_result(user_goal=DESIGN_GOAL).summary()

        assert "Sequence provenance: tool" in text
        assert "WARNING" not in text

    def test_fasta_header_carries_provenance(self):
        agent = AgenticCREAgent()
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        fasta = agent.get_design_result(user_goal=DESIGN_GOAL).to_fasta()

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


class TestAnalysisRunKeepsItsStatus:
    """An analysis run that quotes a sequence must not be failed.

    ``_extract_sequence_from_text`` used to fire whenever no tool
    returned a sequence, so a run whose job was to analyse something and
    whose final prose quoted a sequence was reported as
    ``unverified_sequence``. That is a false negative, and false
    negatives teach a reader to ignore the true positives.
    ``_run_had_design_intent`` is the discriminator.
    """

    def test_analysis_goal_with_a_quoted_sequence_stays_completed(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call(
            {"motifs": ["SOX2"], "n_motifs": 1},
            tool="mcp__analysis__jaspar_scan",
        ))
        agent._final_text = f"The en2b element reads {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal=ANALYSIS_GOAL)

        assert result.status == "completed"
        assert result.success is True
        assert result.error_message is None

    def test_analysis_run_reports_no_designed_sequence(self):
        """The quoted sequence is not this run's output, so do not claim it."""
        agent = AgenticCREAgent()
        agent._final_text = f"The en2b element reads {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal=ANALYSIS_GOAL)

        assert result.designed_sequence is None
        assert result.sequence_provenance == "unknown"
        assert result.sequence_is_prose_scraped is False

    def test_analysis_run_keeps_the_quoted_sequence_in_metadata(self):
        """Nothing is dropped silently: a human can still read the match."""
        agent = AgenticCREAgent()
        agent._final_text = f"The en2b element reads {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal=ANALYSIS_GOAL)

        assert result.metadata["unattributed_final_text_sequence"] == (
            PROSE_SEQUENCE
        )

    def test_empty_goal_without_a_design_tool_is_not_failed(self):
        """Legacy callers pass no goal. Absent evidence, do not fail them."""
        agent = AgenticCREAgent()
        agent._final_text = f"For reference: {PROSE_SEQUENCE}"

        result = agent.get_design_result()

        assert result.status != STATUS_UNVERIFIED_SEQUENCE
        assert result.designed_sequence is None


class TestDesignIntentDetection:
    """What counts as "this run was trying to produce a design"."""

    def test_design_verb_in_the_goal_counts(self):
        agent = AgenticCREAgent()

        assert agent._run_had_design_intent(DESIGN_GOAL) is True

    def test_optimize_and_optimise_both_count(self):
        agent = AgenticCREAgent()

        assert agent._run_had_design_intent("Optimize this CRE") is True
        assert agent._run_had_design_intent("optimise the enhancer") is True

    def test_engineer_counts(self):
        agent = AgenticCREAgent()

        assert agent._run_had_design_intent("Engineer a myotome CRE") is True

    def test_analysis_goal_does_not_count(self):
        agent = AgenticCREAgent()

        assert agent._run_had_design_intent(ANALYSIS_GOAL) is False

    def test_empty_goal_does_not_count(self):
        agent = AgenticCREAgent()

        assert agent._run_had_design_intent("") is False

    def test_a_recorded_design_tool_call_counts_without_a_goal(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({"best_score": 0.5}))

        assert agent._run_had_design_intent("") is True

    def test_a_design_tool_that_errored_still_counts(self):
        """The call is recorded by name before its output is read.

        ``_extract_results_from_tool_calls`` skips an error output, so
        the run has no sequence and no scores. It was still a design
        run, and its prose scrape must still be refused.
        """
        agent = AgenticCREAgent()
        agent._result.tool_calls.append({
            "tool_name": "mcp__optimization__decima_optimize",
            "tool_input": {},
            "tool_output": {"error": "GPU timeout"},
        })
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal="")

        assert result.status == STATUS_UNVERIFIED_SEQUENCE
        assert result.sequence_provenance == "prose_scrape"
        assert result.success is False

    def test_an_analysis_tool_call_does_not_count(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call(
            {"motifs": []}, tool="mcp__analysis__jaspar_scan",
        ))

        assert agent._run_had_design_intent("") is False


class TestProseScrapeCarriesNoScore:
    """The payload must not contradict its own error message.

    ``decima_optimize`` writes its scores before it reads
    ``best_sequence``, so a malformed output leaves scores in the result
    with no sequence. The scrape then supplies a sequence no oracle
    scored. Returning the two together says both "here is the score" and
    "no oracle scored this".
    """

    @staticmethod
    def _scraped_result_with_stale_scores():
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({
            "best_score": 0.72,
            "start_score": 0.31,
            "improvement": 0.41,
        }))
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"
        return agent.get_design_result(user_goal=DESIGN_GOAL)

    def test_scores_are_empty(self):
        result = self._scraped_result_with_stale_scores()

        assert result.designed_sequence == PROSE_SEQUENCE
        assert result.scores == {}

    def test_derived_score_properties_report_nothing(self):
        result = self._scraped_result_with_stale_scores()

        assert result.specificity_score is None
        assert result.improvement is None

    def test_the_stale_scores_are_kept_under_a_name_that_says_so(self):
        result = self._scraped_result_with_stale_scores()

        stale = result.metadata["scores_not_for_designed_sequence"]
        assert stale["specificity"] == 0.72
        assert stale["improvement"] == 0.41

    def test_the_error_message_says_where_the_scores_went(self):
        result = self._scraped_result_with_stale_scores()

        assert ORPHANED_SCORES_MESSAGE in result.error_message

    def test_the_summary_prints_no_score_block(self):
        text = self._scraped_result_with_stale_scores().summary()

        assert "Scores:" not in text
        assert "UNVERIFIED SEQUENCE" in text

    def test_serialized_payload_carries_no_score(self):
        payload = self._scraped_result_with_stale_scores().to_dict()

        assert payload["scores"] == {}
        assert payload["sequence_provenance"] == "prose_scrape"

    def test_fasta_header_of_a_scraped_sequence_claims_no_score(self):
        header = self._scraped_result_with_stale_scores().to_fasta().splitlines()[0]

        assert "_score" not in header
        assert header.endswith("_provenance-prose_scrape")

    def test_a_run_without_scores_keeps_the_plain_message(self):
        """No scores moved means no claim that any were."""
        agent = AgenticCREAgent()
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert ORPHANED_SCORES_MESSAGE not in result.error_message
        assert "scores_not_for_designed_sequence" not in result.metadata

    def test_a_tool_design_keeps_its_scores(self):
        """The guard touches only the prose-scrape path."""
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({
            "best_sequence": TOOL_SEQUENCE, "best_score": 0.72,
        }))

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert result.scores["specificity"] == 0.72
        assert result.specificity_score == 0.72
        assert "scores_not_for_designed_sequence" not in result.metadata
