"""DanioCell `stage.group` strings: padded and unpadded must select the same heads.

THE BUG THIS FILE IS THE MISSING FAILURE FOR
--------------------------------------------
DanioCell (V3) stage values are right-aligned in the source atlas, and the
padding is part of the stored string: "  3-4", " 24-34", "108-118", "120".
`sdk/tools/atlas_tools.DANIOCELL_STAGE_GROUPS` publishes those padded strings to
the agent verbatim. But `ZebrafishDecimaTools._load_model` strips whitespace
from every object column of `task_df`, so by the time anything compares a stage
the table side is UNPADDED.

Before the fix the incoming argument was compared raw. Measured on the real
rep0 head table (1047 heads):

    " 24-34"  ->   0 rows  ->  resolve_targets n_resolved == 0
                            ->  "No tasks found for ... at  24-34"
    "24-34"   ->  91 rows  ->  resolves

So an agent that copied the stage out of `atlas_list` — the only place the
vocabulary is published — got a hard raise on every DanioCell call, and the
comment above the constant said "Do not strip these", which is the opposite of
what the runtime did.

Passing a LIST of stages was worse than a mismatch: pandas compared a
1047-element Series against a 4-element list and raised
`ValueError: Lengths must match to compare`. This batch targets four bins at
once, so the list path is load-bearing.

WHAT WOULD THIS LOOK LIKE IF EVERYTHING WERE FINE
-------------------------------------------------
Every assertion below is written so the pre-fix code FAILS it. A test that only
asked "does the unpadded spelling work" would have passed against the bug,
which is why the padded spelling is asserted against the unpadded one head for
head rather than merely being non-empty.

No GPU and no checkpoint: `task_df` is injected on an uninitialised instance
(the pattern `tests/unit/test_multitarget_objective.py` already uses) and the
stage axis is built from `DANIOCELL_STAGE_GROUPS` so the fixture cannot drift
away from the published vocabulary.
"""

import pandas as pd
import pytest

from agenticcre.sdk.tools.atlas_tools import (
    DANIOCELL_N_LABELS,
    DANIOCELL_N_LABELS_DISTINCT,
    DANIOCELL_STAGE_GROUPS,
    DANIOCELL_STAGES_10_48_HPF,
    _load_registry,
)
from agenticcre.tools.zebrafish_decima_tools import (
    ZebrafishDecimaTools,
    _normalize_stage,
    _stage_mask,
)


# The four bins that lie entirely inside 10-48 hpf. " 48-58" straddles the
# endpoint and is deliberately absent.
FOUR_BINS = [" 10-12", " 14-21", " 24-34", " 36-46"]

# One head per (cell type, stage) pair, mirroring the real V3 axis. `notochord`
# has a head in all four bins; `midbrain-hindbrain boundary` has none at
# " 10-12" (measured: MHB's earliest DanioCell bin is " 14-21"), which is the
# partial-panel case. `periderm` sits outside the four bins entirely.
_ROWS = (
    [("notochord", s) for s in FOUR_BINS]
    + [("midbrain-hindbrain boundary", s) for s in FOUR_BINS[1:]]
    + [("myotome", " 24-34"), ("neural tube", " 24-34")]
    + [("periderm", " 48-58")]
)


def _task_df(stripped: bool = True) -> pd.DataFrame:
    """The task table as the runtime holds it.

    `stripped=True` reproduces `_load_model`'s load-time strip loop, which is
    the state every real call sees. `stripped=False` keeps the padding, which is
    what a directly-injected table looks like; both must behave the same.
    """
    df = pd.DataFrame(_ROWS, columns=["identity.super", "stage.group"])
    if stripped:
        for col in df.select_dtypes(include="object").columns:
            df[col] = df[col].str.strip()
    return df


def _tools(stripped: bool = True) -> ZebrafishDecimaTools:
    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    d.task_df = _task_df(stripped)
    d._load_model = lambda: None
    return d


# ---------------------------------------------------------------------------
# the fixture must not drift from the published vocabulary
# ---------------------------------------------------------------------------

def test_the_fixture_stages_are_the_published_ones():
    """Otherwise this file could pass against stages that do not exist."""
    for stage in FOUR_BINS:
        assert stage in DANIOCELL_STAGE_GROUPS
    assert " 48-58" in DANIOCELL_STAGE_GROUPS
    # The padding is real in at least one fixture stage, or nothing is tested.
    assert any(s != s.strip() for s in FOUR_BINS)


# ---------------------------------------------------------------------------
# single stage: padded and unpadded must be interchangeable
# ---------------------------------------------------------------------------

def test_a_padded_single_stage_resolves():
    """Pre-fix: 0 rows matched, n_resolved == 0, and the caller raised."""
    res = _tools().resolve_targets("notochord", " 24-34")
    assert res["n_resolved"] == 1
    assert res["target_indices"], "a padded stage still matches zero heads"
    assert not res["unresolved"]


def test_an_unpadded_single_stage_still_resolves():
    """The unpadded spelling worked before the fix and must keep working."""
    res = _tools().resolve_targets("notochord", "24-34")
    assert res["n_resolved"] == 1
    assert res["target_indices"]


def test_padded_and_unpadded_select_the_same_heads():
    """The claim under test, stated as an equality rather than a non-emptiness.

    A non-emptiness assertion on the unpadded spelling alone passes against the
    bug; this one cannot.
    """
    padded = _tools().resolve_targets("notochord", " 24-34")
    plain = _tools().resolve_targets("notochord", "24-34")
    assert padded["target_indices"] == plain["target_indices"]
    assert padded["background_indices"] == plain["background_indices"]
    assert padded["target_groups"] == plain["target_groups"]


def test_background_at_a_padded_stage_is_not_empty():
    """Pre-fix the background was empty too, which is the second raise.

    `optimize_sequence` refuses a run with no off-target head, so an empty
    background is its own failure mode and not covered by the target assertion.
    """
    res = _tools().resolve_targets("notochord", " 24-34")
    assert len(res["background_indices"]) == 3  # MHB, myotome, neural tube


def test_the_echoed_stage_is_the_normalised_one():
    """Reporting the raw argument would let a padded string reach a filename."""
    assert _tools().resolve_targets("notochord", " 24-34")["timepoint"] == "24-34"


def test_filter_celltypes_accepts_a_padded_stage():
    tgt, bg = _tools().filter_celltypes("notochord", " 24-34")
    assert len(tgt) == 1
    assert len(bg) == 3


def test_a_padded_stage_works_on_an_unstripped_table_too():
    """Both ends are stripped, so the load-time strip is not load-bearing here.

    Probes and tests inject `task_df` directly and skip `_load_model`.
    """
    res = _tools(stripped=False).resolve_targets("notochord", " 24-34")
    assert res["n_resolved"] == 1
    assert res["target_indices"] == _tools().resolve_targets(
        "notochord", "24-34"
    )["target_indices"]


def test_a_stage_outside_the_request_does_not_leak_in():
    """Permissiveness must stop at whitespace, not at the vocabulary."""
    res = _tools().resolve_targets("periderm", " 24-34")
    assert res["n_resolved"] == 0
    assert res["unresolved"] == ["periderm"]


def test_a_zebrahub_stage_string_matches_no_daniocell_head():
    """Stripping must not turn a wrong-vocabulary string into a match."""
    res = _tools().resolve_targets("notochord", "24hpf")
    assert res["n_resolved"] == 0


# ---------------------------------------------------------------------------
# a LIST of stages: the multi-bin request this batch actually makes
# ---------------------------------------------------------------------------

def test_a_list_of_four_padded_stages_resolves_to_four_target_groups():
    """Pre-fix: ValueError('Lengths must match to compare', (N,), (4,)).

    Four groups, not one: the soft-min has to see each bin separately or one
    strong bin carries the score for all four.
    """
    res = _tools().resolve_targets("notochord", FOUR_BINS)
    assert res["n_resolved"] == 4
    assert list(res["target_groups"]) == [
        "notochord @ 10-12",
        "notochord @ 14-21",
        "notochord @ 24-34",
        "notochord @ 36-46",
    ]
    assert all(len(idx) == 1 for idx in res["target_groups"].values())
    assert len(res["target_indices"]) == 4


def test_a_list_of_unpadded_stages_gives_the_identical_result():
    padded = _tools().resolve_targets("notochord", FOUR_BINS)
    plain = _tools().resolve_targets("notochord", [s.strip() for s in FOUR_BINS])
    assert padded["target_groups"] == plain["target_groups"]
    assert padded["background_indices"] == plain["background_indices"]


def test_the_four_bin_list_comes_from_the_vocabulary_constant():
    """No second literal: the batch's bin list is derived, not authored."""
    assert DANIOCELL_STAGES_10_48_HPF == FOUR_BINS
    assert " 48-58" not in DANIOCELL_STAGES_10_48_HPF


def test_background_over_a_stage_list_spans_every_requested_stage():
    res = _tools().resolve_targets("notochord", FOUR_BINS)
    stages = _task_df().loc[res["background_indices"], "stage.group"].tolist()
    # MHB at three bins, plus myotome and neural tube at 24-34.
    assert sorted(stages) == ["14-21", "24-34", "24-34", "24-34", "36-46"]
    assert "48-58" not in stages


def test_a_missing_bin_is_reported_not_silently_dropped():
    """MHB has no " 10-12" head. A 3-bin panel must not report as a 4-bin one."""
    res = _tools().resolve_targets("midbrain-hindbrain boundary", FOUR_BINS)
    assert res["n_resolved"] == 3
    assert not res["unresolved"], "the cell type resolved; only one bin is absent"
    assert res["stages_missing"] == [
        {"celltype": "midbrain-hindbrain boundary", "stages": ["10-12"]}
    ]


def test_a_single_element_stage_list_keeps_the_celltype_keyed_groups():
    """One stage must not grow a ' @ stage' suffix, or K=1 runs change shape."""
    res = _tools().resolve_targets("notochord", [" 24-34"])
    assert list(res["target_groups"]) == ["notochord"]
    assert "stages_missing" not in res


def test_a_multi_celltype_multi_stage_request_crosses_both_axes():
    res = _tools().resolve_targets(["notochord", "myotome"], [" 24-34", " 36-46"])
    assert list(res["target_groups"]) == [
        "notochord @ 24-34",
        "notochord @ 36-46",
        "myotome @ 24-34",
    ]
    assert res["stages_missing"] == [{"celltype": "myotome", "stages": ["36-46"]}]


# ---------------------------------------------------------------------------
# None, and the shape of the normaliser itself
# ---------------------------------------------------------------------------

def test_none_means_every_stage():
    res = _tools().resolve_targets("notochord", None)
    assert res["n_resolved"] == 1
    assert len(res["target_indices"]) == 4  # all four notochord heads
    assert res["timepoint"] is None


def test_normalize_stage_preserves_shape_and_strips():
    assert _normalize_stage(None) is None
    assert _normalize_stage(" 24-34") == "24-34"
    assert _normalize_stage("24-34") == "24-34"
    assert _normalize_stage(FOUR_BINS) == [s.strip() for s in FOUR_BINS]


def test_normalize_stage_drops_duplicate_spellings_of_one_stage():
    """" 24-34" and "24-34" are one bin, not two target groups."""
    assert _normalize_stage([" 24-34", "24-34"]) == ["24-34"]


def test_normalize_stage_refuses_an_empty_list():
    with pytest.raises(ValueError, match="empty"):
        _normalize_stage([])
    with pytest.raises(ValueError, match="empty"):
        _normalize_stage(["  ", None])


def test_stage_mask_is_a_boolean_mask_over_the_whole_table():
    df = _task_df()
    mask = _stage_mask(df["stage.group"], " 24-34")
    assert mask.dtype == bool
    assert len(mask) == len(df)
    # 4 heads at 24-34: notochord, MHB, myotome, neural tube.
    assert int(mask.sum()) == 4
    # Every row except the lone " 48-58" periderm head.
    assert int(_stage_mask(df["stage.group"], FOUR_BINS).sum()) == len(df) - 1 == 9
    assert int(_stage_mask(df["stage.group"], None).sum()) == len(df) == 10


# ---------------------------------------------------------------------------
# the misleading-comment regression, and the label count
# ---------------------------------------------------------------------------

def test_the_stage_vocabulary_constant_is_unchanged():
    """Correcting the comment must not have touched the values.

    14 entries, padding intact, matched against the checkpoint on 2026-09-17
    (rep0 head table: n_obs 1047, 14 distinct `stage.group` values).
    """
    assert len(DANIOCELL_STAGE_GROUPS) == 14
    assert DANIOCELL_STAGE_GROUPS == [
        "  3-4", "  5-6", "  7-9", " 10-12", " 14-21", " 24-34", " 36-46",
        " 48-58", " 60-70", " 72-82", " 84-94", " 96-106", "108-118", "120",
    ]
    # 12 of the 14 carry padding; '108-118' and '120' are already 3 chars wide.
    assert len([s for s in DANIOCELL_STAGE_GROUPS if s != s.strip()]) == 12


def test_the_comment_no_longer_tells_the_reader_not_to_strip():
    """The old comment said "Do not strip these", which the runtime contradicts.

    Asserted on the source text because the defect WAS the text: a comment that
    describes the opposite of the runtime is what sent the next reader the wrong
    way. The replacement has to name the runtime strip so the reader can check.
    """
    from pathlib import Path

    import agenticcre.data.stage_vocabularies as stage_vocabularies
    import agenticcre.sdk.tools.atlas_tools as atlas_tools

    # The constants, and the note that travels with them, live in
    # data/stage_vocabularies.py; atlas_tools re-exports them. Assert on
    # whichever file carries the literal, and on BOTH for the wrong wording.
    vocab_src = Path(stage_vocabularies.__file__).read_text()
    atlas_src = Path(atlas_tools.__file__).read_text()
    for src in (vocab_src, atlas_src):
        assert "Do not strip these" not in src
        assert "is significant." not in src
    assert "_load_model" in vocab_src, "the corrected note must name the strip site"
    assert "zebrafish_decima_tools.py" in vocab_src


def test_the_raw_label_count_is_not_the_distinct_label_count():
    """153 counts 'retinal progenitors ' twice. Never print it as a type count."""
    assert DANIOCELL_N_LABELS == 153
    assert DANIOCELL_N_LABELS_DISTINCT == 152
    assert DANIOCELL_N_LABELS_DISTINCT < DANIOCELL_N_LABELS


def test_the_loaded_registry_publishes_the_padded_vocabulary():
    """The tracked JSON still holds ["10hpf","14hpf","18hpf","24hpf"].

    `_load_registry` prefers that file over `_get_builtin_registry`, so the
    existing guard in test_stage_vocabularies.py — which asserts the built-in
    branch — passed while the agent was shown four strings matching zero heads.
    This asserts the branch the agent actually gets.
    """
    tps = _load_registry()["zebrafish"]["daniocell"]["timepoints"]
    assert tps == DANIOCELL_STAGE_GROUPS
    assert "18hpf" not in tps
    assert not any("hpf" in t for t in tps)


def test_the_loaded_registry_zebrahub_entry_is_the_real_vocabulary():
    """The same file's Zebrahub entry was stale in the same way.

    Measured 2026-09-17 it read ["10hpf","14hpf","16hpf","18hpf","24hpf",
    "36hpf","48hpf","5dpf"]: a phantom 18hpf, a "36hpf"/"48hpf" pair the
    vocabulary spells "2dpf", and 12hpf/19hpf/3dpf/10dpf absent. Because
    timepoints are matched by exact string equality, "48hpf" matched zero heads.
    """
    from agenticcre.sdk.prompts import ZEBRAHUB_DECIMA_TIMEPOINTS

    tps = _load_registry()["zebrafish"]["zebrahub"]["timepoints"]
    assert tps == ZEBRAHUB_DECIMA_TIMEPOINTS
    assert "18hpf" not in tps
    for phantom in ("36hpf", "48hpf"):
        assert phantom not in tps
    for real in ("12hpf", "19hpf", "2dpf", "3dpf", "10dpf"):
        assert real in tps


def test_the_two_registry_vocabularies_share_no_strings():
    """Conflating the two checkpoints is the defect underneath all of this."""
    zf = _load_registry()["zebrafish"]
    assert not set(zf["daniocell"]["timepoints"]) & set(zf["zebrahub"]["timepoints"])


def test_the_atlas_search_stage_filter_takes_either_spelling():
    """The agent reads a stage out of a report, where padding is invisible."""
    from agenticcre.sdk.tools.atlas_tools import atlas_search

    for spelling in (" 24-34", "24-34"):
        ids = [a["id"] for a in atlas_search("zebrafish", timepoint=spelling)["atlases"]]
        assert "daniocell" in ids, f"{spelling!r} dropped the DanioCell atlas"
    # And neither reconciled atlas may answer to a stage it has no head at.
    # (A third registry entry, `farrell_tailbud`, still advertises 18hpf; its
    # vocabulary is not reconciled here and is not a Decima head space.)
    ids = [a["id"] for a in atlas_search("zebrafish", timepoint="18hpf")["atlases"]]
    assert "daniocell" not in ids
    assert "zebrahub" not in ids


def test_every_published_stage_resolves_against_a_stripped_table():
    """The whole point: nothing in the published vocabulary can raise.

    Uses a table holding one head per published stage, so a padding regression
    at any single bin fails here rather than only at the bin someone tested.
    """
    df = pd.DataFrame(
        {
            "identity.super": ["notochord"] * len(DANIOCELL_STAGE_GROUPS),
            "stage.group": [s.strip() for s in DANIOCELL_STAGE_GROUPS],
        }
    )
    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    d.task_df = df
    d._load_model = lambda: None
    for stage in DANIOCELL_STAGE_GROUPS:
        res = d.resolve_targets("notochord", stage)
        assert res["n_resolved"] == 1, f"{stage!r} matched zero heads"


@pytest.fixture(autouse=True)
def _declare_daniocell_checkpoint(monkeypatch):
    """Every fixture in this module is shaped like the DanioCell head table.

    The stage-vocabulary gate in `sdk.tools.decima_tools` validates a stage
    against the CONFIGURED checkpoint, which defaults to zebrahub. Without this
    the DanioCell bins below are refused as out-of-vocabulary, which is the
    gate working correctly on a request that never said which checkpoint it
    meant. Declared per module rather than in the environment: the Zebrahub
    tests in this suite need the other vocabulary and fail under a global one.
    """
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_CHECKPOINT", "daniocell")
