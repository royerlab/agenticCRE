"""
Unit tests for the role-based agent refactor workflow schemas (PR-B).

Covers ``CandidateSequence``, ``BiologistReport``, ``MLPredictionReport``,
``InterpretationReport``, and ``MasterReport`` — the dataclasses defined
in ``src/agenticcre/sdk/result.py`` per the role-based-agent-refactor
DECISIONS doc (D-4, D-5, D-8 through D-14).

Each schema must round-trip cleanly through ``to_json()`` / ``from_json()``
for the disk-based I/O contract (D-5).
"""

from __future__ import annotations

import warnings

import pytest

from agenticcre.sdk.result import (
    BiologistReport,
    CandidateSequence,
    InterpretationReport,
    MasterReport,
    MLPredictionReport,
    RECOMMENDED_PROVENANCE_KEYS,
    validate_provenance,
)


# -----------------------------------------------------------------------------
# Builders / fixtures
# -----------------------------------------------------------------------------


def _full_provenance(
    *,
    de_rank: int = 1,
    de_rank_norm: float = 1.0,
    literature_hits: int = 187,
    literature_support_norm: float = 1.0,
    atac_peak_summit: int = 25_135_000,
    atac_fold_enrichment: float = 8.4,
    atac_strength_norm: float = 0.85,
    specificity_z_norm: float = 0.6,
    rank_score: float = 0.97,
) -> dict:
    """Build a provenance dict that has every recommended key (per D-12)."""
    return {
        "atlas": "zebrahub_multiome",
        "de_rank": de_rank,
        "de_rank_norm": de_rank_norm,
        "literature_hits": literature_hits,
        "literature_support_norm": literature_support_norm,
        "atac_peak_summit": atac_peak_summit,
        "atac_fold_enrichment": atac_fold_enrichment,
        "atac_strength_norm": atac_strength_norm,
        "specificity_z_norm": specificity_z_norm,
        "rank_score": rank_score,
        "literature_citations": ["PMID:12345678", "PMID:23456789"],
    }


def _make_candidate(
    gene: str = "pax2a",
    *,
    source: str = "atac_peak",
    coords: str = "chr16:25,134,500-25,135,500",
    sequence: str | None = None,
    provenance: dict | None = None,
) -> CandidateSequence:
    """Build a fully-populated CandidateSequence for tests."""
    return CandidateSequence(
        sequence=sequence or ("A" * 1000),
        source=source,  # type: ignore[arg-type]
        gene=gene,
        coords=coords,
        provenance=provenance if provenance is not None else _full_provenance(),
    )


def _make_biologist_candidates(n: int = 12) -> list[CandidateSequence]:
    """Build n valid endogenous candidates anchored on real MHB driver TFs."""
    anchor_genes = [
        "pax2a", "en2a", "fgf8a", "otx2", "gbx2", "lmx1b",
        "wnt1", "her5", "her11", "engrailed1", "dmbx1a", "pax5",
        "shha", "fzd9b", "sef", "spry4", "spry2", "bmp4",
        "wnt8b", "wnt10b",
    ]
    out = []
    for i in range(n):
        out.append(
            _make_candidate(
                gene=anchor_genes[i % len(anchor_genes)],
                coords=f"chr{(i % 25) + 1}:{1_000_000 + i * 10_000}-"
                f"{1_001_000 + i * 10_000}",
                provenance=_full_provenance(de_rank=i + 1),
            )
        )
    return out


# -----------------------------------------------------------------------------
# CandidateSequence — round-trip + provenance validator
# -----------------------------------------------------------------------------


class TestCandidateSequence:
    def test_round_trip(self):
        cand = _make_candidate(gene="otx2")
        restored = CandidateSequence.from_json(cand.to_json())
        assert restored == cand
        assert restored.gene == "otx2"
        assert restored.provenance["rank_score"] == pytest.approx(0.97)

    def test_literature_only_candidate_allows_none_gene(self):
        # source="literature" is the only case where gene may be None.
        cand = CandidateSequence(
            sequence="ACGT" * 250,
            source="literature",
            gene=None,
            coords=None,
            provenance={"atlas": "manual", "literature_citations": ["PMID:1"]},
        )
        restored = CandidateSequence.from_json(cand.to_json())
        assert restored == cand
        assert restored.gene is None


class TestProvenanceValidator:
    def test_empty_provenance_warns_about_all_recommended_keys(self):
        warnings_list = validate_provenance({})
        assert len(warnings_list) == len(RECOMMENDED_PROVENANCE_KEYS)
        for key in RECOMMENDED_PROVENANCE_KEYS:
            assert any(key in w for w in warnings_list)

    def test_full_provenance_has_no_warnings(self):
        assert validate_provenance(_full_provenance()) == []

    def test_partial_provenance_warns_only_for_missing(self):
        partial = {"atlas": "zebrahub_multiome", "de_rank": 1}
        warnings_list = validate_provenance(partial)
        assert len(warnings_list) == len(RECOMMENDED_PROVENANCE_KEYS) - 2
        assert not any("atlas" in w for w in warnings_list)
        assert not any("de_rank'" in w for w in warnings_list)

    def test_non_dict_provenance_returns_error_warning(self):
        warnings_list = validate_provenance("not-a-dict")  # type: ignore[arg-type]
        assert len(warnings_list) == 1
        assert "must be a dict" in warnings_list[0]


# -----------------------------------------------------------------------------
# BiologistReport — round-trip + count warning + endogenous-only enforcement
# -----------------------------------------------------------------------------


class TestBiologistReport:
    def test_round_trip_with_12_candidates(self):
        report = BiologistReport(
            organism="zebrafish",
            celltype="midbrain hindbrain boundary",
            timepoint="16hpf",
            de_genes=["pax2a", "en2a", "fgf8a", "otx2", "gbx2"],
            atac_available=True,
            candidates=_make_biologist_candidates(12),
            notes="ATAC was available so all candidates are peak-derived.",
        )
        restored = BiologistReport.from_json(report.to_json())
        assert restored == report
        assert restored.candidates[0].provenance["rank_score"] == pytest.approx(
            0.97
        )

    def test_too_few_candidates_warns(self):
        with pytest.warns(RuntimeWarning, match="produced 5 candidates"):
            BiologistReport(
                organism="zebrafish",
                celltype="MHB",
                timepoint="16hpf",
                de_genes=["pax2a"],
                atac_available=True,
                candidates=_make_biologist_candidates(5),
            )

    def test_too_many_candidates_warns(self):
        with pytest.warns(RuntimeWarning, match="produced 25 candidates"):
            BiologistReport(
                organism="zebrafish",
                celltype="MHB",
                timepoint="16hpf",
                de_genes=["pax2a"],
                atac_available=True,
                candidates=_make_biologist_candidates(25),
            )

    def test_in_range_candidates_no_warning(self):
        # 12 is within [10, 20]; no RuntimeWarning should fire.
        with warnings.catch_warnings():
            warnings.simplefilter("error", RuntimeWarning)
            report = BiologistReport(
                organism="zebrafish",
                celltype="MHB",
                timepoint="16hpf",
                de_genes=["pax2a"],
                atac_available=True,
                candidates=_make_biologist_candidates(12),
            )
        assert len(report.candidates) == 12

    def test_atac_peak_candidate_without_gene_raises(self):
        # D-14: source != "literature" requires a non-empty gene.
        bad_candidate = CandidateSequence(
            sequence="A" * 1000,
            source="atac_peak",
            gene=None,
            coords="chr1:1-1000",
            provenance={},
        )
        with pytest.raises(ValueError, match="anchor gene"):
            BiologistReport(
                organism="zebrafish",
                celltype="MHB",
                timepoint="16hpf",
                de_genes=["pax2a"],
                atac_available=True,
                candidates=_make_biologist_candidates(11) + [bad_candidate],
            )

    def test_tss_proximal_candidate_without_gene_raises(self):
        bad_candidate = CandidateSequence(
            sequence="A" * 1000,
            source="tss_proximal",
            gene="",  # empty string also forbidden
            coords=None,
            provenance={},
        )
        with pytest.raises(ValueError, match="anchor gene"):
            BiologistReport(
                organism="zebrafish",
                celltype="MHB",
                timepoint="16hpf",
                de_genes=["pax2a"],
                atac_available=False,
                candidates=_make_biologist_candidates(11) + [bad_candidate],
            )

    def test_literature_candidate_with_no_gene_is_allowed(self):
        # D-14 exception: literature-only candidates may have gene=None.
        lit_candidate = CandidateSequence(
            sequence="ACGT" * 250,
            source="literature",
            gene=None,
            coords=None,
            provenance={"atlas": "manual", "literature_citations": ["PMID:1"]},
        )
        candidates = _make_biologist_candidates(11) + [lit_candidate]
        report = BiologistReport(
            organism="zebrafish",
            celltype="MHB",
            timepoint="16hpf",
            de_genes=["pax2a"],
            atac_available=True,
            candidates=candidates,
        )
        assert report.candidates[-1].source == "literature"
        assert report.candidates[-1].gene is None


# -----------------------------------------------------------------------------
# MLPredictionReport — round-trip with realistic 3 predictions + 5 designs
# -----------------------------------------------------------------------------


def _make_candidate_predictions(n: int = 3) -> list[dict]:
    return [
        {
            "candidate_index": i,
            "target_mean": 1.5 + 0.2 * i,
            "background_mean": 0.3 + 0.05 * i,
            "log_gap": 1.6 - 0.1 * i,
            "top_off_targets": [
                ("forebrain_neuron", 0.4 + 0.05 * i),
                ("hindbrain_neuron", 0.35 + 0.04 * i),
            ],
        }
        for i in range(n)
    ]


def _make_ism_designs() -> list[dict]:
    """1–3 random-seed ISM runs per revised D-13 (2026-05-07).

    Strategy change: ISM no longer warm-starts from biologist's
    candidates. ML scientist runs 1–3 independent ISM runs from random
    200 bp seeds. ``seed_source`` is now uniformly ``"random_seed"``.
    """
    return [
        {
            "seed_source": "random_seed",
            "seed_index_or_id": f"rng_seed_{seed}",
            "final_sequence": "GT" * 100,
            "final_score": 1.4 + 0.05 * j,
            "trajectory_csv": f"/tmp/session/trajectory_random_{seed}.csv",
            "n_rounds": 100,
        }
        for j, seed in enumerate([42, 73, 137])
    ]


class TestMLPredictionReport:
    def test_round_trip_with_3_predictions_and_3_random_seed_designs(self):
        """Per revised D-13 (2026-05-07): N candidate predictions
        (forward-pass only) + 1–3 random-seed ISM runs (no warm-start
        coupling). Defaults to 3 ISM runs unless time budget says
        otherwise.
        """
        report = MLPredictionReport(
            model_used="daniodecima",
            objective_function="log_gap",
            candidate_predictions=_make_candidate_predictions(3),
            ism_designs=_make_ism_designs(),
            notes=(
                "All 3 random-seed ISM runs converged similarly; "
                "biologist's pax2a candidate had highest predicted "
                "log_gap (1.6) — comp-biologist should consider both "
                "the evaluated endogenous candidates AND the ISM-designed "
                "random-seed sequences."
            ),
        )
        restored = MLPredictionReport.from_json(report.to_json())
        assert restored.model_used == "daniodecima"
        assert restored.objective_function == "log_gap"
        assert len(restored.candidate_predictions) == 3
        assert len(restored.ism_designs) == 3

        # Tuples in top_off_targets become lists after JSON round-trip;
        # the structural data must still be intact.
        assert restored.candidate_predictions[0]["top_off_targets"][0] == [
            "forebrain_neuron",
            0.4,
        ]
        # All ISM designs must have seed_source="random_seed" per
        # revised D-13 — no warm-start coupling.
        seed_sources = {d["seed_source"] for d in restored.ism_designs}
        assert seed_sources == {"random_seed"}, (
            f"Expected only 'random_seed' seed_source per revised D-13; "
            f"got {seed_sources}"
        )

    def test_empty_report_round_trips(self):
        report = MLPredictionReport(
            model_used="decima",
            objective_function="similarity_weighted",
        )
        restored = MLPredictionReport.from_json(report.to_json())
        assert restored.candidate_predictions == []
        assert restored.ism_designs == []
        assert restored.notes == ""


# -----------------------------------------------------------------------------
# InterpretationReport — round-trip with blocking issues populated
# -----------------------------------------------------------------------------


def _make_per_sequence_entry(seq_id: str = "design_001") -> dict:
    return {
        "sequence_id": seq_id,
        "motifs": [
            {"motif_id": "PAX2", "start": 100, "end": 110, "p_value": 1e-5},
            {"motif_id": "EN1", "start": 200, "end": 210, "p_value": 1e-4},
        ],
        "tfs": ["PAX2", "EN1"],
        "tf_roles": [
            {"tf": "PAX2", "class": "celltype-specific"},
            {"tf": "EN1", "class": "celltype-specific"},
        ],
        "off_target_flag": True,
        "off_target_celltypes": ["forebrain_neuron"],
    }


class TestInterpretationReport:
    def test_round_trip_with_blocking_issues(self):
        report = InterpretationReport(
            per_sequence=[
                _make_per_sequence_entry("design_001"),
                _make_per_sequence_entry("design_002"),
            ],
            naturalness_per_sequence={
                "design_001": 0.82,
                "design_002": 0.65,
            },
            has_blocking_issues=True,
            blocking_issues=[
                {
                    "type": "off_target",
                    "sequence_id": "design_001",
                    "description": "Forebrain neuron activity exceeds 50% of MHB target.",
                    "severity": "HIGH",
                },
                {
                    "type": "naturalness",
                    "sequence_id": "design_002",
                    "description": "Polygraph naturalness 0.65 below 0.7 threshold.",
                    "severity": "MEDIUM",
                },
            ],
            notes="Revise advised: tighten specificity on design_001.",
        )
        restored = InterpretationReport.from_json(report.to_json())
        assert restored.has_blocking_issues is True
        assert len(restored.blocking_issues) == 2
        assert restored.blocking_issues[0]["severity"] == "HIGH"
        assert restored.naturalness_per_sequence["design_001"] == pytest.approx(
            0.82
        )
        assert len(restored.per_sequence) == 2
        assert restored.per_sequence[0]["tfs"] == ["PAX2", "EN1"]

    def test_clean_report_round_trips_with_no_issues(self):
        report = InterpretationReport(
            per_sequence=[_make_per_sequence_entry("design_001")],
            naturalness_per_sequence={"design_001": 0.91},
            has_blocking_issues=False,
            notes="All designs clean.",
        )
        restored = InterpretationReport.from_json(report.to_json())
        assert restored.has_blocking_issues is False
        assert restored.blocking_issues == []


# -----------------------------------------------------------------------------
# MasterReport — revise_history default + populated round-trip + version
# -----------------------------------------------------------------------------


class TestMasterReport:
    def test_revise_history_defaults_to_empty(self):
        report = MasterReport(user_goal="Design an MHB enhancer at 16hpf")
        assert report.revise_history == []
        assert report.master_report_schema_version == "1.1"  # bumped: pareto_front/ranked_candidates/final_picks

    def test_minimal_round_trip(self):
        report = MasterReport(
            user_goal="Design an MHB enhancer at 16hpf",
            clarifications={
                "organism": "zebrafish",
                "celltype": "MHB",
                "timepoint": "16hpf",
                "locus": "pIGLET14a",
            },
            summary_markdown="## Summary\nDesigned 3 sequences.",
            audit_json={"session_id": "abc123", "tool_calls": 14},
        )
        restored = MasterReport.from_json(report.to_json())
        assert restored == report

    def test_revise_history_with_2_entries_round_trips(self):
        revise_entries = [
            {
                "round": 1,
                "trigger_issues": ["off_target"],
                "delta_summary": (
                    "Added forebrain_neuron to background; rerun ISM."
                ),
            },
            {
                "round": 2,
                "trigger_issues": ["off_target", "naturalness"],
                "delta_summary": "Switched objective to log_gap with eps=0.01.",
            },
        ]
        report = MasterReport(
            user_goal="Design an MHB enhancer at 16hpf",
            revise_history=revise_entries,
        )
        restored = MasterReport.from_json(report.to_json())
        assert len(restored.revise_history) == 2
        assert restored.revise_history[0]["round"] == 1
        assert "off_target" in restored.revise_history[1]["trigger_issues"]
        assert (
            restored.revise_history[1]["delta_summary"]
            == "Switched objective to log_gap with eps=0.01."
        )

    def test_schema_version_explicit_value_round_trips(self):
        report = MasterReport(
            user_goal="x",
            master_report_schema_version="1.5",
        )
        restored = MasterReport.from_json(report.to_json())
        assert restored.master_report_schema_version == "1.5"


# -----------------------------------------------------------------------------
# Cross-schema integration — full MasterReport with all three sub-reports
# -----------------------------------------------------------------------------


class TestCrossSchemaIntegration:
    def test_full_master_report_round_trip(self):
        # Build a complete master report with one of each sub-report.
        biologist = BiologistReport(
            organism="zebrafish",
            celltype="midbrain hindbrain boundary",
            timepoint="16hpf",
            de_genes=["pax2a", "en2a", "fgf8a", "otx2", "gbx2"],
            atac_available=True,
            candidates=_make_biologist_candidates(12),
            notes="ATAC available; all candidates peak-derived.",
        )
        # Use list-of-lists (not tuples) for top_off_targets so dataclass
        # equality survives the JSON round-trip in the cross-schema test.
        # The standalone MLPredictionReport test already covers the
        # tuple → list coercion path.
        candidate_predictions = [
            {
                "candidate_index": i,
                "target_mean": 1.5 + 0.2 * i,
                "background_mean": 0.3 + 0.05 * i,
                "log_gap": 1.6 - 0.1 * i,
                "top_off_targets": [
                    ["forebrain_neuron", 0.4 + 0.05 * i],
                    ["hindbrain_neuron", 0.35 + 0.04 * i],
                ],
            }
            for i in range(3)
        ]
        ml = MLPredictionReport(
            model_used="daniodecima",
            objective_function="log_gap",
            candidate_predictions=candidate_predictions,
            ism_designs=_make_ism_designs(),
            notes="Top warm-start (idx=0) reached log_gap=1.9.",
        )
        interpretation = InterpretationReport(
            per_sequence=[
                _make_per_sequence_entry("design_001"),
                _make_per_sequence_entry("design_002"),
            ],
            naturalness_per_sequence={
                "design_001": 0.82,
                "design_002": 0.91,
            },
            has_blocking_issues=False,
            notes="Both designs pass QC.",
        )
        master = MasterReport(
            user_goal="Design an MHB enhancer at 16hpf",
            clarifications={
                "organism": "zebrafish",
                "celltype": "MHB",
                "timepoint": "16hpf",
                "locus": "pIGLET14a",
            },
            biologist=biologist,
            ml=ml,
            interpretation=interpretation,
            summary_markdown=(
                "## Summary\n2 final designs, both passing QC."
            ),
            audit_json={"n_tool_calls": 42, "wallclock_s": 1234.5},
        )

        # Round-trip end-to-end.
        restored = MasterReport.from_json(master.to_json())

        # Top-level fields.
        assert restored.user_goal == master.user_goal
        assert (
            restored.master_report_schema_version
            == master.master_report_schema_version
        )
        assert restored.audit_json["n_tool_calls"] == 42

        # Nested types reconstruct as the right classes.
        assert isinstance(restored.biologist, BiologistReport)
        assert isinstance(restored.ml, MLPredictionReport)
        assert isinstance(restored.interpretation, InterpretationReport)

        # Equality (revise_history default of [] is the same on both).
        assert restored == master

        # And nested CandidateSequence reconstructs as the typed class.
        assert all(
            isinstance(c, CandidateSequence)
            for c in restored.biologist.candidates
        )

    def test_master_report_with_revise_loop_full_round_trip(self):
        # Simulate a session that hit blocking issues twice.
        biologist = BiologistReport(
            organism="zebrafish",
            celltype="MHB",
            timepoint="16hpf",
            de_genes=["pax2a"],
            atac_available=True,
            candidates=_make_biologist_candidates(11),
        )
        interpretation = InterpretationReport(
            per_sequence=[_make_per_sequence_entry("design_001")],
            naturalness_per_sequence={"design_001": 0.71},
            has_blocking_issues=True,
            blocking_issues=[
                {
                    "type": "off_target",
                    "sequence_id": "design_001",
                    "description": "Forebrain off-target > 50% of target.",
                    "severity": "HIGH",
                },
            ],
        )
        master = MasterReport(
            user_goal="Design an MHB enhancer at 16hpf",
            biologist=biologist,
            ml=MLPredictionReport(
                model_used="daniodecima",
                objective_function="log_gap",
            ),
            interpretation=interpretation,
            revise_history=[
                {
                    "round": 1,
                    "trigger_issues": ["off_target"],
                    "delta_summary": (
                        "Added forebrain_neuron to background; rerun ISM."
                    ),
                },
            ],
        )
        restored = MasterReport.from_json(master.to_json())
        assert restored == master
        assert restored.interpretation.has_blocking_issues is True
        assert len(restored.revise_history) == 1
        assert restored.revise_history[0]["round"] == 1
