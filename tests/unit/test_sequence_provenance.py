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
4. A result that claims a design and records no provenance for the
   sequence it holds cannot be built.
5. A design tool that returned no sequence reports a failure, not a
   design.
6. Every serializer a reader sees carries the provenance through,
   including a FASTA whose header the caller supplied.
7. Only a run whose own record shows a design attempt scrapes its prose.
   A run that attempted none and quotes a sequence keeps its status.
8. A prose-scraped result carries no score, because no oracle scored the
   sequence it holds.
9. The legacy ``AgenticCREClient`` reaches the same verdict as the
   agent: no tool sequence, no design.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agenticcre.agent import AgenticCREAgent
from agenticcre.sdk.client import AgenticCREClient
from agenticcre.sdk.result import (
    ORPHANED_SCORES_MESSAGE,
    STATUS_UNVERIFIED_SEQUENCE,
    DesignResult,
    SequenceProvenance,
)

# Goals used only to show that the wording of the goal changes nothing.
# ``_run_attempted_design`` reads the run's recorded tool calls and role
# reports, never the goal text.
DESIGN_GOAL = "Design an MHB enhancer for myotome at 16hpf"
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


def _errored_design_call(
    tool: str = "mcp__optimization__decima_optimize",
) -> dict:
    """Build a design tool call that ran and returned an error.

    ``_extract_results_from_tool_calls`` skips an error output, so the run
    holds no sequence and no scores. The call is recorded by name, so
    ``_run_attempted_design`` counts the run as a design attempt. This is
    the smallest fixture for "the run tried to design and got nothing
    back", which is when the prose scrape matters.
    """
    return {
        "tool_name": tool,
        "tool_input": {},
        "tool_output": {"error": "GPU timeout"},
    }


def _ml_report_with_a_design_run() -> dict:
    """Build an ml_prediction_report.json payload declaring one ISM run."""
    return {
        "model_used": "decima",
        "objective": "log_gap",
        "ism_runs": [{"seed": 1, "n_rounds": 10}],
    }


class TestDefaultProvenance:
    """The default must not read as "a tool produced this"."""

    def test_default_is_unknown(self):
        assert DesignResult().sequence_provenance == "unknown"

    def test_default_is_not_tool(self):
        result = DesignResult()
        assert result.sequence_provenance != SequenceProvenance.TOOL.value
        assert result.sequence_is_tool_derived is False


class TestSuccessNeedsAProvenance:
    """A result cannot claim a design it cannot account for.

    ``DesignResult(designed_sequence=..., status="designed",
    success=True)`` used to be constructible with provenance defaulting
    to "unknown". Reading that result told you a design had been
    produced and nothing about who produced it.
    """

    def test_success_without_a_provenance_is_refused(self):
        with pytest.raises(ValueError, match="sequence_provenance"):
            DesignResult(
                designed_sequence=TOOL_SEQUENCE,
                target_celltype="myotome",
                status="designed",
                success=True,
            )

    def test_the_success_flag_alone_is_enough_to_refuse(self):
        """``success`` is deprecated but callers still set it."""
        with pytest.raises(ValueError, match="sequence_provenance"):
            DesignResult(designed_sequence=TOOL_SEQUENCE, success=True)

    def test_the_designed_status_alone_is_enough_to_refuse(self):
        with pytest.raises(ValueError, match="sequence_provenance"):
            DesignResult(designed_sequence=TOOL_SEQUENCE, status="designed")

    def test_a_provenanced_success_is_accepted(self):
        result = DesignResult(
            designed_sequence=TOOL_SEQUENCE,
            sequence_provenance=SequenceProvenance.TOOL.value,
            status="designed",
            success=True,
        )

        assert result.sequence_is_tool_derived is True

    def test_holding_a_sequence_for_inspection_is_accepted(self):
        """No claim, no provenance needed: the default status is pending."""
        result = DesignResult(designed_sequence=PROSE_SEQUENCE)

        assert result.claims_a_design is False
        assert result.sequence_provenance == "unknown"

    def test_a_claim_without_a_sequence_is_accepted(self):
        """Nothing to account for when the result holds no sequence."""
        result = DesignResult(status="designed", success=True)

        assert result.designed_sequence is None

    def test_the_setter_keeps_the_provenance_in_step(self):
        result = DesignResult()

        result.set_designed_sequence(TOOL_SEQUENCE, SequenceProvenance.TOOL)

        assert result.sequence_provenance == "tool"

    def test_the_setter_resets_the_provenance_when_the_sequence_goes(self):
        result = DesignResult()
        result.set_designed_sequence(TOOL_SEQUENCE, SequenceProvenance.TOOL)

        result.set_designed_sequence(None, SequenceProvenance.TOOL)

        assert result.designed_sequence is None
        assert result.sequence_provenance == "unknown"

    def test_the_assembler_refuses_to_promote_an_unprovenanced_sequence(self):
        """The mutate-then-assemble path obeys the same rule.

        ``__post_init__`` cannot see a field assigned after
        construction, and ``get_design_result`` is the line that turns a
        held sequence into a reported design.
        """
        agent = AgenticCREAgent()
        agent._result.designed_sequence = TOOL_SEQUENCE

        result = agent.get_design_result()

        assert result.status == STATUS_UNVERIFIED_SEQUENCE
        assert result.success is False
        assert result.error_message is not None

    def test_the_assembler_promotes_a_tool_sequence(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({
            "best_sequence": TOOL_SEQUENCE, "best_score": 0.72,
        }))

        result = agent.get_design_result()

        assert result.status == "designed"
        assert result.success is True

    def test_the_legacy_client_records_tool_provenance(self):
        """``sdk/client.py`` assigns through the same setter."""
        result = DesignResult()
        AgenticCREClient._extract_results(
            None,  # type: ignore[arg-type]
            "decima_optimize",
            {"best_sequence": TOOL_SEQUENCE, "best_score": 0.72},
            result,
        )

        assert result.designed_sequence == TOOL_SEQUENCE
        assert result.sequence_provenance == "tool"


class TestTheLegacyClientNeedsAToolSequenceToo:
    """``AgenticCREClient`` must reach the same verdict as the agent.

    ``design()`` decided its status with
    ``result.designed_sequence is not None``. An empty string out of a
    tool output is not None, so the run reported ``status="designed"``,
    ``success=True`` while ``sequence_provenance`` stayed "unknown" --
    the shape the agent's ``_record_design_outcome`` refuses. The
    decision now lives in ``_finalize_result_status`` and reads the
    truthy sequence and the provenance.
    """

    @staticmethod
    def _design_call(success: bool = True) -> dict:
        """A recorded decima_optimize call, in the shape client.py reads."""
        return {
            "tool_name": "decima_optimize",
            "tool_input": {},
            "success": success,
        }

    def test_an_empty_tool_sequence_is_not_a_design(self):
        result = DesignResult()
        result.tool_calls.append(self._design_call())
        AgenticCREClient._extract_results(
            None,  # type: ignore[arg-type]
            "decima_optimize",
            {"best_sequence": "", "best_score": 0.72},
            result,
        )

        AgenticCREClient._finalize_result_status(result)

        assert result.designed_sequence == ""
        assert result.sequence_provenance == "unknown"
        assert result.status == "failed"
        assert result.success is False
        assert result.error_message == (
            "Optimization completed but no sequence returned"
        )

    def test_a_sequence_with_no_provenance_is_not_a_design(self):
        """A caller that bypassed the setter accounts for nothing."""
        result = DesignResult()
        result.tool_calls.append(self._design_call())
        result.designed_sequence = TOOL_SEQUENCE

        AgenticCREClient._finalize_result_status(result)

        assert result.status == "failed"
        assert result.success is False

    def test_a_tool_sequence_is_still_a_design(self):
        result = DesignResult()
        result.tool_calls.append(self._design_call())
        AgenticCREClient._extract_results(
            None,  # type: ignore[arg-type]
            "decima_optimize",
            {"best_sequence": TOOL_SEQUENCE, "best_score": 0.72},
            result,
        )

        AgenticCREClient._finalize_result_status(result)

        assert result.status == "designed"
        assert result.success is True

    def test_an_analysis_run_still_completes(self):
        """The other branches are untouched."""
        result = DesignResult()
        result.tool_calls.append({
            "tool_name": "jaspar_scan", "tool_input": {}, "success": True,
        })

        AgenticCREClient._finalize_result_status(result)

        assert result.status == "completed"
        assert result.success is True

    def test_a_run_with_no_tool_calls_still_completes(self):
        result = DesignResult()

        AgenticCREClient._finalize_result_status(result)

        assert result.status == "completed"
        assert result.success is True

    def test_legacy_requested_design_without_tool_is_incomplete(self):
        result = DesignResult(metadata={"goal": "Design a myotome enhancer"})
        AgenticCREClient._finalize_result_status(result)
        assert result.status == "incomplete" and not result.success

    def test_legacy_analysis_without_tool_can_complete(self):
        result = DesignResult(metadata={"goal": "Create a report comparing models"})
        AgenticCREClient._finalize_result_status(result)
        assert result.status == "completed" and result.success

    def test_legacy_failed_oracle_and_successful_report_fail_design(self):
        result = DesignResult(metadata={"goal": "Create a myotome enhancer"})
        result.tool_calls = [
            {"tool_name": "decima_predict", "tool_output": {"success": False,
             "message": "checkpoint missing"}, "success": True},
            {"tool_name": "write_session_report", "tool_output": {"status": "written"},
             "success": True},
        ]
        AgenticCREClient._finalize_result_status(result)
        assert result.status == "failed" and not result.success
        assert "checkpoint missing" in result.error_message

    def test_a_failed_design_tool_still_reports_optimization_failed(self):
        result = DesignResult()
        result.tool_calls.append(self._design_call(success=False))

        AgenticCREClient._finalize_result_status(result)

        assert result.status == "failed"
        assert result.error_message == "Optimization failed"

    def test_an_errored_analysis_run_still_reports_an_error(self):
        result = DesignResult()
        result.tool_calls.append({
            "tool_name": "jaspar_scan", "tool_input": {}, "success": False,
        })

        AgenticCREClient._finalize_result_status(result)

        assert result.status == "error"
        assert result.success is False
        assert result.error_message == "Task encountered errors"


class TestProseScrapeIsNotSuccess:
    """A sequence scraped from the agent's own text is not a design."""

    def test_scrape_path_does_not_report_success(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_errored_design_call())
        agent._final_text = f"The designed sequence is {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert result.success is False
        assert result.status == STATUS_UNVERIFIED_SEQUENCE

    def test_scrape_path_records_prose_scrape_provenance(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_errored_design_call())
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert result.sequence_provenance == "prose_scrape"
        assert result.sequence_is_prose_scraped is True
        assert result.sequence_is_tool_derived is False

    def test_scraped_sequence_is_kept_for_inspection(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_errored_design_call())
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert result.designed_sequence == PROSE_SEQUENCE

    def test_scrape_path_explains_itself_in_error_message(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_errored_design_call())
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert result.error_message is not None
        assert "prose_scrape" in result.error_message

    def test_malformed_tool_output_plus_prose_is_not_success(self):
        """A malformed tool output plus a prose sequence fails twice over.

        ``decima_optimize`` returned no sequence, which
        ``_record_design_outcome`` records as a failure of that tool.
        The scrape then supplies a sequence from the prose. The run
        keeps the tool's failure as its status and still reports where
        the sequence it holds came from.
        """
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({"best_score": 0.72}))
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert result.designed_sequence == PROSE_SEQUENCE
        assert result.sequence_provenance == "prose_scrape"
        assert result.success is False
        assert result.status == "failed"
        assert "decima_optimize returned no sequence" in result.error_message
        assert "prose_scrape" in result.error_message

    def test_guard_does_not_mask_an_existing_error_status(self):
        """An unrelated failure keeps its status and its message.

        The guard appends its own explanation rather than overwriting,
        so the earlier failure survives and the result still says the
        sequence it holds came from the prose.
        """
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_errored_design_call())
        agent._result.status = "error"
        agent._result.error_message = "GPU node died"
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert result.status == "error"
        assert result.error_message.startswith("GPU node died")
        assert "prose_scrape" in result.error_message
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
        assert agent._result.status == "failed"
        assert agent._result.success is False


class TestAMissingToolSequenceIsAFailure:
    """A design tool that returns no sequence has failed.

    Each branch of ``_extract_tool_result`` set ``status="designed"``
    and ``success=True`` before reading the sequence out of the output,
    so a malformed output produced a result that claimed a design and
    held nothing.
    """

    def test_status_is_failed_and_the_tool_is_named(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({"best_score": 0.72}))

        agent._extract_results_from_tool_calls()

        assert agent._result.status == "failed"
        assert agent._result.success is False
        assert "decima_optimize returned no sequence" in (
            agent._result.error_message
        )

    def test_every_design_tool_branch_refuses(self):
        """The four branches that can assign a sequence all agree."""
        for tool, key in [
            ("decima_optimize", "best_sequence"),
            ("ledidi_optimize", "best_sequence"),
            ("similarity_optimize", "best_sequence"),
            ("multi_init_optimize", "best_sequence"),
            ("ledidi_edit", "edited_sequence"),
        ]:
            agent = AgenticCREAgent()
            agent._result.tool_calls.append(_tool_call(
                {"best_score": 0.5},  # the sequence key is absent
                tool=f"mcp__optimization__{tool}",
            ))

            agent._extract_results_from_tool_calls()

            assert agent._result.status == "failed", tool
            assert agent._result.success is False, tool
            assert agent._result.designed_sequence is None, f"{tool}/{key}"

    def test_an_empty_sequence_string_is_also_a_failure(self):
        """An empty string is no sequence, whatever the tool meant by it."""
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({
            "best_sequence": "", "best_score": 0.5,
        }))

        agent._extract_results_from_tool_calls()

        assert agent._result.status == "failed"
        assert agent._result.success is False

    def test_a_sequence_still_reports_a_design(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({
            "best_sequence": TOOL_SEQUENCE, "best_score": 0.5,
        }))

        agent._extract_results_from_tool_calls()

        assert agent._result.status == "designed"
        assert agent._result.success is True

    def test_a_later_success_replaces_the_failure(self):
        """A retry that works is a design, not a failure.

        The orchestrator often calls a design tool twice. The status
        must describe the sequence the result ends up holding.
        """
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({"best_score": 0.1}))
        agent._result.tool_calls.append(_tool_call({
            "best_sequence": TOOL_SEQUENCE, "best_score": 0.72,
        }))

        agent._extract_results_from_tool_calls()

        assert agent._result.designed_sequence == TOOL_SEQUENCE
        assert agent._result.status == "designed"
        assert agent._result.success is True


class TestSerializersCarryProvenance:
    """A reader of a persisted report must see where the sequence came from."""

    def test_to_dict_carries_prose_scrape(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_errored_design_call())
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
        """Assert the field by key, not the string anywhere in the blob.

        "prose_scrape" also appears in the error message, so finding it
        somewhere in the JSON proved nothing about the provenance field:
        the test passed whether or not ``to_dict`` carried it. Reading
        the key after a round trip fails if the field is dropped,
        misnamed or holds the wrong value.
        """
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_errored_design_call())
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"
        payload = agent.get_design_result(user_goal=DESIGN_GOAL).to_dict()

        round_tripped = json.loads(json.dumps(payload, default=str))

        assert round_tripped["sequence_provenance"] == "prose_scrape"
        assert round_tripped["designed_sequence"] == PROSE_SEQUENCE
        assert round_tripped["status"] == STATUS_UNVERIFIED_SEQUENCE

    def test_cli_written_json_carries_provenance(self, tmp_path: Path):
        """``cli._save_results`` names its own fields, so it names this one."""
        from agenticcre.cli.main import _save_results

        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_errored_design_call())
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"
        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        _save_results(result, tmp_path)

        payload = json.loads((tmp_path / "design_result.json").read_text())
        assert payload["sequence_provenance"] == "prose_scrape"
        assert payload["designed_sequence"] == PROSE_SEQUENCE

    def test_cli_written_sequence_file_names_a_tool(self, tmp_path: Path):
        """Opening ``sequence.txt`` is the most likely first action.

        It carries a FASTA header, so the reader sees the provenance
        without opening a sibling file.
        """
        from agenticcre.cli.main import _save_results

        result = DesignResult(
            designed_sequence=TOOL_SEQUENCE,
            sequence_provenance="tool",
            target_celltype="myotome",
            timepoint="16hpf",
            status="designed",
            success=True,
        )

        _save_results(result, tmp_path)

        assert (tmp_path / "sequence.txt").read_text() == (
            ">myotome_16hpf_designed_provenance-tool\n" + TOOL_SEQUENCE + "\n"
        )

    def test_cli_written_sequence_file_names_a_prose_scrape(self, tmp_path: Path):
        from agenticcre.cli.main import _save_results

        result = DesignResult(
            designed_sequence=PROSE_SEQUENCE,
            sequence_provenance="prose_scrape",
            target_celltype="myotome",
            timepoint="16hpf",
            status=STATUS_UNVERIFIED_SEQUENCE,
        )

        _save_results(result, tmp_path)

        assert (tmp_path / "sequence.txt").read_text() == (
            ">myotome_16hpf_designed_provenance-prose_scrape\n" + PROSE_SEQUENCE + "\n"
        )

    def test_cli_written_sequence_file_names_an_unknown_provenance(self, tmp_path: Path):
        """_save_results writes the default provenance."""
        from agenticcre.cli.main import _save_results

        result = DesignResult(
            designed_sequence=TOOL_SEQUENCE,
            target_celltype="myotome",
            timepoint="16hpf",
        )

        _save_results(result, tmp_path)

        assert (tmp_path / "sequence.txt").read_text() == (
            ">myotome_16hpf_designed_provenance-unknown\n" + TOOL_SEQUENCE + "\n"
        )

    def test_cli_written_sequence_file_stays_parseable(self, tmp_path: Path):
        """A reader that skips header lines still gets the bases."""
        from agenticcre.cli.main import _save_results

        result = DesignResult(
            designed_sequence=TOOL_SEQUENCE,
            sequence_provenance="tool",
            target_celltype="myotome",
            timepoint="16hpf",
            status="designed",
            success=True,
        )

        _save_results(result, tmp_path)

        text = (tmp_path / "sequence.txt").read_text()
        # Both halves, because a bare file also passes the bases check: it has
        # no ">" line to skip. Without the header line this test cannot fail.
        assert text.splitlines()[0] == ">myotome_16hpf_designed_provenance-tool"
        bases = "".join(
            line.strip() for line in text.splitlines() if not line.startswith(">")
        )
        assert bases == TOOL_SEQUENCE

    def test_provenance_is_recorded_once(self):
        """One record, so no second copy can contradict the field.

        The provenance used to be mirrored into ``metadata``. Two
        records that can disagree are worse than one, and every
        serializer reads the field.
        """
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_errored_design_call())
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert result.sequence_provenance == "prose_scrape"
        assert "sequence_provenance" not in result.metadata

    def test_summary_names_the_provenance_and_warns(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_errored_design_call())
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
        agent._result.tool_calls.append(_errored_design_call())
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        fasta = agent.get_design_result(user_goal=DESIGN_GOAL).to_fasta()

        assert fasta.splitlines()[0].endswith("_provenance-prose_scrape")

    def test_explicit_fasta_header_still_carries_provenance(self):
        """A caller-supplied header must not strip the provenance.

        A FASTA is how the sequence leaves this process. A bare header
        would hand a reader a prose-scraped string with no way to tell.
        """
        result = DesignResult(
            designed_sequence=PROSE_SEQUENCE,
            sequence_provenance=SequenceProvenance.PROSE_SCRAPE.value,
        )

        header = result.to_fasta(header=">mine").splitlines()[0]

        assert header == ">mine_provenance-prose_scrape"

    def test_an_explicit_header_keeps_the_callers_identifier(self):
        result = DesignResult(
            designed_sequence=TOOL_SEQUENCE,
            sequence_provenance=SequenceProvenance.TOOL.value,
        )

        header = result.to_fasta(header=">mhb_candidate_3").splitlines()[0]

        assert header.startswith(">mhb_candidate_3")
        assert header.endswith("_provenance-tool")

    def test_a_header_that_already_says_it_is_not_repeated(self):
        """Re-serializing a FASTA header does not stack the suffix."""
        result = DesignResult(
            designed_sequence=TOOL_SEQUENCE,
            sequence_provenance=SequenceProvenance.TOOL.value,
        )
        once = result.to_fasta().splitlines()[0]

        twice = result.to_fasta(header=once).splitlines()[0]

        assert twice == once
        assert twice.count("_provenance-") == 1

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
        agent._result.tool_calls.append(_errored_design_call())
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
        agent._result.tool_calls.append(_errored_design_call())
        agent._hooks.start_session("sess1", "Design MHB enhancer")
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal="Design MHB enhancer")
        agent._hooks.end_session(result)

        session_dir = agent._hooks.session_dir
        metadata = json.loads((session_dir / "metadata.json").read_text())
        assert metadata["status"] == STATUS_UNVERIFIED_SEQUENCE


class TestAnalysisRunKeepsItsStatus:
    """A run that quotes a sequence it did not design must not be failed.

    ``_extract_sequence_from_text`` used to fire whenever no tool
    returned a sequence, so a run whose job was to analyse something and
    whose final prose quoted a sequence was reported as
    ``unverified_sequence``. That is a false alarm, and false alarms
    teach a reader to ignore the true positives.
    ``_run_attempted_design`` is the discriminator.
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

        assert result.status == "completed"
        assert result.designed_sequence is None

    def test_a_design_goal_without_a_design_attempt_claims_nothing(self):
        """The gap the discriminator cannot close, pinned as it behaves.

        The goal asked for a design, no design tool ran and no role
        report declared one. The run cannot tell itself apart from an
        analysis run, so it reports no sequence rather than claiming
        one it never produced. The prose match stays readable in
        ``metadata``.
        """
        agent = AgenticCREAgent()
        agent._final_text = f"Here is your enhancer: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal=DESIGN_GOAL)

        assert result.designed_sequence is None
        assert result.status == "incomplete"
        assert result.success is False
        assert result.metadata["unattributed_final_text_sequence"] == (
            PROSE_SEQUENCE
        )


class TestDesignAttemptDetection:
    """What counts as "this run attempted a design".

    Sequence provenance is answered from recorded tool calls and role
    reports. Explicit goal wording can mark a missing requested design as
    incomplete, but it never turns a prose sequence into designed DNA.
    """

    # Design requests a keyword list built from design/optimise/engineer
    # does not match.
    DESIGN_PHRASINGS = [
        "Create a 200 bp enhancer for myotome at 16hpf",
        "Generate a CRE that drives expression in the MHB",
        "Build me a synthetic regulatory element",
        "Find a candidate CRE for the notochord",
        "Mutate this sequence to raise myotome activity",
        "Boost expression with a new element",
        "A candidate enhancer for myotome at 16hpf",
    ]

    # Analysis requests that a keyword list built from
    # design/optimise/engineer matches by mistake.
    ANALYSIS_PHRASINGS = [
        "Analyse the design of this enhancer",
        "Scan the designed sequence below for motifs",
        "Review this engineered construct",
        "Explain how to optimize CREs in general",
    ]

    def test_a_recorded_design_tool_call_counts(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call({"best_score": 0.5}))

        assert agent._run_attempted_design() is True

    def test_a_design_tool_that_errored_still_counts(self):
        """The call is recorded by name before its output is read.

        ``_extract_results_from_tool_calls`` skips an error output, so
        the run has no sequence and no scores. It still attempted a
        design, and its prose scrape must still be refused.
        """
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_errored_design_call())
        agent._final_text = f"Final sequence: {PROSE_SEQUENCE}"

        result = agent.get_design_result(user_goal="")

        assert result.status == STATUS_UNVERIFIED_SEQUENCE
        assert result.sequence_provenance == "prose_scrape"
        assert result.success is False

    def test_every_sequence_producing_tool_counts(self):
        """Each tool that can populate the field marks an attempt."""
        for tool in [
            "decima_optimize",
            "ledidi_optimize",
            "similarity_optimize",
            "multi_init_optimize",
            "ledidi_edit",
        ]:
            agent = AgenticCREAgent()
            agent._result.tool_calls.append(
                _errored_design_call(tool=f"mcp__optimization__{tool}")
            )

            assert agent._run_attempted_design() is True, tool

    def test_an_analysis_tool_call_does_not_count(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append(_tool_call(
            {"motifs": []}, tool="mcp__analysis__jaspar_scan",
        ))

        assert agent._run_attempted_design() is False

    def test_an_ml_report_declaring_a_design_run_counts(self, tmp_path: Path):
        """The plan's design objective, as the AI/ML role recorded it."""
        (tmp_path / "ml_prediction_report.json").write_text(
            json.dumps(_ml_report_with_a_design_run())
        )
        agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
        agent._hooks.session_dir = tmp_path  # type: ignore[attr-defined]

        assert agent._run_attempted_design() is True

    def test_an_ml_report_with_no_design_run_does_not_count(
        self, tmp_path: Path
    ):
        """Forward inference on someone else's candidates is not a design."""
        (tmp_path / "ml_prediction_report.json").write_text(json.dumps({
            "model_used": "decima",
            "candidate_predictions": [{"candidate_index": 0, "log_gap": 0.2}],
            "ism_designs": [],
        }))
        agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
        agent._hooks.session_dir = tmp_path  # type: ignore[attr-defined]

        assert agent._run_attempted_design() is False

    def test_a_malformed_ml_report_does_not_count(self, tmp_path: Path):
        """An unreadable report claims nothing."""
        (tmp_path / "ml_prediction_report.json").write_text("{not json")
        agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
        agent._hooks.session_dir = tmp_path  # type: ignore[attr-defined]

        assert agent._run_attempted_design() is False

    def test_a_run_with_no_record_of_a_design_does_not_count(self):
        agent = AgenticCREAgent()

        assert agent._run_attempted_design() is False

    def test_goal_wording_never_promotes_prose_to_designed_dna(self):
        """Explicit design wording may change outcome, not provenance."""
        for goal in self.DESIGN_PHRASINGS + self.ANALYSIS_PHRASINGS:
            agent = AgenticCREAgent()
            agent._final_text = f"{goal}: {PROSE_SEQUENCE}"

            result = agent.get_design_result(user_goal=goal)

            assert result.designed_sequence is None, goal
            expected = "incomplete" if agent._goal_requests_design(goal) else "completed"
            assert result.status == expected, goal

    def test_a_design_attempt_is_refused_under_any_wording(self):
        """Once a design tool ran, the wording of the goal is irrelevant."""
        for goal in self.DESIGN_PHRASINGS + self.ANALYSIS_PHRASINGS:
            agent = AgenticCREAgent()
            agent._result.tool_calls.append(_errored_design_call())
            agent._final_text = f"{goal}: {PROSE_SEQUENCE}"

            result = agent.get_design_result(user_goal=goal)

            assert result.status == STATUS_UNVERIFIED_SEQUENCE, goal
            assert result.success is False, goal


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
        assert "Sequence provenance: prose_scrape" in text
        assert "no tool returned this sequence" in text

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
        agent._result.tool_calls.append(_errored_design_call())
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


def _record(name, args, payload, call_id):
    return {
        "tool_name": name,
        "tool_use_id": call_id,
        "tool_input": args,
        "tool_output": {"content": [{"type": "text", "text": json.dumps(payload)}]},
    }


@pytest.mark.parametrize("width", [60, 100, 200])
def test_public_report_preserves_source_for_a_wrapped_fasta_record(width):
    agent = AgenticCREAgent()
    agent._result.tool_calls.append(_record(
        "mcp__discovery__extract_genomic_sequences", {}, {"sequences": [{"sequence": TOOL_SEQUENCE}]}, "source"
    ))
    lines = [TOOL_SEQUENCE[i:i + width].lower() for i in range(0, len(TOOL_SEQUENCE), width)]
    agent._final_text = "\r\n".join(["Selected candidate", "```fasta", ">candidate description", *lines, "```"])
    result = agent.get_design_result(user_goal=ANALYSIS_GOAL)
    candidate = result.metadata["endogenous_candidate"]
    assert candidate["sequence"] == TOOL_SEQUENCE
    assert candidate["source"]["tool_use_id"] == "source"


def test_final_answer_candidates_remain_separate_and_ties_follow_text_order():
    from agenticcre.sdk.sequence_evidence import final_answer_sequence

    short = "A" * 60
    for text in (f"{short}\n{short}", f">a\n{short}\n>b\n{short}",
                 f">a\n{short}\n\n{short}", f">a\n{short}\nReport follows\n{short}"):
        assert final_answer_sequence(text) is None
    inline = "C" * 120
    fasta = f">record\n{short}\n{short}"
    assert final_answer_sequence(f"{fasta}\nFinal quote: {inline}") == short * 2
    assert final_answer_sequence(f"Quoted {inline}\n{fasta}") == inline
    assert final_answer_sequence(f"Quoted {inline}\n{fasta}\nA") == short * 2 + "A"


def test_scored_genomic_candidate_is_attributed_through_final_result():
    agent = AgenticCREAgent()
    agent._result.tool_calls.extend([
        _record("mcp__discovery__extract_genomic_sequences", {},
                {"sequences": [{"sequence": TOOL_SEQUENCE}, {"sequence": PROSE_SEQUENCE}]}, "source"),
        _record("mcp__prediction__predict_activity", {"sequence": PROSE_SEQUENCE.lower()},
                {"summary": {"mean": 0.0}}, "prediction"),
        _record("mcp__analysis__polygraph_score", {"sequences": [TOOL_SEQUENCE, PROSE_SEQUENCE]},
                {"scores": [{"sequence_id": 0, "naturalness": 0.81},
                            {"sequence_id": 1, "naturalness": 0.266}]}, "batch"),
    ])
    agent._final_text = "Selected candidate " + PROSE_SEQUENCE
    result = agent.get_design_result(user_goal=DESIGN_GOAL)

    assert result.designed_sequence == PROSE_SEQUENCE
    assert result.status == STATUS_UNVERIFIED_SEQUENCE and not result.success
    assert result.sequence_provenance == "discovery"
    assert result.to_fasta().splitlines()[0].endswith("_provenance-discovery")
    assert result.scores == {"naturalness": 0.266}
    assert result.metadata["scores_not_for_designed_sequence"] == {"naturalness": 0.81}
    assert result.metadata["final_sequence_evidence"] == {
        "source": {"tool": "extract_genomic_sequences", "tool_use_id": "source", "row_index": 1},
        "scoring_calls": [{"tool": "predict_activity", "tool_use_id": "prediction", "metrics": {"mean": 0.0}},
                          {"tool": "polygraph_score", "tool_use_id": "batch", "input_index": 1,
                           "metrics": {"naturalness": 0.266}}],
    }
    assert "extract_genomic_sequences" in result.error_message
    assert "predict_activity" in result.summary()
    assert "no oracle scored" not in result.summary().lower()
    first_message = result.error_message
    assert agent.get_design_result(user_goal=DESIGN_GOAL).error_message == first_message
    assert result.scores == {"naturalness": 0.266}

    # A subsequent design result replaces the candidate and its provenance.
    agent._result.tool_calls.append(_tool_call({"best_sequence": TOOL_SEQUENCE, "best_score": 0.71}))
    result = agent.get_design_result(user_goal=DESIGN_GOAL)
    assert result.status == "designed" and result.sequence_provenance == "tool"
    assert result.scores["naturalness"] == 0.81
    assert "final_sequence_evidence" not in result.metadata
    assert "scores_not_for_designed_sequence" not in result.metadata

    agent._result.tool_calls.append(_tool_call({"best_sequence": "T" * 200, "best_score": 0.8}))
    result = agent.get_design_result(user_goal=DESIGN_GOAL)
    assert "naturalness" not in result.scores
    assert result.metadata["scores_not_for_designed_sequence"] == {"naturalness": 0.81}


def test_real_promoter_return_and_singleton_score_survive_a_failed_design():
    agent = AgenticCREAgent()
    agent._result.tool_calls.extend([
        _record("extract_promoters", {}, {"promoters": [{"sequence": PROSE_SEQUENCE}]}, "promoter"),
        _record("mammalian_predict", {"sequence": PROSE_SEQUENCE},
                {"predictions": {"ok": True, "summary": {"all_tracks": {"mean": 1.3}}}}, "pred"),
        _record("polygraph_score", {"sequences": [PROSE_SEQUENCE]},
                {"scores": [{"naturalness": 0.0}]}, "single"),
        _errored_design_call(),
    ])
    agent._final_text = PROSE_SEQUENCE
    result = agent.get_design_result(user_goal=DESIGN_GOAL)
    assert result.sequence_provenance == "discovery" and not result.success
    assert result.scores == {"naturalness": 0.0}
    assert result.metadata["tool_errors"][0]["tool_name"] == "decima_optimize"
    assert "scores_not_for_designed_sequence" not in result.metadata
    assert "extract_promoters" in result.error_message and "mammalian_predict" in result.error_message


def test_prose_fallback_excludes_partial_failed_and_unbound_evidence():
    agent = AgenticCREAgent()
    agent._result.tool_calls.extend([
        _errored_design_call(),
        _record("extract_genomic_sequences", {}, {"sequences": [{"sequence": PROSE_SEQUENCE + "A"}]}, "partial"),
        dict(_record("extract_promoters", {}, {"promoters": [{"sequence": PROSE_SEQUENCE}]}, "error"),
             is_error=True),
        _record("other_tool", {}, {"sequences": [{"sequence": PROSE_SEQUENCE}]}, "echo"),
        _record("predict_activity", {"sequence": TOOL_SEQUENCE, "note": PROSE_SEQUENCE}, {"mean": 1}, "other"),
        _record("predict_activity", {"sequence": PROSE_SEQUENCE}, {"job_id": 15}, "submitted"),
        _record("predict_activity", {"sequence": PROSE_SEQUENCE}, {"error": "failed", "mean": 1}, "failed"),
        _record("polygraph_score", {"sequences": [TOOL_SEQUENCE, PROSE_SEQUENCE]},
                {"scores": [{"naturalness": 0.7}]}, "unindexed"),
    ])
    agent._final_text = PROSE_SEQUENCE
    result = agent.get_design_result()
    assert result.sequence_provenance == "prose_scrape" and not result.success
    assert result.metadata["final_sequence_evidence"] == {"scoring_calls": []}
    assert result.scores == {}
    assert result.metadata["scores_not_for_designed_sequence"] == {"naturalness": 0.7}


def test_prose_fallback_can_have_a_score_without_a_discovery_record():
    agent = AgenticCREAgent()
    agent._result.tool_calls.extend([
        _errored_design_call(),
        _record("polygraph_score", {"sequences": [PROSE_SEQUENCE]},
                {"scores": [{"naturalness": 0.18}]}, "score"),
    ])
    agent._final_text = PROSE_SEQUENCE
    result = agent.get_design_result()
    assert result.sequence_provenance == "prose_scrape" and not result.success
    assert result.scores == {"naturalness": 0.18}
    assert "no oracle scored" not in result.summary().lower()


def test_native_candidate_analysis_records_only_the_scores_for_its_bases():
    agent = AgenticCREAgent()
    agent._result.tool_calls.extend([
        _record("extract_genomic_sequences", {}, {"sequences": [{"sequence": PROSE_SEQUENCE}]}, "locus"),
        _record("predict_activity", {"sequence": PROSE_SEQUENCE},
                {"target_mean": 0, "background_mean": 0.25, "log_gap": -0.22}, "pred"),
        _record("polygraph_score", {"sequences": [TOOL_SEQUENCE, PROSE_SEQUENCE]},
                {"scores": [{"sequence_id": 0, "naturalness": 0.14},
                            {"sequence_id": 1, "naturalness": 0.0}]}, "batch"),
    ])
    agent._final_text = PROSE_SEQUENCE
    result = agent.get_design_result(user_goal=ANALYSIS_GOAL)
    assert result.status == "completed" and result.success
    assert result.designed_sequence is None and result.scores == {}
    assert "unattributed_final_text_sequence" not in result.metadata
    candidate = result.metadata["endogenous_candidate"]
    assert "Endogenous candidate: 240 bp from extract_genomic_sequences" in result.summary()
    assert "target_mean=0" in result.summary()
    assert candidate["sequence"] == PROSE_SEQUENCE
    assert candidate["source"]["tool_use_id"] == "locus"
    assert candidate["scoring_calls"][0]["metrics"] == {"target_mean": 0, "background_mean": 0.25, "log_gap": -0.22}
    assert candidate["scores"] == {"naturalness": 0.0}
    assert result.metadata["scores_not_for_designed_sequence"] == {"naturalness": 0.14}
