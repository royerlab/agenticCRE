"""Synthetic artifacts/processes only; no LLM, model, GPU or network calls."""
import importlib.util
import json
import re
from pathlib import Path
import stat
import sys
import tempfile

import pytest

from tests.process_cleanup import assert_child_stopped


SPEC = importlib.util.spec_from_file_location(
    "design_acceptance", Path(__file__).parents[2] / "scripts" / "check_design_acceptance.py"
)
acceptance = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(acceptance)

SEQ = "ACGTACGT"


def case_file(tmp_path, **changes):
    case = {
        "goal": "Synthetic muscle enhancer design", "organism": "zebrafish",
        "llm_model": "fixture-model", "target_celltype": "myotome", "timepoint": "24hpf",
        "required_score_keys": ["specificity", "improvement"],
        "expected_dna_length": 8, "max_turns": 2, "timeout_seconds": 3,
        "optimizer": "ism", "full_role_workflow": True,
    }
    case.update(changes)
    path = tmp_path / "case.json"
    path.write_text(json.dumps(case))
    return path


def synthetic_output(tmp_path, case):
    output = tmp_path / "run"
    session = output / "session_synthetic"
    session.mkdir(parents=True)
    (output / "run_metadata.json").write_text(json.dumps({
        "case_sha256": acceptance.sha256(case), "returncode": 0, "timed_out": False,
    }))
    (output / "design_result.json").write_text(json.dumps({
        "designed_sequence": SEQ, "sequence_provenance": "tool",
        "target_celltype": "myotome", "timepoint": "24hpf",
        "scores": {"specificity": 1.5, "improvement": 0.5},
        "status": "designed", "success": True,
        "metadata": {"session_dir": str(session), "tool_errors": [],
                     "sdk_result": {"is_error": False}},
    }))
    (output / "sequence.txt").write_text(f">myotome_24hpf_designed_provenance-tool\n{SEQ}\n")
    (session / "master_report.json").write_text(json.dumps({
        "user_goal": "Synthetic muscle enhancer design",
        "biologist": {"fixture_role": "biologist"},
        "ml": {"fixture_role": "ml"},
        "interpretation": {"fixture_role": "interpretation"},
        "ranked_candidates": [
            {"seq_id": "selected", "sequence": SEQ},
            {"seq_id": "other", "sequence": "TTTTTTTT"},
        ],
        "final_picks": [{"seq_id": "selected", "role": "max_activity"}],
        "audit_json": {"ranking": {"status": "passed"},
                       "sequence_export": {"status": "passed", "records": 2},
                       "missing_reports": [], "sequence_provenance": "tool",
                       "designed_sequence_present": True},
    }))
    (session / "master_report.md").write_text("Synthetic report; no biological inference.\n")
    for filename in ("biologist_report.json", "ml_prediction_report.json",
                     "interpretation_report.json"):
        (session / filename).write_text(json.dumps({"fixture_role": filename}))
    (session / "final_sequences.fasta").write_text(
        f">selected source=synthetic\n{SEQ}\n>other source=synthetic\nTTTTTTTT\n"
    )
    (session / "tool_calls.jsonl").write_text(
        json.dumps({"event": "tool_start", "tool_name": "mcp__optimization__optimize_sequence",
                    "tool_use_id": "synthetic-call"}) + "\n" +
        json.dumps({"event": "tool_end",  # production direct log omits tool_name
                    "tool_use_id": "synthetic-call", "is_error": False}) + "\n"
    )
    return output, session


def update_json(path, mutation):
    value = json.loads(path.read_text())
    mutation(value)
    path.write_text(json.dumps(value))


def test_synthetic_contract_links_result_report_and_fasta(tmp_path):
    case = case_file(tmp_path)
    output, _ = synthetic_output(tmp_path, case)
    result = acceptance.check(case, output)
    assert result["artifact_contract_passed"] is True
    assert result["scientific_validation"] == "not_assessed"
    assert result["selected_seq_id"] == "selected"


@pytest.mark.parametrize("file,mutate,reason", [
    ("design_result.json", lambda v: v.update(status="failed"), "not successful"),
    ("design_result.json", lambda v: v.update(sequence_provenance="prose_scrape"), "tool provenance"),
    ("design_result.json", lambda v: v.update(target_celltype="eye"), "target cell type"),
    ("design_result.json", lambda v: v["scores"].update(specificity=float("nan")), "nonfinite"),
    ("design_result.json", lambda v: v["scores"].update(specificity=True), "nonfinite"),
    ("design_result.json", lambda v: v["metadata"].update(tool_errors=[{"error": "OOM"}]), "tool or SDK errors"),
    ("design_result.json", lambda v: v["metadata"].update(sdk_result={"is_error": True}), "tool or SDK errors"),
    ("master_report.json", lambda v: v["audit_json"]["ranking"].update(status="failed"), "ranking/export"),
    ("master_report.json", lambda v: v["audit_json"]["sequence_export"].update(status="failed"), "ranking/export"),
    ("master_report.json", lambda v: v["audit_json"].update(missing_reports=["ml"]), "missing reports"),
    ("master_report.json", lambda v: v["final_picks"][0].update(seq_id="absent"), "final pick"),
    ("master_report.json", lambda v: v["ranked_candidates"][0].update(sequence="GGGGGGGG"), "FASTA"),
    ("run_metadata.json", lambda v: v.update(returncode=0, timed_out=True), "timed out"),
    ("run_metadata.json", lambda v: v.update(returncode=7), "exited 7"),
    # returncode 0 on each of these, so only the named check can fire.
    # Measured: without them, deleting the interrupted or launch_error
    # require left all 45 tests passing.
    ("run_metadata.json",
     lambda v: v.update(returncode=0, interrupted="KeyboardInterrupt"), "was interrupted"),
    ("run_metadata.json",
     lambda v: v.update(returncode=0, launch_error="FileNotFoundError"), "failed to launch"),
    ("run_metadata.json", lambda v: v.update(returncode="7"), "no integer returncode"),
    # timed_out is compared with `is False`, not for falsity. Measured:
    # `is not True` in its place leaves every other row passing while
    # accepting both of these.
    ("run_metadata.json", lambda v: v.update(returncode=0, timed_out="yes"), "timed out"),
    ("run_metadata.json", lambda v: v.pop("timed_out"), "no timed_out flag"),
    # The sign separates a signalled child from an exit status, which is the
    # whole argument for the check order. Every other returncode row is
    # positive, so abs() around the message survived them.
    ("run_metadata.json", lambda v: v.update(returncode=-15), "exited -15"),
    # bool subclasses int, so `isinstance(x, int)` would accept True here and
    # report "exited True". `type(x) is int` rejects it.
    ("run_metadata.json", lambda v: v.update(returncode=True), "no integer returncode"),
])
def test_rejects_false_success_artifacts(tmp_path, file, mutate, reason):
    case = case_file(tmp_path)
    output, session = synthetic_output(tmp_path, case)
    update_json((session if file == "master_report.json" else output) / file, mutate)
    with pytest.raises(acceptance.ContractError, match=reason):
        acceptance.check(case, output)


def test_rejects_missing_ambiguous_and_escaped_artifacts(tmp_path):
    case = case_file(tmp_path)
    output, session = synthetic_output(tmp_path, case)
    (session / "final_sequences.fasta").unlink()
    with pytest.raises(acceptance.ContractError, match="missing artifact"):
        acceptance.check(case, output)
    (session / "final_sequences.fasta").write_text(f">selected\n{SEQ}\n>other\nTTTTTTTT\n")
    (output / "session_extra").mkdir()
    with pytest.raises(acceptance.ContractError, match="exactly one session"):
        acceptance.check(case, output)
    (output / "session_extra").rmdir()
    outside = tmp_path / "outside.fasta"
    outside.write_text(f">selected\n{SEQ}\n>other\nTTTTTTTT\n")
    (session / "final_sequences.fasta").unlink()
    (session / "final_sequences.fasta").symlink_to(outside)
    with pytest.raises(acceptance.ContractError, match="symlink artifact"):
        acceptance.check(case, output)


def test_rejects_missing_design_tool_event_and_mismatched_sequence(tmp_path):
    case = case_file(tmp_path)
    output, session = synthetic_output(tmp_path, case)
    (session / "tool_calls.jsonl").write_text(json.dumps({"event": "tool_start", "tool_name": "optimize_sequence",
                                                         "tool_use_id": "no-end"}) + "\n")
    with pytest.raises(acceptance.ContractError, match="no completed design tool"):
        acceptance.check(case, output)
    (session / "tool_calls.jsonl").write_text(json.dumps({"event": "tool_call", "tool_name": "optimize_sequence",
                                                         "has_output": True}) + "\n")
    (output / "sequence.txt").write_text(
        ">myotome_24hpf_designed_provenance-tool\nTTTTTTTT\n")
    with pytest.raises(acceptance.ContractError, match="sequence.txt differs"):
        acceptance.check(case, output)


def test_rejects_sequence_file_without_tool_provenance(tmp_path):
    """The header of sequence.txt must name a tool, like the JSON field."""
    case = case_file(tmp_path)
    output, session = synthetic_output(tmp_path, case)
    (output / "sequence.txt").write_text(
        f">myotome_24hpf_designed_provenance-prose_scrape\n{SEQ}\n")
    with pytest.raises(acceptance.ContractError, match="records no tool provenance"):
        acceptance.check(case, output)


@pytest.mark.parametrize("body,name", [
    (SEQ, "a bare sequence, as an older installed build writes"),
    ("", "an empty file"),
    (">myotome_24hpf_designed_provenance-tool\n", "a header with no bases"),
    (f">a\n{SEQ}\n{SEQ}\n", "three lines"),
])
def test_a_file_that_is_not_a_two_line_record_says_so(tmp_path, body, name):
    """Each shape names its own fault, rather than all of them naming provenance.

    ``check_design_acceptance.py run`` launches the selected interpreter's
    installed package. A checkout at this head run against an older install
    writes a bare sequence, and reporting that as a provenance failure sends
    the reader to look at the wrong thing.
    """
    case = case_file(tmp_path)
    output, session = synthetic_output(tmp_path, case)
    (output / "sequence.txt").write_text(body)

    with pytest.raises(acceptance.ContractError) as caught:
        acceptance.check(case, output)

    assert "is not a two-line FASTA record" in str(caught.value), name
    assert "records no tool provenance" not in str(caught.value), name


def test_two_lines_without_a_header_prefix_name_the_prefix(tmp_path):
    """The fault one condition further in than the test above reaches.

    Every shape in that test is rejected by the line count, so the ``>``
    clause was never read. Bundled with the count, a two-line file whose
    first line lacks ``>`` reported "is not a two-line FASTA record" -- and
    the file IS two lines. Measured: with that clause mutated to ``True``,
    45 tests still passed.
    """
    case = case_file(tmp_path)
    output, session = synthetic_output(tmp_path, case)
    (output / "sequence.txt").write_text(f"{SEQ}\n{SEQ}\n")

    with pytest.raises(acceptance.ContractError) as caught:
        acceptance.check(case, output)

    message = str(caught.value)
    assert "line 1 is not a FASTA header" in message
    assert "is not a two-line FASTA record" not in message
    assert "records no tool provenance" not in message


def test_an_angle_bracket_away_from_position_zero_is_not_a_header(tmp_path):
    """The header require must read the FIRST character, not the whole line.

    The test above writes a first line with no ``>`` anywhere, so a prefix
    test and a substring test agree on it and the fixture cannot tell them
    apart. Measured on e0c27995: mutating ``seq_lines[0].startswith(">")``
    to ``">" in seq_lines[0]`` left 46 tests passing.

    This line is the shape that separates them. It carries a ``>`` at index
    1, so the substring form accepts it, and it carries the provenance token
    as well, so the two requires on either side both pass and the whole block
    returns clean under the mutation.

    ``DesignResult.to_fasta`` uses a caller-supplied ``header`` verbatim and
    only appends the provenance suffix, so it builds this shape whenever a
    caller passes a header whose ``>`` is at a non-zero index. A header with
    no ``>`` at all fails the SAME require as the previous test, one line
    earlier in the file. The suffix is ``_provenance-`` plus the result's
    provenance, so the exact tail depends on that field and is not part of
    what either test is measuring. No call site in ``src/`` passes a header
    at all today: both callers, ``sdk/compat.py:202`` and
    ``cli/main.py:1106``, call ``to_fasta()`` bare.
    """
    case = case_file(tmp_path)
    output, session = synthetic_output(tmp_path, case)
    (output / "sequence.txt").write_text(f"x>_provenance-tool\n{SEQ}\n")

    with pytest.raises(acceptance.ContractError) as caught:
        acceptance.check(case, output)

    message = str(caught.value)
    assert "line 1 is not a FASTA header" in message
    assert "is not a two-line FASTA record" not in message
    assert "records no tool provenance" not in message


def test_a_fastq_header_is_not_a_fasta_header(tmp_path):
    """The marker is ``>`` alone, so a second marker must not be accepted.

    The two fixtures above pin the first character as ``A`` and as ``x``.
    Neither tells a prefix test on ``">"`` apart from a prefix test on a
    wider set. Measured at c76d8a31: widening the require to
    ``seq_lines[0].startswith((">", "@"))`` left all 44 tests passing, and this
    line -- a FASTQ header, two lines, carrying the provenance token -- was
    accepted as a FASTA record.

    FASTQ is the shape a sequence arrives in from a sequencer, so a reader
    who widened the marker to take both formats would be making a plausible
    change, not a nonsense one. This case is what says no.
    """
    case = case_file(tmp_path)
    output, session = synthetic_output(tmp_path, case)
    (output / "sequence.txt").write_text(
        f"@myotome_24hpf_designed_provenance-tool\n{SEQ}\n"
    )

    with pytest.raises(acceptance.ContractError) as caught:
        acceptance.check(case, output)

    message = str(caught.value)
    assert "line 1 is not a FASTA header" in message
    assert "is not a two-line FASTA record" not in message
    assert "records no tool provenance" not in message


def fake_interpreter(tmp_path, body):
    path = tmp_path / "synthetic_python"
    path.write_text(f"#!{sys.executable}\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


@pytest.mark.parametrize("body,timeout,timed_out,expected", [
    ("import sys\nsys.exit(7)\n", 3, False, "design process exited 7"),
    ("import time\ntime.sleep(10)\n", 0.1, True, "design process timed out"),
])
def test_synthetic_subprocess_failure_and_timeout_are_recorded(
    tmp_path, monkeypatch, body, timeout, timed_out, expected,
):
    """Each cause names itself. One message for four causes cannot.

    ``expected`` is a literal per row, not derived from the script, so an
    edit to a message in ``check_design_acceptance.py`` fails here instead
    of silently agreeing with itself.
    """
    case = case_file(tmp_path, timeout_seconds=timeout)
    interpreter = fake_interpreter(tmp_path, body)
    monkeypatch.setattr(acceptance, "interpreter_provenance", lambda path: {
        "executable": str(path), "version": "synthetic", "package_origin": "synthetic",
    })
    output = tmp_path / "attempt"
    with pytest.raises(acceptance.ContractError, match=re.escape(expected)):
        acceptance.run(case, output, interpreter)
    record = json.loads((output / "run_metadata.json").read_text())
    assert record["timed_out"] is timed_out
    assert record["returncode"] != 0
    assert record["command"][1:5] == ["-I", "-m", "agenticcre.cli", "design"]
    assert (output / "stdout.log").exists() and (output / "stderr.log").exists()


def test_preexisting_output_and_asset_hash_fail_before_launch(tmp_path, monkeypatch):
    asset = tmp_path / "weights.bin"
    asset.write_bytes(b"synthetic asset")
    case = case_file(tmp_path, assets=[{"path": "weights.bin", "sha256": "0" * 64}])
    monkeypatch.setattr(acceptance, "interpreter_provenance", lambda path: pytest.fail("must not inspect interpreter"))
    with pytest.raises(acceptance.ContractError, match="hash mismatch"):
        acceptance.run(case, tmp_path / "attempt", sys.executable)
    assert not (tmp_path / "attempt").exists()
    case = case_file(tmp_path)
    (tmp_path / "attempt").mkdir()
    with pytest.raises(acceptance.ContractError, match="already exists"):
        acceptance.run(case, tmp_path / "attempt", sys.executable)


def test_rejects_late_tool_failure_and_ambiguous_selected_dna(tmp_path):
    case = case_file(tmp_path)
    output, session = synthetic_output(tmp_path, case)
    with (session / "tool_calls.jsonl").open("a") as stream:
        stream.write(json.dumps({"event": "tool_failure", "tool_name": "grelu_predict",
                                 "is_error": True}) + "\n")
    with pytest.raises(acceptance.ContractError, match="tool log records a failure"):
        acceptance.check(case, output)
    (session / "tool_calls.jsonl").write_text(json.dumps({
        "event": "tool_call", "tool_name": "optimize_sequence", "has_output": True,
    }) + "\n")
    update_json(session / "master_report.json", lambda v: v["ranked_candidates"][1].update(sequence=SEQ))
    (session / "final_sequences.fasta").write_text(f">selected\n{SEQ}\n>other\n{SEQ}\n")
    with pytest.raises(acceptance.ContractError, match="uniquely link"):
        acceptance.check(case, output)


def test_synthetic_process_receives_bounded_flags_clean_python_path_and_temp_cwd(tmp_path, monkeypatch):
    case = case_file(tmp_path, optimizer="ledidi", max_turns=4)
    body = (
        "import json,os,sys\n"
        "from pathlib import Path\n"
        "out=Path(sys.argv[sys.argv.index('--output')+1])\n"
        "(out/'synthetic_observed.json').write_text(json.dumps({"
        "'argv':sys.argv[1:],'cwd':os.getcwd(),"
        "'pythonpath':os.environ.get('PYTHONPATH'),'pythonhome':os.environ.get('PYTHONHOME')}))\n"
        "sys.exit(9)\n"
    )
    interpreter = fake_interpreter(tmp_path, body)
    monkeypatch.setattr(acceptance, "interpreter_provenance", lambda path: {
        "executable": str(path), "version": "synthetic", "package_origin": "synthetic",
    })
    monkeypatch.setenv("PYTHONPATH", "poisoned-path")
    monkeypatch.setenv("PYTHONHOME", "poisoned-home")
    output = tmp_path / "attempt"
    with pytest.raises(acceptance.ContractError, match="design process exited 9"):
        acceptance.run(case, output, interpreter)
    observed = json.loads((output / "synthetic_observed.json").read_text())
    assert observed["pythonpath"] is None and observed["pythonhome"] is None
    # The platform temp dir is not /tmp everywhere: on macOS TMPDIR is a per-user
    # /var/folders path, and os.getcwd() reports it symlink-resolved.
    child_cwd = Path(observed["cwd"])
    assert child_cwd.name.startswith("agenticcre-design-acceptance-")
    assert child_cwd.parent == Path(tempfile.gettempdir()).resolve()
    argv = observed["argv"]
    assert argv[:4] == ["-I", "-m", "agenticcre.cli", "design"]
    assert argv[argv.index("--optimizer") + 1] == "ledidi"
    assert argv[argv.index("--max-turns") + 1] == "4"
    assert argv[argv.index("--execution") + 1] == "direct"
    assert argv[argv.index("--execution-profile") + 1] == "tool-only"
    assert "--no-ui" in argv


def test_cli_check_summary_does_not_claim_scientific_validation(tmp_path, capsys):
    case = case_file(tmp_path)
    output, _ = synthetic_output(tmp_path, case)
    assert acceptance.main(["check", "--case", str(case), "--output", str(output)]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["artifact_contract_passed"] is True
    assert summary["scientific_validation"] == "not_assessed"
    assert "release_ready" not in summary
    update_json(output / "design_result.json", lambda v: v.update(status="pending"))
    assert acceptance.main(["check", "--case", str(case), "--output", str(output)]) == 1
    summary = json.loads(capsys.readouterr().out)
    assert summary["artifact_contract_passed"] is False
    assert summary["scientific_validation"] == "not_assessed"


def test_installed_cli_preflight_rejects_missing_required_flag(tmp_path):
    interpreter = fake_interpreter(tmp_path, (
        "import json,sys\n"
        "if '-c' in sys.argv:\n"
        " print(json.dumps({'executable':sys.executable,'version':'synthetic',"
        "'package_origin':'/synthetic/agenticcre/__init__.py'}))\n"
        "else:\n"
        " print('--no-ui --max-turns --optimizer')\n"
    ))
    with pytest.raises(acceptance.ContractError, match="execution-profile"):
        acceptance.interpreter_provenance(interpreter)


@pytest.mark.parametrize("key,value", [
    ("timeout_seconds", 0), ("timeout_seconds", float("inf")),
    ("max_turns", True), ("expected_dna_length", -1),
    ("required_score_keys", ["specificity", "specificity"]),
])
def test_case_rejects_unbounded_or_ambiguous_limits(tmp_path, key, value):
    path = case_file(tmp_path, **{key: value})
    with pytest.raises(acceptance.ContractError):
        acceptance.load_case(path)


def test_malformed_empty_fasta_header_is_contract_error(tmp_path):
    case = case_file(tmp_path)
    output, session = synthetic_output(tmp_path, case)
    (session / "final_sequences.fasta").write_text(">\nACGT\n")
    with pytest.raises(acceptance.ContractError, match="empty header"):
        acceptance.check(case, output)


def test_rejects_stale_or_missing_full_role_report(tmp_path):
    case = case_file(tmp_path)
    output, session = synthetic_output(tmp_path, case)
    update_json(session / "master_report.json", lambda v: v.update(user_goal="older goal"))
    with pytest.raises(acceptance.ContractError, match="goal differs"):
        acceptance.check(case, output)
    update_json(session / "master_report.json", lambda v: v.update(user_goal="Synthetic muscle enhancer design"))
    update_json(session / "master_report.json", lambda v: v["audit_json"].update(sequence_provenance="prose_scrape"))
    with pytest.raises(acceptance.ContractError, match="sequence provenance"):
        acceptance.check(case, output)
    update_json(session / "master_report.json", lambda v: v["audit_json"].update(sequence_provenance="tool"))
    (session / "ml_prediction_report.json").unlink()
    with pytest.raises(acceptance.ContractError, match="missing artifact"):
        acceptance.check(case, output)


def test_timeout_kills_child_that_ignores_sigterm(tmp_path, monkeypatch):
    case = case_file(tmp_path, timeout_seconds=0.4)
    body = (
        "import subprocess,sys,time\n"
        "from pathlib import Path\n"
        "out=Path(sys.argv[sys.argv.index('--output')+1])\n"
        "child=subprocess.Popen([sys.executable,'-c',"
        "'import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(30)'])\n"
        "(out/'synthetic_child_pid.txt').write_text(str(child.pid))\n"
        "time.sleep(30)\n"
    )
    interpreter = fake_interpreter(tmp_path, body)
    monkeypatch.setattr(acceptance, "interpreter_provenance", lambda path: {
        "executable": str(path), "version": "synthetic", "package_origin": "synthetic",
    })
    output = tmp_path / "attempt"
    with pytest.raises(acceptance.ContractError, match="design process timed out"):
        acceptance.run(case, output, interpreter)
    child_pid = int((output / "synthetic_child_pid.txt").read_text())
    assert_child_stopped(child_pid, timeout=1)


def test_interrupted_wait_kills_synthetic_process_and_records_interruption(tmp_path, monkeypatch):
    case = case_file(tmp_path, timeout_seconds=3)
    interpreter = fake_interpreter(tmp_path, "import time\ntime.sleep(30)\n")
    monkeypatch.setattr(acceptance, "interpreter_provenance", lambda path: {
        "executable": str(path), "version": "synthetic", "package_origin": "synthetic",
    })
    real_popen = acceptance.subprocess.Popen

    class InterruptedProcess:
        def __init__(self, *args, **kwargs):
            self.child = real_popen(*args, **kwargs)
            self.pid = self.child.pid
            InterruptedProcess.last_pid = self.pid
            self.first_wait = True

        def wait(self, *args, **kwargs):
            if self.first_wait:
                self.first_wait = False
                raise KeyboardInterrupt("synthetic operator interrupt")
            return self.child.wait(*args, **kwargs)

        def poll(self):
            return self.child.poll()

        @property
        def returncode(self):
            return self.child.returncode

    monkeypatch.setattr(acceptance.subprocess, "Popen", InterruptedProcess)
    output = tmp_path / "attempt"
    with pytest.raises(acceptance.ContractError, match="interrupted"):
        acceptance.run(case, output, interpreter)
    record = json.loads((output / "run_metadata.json").read_text())
    assert "KeyboardInterrupt" in record["interrupted"]
    assert record["returncode"] != 0
    assert not Path(f"/proc/{InterruptedProcess.last_pid}").exists()


def test_venv_interpreter_symlink_is_preserved_in_preflight_and_command(tmp_path, monkeypatch):
    case = case_file(tmp_path)
    binary = fake_interpreter(tmp_path, "import sys\nsys.exit(3)\n")
    symlink = tmp_path / "venv_python"
    symlink.symlink_to(binary)
    seen = []

    def preflight(path):
        seen.append(str(path))
        return {"executable": str(path), "version": "synthetic", "package_origin": "synthetic"}

    monkeypatch.setattr(acceptance, "interpreter_provenance", preflight)
    output = tmp_path / "attempt"
    with pytest.raises(acceptance.ContractError, match="design process exited 3"):
        acceptance.run(case, output, symlink)
    record = json.loads((output / "run_metadata.json").read_text())
    assert seen == [str(symlink)]
    assert record["command"][0] == str(symlink)
    assert record["interpreter"]["executable"] == str(symlink)


@pytest.mark.parametrize("bad_id", [{"unhashable": True}, ["unhashable"]])
def test_malformed_tool_use_id_is_structured_contract_failure(tmp_path, bad_id):
    case = case_file(tmp_path)
    output, session = synthetic_output(tmp_path, case)
    (session / "tool_calls.jsonl").write_text(json.dumps({
        "event": "tool_end", "tool_use_id": bad_id, "is_error": False,
    }) + "\n")
    with pytest.raises(acceptance.ContractError, match="malformed tool use ID"):
        acceptance.check(case, output)


def test_production_shaped_multiple_pick_roles_can_select_same_id(tmp_path):
    case = case_file(tmp_path)
    output, session = synthetic_output(tmp_path, case)
    # rank_pareto can name the same sequence for all three objective roles.
    update_json(session / "master_report.json", lambda v: v["final_picks"].extend([
        {"seq_id": "selected", "role": "max_log_gap"},
        {"seq_id": "selected", "role": "max_simple_gap"},
    ]))
    assert acceptance.check(case, output)["selected_seq_id"] == "selected"
    update_json(session / "master_report.json", lambda v: v["final_picks"].append(
        {"seq_id": "other", "role": "max_activity"}))
    with pytest.raises(acceptance.ContractError, match="duplicate final pick role"):
        acceptance.check(case, output)
