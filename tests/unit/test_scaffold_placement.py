"""Placement tests for the promoter-anchored scaffold (Tasks 3, 4).

The pure helper `assemble_scaffolded_window` is GPU-free. The instance-scaffold
wiring test needs a one-hot encoder. Where gReLU is absent it gets the
`tests.grelu_stub` stand-in, transcribed from gReLU and checked against it,
rather than being skipped.
"""
import pytest

from tests.grelu_stub import ensure_grelu

from agenticcre.tools.zebrafish_decima_tools import assemble_scaffolded_window

W, OFF = 1000, 400


def test_promoter_anchored_boundary_at_tss():
    ins, mask = assemble_scaffolded_window("N" * W, "A" * 200, "C" * 129, "G" * 300, OFF, W)
    # element+minP (329bp) ends exactly at the TSS; cargo starts at the TSS
    assert ins[OFF - 329:OFF] == "A" * 200 + "C" * 129
    assert ins[OFF:OFF + 300] == "G" * 300
    assert mask[OFF - 329] == 1 and mask[OFF + 299] == 1
    assert mask[OFF - 330] == 0 and mask[OFF + 300] == 0
    assert len(ins) == W


def test_enhancer_and_minp_occupy_distinct_regions():
    ins, _ = assemble_scaffolded_window("N" * W, "A" * 200, "C" * 129, "G" * 300, OFF, W)
    up = OFF - 329
    assert ins[up:up + 200] == "A" * 200          # enhancer (the mutable region)
    assert ins[up + 200:up + 329] == "C" * 129     # minP (fixed scaffold)


def test_legacy_when_no_minp():
    ins, mask = assemble_scaffolded_window("N" * W, "A" * 200, "", "T" * 300, OFF, W)
    assert ins[OFF:OFF + 500] == "A" * 200 + "T" * 300   # element+cargo at TSS (pre-2026-07)
    assert mask[OFF] == 1 and mask[OFF + 499] == 1 and mask[OFF - 1] == 0
    assert len(ins) == W


def test_upstream_overflow_raises():
    with pytest.raises(ValueError):
        assemble_scaffolded_window("N" * W, "A" * 200, "C" * 300, "G" * 10, 400, W)  # 500 > 400


def test_downstream_overflow_raises():
    # element(50)+minP(20) upstream => loc=30; combined=30..1000 exceeds the 200bp window
    with pytest.raises(ValueError):
        assemble_scaffolded_window("N" * 200, "A" * 50, "C" * 20, "G" * 900, 100, 200)


def test_predict_activity_uses_instance_scaffold(monkeypatch):
    """Optimizers call self.predict_activity() with no scaffold arg → the instance
    scaffold must be applied by default, and only the enhancer is the element."""
    ensure_grelu()  # real gReLU where installed, else the stand-in
    import torch
    from agenticcre.tools import zebrafish_decima_tools as z

    tools = z.ZebrafishDecimaTools(checkpoint_dir="x", window_size=1000, tss_offset=500)
    tools.full_sequence = "A" * 1000
    tools.minimal_promoter_seq = "C" * 129
    monkeypatch.setattr(tools, "_load_model", lambda: None)

    class _StubModel:
        def forward(self, t):
            return torch.zeros((1, 1))

    tools.model = _StubModel()

    captured = {}
    real = z.assemble_scaffolded_window

    def spy(full, elem, mp, cargo, off, w):
        captured["mp"], captured["elem"] = mp, elem
        return real(full, elem, mp, cargo, off, w)

    monkeypatch.setattr(z, "assemble_scaffolded_window", spy)
    tools.predict_activity("A" * 50, cargo_seq="G" * 100)  # no minimal_promoter_seq arg
    assert captured["mp"] == "C" * 129   # instance scaffold applied by default
    assert captured["elem"] == "A" * 50  # only the enhancer is the element
