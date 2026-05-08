"""
Integration tests for the role-based workflow master-report assembly (PR-F).

Per ``docs/design/role-based-agent-refactor-DECISIONS.md`` (D-4, D-5),
the orchestrator's terminal step reads three sub-agent reports from
``${SESSION_DIR}/{biologist|ml_prediction|interpretation}_report.json``,
applies the revise loop (max 2 rounds on
``InterpretationReport.has_blocking_issues``), and assembles a
``MasterReport`` persisted to ``session_dir/master_report.json``.

These tests exercise the assembly logic end-to-end by writing pre-
fabricated JSON role reports to a temp directory and invoking
``AgenticCREAgent._assemble_master_report()`` directly. Sub-agents
are NOT spawned — the SDK is mocked at the role-report-on-disk
boundary, mirroring the pattern used in
``tests/integration/test_sdk_full_workflow.py``.

Four scenarios:

1. Happy path (no blocking issues) — all three reports present;
   ``revise_history`` is empty.
2. One revise round — interpretation snapshot
   (``interpretation_report.round_1.json``) on disk plus a clean
   final interpretation report. ``revise_history`` has one entry
   citing the snapshot's ``blocking_issues``.
3. Cap at 2 rounds — both round_1 and round_2 snapshots present;
   ``revise_history`` has exactly 2 entries even if the final
   report still has blocking issues.
4. Graceful degradation when biologist_report.json is missing —
   master report still assembles; ``audit_json["missing_reports"]``
   flags the gap.
"""

import json
from pathlib import Path

import pytest

from agenticcre.agent import AgenticCREAgent
from agenticcre.hooks import FileLoggingHooks
from agenticcre.sdk.result import (
    BiologistReport,
    CandidateSequence,
    InterpretationReport,
    MasterReport,
    MLPredictionReport,
)


# ---------------------------------------------------------------------------
# Fixtures — pre-fabricated role reports
# ---------------------------------------------------------------------------


def _make_biologist_report() -> BiologistReport:
    """A minimal valid BiologistReport (10 candidates per D-8 lower bound)."""
    candidates = [
        CandidateSequence(
            sequence="ACGT" * 50,
            source="atac_peak",
            gene=f"gene_{i}",
            coords=f"chr1:{1000 + i * 100}-{1100 + i * 100}",
            provenance={
                "atlas": "zebrahub",
                "de_rank": i + 1,
                "de_rank_norm": 1.0 - (i / 10.0),
                "literature_hits": 2,
                "literature_support_norm": 0.5,
                "atac_peak_summit": 1050 + i * 100,
                "atac_fold_enrichment": 3.0,
                "atac_strength_norm": 0.6,
                "rank_score": 0.7,
                "literature_citations": ["PMID:12345"],
            },
        )
        for i in range(10)
    ]
    return BiologistReport(
        organism="zebrafish",
        celltype="MHB",
        timepoint="16hpf",
        de_genes=["pax2a", "en2a", "her5"],
        atac_available=True,
        candidates=candidates,
        notes="all 10 candidates from ATAC peaks",
    )


def _make_ml_report(objective: str = "log_gap", n_ism: int = 3) -> MLPredictionReport:
    return MLPredictionReport(
        model_used="decima",
        objective_function=objective,
        candidate_predictions=[
            {
                "candidate_index": i,
                "target_mean": 0.5,
                "background_mean": 0.1,
                "log_gap": 1.6,
                "top_off_targets": [("hindbrain", 0.3)],
            }
            for i in range(3)
        ],
        ism_designs=[
            {
                "seed_source": "random_seed",
                "seed_index_or_id": 42 + i,
                "final_sequence": "ACGT" * 50,
                "final_score": 0.8 + 0.05 * i,
                "trajectory_csv": f"trajectory_seed{42+i}.csv",
                "n_rounds": 100,
            }
            for i in range(n_ism)
        ],
        notes="all 3 ISM runs converged",
    )


def _make_interp_report(has_blocking: bool = False) -> InterpretationReport:
    """An InterpretationReport with optional blocking-issues."""
    blocking_issues = []
    if has_blocking:
        blocking_issues = [
            {
                "type": "off_target",
                "sequence_id": "ism_run_0",
                "description": "hindbrain scores 78% of target",
                "severity": "HIGH",
            }
        ]
    return InterpretationReport(
        per_sequence=[
            {
                "sequence_id": "ism_run_0",
                "motifs": [{"tf_name": "PAX2", "p_value": 1e-5}],
                "tfs": ["PAX2", "EN1"],
                "tf_roles": [{"tf": "PAX2", "class": "celltype-specific"}],
                "off_target_flag": has_blocking,
                "off_target_celltypes": ["hindbrain"] if has_blocking else [],
            }
        ],
        naturalness_per_sequence={"ism_run_0": 0.65},
        has_blocking_issues=has_blocking,
        blocking_issues=blocking_issues,
        notes="HOCOMOCO v12 used; no JASPAR2024 hit at p<1e-4 for OTX2",
    )


def _seed_session_dir(
    log_dir: Path,
    session_id: str,
    biologist=None,
    ml=None,
    interp=None,
    interp_round_1=None,
    ml_round_1=None,
    interp_round_2=None,
    ml_round_2=None,
) -> Path:
    """Materialize a session dir with role reports + optional snapshots.

    Mirrors what ``FileLoggingHooks.start_session`` would do for the
    directory layout, plus writes the role-report JSON files where
    ``_read_role_reports`` expects them.
    """
    # Match FileLoggingHooks.start_session's naming:
    # session_dir = log_dir / f"session_{timestamp}_{session_id}"
    # but for tests we just use a fixed name — the helper resolves
    # session_dir from FileLoggingHooks.session_dir attribute, not
    # via timestamp matching.
    session_dir = log_dir / f"session_TEST_{session_id}"
    session_dir.mkdir(parents=True, exist_ok=True)

    if biologist is not None:
        (session_dir / "biologist_report.json").write_text(biologist.to_json())
    if ml is not None:
        (session_dir / "ml_prediction_report.json").write_text(ml.to_json())
    if interp is not None:
        (session_dir / "interpretation_report.json").write_text(
            interp.to_json()
        )
    if interp_round_1 is not None:
        (session_dir / "interpretation_report.round_1.json").write_text(
            interp_round_1.to_json()
        )
    if ml_round_1 is not None:
        (session_dir / "ml_prediction_report.round_1.json").write_text(
            ml_round_1.to_json()
        )
    if interp_round_2 is not None:
        (session_dir / "interpretation_report.round_2.json").write_text(
            interp_round_2.to_json()
        )
    if ml_round_2 is not None:
        (session_dir / "ml_prediction_report.round_2.json").write_text(
            ml_round_2.to_json()
        )
    return session_dir


def _make_agent_pointing_at_session(session_dir: Path) -> AgenticCREAgent:
    """Construct an AgenticCREAgent whose hooks.session_dir is the
    pre-seeded directory (skipping the timestamp generation in
    start_session that would create a fresh dir)."""
    agent = AgenticCREAgent(
        organism="zebrafish",
        log_dir=str(session_dir.parent),
        verbose=False,
    )
    # FileLoggingHooks.session_dir is what _session_dir() reads.
    assert isinstance(agent._hooks, FileLoggingHooks)
    agent._hooks.session_dir = session_dir
    agent._hooks.tool_calls_file = session_dir / "tool_calls.jsonl"
    agent._hooks.observation_log_file = session_dir / "observation_log.jsonl"
    return agent


# ---------------------------------------------------------------------------
# Scenario 1 — Happy path (no revise rounds)
# ---------------------------------------------------------------------------


class TestHappyPath:
    """No blocking issues — master report assembles with empty
    revise_history."""

    def test_master_report_persists_to_disk(self, tmp_path):
        biologist = _make_biologist_report()
        ml = _make_ml_report()
        interp = _make_interp_report(has_blocking=False)
        session_dir = _seed_session_dir(
            tmp_path,
            "happy",
            biologist=biologist,
            ml=ml,
            interp=interp,
        )
        agent = _make_agent_pointing_at_session(session_dir)

        master = agent._assemble_master_report(
            user_goal="Design MHB enhancer at 16hpf",
        )

        assert master is not None
        assert (session_dir / "master_report.json").exists()
        assert (session_dir / "master_report.md").exists()

    def test_master_report_revise_history_empty(self, tmp_path):
        biologist = _make_biologist_report()
        ml = _make_ml_report()
        interp = _make_interp_report(has_blocking=False)
        session_dir = _seed_session_dir(
            tmp_path, "happy_history",
            biologist=biologist, ml=ml, interp=interp,
        )
        agent = _make_agent_pointing_at_session(session_dir)

        master = agent._assemble_master_report(
            user_goal="Design MHB enhancer",
        )

        assert master is not None
        assert master.revise_history == []

    def test_master_report_populates_all_role_reports(self, tmp_path):
        biologist = _make_biologist_report()
        ml = _make_ml_report()
        interp = _make_interp_report(has_blocking=False)
        session_dir = _seed_session_dir(
            tmp_path, "happy_pop",
            biologist=biologist, ml=ml, interp=interp,
        )
        agent = _make_agent_pointing_at_session(session_dir)

        master = agent._assemble_master_report(user_goal="Goal")

        assert master.biologist is not None
        assert master.biologist.celltype == "MHB"
        assert len(master.biologist.candidates) == 10
        assert master.ml is not None
        assert master.ml.objective_function == "log_gap"
        assert len(master.ml.ism_designs) == 3
        assert master.interpretation is not None
        assert master.interpretation.has_blocking_issues is False

    def test_summary_markdown_non_empty(self, tmp_path):
        biologist = _make_biologist_report()
        ml = _make_ml_report()
        interp = _make_interp_report(has_blocking=False)
        session_dir = _seed_session_dir(
            tmp_path, "happy_sum",
            biologist=biologist, ml=ml, interp=interp,
        )
        agent = _make_agent_pointing_at_session(session_dir)

        master = agent._assemble_master_report(user_goal="Design X")
        assert master.summary_markdown
        # The deterministic fallback recap names the role agents.
        assert "Biologist" in master.summary_markdown
        assert "AI/ML scientist" in master.summary_markdown
        assert "Comp-biologist" in master.summary_markdown

    def test_clarifications_default_when_none(self, tmp_path):
        biologist = _make_biologist_report()
        ml = _make_ml_report()
        interp = _make_interp_report(has_blocking=False)
        session_dir = _seed_session_dir(
            tmp_path, "happy_clar",
            biologist=biologist, ml=ml, interp=interp,
        )
        agent = _make_agent_pointing_at_session(session_dir)

        master = agent._assemble_master_report(user_goal="Goal")
        # Per _default_clarifications(): organism, experiment,
        # specificity_tolerance, objective.
        assert master.clarifications["organism"] == "zebrafish"
        assert master.clarifications["objective"] == "log_gap"

    def test_get_master_report_accessor(self, tmp_path):
        biologist = _make_biologist_report()
        ml = _make_ml_report()
        interp = _make_interp_report(has_blocking=False)
        session_dir = _seed_session_dir(
            tmp_path, "happy_accessor",
            biologist=biologist, ml=ml, interp=interp,
        )
        agent = _make_agent_pointing_at_session(session_dir)

        # Before assembly: None.
        assert agent.get_master_report() is None

        agent._assemble_master_report(user_goal="Goal")

        # After assembly: the same object.
        assert agent.get_master_report() is not None
        assert isinstance(agent.get_master_report(), MasterReport)

    def test_master_report_attached_to_design_result(self, tmp_path):
        biologist = _make_biologist_report()
        ml = _make_ml_report()
        interp = _make_interp_report(has_blocking=False)
        session_dir = _seed_session_dir(
            tmp_path, "happy_dr",
            biologist=biologist, ml=ml, interp=interp,
        )
        agent = _make_agent_pointing_at_session(session_dir)

        result = agent.get_design_result(user_goal="Design X")

        assert result.master_report is not None
        assert isinstance(result.master_report, MasterReport)
