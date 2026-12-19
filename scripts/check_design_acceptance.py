#!/usr/bin/env python3
"""Opt-in, artifact-only acceptance for an externally authorized design run."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time

DNA = re.compile(r"[ACGT]+\Z")
DESIGN_TOOLS = {
    "decima_optimize", "decima_optimize_seeds_wait", "similarity_optimize",
    "multi_init_optimize", "grelu_optimize", "ledidi_edit", "ledidi_optimize",
    "optimize_sequence", "mammalian_optimize",
}


class ContractError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ContractError(message)


def read_json(path):
    try:
        value = json.loads(path.read_text())
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ContractError(f"unreadable JSON {path.name}: {exc}") from exc
    require(isinstance(value, dict), f"{path.name} must be a JSON object")
    return value


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_case(path):
    case = read_json(path)
    for key in ("goal", "organism", "llm_model", "target_celltype", "optimizer"):
        require(isinstance(case.get(key), str) and case[key].strip(), f"case.{key} must be a nonempty string")
    require(case["optimizer"] in {"ism", "ledidi", "auto"}, "case.optimizer must be ism, ledidi, or auto")
    for key in ("expected_dna_length", "max_turns"):
        require(type(case.get(key)) is int and case[key] > 0, f"case.{key} must be a positive integer")
    timeout = case.get("timeout_seconds")
    require(type(timeout) in (int, float) and math.isfinite(timeout) and timeout > 0,
            "case.timeout_seconds must be finite and positive")
    keys = case.get("required_score_keys")
    require(isinstance(keys, list) and bool(keys) and all(isinstance(k, str) and k for k in keys)
            and len(set(keys)) == len(keys), "case.required_score_keys must be unique nonempty strings")
    require("timepoint" not in case or isinstance(case["timepoint"], str) and bool(case["timepoint"]),
            "case.timepoint must be a nonempty string when supplied")
    require(type(case.get("full_role_workflow", False)) is bool, "case.full_role_workflow must be boolean")
    assets = case.get("assets", [])
    require(isinstance(assets, list), "case.assets must be a list")
    for asset in assets:
        require(isinstance(asset, dict) and set(asset) == {"path", "sha256"},
                "each asset needs path and sha256")
        require(isinstance(asset["path"], str) and asset["path"] and
                isinstance(asset["sha256"], str) and re.fullmatch(r"[0-9a-fA-F]{64}", asset["sha256"]),
                "asset path or sha256 is invalid")
    return case


def verify_assets(case, case_path):
    checked = []
    for asset in case.get("assets", []):
        file = Path(asset["path"])
        if not file.is_absolute():
            file = case_path.parent / file
        require(file.is_file(), f"declared asset missing: {file}")
        actual = sha256(file)
        require(actual.lower() == asset["sha256"].lower(), f"declared asset hash mismatch: {file}")
        checked.append({"path": str(file.resolve()), "sha256": actual})
    return checked


def inside(root, path):
    require(not path.is_symlink(), f"symlink artifact rejected: {path}")
    resolved = path.resolve()
    require(resolved.is_relative_to(root.resolve()), f"artifact escapes output: {path}")
    require(path.is_file(), f"missing artifact: {path}")
    return path


def dna(value, label, length=None):
    require(isinstance(value, str) and DNA.fullmatch(value) is not None, f"{label} is not uppercase A/C/G/T DNA")
    if length is not None:
        require(len(value) == length, f"{label} length {len(value)} differs from {length}")
    return value


def fasta_records(path):
    records = {}
    current = None
    for line in path.read_text().splitlines():
        if line.startswith(">"):
            parts = line[1:].split(maxsplit=1)
            require(parts, "FASTA has empty header")
            identifier = parts[0]
            require(identifier not in records and not any(c.isspace() for c in identifier),
                    "FASTA has empty or duplicate IDs")
            records[identifier] = ""
            current = identifier
        else:
            require(current is not None and line.strip(), "malformed FASTA")
            records[current] += line.strip()
    require(records, "FASTA has no records")
    for identifier, sequence in records.items():
        dna(sequence, f"FASTA {identifier}")
    return records


def tool_log_has_design(path):
    starts = {}
    completed = False
    for line in path.read_text().splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ContractError("malformed tool_calls.jsonl") from exc
        require(isinstance(event, dict), "malformed tool_calls.jsonl record")
        require(event.get("event") != "tool_failure" and event.get("is_error") is not True,
                "session tool log records a failure")
        name = str(event.get("tool_name", "")).rsplit("__", 1)[-1]
        uid = event.get("tool_use_id")
        require(uid is None or isinstance(uid, str), "malformed tool use ID")
        if event.get("event") == "tool_start" and uid and name in DESIGN_TOOLS:
            starts[uid] = name
        if event.get("event") == "tool_end" and event.get("is_error") is False and uid in starts:
            require(not event.get("tool_name") or name == starts[uid],
                    "tool end name disagrees with start")
            completed = True
        if name in DESIGN_TOOLS and event.get("event") == "tool_call" and event.get("has_output") is True:
            completed = True
    return completed


def check(case_path, output):
    case_path = Path(case_path).resolve()
    case = load_case(case_path)
    output = Path(output)
    require(output.is_dir() and not output.is_symlink(), "output directory missing or symlinked")
    root = output.resolve()
    run = read_json(inside(root, output / "run_metadata.json"))
    require(run.get("case_sha256") == sha256(case_path), "run case hash differs from checked case")
    # Ordered from "never ran" to "ran and returned non-zero". A timed-out
    # or interrupted child is signalled, so its returncode is negative and a
    # returncode check placed first would report "exited -15" and hide the
    # cause. Each message names one cause; one message for five cannot.
    require(not run.get("launch_error"), "design process failed to launch")
    require(not run.get("interrupted"), "design process was interrupted")
    require("timed_out" in run, "run metadata has no timed_out flag")
    require(run["timed_out"] is False, "design process timed out")
    require(type(run.get("returncode")) is int,
            "run metadata has no integer returncode")
    require(run["returncode"] == 0,
            f"design process exited {run['returncode']}")
    result = read_json(inside(root, output / "design_result.json"))
    require(result.get("status") == "designed" and result.get("success") is True,
            "design result is not successful/designed")
    require(result.get("sequence_provenance") == "tool", "designed sequence lacks tool provenance")
    require(result.get("target_celltype") == case["target_celltype"], "target cell type mismatch")
    if "timepoint" in case:
        require(result.get("timepoint") == case["timepoint"], "timepoint mismatch")
    metadata = result.get("metadata")
    require(isinstance(metadata, dict), "missing result metadata")
    sdk_result = metadata.get("sdk_result")
    require(sdk_result is None or isinstance(sdk_result, dict), "malformed SDK result metadata")
    require(isinstance(metadata.get("tool_errors", []), list) and
            isinstance(metadata.get("sdk_failures", []), list), "malformed error metadata")
    require(not metadata.get("tool_errors") and not metadata.get("sdk_failures") and
            not (sdk_result or {}).get("is_error"), "result records tool or SDK errors")
    require(not result.get("error_message") and not result.get("errors"), "result records errors")
    sequence = dna(result.get("designed_sequence"), "designed_sequence", case["expected_dna_length"])
    # sequence.txt carries a FASTA header that names the provenance. Read
    # the header and the bases apart, so a reader of that file alone cannot
    # take a prose-scraped string for a tool-derived design.
    seq_lines = inside(root, output / "sequence.txt").read_text().strip().splitlines()
    # Three requires, not one. Bundled, an empty file, a header with no bases,
    # and the one-line file an older installed build writes all reported a
    # provenance failure. `check_design_acceptance.py run` launches the
    # selected interpreter's installed package, so a checkout at this head
    # run against a pre-#764 install is the case that misleads.
    #
    # The record shape and the header marker are also separate requires. A
    # two-line file whose first line lacks '>' is two lines, so bundling the
    # prefix with the count named the wrong fault for it -- the same defect
    # this check was split to remove, one condition further in.
    require(len(seq_lines) == 2, "sequence.txt is not a two-line FASTA record")
    require(seq_lines[0].startswith(">"),
            "sequence.txt line 1 is not a FASTA header")
    require("_provenance-tool" in seq_lines[0],
            "sequence.txt header records no tool provenance")
    require(seq_lines[1].strip() == sequence, "sequence.txt differs from design result")
    scores = result.get("scores")
    require(isinstance(scores, dict), "result scores missing")
    for key in case["required_score_keys"]:
        value = scores.get(key)
        require(type(value) in (int, float) and math.isfinite(value), f"score {key} missing or nonfinite/non-numeric")
    sessions = [p for p in output.iterdir() if p.name.startswith("session_") and p.is_dir()]
    require(len(sessions) == 1, f"expected exactly one session, found {len(sessions)}")
    session = sessions[0]
    require(not session.is_symlink() and session.resolve().is_relative_to(root), "session escapes output")
    recorded_session = metadata.get("session_dir")
    require(isinstance(recorded_session, str) and Path(recorded_session).resolve() == session.resolve(),
            "result session_dir does not identify the sole session")
    report = read_json(inside(root, session / "master_report.json"))
    require(report.get("user_goal") == case["goal"], "master report goal differs from case")
    require(inside(root, session / "master_report.md").read_text().strip(), "master_report.md empty")
    audit = report.get("audit_json")
    require(isinstance(audit, dict), "missing report audit")
    require(audit.get("sequence_provenance") == "tool" and
            audit.get("designed_sequence_present") is True,
            "master report sequence provenance differs from design result")
    ranking, export = audit.get("ranking"), audit.get("sequence_export")
    require(isinstance(ranking, dict) and ranking.get("status") == "passed" and
            isinstance(export, dict) and export.get("status") == "passed",
            "report ranking/export audit did not pass")
    if case.get("full_role_workflow", False):
        require(audit.get("missing_reports") == [], "full role workflow has missing reports")
        for role, filename in (("biologist", "biologist_report.json"),
                               ("ml", "ml_prediction_report.json"),
                               ("interpretation", "interpretation_report.json")):
            require(isinstance(report.get(role), dict) and bool(report[role]),
                    f"master report missing {role} section")
            require(bool(read_json(inside(root, session / filename))),
                    f"session {role} report empty")
    ranked = report.get("ranked_candidates")
    picks = report.get("final_picks")
    require(isinstance(ranked, list) and ranked and isinstance(picks, list) and picks,
            "report lacks ranked candidates or final picks")
    by_id = {}
    for row in ranked:
        require(isinstance(row, dict), "malformed ranked candidate")
        identifier = row.get("seq_id")
        require(isinstance(identifier, str) and identifier and identifier not in by_id,
                "invalid or duplicate ranked candidate ID")
        dna(row.get("sequence"), f"ranked candidate {identifier}")
        require(not row.get("sequence_error") and not row.get("error"), "ranked candidate has error")
        by_id[identifier] = row["sequence"]
    picked_ids = set()
    pick_roles = set()
    for pick in picks:
        require(isinstance(pick, dict) and isinstance(pick.get("seq_id"), str)
                and pick["seq_id"] in by_id, "final pick not found in ranking")
        role = pick.get("role")
        require(isinstance(role, str) and role and role not in pick_roles,
                "missing or duplicate final pick role")
        pick_roles.add(role)
        picked_ids.add(pick["seq_id"])
    require(export.get("records") == len(by_id), "sequence export count differs from ranking")
    fasta = fasta_records(inside(root, session / "final_sequences.fasta"))
    require(fasta == by_id, "FASTA IDs or DNA differ from ranked candidates")
    selected = {identifier for identifier in picked_ids if by_id[identifier] == sequence}
    require(len(selected) == 1 and sum(s == sequence for s in by_id.values()) == 1,
            "selected DNA does not uniquely link to a final pick")
    require(tool_log_has_design(inside(root, session / "tool_calls.jsonl")),
            "no completed design tool in session log")
    return {"artifact_contract_passed": True, "scientific_validation": "not_assessed",
            "selected_seq_id": next(iter(selected)), "session_dir": str(session.resolve()),
            "checked_score_keys": case["required_score_keys"]}


def interpreter_provenance(python):
    code = ("import importlib.metadata as m,importlib.util as u,json,sys;"
            "s=u.find_spec('agenticcre');"
            "print(json.dumps({'executable':sys.executable,'version':m.version('agenticcre'),"
            "'package_origin':s.origin if s else None}))")
    completed = subprocess.run([str(python), "-I", "-c", code], capture_output=True, text=True, timeout=15)
    require(completed.returncode == 0, f"selected interpreter has no installed agenticcre: {completed.stderr.strip()}")
    info = json.loads(completed.stdout)
    require(info.get("package_origin"), "selected interpreter cannot locate agenticcre")
    help_result = subprocess.run([str(python), "-I", "-m", "agenticcre.cli", "design", "--help"],
                                 capture_output=True, text=True, timeout=15)
    require(help_result.returncode == 0, "installed agenticcre design CLI is unavailable")
    for flag in ("--optimizer", "--execution-profile", "--no-ui", "--max-turns"):
        require(flag in help_result.stdout, f"installed design CLI lacks required {flag} flag")
    return info


def terminate_process_group(process):
    """Stop the leader and any children still in its Linux process group."""
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
    # The leader can exit while a child ignores SIGTERM. Kill the group even
    # after the leader was reaped; an adopted child may still hold the PGID.
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    if process.poll() is None:
        process.wait(timeout=5)


def run(case_path, output, python):
    case_path = Path(case_path).resolve()
    case = load_case(case_path)
    case_hash = sha256(case_path)
    assets = verify_assets(case, case_path)
    # Preserve a venv bin/python symlink: resolving it would switch to the
    # base executable and lose the selected environment's site-packages.
    python = Path(python).expanduser().absolute()
    output = Path(output).absolute()
    require(not output.exists() and not output.is_symlink(), "output already exists; choose a new directory")
    provenance = interpreter_provenance(python)
    output.mkdir(parents=True, exist_ok=False)
    command = [str(python), "-I", "-m", "agenticcre.cli", "design", case["goal"],
               "--organism", case["organism"], "--model", case["llm_model"],
               "--max-turns", str(case["max_turns"]), "--output", str(output),
               "--no-ui", "--execution", "direct", "--execution-profile", "tool-only",
               "--optimizer", case["optimizer"]]
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    started = datetime.now(timezone.utc).isoformat()
    start = time.monotonic()
    returncode = None
    timed_out = False
    interrupted = None
    launch_error = None
    with tempfile.TemporaryDirectory(prefix="agenticcre-design-acceptance-") as cwd:
        with (output / "stdout.log").open("w") as stdout, (output / "stderr.log").open("w") as stderr:
            try:
                process = subprocess.Popen(command, cwd=cwd, env=env, stdout=stdout, stderr=stderr,
                                           start_new_session=True)
            except OSError as exc:
                launch_error = str(exc)
            else:
                try:
                    returncode = process.wait(timeout=case["timeout_seconds"])
                except subprocess.TimeoutExpired:
                    timed_out = True
                    terminate_process_group(process)
                    returncode = process.returncode
                except BaseException as exc:
                    interrupted = f"{type(exc).__name__}: {exc}"
                    terminate_process_group(process)
                    returncode = process.returncode
    record = {"command": command, "started_at_utc": started,
              "finished_at_utc": datetime.now(timezone.utc).isoformat(),
              "elapsed_seconds": time.monotonic() - start, "returncode": returncode,
              "timed_out": timed_out, "interrupted": interrupted,
              "launch_error": launch_error, "case_sha256": case_hash,
              "interpreter": provenance, "declared_assets_verified": assets,
              "working_directory": "temporary directory outside checkout"}
    (output / "run_metadata.json").write_text(json.dumps(record, indent=2) + "\n")
    if interrupted:
        raise ContractError(f"design process interrupted: {interrupted}")
    if launch_error:
        raise ContractError(f"design process could not launch: {launch_error}")
    return check(case_path, output)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    for mode in ("run", "check"):
        command = sub.add_parser(mode)
        command.add_argument("--case", required=True, type=Path)
        command.add_argument("--output", required=True, type=Path)
        if mode == "run":
            command.add_argument("--python", required=True, type=Path,
                                 help="Python interpreter with agenticcre installed")
    args = parser.parse_args(argv)
    summary = {"artifact_contract_passed": False, "scientific_validation": "not_assessed"}
    try:
        outcome = run(args.case, args.output, args.python) if args.mode == "run" else check(args.case, args.output)
        summary.update(outcome)
    except (ContractError, OSError, subprocess.SubprocessError, ValueError) as exc:
        summary["error"] = str(exc)
    print(json.dumps(summary, indent=2))
    return 0 if summary["artifact_contract_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
