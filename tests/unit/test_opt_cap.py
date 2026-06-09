import importlib, re
from pathlib import Path
from agenticcre.sdk.tools._opt_cap import clamp_opt_iterations

def test_clamp_passthrough_when_unset(monkeypatch):
    monkeypatch.delenv("AGENTICCRE_MAX_OPT_ITERS", raising=False)
    assert clamp_opt_iterations(100) == 100
    assert clamp_opt_iterations(250) == 250

def test_clamp_applies_ceiling(monkeypatch):
    monkeypatch.setenv("AGENTICCRE_MAX_OPT_ITERS", "100")
    assert clamp_opt_iterations(250) == 100
    assert clamp_opt_iterations(30) == 30      # below ceiling untouched

def test_all_optimizers_wire_the_clamp():
    # guard: every optimizer entry point applies the clamp to max_iterations.
    base = Path(__file__).resolve().parents[2] / "src/agenticcre/sdk/tools"
    for fname in ("decima_tools.py", "multi_init_tools.py",
                  "similarity_optimize_tools.py", "mammalian_tools.py"):
        src = (base / fname).read_text()
        assert "clamp_opt_iterations(max_iterations)" in src, fname
