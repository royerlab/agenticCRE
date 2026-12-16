"""Tests for agenticcre.data.paths shared-config fallback + require() clear error.

This is the KEYS-based resolver used by the Decima tools (get_tools_instance),
distinct from the manifest resolver in test_paths.py. The shared user-level
config lets ONE config serve every git worktree (the per-worktree
configs/paths.yaml is git-ignored and does not propagate).
"""
import pytest

from agenticcre.data import paths as dpaths


@pytest.fixture(autouse=True)
def _isolate(monkeypatch, tmp_path):
    # Point repo_root at an empty dir so no real per-worktree configs/paths.yaml
    # leaks in; clear env overrides + the config caches before and after.
    (tmp_path / "repo" / "configs").mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AGENTICCRE_REPO_ROOT", str(tmp_path / "repo"))
    monkeypatch.delenv("DECIMA_CHECKPOINT_DIR", raising=False)
    # `resolve` also reads the `agenticcre fetch-data` cache. A user who staged
    # the checkpoint there, as the README tells them to, would otherwise make
    # the "unconfigured" tests resolve a real path. Point the cache at an empty
    # directory so these tests exercise the code, not the machine.
    monkeypatch.setenv("AGENTICCRE_DATA_DIR", str(tmp_path / "empty_data_cache"))
    # Isolate from the real user-level ~/.config/agenticcre/paths.yaml by pointing
    # the shared config at a guaranteed-absent file (tests that need a shared config
    # override AGENTICCRE_PATHS_FILE with their own temp file).
    monkeypatch.setenv("AGENTICCRE_PATHS_FILE", str(tmp_path / "no_shared_config.yaml"))
    dpaths.reset_cache()
    yield
    dpaths.reset_cache()


def test_shared_config_fallback_resolves(monkeypatch, tmp_path):
    shared = tmp_path / "shared.yaml"
    shared.write_text('decima_checkpoint: "/data/ckpt/version_0"\n')
    monkeypatch.setenv("AGENTICCRE_PATHS_FILE", str(shared))
    dpaths.reset_cache()
    assert dpaths.resolve("decima_checkpoint") == "/data/ckpt/version_0"


def test_env_var_wins_over_shared(monkeypatch, tmp_path):
    shared = tmp_path / "shared.yaml"
    shared.write_text('decima_checkpoint: "/shared/ck"\n')
    monkeypatch.setenv("AGENTICCRE_PATHS_FILE", str(shared))
    monkeypatch.setenv("DECIMA_CHECKPOINT_DIR", "/env/ck")
    dpaths.reset_cache()
    assert dpaths.resolve("decima_checkpoint") == "/env/ck"


def test_local_worktree_config_wins_over_shared(monkeypatch, tmp_path):
    (tmp_path / "repo" / "configs" / "paths.yaml").write_text('decima_checkpoint: "/local/ck"\n')
    shared = tmp_path / "shared.yaml"
    shared.write_text('decima_checkpoint: "/shared/ck"\n')
    monkeypatch.setenv("AGENTICCRE_PATHS_FILE", str(shared))
    dpaths.reset_cache()
    assert dpaths.resolve("decima_checkpoint") == "/local/ck"


def test_require_raises_clear_error_when_unconfigured():
    dpaths.reset_cache()
    with pytest.raises(RuntimeError) as ei:
        dpaths.require("decima_checkpoint")
    msg = str(ei.value)
    assert "decima_checkpoint" in msg
    assert "DECIMA_CHECKPOINT_DIR" in msg
    assert "configs/paths.yaml" in msg
    # must NOT be the cryptic NoneType error the guard replaces
    assert "NoneType" not in msg


def test_missing_checkpoint_exposes_fetch_command(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENTICCRE_DATA_DIR", str(tmp_path / "empty_cache"))
    with pytest.raises(dpaths.MissingExternalDataError) as exc:
        dpaths.require("decima_checkpoint")

    error = exc.value
    assert isinstance(error, RuntimeError)
    assert error.key == "decima_checkpoint"
    assert error.artifact == "daniodecima_checkpoint"
    assert error.fetch_command == "agenticcre fetch-data --artifact daniodecima_checkpoint"


def test_missing_data_error_survives_a_process_boundary():
    # ProcessPoolExecutor pickles a worker's exception back to the parent. An
    # exception that cannot be rebuilt kills the worker instead, and the parent
    # sees BrokenProcessPool with none of the staging instructions.
    import copy
    import pickle

    error = dpaths.MissingExternalDataError(
        "boom", "decima_checkpoint", "daniodecima_checkpoint"
    )
    for rebuilt in (pickle.loads(pickle.dumps(error)), copy.deepcopy(error)):
        assert isinstance(rebuilt, dpaths.MissingExternalDataError)
        assert str(rebuilt) == "boom"
        assert rebuilt.key == "decima_checkpoint"
        assert rebuilt.artifact == "daniodecima_checkpoint"
        assert rebuilt.fetch_command == error.fetch_command

    bare = dpaths.MissingExternalDataError("boom", "ledidi_repo")
    assert pickle.loads(pickle.dumps(bare)).artifact is None


def test_require_returns_value_when_set(monkeypatch):
    monkeypatch.setenv("DECIMA_CHECKPOINT_DIR", "/env/ck")
    dpaths.reset_cache()
    assert dpaths.require("decima_checkpoint") == "/env/ck"
