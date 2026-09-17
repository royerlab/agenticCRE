"""``agenticcre.data.paths`` must see what ``agenticcre fetch-data`` staged.

Two resolvers exist. ``agenticcre.paths`` is manifest-driven and knows the
download cache; ``agenticcre.data.paths`` is what the Decima tools actually call
through ``require("decima_checkpoint")``. Before the bridge, a laptop user could
run ``fetch-data`` to completion and still be told the checkpoint was not
configured.

These tests pin both halves: the cache is consulted, and it is consulted LAST so
nothing about an existing HPC checkout changes.
"""
import pytest

from agenticcre import paths as manifest_paths
from agenticcre.data import paths as dpaths


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    """No env override, no config files, cache under tmp_path."""
    monkeypatch.delenv("DECIMA_CHECKPOINT_DIR", raising=False)
    monkeypatch.setenv("AGENTICCRE_REPO_ROOT", str(tmp_path / "repo"))
    monkeypatch.setenv("AGENTICCRE_PATHS_FILE", str(tmp_path / "no-such-config.yaml"))
    monkeypatch.setenv(manifest_paths.ENV_DATA_DIR, str(tmp_path / "cache"))
    dpaths.reset_cache()
    yield
    dpaths.reset_cache()


def _stage_checkpoint():
    """Write the file `fetch-data` would write, at the manifest's destination."""
    dest = manifest_paths.cache_path("daniodecima_checkpoint")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(b"\0")
    return dest


def test_unstaged_cache_does_not_resolve():
    assert dpaths.resolve("decima_checkpoint") is None


def test_staged_cache_resolves_to_the_checkpoint_directory():
    dest = _stage_checkpoint()
    got = dpaths.resolve("decima_checkpoint")
    assert got == str(manifest_paths.cache_dir_path("daniodecima_checkpoint"))
    # and that directory is one the loader can actually use
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    assert ZebrafishDecimaTools(checkpoint_dir=got)._find_checkpoint_file() == str(dest)


def test_require_succeeds_once_the_artifact_is_staged():
    _stage_checkpoint()
    assert dpaths.require("decima_checkpoint")


def test_require_error_names_the_fetch_command():
    with pytest.raises(RuntimeError, match="fetch-data --artifact daniodecima_checkpoint"):
        dpaths.require("decima_checkpoint")


def test_env_var_still_wins_over_the_cache(monkeypatch):
    """HPC behaviour is unchanged: an explicit override outranks the cache."""
    _stage_checkpoint()
    monkeypatch.setenv("DECIMA_CHECKPOINT_DIR", "/hpc/somewhere/version_0")
    assert dpaths.resolve("decima_checkpoint") == "/hpc/somewhere/version_0"


def test_worktree_config_still_wins_over_the_cache(tmp_path):
    _stage_checkpoint()
    cfg = tmp_path / "repo" / "configs"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "paths.yaml").write_text('decima_checkpoint: "/hpc/configured/version_0"\n')
    dpaths.reset_cache()
    assert dpaths.resolve("decima_checkpoint") == "/hpc/configured/version_0"


def test_an_empty_cache_directory_is_not_treated_as_staged():
    """A failed download leaves the directory behind; that must not resolve."""
    manifest_paths.cache_dir_path("daniodecima_checkpoint").mkdir(parents=True, exist_ok=True)
    manifest_paths.cache_path("daniodecima_checkpoint").parent.mkdir(parents=True, exist_ok=True)
    assert dpaths.resolve("decima_checkpoint") is None


def test_keys_without_a_bridge_entry_are_untouched():
    assert "cisbp_pwm_dir" not in dpaths.MANIFEST_BRIDGE
    assert dpaths.resolve("cisbp_pwm_dir") is None


def test_get_tools_instance_resolves_the_staged_checkpoint(monkeypatch):
    """The user-facing claim: after fetch-data, no checkpoint_dir argument.

    Stubs ZebrafishDecimaTools so nothing is loaded — the point is which path
    get_tools_instance hands it, not what the model does with it.
    """
    from agenticcre.sdk.tools import decima_tools

    _stage_checkpoint()
    seen = {}

    class _Stub:
        def __init__(self, checkpoint_dir=None, **kw):
            seen["checkpoint_dir"] = checkpoint_dir
            self.chrom, self.tss_start = "14", 32826253
            self.minimal_promoter_seq = ""

    monkeypatch.setattr(decima_tools, "_tools_instance", None)
    monkeypatch.setattr(
        "agenticcre.tools.zebrafish_decima_tools.ZebrafishDecimaTools", _Stub
    )
    try:
        decima_tools.get_tools_instance(device="cpu")
    finally:
        decima_tools._tools_instance = None

    assert seen["checkpoint_dir"] == str(
        manifest_paths.cache_dir_path("daniodecima_checkpoint")
    )
