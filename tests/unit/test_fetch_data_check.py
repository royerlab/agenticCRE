"""``agenticcre fetch-data --check`` must fail when it verified nothing (issue #476).

Before the fix, the command skipped every artifact that has no recorded checksum
and then exited 0 because nothing had failed. A run that verified 0 of 28
artifacts gave the same exit code as a run that verified all 28. On 2026-10-22
the packaged manifest recorded no usable checksum for any of its 28 artifacts,
so the check could not fail.

The command exits 1 when a check fails, when it verified nothing, and when an
artifact has no recorded checksum and either the user named it with ``--artifact``
or its file is in the cache. It exits 0 only when every artifact in play verified.
An artifact with no checksum and no file is listed. It does not change the exit code.

The tests run offline. A synthetic manifest replaces the packaged one and the
artifacts are a few bytes in ``tmp_path``. Artifact selection, cache-path
derivation and digest comparison are the real code, reached through the real
``fetch-data`` command.
"""
import hashlib
import io

import pytest
from rich.console import Console
from typer.testing import CliRunner

from agenticcre import paths
from agenticcre.cli import fetch_data as fd
from agenticcre.cli.main import app

GENOME = b"bytes the manifest digest was taken from"
ANNOTATION = b"a second artifact, hashed with sha256"


def md5(payload: bytes) -> str:
    return "md5:" + hashlib.md5(payload).hexdigest()


def sha256(payload: bytes) -> str:
    return "sha256:" + hashlib.sha256(payload).hexdigest()


@pytest.fixture
def records(monkeypatch, tmp_path):
    """The ``artifacts`` table of a synthetic manifest. Each test fills it."""
    monkeypatch.setenv(paths.ENV_DATA_DIR, str(tmp_path))
    table = {}
    monkeypatch.setattr(paths, "load_manifest", lambda: {"version": 1, "artifacts": table})
    return table


@pytest.fixture
def run_check(monkeypatch):
    """Run ``fetch-data --check ...`` and return ``(exit_code, text)``.

    The command writes to a console that neither wraps nor colours, so a test
    can look for a whole phrase.
    """
    buf = io.StringIO()
    monkeypatch.setattr(
        fd, "console", Console(file=buf, width=400, color_system=None, highlight=False)
    )

    def run(*args):
        result = CliRunner().invoke(app, ["fetch-data", "--check", *args])
        # An uncaught exception also gives exit code 1. It must not pass as a
        # deliberate failure of the check.
        assert result.exception is None or isinstance(result.exception, SystemExit), (
            repr(result.exception)
        )
        return result.exit_code, buf.getvalue()

    return run


def stage(records, name, payload, **fields):
    """Add a manifest record, and cache ``payload`` where ``fetch-data`` puts it.

    With ``payload=None`` the record has no file in the cache.
    """
    records[name] = {"kind": "genome_fasta", "tier": 1, "dest": f"data/{name}.bin", **fields}
    if payload is None:
        return
    dest = paths.cache_path(name)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(payload)


# --------------------------------------------------------------------------- #
# The three cases the issue names
# --------------------------------------------------------------------------- #
def test_check_exits_zero_when_every_artifact_verifies(records, run_check):
    stage(records, "genome", GENOME, checksum=md5(GENOME))
    stage(records, "annotation", ANNOTATION, checksum=sha256(ANNOTATION))
    code, text = run_check()
    assert code == 0, text
    assert "ok genome (md5)" in text
    assert "ok annotation (sha256)" in text


def test_check_fails_when_one_artifact_is_corrupt(records, run_check):
    stage(records, "genome", GENOME + b"!", checksum=md5(GENOME))  # one byte too many
    stage(records, "annotation", ANNOTATION, checksum=sha256(ANNOTATION))
    code, text = run_check()
    assert code == 1, text
    assert "MISMATCH genome" in text
    assert "ok annotation (sha256)" in text


def test_check_fails_when_nothing_could_be_verified(records, run_check):
    """Reproduce #476: every checksum is unset and every file is present.

    The old code exited 0 here.
    """
    stage(records, "genome", GENOME, checksum="TBD")
    stage(records, "annotation", ANNOTATION, sha256="TBD")
    stage(records, "atlas", b"a record with no checksum key at all")
    code, text = run_check()
    assert code == 1, text
    for name in ("genome", "annotation", "atlas"):
        assert f"skipped {name}: no checksum recorded" in text
    assert "verified 0 of 3 artifacts" in text
    assert "nothing was verified" in text


# --------------------------------------------------------------------------- #
# The other two rules of the fix
# --------------------------------------------------------------------------- #
def test_check_fails_when_a_requested_artifact_has_no_checksum(records, run_check):
    stage(records, "genome", GENOME, checksum=md5(GENOME))
    stage(records, "annotation", ANNOTATION, checksum="TBD")
    code, text = run_check("-a", "genome", "-a", "annotation")
    assert code == 1, text
    assert "ok genome (md5)" in text  # the verifiable artifact still verifies
    assert "skipped annotation: no checksum recorded" in text
    assert "cannot be verified: annotation" in text


def test_check_exits_zero_when_a_requested_artifact_verifies(records, run_check):
    """``-a`` narrows the selection, so an unrecorded artifact it does not name is not in play."""
    stage(records, "genome", GENOME, checksum=md5(GENOME))
    stage(records, "annotation", ANNOTATION, checksum="TBD")
    code, text = run_check("-a", "genome")
    assert code == 0, text
    assert "verified 1 of 1 artifacts" in text


def test_check_fails_when_a_cached_artifact_has_no_checksum(records, run_check):
    """Without ``-a``, an unrecorded artifact that is in the cache fails the check.

    One artifact verifies, so a rule of "at least one verified" exits 0 here. The
    file that nothing verified is the one the user downloaded.
    """
    stage(records, "genome", GENOME, checksum=md5(GENOME))
    stage(records, "annotation", ANNOTATION, checksum="TBD")  # in the cache, no digest
    code, text = run_check()
    assert code == 1, text
    assert "ok genome (md5)" in text  # the verifiable artifact still verifies
    assert "skipped annotation: no checksum recorded" in text
    assert "cannot be verified: annotation" in text


def test_check_tolerates_an_unrecorded_artifact_with_no_file(records, run_check):
    """An artifact with no checksum and no file in the cache has nothing to verify.

    The check lists it and counts it. It does not change the exit code.
    """
    stage(records, "genome", GENOME, checksum=md5(GENOME))
    stage(records, "annotation", None, checksum="TBD")  # no digest, no file
    code, text = run_check()
    assert code == 0, text
    assert "skipped annotation: no checksum recorded" in text
    assert "verified 1 of 2 artifacts: 0 failed, 1 skipped" in text
    assert "FAIL" not in text


def test_check_fails_when_a_requested_artifact_has_no_checksum_and_no_file(records, run_check):
    """Naming an artifact with ``-a`` fails the check even when its file is not in the cache."""
    stage(records, "genome", GENOME, checksum=md5(GENOME))
    stage(records, "annotation", None, checksum="TBD")
    code, text = run_check("-a", "genome", "-a", "annotation")
    assert code == 1, text
    assert "ok genome (md5)" in text
    assert "cannot be verified: annotation" in text


def test_check_fails_when_the_selection_is_empty(records, run_check):
    stage(records, "genome", GENOME, checksum=md5(GENOME))  # tier 1
    code, text = run_check("--tier", "9")
    assert code == 1, text
    assert "nothing was verified" in text
    assert "No artifact matches the selection" in text


def test_check_counts_a_recorded_but_absent_file_as_a_failure(records, run_check):
    stage(records, "genome", GENOME, checksum=md5(GENOME))
    paths.cache_path("genome").unlink()
    code, text = run_check()
    assert code == 1, text
    assert "missing genome" in text
    assert "verified 0 of 1 artifacts: 1 failed, 0 skipped" in text
