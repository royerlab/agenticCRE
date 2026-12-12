"""Offline checks for staging a commit-pinned GitHub source directory."""
import io
import shutil
import tarfile
from pathlib import Path

import pytest

from agenticcre import paths
from agenticcre.cli import fetch_data as fd


ARTIFACT = "daniodecima_source"
COMMIT = "4fdf4eee7a86eab14abe040b6e6263fe906af76e"
SUBDIR = "daniodecima-main/src/decima"
PREFIX = f"DanioDecima-{COMMIT}/{SUBDIR}/"
URL = f"https://codeload.github.com/czbiohub-sf/DanioDecima/tar.gz/{COMMIT}"


def test_daniodecima_source_record():
    rec = paths.artifact(ARTIFACT)
    assert rec["kind"] == "source_tree" and rec["tier"] == 2
    assert rec["env_var"] == "DECIMA_SRC_DIR"
    assert rec["source"] == {
        "type": "github_archive", "repo": "czbiohub-sf/DanioDecima",
        "commit": COMMIT, "subdir": SUBDIR,
    }
    assert Path(rec["dest"]).name == "lightning.py"
    assert Path(rec["dest"]).parent == Path(rec["dest_dir"])
    assert rec["size"] == 18836
    assert fd.expected_checksum(rec) == (
        "sha256", "abb791784fbfa8f4e7e7bab09596f9bc2c1a28a1472dbd4f811eebe6a41d2e98"
    )
    assert fd.source_unavailability(rec) is None
    assert fd.github_archive_url(rec["source"]) == URL


@pytest.mark.parametrize("field,value", [
    ("repo", "TBD"), ("subdir", None), ("commit", ""),
    ("commit", "main"), ("commit", COMMIT[:7]), ("commit", "g" * 40),
])
def test_incomplete_or_mutable_source_is_unavailable(field, value):
    src = paths.artifact(ARTIFACT)["source"].copy()
    if value is None:
        del src[field]
    else:
        src[field] = value
    assert field in fd.source_unavailability({"source": src})


@pytest.fixture
def archive(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.ENV_DATA_DIR, str(tmp_path / "cache"))
    monkeypatch.delenv("DECIMA_SRC_DIR", raising=False)
    fixture = tmp_path / "fixture.tar.gz"

    def copy_archive(url, dest):
        assert url == URL
        shutil.copyfile(fixture, dest)

    monkeypatch.setattr(fd, "_stream_to", copy_archive)
    return fixture


def add_file(tar, name, data=b"fixture"):
    member = tarfile.TarInfo(name)
    member.size = len(data)
    tar.addfile(member, io.BytesIO(data))


def test_stage_only_safe_members_of_the_pinned_subdirectory(archive, tmp_path):
    outside = tmp_path / "absolute.py"
    with tarfile.open(archive, "w:gz") as tar:
        add_file(tar, PREFIX + "lightning.py")
        add_file(tar, PREFIX + "nested/helper.py", b"helper")
        directory = tarfile.TarInfo(PREFIX + "empty")
        directory.type = tarfile.DIRTYPE
        tar.addfile(directory)
        add_file(tar, f"DanioDecima-{COMMIT}/{SUBDIR}_other/other.py")
        add_file(tar, f"DanioDecima-main/{SUBDIR}/wrong.py")
        add_file(tar, PREFIX + "../evil.py")
        add_file(tar, PREFIX + "../../evil.py")
        add_file(tar, str(outside))
        add_file(tar, PREFIX + str(outside))
        for name, kind in [
            ("sym", tarfile.SYMTYPE), ("hard", tarfile.LNKTYPE), ("fifo", tarfile.FIFOTYPE),
        ]:
            member = tarfile.TarInfo(PREFIX + name)
            member.type = kind
            member.linkname = PREFIX + "lightning.py"
            tar.addfile(member)

    dest = paths.cache_path(ARTIFACT)
    target = paths.cache_dir_path(ARTIFACT)
    assert fd.artifact_status(ARTIFACT)["status"] == "needs-download"
    fd._download_github_archive(paths.artifact(ARTIFACT), dest, target)
    assert fd.artifact_status(ARTIFACT)["status"] == "cached"
    assert dest.read_bytes() == b"fixture"
    assert (target / "nested/helper.py").read_bytes() == b"helper"
    assert (target / "empty").is_dir()
    assert {p.name for p in target.iterdir()} == {"lightning.py", "nested", "empty"}
    assert not outside.exists()
    assert not list(tmp_path.rglob("evil.py"))


def test_missing_entry_never_publishes_a_partial_tree(archive):
    with tarfile.open(archive, "w:gz") as tar:
        add_file(tar, PREFIX + "loss.py")
    target = paths.cache_dir_path(ARTIFACT)
    stale = target.with_name(target.name + ".staging")
    stale.mkdir(parents=True)
    (stale / "lightning.py").touch()
    with pytest.raises(RuntimeError, match="lightning.py"):
        fd._download(ARTIFACT)
    assert not target.exists()
    assert not stale.exists()
    assert fd.artifact_status(ARTIFACT)["status"] == "needs-download"


def test_download_checks_the_entry_against_the_manifest(archive):
    with tarfile.open(archive, "w:gz") as tar:
        add_file(tar, PREFIX + "lightning.py", b"wrong bytes")
    with pytest.raises(fd.ChecksumError, match="sha256 mismatch"):
        fd._download(ARTIFACT)
    assert fd.artifact_status(ARTIFACT)["status"] == "needs-download"


@pytest.mark.parametrize("dest_dir", [None, "elsewhere"])
def test_download_requires_a_containing_dest_dir(archive, monkeypatch, dest_dir):
    monkeypatch.setitem(paths.artifact(ARTIFACT), "dest_dir", dest_dir)
    with pytest.raises(RuntimeError, match="dest_dir"):
        fd._download(ARTIFACT)
