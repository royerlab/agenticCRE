# tests/unit/test_pareto_tools.py
from agenticcre.sdk.tools.pareto_tools import rank_pareto, mhb_grammar_score

def test_rank_pareto_marks_front_and_picks():
    pop = [
        {"seq_id": "endo_low",  "sequence": "A"*200, "target_mean": 0.2, "background_mean": 0.2, "source": "endogenous"},
        {"seq_id": "ism_loggap","sequence": "C"*200, "target_mean": 7.0, "background_mean": 1.0, "source": "ism", "objective": "log_gap"},
        {"seq_id": "ism_simple","sequence": "G"*200, "target_mean": 6.0, "background_mean": 0.5, "source": "ism", "objective": "simple"},
        {"seq_id": "ism_target","sequence": "T"*200, "target_mean": 8.0, "background_mean": 5.0, "source": "ism", "objective": "target_only"},
    ]
    res = rank_pareto(pop, target_floor=0.5)
    ids = {r["seq_id"]: r for r in res["ranked"]}
    assert ids["endo_low"]["below_floor"] is True          # T<0.5 gated out of ranking
    assert ids["ism_target"]["on_pareto_log"] is True       # highest activity is on a front
    assert res["picks"]["max_activity"] == "ism_target"
    assert "simple_gap" in ids["ism_loggap"] and "log_gap" in ids["ism_loggap"]

def test_mhb_grammar_score_signs():
    hits = [{"tf_name": "PAX2"}, {"tf_name": "HOXA1"}, {"tf_name": "SOX2"}]
    s = mhb_grammar_score(hits)
    assert s["mhb_score"] == 3.0 - 2.0 + 1.0  # PAX +3, HOX -2, SOX +1
    assert s["n_positive"] == 2 and s["n_anti"] == 1
