"""The manifest destination for the DanioDecima checkpoint must be loadable.

The defect this guards against is silent and expensive: ``fetch-data`` downloads
2 GB successfully, then ``ZebrafishDecimaTools._find_checkpoint_file()`` raises
"No epoch checkpoint files found" because the downloaded basename does not match
its ``**/*epoch*.ckpt`` glob. Nothing earlier in the pipeline notices.

So these tests call the REAL ``_find_checkpoint_file`` against the REAL manifest
``dest`` / ``dest_dir``, rather than re-implementing the glob here — a copy of the
pattern would keep passing after someone changed the original.

Offline: the 2 GB payload is stood in for by a 1-byte file at the same path.
"""
import pytest

from agenticcre import paths

ARTIFACT = "daniodecima_checkpoint"


@pytest.fixture
def cached_checkpoint(monkeypatch, tmp_path):
    """Materialise an empty file at the manifest's declared cache destination."""
    monkeypatch.setenv(paths.ENV_DATA_DIR, str(tmp_path))
    dest = paths.cache_path(ARTIFACT)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(b"\0")  # stand-in for the 2 GB checkpoint
    return dest


def _tools(checkpoint_dir):
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    # Construction is lazy — no torch.load, no GPU, until _load_model() is called.
    return ZebrafishDecimaTools(checkpoint_dir=str(checkpoint_dir))


# --------------------------------------------------------------------------- #
# The invariant: what fetch-data writes is what the loader picks up
# --------------------------------------------------------------------------- #
def test_manifest_dest_is_found_by_the_real_loader(cached_checkpoint, tmp_path):
    """_find_checkpoint_file() selects the file fetch-data actually writes."""
    checkpoint_dir = paths.cache_dir_path(ARTIFACT)
    assert checkpoint_dir is not None, "manifest record must declare dest_dir"
    found = _tools(checkpoint_dir)._find_checkpoint_file()
    assert found == str(cached_checkpoint)


def test_dest_dir_is_a_prefix_of_dest():
    """dest_dir must contain dest, or handing it to a consumer resolves nothing."""
    rec = paths.artifact(ARTIFACT)
    assert rec["dest"].startswith(rec["dest_dir"].rstrip("/") + "/")


def test_loader_also_finds_it_from_the_immediate_parent(cached_checkpoint):
    """The glob is recursive, so the tighter directory works too.

    Guards the case where a user points DECIMA_CHECKPOINT_DIR at the innermost
    directory rather than the version_0 root.
    """
    found = _tools(cached_checkpoint.parent)._find_checkpoint_file()
    assert found == str(cached_checkpoint)


# --------------------------------------------------------------------------- #
# Prove the guard can fail: the pre-fix destination is rejected
# --------------------------------------------------------------------------- #
def test_a_destination_without_epoch_in_the_name_is_not_found(monkeypatch, tmp_path):
    """The Zenodo source filename, used verbatim as dest, fails to load.

    This is the shipped-defect scenario: `DanioDecima-Human_Decima_rep0.ckpt`
    contains no "epoch", so the loader raises after a successful download. If
    this test ever passes silently, the glob was widened and the manifest
    comment about the destination basename is stale.
    """
    bad = tmp_path / "version_0" / "DanioDecima-Human_Decima_rep0.ckpt"
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_bytes(b"\0")
    with pytest.raises(FileNotFoundError, match="No epoch checkpoint files found"):
        _tools(bad.parent)._find_checkpoint_file()


def test_last_ckpt_is_excluded_by_the_glob(tmp_path):
    """`last.ckpt` must never be selected — it is the WRONG checkpoint.

    On the HPC legacy directory `version_0/checkpoints/` holds both
    `epoch=5-step=5514.ckpt` (md5 c15bb5c1…, epoch 5, best validation loss) and
    `last.ckpt` (md5 46b73ffe…). Only the "*epoch*" filter separates them, which
    is why the glob must not be widened to "*.ckpt".
    """
    d = tmp_path / "checkpoints"
    d.mkdir(parents=True)
    (d / "epoch=5-step=5514.ckpt").write_bytes(b"\0")
    (d / "last.ckpt").write_bytes(b"\0")
    found = _tools(tmp_path)._find_checkpoint_file()
    assert found.endswith("epoch=5-step=5514.ckpt")


# --------------------------------------------------------------------------- #
# The HPC path must keep resolving exactly as it does today
# --------------------------------------------------------------------------- #
def test_hpc_legacy_default_still_resolves_to_the_epoch_checkpoint():
    import os

    legacy = paths.artifact(ARTIFACT)["legacy_default"]
    if not os.path.isdir(legacy):
        pytest.skip("HPC legacy checkpoint directory not present on this host")
    found = _tools(legacy)._find_checkpoint_file()
    assert found == os.path.join(legacy, "checkpoints", "epoch=5-step=5514.ckpt")
