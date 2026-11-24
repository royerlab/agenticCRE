"""Zebrahub atlas resolution for the DE discovery tools (defect D09).

Three Run3 zebrafish runs (armA_C2_rep00, armA_L1_rep00, armA_L2_rep00) lost
``de_analysis`` and ``list_available_celltypes`` because the atlas lookup had one
reachable path and four names for it:

* ``de_tools.DEFAULT_ATLAS_PATHS`` gave both of its entries the SAME
  ``agenticcre.data.paths`` key, so the documented "try alternative path"
  fallback re-stat-ed the path that had just failed.
* ``agenticcre.data.paths.resolve`` never reads ``data_manifest.yaml``, and the
  manifest declares this file under a different artifact name
  (``zebrahub_rna_master``), so the one copy that exists was unreachable.
* With nothing configured the lookup returns ``None`` and ``Path(None)`` raises a
  bare ``TypeError`` before the actionable message can be built. That is the
  state of a worktree with no ``configs/paths.yaml``; Run3 itself failed with
  ``FileNotFoundError`` on a stale ``configs/paths.yaml`` string.
* ``data/paths.py`` accepted only ``$AGENTICCRE_ZEBRAHUB_MASTER`` while the
  manifest and the tool's own error message name ``$ZEBRAHUB_ATLAS_PATH``.

Tests 1-5 are the regression floor. Tests 6-8 pin the three properties the first
revision of the fix broke: config precedence, one env name per key, and no silent
substitution of a different atlas for a missing explicit override.
"""

import importlib

import pytest

_ATLAS_ENV_VARS = (
    "ZEBRAHUB_ATLAS_PATH",
    "ZEBRAHUB_RNA_ATLAS_PATH",
    "AGENTICCRE_ZEBRAHUB_MASTER",
    "AGENTICCRE_ZEBRAHUB_RNA",
)


def _reload_de_tools(monkeypatch, data_paths_resolve):
    """Reload de_tools with a stubbed path layer and no atlas env overrides."""
    from agenticcre import paths as artifact_paths
    from agenticcre.data import paths as data_paths

    for var in _ATLAS_ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(data_paths, "resolve", data_paths_resolve)
    monkeypatch.setattr(artifact_paths, "resolve", lambda *a, **k: None)

    from agenticcre.sdk.tools import de_tools

    return importlib.reload(de_tools)


@pytest.fixture
def real_configs(tmp_path, monkeypatch):
    """Isolate both config readers WITHOUT stubbing them.

    ``AGENTICCRE_REPO_ROOT`` points at an empty tmp repo root, so
    ``_local_config()`` really reads ``<tmp>/configs/paths.yaml`` (a test may
    write one), and ``AGENTICCRE_PATHS_FILE`` names a file that does not exist,
    so ``_shared_config()`` really reads an absent shared config. Stubbing
    ``_local_config`` / ``_shared_config`` to ``{}`` would delete the only
    condition under which env-vs-config precedence is observable.
    """
    from agenticcre.data import paths as data_paths

    for var in _ATLAS_ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("AGENTICCRE_REPO_ROOT", str(tmp_path))
    monkeypatch.setenv("AGENTICCRE_PATHS_FILE", str(tmp_path / "absent-shared-paths.yaml"))
    data_paths.reset_cache()
    yield data_paths
    data_paths.reset_cache()


def _tiny_atlas(tmp_path):
    """A 60-cell, 8-gene h5ad that de_analysis can actually run on."""
    ad = pytest.importorskip("anndata")
    import numpy as np
    import pandas as pd

    n = 60
    rng = np.random.default_rng(0)
    X = rng.poisson(2.0, size=(n, 8)).astype("float32")
    X[:30, :4] += 20.0  # give myotome a real signal
    obs = pd.DataFrame(
        {
            "celltype": ["myotome"] * 30 + ["notochord"] * 30,
            "timepoint": ["16hpf"] * n,
        },
        index=[f"c{i}" for i in range(n)],
    )
    var = pd.DataFrame(index=[f"g{i}" for i in range(8)])
    path = tmp_path / "tiny_atlas.h5ad"
    ad.AnnData(X=X, obs=obs, var=var).write_h5ad(path)
    return path


# ---------------------------------------------------------------------------
# Regression floor (tests 1-5)
# ---------------------------------------------------------------------------


def test_unconfigured_atlas_lookup_returns_a_string_not_none(monkeypatch):
    """With nothing configured the lookup must stay a str, or Path() raises TypeError."""
    de_tools = _reload_de_tools(monkeypatch, lambda key, default=None: None)
    try:
        for name in ("zebrahub", "zebrahub_rna"):
            got = de_tools._get_atlas_path(name)
            assert isinstance(got, str), (
                f"_get_atlas_path({name!r}) returned {got!r}; Path(None) raises a bare "
                "TypeError and hides the actionable 'set $AGENTICCRE_ZEBRAHUB_MASTER' message"
            )
    finally:
        monkeypatch.undo()
        importlib.reload(de_tools)


def test_unconfigured_atlas_raises_actionable_filenotfound(monkeypatch):
    """The failure must be FileNotFoundError naming the keys, env vars and the escape hatch."""
    pytest.importorskip("anndata")
    de_tools = _reload_de_tools(monkeypatch, lambda key, default=None: None)
    try:
        with pytest.raises(FileNotFoundError) as exc:
            de_tools._load_atlas()
        msg = str(exc.value)
        assert "zebrahub_master" in msg, msg
        assert "zebrahub_rna_master" in msg, msg
        assert "AGENTICCRE_ZEBRAHUB_MASTER" in msg, msg
        assert "atlas_path=" in msg, msg
    finally:
        monkeypatch.undo()
        importlib.reload(de_tools)


def test_atlas_fallback_resolves_a_different_file(monkeypatch):
    """The "try alternative path" fallback must not re-stat the path that just failed."""
    de_tools = _reload_de_tools(
        monkeypatch, lambda key, default=None: f"/nonexistent/{key}.h5ad"
    )
    try:
        primary = de_tools._get_atlas_path("zebrahub")
        fallback = de_tools._get_atlas_path("zebrahub_rna")
        assert primary != fallback, (
            f"both atlas entries resolved to {primary!r}; the documented fallback in "
            "_load_atlas() re-stats the path that has already failed"
        )
        # A different data/paths key string is not enough: the fallback has to name
        # a different data_manifest.yaml ARTIFACT, otherwise it can only ever reach
        # the same file under a second name.
        sources = de_tools._ATLAS_SOURCES
        primary_artifact = sources["zebrahub"][0]
        fallback_artifact = sources["zebrahub_rna"][0]
        assert primary_artifact and fallback_artifact, sources
        assert primary_artifact != fallback_artifact, (
            f"both atlas entries name manifest artifact {primary_artifact!r}; the "
            "fallback must reach a different artifact, not the same file twice"
        )
    finally:
        monkeypatch.undo()
        importlib.reload(de_tools)


def test_data_paths_accepts_the_documented_atlas_env_var(real_configs, monkeypatch):
    """$ZEBRAHUB_ATLAS_PATH is what the manifest and the tool error name; honour it."""
    monkeypatch.setenv("ZEBRAHUB_ATLAS_PATH", "/tmp/d09-atlas.h5ad")

    assert real_configs.resolve("zebrahub_master") == "/tmp/d09-atlas.h5ad"


def test_manifest_declares_the_data_paths_env_var_for_the_same_file():
    """One file, one set of names: the manifest must list the data/paths.py env var."""
    from agenticcre import paths as artifact_paths

    rec = artifact_paths.artifact("zebrahub_rna_master") or {}
    names = [rec.get("env_var")] + list(rec.get("env_aliases") or [])
    assert "AGENTICCRE_ZEBRAHUB_MASTER" in names, (
        f"manifest names {names} for zebrahub_rna_master but data/paths.py maps the same "
        "file to $AGENTICCRE_ZEBRAHUB_MASTER"
    )


# ---------------------------------------------------------------------------
# Precedence, collision and provenance (tests 6-8)
# ---------------------------------------------------------------------------


def test_worktree_config_outranks_an_env_alias(real_configs, tmp_path, monkeypatch):
    """An alias must not jump ahead of configs/paths.yaml.

    resolve()'s docstring declares env var -> per-worktree configs/paths.yaml ->
    shared config. An alias table consulted before the config files inverts that:
    a stale $ZEBRAHUB_ATLAS_PATH exported by the host would beat a correct
    worktree config and re-arm the Run3 failure shape.
    """
    cfg_dir = tmp_path / "configs"
    cfg_dir.mkdir()
    (cfg_dir / "paths.yaml").write_text("zebrahub_master: /config/master.h5ad\n")
    monkeypatch.setenv("ZEBRAHUB_ATLAS_PATH", "/env/master.h5ad")
    real_configs.reset_cache()

    got = real_configs.resolve("zebrahub_master")
    assert got == "/config/master.h5ad", (
        f"resolve('zebrahub_master') returned {got!r}; the alias $ZEBRAHUB_ATLAS_PATH "
        "outranked this worktree's configs/paths.yaml, inverting the order resolve() "
        "documents"
    )


def test_one_env_name_does_not_collapse_both_atlas_keys(real_configs, monkeypatch):
    """One env name must not serve two keys that name two different artifacts."""
    monkeypatch.setenv("ZEBRAHUB_RNA_ATLAS_PATH", "/env/rna.h5ad")

    master = real_configs.resolve("zebrahub_master")
    rna = real_configs.resolve("zebrahub_rna")
    assert master != rna, (
        f"both keys resolved to {master!r} from one env name; zebrahub_master is "
        "manifest artifact zebrahub_rna_master and zebrahub_rna is "
        "zebrahub_rna_for_decima - two different files"
    )


def test_missing_explicit_override_is_not_silently_substituted(
    real_configs, tmp_path, monkeypatch
):
    """A set-but-missing override must fail loud, not load a different atlas.

    "First existing path wins" skips an operator's typo'd $ZEBRAHUB_ATLAS_PATH and
    loads the manifest legacy_default instead, and neither tool return dict named
    the file it read - so the caller gets DE genes from another atlas with no
    signal. Both halves are pinned here: the refusal, and the provenance field.
    """
    anndata = pytest.importorskip("anndata")
    pytest.importorskip("scanpy")
    from agenticcre.sdk.tools import de_tools

    atlas = _tiny_atlas(tmp_path)
    read_paths = []
    real_read = anndata.read_h5ad

    def _recording_read(path, *args, **kwargs):
        read_paths.append(str(path))
        if str(path) == str(atlas):
            return real_read(path, *args, **kwargs)
        # Never pull a multi-GB lab atlas into a unit test: record the attempt and
        # hand back an empty object. The assertion below is that nothing outside
        # the tiny fixture is read at all.
        return anndata.AnnData()

    monkeypatch.setattr(anndata, "read_h5ad", _recording_read)

    missing = tmp_path / "typo-master.h5ad"
    monkeypatch.setenv("ZEBRAHUB_ATLAS_PATH", str(missing))
    real_configs.reset_cache()

    with pytest.raises(FileNotFoundError) as exc:
        de_tools._load_atlas()
    msg = str(exc.value)
    assert "ZEBRAHUB_ATLAS_PATH" in msg, msg
    assert str(missing) in msg, msg
    assert read_paths == [], (
        f"an atlas was read anyway: {read_paths}; a missing explicit override must not "
        "be substituted by the manifest legacy_default"
    )

    # Provenance: both tools must name the atlas they actually read.
    de_result = de_tools.de_analysis("myotome", timepoint="16hpf", atlas_path=str(atlas), top_n=3)
    assert de_result.get("atlas_path") == str(atlas), (
        f"de_analysis returned {sorted(de_result)}; without atlas_path an operator "
        "cannot tell which atlas produced these genes"
    )
    ct_result = de_tools.list_available_celltypes(timepoint="16hpf", atlas_path=str(atlas))
    assert ct_result.get("atlas_path") == str(atlas), (
        f"list_available_celltypes returned {sorted(ct_result)}; without atlas_path an "
        "operator cannot tell which atlas produced this vocabulary"
    )


def test_missing_fallback_override_does_not_block_a_resolvable_primary(
    real_configs, tmp_path, monkeypatch
):
    """A bad override for the FALLBACK atlas must not veto a working primary.

    ``_missing_override()`` scanned every environment name in ``_ATLAS_SOURCES``
    before the resolution walk started, so a stale ``$AGENTICCRE_ZEBRAHUB_RNA``
    -- which can only ever serve the ``zebrahub_rna`` fallback -- refused a
    ``zebrahub`` path that existed and was correct. Measured on this host:
    ``zebrahub`` resolved to the manifest legacy_default and the call raised
    anyway. That turns a working configuration into a hard failure for a
    variable the successful path never consults.

    The refusal itself is right and stays: it is scoped to the entry whose turn
    it is, so an entry explicitly pointed at a missing file still fails loud
    (``test_missing_explicit_override_is_not_silently_substituted``) and no
    other atlas is ever substituted for it.
    """
    from agenticcre.sdk.tools import de_tools

    primary = tmp_path / "primary-master.h5ad"
    primary.write_bytes(b"not really h5ad, only its existence is read here")
    monkeypatch.setenv("ZEBRAHUB_ATLAS_PATH", str(primary))
    monkeypatch.setenv("AGENTICCRE_ZEBRAHUB_RNA", str(tmp_path / "absent-rna.h5ad"))
    real_configs.reset_cache()

    got = de_tools._resolve_atlas_path()
    assert got == str(primary), (
        f"_resolve_atlas_path() returned {got!r}; a stale $AGENTICCRE_ZEBRAHUB_RNA "
        "vetoed a zebrahub path that exists, and that variable cannot serve zebrahub"
    )


def test_missing_fallback_override_still_fails_loud_once_it_is_reached(
    real_configs, tmp_path, monkeypatch
):
    """Scoping the check must not silence it: reach the fallback, get the refusal."""
    from agenticcre import paths as artifact_paths
    from agenticcre.sdk.tools import de_tools

    # Nothing resolves for 'zebrahub', so the walk advances to 'zebrahub_rna'.
    monkeypatch.setattr(artifact_paths, "resolve", lambda *a, **k: None)
    monkeypatch.setenv("AGENTICCRE_ZEBRAHUB_RNA", str(tmp_path / "absent-rna.h5ad"))
    real_configs.reset_cache()

    with pytest.raises(FileNotFoundError) as exc:
        de_tools._resolve_atlas_path()
    msg = str(exc.value)
    assert "AGENTICCRE_ZEBRAHUB_RNA" in msg, msg
    assert str(tmp_path / "absent-rna.h5ad") in msg, msg


def test_missing_secondary_override_does_not_block_the_entry_s_own_primary(
    real_configs, tmp_path, monkeypatch
):
    """Within one entry, a broken lower-ranked variable must not veto a working one.

    The 'zebrahub' entry ranks $ZEBRAHUB_ATLAS_PATH above
    $AGENTICCRE_ZEBRAHUB_MASTER, and ``_atlas_candidates`` takes the first that
    is a file. The scoped-per-entry check still scanned every key in the entry
    and refused on the first one that was set and missing, so a stale
    $AGENTICCRE_ZEBRAHUB_MASTER refused a $ZEBRAHUB_ATLAS_PATH that existed --
    the same shape as the cross-entry over-refusal, one level down.

    The refusal is kept where it is right: it fires only when NO set variable
    in the entry names a file
    (``test_missing_explicit_override_is_not_silently_substituted``).
    """
    from agenticcre.sdk.tools import de_tools

    primary = tmp_path / "ranked-first.h5ad"
    primary.write_bytes(b"only its existence is read here")
    monkeypatch.setenv("ZEBRAHUB_ATLAS_PATH", str(primary))
    monkeypatch.setenv("AGENTICCRE_ZEBRAHUB_MASTER", str(tmp_path / "stale.h5ad"))
    real_configs.reset_cache()

    got = de_tools._resolve_atlas_path()
    assert got == str(primary), (
        f"_resolve_atlas_path() returned {got!r}; a stale "
        "$AGENTICCRE_ZEBRAHUB_MASTER vetoed a higher-ranked $ZEBRAHUB_ATLAS_PATH "
        "that exists"
    )


def test_a_directory_is_not_an_atlas(real_configs, tmp_path, monkeypatch):
    """``Path.exists()`` accepts a directory; ``read_h5ad`` does not.

    An override pointed at a directory must fail with the actionable message,
    not reach anndata.
    """
    from agenticcre.sdk.tools import de_tools

    a_dir = tmp_path / "atlas-dir.h5ad"
    a_dir.mkdir()
    monkeypatch.setenv("ZEBRAHUB_ATLAS_PATH", str(a_dir))
    real_configs.reset_cache()

    with pytest.raises(FileNotFoundError) as exc:
        de_tools._resolve_atlas_path()
    assert "ZEBRAHUB_ATLAS_PATH" in str(exc.value)


def test_the_alias_table_resolves_something_and_not_everything(real_configs, monkeypatch):
    """A table that matches nothing, or everything, is not a guard.

    ``ALIASES`` must turn its own key into the aliased value and must leave
    every other key alone, or a stale export reaches a file it was never meant
    to name.
    """
    from agenticcre.data import paths as data_paths

    assert data_paths.ALIASES, "the alias table is empty, so it can never fire"
    for key in data_paths.ALIASES:
        assert key in data_paths.KEYS, f"ALIASES names unknown key {key!r}"

    # Fires for its own key.
    monkeypatch.setenv("ZEBRAHUB_ATLAS_PATH", "/alias/master.h5ad")
    real_configs.reset_cache()
    assert data_paths.resolve("zebrahub_master") == "/alias/master.h5ad"

    # Does not fire for any key it does not name.
    for key in data_paths.KEYS:
        if key == "zebrahub_master":
            continue
        got = data_paths.resolve(key)
        assert got != "/alias/master.h5ad", (
            f"$ZEBRAHUB_ATLAS_PATH leaked into key {key!r}; one env name must "
            "serve exactly one key"
        )
