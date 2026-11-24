"""Unit tests for the marker-panel crosswalk in ``motif_validate_tools``.

Regression guard for D15: the curated marker tables spoke a vocabulary
disjoint from the oracles, so the exact labels the Decima panels and CZ
CELLxGENE Census hand back returned an error, agents hand-guessed a
substitute panel, and ``validate_motifs`` shaped that failure exactly like a
completed validation.

The nine labels in ``ORACLE_LABELS`` are the ones observed in CRE-DesignBench
run3 (``results/run4-triage/defect_register.json``: 11 register events over 9
runs).

Two things this file deliberately does NOT claim.

1. It is not a coverage proof. After the fix, 100 of the 154 unique
   ``zebrafish_anatomy_ontology_class_fine`` labels in
   ``data/decima_all_tasks.csv`` still return a miss. The crosswalk is an alias
   table sized for the register plus its immediate neighbours, not full
   coverage.
2. Three tests here pass on the unpatched module and are therefore NOT
   evidence for the fix. They are marked with ``# NOT EVIDENCE`` at the point
   of definition: ``TestHumanTier::test_panel_present[muscle]``,
   ``TestTableHygiene::test_no_two_keys_share_a_normalized_form[human]`` and
   ``TestBackwardCompatibility::test_validate_motifs_success_keys``. Do not
   count them when quoting a red/green delta.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

import pytest

from agenticcre.sdk.tools.motif_validate_tools import (
    KNOWN_MARKERS,
    compare_to_literature,
    get_known_markers,
    validate_motifs,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DECIMA_TASKS_CSV = _REPO_ROOT / "data" / "decima_all_tasks.csv"


def _norm(name: str) -> str:
    """Local copy of the label comparison form. Keeps this module importable
    against any version of the tool, so the assertions carry the failure."""
    return re.sub(r"[^a-z0-9]+", " ", str(name).lower()).strip()


# (requested label, species) exactly as the run3 traces passed them.
ORACLE_LABELS = [
    ("hatching gland cell", "zebrafish"),   # armA_C3
    ("spinal cord neural tube", "zebrafish"),  # armA_C3, armA_L4
    ("cardiac muscle cell", "zebrafish"),   # armA_F3, armA_P3
    ("adaxial_cell", "zebrafish"),          # armA_P2
    ("blood island", "zebrafish"),          # armA_P4
    ("primitive erythroid", "zebrafish"),   # armA_P4
    ("intestine", "zebrafish"),             # armA_Z2
    ("pronephros", "zebrafish"),            # armA_Z4
    ("type B pancreatic cell", "human"),    # armA_X1
]


class TestOracleVocabularyResolves:
    """Every label an oracle can hand back must reach a curated panel."""

    @pytest.mark.parametrize("label,species", ORACLE_LABELS)
    def test_label_resolves_to_a_panel(self, label, species):
        result = get_known_markers(label, species)

        assert "error" not in result, (
            f"{species} label {label!r} still returns an error: "
            f"{result.get('error')}"
        )
        assert result["ok"] is True
        assert result["markers"], f"empty marker panel for {label!r}"
        assert result["panel_celltype"] in KNOWN_MARKERS[result["species"]]

    @pytest.mark.parametrize("label,species", ORACLE_LABELS)
    def test_substitution_is_declared(self, label, species):
        """A panel that is not the requested population says so."""
        result = get_known_markers(label, species)

        assert result["requested_celltype"] == label
        assert result["panel_scope"] in {
            "exact", "broader", "narrower", "related", "uncertain",
        }
        if _norm(result["panel_celltype"]) != _norm(label):
            assert "warning" in result, (
                f"{label!r} was answered by panel "
                f"{result['panel_celltype']!r} with no warning"
            )
            assert result["panel_celltype"] in result["warning"]


class TestKnownPanelSubstitutions:
    """The panels the run3 agents hand-guessed are now declared, with scope."""

    @pytest.mark.parametrize(
        "label,species,panel,scope",
        [
            ("cardiac muscle cell", "zebrafish", "heart", "broader"),
            ("intestine", "zebrafish", "endoderm", "broader"),
            ("blood island", "zebrafish", "blood_progenitors", "broader"),
            ("primitive erythroid", "zebrafish", "blood_progenitors", "broader"),
            ("adaxial_cell", "zebrafish", "myotome", "broader"),
            ("hatching gland cell", "zebrafish", "hatching_gland", "exact"),
            ("spinal cord neural tube", "zebrafish", "neural_tube", "exact"),
            ("type B pancreatic cell", "human", "pancreatic beta cell", "exact"),
        ],
    )
    def test_panel_and_scope(self, label, species, panel, scope):
        result = get_known_markers(label, species)
        assert result["panel_celltype"] == panel
        assert result["panel_scope"] == scope


class TestHumanTier:
    """The human tier covered exactly one cell type ('muscle').

    'pancreatic beta cell' closes the one human hole the run3 defect register
    names (type B pancreatic cell, armA_X1 idx 80). 'cardiomyocyte' and
    'hepatocyte' cover CRE-DesignBench items X3 (human cardiomyocytes) and X4
    (human hepatocytes), which never reached this tool in run3 and so never
    entered the register. X2 and X5 stay uncovered.
    """

    # NOT EVIDENCE for the fix in the [muscle] case: that panel already
    # existed, so the [muscle] parametrization passes on the unpatched module.
    @pytest.mark.parametrize(
        "panel", ["muscle", "pancreatic beta cell", "cardiomyocyte", "hepatocyte"]
    )
    def test_panel_present(self, panel):
        assert panel in KNOWN_MARKERS["human"]

    def test_cardiac_label_does_not_land_on_skeletal_muscle(self):
        """'cardiac muscle cell' must not resolve to the skeletal 'muscle' panel."""
        result = get_known_markers("cardiac muscle cell", "human")
        assert result["panel_celltype"] == "cardiomyocyte"
        assert "MYOD1" not in result["markers"]


class TestFailedValidationIsNotShapedLikeSuccess:
    """A miss must not return N per-motif stubs under ``validated_motifs``.

    Note the honesty lives INSIDE the payload. ``analysis_server.py`` only
    ``json.dumps`` the payload, so the MCP tool call is still recorded with
    ``ok=true`` at the envelope level; the agent has to read ``ok`` in the
    payload.
    """

    MOTIFS = [
        {"tf_name": "GATA1", "tf_family": "GATA"},
        {"tf_name": "TAL1", "tf_family": "bHLH"},
        {"tf_name": "KLF1", "tf_family": "KLF"},
    ]

    def test_unresolvable_label_returns_no_rows(self):
        result = validate_motifs(
            motifs=self.MOTIFS,
            target_celltype="Kupffer cell of the swim bladder",
            species="zebrafish",
            query_zfin=False,
        )
        assert result["ok"] is False
        assert "error" in result
        assert result["validated_motifs"] == []
        assert result["n_motifs_submitted"] == len(self.MOTIFS)

    def test_resolved_label_reports_the_panel_it_used(self):
        result = validate_motifs(
            motifs=self.MOTIFS,
            target_celltype="blood island",
            species="zebrafish",
            query_zfin=False,
        )
        assert result["ok"] is True
        assert result["panel_celltype"] == "blood_progenitors"
        assert result["panel_scope"] == "broader"
        assert "panel_warning" in result
        for motif in result["validated_motifs"]:
            assert motif["marker_for"] == ["blood_progenitors"]
        assert "blood_progenitors" in result["summary"]


class TestFuzzyMatchesAreFlaggedUncertain:
    """The old code matched by bare substring and said nothing about it."""

    def test_substring_match_is_flagged(self):
        """'notochord' used to be substituted for 'notochord cell' silently."""
        result = get_known_markers("notochord cell", "zebrafish")
        assert result["panel_celltype"] == "notochord"
        assert result["resolved_via"] == "substring"
        assert result["panel_scope"] == "uncertain"

    def test_substring_fallback_still_resolves_but_is_uncertain(self):
        """'retina' used to be substituted for 'retinal cone cell' silently."""
        result = get_known_markers("retinal cone cell", "zebrafish")
        assert result["panel_celltype"] == "retina"
        assert result["panel_scope"] == "uncertain"
        assert "warning" in result

    def test_miss_lists_the_nearest_panels(self):
        result = get_known_markers("Kupffer cell of the swim bladder", "zebrafish")
        assert result["ok"] is False
        assert isinstance(result["nearest_celltypes"], list)


class TestTableHygiene:
    """The duplicated 'optic_cup'/'optic cup' pair was drift, not coverage."""

    # NOT EVIDENCE for the fix in the [human] case: the human tier never held
    # a duplicate pair, so the [human] parametrization passes unpatched.
    @pytest.mark.parametrize("species", ["zebrafish", "human"])
    def test_no_two_keys_share_a_normalized_form(self, species):
        seen = {}
        for key in KNOWN_MARKERS[species]:
            norm = _norm(key)
            assert norm not in seen, (
                f"{species} keys {seen.get(norm)!r} and {key!r} both normalize "
                f"to {norm!r}"
            )
            seen[norm] = key

    # Added during the port to main. The alias tier in ``_resolve_celltype``
    # applies a row only when its panel key is still in the table, and falls
    # through to the substring tier otherwise. A rename or deletion on the
    # panel side therefore disarms the row in silence: the label keeps
    # resolving, to a panel nobody chose, under scope "uncertain". Assert the
    # rows can fire instead of trusting that they do.
    #
    # These three import the crosswalk inside the test, not at module scope,
    # so a version of the tool without it fails HERE with this message rather
    # than erroring at collection and taking the rest of the file with it.
    @pytest.mark.parametrize("species", ["zebrafish", "human"])
    def test_every_alias_row_points_at_a_panel_that_exists(self, species):
        from agenticcre.sdk.tools import motif_validate_tools as mv

        orphans = [
            (alias, panel)
            for alias, (panel, _scope) in mv.CELLTYPE_ALIASES[species].items()
            if panel not in KNOWN_MARKERS[species]
        ]
        assert orphans == [], (
            f"{species} alias rows naming a panel the table no longer holds: "
            f"{orphans}"
        )

    @pytest.mark.parametrize("species", ["zebrafish", "human"])
    def test_every_alias_row_declares_a_known_scope(self, species):
        from agenticcre.sdk.tools import motif_validate_tools as mv

        bad = [
            (alias, scope)
            for alias, (_panel, scope) in mv.CELLTYPE_ALIASES[species].items()
            if scope not in mv._SCOPE_NOTES
        ]
        assert bad == [], f"{species} alias rows with an undefined scope: {bad}"

    @pytest.mark.parametrize("species", ["zebrafish", "human"])
    def test_every_alias_row_is_reachable(self, species):
        """The panel-key tier runs before the alias tier, so a row whose
        alias normalizes to a panel key never fires and its declared scope
        never reaches the caller. That is the only shadowing this resolver
        admits: the substring tier runs last and cannot pre-empt a row."""
        from agenticcre.sdk.tools import motif_validate_tools as mv

        shadowed = []
        for alias, (panel, _scope) in mv.CELLTYPE_ALIASES[species].items():
            got, resolved_via, _scope_out = mv._resolve_celltype(alias, species)
            if resolved_via != "alias" and got != panel:
                shadowed.append((alias, panel, resolved_via, got))
        assert shadowed == [], (
            f"{species} alias rows that never fire (alias, declared panel, "
            f"tier that answered, panel it answered with): {shadowed}"
        )


class TestBackwardCompatibility:
    """Callers that already worked must keep working."""

    def test_exact_key_unchanged(self):
        result = get_known_markers("myotome", "zebrafish")
        assert result["celltype"] == "myotome"
        assert result["n_markers"] == len(KNOWN_MARKERS["zebrafish"]["myotome"]["markers"])
        assert result["resolved_via"] == "exact"

    def test_spaced_spelling_of_an_underscored_key(self):
        """scripts/design/design_eye_enhancer_v2.py passes 'optic cup'."""
        result = get_known_markers("optic cup", "zebrafish")
        assert result["panel_celltype"] == "optic_cup"
        assert "vsx2" in result["markers"]

    # NOT EVIDENCE for the fix: these four keys were already returned by the
    # unpatched success path, so this test passes both ways.
    def test_validate_motifs_success_keys(self):
        result = validate_motifs(
            motifs=[{"tf_name": "MyoD", "tf_family": "bHLH"}],
            target_celltype="myotome",
            species="zebrafish",
            query_zfin=False,
        )
        for key in ("validated_motifs", "unexpected_motifs", "missing_expected",
                    "validation_stats"):
            assert key in result

    def test_compare_to_literature_declares_the_panel(self):
        result = compare_to_literature("nkx2.5", "cardiac muscle cell", "zebrafish")
        assert result["is_known_marker"] is True
        assert result["panel_celltype"] == "heart"
        assert result["panel_scope"] == "broader"


# =============================================================================
# The five checks the D15 adjudication requires. Each is RED against the
# patch as originally submitted, which is the pre-state for this file's
# second half. "The existing suites still pass" is not evidence for any of
# them.
# =============================================================================

#: The zebrafish panel keys as they stood before the crosswalk patch, in
#: insertion order. Snapshot, so the pre-patch resolution rule below stays
#: executable after new panels are added to the live table.
_PREPATCH_ZEBRAFISH_KEYS = [
    "myotome", "neural_crest", "notochord", "neural_tube", "blood_progenitors",
    "heart", "endoderm", "epidermis", "lens_placode", "retina", "optic_cup",
    "optic cup", "eye", "somite", "presomitic_mesoderm", "tailbud", "hindbrain",
    "forebrain", "midbrain", "liver_progenitor", "pancreas_progenitor",
    "ionocyte", "pharyngeal_arch", "lateral_plate_mesoderm",
]


def _prepatch_resolve(label: str, keys=_PREPATCH_ZEBRAFISH_KEYS):
    """The resolution rule ``get_known_markers`` used before the crosswalk.

    Lowercase exact match against the raw key, then the FIRST bidirectional
    substring match in insertion order. Returns None on a miss.
    """
    lowered = label.lower()
    if lowered in keys:
        return lowered
    for key in keys:
        if lowered in key or key in lowered:
            return key
    return None


def _oracle_labels():
    """The 154 unique zebrafish oracle labels the Decima head table exposes."""
    with open(_DECIMA_TASKS_CSV) as handle:
        rows = list(csv.DictReader(handle))
    return sorted({row["zebrafish_anatomy_ontology_class_fine"] for row in rows})


class TestResolutionParityOverOracleVocabulary:
    """CHECK 1. Over the whole oracle vocabulary, the crosswalk may only turn
    misses into hits. It may not re-answer a label that already resolved.

    Red against the submitted patch on 'hindbrain neural tube' (hindbrain ->
    neural_tube) and 'mesoderm' (presomitic_mesoderm -> lateral_plate_mesoderm).
    Two separate causes, neither of them the token_overlap tier: the label
    normalizer turns the key 'neural_tube' into 'neural tube', which is a
    substring of 'hindbrain neural tube'; and the substring tier's tie-break
    became longest-matching-key instead of first-in-insertion-order.
    """

    #: The one licensed difference: the duplicate 'optic cup' key was deleted,
    #: so the label now resolves to its surviving twin 'optic_cup'.
    LICENSED_IDENTITIES = {"optic cup": ("optic cup", "optic_cup")}

    def test_vocabulary_size(self):
        assert len(_oracle_labels()) == 154

    def test_only_previously_missing_labels_change(self):
        differences = []
        for label in _oracle_labels():
            before = _prepatch_resolve(label)
            result = get_known_markers(label, "zebrafish")
            after = result.get("panel_celltype") if result.get("ok") else None

            if before is None:
                continue  # a miss becoming a hit is the point of the fix
            if before == after:
                continue
            if self.LICENSED_IDENTITIES.get(label) == (before, after):
                continue
            differences.append((label, before, after))

        assert differences == [], (
            "labels that already resolved now resolve to a different panel: "
            + "; ".join(f"{lab!r}: {b} -> {a}" for lab, b, a in differences)
        )

    def test_coverage_is_reported_honestly_not_claimed_complete(self):
        """Measured, not aspirational: most of the vocabulary still misses."""
        labels = _oracle_labels()
        misses = [
            lab for lab in labels
            if not get_known_markers(lab, "zebrafish").get("ok")
        ]
        assert len(misses) == 100, (
            f"expected 100 remaining misses over {len(labels)} labels, "
            f"got {len(misses)}"
        )


class TestPanelFlipsAreFixed:
    """CHECK 2. The two flipped labels, pinned by name.

    Both are real Zebrahub heads: 'hindbrain neural tube' at 19hpf, 'mesoderm'
    at 10hpf and 5dpf. Red against the submitted patch, which answered them
    with neural_tube and lateral_plate_mesoderm.
    """

    def test_hindbrain_neural_tube_keeps_the_hindbrain_panel(self):
        result = get_known_markers("hindbrain neural tube", "zebrafish")
        assert result["panel_celltype"] == "hindbrain"

    def test_mesoderm_keeps_the_presomitic_panel(self):
        result = get_known_markers("mesoderm", "zebrafish")
        assert result["panel_celltype"] == "presomitic_mesoderm"

    def test_lateral_mesoderm_is_covered_by_an_alias_not_a_fuzzy_tier(self):
        """The one label the deleted token_overlap tier bought, back as a row."""
        result = get_known_markers("lateral mesoderm", "zebrafish")
        assert result["panel_celltype"] == "lateral_plate_mesoderm"
        assert result["resolved_via"] == "alias"

    def test_token_overlap_tier_is_gone(self):
        for label in _oracle_labels():
            result = get_known_markers(label, "zebrafish")
            assert result.get("resolved_via") != "token_overlap", label


class TestScopeValuesAreCorrect:
    """CHECK 3. The scope field exists to report a substitution honestly, so a
    row that states the relationship backwards is worse than no row.

    Red against the submitted patch: 'myocardium' carried 'narrower' while the
    patch's own _SCOPE_NOTES defines the heart panel as the superset.
    """

    def test_myocardium_answered_by_heart_is_broader(self):
        result = get_known_markers("myocardium", "zebrafish")
        assert result["panel_celltype"] == "heart"
        assert result["panel_scope"] == "broader"

    def test_kidney_answered_by_pronephros_is_narrower(self):
        """The pronephros is the zebrafish embryonic kidney, not a neighbour."""
        result = get_known_markers("kidney", "zebrafish")
        assert result["panel_celltype"] == "pronephros"
        assert result["panel_scope"] == "narrower"

    def test_mouse_is_not_advertised_as_a_species_alias(self):
        """There is no mouse tier, so 'mus musculus' must not point at one."""
        result = get_known_markers("cardiomyocyte", "mus musculus")
        assert result["ok"] is False
        assert "mouse" not in result.get("available_species", [])


class TestGeneLookupParity:
    """CHECK 4. Blast radius outside this module, asserted without editing it.

    ``utils/gene_lookup.py`` builds its gene index from KNOWN_MARKERS as
    Source 1 (:60), which wins under first-writer-wins over the tissue-groups
    JSON (Source 2, :71). ``utils/explore.py:82-93`` feeds
    ``lookup_target_celltype`` straight into ``decima_filter_tasks``, so a
    changed value changes the auto-selected Decima head for a gene target with
    no explicit target_celltype.

    Pre-patch value for both symbols: 'kidney_cell'. The submitted patch
    claimed lhx1a and wt1a for the new pronephros panel, which would have moved
    both to 'pronephros' -- and the two heads do not share timepoints
    ('kidney cell' exists only at 10dpf, 'pronephros' at 16hpf and 19hpf), so
    the available design timepoints would have changed too. That reassignment
    is incidental to this defect, so both symbols were dropped from the panel.
    """

    def _fresh_lookup(self):
        """Rebuild the gene_lookup indices against the current table."""
        from agenticcre.utils import gene_lookup

        gene_lookup._GENE_TO_CELLTYPE = None
        gene_lookup._CELLTYPE_TO_MARKERS = None
        gene_lookup._CELLTYPE_TO_GROUP = None
        gene_lookup._build_indices()
        return gene_lookup

    def test_lhx1a_and_wt1a_still_resolve_to_kidney_cell(self):
        gene_lookup = self._fresh_lookup()
        assert gene_lookup.lookup_target_celltype("lhx1a") == "kidney_cell"
        assert gene_lookup.lookup_target_celltype("wt1a") == "kidney_cell"

    def test_new_pronephros_symbols_are_previously_unclaimed(self):
        gene_lookup = self._fresh_lookup()
        for symbol in ("wt1b", "osr1", "sim1a", "irx3b", "he1a", "he1b",
                       "ctslb", "hgg1", "hnf1bb"):
            assert gene_lookup.lookup_target_celltype(symbol) in {
                "pronephros", "hatching_gland",
            }, symbol

    def test_mutation_guard_putting_them_back_moves_the_lookup(self):
        """The parity assertion above must be able to fail.

        Add lhx1a and wt1a back to the pronephros panel and the lookup moves to
        'pronephros'. Without this, the parity test could pass by asserting a
        value nothing in the table produces.
        """
        gene_lookup = self._fresh_lookup()
        panel = KNOWN_MARKERS["zebrafish"]["pronephros"]
        original = list(panel["markers"])
        try:
            panel["markers"] = original + ["lhx1a", "wt1a"]
            mutated = self._fresh_lookup()
            assert mutated.lookup_target_celltype("lhx1a") == "pronephros"
            assert mutated.lookup_target_celltype("wt1a") == "pronephros"
        finally:
            panel["markers"] = original
            self._fresh_lookup()

        restored = self._fresh_lookup()
        assert restored.lookup_target_celltype("lhx1a") == "kidney_cell"


class TestScopeIsInTheNumbers:
    """CHECK 5. A broader panel must be numerically distinguishable from an
    exact one.

    Red against the submitted patch: relevance_score, known_marker,
    validation_rate and validation_stats were untouched by the substitution, so
    validating spi1b (a myeloid TF) against 'primitive erythroid' answered by
    the blood_progenitors panel returned relevance_score 1.0, known_marker True
    and validation_rate 1.0 -- byte-for-byte the shape of an exact-panel hit.

    Mechanism chosen: a marker credited through a non-exact panel scores
    ``_NON_EXACT_PANEL_RELEVANCE`` instead of 1.0, and every row and the stats
    block carry panel_scope.
    """

    MOTIFS = [{"tf_name": "spi1b", "tf_family": "ETS"}]

    def test_broader_panel_downgrades_relevance(self):
        broad = validate_motifs(
            motifs=self.MOTIFS,
            target_celltype="primitive erythroid",
            species="zebrafish",
            query_zfin=False,
        )
        assert broad["panel_celltype"] == "blood_progenitors"
        assert broad["panel_scope"] == "broader"
        row = broad["validated_motifs"][0]
        assert row["known_marker"] is True
        assert row["panel_scope"] == "broader"
        assert row["relevance_score"] < 1.0
        assert broad["validation_stats"]["panel_scope"] == "broader"

    def test_exact_panel_keeps_full_relevance(self):
        exact = validate_motifs(
            motifs=self.MOTIFS,
            target_celltype="blood_progenitors",
            species="zebrafish",
            query_zfin=False,
        )
        row = exact["validated_motifs"][0]
        assert row["relevance_score"] == 1.0
        assert row["panel_scope"] == "exact"
        assert exact["validation_stats"]["panel_scope"] == "exact"

    def test_the_two_results_differ_in_the_numbers(self):
        broad = validate_motifs(
            motifs=self.MOTIFS, target_celltype="primitive erythroid",
            species="zebrafish", query_zfin=False,
        )
        exact = validate_motifs(
            motifs=self.MOTIFS, target_celltype="blood_progenitors",
            species="zebrafish", query_zfin=False,
        )
        assert (
            broad["validated_motifs"][0]["relevance_score"]
            != exact["validated_motifs"][0]["relevance_score"]
        )
