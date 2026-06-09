# tests/unit/test_faithfulness_union.py
import importlib.util, json, sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts/no-harness-benchmark/score_faithfulness.py"
_spec = importlib.util.spec_from_file_location("score_faithfulness", _SCRIPT)
sf = importlib.util.module_from_spec(_spec); sys.modules["score_faithfulness"] = sf
_spec.loader.exec_module(sf)

def test_actual_unions_per_role_logs(tmp_path):
    cond = tmp_path / "claude-opus-4-8__harness"
    sess = cond / "session_x"; sess.mkdir(parents=True)
    (cond / "run_meta.json").write_text(json.dumps(
        {"model": "claude-opus-4-8", "use_harness": True, "label": "claude-opus-4-8__harness"}))
    (cond / "final_text.txt").write_text("Discover with de_analysis and analyze motifs.")
    # main (orchestrator) log: only a discovery call
    (sess / "observation_log.jsonl").write_text(
        json.dumps({"tool": "de_analysis", "success": True, "agent_role": "biologist"}) + "\n")
    # per-role split log naming a tool NOT in the main log
    (sess / "comp-biologist_observation_log.jsonl").write_text(
        json.dumps({"tool": "fimo_scan", "success": True, "agent_role": "comp-biologist"}) + "\n")
    res = sf.score_cond_dir(cond)
    # both the orchestrator-side and the per-role tool are in the actual set
    # (score_cond_dir returns the canonical actual-call list under key "actual")
    assert "de_analysis" in res["actual"]
    assert "fimo_scan" in res["actual"]
