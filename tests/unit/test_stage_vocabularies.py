"""Guard the zebrafish stage vocabularies against silent drift.

Two zebrafish Decima checkpoints, two stage vocabularies, NO shared strings:

  * Zebrahub  (RNA, V2 schema, `timepoint`)    -> "10hpf" ... "10dpf"
  * DanioCell (RNA, V3 schema, `stage.group`)  -> "  3-4" ... "120"

Both were hardcoded from guesswork, both were wrong, and both carried the same
phantom `18hpf`.

The Zebrahub literal in `sdk/prompts.py` was wrong in both directions for
months: a phantom `18hpf`, and six real timepoints (`12hpf`, `19hpf`, `2dpf`,
`3dpf`, `5dpf`, `10dpf`) missing. Because `decima_filter_tasks` matches
timepoints by **exact string equality**, an agent asking for `"48hpf"` got zero
heads where `"2dpf"` would have matched, so ~10 of 36 CRE-DesignBench items
refused against a nonexistent "oracle stops at 24hpf" ceiling.

Nothing failed when that literal drifted, which is why it survived. These tests
are the missing failure. The consistency checks run everywhere; the checkpoint
comparison skips when the checkpoint is unreachable (CI, laptops) rather than
being silently dropped — a skip is visible in pytest output, a missing
assertion is not.
"""
from pathlib import Path

import pytest

from agenticcre.sdk.prompts import (
    ORGANISM_CONTEXT,
    ZEBRAHUB_DECIMA_HEADS_PER_TIMEPOINT,
    ZEBRAHUB_DECIMA_N_LABELS,
    ZEBRAHUB_DECIMA_TIMEPOINTS,
    ZEBRAHUB_DECIMA_TOTAL_HEADS,
)


# --- internal consistency: runs anywhere, no checkpoint needed --------------

def test_organism_context_uses_the_single_source_of_truth():
    assert ORGANISM_CONTEXT["zebrafish"]["timepoints"] == ZEBRAHUB_DECIMA_TIMEPOINTS


def test_no_phantom_18hpf_anywhere_in_the_zebrafish_context():
    """18hpf has no head. It appeared in the literal AND in the prose."""
    zf = ORGANISM_CONTEXT["zebrafish"]
    assert "18hpf" not in zf["timepoints"]
    assert "18hpf" not in zf["context"], "phantom 18hpf still advertised in prose"


def test_the_six_previously_invisible_timepoints_are_present():
    for tp in ("12hpf", "19hpf", "2dpf", "3dpf", "5dpf", "10dpf"):
        assert tp in ZEBRAHUB_DECIMA_TIMEPOINTS, f"{tp} missing again"
        assert tp in ORGANISM_CONTEXT["zebrafish"]["context"], (
            f"{tp} exists but is not advertised to the agent"
        )


def test_default_timepoint_is_a_real_timepoint():
    assert ORGANISM_CONTEXT["zebrafish"]["default_timepoint"] in ZEBRAHUB_DECIMA_TIMEPOINTS


def test_per_timepoint_counts_cover_the_vocabulary_and_sum_to_total():
    assert set(ZEBRAHUB_DECIMA_HEADS_PER_TIMEPOINT) == set(ZEBRAHUB_DECIMA_TIMEPOINTS)
    assert sum(ZEBRAHUB_DECIMA_HEADS_PER_TIMEPOINT.values()) == ZEBRAHUB_DECIMA_TOTAL_HEADS


def test_panel_is_documented_as_sparse_not_a_cross_product():
    """154 x 10 = 1540 != 304. Anything that treats it as a product is wrong."""
    product = ZEBRAHUB_DECIMA_N_LABELS * len(ZEBRAHUB_DECIMA_TIMEPOINTS)
    assert ZEBRAHUB_DECIMA_TOTAL_HEADS < product
    assert "sparse" in ORGANISM_CONTEXT["zebrafish"]["context"].lower(), (
        "the prose must warn that the panel is sparse, or the agent will "
        "assume a label exists at every timepoint"
    )


def test_atlas_tools_vocabulary_matches():
    """A second stale copy lived here and could contradict the prompt.

    Asserts the PARSED registry value, not the source text — a grep also
    matches explanatory comments that legitimately name the wrong strings,
    which made the first version of this test fail on its own documentation.
    """
    from agenticcre.sdk.tools.atlas_tools import _get_builtin_registry

    tps = _get_builtin_registry()["zebrafish"]["zebrahub"]["timepoints"]
    assert tps == ZEBRAHUB_DECIMA_TIMEPOINTS, (
        f"atlas_tools zebrahub timepoints {tps} diverge from the single source "
        f"of truth {ZEBRAHUB_DECIMA_TIMEPOINTS}"
    )


def test_daniocell_stage_groups_are_not_the_zebrahub_vocabulary():
    """The two checkpoints share NO stage strings. Conflating them is the bug.

    DanioCell (V3, `stage.group`) uses padded hpf RANGES; Zebrahub (V2,
    `timepoint`) uses `<N>hpf` / `<N>dpf`. The registry previously claimed
    DanioCell used ["10hpf", "14hpf", "18hpf", "24hpf"] — wrong format, wrong
    count, and the same phantom 18hpf.
    """
    from agenticcre.sdk.tools.atlas_tools import (
        DANIOCELL_N_LABELS,
        DANIOCELL_STAGE_GROUPS,
        DANIOCELL_TOTAL_HEADS,
        _get_builtin_registry,
    )

    assert not set(DANIOCELL_STAGE_GROUPS) & set(ZEBRAHUB_DECIMA_TIMEPOINTS)
    assert not any("hpf" in s or "dpf" in s for s in DANIOCELL_STAGE_GROUPS)
    assert "18hpf" not in DANIOCELL_STAGE_GROUPS
    assert DANIOCELL_TOTAL_HEADS != ZEBRAHUB_DECIMA_TOTAL_HEADS
    assert DANIOCELL_TOTAL_HEADS < DANIOCELL_N_LABELS * len(DANIOCELL_STAGE_GROUPS)

    registry = _get_builtin_registry()["zebrafish"]["daniocell"]["timepoints"]
    assert registry == DANIOCELL_STAGE_GROUPS


def test_daniocell_leading_whitespace_is_preserved():
    """The padding is part of the value; stripping it matches zero heads."""
    from agenticcre.sdk.tools.atlas_tools import DANIOCELL_STAGE_GROUPS

    padded = [s for s in DANIOCELL_STAGE_GROUPS if s != s.strip()]
    assert padded, (
        "every stage.group lost its leading whitespace — these are verbatim "
        "checkpoint keys matched by exact string equality, not display labels"
    )
    assert " 24-34" in DANIOCELL_STAGE_GROUPS
    assert "24-34" not in DANIOCELL_STAGE_GROUPS


# --- ground truth: skips (visibly) when the checkpoint is unreachable -------

def _load_checkpoint_obs():
    """Return the sibling data_out_*.h5ad obs, or None if unreachable.

    The h5ad is a valid proxy for the checkpoint's task_df: verified
    row-for-row identical (304/304 on a (label, timepoint) key), and reading it
    backed avoids loading model weights.
    """
    try:
        import anndata as ad
        from agenticcre.data import paths
    except ImportError:
        return None
    ckpt = paths.resolve("decima_checkpoint")
    if not ckpt:
        return None
    matches = sorted(Path(ckpt).glob("data_out_*.h5ad"))
    if not matches:
        return None
    return ad.read_h5ad(matches[0], backed="r").obs


@pytest.mark.slow
def test_literal_matches_the_live_checkpoint():
    obs = _load_checkpoint_obs()
    if obs is None:
        pytest.skip("Zebrahub checkpoint / anndata unavailable — cannot verify "
                    "the literal against ground truth in this environment")
    assert "timepoint" in obs.columns, (
        "expected the Zebrahub (V2) schema; DanioCell (V3) uses stage.group and "
        "is a DIFFERENT checkpoint whose counts must not be attached to this one"
    )
    counts = obs["timepoint"].value_counts().to_dict()
    assert set(counts) == set(ZEBRAHUB_DECIMA_TIMEPOINTS), (
        f"checkpoint timepoints {sorted(counts)} != literal "
        f"{sorted(ZEBRAHUB_DECIMA_TIMEPOINTS)} — the hardcoded vocabulary has drifted"
    )
    assert {k: int(v) for k, v in counts.items()} == ZEBRAHUB_DECIMA_HEADS_PER_TIMEPOINT
    assert len(obs) == ZEBRAHUB_DECIMA_TOTAL_HEADS


@pytest.mark.slow
def test_daniocell_literal_matches_the_live_checkpoint():
    """Verify DANIOCELL_STAGE_GROUPS against a real prediction h5ad.

    Path comes from AGENTICCRE_DANIOCELL_H5AD rather than a hardcoded /hpc
    path (repo convention), and is not a registered `paths` key. Skips visibly
    when unset.
    """
    import os

    from agenticcre.sdk.tools.atlas_tools import (
        DANIOCELL_N_LABELS,
        DANIOCELL_STAGE_GROUPS,
        DANIOCELL_TOTAL_HEADS,
    )

    h5ad = os.environ.get("AGENTICCRE_DANIOCELL_H5AD")
    if not h5ad or not Path(h5ad).exists():
        pytest.skip("set AGENTICCRE_DANIOCELL_H5AD to a DanioCell prediction "
                    "h5ad to verify the stage vocabulary against ground truth")
    try:
        import anndata as ad
    except ImportError:
        pytest.skip("anndata unavailable")

    obs = ad.read_h5ad(h5ad, backed="r").obs
    assert "stage.group" in obs.columns, (
        "expected the DanioCell (V3) schema; Zebrahub (V2) uses `timepoint` "
        "and is a DIFFERENT checkpoint"
    )
    assert sorted(obs["stage.group"].unique()) == sorted(DANIOCELL_STAGE_GROUPS)
    assert len(obs) == DANIOCELL_TOTAL_HEADS
    assert obs["identity.super"].nunique() == DANIOCELL_N_LABELS
