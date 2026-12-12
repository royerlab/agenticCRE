"""A bulk ``agenticcre fetch-data`` must not fail over artifacts nothing can download (issue #678).

Before the fix, every ``unpublished`` and ``external`` record reached ``_download()``,
which raises by design, so ``--tier 1`` and ``--tier 2`` exited 1 even when every
downloadable artifact in the tier arrived intact. Tier 1 holds twelve such records, so
the documented bulk entry point could not succeed for anyone.

A tier fetch now skips them with a line naming how to obtain each one, and keeps the
non-zero exit for an artifact that has a public source and failed to download. Naming an
unavailable artifact with ``-a`` is a request for that artifact, so it still fails loudly.

The tests run offline: a synthetic manifest replaces the packaged one and the download
backend is stubbed. Artifact selection, status resolution and the exit code are the real
code, reached through the real ``fetch-data`` command.
"""
import io

import pytest
from rich.console import Console
from typer.testing import CliRunner

from agenticcre import paths
from agenticcre.cli import fetch_data as fd
from agenticcre.cli.main import app


@pytest.fixture
def records(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.ENV_DATA_DIR, str(tmp_path))
    monkeypatch.delenv("TEST_ATLAS_PATH", raising=False)
    table = {
        "genome": {
            "tier": 1, "dest": "genome.fa",
            "source": {"type": "url", "url": "https://example.org/genome.fa"},
        },
        "atlas": {
            "tier": 1, "dest": "atlas.bin", "env_var": "TEST_ATLAS_PATH",
            "source": {"type": "unpublished"},
        },
    }
    monkeypatch.setattr(paths, "load_manifest", lambda: {"version": 1, "artifacts": table})
    monkeypatch.setattr(fd, "_download_url", lambda rec, dest: dest.write_bytes(b"genome"))
    return table


@pytest.fixture
def run_fetch(monkeypatch, records):
    buf = io.StringIO()
    monkeypatch.setattr(
        fd, "console", Console(file=buf, width=400, color_system=None, highlight=False)
    )

    def run(*args):
        result = CliRunner().invoke(app, ["fetch-data", *args])
        assert result.exception is None or isinstance(result.exception, SystemExit), (
            repr(result.exception)
        )
        return result.exit_code, buf.getvalue()

    return run


@pytest.mark.parametrize("args", [("--tier", "1"), ()])
def test_bulk_fetch_skips_unpublished(run_fetch, args):
    code, text = run_fetch(*args)
    assert code == 0, text
    assert "fetched: ['genome']" in text
    assert "skipped: ['atlas (unavailable-source)']" in text
    assert "skipped atlas: No verified public download for this exact artifact." in text
    assert "TEST_ATLAS_PATH" in text


def test_tier_fetch_skips_external(records, run_fetch):
    records["atlas"]["source"] = {"type": "external", "url": "https://example.org/atlas"}
    code, text = run_fetch("--tier", "1")
    assert code == 0, text
    assert "fetched: ['genome']" in text
    assert "skipped: ['atlas (unavailable-source)']" in text
    assert "skipped atlas: Externally supplied artifact; automatic download is unavailable." in text
    assert "Provider: https://example.org/atlas." in text
    assert "TEST_ATLAS_PATH" in text


def test_explicit_unpublished_artifact_still_fails(run_fetch):
    code, text = run_fetch("-a", "atlas")
    assert code == 1, text
    assert "failed atlas: 'atlas' is unavailable for automatic download" in text
    assert "Supply a compatible local artifact via TEST_ATLAS_PATH." in text
    assert "failed: ['atlas']" in text


def test_tier_fetch_fails_on_download_error(monkeypatch, run_fetch):
    def fail_download(rec, dest):
        raise OSError("connection lost")

    monkeypatch.setattr(fd, "_download_url", fail_download)
    code, text = run_fetch("--tier", "1")
    assert code == 1, text
    assert "failed genome: connection lost" in text
    assert "failed: ['genome']" in text
