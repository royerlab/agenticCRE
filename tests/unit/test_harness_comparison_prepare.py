"""Offline checks for immutable harness study preparation."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile

import pytest


REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts/harness-comparison/prepare_study.py"
spec = importlib.util.spec_from_file_location("prepare_study", SCRIPT)
prepare_study = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(prepare_study)

# ``prepare`` copies the shared scientific runtime assets listed in
# ``EXTRA_RUNTIME_ASSETS`` out of the real repository checkout, not out of a
# temporary fixture. ``data/similarities/`` is gitignored, so those files are
# absent from a fresh clone and from CI, and the cases below then fail for a
# reason that has nothing to do with the code under test. Skip them instead,
# and name the missing file in the reason so the skip is not mistaken for
# coverage. Mirror the worktree resolution ``prepare`` itself performs.
_ORIGINAL_REPO = REPO.parents[1] if REPO.parent.name == ".worktrees" else REPO
_MISSING_SHARED_ASSETS = sorted(
    str(_ORIGINAL_REPO / relative)
    for relative in getattr(prepare_study, "EXTRA_RUNTIME_ASSETS", {})
    if not (_ORIGINAL_REPO / relative).is_file()
)

requires_shared_runtime_assets = pytest.mark.skipif(
    bool(_MISSING_SHARED_ASSETS),
    reason=(
        "gitignored shared runtime asset absent from this checkout: "
        + ", ".join(_MISSING_SHARED_ASSETS)
    ),
)


def fake_cli(tmp_path):
    path = tmp_path / "claude"
    path.write_text("#!/bin/sh\necho 'test-cli 1.0'\n")
    path.chmod(0o755)
    return path


def test_missing_configured_runtime_asset_fails_fast(tmp_path):
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs/constructs.yaml").write_text(
        "minimal_promoters:\n  fasta_file: data/minimal_promoters.fa\n"
    )
    with pytest.raises(ValueError, match="Required runtime FASTA missing"):
        prepare_study.validate_runtime_assets(tmp_path)


@requires_shared_runtime_assets
def test_both_arm_study_snapshots_assets_and_verifies(tmp_path):
    paths = tmp_path / "paths.yaml"
    paths.write_text("{}\n")
    args = type("Args", (), {
        "repo_root": REPO,
        "local_paths": paths,
        "cli_path": fake_cli(tmp_path),
        "output_root": tmp_path / "studies",
        "study_name": "matched",
        "tasks": ["P1", "L3", "Z3"],
        "arms": ["on", "off"],
        "replicates": [0, 1],
    })()
    study_root = prepare_study.prepare(args)
    study = json.loads((study_root / "study.json").read_text())
    assert study["arms"] == ["on", "off"]
    assert study["replicates"] == [0, 1]
    assert study["execution"]["CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"] == 14400000
    assert study["execution"]["mcp_timeout_ms"] == 14400000
    assert study["execution"]["MAX_MCP_OUTPUT_TOKENS"] == 100000
    assert study["execution"]["max_mcp_output_tokens"] == 100000
    assert study["execution"]["mcp_max_result_size_chars"] == 200000
    assert study["cli_executable"]["version"] == "test-cli 1.0"
    for name in ("fluorescent_proteins.fa", "minimal_promoters.fa", "utr_sequences.fa"):
        assert (study_root / "snapshot/data" / name).is_file()
    prepare_study.verify(study_root)


@requires_shared_runtime_assets
def test_manifest_mutation_is_detected(tmp_path):
    paths = tmp_path / "paths.yaml"
    paths.write_text("{}\n")
    args = type("Args", (), {
        "repo_root": REPO,
        "local_paths": paths,
        "cli_path": fake_cli(tmp_path),
        "output_root": tmp_path / "studies",
        "study_name": "mutation",
        "tasks": ["P1"],
        "arms": ["on", "off"],
        "replicates": [0],
    })()
    study_root = prepare_study.prepare(args)
    manifest_path = study_root / "snapshot_manifest.json"
    manifest_path.chmod(0o644)
    manifest_path.write_bytes(manifest_path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="Snapshot manifest checksum changed"):
        prepare_study.verify(study_root)


@requires_shared_runtime_assets
def test_copied_fasta_mutation_is_detected(tmp_path):
    paths = tmp_path / "paths.yaml"
    paths.write_text("{}\n")
    args = type("Args", (), {
        "repo_root": REPO,
        "local_paths": paths,
        "cli_path": fake_cli(tmp_path),
        "output_root": tmp_path / "studies",
        "study_name": "fasta-mutation",
        "tasks": ["P1"],
        "arms": ["on", "off"],
        "replicates": [0],
    })()
    study_root = prepare_study.prepare(args)
    fasta = study_root / "snapshot/data/minimal_promoters.fa"
    fasta.chmod(0o644)
    fasta.write_bytes(fasta.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="Snapshot checksum changed: data/minimal_promoters.fa"):
        prepare_study.verify(study_root)


@requires_shared_runtime_assets
def test_pinned_cli_content_change_is_detected(tmp_path):
    paths = tmp_path / "paths.yaml"
    paths.write_text("{}\n")
    cli = fake_cli(tmp_path)
    args = type("Args", (), {
        "repo_root": REPO,
        "local_paths": paths,
        "cli_path": cli,
        "output_root": tmp_path / "studies",
        "study_name": "cli-mutation",
        "tasks": ["P1"],
        "arms": ["on", "off"],
        "replicates": [0],
    })()
    study_root = prepare_study.prepare(args)
    cli.write_text("#!/bin/sh\necho 'changed-cli 1.0'\n")
    with pytest.raises(ValueError, match="Pinned Claude CLI executable is missing or changed"):
        prepare_study.verify(study_root)
