"""The interactive harness detects a question, reads its options and answers it.

Issue #742. The harness drives `agenticcre design` under a pseudo terminal. These tests
cover the parts that decide what it answers, and one end-to-end run against a stand-in
command, so no model is called and no job is submitted.
"""
import json
import subprocess
import threading
import time
import sys
import os
from pathlib import Path

import pytest

HARNESS = Path(__file__).resolve().parents[2] / "scripts" / "e2e-tests" / "interactive_design_harness.py"

sys.path.insert(0, str(HARNESS.parent))
import interactive_design_harness as harness  # noqa: E402

# The option sets six live runs produced on 2026-12-17 and 2026-12-18. Each
# entry is the whole text of one option, as the terminal writes it.
MEASURED_LABEL_SETS = [
    ["Proceed", "Modify", "Decline"],
    ["Proceed with this plan (Recommended)", "Modify a parameter", "Decline"],
    ["Proceed as shown (Recommended)", "Modify parameters", "Decline / stop"],
    ["Yes, I approve the design plan", "No, do not execute"],
    ["Zebrafish", "Human", "Mouse"],
    # The plan question of the run on 2026-12-18. Every label holds the dash
    # that separates a label from its description, and two begin "Modify".
    ["Proceed — 200bp Decima-native element (Recommended) — Optimize a 200bp element",
     "Modify — 200bp core + concatenate approach — Build a 200bp core, then tile it",
     "Modify — attempt 500bp single element via Ledidi — Off-distribution for Decima",
     "Decline — stop here — No design is run"],
]


def test_prompt_pattern_matches_every_prompt_the_cli_writes():
    # The four prompts of src/agenticcre/cli/questions.py, stated here as literals.
    for prompt in ("Number or text: ", "Numbers or text, comma-separated: ",
                   "Your answer: ", "Number or label: "):
        assert harness.PROMPT_PATTERN.search("question\n" + prompt), prompt


def test_prompt_pattern_ignores_ordinary_output():
    for line in ("Loading zebrafish-specific Decima model...",
                 "  2. Modify — Change one or more of: length, iterations",
                 "Tool completed successfully"):
        assert not harness.PROMPT_PATTERN.search(line), line


def test_read_options_keeps_the_whole_option_text():
    block = (
        "Which organism?\n"
        "  1. Zebrafish — Danio rerio, the default\n"
        "  2. Human — Homo sapiens\n"
        "Number or text: "
    )
    assert harness.read_options(block) == [
        ("1", "Zebrafish — Danio rerio, the default"),
        ("2", "Human — Homo sapiens"),
    ]


def test_read_options_keeps_two_options_apart_when_their_labels_match():
    """The plan question of the live run on 2026-12-18, quoted from the terminal.

    Cutting each option at its first " — " gave Proceed / Modify / Modify /
    Decline. The reader could not tell options 2 and 3 apart, and one defect
    report (issue #757) was filed against the product for it.
    """
    block = (
        "Design plan — approve this plan?\n"
        "  1. Proceed — 200bp Decima-native element (Recommended) — Optimize a 200bp element\n"
        "  2. Modify — 200bp core + concatenate approach — Build a 200bp core, then tile it\n"
        "  3. Modify — attempt 500bp single element via Ledidi — Off-distribution for Decima\n"
        "  4. Decline — stop here — No design is run\n"
        "Number or label: "
    )

    options = harness.read_options(block)

    assert len(options) == 4
    assert len({text for _, text in options}) == 4
    assert options[1] == ("2", "Modify — 200bp core + concatenate approach — Build a 200bp core, then tile it")
    assert options[2] == ("3", "Modify — attempt 500bp single element via Ledidi — Off-distribution for Decima")


def test_auto_mode_reads_a_marker_that_sits_after_the_description_dash():
    """The marker of the 2026-12-18 plan question was lost by the old split."""
    options = [
        ("1", "Proceed — 200bp Decima-native element (Recommended) — Optimize a 200bp element"),
        ("2", "Modify — 200bp core + concatenate approach — Build a 200bp core, then tile it"),
        ("3", "Decline — stop here — No design is run"),
    ]

    assert harness.answer_auto(options) == ("1", "agent-recommended")


def test_auto_mode_answers_the_number_of_the_recommended_option():
    options = [("1", "Modify the plan"), ("2", "Proceed as shown (Recommended)"),
               ("3", "Decline")]

    assert harness.answer_auto(options) == ("2", "agent-recommended")


@pytest.mark.parametrize("options", MEASURED_LABEL_SETS)
def test_auto_mode_answers_every_measured_option_set(options):
    numbered = [(str(n), text) for n, text in enumerate(options, 1)]
    reply, rule = harness.answer_auto(numbered)
    recommended = [number for number, text in numbered
                   if "(recommended)" in text.lower()]
    if recommended:
        assert reply == recommended[0]
        assert rule == "agent-recommended"
        chosen = dict(numbered)[reply]
        assert chosen.lower().count("(recommended)") == 1
    else:
        assert reply == harness.DEFER_TEXT
        assert rule == "defer-to-agent"


def test_auto_mode_hands_the_choice_back_when_no_option_is_listed():
    assert harness.answer_auto([]) == (harness.DEFER_TEXT, "defer-no-options")


def test_file_mode_writes_the_question_and_reads_the_answer(tmp_path):
    question = {"index": 1, "options": ["A", "B"]}

    def reply_once():
        # The harness deletes a stale answer before it waits, so write after it starts.
        for _ in range(100):
            if (tmp_path / "pending_question.json").exists():
                (tmp_path / "answer.txt").write_text("B\n")
                return
            time.sleep(0.05)

    writer = threading.Thread(target=reply_once)
    writer.start()
    reply, rule = harness.answer_from_file(tmp_path, question, timeout=10.0)
    writer.join()
    assert reply == "B"
    assert rule == "from-file"
    assert not (tmp_path / "answer.txt").exists()
    assert not (tmp_path / "pending_question.json").exists()


def test_file_mode_ignores_an_answer_written_before_the_question(tmp_path):
    """A stale answer must not be read as the answer to the next question."""
    (tmp_path / "answer.txt").write_text("stale\n")
    reply, rule = harness.answer_from_file(tmp_path, {"index": 1}, timeout=1.5)
    assert reply == harness.DEFER_TEXT
    assert rule == "file-timeout"


def test_file_mode_gives_up_and_says_so(tmp_path):
    reply, rule = harness.answer_from_file(tmp_path, {"index": 1}, timeout=1.5)
    assert reply == harness.DEFER_TEXT
    assert rule == "file-timeout"


def test_end_to_end_against_a_stand_in_command(tmp_path):
    """One full run: the harness answers two questions and records the exchange."""
    fake = tmp_path / "fake-agenticcre"
    fake.write_text(
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "print('AgenticCRE stand-in')\n"
        "print('Which organism?')\n"
        "print('  1. Zebrafish (Recommended) — the default')\n"
        "print('  2. Human — Homo sapiens')\n"
        "sys.stdout.write('Number or text: '); sys.stdout.flush()\n"
        "first = sys.stdin.readline().strip()\n"
        "print()\n"
        "print('Approve the plan?')\n"
        "print('  1. Proceed as shown — run it')\n"
        "print('  2. Decline — stop')\n"
        "sys.stdout.write('Number or label: '); sys.stdout.flush()\n"
        "second = sys.stdin.readline().strip()\n"
        "print(f'got [{first}] [{second}]')\n"
    )
    fake.chmod(0o755)
    case = tmp_path / "case"
    completed = subprocess.run(
        [sys.executable, str(HARNESS), "--case-dir", str(case),
         "--goal", "design a 500-bp synthetic enhancer for zebrafish notochord",
         "--answers", "auto", "--wall-seconds", "60", "--reply-delay", "0",
         "--binary", str(fake)],
        capture_output=True, text=True, timeout=120,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    result = json.loads((case / "result.json").read_text())
    assert result["exit_code"] == 0
    assert result["question_count"] == 2
    assert result["stop_reason"] == ""
    asked = [q["options"] for q in result["questions"]]
    # The record carries the number the terminal printed, because that is what
    # the harness types back.
    assert asked[0] == ["1. Zebrafish (Recommended) — the default",
                        "2. Human — Homo sapiens"]
    assert asked[1] == ["1. Proceed as shown — run it", "2. Decline — stop"]
    assert result["questions"][0]["answer"] == "1"
    assert result["questions"][1]["answer"] == harness.DEFER_TEXT
    lines = (case / "transcript.jsonl").read_text().strip().splitlines()
    assert len(lines) == 2
    assert "got [1]" in (case / "terminal.raw").read_text(errors="replace")


def test_resolve_binary_returns_the_path_of_a_command_on_path(tmp_path):
    binary = tmp_path / "agenticcre"
    binary.write_text("#!/bin/sh\nexit 0\n")
    binary.chmod(0o755)

    found = harness.resolve_binary("agenticcre", {"PATH": str(tmp_path)})

    assert found == str(binary)


def test_resolve_binary_names_the_fix_when_the_command_is_not_on_path(tmp_path):
    """The fork raised FileNotFoundError and named no fix (macOS, 2026-12-18)."""
    with pytest.raises(SystemExit) as caught:
        harness.resolve_binary("agenticcre", {"PATH": str(tmp_path)})

    message = str(caught.value)
    assert "agenticcre is not on PATH" in message
    assert "source .venv/bin/activate" in message
    assert "--binary" in message


def test_resolve_binary_reports_a_path_that_is_missing(tmp_path):
    missing = tmp_path / "bin" / "agenticcre"

    with pytest.raises(SystemExit) as caught:
        harness.resolve_binary(str(missing), {"PATH": str(tmp_path)})

    assert "is not an executable file" in str(caught.value)


def test_resolve_binary_reports_a_file_without_the_execute_bit(tmp_path):
    """A file that exists and cannot be run. The test above covers a missing one."""
    present = tmp_path / "agenticcre"
    present.write_text("#!/bin/sh\nexit 0\n")
    present.chmod(0o644)

    with pytest.raises(SystemExit) as caught:
        harness.resolve_binary(str(present), {"PATH": str(tmp_path)})

    assert "is not an executable file" in str(caught.value)


def test_resolve_binary_returns_an_absolute_path(tmp_path, monkeypatch):
    """The child runs with cwd set to the case directory, not the harness's.

    A relative path passed this check and then raised FileNotFoundError
    inside Popen, which is the traceback this function exists to replace.
    """
    binary = tmp_path / "agenticcre"
    binary.write_text("#!/bin/sh\nexit 0\n")
    binary.chmod(0o755)
    monkeypatch.chdir(tmp_path)

    resolved = harness.resolve_binary("./agenticcre", {"PATH": str(tmp_path)})

    assert os.path.isabs(resolved)
    assert Path(resolved).resolve() == binary.resolve()


def test_the_defer_sentence_is_the_one_the_agent_reads():
    """Written here as a literal. Every other test compares against the constant.

    Replacing DEFER_TEXT with "x" left all 24 tests green, so the sentence the
    agent actually receives was pinned by nothing.
    """
    assert harness.DEFER_TEXT == (
        "Use your own best judgement and state the choice you made."
    )


def test_the_reply_is_the_printed_number_not_the_list_position():
    """``main`` cuts the block at 4000 characters, dropping the first options.

    After a cut, position no longer equals the printed number. Answering by
    position types a number that names a different option, and nothing on the
    screen says so.
    """
    block = (
        "  7. Option7 — one that survived the cut\n"
        "  8. Option8 — another\n"
        "  9. Option9 — another\n"
        "  10. Option10 — the last one (Recommended)\n"
        "Number or label: "
    )

    options = harness.read_options(block)

    assert options[0][0] == "7"
    assert harness.answer_auto(options) == ("10", "agent-recommended")


def test_a_marker_past_the_right_margin_is_still_read():
    """The pseudo terminal wraps at 120 columns without indenting.

    The marker moved from the first dash to the right margin, which is the
    same failure in a new place: the harness deferred to the agent on a
    question whose recommendation was on the screen.
    """
    block = (
        "  1. Proceed with the 200bp Decima-native element at the MHB_default"
        " insertion site — Optimize a 200bp element with the\n"
        "log_gap objective (Recommended)\n"
        "  2. Decline — stop here\n"
        "Number or label: "
    )

    options = harness.read_options(block)

    assert len(options) == 2
    assert "(Recommended)" in options[0][1]
    assert harness.answer_auto(options) == ("1", "agent-recommended")


def test_the_prompt_line_does_not_join_the_last_option():
    block = "  1. Zebrafish — the default\nNumber or text: "

    assert harness.read_options(block) == [("1", "Zebrafish — the default")]


def test_end_to_end_answers_a_plan_question_by_number(tmp_path):
    """Two options start with the same word. The number has to pick the right one."""
    fake = tmp_path / "fake-agenticcre"
    fake.write_text(
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "print('Design plan — approve this plan?')\n"
        "print('  1. Proceed — 200bp element — run it as shown')\n"
        "print('  2. Modify — 200bp core + concatenate — tile a core')\n"
        "print('  3. Modify — 500bp single element (Recommended) — one element\u2026')\n"
        "print('  4. Decline — stop here — nothing runs')\n"
        "sys.stdout.write('Number or label: '); sys.stdout.flush()\n"
        "answer = sys.stdin.readline().strip()\n"
        "print(f'chose [{answer}]')\n"
    )
    fake.chmod(0o755)
    case = tmp_path / "case"
    completed = subprocess.run(
        [sys.executable, str(HARNESS), "--case-dir", str(case),
         "--goal", "design a 500-bp synthetic enhancer for zebrafish notochord",
         "--answers", "auto", "--wall-seconds", "60", "--reply-delay", "0",
         "--binary", str(fake)],
        capture_output=True, text=True, timeout=120,
    )

    assert completed.returncode == 0, completed.stdout + completed.stderr
    result = json.loads((case / "result.json").read_text())
    assert result["question_count"] == 1
    question = result["questions"][0]
    assert question["prompt_kind"] == "Number or label"
    assert len(question["options"]) == 4
    assert question["answer"] == "3"
    assert question["answer_rule"] == "agent-recommended"
    assert "chose [3]" in (case / "terminal.raw").read_text(errors="replace")


def test_the_run_stops_with_the_message_when_the_binary_is_missing(tmp_path):
    """The check runs before the fork, so no pseudo terminal and no child start."""
    case = tmp_path / "case"
    completed = subprocess.run(
        [sys.executable, str(HARNESS), "--case-dir", str(case),
         "--goal", "design a 500-bp synthetic enhancer for zebrafish notochord",
         "--answers", "auto", "--wall-seconds", "60",
         "--binary", "agenticcre-that-is-not-installed"],
        capture_output=True, text=True, timeout=120,
    )

    assert completed.returncode != 0
    assert "agenticcre-that-is-not-installed is not on PATH" in completed.stderr
    assert "--binary" in completed.stderr
    assert not (case / "result.json").exists()
    assert "Traceback" not in completed.stderr


def test_child_environment_carries_the_name_the_mac_login_is_keyed_on(monkeypatch):
    """macOS reads the Claude login from the Keychain by $USER (2026-12-18)."""
    monkeypatch.setenv("USER", "someone")
    monkeypatch.setenv("LOGNAME", "someone")

    env = harness.child_environment()

    assert env["USER"] == "someone"
    assert env["LOGNAME"] == "someone"
    for name in ("HOME", "PATH", "TERM", "LANG"):
        assert name in env


def test_child_environment_omits_a_name_the_parent_does_not_set(monkeypatch):
    monkeypatch.delenv("USER", raising=False)
    monkeypatch.delenv("LOGNAME", raising=False)

    env = harness.child_environment()

    assert "USER" not in env
    assert "LOGNAME" not in env


def test_a_free_text_question_after_a_numbered_list_is_not_answered_with_a_number(tmp_path):
    """"Your answer" is the prompt kind questions.py prints when it has no labels.

    Prose shaped like a numbered list would otherwise be read as options, and
    the agent would receive the string "1" as a clarification answer.
    """
    fake = tmp_path / "fake-agenticcre"
    fake.write_text(
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "print('Three routes are open:')\n"
        "print('  1. A 200bp Decima-native element (Recommended)')\n"
        "print('  2. A 500bp element via Ledidi')\n"
        "print('  3. Tiling a core')\n"
        "print('Which timepoint should the design target?')\n"
        "sys.stdout.write('Your answer: '); sys.stdout.flush()\n"
        "reply = sys.stdin.readline().strip()\n"
        "print(f'got [{reply}]')\n"
    )
    fake.chmod(0o755)
    case = tmp_path / "case"

    completed = subprocess.run(
        [sys.executable, str(HARNESS), "--case-dir", str(case),
         "--goal", "design a 500-bp synthetic enhancer for zebrafish notochord",
         "--answers", "auto", "--wall-seconds", "60", "--reply-delay", "0",
         "--binary", str(fake)],
        capture_output=True, text=True, timeout=120,
    )

    assert completed.returncode == 0, completed.stdout + completed.stderr
    result = json.loads((case / "result.json").read_text())
    question = result["questions"][0]
    assert question["prompt_kind"] == "Your answer"
    assert question["options"] == []
    assert question["answer"] == harness.DEFER_TEXT
    assert question["answer_rule"] == "defer-no-options"
    assert f"got [{harness.DEFER_TEXT}]" in (case / "terminal.raw").read_text(errors="replace")
