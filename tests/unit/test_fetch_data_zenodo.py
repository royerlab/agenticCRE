"""Zenodo backend + checksum verification for ``agenticcre fetch-data``.

Offline. The 2 GB transfer is replaced by a monkeypatched ``_stream_to`` that
writes a few bytes, and the Zenodo REST response by a fixture built from the
superseded record 20348536 (trimmed to three files). The manifest now points
at record 23699899.

The load-bearing test here is ``test_download_raises_and_deletes_on_corruption``:
a verification step that cannot fail is not verification. It writes bytes whose
digest differs from the declared one and requires the download to be rejected.
"""
import hashlib
import json

import pytest

from agenticcre.cli import fetch_data as fd


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #
PAYLOAD = b"pretend this is a 2 GB checkpoint"
PAYLOAD_MD5 = hashlib.md5(PAYLOAD).hexdigest()
PAYLOAD_SHA256 = hashlib.sha256(PAYLOAD).hexdigest()

# Shape copied from https://zenodo.org/api/records/20348536 (three of 18 files).
ZENODO_RECORD = {
    "id": 20348536,
    "doi": "10.5281/zenodo.20348536",
    "files": [
        {"key": "MANIFEST.md", "size": 2921,
         "checksum": "md5:b1bb03f60d86c7fa90c7d53f42273eae",
         "links": {"self": "https://zenodo.org/api/records/20348536/files/MANIFEST.md/content"}},
        {"key": "DanioDecima-Human_Decima_rep0.ckpt", "size": 2062750524,
         "checksum": "md5:" + PAYLOAD_MD5,
         "links": {"self": "https://zenodo.org/api/records/20348536/files/"
                           "DanioDecima-Human_Decima_rep0.ckpt/content"}},
        {"key": "DanioDecima-Human_Borzoi_rep0.ckpt", "size": 2062750524,
         "checksum": "md5:11ce9c509ae75d1996c083051e28d6af",
         "links": {"self": "https://zenodo.org/api/records/20348536/files/"
                           "DanioDecima-Human_Borzoi_rep0.ckpt/content"}},
    ],
}


@pytest.fixture
def fake_transfer(monkeypatch):
    """Replace the network with a writer whose bytes the test controls."""
    calls = {}

    def _write(content):
        def _stream_to(url, dest, *, gunzip=False):
            calls["url"] = url
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(content)
        monkeypatch.setattr(fd, "_stream_to", _stream_to)
        return calls

    monkeypatch.setattr(fd, "_http_json", lambda url, timeout=30: json.loads(json.dumps(ZENODO_RECORD)))
    return _write


@pytest.fixture
def artifact_record(monkeypatch, tmp_path):
    """Install a synthetic manifest record and point the cache at tmp_path."""
    from agenticcre import paths

    monkeypatch.setenv(paths.ENV_DATA_DIR, str(tmp_path))

    def _install(**overrides):
        rec = {
            "kind": "model_checkpoint",
            "tier": 2,
            "source": {
                "type": "zenodo",
                "record_id": 20348536,
                "filename": "DanioDecima-Human_Decima_rep0.ckpt",
            },
            "dest": "models/x/version_0/checkpoints/epoch-x.ckpt",
        }
        rec.update(overrides)
        monkeypatch.setattr(paths, "artifact", lambda name, _r=rec: _r)
        monkeypatch.setattr(fd.paths, "artifact", lambda name, _r=rec: _r)
        return rec

    return _install


# --------------------------------------------------------------------------- #
# parse_checksum / expected_checksum
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("value,want", [
    ("md5:" + PAYLOAD_MD5, ("md5", PAYLOAD_MD5)),
    ("sha256:" + PAYLOAD_SHA256, ("sha256", PAYLOAD_SHA256)),
    ("MD5:" + PAYLOAD_MD5.upper(), ("md5", PAYLOAD_MD5)),
    (PAYLOAD_MD5, ("md5", PAYLOAD_MD5)),            # bare hex, length-inferred
    (PAYLOAD_SHA256, ("sha256", PAYLOAD_SHA256)),
])
def test_parse_checksum_accepts_zenodo_and_bare_forms(value, want):
    assert fd.parse_checksum(value) == want


@pytest.mark.parametrize("value", [
    None, "", "   ", "TBD", "TBD (after upload)",
    "crc32:deadbeef",          # algorithm we cannot compute
    "md5:nothexadecimal!!",
    "abc123",                  # no prefix and no recognised length
])
def test_parse_checksum_rejects_unusable_values(value):
    assert fd.parse_checksum(value) is None


def test_expected_checksum_prefers_checksum_over_legacy_sha256():
    rec = {"checksum": "md5:" + PAYLOAD_MD5, "sha256": PAYLOAD_SHA256}
    assert fd.expected_checksum(rec) == ("md5", PAYLOAD_MD5)


def test_expected_checksum_still_reads_the_legacy_sha256_key():
    assert fd.expected_checksum({"sha256": PAYLOAD_SHA256}) == ("sha256", PAYLOAD_SHA256)


def test_expected_checksum_none_when_tbd():
    assert fd.expected_checksum({"sha256": "TBD"}) is None


# --------------------------------------------------------------------------- #
# verify_file — must go red on corruption
# --------------------------------------------------------------------------- #
def test_verify_file_accepts_a_matching_file(tmp_path):
    f = tmp_path / "a.bin"
    f.write_bytes(PAYLOAD)
    assert fd.verify_file(f, ("md5", PAYLOAD_MD5)) == PAYLOAD_MD5


def test_verify_file_rejects_a_corrupted_file(tmp_path):
    f = tmp_path / "a.bin"
    f.write_bytes(PAYLOAD + b"!")  # one byte of corruption
    with pytest.raises(fd.ChecksumError, match="md5 mismatch"):
        fd.verify_file(f, ("md5", PAYLOAD_MD5))
    assert f.exists(), "verify_file must not delete unless asked to"


def test_verify_file_deletes_the_bad_file_when_asked(tmp_path):
    f = tmp_path / "a.bin"
    f.write_bytes(b"truncated")
    with pytest.raises(fd.ChecksumError):
        fd.verify_file(f, ("sha256", PAYLOAD_SHA256), delete_on_mismatch=True)
    assert not f.exists()


# --------------------------------------------------------------------------- #
# Zenodo URL / record helpers (pure)
# --------------------------------------------------------------------------- #
def test_record_id_from_explicit_field():
    assert fd.zenodo_record_id({"record_id": 20348536}) == "20348536"


def test_record_id_parsed_from_doi():
    assert fd.zenodo_record_id({"doi": "10.5281/zenodo.20348536"}) == "20348536"


def test_record_id_none_when_both_are_placeholders():
    assert fd.zenodo_record_id({"record_id": "TBD", "doi": "TBD"}) is None


def test_file_url_is_the_documented_download_form():
    url = fd.zenodo_file_url("20348536", "DanioDecima-Human_Decima_rep0.ckpt")
    assert url == ("https://zenodo.org/records/20348536/files/"
                   "DanioDecima-Human_Decima_rep0.ckpt?download=1")


def test_pick_zenodo_file_selects_by_key():
    entry = fd.pick_zenodo_file(ZENODO_RECORD, "DanioDecima-Human_Borzoi_rep0.ckpt")
    assert entry["checksum"] == "md5:11ce9c509ae75d1996c083051e28d6af"


def test_pick_zenodo_file_lists_candidates_on_a_typo():
    with pytest.raises(RuntimeError) as exc:
        fd.pick_zenodo_file(ZENODO_RECORD, "DanioDecima-Human_Decima_rep9.ckpt")
    msg = str(exc.value)
    assert "DanioDecima-Human_Decima_rep0.ckpt" in msg  # the fix is in the message


# --------------------------------------------------------------------------- #
# _download: end to end with the transfer mocked
# --------------------------------------------------------------------------- #
def test_download_uses_the_api_link_and_verifies(fake_transfer, artifact_record):
    from agenticcre import paths

    artifact_record(checksum="md5:" + PAYLOAD_MD5)
    calls = fake_transfer(PAYLOAD)
    fd._download("daniodecima_checkpoint")
    assert calls["url"].endswith("/DanioDecima-Human_Decima_rep0.ckpt/content")
    dest = paths.cache_path("daniodecima_checkpoint")
    assert dest.read_bytes() == PAYLOAD


def test_download_raises_and_deletes_on_corruption(fake_transfer, artifact_record):
    """The defect this whole mechanism exists to catch."""
    from agenticcre import paths

    artifact_record(checksum="md5:" + PAYLOAD_MD5)
    fake_transfer(PAYLOAD + b"corrupted in flight")
    with pytest.raises(fd.ChecksumError, match="md5 mismatch"):
        fd._download("daniodecima_checkpoint")
    assert not paths.cache_path("daniodecima_checkpoint").exists()


def test_download_falls_back_to_the_published_md5_when_manifest_says_tbd(
    fake_transfer, artifact_record
):
    """The interim state — record published, digest not yet pinned — still verifies."""
    artifact_record(checksum="TBD")
    fake_transfer(b"not the published file")
    with pytest.raises(fd.ChecksumError, match="md5 mismatch"):
        fd._download("daniodecima_checkpoint")


def test_download_says_so_when_nothing_can_verify_it(fake_transfer, artifact_record, capsys):
    """No manifest digest and no publisher digest must be loud, not silent."""
    rec = artifact_record(checksum="TBD")
    for f in ZENODO_RECORD["files"]:
        f.pop("checksum", None)
    try:
        fake_transfer(PAYLOAD)
        fd._download("daniodecima_checkpoint")
        assert "UNVERIFIED" in capsys.readouterr().out
    finally:
        ZENODO_RECORD["files"][0]["checksum"] = "md5:b1bb03f60d86c7fa90c7d53f42273eae"
        ZENODO_RECORD["files"][1]["checksum"] = "md5:" + PAYLOAD_MD5
        ZENODO_RECORD["files"][2]["checksum"] = "md5:11ce9c509ae75d1996c083051e28d6af"
    assert rec["source"]["filename"] == "DanioDecima-Human_Decima_rep0.ckpt"


def test_download_rejects_a_zenodo_source_with_no_filename(fake_transfer, artifact_record):
    artifact_record(source={"type": "zenodo", "record_id": 20348536, "filename": "TBD"})
    fake_transfer(PAYLOAD)
    with pytest.raises(RuntimeError, match="set `source.filename`"):
        fd._download("daniodecima_checkpoint")


def test_download_rejects_a_zenodo_source_with_no_record(fake_transfer, artifact_record):
    artifact_record(source={"type": "zenodo", "doi": "TBD", "filename": "x.ckpt"})
    fake_transfer(PAYLOAD)
    with pytest.raises(RuntimeError, match="record_id"):
        fd._download("daniodecima_checkpoint")


# --------------------------------------------------------------------------- #
# The real manifest entry
# --------------------------------------------------------------------------- #
def test_real_manifest_entry_is_a_resolvable_zenodo_source():
    from agenticcre import paths

    src = paths.artifact("daniodecima_checkpoint")["source"]
    assert src["type"] == "zenodo"
    assert fd.zenodo_record_id(src) == "23699899"
    assert src["doi"] == "10.5281/zenodo.23699899"
    assert src["filename"] == "DanioDecima-Human_Decima_rep0.ckpt"
    assert fd.expected_checksum(paths.artifact("daniodecima_checkpoint")) == (
        "md5", "c15bb5c184ac8685253dde9b1fc01388"
    )
