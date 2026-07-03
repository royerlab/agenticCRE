"""Registry-level tests for the realistic reporter scaffold (Tasks 1, 2, 5).

Covers the mouse beta-globin minimal promoter, the Scaffold builder, and the
default flip to pIGLET14a + mNeonGreen. GPU-free.
"""
import pytest

from agenticcre.construct.registry import (
    ConstructRegistry,
    build_scaffold,
    get_fp_sequence,
    get_insertion_site,
    _get_registry,
)

LEADER = "GGAGCGCCAGCTGGAGGTGCAGGTGCAGCA"


# --- Task 1: minimal-promoter registry ---

def test_beta_globin_min_loads():
    reg = ConstructRegistry()
    mp = reg.get_minimal_promoter("beta_globin_min")
    assert mp.length == 129
    assert "TATATAAAG" in mp.sequence  # TATA box present
    assert "beta_globin_min" in reg.list_minimal_promoters()


# --- Task 2: Scaffold builder + defaults ---

def test_default_scaffold_is_promoter_anchored():
    s = build_scaffold()
    assert not s.is_legacy
    assert len(s.minimal_promoter_seq) == 129
    mng = get_fp_sequence("mNeonGreen")
    polya = _get_registry().get_utr("SV40_polyA").sequence
    # transcript body = leader + mNeonGreen + SV40 polyA
    assert s.transcript_body == LEADER + mng + polya


def test_legacy_scaffold_is_bare_ebfp():
    s = build_scaffold(legacy=True)
    assert s.is_legacy
    assert s.minimal_promoter_seq == ""
    assert s.transcript_body == get_fp_sequence("EBFP")


def test_scaffold_no_promoter_keeps_modern_fp():
    s = build_scaffold(minimal_promoter=None)
    assert s.is_legacy  # no promoter => legacy placement
    assert s.minimal_promoter_seq == ""


# --- Task 5: default insertion site flipped to pIGLET14a ---

def test_registry_default_site_is_piglet14a():
    assert _get_registry().get_default_insertion_site_name() == "pIGLET14a"
    assert get_insertion_site("pIGLET14a").tss_location == ("14", 32826253)


def test_get_tools_instance_defaults_to_piglet14a(monkeypatch):
    """decima_optimize(insertion_site=None) must anchor at pIGLET14a, not chr4."""
    pytest.importorskip("torch")
    from agenticcre.sdk.tools import decima_tools as dt

    dt.reset_tools_instance()
    captured = {}

    class _FakeTools:
        def __init__(self, checkpoint_dir=None, genome=None, tss_location=None, device=None, **kw):
            captured["tss"] = tss_location
            self.chrom, self.tss_start = tss_location

    monkeypatch.setattr(
        "agenticcre.tools.zebrafish_decima_tools.ZebrafishDecimaTools", _FakeTools
    )
    monkeypatch.setattr(dt.paths, "resolve", lambda k: "/tmp/fake_ckpt")
    dt.get_tools_instance(insertion_site=None, device="cpu")
    assert captured["tss"] == ("14", 32826253)
    dt.reset_tools_instance()
