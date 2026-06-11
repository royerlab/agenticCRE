# tests/unit/test_master_report_pareto.py
from agenticcre.sdk.result import MasterReport, make_per_sequence_entry
from agenticcre.agent import AgenticCREAgent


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


def test_build_candidate_union_merges_streams():
    ml = type("ML", (), {})()
    ml.candidate_predictions = [{"sequence_id": "endo1", "sequence": "A"*200,
                                 "target_mean": 0.2, "background_mean": 0.2}]
    ml.ism_designs = [{"sequence_id": "ism_loggap", "sequence": "C"*200,
                       "target_mean": 7.0, "background_mean": 1.0, "objective": "log_gap"}]
    union = AgenticCREAgent._build_candidate_union(ml)
    sids = {u["seq_id"] for u in union}
    assert sids == {"endo1", "ism_loggap"}
    assert all("target_mean" in u and "background_mean" in u for u in union)
    assert next(u for u in union if u["seq_id"] == "endo1")["source"] == "endogenous"
    assert next(u for u in union if u["seq_id"] == "ism_loggap")["source"] == "ism"


def test_write_final_sequences_emits_fasta_and_csv(tmp_path):
    ranked = [
        {"seq_id": "ism_loggap", "sequence": "C"*200, "source": "ism", "objective": "log_gap",
         "target_mean": 7.0, "background_mean": 1.0, "simple_gap": 6.0, "log_gap": 1.9,
         "on_pareto_log": True, "on_pareto_simple": True, "below_floor": False},
        {"seq_id": "endo_low", "sequence": "A"*200, "source": "endogenous", "objective": None,
         "target_mean": 0.2, "background_mean": 0.2, "simple_gap": 0.0, "log_gap": 0.0,
         "on_pareto_log": False, "on_pareto_simple": False, "below_floor": True},
    ]
    AgenticCREAgent._write_final_sequences(
        tmp_path, ranked, [{"seq_id": "ism_loggap", "role": "max_log_gap"}])
    fasta = (tmp_path / "final_sequences.fasta").read_text()
    assert fasta.count(">") == 2 and "C"*200 in fasta and "pick=max_log_gap" in fasta
    csv_txt = (tmp_path / "ranked_candidates.csv").read_text()
    assert "ism_loggap" in csv_txt and "pick_role" in csv_txt and "below_floor" in csv_txt


def test_build_candidate_union_prefers_interp_per_sequence():
    class I: pass
    interp = I(); interp.per_sequence = [
        {"sequence_id":"ism_log","source":"ism","target_mean":7.0,"background_mean":1.0,"sequence":"C"*200,"objective_mode":"log_gap"},
        {"sequence_id":"endo1","source":"endogenous","target_mean":0.2,"background_mean":0.2,"sequence":"A"*200},
    ]
    union = AgenticCREAgent._build_candidate_union(None, interp)
    ids = {u["seq_id"] for u in union}
    assert ids == {"ism_log","endo1"}
    assert all("target_mean" in u for u in union)
    assert next(u for u in union if u["seq_id"]=="ism_log")["objective"] == "log_gap"


def test_build_candidate_union_ml_fallback_best_keys():
    class M: pass
    ml = M(); ml.candidate_predictions = []
    ml.ism_designs = [{"sequence_id":"ism_simple","best_target_mean":6.0,"best_background_mean":0.5,"final_sequence":"G"*200,"objective":"simple"}]
    union = AgenticCREAgent._build_candidate_union(ml, None)
    assert len(union)==1 and union[0]["target_mean"]==6.0 and union[0]["seq_id"]=="ism_simple"


def test_candidate_sequence_from_dict_tolerates_v2_schema():
    from agenticcre.sdk.result import CandidateSequence
    c = CandidateSequence.from_dict({"sequence":"A"*200,"anchor_gene":"pax2a","candidate_type":"atac_peak"})
    assert c.source == "atac_peak" and c.gene == "pax2a"
