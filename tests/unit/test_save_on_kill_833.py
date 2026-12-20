"""A signal must not discard a design that is already on disk.

Issue #833. ``_save_results`` needs a ``DesignResult``, and every one of
its call sites sits on a path that returns normally, so a run killed
mid-flight wrote no ``sequence.txt`` and no ``design_result.json`` even
though ``designs.jsonl`` held every design an optimizer returned.

Every expected value here is a literal. None is read from the code under
test, so an edit to that code cannot move the expectation with it.
"""

import json
import os
import signal
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

from agenticcre.cli.main import (
    STATUS_INTERRUPTED,
    _interrupted_fasta,
    _save_design_on_signal,
    _write_interrupted_result,
)

# The sequence a killed run left in designs.jsonl, shortened. Stated here
# as a literal: the test fails if anything else reaches sequence.txt.
DESIGN = "ACGTACGTAAGGCCTTACGTACGTGGCCTTAAACGTACGTTTGGCCAA"
EARLIER = "TTTTCCCCGGGGAAAATTTTCCCCGGGGAAAATTTTCCCCGGGGAAAA"

# SequenceProvenance.RECOVERED.value, stated here rather than imported.
# A rename of the enum member leaves this literal behind, which is the
# point: the string is what a reader of design_result.json sees.
RECOVERED = "recovered_from_optimizer_checkpoint"

# The exit code a SIGTERM must produce: 128 + 15, the shell convention.
EXPECTED_SIGTERM_EXIT = 143

# A handler that waits for the optimizer thread would hang, not fail. The
# subprocess below is given far longer than it needs and still must beat
# this, which is well under the 30 s the sleeping thread would cost.
SIGTERM_DEADLINE_SECONDS = 15.0


def _designs(output: Path, *sequences, tool_name="ledidi_edit"):
    """Write a designs.jsonl the way the hook writes it."""
    session = output / "session_20261220_000000_t"
    session.mkdir(parents=True)
    with open(session / "designs.jsonl", "w") as handle:
        for seq in sequences:
            handle.write(json.dumps({
                "timestamp": "2026-12-20T03:50:11",
                "tool_name": tool_name,
                "tool_use_id": "tu1",
                "sequence_key": "edited_sequence",
                "sequence": seq,
                "length": len(seq),
                "scores": {"final_score": 2.3660171031951904, "num_edits": 84},
            }) + "\n")


class TestWriteInterruptedResult:
    def test_writes_the_last_design_with_every_file(self, tmp_path):
        _designs(tmp_path, EARLIER, DESIGN)

        assert _write_interrupted_result(tmp_path, "SIGTERM") is True

        payload = json.loads((tmp_path / "design_result.json").read_text())
        assert payload["designed_sequence"] == DESIGN
        assert payload["status"] == "interrupted"
        assert payload["success"] is False
        assert payload["sequence_provenance"] == RECOVERED
        assert payload["metadata"]["interrupted_by"] == "SIGTERM"
        assert payload["scores"]["num_edits"] == 84
        assert payload["recovered_design"]["sequence"] == DESIGN

        assert DESIGN in (tmp_path / "sequence.txt").read_text()
        assert "INTERRUPTED" in (tmp_path / "summary.txt").read_text()

    def test_status_constant_is_the_string_a_reader_sees(self):
        assert STATUS_INTERRUPTED == "interrupted"

    def test_no_design_writes_nothing(self, tmp_path):
        (tmp_path / "session_20261220_000000_t").mkdir()

        assert _write_interrupted_result(tmp_path, "SIGTERM") is False
        assert not (tmp_path / "design_result.json").exists()
        assert not (tmp_path / "sequence.txt").exists()

    def test_a_finished_run_s_result_is_never_replaced(self, tmp_path):
        _designs(tmp_path, DESIGN)
        finished = {"designed_sequence": EARLIER, "status": "designed",
                    "success": True}
        (tmp_path / "design_result.json").write_text(json.dumps(finished))

        assert _write_interrupted_result(tmp_path, "SIGTERM") is False

        payload = json.loads((tmp_path / "design_result.json").read_text())
        assert payload["designed_sequence"] == EARLIER
        assert payload["success"] is True

    def test_an_existing_sequence_file_is_kept(self, tmp_path):
        _designs(tmp_path, DESIGN)
        (tmp_path / "sequence.txt").write_text(">kept\n" + EARLIER + "\n")

        assert _write_interrupted_result(tmp_path, "SIGTERM") is True
        assert EARLIER in (tmp_path / "sequence.txt").read_text()

    def test_no_partial_file_is_left_behind(self, tmp_path):
        _designs(tmp_path, DESIGN)
        _write_interrupted_result(tmp_path, "SIGTERM")
        assert not (tmp_path / "design_result.json.partial").exists()

    def test_the_fasta_header_names_the_signal_and_the_provenance(self):
        header = _interrupted_fasta(
            {"tool_name": "ledidi_edit", "sequence": DESIGN}, "SIGTERM"
        ).splitlines()[0]
        assert header == ">interrupted_SIGTERM_ledidi_edit_provenance-" + RECOVERED


class TestHandlerInstallation:
    def test_previous_handlers_are_restored(self, tmp_path):
        before_term = signal.getsignal(signal.SIGTERM)
        before_int = signal.getsignal(signal.SIGINT)

        with _save_design_on_signal(tmp_path):
            assert signal.getsignal(signal.SIGTERM) is not before_term

        assert signal.getsignal(signal.SIGTERM) is before_term
        assert signal.getsignal(signal.SIGINT) is before_int

    def test_no_output_directory_installs_nothing(self):
        before = signal.getsignal(signal.SIGTERM)
        with _save_design_on_signal(None):
            assert signal.getsignal(signal.SIGTERM) is before
        assert signal.getsignal(signal.SIGTERM) is before


# A worker thread from asyncio.to_thread is not a daemon, and the
# interpreter joins every one of them at shutdown. A handler that returns
# or calls sys.exit therefore waits for an optimizer call the kill was
# meant to end: one such thread ran 3 h 27 m past its abort (#772). This
# runs the real thing in a subprocess, with a live non-daemon thread, and
# sends a real SIGTERM.
_SUBPROCESS = '''
import json, os, sys, time, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, {src!r})
from agenticcre.cli.main import _save_design_on_signal

output = Path({output!r})
pool = ThreadPoolExecutor(max_workers=1)
pool.submit(time.sleep, 30)          # the optimizer that will not stop
time.sleep(0.3)                      # let the worker actually start

with _save_design_on_signal(output):
    print("READY", flush=True)
    time.sleep(30)
'''


@pytest.mark.skipif(os.name == "nt", reason="POSIX signals")
def test_sigterm_writes_the_design_and_exits_without_joining_the_worker(tmp_path):
    _designs(tmp_path, DESIGN)
    src = str(Path(__file__).resolve().parents[2] / "src")
    script = _SUBPROCESS.format(src=src, output=str(tmp_path))

    proc = subprocess.Popen(
        [sys.executable, "-c", textwrap.dedent(script)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        assert proc.stdout.readline().strip() == "READY"
        started = time.monotonic()
        proc.send_signal(signal.SIGTERM)
        code = proc.wait(timeout=SIGTERM_DEADLINE_SECONDS)
    finally:
        if proc.poll() is None:  # pragma: no cover - only on a failure
            proc.kill()
            proc.wait()

    elapsed = time.monotonic() - started
    assert code == EXPECTED_SIGTERM_EXIT, proc.stderr.read()
    assert elapsed < SIGTERM_DEADLINE_SECONDS

    payload = json.loads((tmp_path / "design_result.json").read_text())
    assert payload["designed_sequence"] == DESIGN
    assert payload["status"] == "interrupted"
    assert payload["metadata"]["interrupted_by"] == "SIGTERM"
    assert DESIGN in (tmp_path / "sequence.txt").read_text()


@pytest.mark.skipif(os.name == "nt", reason="POSIX signals")
def test_sigint_uses_the_same_exit_code_the_cancel_branch_used(tmp_path):
    _designs(tmp_path, DESIGN)
    src = str(Path(__file__).resolve().parents[2] / "src")
    script = _SUBPROCESS.format(src=src, output=str(tmp_path))

    proc = subprocess.Popen(
        [sys.executable, "-c", textwrap.dedent(script)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        assert proc.stdout.readline().strip() == "READY"
        proc.send_signal(signal.SIGINT)
        code = proc.wait(timeout=SIGTERM_DEADLINE_SECONDS)
    finally:
        if proc.poll() is None:  # pragma: no cover - only on a failure
            proc.kill()
            proc.wait()

    # 128 + 2. The KeyboardInterrupt branch this replaces raised Exit(130).
    assert code == 130, proc.stderr.read()
    assert json.loads(
        (tmp_path / "design_result.json").read_text()
    )["designed_sequence"] == DESIGN
