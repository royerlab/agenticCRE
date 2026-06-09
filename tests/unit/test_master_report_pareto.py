# tests/unit/test_master_report_pareto.py
from agenticcre.sdk.result import MasterReport, make_per_sequence_entry


def test_per_sequence_entry_has_profile_fields():
    e = make_per_sequence_entry(
        sequence_id="ism_log_gap_seedR", source="ism",
        target_mean=7.0, background_mean=1.0,
        motifs=[], tfs=["pax2a"], off_target_celltypes=["telencephalon"],
    )
    assert e["source"] == "ism"
    assert e["target_mean"] == 7.0
    assert e["log_gap"] > 0
    assert e["off_target_flag"] is True
    assert e["sequence_id"] == "ism_log_gap_seedR"


def test_master_report_roundtrips_pareto_fields():
    m = MasterReport(
        user_goal="MHB demo",
        pareto_front=[{"seq_id": "ism_loggap", "on_pareto_log": True}],
        ranked_candidates=[{"seq_id": "ism_loggap", "log_gap": 1.9}],
        final_picks=[{"seq_id": "ism_loggap", "why": "Pareto-optimal, high T"}],
    )
    d = m.to_dict()
    assert d["pareto_front"][0]["seq_id"] == "ism_loggap"
    m2 = MasterReport.from_dict(d)
    assert m2.final_picks[0]["why"].startswith("Pareto")
    assert m2.ranked_candidates[0]["log_gap"] == 1.9
