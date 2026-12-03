"""Compatibility tests for role-report schema drift in master assembly."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agenticcre.agent import AgenticCREAgent
from agenticcre.sdk.result import BiologistReport


@pytest.mark.parametrize("source", ["annotated_cre", "encode_screen", "ncbi_rfe"])
def test_annotated_candidate_retains_locus_evidence(source: str) -> None:
    provider = "encode_screen" if source == "annotated_cre" else source
    data = {
        "organism": "mouse", "celltype": "test", "timepoint": "unspecified",
        "de_genes": [], "marker_genes_consulted": ["GeneA"],
        "candidates": [{
            "gene": "GeneA", "source": source, "sequence": "ACGT",
            "assembly": "mm10" if provider == "encode_screen" else "GRCm39",
            "coords": "chr1:8-11", "cre_id": "element-1",
            "coordinate_convention": "1-based inclusive",
            "provenance": {"annotation_provider": provider} if source == "annotated_cre" else {},
        }],
    }
    normalized = AgenticCREAgent._coerce_biologist_report_data(data)
    report = BiologistReport.from_dict(normalized)
    assert report.de_genes == []
    assert "GeneA" in report.notes
    candidate = report.to_dict()["candidates"][0]
    assert candidate["source"] == "annotated_cre"
    assert candidate["provenance"] == {
        "annotation_provider": provider, "assembly": data["candidates"][0]["assembly"],
        "cre_id": "element-1", "coordinate_convention": "1-based inclusive",
    }


def test_registry_check_and_user_input_survive_master_assembly(tmp_path: Path) -> None:
    seed = {"sequence": "ACGT", "length": 4, "provenance": "user_supplied_deterministic_seed"}
    checks = {
        "checks": [{"tool": "list_celltypes", "found": True},
                   {"tool": "filter_tasks", "found": False}],
        "exact_target_timepoint_exists": True,
    }
    original = {
        "organism": "zebrafish", "target_celltype": "target", "timepoint": "stage",
        "candidates": [seed], "de_genes": [], "atac_available": False,
        "notes": "Checked the target registry.", "no_genome_wide_discovery": True,
        "registry_verification": checks,
    }
    role_path = tmp_path / "biologist_report.json"
    role_path.write_text(json.dumps(original))
    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
    agent._hooks.session_dir = tmp_path

    master = agent._assemble_master_report("Check supplied input")

    assert master is not None
    assert "biologist" not in master.audit_json["missing_reports"]
    report = json.loads((tmp_path / "master_report.json").read_text())["biologist"]
    assert report["candidates"] == []
    assert report["supplied_inputs"] == [seed]
    assert report["registry_verification"] == checks
    assert report["no_genome_wide_discovery"] is True
    assert report["notes"] == original["notes"]
    assert BiologistReport.from_dict(report).to_dict() == report
    assert json.loads(role_path.read_text()) == original


def test_textual_provenance_on_an_annotated_locus_preserves_anchor_requirement() -> None:
    row = {"provenance": "unspecified origin", "sequence": "ACGT"}
    data = {"candidates": [row]}
    with pytest.raises(ValueError, match="explicit source"):
        AgenticCREAgent._coerce_biologist_report_data(data)

    row.update(source="annotated_cre", provenance="user_supplied_citation")
    with pytest.raises(ValueError, match="no anchor gene"):
        BiologistReport.from_dict(AgenticCREAgent._coerce_biologist_report_data(data))

    row["gene"] = "GeneA"
    report = BiologistReport.from_dict(AgenticCREAgent._coerce_biologist_report_data(data))
    assert report.supplied_inputs == []
    assert report.candidates[0].source == "annotated_cre"
    assert report.candidates[0].provenance == {"description": "user_supplied_citation"}


def test_master_report_assembly_coerces_live_agent_report_aliases(tmp_path: Path) -> None:
    """Rich live-run report JSON should assemble instead of being marked missing.

    Regression coverage for the 2026-05-30 three-prompt code review:
    - biologist candidates used source_gene / marker_gene, not strict gene
    - ML reports used objective_used + de_novo_ism, not objective_function + ism_designs
    - interpretation per_sequence could be a dict keyed by sequence id
    """
    (tmp_path / "biologist_report.json").write_text(json.dumps({
        "organism": "zebrafish",
        "target_celltype": "midbrain hindbrain boundary",
        "timepoint": "16hpf",
        "de_genes": ["en2b", "pax2a"],
        "atac_available": True,
        "notes": ["live report used source_gene alias"],
        "candidates": [
            {
                "candidate_id": "mhb_cand_01",
                "source_gene": "en2b",
                "source": "atac_peak",
                "genomic_coordinates": "chr2:100-300",
                "sequence": "ACGT" * 50,
                "provenance": {"rank_score": 0.9},
            },
            {
                "candidate_id": "mhb_cand_02",
                "marker_gene": "pax2a",
                "source": "tss_proximal",
                "genomic_coords": "chr7:500-700",
                "sequence": None,
            },
        ],
    }))
    (tmp_path / "ml_prediction_report.json").write_text(json.dumps({
        "model_used": "daniodecima",
        "objective_used": "log_gap",
        "candidate_predictions": [],
        "de_novo_ism": {
            "seed_source": "random_seed",
            "seed": 42,
            "final_sequence": "TGCA" * 50,
            "optimizer_internal_best_score_log_gap_eps_0p1": 0.21,
            "trajectory_csv": "ism.csv",
            "n_rounds_completed": 25,
        },
        "disclosure_text": "bounded run",
    }))
    (tmp_path / "interpretation_report.json").write_text(json.dumps({
        "per_sequence": {
            "ism_final_seed42": {"motifs": [], "off_target_flag": True},
        },
        "naturalness_per_sequence": {"ism_final_seed42": 0.923},
        "has_blocking_issues": True,
        "blocking_issues": [{"type": "off_target", "severity": "HIGH"}],
        "summary_notes": "blocked",
    }))

    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
    agent._hooks.session_dir = tmp_path  # type: ignore[attr-defined]

    master = agent._assemble_master_report("Design MHB")

    assert master is not None
    assert master.biologist is not None
    assert master.ml is not None
    assert master.interpretation is not None
    assert master.audit_json["missing_reports"] == []
    assert master.biologist.candidates[0].gene == "en2b"
    assert master.biologist.candidates[1].gene == "pax2a"
    assert master.ml.objective_function == "log_gap"
    assert len(master.ml.ism_designs) == 1
    assert master.ml.ism_designs[0]["final_sequence"] == "TGCA" * 50
    assert master.interpretation.per_sequence[0]["sequence_id"] == "ism_final_seed42"
    assert (tmp_path / "master_report.json").exists()
    assert (tmp_path / "master_report.md").exists()
