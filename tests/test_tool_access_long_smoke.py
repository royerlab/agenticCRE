"""Offline checks for bounded long-lived SDK transport smoke control."""
from __future__ import annotations

import asyncio
import importlib.util
import json
from pathlib import Path
import sys


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/tool-access-evaluation/long_api_smoke.py"
sys.path.insert(0, str(SCRIPT.parent))
SPEC = importlib.util.spec_from_file_location("tool_access_long_smoke", SCRIPT)
long_smoke = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(long_smoke)


def source_manifest(tmp_path):
    cli = tmp_path / "fake-cli"
    cli.write_text("fake")
    manifest = {"model": {"id": "fake", "effort": "high", "thinking": {"type": "adaptive"},
                          "cli_path": str(cli)},
                "runtime": {"cli_sha256": long_smoke.runner._hash(cli)}}
    path = tmp_path / "source.json"
    path.write_text(json.dumps(manifest))
    return path


def test_fake_science_has_no_oracle_forward_and_parity_methods():
    backend = long_smoke.FakeScience()
    backend.begin_attempt({"context_id": "fake-context"}, Path("/tmp"))
    assert backend.call("filter_celltypes", {"target_celltype": "smoke", "timepoint": "24hpf"})["targets"][0]["index"] == 0
    assert backend.call("decima_filter_tasks", {}, access="curated")["target_indices"] == [0]
    assert backend.call("predict", {"sequence": "A" * 200})["predictions"] == [0.75, 0.25]
    assert backend.call("decima_predict", {}, access="curated")["predictions"] == [0.75, 0.25]
    assert backend.oracle_evaluations == 0 and backend.events == []


def test_long_smoke_requires_second_code_call_after_65_seconds_and_mixed_c_tools(tmp_path, monkeypatch):
    source = source_manifest(tmp_path)
    calls = []
    async def fake_attempt(manifest, cell, backend, run_dir):
        calls.append(cell["arm"])
        run_dir.mkdir()
        workspace = run_dir / "workspace"
        workspace.mkdir()
        (workspace / "long_smoke.json").write_text(json.dumps(
            {"answer": 56, "stage": "ready", "native_prediction": [0.75, 0.25]}))
        backend.begin_attempt({"context_id": "long-infrastructure-only"}, run_dir)
        backend.call("filter_celltypes", {})
        backend.call("predict", {})
        if cell["arm"] == "C":
            backend.call("decima_filter_tasks", {}, access="curated")
            backend.call("decima_predict", {}, access="curated")
        (run_dir / "tool_calls.jsonl").write_text(
            json.dumps({"timestamp": "2026-11-09T20:00:00+00:00", "tool": "run_python"}) + "\n" +
            json.dumps({"timestamp": "2026-11-09T20:01:10+00:00", "tool": "run_python"}) + "\n")
        return {"status": "completed", "cost_status": "known", "total_cost_usd": 0.1,
                "oracle_evaluations": 0}
    monkeypatch.setattr(long_smoke.runner, "run_attempt", fake_attempt)
    output = tmp_path / "output"
    assert asyncio.run(long_smoke.smoke(source, output)) == 0
    report = json.loads((output / "long_api_smoke_report.json").read_text())
    assert report["status"] == "pass" and report["known_api_cost_usd"] == 0.2
    assert calls == ["B", "C"]
    b_prompt = json.loads((output / "smoke_manifest_B.json").read_text())["tasks"][0]["prompt"]
    c_prompt = json.loads((output / "smoke_manifest_C.json").read_text())["tasks"][0]["prompt"]
    assert "decima_filter_tasks" not in b_prompt and "decima_filter_tasks" in c_prompt
    assert all(row["first_to_second_code_call_seconds"] == 70 for row in report["runs"])
    assert "decima_predict" in report["runs"][1]["curated_methods"]


def test_long_smoke_rejects_short_session(tmp_path, monkeypatch):
    source = source_manifest(tmp_path)
    async def short_attempt(manifest, cell, backend, run_dir):
        run_dir.mkdir()
        workspace = run_dir / "workspace"
        workspace.mkdir()
        (workspace / "long_smoke.json").write_text(json.dumps(
            {"answer": 56, "stage": "ready", "native_prediction": [0.75, 0.25]}))
        backend.begin_attempt({"context_id": "long-infrastructure-only"}, run_dir)
        backend.call("filter_celltypes", {})
        backend.call("predict", {})
        (run_dir / "tool_calls.jsonl").write_text(
            json.dumps({"timestamp": "2026-11-09T20:00:00+00:00", "tool": "run_python"}) + "\n" +
            json.dumps({"timestamp": "2026-11-09T20:00:30+00:00", "tool": "run_python"}) + "\n")
        return {"status": "completed", "cost_status": "known", "total_cost_usd": 0.1,
                "oracle_evaluations": 0}
    monkeypatch.setattr(long_smoke.runner, "run_attempt", short_attempt)
    output = tmp_path / "output"
    assert asyncio.run(long_smoke.smoke(source, output)) == 1
    report = json.loads((output / "long_api_smoke_report.json").read_text())
    assert report["status"] == "fail" and len(report["runs"]) == 1
    assert report["runs"][0]["first_to_second_code_call_seconds"] == 30
