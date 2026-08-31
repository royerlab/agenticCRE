"""Guard the zebrafish stage vocabularies against silent drift.

Three zebrafish datasets, three stage vocabularies, NO shared strings:

  * Zebrahub Decima (RNA, V2 schema, `timepoint`)   -> "10hpf" ... "10dpf"
  * DanioCell Decima (RNA, V3 schema, `stage.group`) -> "  3-4" ... "120"
  * Zebrahub multiome ATAC (`<celltype>_<stage>`)    -> "0somites" ... "30somites"

Every one of the three was hardcoded from guesswork, and all three were wrong.
Two of them carried the same phantom `18hpf`. The ATAC list was worst: it
accepted only strings absent from the data and rejected every string present.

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


def test_atlas_tools_vocabulary_matches(monkeypatch):
    """Both copies of the vocabulary, including the one agents actually get.

    Asserts the PARSED registry value, not the source text — a grep also
    matches explanatory comments that legitimately name the wrong strings,
    which made the first version of this test fail on its own documentation.

    There are TWO copies and the committed file wins. `_load_registry` reads
    data/atlases/atlas_registry.json first and calls `_get_builtin_registry()`
    only when that file is missing; the file is tracked, so on the default
    path the builtin literal never runs. This test once asserted the builtin
    alone, so it stayed green while `atlas_search` and `atlas_info` handed
    agents a phantom 18hpf/36hpf/48hpf vocabulary. The JSON, not the builtin,
    was the copy `atlas_search` actually read at run3 — the JSON-only
    "Farnsworth et al., eLife 2020" block for DanioCell came back verbatim in
    a run3 trace, which is what proves the JSON was served, not the builtin.
    (The old registry's marginal effect on the run3 *vocabulary itself* was
    smaller than that: at the commit those traces record, the builtin
    fallback already carried 18hpf and 48hpf itself, and its DanioCell list
    was byte-identical to the JSON's — the JSON-only delta was one string,
    36hpf. Both `sdk/prompts.py` and `atac_tools.py` are corrected on this
    branch, so the registry JSON is now the only remaining live source of
    the phantom stages — that is the case this test makes, in the present
    tense, and it needs no historical trace to stand on.)
    """
    import json as jsonlib

    from agenticcre.sdk.tools.atlas_tools import (
        DANIOCELL_STAGE_GROUPS,
        DEFAULT_REGISTRY_PATH,
        _get_builtin_registry,
        atlas_search,
    )

    # An emptied vocabulary would make every loop below pass with no work.
    assert len(ZEBRAHUB_DECIMA_TIMEPOINTS) == 10

    builtin = _get_builtin_registry()["zebrafish"]
    tps = builtin["zebrahub"]["timepoints"]
    assert tps == ZEBRAHUB_DECIMA_TIMEPOINTS, (
        f"builtin zebrahub timepoints {tps} diverge from the single source "
        f"of truth {ZEBRAHUB_DECIMA_TIMEPOINTS}"
    )
    assert builtin["daniocell"]["timepoints"] == DANIOCELL_STAGE_GROUPS

    # The committed registry, which shadows the builtin. Require it: were it
    # absent, every assertion below would silently re-check the fallback —
    # the exact way the original version of this test became vacuous.
    assert Path(DEFAULT_REGISTRY_PATH).exists(), (
        f"{DEFAULT_REGISTRY_PATH} is tracked and must exist"
    )
    with open(DEFAULT_REGISTRY_PATH) as fh:
        on_disk = jsonlib.load(fh)["zebrafish"]
    assert on_disk["zebrahub"]["timepoints"] == ZEBRAHUB_DECIMA_TIMEPOINTS, (
        f"atlas_registry.json zebrahub timepoints "
        f"{on_disk['zebrahub']['timepoints']} diverge from the single source "
        f"of truth {ZEBRAHUB_DECIMA_TIMEPOINTS}. The JSON shadows the builtin "
        f"literal, so this list is what agents receive"
    )
    assert on_disk["daniocell"]["timepoints"] == DANIOCELL_STAGE_GROUPS, (
        f"atlas_registry.json daniocell timepoints "
        f"{on_disk['daniocell']['timepoints']} are not the verbatim V3 "
        f"stage.group values {DANIOCELL_STAGE_GROUPS}"
    )

    # What the agent-facing tool returns, which is the only copy that matters.
    monkeypatch.delenv("ATLAS_REGISTRY_PATH", raising=False)
    result = atlas_search("zebrafish")
    served = {a["id"]: a["timepoints"] for a in result["atlases"]}
    assert served["zebrahub"] == ZEBRAHUB_DECIMA_TIMEPOINTS
    assert served["daniocell"] == DANIOCELL_STAGE_GROUPS
    for phantom in ("18hpf", "36hpf", "48hpf"):
        assert phantom not in served["zebrahub"], (
            f"atlas_search still advertises the phantom {phantom} for Zebrahub"
        )
        assert phantom not in served["daniocell"]

    # Every real Zebrahub timepoint must match the filter (exact string
    # equality, atlas_tools.py:196-198). Before the fix, 12hpf, 19hpf, 2dpf,
    # 3dpf and 10dpf each returned n_atlases=0, which reads as a hard
    # coverage limit rather than a stale literal. `served["zebrahub"] ==
    # ZEBRAHUB_DECIMA_TIMEPOINTS` above already implies this under exact-match
    # filtering, so this loop is redundant on purpose — it pins the FAILURE
    # MODE (a missing timepoint reads as "no coverage"), not new information.
    # It intentionally passes no `modality` and asserts nothing about ATAC
    # coverage; the Zebrahub multiome ATAC vocabulary is a third, disjoint
    # set of somite strings guarded separately below.
    for tp in ZEBRAHUB_DECIMA_TIMEPOINTS:
        ids = [a["id"] for a in atlas_search("zebrafish", timepoint=tp)["atlases"]]
        assert "zebrahub" in ids, f"atlas_search finds no Zebrahub atlas at {tp}"


def test_daniocell_stays_reachable_through_a_documented_timepoint_format(monkeypatch):
    """DanioCell must answer to a query an agent can actually build.

    A first pass at this fix corrected the served vocabulary but left
    DanioCell's entry answering only to padded stage.group ranges that no
    schema or docstring named — `atlas_search("zebrafish", timepoint="24hpf")`
    stopped returning daniocell, and nothing told the agent what format would
    work instead. The `atlas_search` input schema still documented only
    "e.g., '16hpf'", so a re-run had no documented way to reach DanioCell's
    24 hpf coverage at all.

    The fix adds a per-atlas `timepoint_format` field to the payload and
    updates the schema description to say formats vary by atlas. This test
    asserts the CLAIM the field must support (a documented format that
    actually resolves to a match), not a decorative token — the schema
    assertion below would fail just as hard if the description still read
    "(e.g., '16hpf')" with unrelated words added around it.
    """
    from agenticcre.sdk.tools.atlas_tools import (
        ATLAS_TOOL_SCHEMAS,
        DANIOCELL_STAGE_GROUPS,
        atlas_search,
    )

    monkeypatch.delenv("ATLAS_REGISTRY_PATH", raising=False)
    result = atlas_search("zebrafish")
    daniocell_result = next(a for a in result["atlases"] if a["id"] == "daniocell")
    assert daniocell_result["timepoint_format"], (
        "atlas_search must tell the agent what format daniocell's "
        "timepoints are in, or the values it returns are unqueryable"
    )

    range_covering_24hpf = " 24-34"
    assert range_covering_24hpf in DANIOCELL_STAGE_GROUPS
    hit_ids = [
        a["id"]
        for a in atlas_search("zebrafish", timepoint=range_covering_24hpf)["atlases"]
    ]
    assert "daniocell" in hit_ids, (
        "atlas_search does not find DanioCell using its own documented "
        f"timepoint format ({range_covering_24hpf!r})"
    )

    search_schema = next(s for s in ATLAS_TOOL_SCHEMAS if s["name"] == "atlas_search")
    timepoint_description = search_schema["input_schema"]["properties"]["timepoint"][
        "description"
    ]
    assert (
        "timepoint_format" in timepoint_description
        or "varies" in timepoint_description.lower()
    ), (
        f"atlas_search schema still offers a single timepoint format: "
        f"{timepoint_description!r}"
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


# --- Zebrahub multiome ATAC: a third, load-bearing vocabulary --------------

def test_atac_stages_are_somites_and_gate_on_the_real_vocabulary():
    """atac_check_availability GATES on this list, so a wrong list refuses all.

    The old literal ["16hpf", "24hpf", "48hpf"] admitted three strings that
    appear nowhere in the data and rejected all six that do.

    These are assertions on the constant, so they run everywhere. The round trip
    through atac_check_availability needs configured data paths and lives in the
    test below; keeping the two apart is what lets this guard stay live in CI.
    """
    from agenticcre.sdk.tools.atac_tools import (
        ZEBRAHUB_ATAC_DEFAULT_STAGE,
        ZEBRAHUB_ATAC_STAGES,
    )

    assert len(ZEBRAHUB_ATAC_STAGES) == 6
    assert all(s.endswith("somites") for s in ZEBRAHUB_ATAC_STAGES)
    assert not any("hpf" in s or "dpf" in s for s in ZEBRAHUB_ATAC_STAGES)
    # No overlap with either RNA vocabulary.
    assert not set(ZEBRAHUB_ATAC_STAGES) & set(ZEBRAHUB_DECIMA_TIMEPOINTS)

    # The default must survive its own gate — it previously could not.
    assert ZEBRAHUB_ATAC_DEFAULT_STAGE in ZEBRAHUB_ATAC_STAGES


def test_atac_gate_refuses_an_hpf_string_and_names_the_real_vocabulary():
    """The gate's behaviour: an hpf string is refused and told the real vocabulary.

    This used to depend on the environment. atac_check_availability returned early
    with a "not configured" payload when no
    ATAC path is set, and that payload carries neither available_timepoints nor
    note. configs/paths.yaml is untracked by design (PR #200), so CI always takes
    that early return and this round trip could not run there.

    PR #274 fixed that at the source: the vocabulary check now precedes the data
    check, so an hpf string is refused on its own merits whether or not a path is
    configured. This test therefore runs everywhere and needs no environment
    guard. If it ever starts skipping or KeyError-ing again, the precedence in
    atac_check_availability has regressed -- fix the order, not this test.
    """
    from agenticcre.sdk.tools.atac_tools import (
        ZEBRAHUB_ATAC_DEFAULT_STAGE,
        ZEBRAHUB_ATAC_STAGES,
        atac_check_availability,
    )

    # The default must survive its own gate — it previously could not.
    assert atac_check_availability("zebrahub", ZEBRAHUB_ATAC_DEFAULT_STAGE).get(
        "note"
    ) != f"ATAC data not available for timepoint '{ZEBRAHUB_ATAC_DEFAULT_STAGE}'"

    # An hpf string must be refused, and the refusal must name the real
    # vocabulary rather than implying a coverage limit.
    refused = atac_check_availability("zebrahub", "16hpf")
    assert refused["available"] is False
    assert refused["available_timepoints"] == ZEBRAHUB_ATAC_STAGES
    assert "SOMITES" in refused["note"]


def test_atac_default_arg_is_a_real_stage():
    """The signature default is baked in at import; assert the bound value."""
    import inspect

    from agenticcre.sdk.tools.atac_tools import (
        ZEBRAHUB_ATAC_STAGES,
        atac_peaks_near_tss,
    )

    default = inspect.signature(atac_peaks_near_tss).parameters["timepoint"].default
    assert default in ZEBRAHUB_ATAC_STAGES, (
        f"atac_peaks_near_tss defaults to {default!r}, which its own "
        f"availability gate rejects"
    )


@pytest.mark.slow
def test_atac_stages_match_the_pseudobulk_cache():
    """Verify against the `<celltype>_<stage>` column names in the V3 cache."""
    import csv
    import re

    from agenticcre.sdk.tools.atac_tools import ZEBRAHUB_ATAC_STAGES

    cache = _atac_pseudobulk_path()
    if cache is None:
        pytest.skip("Zebrahub-Multiome pseudobulk cache unreachable — cannot "
                    "verify the ATAC stage vocabulary against ground truth")
    with open(cache, newline="") as fh:
        header = next(csv.reader(fh))
    found = {m.group(0) for c in header for m in [re.search(r"\d+somites?$", c)] if m}
    assert found == set(ZEBRAHUB_ATAC_STAGES), (
        f"cache stages {sorted(found)} != literal {sorted(ZEBRAHUB_ATAC_STAGES)}"
    )


def _atac_pseudobulk_path():
    """leiden_by_pseudobulk.csv, or None. Env override, then registered path."""
    import os

    from agenticcre.data import paths

    cand = os.environ.get("AGENTICCRE_ATAC_PSEUDOBULK")
    if cand and Path(cand).exists():
        return cand
    for key in ("zebrahub_master", "zebrahub_atac"):
        try:
            base = paths.resolve(key)
        except Exception:
            continue
        if not base:
            continue
        p = Path(base).parent / "leiden_by_pseudobulk.csv"
        if p.exists():
            return str(p)
    return None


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
