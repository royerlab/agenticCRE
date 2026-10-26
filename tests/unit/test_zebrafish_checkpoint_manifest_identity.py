"""A fetch-data cache must still name its zebrafish checkpoint (issue #451).

THE DEFECT THIS FILE IS THE MISSING FAILURE FOR
-----------------------------------------------
`agenticcre fetch-data --artifact daniodecima_checkpoint` downloads one file and
renames it to the manifest `dest`. It stages no hparams.yaml.
`detect_zebrafish_checkpoint` read `n_tasks` out of hparams.yaml and nothing
else, so on a fetch-data cache it returned UNDETERMINED,
`checkpoint_stage_vocabulary()` returned an empty vocabulary with a null
default, and `resolve_stage(STAGE_UNSET)` raised
`StageCheckpointUndeterminedError` for every call that omitted a stage. The
agent prompt then published the undetermined-checkpoint block, so the agent had
no stage list to recover with either.

Measured on this tree before the fix, with only the manifest `dest` file staged:
detection returned
``{'checkpoint': 'undetermined', 'n_tasks': None, 'reason': 'no hparams.yaml
under <cache>/models/daniodecima/version_0 or its version_* dirs'}``.

Failing closed on an unknown checkpoint is correct. The downloader is what made
the checkpoint unknowable, while the manifest already recorded which one it
fetches.

WHAT WOULD THIS LOOK LIKE IF EVERYTHING WERE FINE
-------------------------------------------------
A cache staged by fetch-data, with no hparams.yaml anywhere, would resolve a
stage default and name the checkpoint the manifest says it downloaded. That is
what the first test asserts, and it is false against the pre-fix code.

WHY THE MANIFEST IS NOT ALLOWED TO WIN
--------------------------------------
The manifest is a claim about a file; the file is the ground truth. So the
second test stages the same cache WITH an hparams.yaml that disagrees, and
asserts the probe wins and the reason reports the disagreement. The third test
asserts the claim does not leak onto a directory that is not the staged
artifact.

No GPU and no weights: detection reads a text file, so the 2 GB payload is
stood in for by a 1-byte file at the manifest's own destination.
"""
import pytest

from agenticcre import paths as manifest_paths
from agenticcre.data import paths as data_paths
from agenticcre.sdk import prompts
from agenticcre.sdk.prompts import (
    ZF_CKPT_BY_N_TASKS,
    ZF_CKPT_DANIOCELL,
    ZF_CKPT_UNDETERMINED,
    ZF_CKPT_ZEBRAHUB,
)
from agenticcre.sdk.tools import decima_tools

ARTIFACT = "daniodecima_checkpoint"

# The same two-line shape the other checkpoint tests use. `n_tasks` is what
# separates the two head spaces.
_HPARAMS = "data_params: {{}}\nmodel_params:\n  init_mode: pretrained\n  n_tasks: {n}\n"


@pytest.fixture
def fetch_data_cache(monkeypatch, tmp_path):
    """A cache holding exactly what fetch-data writes, and nothing else.

    Every other source of a `decima_checkpoint` path is taken out of the way:
    the env override, this worktree's `configs/paths.yaml` (via a repo root with
    no configs dir) and the user-level shared config. Otherwise this host's own
    configuration decides the test.
    """
    monkeypatch.delenv("AGENTICCRE_ZEBRAFISH_CHECKPOINT", raising=False)
    monkeypatch.delenv("DECIMA_CHECKPOINT_DIR", raising=False)
    monkeypatch.setenv(manifest_paths.ENV_DATA_DIR, str(tmp_path / "cache"))
    monkeypatch.setenv("AGENTICCRE_REPO_ROOT", str(tmp_path / "repo"))
    monkeypatch.setenv("AGENTICCRE_PATHS_FILE", str(tmp_path / "no-shared-config.yaml"))
    data_paths.reset_cache()
    dest = manifest_paths.cache_path(ARTIFACT)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(b"\0")  # stand-in for the 2 GB checkpoint
    yield dest
    data_paths.reset_cache()


# --------------------------------------------------------------------------- #
# The manifest record carries the identity
# --------------------------------------------------------------------------- #
def test_manifest_record_declares_a_known_head_count():
    """Without this key the detector has nothing to fall back on."""
    rec = manifest_paths.artifact(ARTIFACT)
    assert rec is not None, f"manifest has no {ARTIFACT} record"
    assert rec.get("n_tasks") in ZF_CKPT_BY_N_TASKS, (
        f"{ARTIFACT}.n_tasks={rec.get('n_tasks')!r} names neither checkpoint; "
        f"known head counts are {sorted(ZF_CKPT_BY_N_TASKS)}"
    )
    assert ZF_CKPT_BY_N_TASKS[rec["n_tasks"]] == ZF_CKPT_ZEBRAHUB, (
        "the record fetches the Zebrahub-trained checkpoint; its legacy_default "
        "is the zebrahub-decima run directory"
    )


# --------------------------------------------------------------------------- #
# The defect: a staged cache with no hparams.yaml
# --------------------------------------------------------------------------- #
def test_staged_cache_without_hparams_names_the_checkpoint(fetch_data_cache):
    """Detection falls back to the manifest and says that is what it used."""
    ckpt_dir = manifest_paths.cache_dir_path(ARTIFACT)
    assert not list(ckpt_dir.glob("**/hparams.yaml")), "fixture staged an hparams.yaml"

    det = prompts.detect_zebrafish_checkpoint()
    assert det["checkpoint"] == ZF_CKPT_ZEBRAHUB, det
    assert det["n_tasks"] == 304, det
    assert "manifest" in det["reason"].lower(), det["reason"]


def test_staged_cache_without_hparams_resolves_a_stage_default(fetch_data_cache):
    """The behaviour the agent sees: a stage default instead of a refusal."""
    info = decima_tools.checkpoint_stage_vocabulary()
    assert info["checkpoint"] == ZF_CKPT_ZEBRAHUB, info
    assert info["vocabulary"], info
    assert decima_tools.resolve_stage(decima_tools.STAGE_UNSET) == info["default"]
    assert info["default"] == "16hpf", info["default"]


# --------------------------------------------------------------------------- #
# The file on disk outranks the claim about it
# --------------------------------------------------------------------------- #
def test_hparams_on_disk_beats_the_manifest_and_reports_the_disagreement(
    fetch_data_cache,
):
    """A manifest that has gone stale must not override what was downloaded."""
    ckpt_dir = manifest_paths.cache_dir_path(ARTIFACT)
    (ckpt_dir / "hparams.yaml").write_text(_HPARAMS.format(n=1047))

    det = prompts.detect_zebrafish_checkpoint()
    assert det["checkpoint"] == ZF_CKPT_DANIOCELL, det
    assert det["n_tasks"] == 1047, det
    reason = det["reason"]
    assert "1047" in reason and "304" in reason, reason
    assert "manifest" in reason.lower(), reason


def test_an_agreeing_hparams_is_not_reported_as_a_disagreement(fetch_data_cache):
    """The common case must stay quiet, or the message stops meaning anything."""
    ckpt_dir = manifest_paths.cache_dir_path(ARTIFACT)
    (ckpt_dir / "hparams.yaml").write_text(_HPARAMS.format(n=304))

    det = prompts.detect_zebrafish_checkpoint()
    assert det["checkpoint"] == ZF_CKPT_ZEBRAHUB, det
    assert "disagree" not in det["reason"].lower(), det["reason"]


# --------------------------------------------------------------------------- #
# The claim applies to the staged artifact, not to any directory
# --------------------------------------------------------------------------- #
def test_the_claim_does_not_leak_onto_an_unrelated_checkpoint_dir(
    fetch_data_cache, monkeypatch, tmp_path
):
    """A hand-configured directory with no hparams.yaml still fails closed.

    The manifest describes one downloaded file. Letting its claim stand in for
    any configured path would hand the Zebrahub vocabulary to a DanioCell tree.
    """
    other = tmp_path / "some_other_checkpoint"
    other.mkdir()
    monkeypatch.setenv("DECIMA_CHECKPOINT_DIR", str(other))

    det = prompts.detect_zebrafish_checkpoint()
    assert det["checkpoint"] == ZF_CKPT_UNDETERMINED, det
    assert det["n_tasks"] is None, det
