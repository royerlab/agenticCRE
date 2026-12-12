import importlib, re
from pathlib import Path
from agenticcre.sdk.tools._opt_cap import clamp_opt_iterations, clamp_opt_inits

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
    ledidi = (base / "ledidi_tools.py").read_text()
    assert ledidi.count("max_iter = clamp_opt_iterations(max_iter)") == 2
    assert "n_restarts = clamp_opt_inits(n_restarts)" in ledidi

def test_inits_passthrough_when_unset(monkeypatch):
    monkeypatch.delenv("AGENTICCRE_MAX_OPT_INITS", raising=False)
    assert clamp_opt_inits(15) == 15
    assert clamp_opt_inits(1) == 1

def test_inits_applies_ceiling(monkeypatch):
    monkeypatch.setenv("AGENTICCRE_MAX_OPT_INITS", "3")
    assert clamp_opt_inits(15) == 3
    assert clamp_opt_inits(2) == 2             # below ceiling untouched

def test_inits_independent_of_iters(monkeypatch):
    # the two ceilings are independent: capping seeds must not require the
    # iters env, and vice versa.
    monkeypatch.delenv("AGENTICCRE_MAX_OPT_ITERS", raising=False)
    monkeypatch.setenv("AGENTICCRE_MAX_OPT_INITS", "3")
    assert clamp_opt_inits(15) == 3
    assert clamp_opt_iterations(250) == 250

def test_multi_init_wires_the_inits_clamp():
    # guard: the only inline multi-seed optimizer slices its seed list by the
    # clamp (prevents the unbounded #seeds x iters cost that timed out a scheduler job).
    base = Path(__file__).resolve().parents[2] / "src/agenticcre/sdk/tools"
    src = (base / "multi_init_tools.py").read_text()
    assert "clamp_opt_inits(len(start_sequences))" in src
    assert "start_sequences = start_sequences[:_kept]" in src

def test_decima_optimize_seeds_wires_the_inits_clamp():
    # guard: decima_optimize_seeds (the tool the harness ai-ml-scientist actually
    # uses for multi-seed full design — NOT multi_init_optimize) must also cap its
    # seed count. In full_exec3 it ran 6 uncapped seeds -> 6-way GPU contention
    # -> ~15.7 min/round -> harness arm timed out before synthesis.
    base = Path(__file__).resolve().parents[2] / "src/agenticcre/mcp"
    src = (base / "optimization_server.py").read_text()
    assert "clamp_opt_inits" in src, "import missing"
    assert "clamp_opt_inits(len(seeds))" in src
    assert "seeds = seeds[:_kept]" in src
