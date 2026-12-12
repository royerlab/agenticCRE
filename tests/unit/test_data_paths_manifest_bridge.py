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
    monkeypatch.delenv("DECIMA_SRC_DIR", raising=False)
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


def test_missing_decima_source_names_the_fetch_command():
    assert dpaths.MANIFEST_BRIDGE["decima_src"] == "daniodecima_source"
    assert dpaths.resolve("decima_src") is None
    with pytest.raises(RuntimeError, match="fetch-data --artifact daniodecima_source"):
        dpaths.require("decima_src")


def test_staged_decima_source_resolves_for_loader_unless_overridden(monkeypatch, tmp_path):
    import sys
    from types import SimpleNamespace

    from agenticcre import model_runtime

    dest = manifest_paths.cache_path("daniodecima_source")
    dest.parent.mkdir(parents=True)
    dest.write_text("# fixture")
    source = manifest_paths.cache_dir_path("daniodecima_source")
    assert dpaths.resolve("decima_src") == str(source)
    assert (source / "lightning.py").is_file()

    class LightningModel:
        pass

    module = SimpleNamespace(__file__=str(dest), LightningModel=LightningModel)
    monkeypatch.setattr(sys, "path", sys.path[:])
    monkeypatch.delitem(sys.modules, "lightning", raising=False)
    monkeypatch.setattr(model_runtime.importlib, "import_module", lambda name: module)
    assert model_runtime.require_daniodecima_class(dpaths.resolve("decima_src")) is LightningModel

    monkeypatch.setenv("DECIMA_SRC_DIR", str(tmp_path / "custom"))
    assert dpaths.resolve("decima_src") == str(tmp_path / "custom")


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


def _stage_hg38():
    dest = manifest_paths.cache_path("human_grch38_fasta")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(">chr1\nACGT\n")
    return dest


@pytest.mark.parametrize("key, artifact", [
    ("zebrafish_gtf", "zebrafish_grcz11_gtf"),
    ("zebrafish_fasta", "zebrafish_grcz11_fasta"),
    ("cisbp_danio_consensus", "cisbp_danio_consensus_csv"),
])
def test_zebrafish_discovery_resolves_staged_data(monkeypatch, key, artifact):
    for var in (dpaths.KEYS[key], *dpaths.ALIASES.get(key, ())):
        monkeypatch.delenv(var, raising=False)
    dest = manifest_paths.cache_path(artifact)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("fixture")
    assert dpaths.resolve(key) == str(dest)


def test_hg38_fetch_cache_is_shared_by_both_resolvers_and_loader(monkeypatch):
    from agenticcre.oracles.mammalian_decima import resolve_hg38_fasta
    monkeypatch.delenv("AGENTICCRE_HG38_FASTA", raising=False)
    monkeypatch.delenv("AGENTICCRE_HUMAN_FASTA", raising=False)
    dest = _stage_hg38()
    assert "GRCh38" in manifest_paths.artifact("human_grch38_fasta")["source"]["url"]
    assert str(manifest_paths.resolve("human_grch38_fasta")) == str(dest)
    assert dpaths.resolve("hg38_fasta") == str(dest)
    assert resolve_hg38_fasta() == str(dest)


@pytest.mark.parametrize("override", ["environment", "local", "shared"])
def test_custom_hg38_override_precedes_staged_genome(monkeypatch, tmp_path, override):
    from agenticcre.oracles.mammalian_decima import resolve_hg38_fasta
    monkeypatch.delenv("AGENTICCRE_HG38_FASTA", raising=False)
    _stage_hg38()
    custom = tmp_path / "custom.fa"
    custom.write_text(">chr1\nACGT\n")
    if override == "environment":
        monkeypatch.setenv("AGENTICCRE_HG38_FASTA", str(custom))
    else:
        config = (tmp_path / "repo" / "configs" / "paths.yaml") if override == "local" else (tmp_path / "no-such-config.yaml")
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(f"hg38_fasta: {custom}\n")
        dpaths.reset_cache()
    assert resolve_hg38_fasta() == str(custom)


def test_missing_hg38_override_is_not_silently_replaced(monkeypatch, tmp_path):
    from agenticcre.oracles.mammalian_decima import resolve_hg38_fasta, DecimaEnvUnavailable
    _stage_hg38()
    monkeypatch.setenv("AGENTICCRE_HG38_FASTA", str(tmp_path / "absent.fa"))
    with pytest.raises(DecimaEnvUnavailable, match="does not exist"):
        resolve_hg38_fasta()


@pytest.mark.parametrize("chrom,length,valid", [("chr1", 248956422, True), ("chr1", 249250621, False), ("1", 248956422, False)])
def test_indexed_reference_rejects_wrong_assembly_or_naming(monkeypatch, tmp_path, chrom, length, valid):
    from agenticcre.oracles.mammalian_decima import resolve_hg38_fasta, DecimaEnvUnavailable
    custom = _stage_hg38()
    monkeypatch.setenv("AGENTICCRE_HG38_FASTA", str(custom))
    custom.with_suffix(".fa.fai").write_text(f"{chrom}\t{length}\t6\t4\t5\n")
    if valid:
        assert resolve_hg38_fasta() == str(custom)
    else:
        with pytest.raises(DecimaEnvUnavailable, match="requires hg38/GRCh38"):
            resolve_hg38_fasta()


def test_missing_hg38_cache_retains_genomepy_fallback(monkeypatch, tmp_path):
    from pathlib import Path
    from agenticcre.oracles.mammalian_decima import resolve_hg38_fasta
    monkeypatch.delenv("AGENTICCRE_HG38_FASTA", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert dpaths.resolve("hg38_fasta") is None
    assert resolve_hg38_fasta() == "hg38"
