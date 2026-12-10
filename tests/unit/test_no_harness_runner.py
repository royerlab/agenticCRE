"""Unit tests for the no-harness matrix runner (pure functions only)."""

import importlib.util
import sys
from pathlib import Path

_SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "scripts" / "no-harness-benchmark" / "run_matrix.py"
)
_spec = importlib.util.spec_from_file_location("run_matrix", _SCRIPT)
run_matrix = importlib.util.module_from_spec(_spec)
# Register BEFORE exec so dataclass / `from __future__ import annotations`
# resolution and any self-reference work reliably.
sys.modules["run_matrix"] = run_matrix
_spec.loader.exec_module(run_matrix)

PROXY = "http://llm-proxy.example:8000"


class TestBuildConditions:
    def test_harness_on_only_for_production_model(self):
        # claude-opus-4-8 is the only harness_on_supported entry; gpt-5 (and any
        # non-Opus model) is skipped for harness-on in v1.
        conditions, skips = run_matrix.build_conditions(
            models=["claude-opus-4-8", "gpt-5"],
            harness_modes=[True, False],
            proxy_url=PROXY, proxy_token="sk-anything",
        )
        labels = {(c.model_name, c.use_harness) for c in conditions}
        assert ("claude-opus-4-8", True) in labels
        assert ("claude-opus-4-8", False) in labels
        assert ("gpt-5", False) in labels
        assert ("gpt-5", True) not in labels       # harness-on forbidden in v1
        assert len(conditions) == 3
        assert any("gpt-5" in s and "harness-on" in s for s in skips)

    def test_non_claude_requires_proxy(self):
        # A non-Claude model without proxy config must be skipped + logged,
        # never run against the native Anthropic endpoint.
        conditions, skips = run_matrix.build_conditions(
            models=["gpt-5"], harness_modes=[False],
            proxy_url=None, proxy_token=None,
        )
        assert conditions == []
        assert any("gpt-5" in s and "proxy" in s.lower() for s in skips)

    def test_non_claude_gets_proxy_routing(self):
        conditions, _ = run_matrix.build_conditions(
            models=["gpt-5"], harness_modes=[False],
            proxy_url=PROXY, proxy_token="sk-anything",
        )
        c = conditions[0]
        assert c.model == "openai/gpt-5"
        assert c.base_url == PROXY
        assert c.auth_token == "sk-anything"
        assert c.small_fast_model is not None  # every non-Claude has one (CLI bg calls)

    def test_claude_has_no_routing(self):
        conditions, _ = run_matrix.build_conditions(
            models=["claude-opus-4-8"], harness_modes=[False],
            proxy_url=None, proxy_token=None,
        )
        assert conditions[0].base_url is None
        assert conditions[0].auth_token is None


class TestScrubProxyEnv:
    def test_scrub_removes_proxy_keys(self):
        env = {
            "ANTHROPIC_BASE_URL": "http://x", "ANTHROPIC_AUTH_TOKEN": "sk-x",
            "ANTHROPIC_SMALL_FAST_MODEL": "m", "ANTHROPIC_MODEL": "m",
            "PATH": "/usr/bin",
        }
        run_matrix.scrub_proxy_env(env)
        assert "ANTHROPIC_BASE_URL" not in env
        assert "ANTHROPIC_AUTH_TOKEN" not in env
        assert "ANTHROPIC_SMALL_FAST_MODEL" not in env
        assert "ANTHROPIC_MODEL" not in env
        assert env["PATH"] == "/usr/bin"  # untouched


class TestRedaction:
    def test_redact_omits_token_value(self):
        conditions, _ = run_matrix.build_conditions(
            models=["gpt-5"], harness_modes=[False],
            proxy_url=PROXY, proxy_token="sk-secret",
        )
        meta = run_matrix.redact_condition(conditions[0])
        assert "auth_token" not in meta
        assert meta["auth_token_present"] is True
        assert "sk-secret" not in str(meta)


import json


class TestManifest:
    def test_write_manifest_creates_json_and_csv(self, tmp_path):
        rows = [
            {"id": "claude-opus-4-8__baseline", "status": "ok",
             "auth_token_present": False, "final_text_path": "x/final_text.txt"},
            {"id": "gpt-5__baseline", "status": "error",
             "auth_token_present": True, "final_text_path": None},
        ]
        run_matrix.write_manifest(tmp_path, rows)
        manifest = json.loads((tmp_path / "manifest.json").read_text())
        assert len(manifest) == 2
        assert (tmp_path / "manifest.csv").exists()
        csv_text = (tmp_path / "manifest.csv").read_text()
        assert "claude-opus-4-8__baseline" in csv_text
        # write_manifest writes rows faithfully (it is NOT the redaction layer);
        # token redaction is exercised end-to-end in TestDryRun + via
        # redact_condition. Here just confirm both rows are written.
        assert "gpt-5__baseline" in csv_text


class TestDryRun:
    def test_dry_run_writes_planned_manifest_and_runs_no_agents(self, tmp_path):
        run_matrix.main([
            "--task", "design something",
            "--models", "claude-opus-4-8,gpt-5",
            "--harness", "on,off",
            "--out", str(tmp_path),
            "--proxy-url", "http://llm-proxy.example:8000",
            "--proxy-token", "sk-secret",
            "--dry-run",
        ])
        manifest = json.loads((tmp_path / "manifest.json").read_text())
        ids = {r["id"] for r in manifest}
        # claude on/off + gpt-5 baseline; gpt-5 harness-on skipped.
        assert ids == {"claude-opus-4-8__harness", "claude-opus-4-8__baseline",
                       "gpt-5__baseline"}
        assert all(r["status"] == "planned" for r in manifest)
        # End-to-end leak check through the real redaction path, for BOTH outputs.
        assert "sk-secret" not in (tmp_path / "manifest.json").read_text()
        assert "sk-secret" not in (tmp_path / "manifest.csv").read_text()
