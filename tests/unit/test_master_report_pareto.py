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


def test_ranked_exports_reconcile_supplied_seed_and_optimizer(tmp_path):
    import csv
    import json
    from agenticcre.sdk.result import InterpretationReport

    seed, winner = "ACGT", "AGGT"
    report = InterpretationReport(per_sequence=[
        make_per_sequence_entry("candidate_0", "endogenous", 1, 1, sequence=seed),
        make_per_sequence_entry("ism_0", "ism", 3, 1, sequence=winner),
    ])
    (tmp_path / "interpretation_report.json").write_text(report.to_json())
    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
    agent._hooks.session_dir = tmp_path
    agent._result.tool_calls.append({
        "tool_name": "mcp__optimization__ledidi_optimize",
        "tool_input": {"start_sequence": seed},
        "tool_output": [{"text": json.dumps({"best_sequence": winner})}],
    })
    master = agent._assemble_master_report(f"Use this starting sequence: {seed}.")
    by_id = {row["seq_id"]: row for row in master.ranked_candidates}
    assert by_id["candidate_0"]["source"] == "user_supplied"
    assert by_id["ledidi_0"]["source"] == "ledidi"
    assert by_id["ledidi_0"]["reported_seq_id"] == "ism_0"
    assert by_id["ledidi_0"]["sequence"] == winner
    assert {pick["seq_id"] for pick in master.final_picks} == {"ledidi_0"}
    fasta = (tmp_path / "final_sequences.fasta").read_text()
    assert ">candidate_0 source=user_supplied" in fasta
    assert ">ledidi_0 source=ledidi" in fasta
    with (tmp_path / "ranked_candidates.csv").open() as handle:
        assert {r["seq_id"]: r["source"] for r in csv.DictReader(handle)} == {
            "candidate_0": "user_supplied", "ledidi_0": "ledidi",
        }
    assert json.loads((tmp_path / "interpretation_report.json").read_text()) == report.to_dict()


def test_provenance_requires_unambiguous_successful_tool_evidence():
    from agenticcre.sdk.sequence_evidence import reconcile_candidate_sources

    base = {"tool_input": {"start_sequence": "ACGT"}, "tool_output": {"best_sequence": "AGGT"}}
    rows = [{"seq_id": "ism_0", "sequence": "AGGT", "source": "ism"},
            {"seq_id": "seed", "sequence": "ACGT", "source": "endogenous"}]
    ledidi = dict(base, tool_name="ledidi_optimize")
    reconcile_candidate_sources(rows, [dict(ledidi, is_error=True)], "Seed ACGT")
    assert [(r["seq_id"], r["source"]) for r in rows] == [("ism_0", "ism"), ("seed", "endogenous")]
    # Two optimizers returned the same sequence. The seed is a substring of
    # the user's longer sequence, which cannot establish its supplied origin.
    reconcile_candidate_sources(rows, [ledidi, dict(base, tool_name="decima_optimize")], "Seed AACGTA")
    assert [(r["seq_id"], r["source"]) for r in rows] == [("ism_0", "ism"), ("seed", "endogenous")]


def test_reconciled_sources_preserve_reserved_candidate_ids():
    from agenticcre.sdk.sequence_evidence import reconcile_candidate_sources

    rows = [{"seq_id": "ism_0", "sequence": "AGGT", "source": "ism"},
            {"seq_id": "ledidi_0", "sequence": "TTTT", "source": "ledidi"}]
    call = {"tool_name": "ledidi_optimize", "tool_output": {"best_sequence": "AGGT"}}
    reconcile_candidate_sources(rows, [call], "")
    assert [(r["seq_id"], r["source"]) for r in rows] == [("ism_0", "ledidi"), ("ledidi_0", "ledidi")]
    assert all("reported_seq_id" not in r for r in rows)
