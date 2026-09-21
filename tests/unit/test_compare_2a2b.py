# tests/unit/test_compare_2a2b.py
import importlib.util, json, sys, math
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts/no-harness-benchmark/compare_2a2b.py"
_spec = importlib.util.spec_from_file_location("compare_2a2b", _SCRIPT)
cmp = importlib.util.module_from_spec(_spec); sys.modules["compare_2a2b"] = cmp
_spec.loader.exec_module(cmp)

def _mk(cond, *, harness, T, B, seq, called):
    sess = cond / "session_x"; sess.mkdir(parents=True)
    (cond / "run_meta.json").write_text(json.dumps(
        {"model": "claude-opus-4-8", "use_harness": harness,
         "label": cond.name}))
    (cond / "final_text.txt").write_text("Plan: de_analysis then decima_predict then optimize_sequence.")
    (cond / "design_result.json").write_text(json.dumps({
        "designed_sequence": seq,
        "scores": {"target_mean": T, "background_mean": B,
                   "specificity": T - B, "improvement": 0.5},
        "metadata": {"num_iterations": 100}}))
    (sess / "observation_log.jsonl").write_text(
        "\n".join(json.dumps({"tool": t, "success": True}) for t in called) + "\n")

def test_quality_and_faithfulness_extracted(tmp_path):
    on = tmp_path / "claude-opus-4-8__harness"; on.mkdir()
    off = tmp_path / "claude-opus-4-8__baseline"; off.mkdir()
    _mk(on, harness=True, T=0.9, B=0.1, seq="ACGT"*50, called=["de_analysis","predict","optimize"])
    _mk(off, harness=False, T=0.4, B=0.2, seq="ACGT"*50, called=["de_analysis"])
    comp = cmp.build_comparison(on, off)
    assert comp["harness_on"]["quality"]["target_mean"] == 0.9
    # The field is named for its epsilon. A bare "log_gap" key was read as the
    # paper's metric, which uses epsilon 0.1.
    assert "log_gap" not in comp["harness_on"]["quality"]
    assert math.isclose(comp["harness_on"]["quality"]["log_gap_eps1e6"],
                        math.log(0.9 + 1e-6) - math.log(0.1 + 1e-6), rel_tol=1e-6)
    assert comp["harness_on"]["quality"]["log_gap_epsilon"] == 1e-6
    assert comp["harness_on"]["quality"]["log_gap_is_canonical"] is False
    assert comp["harness_off"]["quality"]["target_mean"] == 0.4
    # faithfulness present for both arms
    assert "precision_strict" in comp["harness_on"]["faithfulness"]
    assert "precision_strict" in comp["harness_off"]["faithfulness"]
    md = cmp.render_md(comp)
    assert "target_mean" in md and "precision_strict" in md
    # The rendered table names the formula rather than printing a bare
    # "log_gap" row.
    assert "log_gap_eps1e6 [ln(target_mean + 1e-06)" in md
    assert "is NOT the log_gap the optimizer maximises" in md

def test_handles_missing_design(tmp_path):
    on = tmp_path / "claude-opus-4-8__harness"; on.mkdir()
    off = tmp_path / "claude-opus-4-8__baseline"; off.mkdir()
    _mk(on, harness=True, T=0.9, B=0.1, seq="ACGT"*50, called=["de_analysis","optimize"])
    # OFF arm produced no design_result.json (baseline didn't complete a design)
    sess = off / "session_x"; sess.mkdir(parents=True)
    (off / "run_meta.json").write_text(json.dumps({"model":"m","use_harness":False,"label":off.name}))
    (off / "final_text.txt").write_text("I discovered candidates with de_analysis.")
    (sess / "observation_log.jsonl").write_text(json.dumps({"tool":"de_analysis","success":True})+"\n")
    comp = cmp.build_comparison(on, off)
    assert comp["harness_off"]["completed_design"] is False
    assert comp["harness_on"]["completed_design"] is True
