"""Unit tests for the external-data resolver (agenticcre.paths) + fetch-data helpers.

Offline only — no network, no downloads.
"""
import pytest

from agenticcre import paths


@pytest.fixture
def neutralize_legacy_default(monkeypatch):
    """Strip the manifest ``legacy_default`` so 'absent everywhere' cases are
    machine-independent.

    Some artifacts (e.g. ``peak_metadata_cache_v3``) ship a legacy ``/hpc/...``
    default so existing HPC deployments keep working. On the real HPC filesystem
    that file EXISTS, so ``resolve()`` / ``artifact_status()`` find it and the
    "nothing is present" tests fail — even though they pass in CI (no ``/hpc``).
    Both code paths read the record via ``paths.artifact``; patch it to drop
    ``legacy_default`` (keeping ``dest``/``env_var``/etc.) for the test.
    """
    _real_artifact = paths.artifact

    def _artifact(name):
        rec = _real_artifact(name)
        if not rec:
            return rec
        rec = dict(rec)
        rec.pop("legacy_default", None)
        return rec

    monkeypatch.setattr(paths, "artifact", _artifact)
    return _artifact


# --------------------------------------------------------------------------- #
# data_dir / manifest
# --------------------------------------------------------------------------- #
def test_data_dir_respects_env(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.ENV_DATA_DIR, str(tmp_path))
    assert paths.data_dir() == tmp_path


def test_data_dir_default_is_under_agenticcre(monkeypatch):
    monkeypatch.delenv(paths.ENV_DATA_DIR, raising=False)
    assert "agenticcre" in str(paths.data_dir()).lower()


def test_manifest_loads_and_has_known_artifacts():
    man = paths.load_manifest()
    assert man.get("version") == 1
    arts = man["artifacts"]
    assert "daniodecima_checkpoint" in arts
    assert "zebrafish_grcz11_fasta" in arts


def test_list_artifacts_by_tier():
    assert "daniodecima_checkpoint" in paths.list_artifacts(tier=2)
    assert "zebrafish_grcz11_fasta" in paths.list_artifacts(tier=1)
    # tier filter is exclusive
    assert "daniodecima_checkpoint" not in paths.list_artifacts(tier=1)


def test_cache_path_uses_data_dir_and_dest(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.ENV_DATA_DIR, str(tmp_path))
    cp = paths.cache_path("peak_metadata_cache_v3")
    assert cp == tmp_path / "peaks/peak_metadata_cache_v3.parquet"


# --------------------------------------------------------------------------- #
# resolve() precedence:  env  >  cache  >  legacy
# --------------------------------------------------------------------------- #
def test_resolve_env_override_wins(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.ENV_DATA_DIR, str(tmp_path / "cache"))
    # create a cache file too — env must still win
    cp = paths.cache_path("peak_metadata_cache_v3")
    cp.parent.mkdir(parents=True, exist_ok=True)
    cp.write_text("cache")
    envfile = tmp_path / "override.parquet"
    envfile.write_text("env")
    monkeypatch.setenv("AGENTICCRE_PEAK_CACHE", str(envfile))
    got = paths.resolve("peak_metadata_cache_v3", env_vars=["AGENTICCRE_PEAK_CACHE"])
    assert got == envfile


def test_resolve_cache_when_no_env(monkeypatch, tmp_path):
    monkeypatch.delenv("AGENTICCRE_PEAK_CACHE", raising=False)
    monkeypatch.setenv(paths.ENV_DATA_DIR, str(tmp_path))
    cp = paths.cache_path("peak_metadata_cache_v3")
    cp.parent.mkdir(parents=True, exist_ok=True)
    cp.write_text("cache")
    got = paths.resolve("peak_metadata_cache_v3")
    assert got == cp


def test_resolve_legacy_default_last(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.ENV_DATA_DIR, str(tmp_path / "empty"))
    legacy = tmp_path / "legacy.fa"
    legacy.write_text("legacy")
    got = paths.resolve("zebrafish_grcz11_fasta", legacy_default=str(legacy))
    assert got == legacy


def test_resolve_none_when_absent(monkeypatch, tmp_path, neutralize_legacy_default):
    monkeypatch.delenv("AGENTICCRE_PEAK_CACHE", raising=False)
    monkeypatch.setenv(paths.ENV_DATA_DIR, str(tmp_path / "empty"))
    assert paths.resolve("peak_metadata_cache_v3") is None


def test_resolve_require_raises(monkeypatch, tmp_path, neutralize_legacy_default):
    monkeypatch.setenv(paths.ENV_DATA_DIR, str(tmp_path / "empty"))
    with pytest.raises(FileNotFoundError):
        paths.resolve("peak_metadata_cache_v3", require=True)


def test_intended_path_prefers_env_even_if_absent(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.ENV_DATA_DIR, str(tmp_path))
    monkeypatch.setenv("AGENTICCRE_PEAK_CACHE", "/does/not/exist.parquet")
    p = paths.intended_path("peak_metadata_cache_v3", env_vars=["AGENTICCRE_PEAK_CACHE"])
    assert str(p) == "/does/not/exist.parquet"


# --------------------------------------------------------------------------- #
# fetch-data status helpers
# --------------------------------------------------------------------------- #
def test_fetch_status_managed_and_external_consensus(monkeypatch, tmp_path, neutralize_legacy_default):
    from agenticcre.cli import fetch_data as fd
    assert fd.artifact_status("borzoi_human")["status"] == "managed-grelu"
    monkeypatch.delenv("AGENTICCRE_CISBP_DANIO_CONSENSUS", raising=False)
    monkeypatch.setenv(paths.ENV_DATA_DIR, str(tmp_path))
    assert fd.artifact_status("cisbp_danio_consensus_csv")["status"] == "unavailable-source"


def test_fetch_status_transitions(monkeypatch, tmp_path, neutralize_legacy_default):
    from agenticcre.cli import fetch_data as fd
    monkeypatch.delenv("AGENTICCRE_PEAK_CACHE", raising=False)
    monkeypatch.setenv(paths.ENV_DATA_DIR, str(tmp_path))
    # No local file and publication still pending: downloading is unavailable.
    # Neutralize legacy_default so this also holds on the lab filesystem.
    status = fd.artifact_status("peak_metadata_cache_v3")
    assert status["status"] == "unavailable-source"
    assert "No verified public download" in status["source_error"]
    # populate cache -> cached
    cp = paths.cache_path("peak_metadata_cache_v3")
    cp.parent.mkdir(parents=True, exist_ok=True)
    cp.write_text("x")
    assert fd.artifact_status("peak_metadata_cache_v3")["status"] == "cached"
    # env override -> satisfied-env
    ef = tmp_path / "e.parquet"; ef.write_text("x")
    monkeypatch.setenv("AGENTICCRE_PEAK_CACHE", str(ef))
    assert fd.artifact_status("peak_metadata_cache_v3")["status"] == "satisfied-env"


def test_fetch_select_tier_and_unknown():
    from agenticcre.cli import fetch_data as fd
    import typer
    assert "daniodecima_checkpoint" in fd.select(tier=2, names=None)
    with pytest.raises(typer.BadParameter):
        fd.select(tier=None, names=["does-not-exist"])
