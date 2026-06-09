# tests/unit/test_master_report_pareto.py
from agenticcre.sdk.result import make_per_sequence_entry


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
