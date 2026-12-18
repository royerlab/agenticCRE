#!/usr/bin/env python3
"""Drive an interactive `agenticcre design` run and record every question it asks.

`agenticcre design` reads its answers from a terminal. A pipe gives it none, so a run
started from a script never reaches the clarification questions, the plan gate or the
optimizer gate. This harness starts the command under a pseudo terminal, watches for a
question prompt, answers it, and writes down what happened.

Two answer modes:

  --answers auto   Pick the option the agent marked "(Recommended)". With none marked,
                   reply that the agent should use its own judgement. Runs unattended.
  --answers file   Write each question to pending_question.json and wait for answer.txt.
                   A person or another agent supplies each answer in their own words.

An option reaches the answerer whole, label and description together, because a
label can hold the " — " that separates them. Answer a question that lists
options with the option number. The terminal reads a number for every question
it asks, and a number names one option even when two labels start with the
same word.

Outputs, all under the case directory:

  terminal.raw         every byte the command wrote
  transcript.jsonl     one record per question: the block shown, the options, the answer
  result.json          exit code, elapsed time, the questions, the compute jobs, the result
  pending_question.json / answer.txt   the handshake files of --answers file

The harness submits no job and changes no environment. It passes through only the
variables named in PASSTHROUGH, so a run is reproducible from the command line alone.

Example, unattended:

    python scripts/e2e-tests/interactive_design_harness.py \\
        --case-dir /tmp/run1 \\
        --goal "design a 500-bp synthetic enhancer for zebrafish notochord" \\
        --answers auto --wall-seconds 14400

Example, answered by an agent:

    python scripts/e2e-tests/interactive_design_harness.py \\
        --case-dir /tmp/run1 --goal "..." --answers file --answer-timeout 900

Then, each time pending_question.json appears, write the answer into answer.txt.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import pty
import re
import select
import signal
import struct
import subprocess
import sys
import termios
import time
from pathlib import Path

# The prompts `agenticcre` prints when it waits for an answer. questions.py writes one
# of these at the end of the line, so the harness detects a question by the line ending.
PROMPT_PATTERN = re.compile(
    r"(Number or text|Numbers or text, comma-separated|Your answer|Number or label)[^\n]*: ?$"
)
ANSI_PATTERN = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07|\x1b[=>]|\r")
OPTION_PATTERN = re.compile(r"^\s*(\d+)\. (.+)$", flags=re.M)

# Variables the harness copies into the child. Everything else is dropped, so two runs
# of the same command line see the same environment.
PASSTHROUGH = (
    "AGENTICCRE_MAX_OPT_ITERS",
    "AGENTICCRE_MAX_OPT_INITS",
    "AGENTICCRE_SLURM_OUTPUT_DIR",
    "AGENTICCRE_EXECUTION_MODE",
    "AGENTICCRE_CLAUDE_BIN",
    "AGENTICCRE_CENSUS_VERSION",
    "DECIMA_CHECKPOINT_DIR",
    "AGENTICCRE_DECIMA_CHECKPOINT",
    "DECIMA_SRC_DIR",
    "AGENTICCRE_REPO_ROOT",
    "PYTHONPATH",
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_BASE_URL",
)

DEFER_TEXT = "Use your own best judgement and state the choice you made."


def clean(raw: bytes) -> str:
    """Strip the escape sequences so the text can be matched and read."""
    return ANSI_PATTERN.sub("", raw.decode("utf-8", "replace"))


def read_options(block: str) -> list[tuple[str, str]]:
    """Return ``(number, text)`` for each option, as the terminal printed it.

    The terminal writes ``N. <label> — <description>``. A label can hold that
    dash as well, so the text cannot be split into label and description with
    certainty. A live run on 2026-12-18 asked a plan question whose labels were
    "Proceed — 200bp Decima-native element (Recommended)" and two that began
    "Modify — ". Splitting on the first dash gave "Proceed", "Modify", "Modify"
    and "Decline", which hid the choice from the reader and lost the
    "(Recommended)" marker that :func:`answer_auto` reads.

    The number comes from the line, never from the list position. ``main``
    cuts the block at 4000 characters, so a long question loses its first
    options and position stops equalling the printed number. Answering by
    position there types a number that names a different option, and nothing
    on the screen says so.

    A long option wraps at the terminal's width, and the continuation carries
    the rest of the text, including a "(Recommended)" marker past the right
    margin. The pseudo terminal hard-wraps without indenting, so a
    continuation can start at column 0 and indentation cannot identify one.
    A line joins the option above it unless it starts a new option, is blank,
    or is the prompt that ends the question.
    """
    options: list[tuple[str, str]] = []
    for line in block.splitlines():
        match = OPTION_PATTERN.match(line)
        if match:
            options.append((match.group(1), match.group(2).strip()))
            continue
        if not options or not line.strip() or PROMPT_PATTERN.search(line.rstrip(" ")):
            continue
        number, text = options[-1]
        options[-1] = (number, f"{text} {line.strip()}")
    return options


def child_environment() -> dict:
    """Build the child's environment: a fixed base plus the passthrough names.

    ``USER`` is part of the base. On macOS the Claude login lives in the
    Keychain and the bundled CLI reads it by ``$USER``, so a child without that
    name reports "No credential was found" on a machine that is signed in.
    Measured on macOS 15 arm64 on 2026-12-18: with ``USER`` unset
    ``agenticcre auth status`` exits 1, and with it set the same command exits
    0 and names the claude.ai login. ``LOGNAME`` changed nothing in that test
    and is carried for symmetry.
    """
    env = {
        "HOME": os.environ.get("HOME", str(Path.home())),
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "TERM": "xterm-256color",
        "LANG": os.environ.get("LANG", "C.UTF-8"),
    }
    for name in ("USER", "LOGNAME"):
        if name in os.environ:
            env[name] = os.environ[name]
    for name in PASSTHROUGH:
        if name in os.environ:
            env[name] = os.environ[name]
    return env


def answer_auto(options: list[tuple[str, str]]) -> tuple[str, str]:
    """Pick the agent's own recommendation, or hand the choice back to the agent.

    The reply is the number the terminal printed beside the option, never the
    option's position in this list. The marker is matched against the whole
    option text, because the agent can write it after the description.
    """
    for number, option in options:
        if "(recommended)" in option.lower():
            return number, "agent-recommended"
    if options:
        return DEFER_TEXT, "defer-to-agent"
    return DEFER_TEXT, "defer-no-options"


def resolve_binary(name: str, env: dict) -> str:
    """Return the path of the command, or raise with the step that is missing.

    ``child_environment`` passes ``PATH`` through from the parent. A shell that
    has not activated the virtual environment has no ``agenticcre`` on it, and
    the fork then raised ``FileNotFoundError: [Errno 2] No such file or
    directory: 'agenticcre'``, which names no fix. Measured on macOS on
    2026-12-18.
    """
    import shutil

    found = shutil.which(name, path=env.get("PATH"))
    if found:
        # Absolute. The child runs with cwd set to the case directory, so a
        # path resolved against the harness's own directory raises
        # FileNotFoundError inside Popen, which is the traceback this
        # function exists to replace.
        return os.path.abspath(found)
    if os.path.sep in name:
        raise SystemExit(f"{name} is not an executable file. Give the path of the binary.")
    raise SystemExit(
        f"{name} is not on PATH. Activate the environment that holds it, for example\n"
        f"    source .venv/bin/activate\n"
        f"or name the binary with --binary /path/to/{name}."
    )


def answer_from_file(case: Path, record: dict, timeout: float) -> tuple[str, str]:
    """Write the question out and wait for somebody to write the answer back."""
    pending = case / "pending_question.json"
    answer = case / "answer.txt"
    if answer.exists():
        answer.unlink()
    pending.write_text(json.dumps(record, indent=1))
    deadline = time.time() + timeout
    while time.time() < deadline:
        if answer.exists():
            text = answer.read_text().strip()
            if text:
                answer.unlink()
                pending.unlink(missing_ok=True)
                return text, "from-file"
        time.sleep(1.0)
    pending.unlink(missing_ok=True)
    return DEFER_TEXT, "file-timeout"


def collect_jobs(case: Path, slurm_dir: str | None) -> list[str]:
    """Return the SLURM job ids the run produced, newest last."""
    roots = [case]
    if slurm_dir:
        roots.append(Path(slurm_dir))
    jobs: set[str] = set()
    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("agenticcre_*"):
            match = re.search(r"_(\d{6,})$", path.name)
            if match:
                jobs.add(match.group(1))
    return sorted(jobs)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--case-dir", required=True, help="where to write every output")
    parser.add_argument("--goal", required=True, help="the design goal to pass to the command")
    parser.add_argument("--answers", choices=("auto", "file"), default="auto")
    parser.add_argument("--wall-seconds", type=float, default=14400.0,
                        help="stop the run after this many seconds")
    parser.add_argument("--answer-timeout", type=float, default=900.0,
                        help="how long --answers file waits for answer.txt")
    parser.add_argument("--max-questions", type=int, default=24,
                        help="stop after this many questions, which catches a loop")
    parser.add_argument("--reply-delay", type=float, default=2.0,
                        help="wait this long before each answer")
    parser.add_argument("--binary", default="agenticcre", help="the command to run")
    parser.add_argument("--cwd", default=None, help="run the command here")
    parser.add_argument("extra", nargs=argparse.REMAINDER,
                        help="further arguments for `agenticcre design`")
    args = parser.parse_args()

    case = Path(args.case_dir).resolve()
    case.mkdir(parents=True, exist_ok=True)
    out_dir = case / "out"
    cwd = args.cwd or str(case)
    Path(cwd).mkdir(parents=True, exist_ok=True)

    env = child_environment()

    extra = [a for a in args.extra if a != "--"]
    command = [resolve_binary(args.binary, env), "design", args.goal, "-O", str(out_dir)] + extra

    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 120, 0, 0))
    child = subprocess.Popen(command, stdin=slave, stdout=slave, stderr=slave,
                             env=env, cwd=cwd, close_fds=True, start_new_session=True)
    os.close(slave)

    raw_path = case / "terminal.raw"
    transcript = case / "transcript.jsonl"
    raw = raw_path.open("wb")
    buffer = b""
    consumed = 0
    records: list[dict] = []
    start = time.time()
    stop_reason = ""

    def write_result() -> dict:
        result = {
            "command": command,
            "goal": args.goal,
            "answer_mode": args.answers,
            "cwd": cwd,
            "exit_code": child.returncode,
            "elapsed_seconds": round(time.time() - start, 1),
            "question_count": len(records),
            "questions": records,
            "stop_reason": stop_reason,
            "slurm_jobs": collect_jobs(out_dir, env.get("AGENTICCRE_SLURM_OUTPUT_DIR")),
            "output_dir": str(out_dir),
            "terminal_log": str(raw_path),
        }
        (case / "result.json").write_text(json.dumps(result, indent=1))
        return result

    while True:
        if time.time() - start > args.wall_seconds:
            stop_reason = f"wall limit {args.wall_seconds}s"
            break
        ready, _, _ = select.select([master], [], [], 0.5)
        if ready:
            try:
                chunk = os.read(master, 65536)
            except OSError:
                chunk = b""
            if chunk:
                buffer += chunk
                raw.write(chunk)
                raw.flush()
            elif child.poll() is not None:
                break
        tail = clean(buffer[consumed:])
        match = PROMPT_PATTERN.search(tail.rstrip(" "))
        if match:
            block = tail[-4000:]
            # "Your answer" is the prompt kind questions.py prints when it has
            # no labels, so a number means nothing there. Prose shaped like a
            # numbered list would otherwise be read as options and answered
            # with a bare "1".
            options = [] if match.group(1) == "Your answer" else read_options(block)
            record = {
                "index": len(records) + 1,
                "asked_at_seconds": round(time.time() - start, 2),
                "prompt_kind": match.group(1),
                # The number the terminal printed and the whole text of each
                # option. The number is what the harness types back.
                "options": [f"{number}. {text}" for number, text in options],
                "block": block,
            }
            if args.answers == "auto":
                reply, rule = answer_auto(options)
            else:
                reply, rule = answer_from_file(case, record, args.answer_timeout)
            time.sleep(args.reply_delay)
            record["answer"] = reply
            record["answer_rule"] = rule
            record["answered_at_seconds"] = round(time.time() - start, 2)
            os.write(master, reply.encode() + b"\n")
            consumed = len(buffer)
            records.append(record)
            with transcript.open("a") as handle:
                handle.write(json.dumps(record) + "\n")
            write_result()
            if len(records) >= args.max_questions:
                stop_reason = f"more than {args.max_questions} questions"
                break
        if child.poll() is not None and not ready:
            break

    if child.poll() is None:
        try:
            os.write(master, b"\x03")
        except OSError:
            pass
        for _ in range(20):
            if child.poll() is not None:
                break
            time.sleep(0.5)
        if child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                child.wait(timeout=15)
            except Exception:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    try:
        while True:
            ready, _, _ = select.select([master], [], [], 0.5)
            if not ready:
                break
            chunk = os.read(master, 65536)
            if not chunk:
                break
            buffer += chunk
            raw.write(chunk)
    except OSError:
        pass
    raw.close()
    try:
        child.wait(timeout=5)
    except Exception:
        pass

    result = write_result()
    print(json.dumps({k: v for k, v in result.items() if k != "questions"}, indent=1))
    return 0 if child.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
