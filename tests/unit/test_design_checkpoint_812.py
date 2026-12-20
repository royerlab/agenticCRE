"""An optimizer's sequence must survive a failure later in the same run.

Issue #812. ``_save_results`` runs once, after the whole run ends. A run
that produced a design and then died inside a later tool call wrote no
sequence at all. These tests pin both halves of the fix: the hook writes
the sequence when the tool returns, and ``_save_results`` reads it back.

Every expected sequence here is a literal. None is read from the code
under test, so an edit to that code cannot move the expectation with it.
"""

import json

import pytest

from agenticcre.cli.main import _recovered_design, _save_results
from agenticcre.hooks import DESIGNS_FILE, FileLoggingHooks
from agenticcre.sdk.result import DesignResult, SequenceProvenance

# The 200 bp design loop 4 produced and then discarded, shortened. Stated
# here as a literal: the test must fail if the hook writes anything else.
DESIGN = "ACGTACGTAAGGCCTTACGTACGTGGCCTTAAACGTACGTTTGGCCAA"
OTHER = "TTTTCCCCGGGGAAAATTTTCCCCGGGGAAAATTTTCCCCGGGGAAAA"


def _hooks(tmp_path):
    hooks = FileLoggingHooks(log_dir=str(tmp_path), session_id="t", goal="g")
    hooks.start_session("t", "g")
    return hooks


def _designs_records(hooks):
    path = hooks.session_dir / DESIGNS_FILE
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _result(sequence=None, provenance=SequenceProvenance.UNKNOWN):
    return DesignResult(
        designed_sequence=sequence,
        sequence_provenance=provenance,
        target_celltype="notochord",
        timepoint="24hpf",
        status="failed" if sequence is None else "designed",
        success=sequence is not None,
    )


class TestHookWritesOnProduce:
    """The sequence reaches disk when the tool returns, not when the run ends."""

    def test_ledidi_edit_dict_payload_is_written(self, tmp_path):
        hooks = _hooks(tmp_path)
        hooks.record_designed_sequence(
            "mcp__optimization__ledidi_edit", "tu1",
            {"edited_sequence": DESIGN, "num_edits": 55, "final_score": 2.2990},
        )
        records = _designs_records(hooks)
        assert len(records) == 1
        assert records[0]["sequence"] == DESIGN
        assert records[0]["sequence_key"] == "edited_sequence"
        assert records[0]["length"] == 48
        assert records[0]["tool_name"] == "ledidi_edit"
        assert records[0]["scores"]["num_edits"] == 55

    def test_json_string_payload_is_written(self, tmp_path):
        """The SDK delivers a tool result as a JSON string most of the time."""
        hooks = _hooks(tmp_path)
        hooks.record_designed_sequence(
            "ledidi_edit", "tu2", json.dumps({"edited_sequence": DESIGN}),
        )
        assert [r["sequence"] for r in _designs_records(hooks)] == [DESIGN]

    def test_content_block_list_payload_is_written(self, tmp_path):
        """And as a list of content blocks the rest of the time."""
        hooks = _hooks(tmp_path)
        hooks.record_designed_sequence(
            "ledidi_edit", "tu3",
            [{"type": "text", "text": json.dumps({"edited_sequence": DESIGN})}],
        )
        assert [r["sequence"] for r in _designs_records(hooks)] == [DESIGN]

    @pytest.mark.parametrize("key", [
        "edited_sequence", "optimized_sequence", "best_sequence", "sequence",
    ])
    def test_every_sequence_key_is_read(self, tmp_path, key):
        hooks = _hooks(tmp_path)
        hooks.record_designed_sequence("ledidi_optimize", "tu", {key: DESIGN})
        assert [r["sequence"] for r in _designs_records(hooks)] == [DESIGN]

    def test_a_tool_that_returns_no_sequence_writes_nothing(self, tmp_path):
        hooks = _hooks(tmp_path)
        hooks.record_designed_sequence(
            "ledidi_edit", "tu", {"status": "ok", "iterations": 50})
        assert _designs_records(hooks) == []

    def test_a_non_optimizer_tool_writes_nothing(self, tmp_path):
        """decima_predict returns a sequence field and designs nothing."""
        hooks = _hooks(tmp_path)
        hooks.record_designed_sequence(
            "mcp__prediction__decima_predict", "tu", {"sequence": DESIGN})
        assert _designs_records(hooks) == []

    def test_a_failed_write_does_not_reach_the_caller(self, tmp_path, monkeypatch):
        """A side-channel write must never fail an optimizer call."""
        hooks = _hooks(tmp_path)

        def boom(*args, **kwargs):
            raise OSError("disk full")

        monkeypatch.setattr("builtins.open", boom)
        assert hooks.record_designed_sequence(
            "ledidi_edit", "tu", {"edited_sequence": DESIGN}) is None
        assert hooks._designs_errors


class TestSaveResultsRecovers:
    """A run that died after the optimizer still reports its design."""

    def _write_checkpoint(self, output, *sequences):
        session = output / "session_20261218_155644_abc"
        session.mkdir(parents=True)
        with (session / DESIGNS_FILE).open("w") as handle:
            for i, seq in enumerate(sequences):
                handle.write(json.dumps({
                    "timestamp": "2026-12-18T16:22:53",
                    "tool_name": "ledidi_edit",
                    "tool_use_id": f"tu{i}",
                    "sequence_key": "edited_sequence",
                    "sequence": seq,
                    "length": len(seq),
                    "scores": {"num_edits": 55},
                }) + "\n")

    def test_a_resultless_run_writes_the_recovered_sequence(self, tmp_path):
        self._write_checkpoint(tmp_path, DESIGN)
        _save_results(_result(sequence=None), tmp_path)

        fasta = (tmp_path / "sequence.txt").read_text()
        assert DESIGN in fasta
        assert "recovered_from_optimizer_checkpoint" in fasta

        payload = json.loads((tmp_path / "design_result.json").read_text())
        assert payload["designed_sequence"] == DESIGN
        assert payload["sequence_provenance"] == "recovered_from_optimizer_checkpoint"
        assert payload["recovered_design"]["tool_name"] == "ledidi_edit"

    def test_the_last_record_wins(self, tmp_path):
        self._write_checkpoint(tmp_path, OTHER, DESIGN)
        _save_results(_result(sequence=None), tmp_path)
        assert DESIGN in (tmp_path / "sequence.txt").read_text()

    def test_a_result_with_its_own_sequence_ignores_the_checkpoint(self, tmp_path):
        """The recovery path must not touch a run that finished."""
        self._write_checkpoint(tmp_path, OTHER)
        _save_results(
            _result(sequence=DESIGN, provenance=SequenceProvenance.TOOL), tmp_path)

        fasta = (tmp_path / "sequence.txt").read_text()
        assert DESIGN in fasta
        assert OTHER not in fasta

        payload = json.loads((tmp_path / "design_result.json").read_text())
        assert payload["sequence_provenance"] == "tool"
        assert "recovered_design" not in payload

    def test_no_checkpoint_writes_no_sequence(self, tmp_path):
        _save_results(_result(sequence=None), tmp_path)
        assert not (tmp_path / "sequence.txt").exists()
        payload = json.loads((tmp_path / "design_result.json").read_text())
        assert payload["designed_sequence"] is None
        assert payload["sequence_provenance"] == "unknown"

    def test_an_existing_sequence_file_is_never_overwritten(self, tmp_path):
        self._write_checkpoint(tmp_path, DESIGN)
        (tmp_path / "sequence.txt").write_text(">kept\nAAAA\n")
        _save_results(_result(sequence=None), tmp_path)
        assert (tmp_path / "sequence.txt").read_text() == ">kept\nAAAA\n"

    def test_a_corrupt_line_does_not_stop_the_read(self, tmp_path):
        session = tmp_path / "session_1"
        session.mkdir()
        (session / DESIGNS_FILE).write_text(
            "not json\n" + json.dumps({"sequence": DESIGN}) + "\n")
        assert _recovered_design(tmp_path)["sequence"] == DESIGN


class TestRecoveredDesignCannotPassAcceptance:
    """A recovered sequence must never read as a selected design.

    Issue #812 says a fix must not promote an intermediate sequence into
    ``design_result.json`` or ``sequence.txt`` without marking it, because
    #807 and #809 both came from a caller reading a file that claimed more
    than it knew. The recovery path does write both files, so the guard
    that keeps it honest is the acceptance gate rejecting it.

    ``scripts/check_design_acceptance.py`` accepts a run on two string
    comparisons. Both are stated here as literals, copied from the checker
    by hand and NOT imported, so that relaxing the checker fails a test
    instead of silently widening what counts as accepted.
    """

    # check_design_acceptance.py:177 requires exactly this value.
    ACCEPTED_PROVENANCE = "tool"
    # check_design_acceptance.py:208 requires this substring in the header.
    ACCEPTED_HEADER_TOKEN = "_provenance-tool"

    def _write_checkpoint(self, output):
        session = output / "session_20261218_155644_abc"
        session.mkdir(parents=True)
        with (session / DESIGNS_FILE).open("w") as handle:
            handle.write(json.dumps({
                "timestamp": "2026-12-18T16:22:53",
                "tool_name": "ledidi_edit",
                "tool_use_id": "tu0",
                "sequence_key": "edited_sequence",
                "sequence": DESIGN,
                "length": len(DESIGN),
                "scores": {"num_edits": 55},
            }) + "\n")

    def test_recovered_json_provenance_is_not_the_accepted_value(self, tmp_path):
        self._write_checkpoint(tmp_path)
        _save_results(_result(sequence=None), tmp_path)

        payload = json.loads((tmp_path / "design_result.json").read_text())
        assert payload["sequence_provenance"] != self.ACCEPTED_PROVENANCE

    def test_recovered_fasta_header_lacks_the_accepted_token(self, tmp_path):
        self._write_checkpoint(tmp_path)
        _save_results(_result(sequence=None), tmp_path)

        header = (tmp_path / "sequence.txt").read_text().splitlines()[0]
        assert self.ACCEPTED_HEADER_TOKEN not in header

    def test_a_real_tool_design_still_carries_the_accepted_value(self, tmp_path):
        """The guard above must not pass by rejecting everything."""
        _save_results(
            _result(sequence=DESIGN, provenance=SequenceProvenance.TOOL),
            tmp_path,
        )

        payload = json.loads((tmp_path / "design_result.json").read_text())
        assert payload["sequence_provenance"] == self.ACCEPTED_PROVENANCE
        header = (tmp_path / "sequence.txt").read_text().splitlines()[0]
        assert self.ACCEPTED_HEADER_TOKEN in header
