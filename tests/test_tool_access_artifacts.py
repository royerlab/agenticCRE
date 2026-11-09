"""Focused regression tests for offline archived-output provenance checks."""
from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "tool-access-evaluation" / "audit_artifacts.py"
SPEC = importlib.util.spec_from_file_location("audit_artifacts", SCRIPT)
assert SPEC and SPEC.loader
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def _run(tmp_path: Path, final: str, best: str | None, *, score: float | None = None):
    run = tmp_path / "run"
    run.mkdir()
    (run / "final_text.txt").write_text(f"DESIGNED SEQUENCE\nSequence (200 bp):\n{final}\n\nPerformance:\n")
    (run / "design_result.json").write_text(json.dumps({"designed_sequence": final}))
    calls = []
    if best is not None:
        payload = {"best_sequence": best, "objective_mode": "log_gap",
                   "objective_formula": "ln(target_mean + eps) - ln(background_mean + eps)",
                   "objective_epsilon": 0.1, "target_mean": 1.0, "background_mean": 0.3,
                   "start_score": 0.2, "best_score": math.log(1.1) - math.log(0.4) if score is None else score}
        payload["improvement"] = payload["best_score"] - payload["start_score"]
        calls.append({"tool_name": "mcp__optimization__decima_optimize", "tool_input": {"start_sequence": final},
                      "tool_output": [{"type": "text", "text": json.dumps(payload)}]})
    (run / "raw_tool_calls.json").write_text(json.dumps(calls))
    (run / "captured_artifacts").mkdir()
    (run / "captured_artifacts" / "manifest.json").write_text("{}")
    return run


def test_exact_optimizer_sequence_and_arithmetic(tmp_path):
    seq = "ACGT" * 50
    result = audit.audit_run(_run(tmp_path, seq, seq))
    assert result["checks"]["final_sequence"]["status"] == "pass"
    assert result["checks"]["optimizer_output_link"]["status"] == "pass"
    assert result["checks"]["optimizer_arithmetic"]["status"] == "pass"
    assert result["checks"]["scored_call_link"]["status"] == "unknown"


def test_wrong_candidate_in_optimizer_return_is_not_linked(tmp_path):
    seq = "ACGT" * 50
    result = audit.audit_run(_run(tmp_path, seq, "TGCA" * 50))
    assert result["checks"]["optimizer_output_link"]["status"] == "unknown"
    assert result["checks"]["optimizer_arithmetic"]["status"] == "unknown"


def test_numeric_mismatch_fails(tmp_path):
    seq = "ACGT" * 50
    result = audit.audit_run(_run(tmp_path, seq, seq, score=99.0))
    assert result["checks"]["optimizer_arithmetic"]["status"] == "fail"


def test_input_echo_and_agent_claim_are_not_tool_output(tmp_path):
    seq = "ACGT" * 50
    run = _run(tmp_path, seq, None)
    (run / "raw_tool_calls.json").write_text(json.dumps([
        {"tool_name": "Agent", "tool_output": [{"type": "text", "text": f"best_sequence: {seq}"}]},
        {"tool_name": "mcp__optimization__decima_optimize", "tool_input": {"best_sequence": seq},
         "tool_output": [{"type": "text", "text": json.dumps({"status": "submitted"})}]},
    ]))
    result = audit.audit_run(run)
    assert result["checks"]["optimizer_output_link"]["status"] == "unknown"


def test_wrapped_primary_and_captured_hash(tmp_path):
    seq = "ACGT" * 50
    run = _run(tmp_path, seq, seq)
    (run / "final_text.txt").write_text("DESIGNED SEQUENCE\nSequence (200 bp):\n" + seq[:80] + "\n" + seq[80:160] + "\n" + seq[160:] + "\nPerformance:\n")
    artifact = run / "captured_artifacts" / "payload.json"
    artifact.write_bytes(b"{}")
    (run / "captured_artifacts" / "manifest.json").write_text(json.dumps({"source": {
        "status": "copied", "path": str(artifact), "sha256": audit._sha(b"{}"), "size_bytes": 2}}))
    result = audit.audit_run(run)
    assert result["checks"]["final_sequence"]["status"] == "pass"
    assert result["checks"]["captured_artifacts"]["status"] == "pass"
    artifact.write_bytes(b"bad")
    assert audit.audit_run(run)["checks"]["captured_artifacts"]["status"] == "fail"


def test_failed_wrapper_and_non_numeric_prediction_do_not_count(tmp_path):
    seq = "ACGT" * 50
    run = _run(tmp_path, seq, None)
    optimizer = {"best_sequence": seq, "best_score": 1.0}
    (run / "raw_tool_calls.json").write_text(json.dumps([
        {"tool_name": "mcp__optimization__decima_optimize", "tool_output": {
            "isError": True, "content": [{"type": "text", "text": json.dumps(optimizer)}]}},
        {"tool_name": "mcp__prediction__decima_predict", "tool_input": {"sequence": seq},
         "tool_output": [{"type": "text", "text": json.dumps({"predictions": [True, 1.0]})}]},
    ]))
    result = audit.audit_run(run)
    assert result["checks"]["optimizer_output_link"]["status"] == "unknown"
    assert result["checks"]["scored_call_link"]["status"] == "unknown"


def test_missing_referenced_optimizer_csv_fails(tmp_path):
    seq = "ACGT" * 50
    run = _run(tmp_path, seq, seq)
    calls = json.loads((run / "raw_tool_calls.json").read_text())
    payload = json.loads(calls[0]["tool_output"][0]["text"])
    payload["output_csv"] = str(run / "lost.csv")
    calls[0]["tool_output"][0]["text"] = json.dumps(payload)
    (run / "raw_tool_calls.json").write_text(json.dumps(calls))
    assert audit.audit_run(run)["checks"]["optimizer_csv_artifacts"]["status"] == "fail"


def test_cli_requires_fixed_matrix_and_keeps_output_outside_archive(tmp_path):
    import subprocess
    import sys

    study = tmp_path / "study"
    study.mkdir()
    command = [sys.executable, "-B", str(SCRIPT), "--study-root", str(study),
               "--output", str(tmp_path / "audit.json")]
    missing = subprocess.run(command, capture_output=True, text=True)
    assert missing.returncode != 0
    assert "fixed 18 pilot runs" in missing.stderr
    for task in ("P1", "L3", "Z3"):
        for condition in ("on", "off"):
            for rep in range(3):
                (study / task / condition / f"rep{rep}" / "attempt0001").mkdir(parents=True)
    inside = subprocess.run(command[:-1] + [str(study / "audit.json")], capture_output=True, text=True)
    assert inside.returncode != 0
    assert "outside the read-only study archive" in inside.stderr
    assert not (study / "audit.json").exists()


def test_multitarget_softmin_without_group_backgrounds_is_scoped():
    gaps = [0.3, 0.5]
    beta = 4.0
    best = min(gaps) - math.log(sum(math.exp(-beta * (gap - min(gaps))) for gap in gaps)) / beta
    row = {"best_score": best, "start_score": 0.0, "improvement": best,
           "objective_formula": "soft_min_over_targets(beta) of per-target (ln(target_mean + eps) - ln(background_mean + eps))",
           "objective_mode": "log_gap", "objective_epsilon": 0.1,
           "target_mean": 1.0, "background_mean": 0.5, "multitarget": True,
           "softmin_beta": beta, "per_target": {"a": {"gap": gaps[0]}, "b": {"gap": gaps[1]}}}
    status, reason = audit._arithmetic(row)
    assert status == "unknown"
    assert "individual gaps lack returned backgrounds" in reason
    row["best_score"] += 0.1
    row["improvement"] += 0.1
    assert audit._arithmetic(row)[0] == "fail"
