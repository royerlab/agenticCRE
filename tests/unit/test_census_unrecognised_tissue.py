"""Regression tests for unrecognised Census tissue strings.

Two mechanical defects, both confirmed against live Census 2025-11-08 and
against the byte-exact payloads of an earlier benchmark run:

1. `browse_celltypes(tissue="muscle")` matched zero cells because
   `tissue_general` has no value "muscle" (the real value is "musculature").
   The tool reported `n_cells_in_tissue: 0` and blamed the `contains` filter,
   which the caller had left null (the guidance branched on the *celltype*
   count with no branch for `n_cells == 0`).

2. `tissue_to_celltypes` / `resolve_celltype` ended their return dicts with
   `"raw": result`, so the whole `census_browse` payload was emitted a
   second time. A 171-celltype liver query reached 98,903 characters and
   crossed the tool-result cap.

What this file does NOT claim: the 1800s MCP_IDLE_TIMEOUT_ABORT of one
earlier benchmark run is NOT shown to be caused by the
guidance text above. Two calls intervene between the zero-cell read and the
abort, and the guidance never told the agent to drop the tissue — the
agent's next census call matched the tissue-free `contains=`-only shape that
prompts.py separately mandated (see TestPromptsDoNotMandateATissueFreeCensusCall
below). The abort's real mechanism is the unbounded Mode D read
(census_tools.py Mode D, `tissue is None and cell_type is None`), which had
no row bound before `top_n` was applied. This file also verifies that read
now carries a row cap.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest


# The real human `tissue_general` vocabulary is 70 values (Census 2025-11-08,
# verified live 2026-08-31: 0-row filtered read still carries all 70
# categories). This fixture reproduces the two properties the tests below
# depend on: both "musculature" and "skeletal system" are present, and
# neither contains the substring "muscle" — so substring matching cannot
# recover the answer for either "muscle" or "skeletal muscle".
TISSUE_VOCAB_70 = [
    "abdomen", "adipose tissue", "adrenal gland", "axilla", "bladder organ",
    "blood", "bone marrow", "brain", "breast", "central nervous system",
    "cervix", "chorionic villus", "colon", "cornea", "diaphragm",
    "digestive system", "duodenum", "endocrine gland", "esophagus", "exocrine gland",
    "eye", "fallopian tube", "gallbladder", "gonad", "hair follicle",
    "heart", "ileum", "immune system", "intestine", "jejunum",
    "kidney", "knee", "lacrimal gland", "large intestine", "liver",
    "lower respiratory tract", "lung", "lymph node", "mammary gland", "mucosa",
    "musculature", "nasal cavity", "nose", "omentum", "ovary",
    "pancreas", "parathyroid gland", "peripheral nervous system", "pleura", "prostate gland",
    "renal medulla", "reproductive system", "respiratory system", "retina", "saliva",
    "salivary gland", "skeletal system", "skin of body", "small intestine", "spinal cord",
    "spleen", "stomach", "tears", "testis", "thymus",
    "thyroid gland", "tongue", "trachea", "ureter", "uterus",
]
assert len(TISSUE_VOCAB_70) == 70
assert "musculature" in TISSUE_VOCAB_70
assert "skeletal system" in TISSUE_VOCAB_70
assert not [t for t in TISSUE_VOCAB_70 if "muscle" in t]


def _patch_census(get_obs_return):
    fake_census = MagicMock()
    fake_census.__enter__ = MagicMock(return_value=fake_census)
    fake_census.__exit__ = MagicMock(return_value=False)
    return (
        patch("cellxgene_census.open_soma", return_value=fake_census),
        patch("cellxgene_census.get_obs", return_value=get_obs_return),
    )


@pytest.fixture(autouse=True)
def _reset_census_singleton():
    from agenticcre.sdk.tools import census_tools as sdk_census

    sdk_census.reset_census_tools_instance()
    yield
    sdk_census.reset_census_tools_instance()


@pytest.fixture
def empty_obs_with_tissue_vocab():
    """A zero-row obs frame that still carries the full tissue vocabulary.

    Verified against Census 2025-11-08 on 2026-08-31: a filtered `get_obs`
    read matching zero rows still returns dictionary-encoded columns whose
    categories list the complete vocabulary (70 `tissue_general` values, 898
    `cell_type` values). Enumerating valid tissues therefore costs no extra
    query.
    """
    return pd.DataFrame(
        {
            "cell_type": pd.Series(
                [], dtype=pd.CategoricalDtype(["hepatocyte", "cardiac muscle cell"])
            ),
            "cell_type_ontology_term_id": pd.Series([], dtype="object"),
            "tissue_general": pd.Series([], dtype=pd.CategoricalDtype(TISSUE_VOCAB_70)),
            "development_stage": pd.Series([], dtype="object"),
            "development_stage_ontology_term_id": pd.Series([], dtype="object"),
        }
    )


@pytest.fixture
def liver_obs_171_celltypes():
    """171 distinct celltypes in liver — the shape that crossed the token cap
    in an earlier run (98,903 chars observed, unpatched)."""
    names = [f"liver cell type {i:03d}" for i in range(171)]
    rows = [
        {
            "cell_type": name,
            "cell_type_ontology_term_id": f"CL:{i:07d}",
            "tissue_general": "liver",
            "development_stage": "45-year-old stage",
            "development_stage_ontology_term_id": "HsapDv:0000150",
        }
        for i, name in enumerate(names)
    ]
    df = pd.DataFrame(rows)
    df["cell_type"] = df["cell_type"].astype(pd.CategoricalDtype(names))
    df["tissue_general"] = df["tissue_general"].astype(pd.CategoricalDtype(["liver"]))
    return df


class TestUnrecognisedTissueIsReportedAsSuch:
    def test_zero_cells_names_the_tissue_and_clears_contains(
        self, empty_obs_with_tissue_vocab
    ):
        """Verification check 1: the guidance-text assertions come FIRST and
        every new key is read through `.get(...)`, so the red run fails on
        the mis-blaming text itself rather than on a missing key. (The
        designer's original test asserted `result["tissue_recognised"] is
        False` first, which raises KeyError on unpatched code — that red run
        never exhibits the mis-blaming signature this test is named for.)
        """
        from agenticcre.tools.census_tools import CensusTools

        open_soma_p, get_obs_p = _patch_census(empty_obs_with_tissue_vocab)
        with open_soma_p, get_obs_p:
            result = CensusTools().browse_celltypes(
                organism="human", tissue="muscle", contains=None, top_n=200
            )

        assert result["n_cells_in_tissue"] == 0
        guidance = result.get("guidance", "")
        # It must NOT blame a filter the caller never set. This is the exact
        # text an earlier run acted on (contains was null in that call).
        assert "Broaden or revise the `contains` term" not in guidance
        # It must say the tissue string itself is the problem.
        assert "muscle" in guidance
        assert "tissue_general" in guidance
        assert result.get("tissue_recognised") is False

    def test_valid_tissue_values_are_enumerated(self, empty_obs_with_tissue_vocab):
        from agenticcre.tools.census_tools import CensusTools

        open_soma_p, get_obs_p = _patch_census(empty_obs_with_tissue_vocab)
        with open_soma_p, get_obs_p:
            result = CensusTools().browse_celltypes(
                organism="human", tissue="muscle", contains=None, top_n=200
            )

        assert "musculature" in result.get("valid_tissue_values", [])
        assert "liver" in result.get("valid_tissue_values", [])
        assert result.get("n_valid_tissue_values") == len(TISSUE_VOCAB_70)

    def test_recognised_tissue_keeps_the_contains_guidance(
        self, liver_obs_171_celltypes
    ):
        """Over-correction guard (verification check 3): when the tissue IS
        real and only `contains` matched nothing, the old advice is still
        right."""
        from agenticcre.tools.census_tools import CensusTools

        open_soma_p, get_obs_p = _patch_census(liver_obs_171_celltypes)
        with open_soma_p, get_obs_p:
            result = CensusTools().browse_celltypes(
                organism="human", tissue="liver", contains="zzz-no-such", top_n=200
            )

        assert result["n_cells_in_tissue"] == 171
        assert result.get("tissue_recognised") is True
        assert result.get("valid_tissue_values", []) == []
        assert "Broaden or revise the `contains` term" in result["guidance"]


class TestSuggesterHandlesTheMotivatingTerm:
    """Verification check 2. The ToolSearch query of an earlier run reads
    "mammalian human celltypes skeletal muscle census" — "skeletal muscle" is
    the term the failing run actually wanted, not the bare word "muscle".
    Against the real 70-value vocabulary, `difflib.get_close_matches` alone
    returns ['skeletal system'] (ratio 0.667) for that term, while
    "musculature" scores 0.462 and is dropped by the 0.6 cutoff — so a
    single-ranked-answer suggester confidently points at bone. This test
    must FAIL against a patch that only raises difflib's `n` without adding
    the word-prefix union.
    """

    def test_skeletal_muscle_does_not_confidently_name_the_wrong_tissue(
        self, empty_obs_with_tissue_vocab
    ):
        from agenticcre.tools.census_tools import CensusTools

        open_soma_p, get_obs_p = _patch_census(empty_obs_with_tissue_vocab)
        with open_soma_p, get_obs_p:
            result = CensusTools().browse_celltypes(
                organism="human", tissue="skeletal muscle", contains=None, top_n=200
            )

        candidates = result.get("closest_tissue_values", [])
        assert "musculature" in candidates, (
            "the suggester dropped the tissue the query actually wanted "
            f"('musculature'); candidates were {candidates!r}"
        )
        # The failure this defect is about: a sentence naming ONE tissue,
        # confidently, as the closest match — when that one tissue is wrong.
        guidance = result.get("guidance", "")
        assert not re.search(
            r"[Cc]losest match(?:es)?:\s*skeletal system\.(?!\s*\S)", guidance
        ), "guidance still names 'skeletal system' as a single closest match"

    def test_closest_tissue_values_direct_helper(self):
        from agenticcre.tools.census_tools import _closest_tissue_values

        candidates = _closest_tissue_values("skeletal muscle", TISSUE_VOCAB_70)
        assert "musculature" in candidates


class TestTissueToCelltypesDoesNotDuplicateThePayload:
    def test_no_raw_duplicate(self, liver_obs_171_celltypes):
        from agenticcre.data import mammalian_atlases

        open_soma_p, get_obs_p = _patch_census(liver_obs_171_celltypes)
        with open_soma_p, get_obs_p:
            result = mammalian_atlases.tissue_to_celltypes(
                tissue="liver", organism="human", top_n=200
            )

        assert len(result["celltypes"]) == 171
        assert "raw" not in result
        # Every celltype label must appear exactly once in the serialised
        # payload. On the unpatched code each appears twice — once in
        # `celltypes`, once in `raw["top_celltypes"]`.
        blob = json.dumps(result)
        assert blob.count('"liver cell type 000"') == 1
        assert blob.count('"liver cell type 170"') == 1

    def test_dropping_raw_loses_no_field(self, liver_obs_171_celltypes):
        """`mode` was the only census_browse key that lived solely in `raw`."""
        from agenticcre.data import mammalian_atlases

        open_soma_p, get_obs_p = _patch_census(liver_obs_171_celltypes)
        with open_soma_p, get_obs_p:
            result = mammalian_atlases.tissue_to_celltypes(
                tissue="liver", organism="human", top_n=200
            )

        assert result["mode"] == "celltypes_in_tissue"
        assert result["n_cells_in_tissue"] == 171
        assert "coverage_summary" in result

    def test_unrecognised_tissue_surfaces_through_the_wrapper(
        self, empty_obs_with_tissue_vocab
    ):
        """The agent-facing wrapper is where an earlier run read the bad advice."""
        from agenticcre.data import mammalian_atlases

        open_soma_p, get_obs_p = _patch_census(empty_obs_with_tissue_vocab)
        with open_soma_p, get_obs_p:
            result = mammalian_atlases.tissue_to_celltypes(
                tissue="muscle", organism="human", top_n=200
            )

        assert result.get("tissue_recognised") is False
        assert "musculature" in result.get("valid_tissue_values", [])
        assert "musculature" in result.get("closest_tissue_values", [])


class TestResolveCelltypeDoesNotDuplicateThePayload:
    def test_no_raw_duplicate(self, monkeypatch):
        from agenticcre.data import mammalian_atlases

        monkeypatch.setattr(
            mammalian_atlases,
            "census_browse",
            lambda **kwargs: {
                "mode": "tissues_for_celltype",
                "organism": "human",
                "cell_type": "hepatocyte",
                "n_cells": 122143,
                "n_distinct_tissues": 8,
                "dominant_tissue": "liver",
                "dominant_fraction": 0.92,
                "top_tissues": [{"tissue": "liver", "n_cells": 112485}],
                "guidance": "safe to proceed",
                "census_version": "2025-11-08",
            },
        )

        result = mammalian_atlases.resolve_celltype("hepatocyte", "human")

        assert "raw" not in result
        # tissue + dominant_tissue + top_tissues. Unpatched: 5, the extra two
        # coming from the duplicated `raw`.
        assert json.dumps(result).count('"liver"') == 3
        # n_distinct_tissues was only reachable through `raw`; keep it.
        assert result["n_distinct_tissues"] == 8


class TestModeDBoundsTheUnscopedRead:
    """Mode D's shared `get_obs` call had no row bound at all
    when neither `tissue` nor `cell_type` narrowed the query — it read the
    whole organism primary-data obs table before `top_n` was ever applied.
    This is the unbounded read reached from `mammalian_tools.py` whenever
    `tissue` is absent, and it — not the guidance text in
    TestUnrecognisedTissueIsReportedAsSuch — is what a tissue-free retry
    actually lands on.

    Bounding it here does not, by itself, close every path to that read
    (prompts.py must also stop mandating the tissue-free shape — see
    TestPromptsDoNotMandateATissueFreeCensusCall); it caps the cost of any
    call that still reaches it.
    """

    def test_unscoped_read_carries_a_row_bound(self):
        from agenticcre.tools.census_tools import CensusTools

        fake_obs = pd.DataFrame(
            {
                "cell_type": ["hepatocyte"] * 10,
                "cell_type_ontology_term_id": ["CL:0000182"] * 10,
                "tissue_general": ["liver"] * 10,
                "development_stage": ["45-year-old stage"] * 10,
                "development_stage_ontology_term_id": ["HsapDv:0000150"] * 10,
            }
        )
        open_soma_p, get_obs_p = _patch_census(fake_obs)
        with open_soma_p, get_obs_p as get_obs_mock:
            CensusTools().browse_celltypes(organism="human", contains="hepato")

        _, kwargs = get_obs_mock.call_args
        coords = kwargs.get("coords")
        assert coords is not None, (
            "the unscoped (Mode D) get_obs call carries no row bound at "
            "all — it reads the whole organism primary-data obs table "
            "before top_n is applied"
        )
        stop = getattr(coords, "stop", None)
        assert isinstance(stop, int) and 0 < stop <= 5_000_000

    def test_tissue_scoped_read_is_not_bounded(self, liver_obs_171_celltypes):
        """A `tissue=` filter already narrows the Census-side read; the cap
        must not also truncate a legitimate tissue-scoped query."""
        from agenticcre.tools.census_tools import CensusTools

        open_soma_p, get_obs_p = _patch_census(liver_obs_171_celltypes)
        with open_soma_p, get_obs_p as get_obs_mock:
            CensusTools().browse_celltypes(organism="human", tissue="liver")

        _, kwargs = get_obs_mock.call_args
        assert kwargs.get("coords") is None


class TestPayloadSizeCeiling:
    """Verification check 4. Serialise the agent-facing return of
    `mammalian_list_celltypes(model="census", tissue=<tissue>, max_rows=200)`
    for the 171-celltype liver shape that actually crossed the cap in
    an earlier run (98,903 chars observed, unpatched) and assert the character
    count is below 65,803 — the smallest oversized return recorded anywhere
    in the benchmark corpus (12 oversized returns, min 65,803, max 296,484;
    the corpus is run output and is not tracked). Key absence alone (`"raw" not in
    result`) does not measure the defect — this asserts the size directly.
    """

    def test_liver_query_stays_under_the_smallest_observed_oversize(
        self, liver_obs_171_celltypes
    ):
        from agenticcre.sdk.tools import mammalian_tools

        open_soma_p, get_obs_p = _patch_census(liver_obs_171_celltypes)
        with open_soma_p, get_obs_p:
            result = mammalian_tools.mammalian_list_celltypes(
                model="census", organism="human", tissue="liver", max_rows=200
            )

        assert "raw" not in result
        blob = json.dumps(result)
        assert len(blob) < 65_803, (
            f"payload is {len(blob)} chars, at or above the smallest "
            "oversized return actually observed in the run3 corpus (65,803)"
        )
        for name in ("liver cell type 000", "liver cell type 170"):
            assert blob.count(f'"{name}"') == 1


class TestPromptsDoNotMandateATissueFreeCensusCall:
    """Verification check 5. `grep -n
    'mammalian_list_celltypes(model="census"' src/agenticcre/sdk/prompts.py`
    returns 9 call sites today. Before this change, two of them
    (the human "Picking a model" section and the mouse workflow step 1)
    mandate `model="census", contains="<term>"` with no `tissue=` — the
    exact shape that lands on the unbounded Mode D read, and the shape the
    tool's new guidance text now discourages. After this change no site may
    mandate that shape.
    """

    def test_no_prompt_site_pairs_contains_with_no_tissue(self):
        import agenticcre.sdk.prompts as prompts_mod

        text = Path(prompts_mod.__file__).read_text()
        calls = re.findall(r"mammalian_list_celltypes\([^)]*\)", text)
        census_calls = [c for c in calls if 'model="census"' in c]
        assert len(census_calls) >= 9, (
            "expected at least the 9 model=\"census\" call sites this test "
            f"was written against; found {len(census_calls)} — re-check the "
            "grep count in the D22 ruling still matches this file"
        )

        violations = [
            c for c in census_calls if 'contains="' in c and "tissue=" not in c
        ]
        assert violations == [], (
            "prompts.py still mandates a contains-only census call with no "
            f"tissue (the shape the tool guidance now warns against): "
            f"{violations}"
        )


class TestAnUnreadableVocabularyIsNotAVerdict:
    """A guard must not read "no vocabulary" as "not in the vocabulary".

    `_tissue_vocabulary` returns [] on three different conditions: the column
    is absent, the column is not dictionary-encoded, or `.unique()` raised.
    The fallback branch it uses for a non-categorical column reads `.unique()`
    on a frame that has zero rows by construction, so it returns [] there too.

    The ported code did `bool(tissue_vocab) and tissue in tissue_vocab`, so
    every one of those conditions produced `tissue_recognised: False` plus the
    sentence "Census has no tissue_general value 'liver'" — a verdict on a
    valid tissue, delivered from a measurement that was never taken, pointing
    the caller at an empty `valid_tissue_values`.

    The guard must fire on a real unrecognised tissue (TestUnrecognisedTissue-
    IsReportedAsSuch) and must not fire on a real recognised one
    (test_recognised_tissue_keeps_the_contains_guidance), so this class pins
    the third state only.
    """

    @staticmethod
    def _obs_without_a_vocabulary():
        """A zero-row obs frame whose tissue column carries no categories.

        Plain object dtype, which is what a Census release that stops
        dictionary-encoding this column would hand back. `.unique()` on zero
        rows is empty, so no vocabulary can be recovered from it.
        """
        return pd.DataFrame(
            {
                "cell_type": pd.Series([], dtype="object"),
                "cell_type_ontology_term_id": pd.Series([], dtype="object"),
                "tissue_general": pd.Series([], dtype="object"),
                "development_stage": pd.Series([], dtype="object"),
                "development_stage_ontology_term_id": pd.Series([], dtype="object"),
            }
        )

    def test_vocabulary_read_returns_nothing_for_this_frame(self):
        """The precondition, asserted rather than assumed."""
        from agenticcre.tools.census_tools import _tissue_vocabulary

        assert _tissue_vocabulary(self._obs_without_a_vocabulary(), "tissue_general") == []

    def test_no_vocabulary_does_not_claim_the_tissue_is_unrecognised(self):
        from agenticcre.tools.census_tools import CensusTools

        open_soma_p, get_obs_p = _patch_census(self._obs_without_a_vocabulary())
        with open_soma_p, get_obs_p:
            result = CensusTools().browse_celltypes(
                organism="human", tissue="liver", contains=None, top_n=200
            )

        assert result["n_cells_in_tissue"] == 0
        assert result.get("tissue_recognised") is None, (
            "a vocabulary that could not be read was reported as a verdict: "
            f"tissue_recognised={result.get('tissue_recognised')!r}"
        )
        guidance = result.get("guidance", "")
        assert "Census has no" not in guidance, guidance
        assert "CANNOT say" in guidance, guidance
        # It must still clear `contains`, which is the whole point of the
        # n_cells == 0 branch.
        assert "Broaden or revise the `contains` term" not in guidance

    def test_no_vocabulary_offers_no_list_to_pick_from(self):
        """An empty list must not be presented as a menu."""
        from agenticcre.tools.census_tools import CensusTools

        open_soma_p, get_obs_p = _patch_census(self._obs_without_a_vocabulary())
        with open_soma_p, get_obs_p:
            result = CensusTools().browse_celltypes(
                organism="human", tissue="liver", contains=None, top_n=200
            )

        assert result.get("valid_tissue_values") == []
        assert result.get("n_valid_tissue_values") == 0
        assert result.get("closest_tissue_values") == []
        assert "Re-issue this call with a tissue from" not in result.get("guidance", "")
