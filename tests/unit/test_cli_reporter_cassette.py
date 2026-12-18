"""Local reporter input, landmark review, and forwarding through the design CLI."""
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from click import unstyle
from typer.testing import CliRunner

from agenticcre.cli import main as cli_main
from agenticcre.construct import build_scaffold
from tests.cli_color import assert_color_state


pytestmark = pytest.mark.unit
runner = CliRunner()


@pytest.fixture
def cassette_file(tmp_path):
    scaffold = build_scaffold()
    cassette = "ACGT" * 50 + scaffold.minimal_promoter_seq + scaffold.transcript_body
    # Includes a backbone around the modeled sequence. The editable interval
    # excludes the first and last five bases of the enhancer inside the cassette.
    path = tmp_path / "input.fasta"
    path.write_text(f">test record\nCC{cassette}TT\n")
    return path, f"3-{2 + len(cassette)}"


@pytest.fixture
def stub_result():
    return SimpleNamespace(
        success=True, status="completed", designed_sequence=None, metadata={},
        sequence_provenance="unknown", target_celltype=None, timepoint=None,
        scores={}, summary=lambda: "complete",
        # _save_results writes sequence.txt through to_fasta. This stand-in
        # has no sequence, so the method is never called, and a stand-in that
        # gains one must build the header the same way (issue #756).
        to_fasta=lambda: ">stub_provenance-unknown\n",
    )


@pytest.mark.parametrize(("flag", "expected", "mode", "expected_mode"), [
    ("ism", "ism", None, None), ("auto", "ledidi", None, "simple"),
    ("ledidi", "ledidi", "log_gap", "log_gap"),
])
def test_headless_passes_import_without_environment_leak(
        cassette_file, stub_result, monkeypatch, flag, expected, mode, expected_mode):
    path, cassette_span = cassette_file
    monkeypatch.setenv("AGENTICCRE_DEFAULT_OPTIMIZER", "ledidi")
    with patch("agenticcre.agent.AgenticCREAgent.run", new_callable=AsyncMock) as run:
        run.return_value = stub_result
        result = runner.invoke(cli_main.app, [
            "design", "my notochord reporter", "--no-ui", "--optimizer", flag,
            *(["--cassette-ledidi-objective", mode] if mode is not None else []),
            "--cassette-fasta", str(path), "--cassette-interval", cassette_span,
            "--editable-interval", "8-197", "--cassette-site", "pIGLET14a",
        ])

    assert result.exit_code == 0, (result.output, result.exception)
    cassette = run.await_args.kwargs["reporter_cassette"]
    assert run.await_args.kwargs["cassette_optimizer"] == expected
    assert run.await_args.kwargs["cassette_ledidi_objective"] == expected_mode
    assert cassette.metadata["editable_interval"] == "8-197"
    assert cassette.metadata["cassette_interval"] == cassette_span
    assert len(cassette.element) == 190
    assert cassette.insertion_site == "pIGLET14a"
    assert os.environ["AGENTICCRE_DEFAULT_OPTIMIZER"] == "ledidi"
    assert str(path) not in run.await_args.kwargs["goal"]


@pytest.mark.parametrize("format", ["fasta", "genbank"])
def test_interactive_collects_interval_and_site(cassette_file, stub_result, monkeypatch, format):
    path, cassette_span = cassette_file
    if format == "genbank":
        from Bio import SeqIO

        record = SeqIO.read(path, "fasta")
        record.annotations.update(molecule_type="DNA", topology="circular")
        path = path.with_suffix(".gb")
        SeqIO.write(record, path, "genbank")
    monkeypatch.delenv("AGENTICCRE_DEFAULT_OPTIMIZER", raising=False)
    real_prompt = cli_main.typer.prompt

    def replace_file_after_preview(*args, **kwargs):
        # The input can change while the user reviews the coordinates. The
        # reviewed DNA snapshot must reach the model.
        path.write_text(">changed\nA\n")
        return real_prompt(*args, **kwargs)

    monkeypatch.setattr(cli_main.typer, "prompt", replace_file_after_preview)
    with patch("agenticcre.cli.stream.StreamingUI.run_agent", new_callable=AsyncMock) as run:
        run.return_value = stub_result
        result = runner.invoke(cli_main.app, [
            "design", "notochord reporter", "--cassette-file", str(path),
            "--optimizer", "ledidi", "--cassette-ledidi-objective", "log_gap",
        ], input=f"{cassette_span}\n8-197\npIGLET14a\n")

    assert result.exit_code == 0, (result.output, result.exception)
    assert run.await_args.kwargs["cassette_ledidi_objective"] == "log_gap"
    text = unstyle(result.output)
    assert text.index("203-331") < text.index("Editable interval")
    assert "mNeonGreen" in text
    cassette = run.await_args.kwargs["reporter_cassette"]
    assert cassette.metadata["editable_interval"] == "8-197"
    assert cassette.insertion_site == "pIGLET14a"
    assert "AGENTICCRE_DEFAULT_OPTIMIZER" not in os.environ


@pytest.mark.parametrize("options", [
    ["--engine", "legacy"], ["--dry-run"], ["--demo"], ["--optimizer", "unknown"],
    ["--organism", "human"], ["--execution-profile", "trusted-shell"],
    ["--optimizer", "ism", "--cassette-ledidi-objective", "log_gap"],
    ["--optimizer", "ledidi", "--cassette-ledidi-objective", "custom"],
])
def test_unsupported_modes_fail_before_running(cassette_file, options):
    path, _ = cassette_file
    result = runner.invoke(cli_main.app, ["design", "test", "--cassette-fasta", str(path), *options])
    assert result.exit_code == 2
    assert "Editable interval in the record" not in unstyle(result.output)


def test_batch_requires_interval_and_site(cassette_file, monkeypatch, typer_color):
    path, _ = cassette_file
    monkeypatch.delenv("AGENTICCRE_DEFAULT_OPTIMIZER", raising=False)
    result = runner.invoke(cli_main.app, ["design", "test", "--cassette-fasta", str(path), "--no-ui"])
    assert result.exit_code == 2
    assert_color_state(result, typer_color)
    output = unstyle(result.output)
    assert "--editable-interval" in output
    assert "--cassette-site" in output


def test_objective_requires_an_imported_reporter(typer_color):
    result = runner.invoke(cli_main.app, ["design", "test", "--optimizer", "ledidi",
                                          "--cassette-ledidi-objective", "log_gap"])
    assert result.exit_code == 2
    assert_color_state(result, typer_color)
    assert "--cassette-file" in unstyle(result.output)


def test_interval_without_fasta_is_rejected(typer_color):
    result = runner.invoke(cli_main.app, ["design", "test", "--editable-interval", "1-200"])
    assert result.exit_code == 2
    assert_color_state(result, typer_color)
    assert "--cassette-fasta" in unstyle(result.output)


def test_flat_output_uses_completed_cassette_from_result(tmp_path, stub_result):
    stub_result.metadata["optimized_cassette_sequence"] = "CCGGTTAA"
    cli_main._save_results(stub_result, tmp_path)
    assert (tmp_path / "optimized_cassette.fasta").read_text() == (
        ">optimized_reporter_cassette\nCCGGTTAA\n"
    )


def test_output_hard_link_to_input_is_rejected_before_run(tmp_path, cassette_file):
    path, cassette_span = cassette_file
    original = path.read_bytes()
    (tmp_path / "sequence.txt").hardlink_to(path)
    with patch("agenticcre.agent.AgenticCREAgent.run", new_callable=AsyncMock) as run:
        result = runner.invoke(cli_main.app, [
            "design", "notochord reporter", "--no-ui", "--output", str(tmp_path),
            "--cassette-file", str(path), "--cassette-interval", cassette_span,
            "--editable-interval", "8-197", "--cassette-site", "pIGLET14a",
        ])
    assert result.exit_code == 2
    assert "directory separate from the input record" in unstyle(result.output)
    run.assert_not_awaited()
    assert path.read_bytes() == original


def test_unsuccessful_rerun_preserves_prior_fasta_under_a_separate_name(
        tmp_path, cassette_file, stub_result, monkeypatch):
    path, cassette_span = cassette_file
    output = tmp_path / "run"
    output.mkdir()
    stub_result.metadata["optimized_cassette_sequence"] = "CCGGTTAA"
    cli_main._save_results(stub_result, output)
    current_fasta = output / "optimized_cassette.fasta"
    previous = current_fasta.read_bytes()
    monkeypatch.setenv("AGENTICCRE_DEFAULT_OPTIMIZER", "decima_optimize")
    with patch("agenticcre.agent.AgenticCREAgent.run", new_callable=AsyncMock, return_value=None) as run:
        result = runner.invoke(cli_main.app, [
            "design", "notochord reporter", "--no-ui", "--output", str(output),
            "--cassette-fasta", str(path), "--cassette-interval", cassette_span,
            "--editable-interval", "8-197", "--cassette-site", "pIGLET14a",
        ])

    assert result.exit_code == 1, (result.output, result.exception)
    run.assert_awaited_once()
    assert not current_fasta.exists()
    assert [p.read_bytes() for p in output.glob("optimized_cassette.previous-*.fasta")] == [previous]
