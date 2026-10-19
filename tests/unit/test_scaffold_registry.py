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

LEADER = "GCAAAC"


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


def test_decima_optimize_default_applies_scaffold(monkeypatch):
    """decima_optimize default path sets the beta-globin minP + transcript-body cargo
    on the tools instance; legacy_scaffold=True reverts to bare EBFP, no promoter."""
    import numpy as np
    import pandas as pd
    from agenticcre.sdk.tools import decima_tools as dt
    from agenticcre.construct import build_scaffold
    from agenticcre.construct.registry import get_minimal_promoter

    class _FakeTools:
        def __init__(self):
            self.minimal_promoter_seq = ""
            self.cap = {}

        def predict_activity(self, element_sequence, cargo_seq="", **kw):
            self.cap["mp_at_call"] = self.minimal_promoter_seq
            self.cap["cargo"] = cargo_seq
            return np.zeros(5)

        def filter_celltypes(self, ct, tp):
            return pd.DataFrame(), pd.DataFrame()  # empty target => early return

        def resolve_targets(self, ct, tp="16hpf"):
            # Zero resolved targets => decima_optimize returns early, which is
            # what this test wants: it asserts on the scaffold applied before
            # resolution, not on the optimization itself.
            requested = [ct] if isinstance(ct, str) else list(ct)
            return {
                "target_groups": {},
                "target_indices": [],
                "background_indices": [],
                "requested": requested,
                "resolved": [],
                "unresolved": requested,
                "n_requested": len(requested),
                "n_resolved": 0,
                "timepoint": tp,
                "available_celltypes": [],
            }

    fake = _FakeTools()
    monkeypatch.setattr(dt, "get_tools_instance", lambda **kw: fake)

    dt.decima_optimize(target_celltype="notochord", start_sequence="A" * 200)
    assert fake.cap["mp_at_call"] == get_minimal_promoter("beta_globin_min").sequence
    assert fake.cap["cargo"] == build_scaffold().transcript_body

    fake.cap.clear()
    dt.decima_optimize(target_celltype="notochord", start_sequence="A" * 200, legacy_scaffold=True)
    assert fake.cap["mp_at_call"] == ""
    assert fake.cap["cargo"] == dt.EBFP_CARGO_SEQ


def test_decima_predict_default_applies_scaffold_per_call(monkeypatch):
    """decima_predict passes the scaffold per-call (immune to singleton leakage) and
    models the same default construct as decima_optimize."""
    import numpy as np
    from agenticcre.sdk.tools import decima_tools as dt
    from agenticcre.construct.registry import get_minimal_promoter

    class _FakeTools:
        def __init__(self):
            self.minimal_promoter_seq = ""
            self.cap = {}

        def predict_activity(self, element_sequence, cargo_seq="", minimal_promoter_seq=None, **kw):
            self.cap["mp"] = minimal_promoter_seq
            return np.zeros(5)

    fake = _FakeTools()
    monkeypatch.setattr(dt, "get_tools_instance", lambda **kw: fake)

    dt.decima_predict("A" * 200)
    assert fake.cap["mp"] == get_minimal_promoter("beta_globin_min").sequence

    fake.cap.clear()
    dt.decima_predict("A" * 200, legacy_scaffold=True)
    assert fake.cap["mp"] == ""


@pytest.mark.parametrize("kwargs,mp_bp,cargo_bp,implicit", [
    ({}, 129, 852, False),
    ({"cargo_seq": ""}, 0, 0, True),
    ({"cargo_seq": "ACGT"}, 0, 4, True),
    ({"cargo_seq": "", "fp_name": "mNeonGreen"}, 0, 711, True),
    ({"legacy_scaffold": True}, 0, 717, False),
    ({"legacy_scaffold": True, "cargo_seq": ""}, 0, 0, False),
])
def test_resolved_scaffold_is_auditable_for_predict_and_optimize(monkeypatch, kwargs, mp_bp, cargo_bp, implicit):
    import contextlib
    import hashlib
    import numpy as np
    from agenticcre.sdk.tools import decima_tools as dt

    class Fake:
        minimal_promoter_seq = ""
        def predict_activity(self, element_sequence, cargo_seq, minimal_promoter_seq=None):
            self.cargo = cargo_seq
            self.mp = self.minimal_promoter_seq if minimal_promoter_seq is None else minimal_promoter_seq
            return np.array([2., 1.])
        def resolve_targets(self, *args):
            return dict(n_resolved=1, requested=["notochord"], resolved=["notochord"], unresolved=[],
                        target_indices=[0], background_indices=[1], target_groups={"notochord": [0]})
        def _compute_objective(self, *args, **kwargs):
            return (1., 2., 1.)
        def optimize_sequence(self, **kwargs):
            return dict(best_sequence="A"*200, best_score=1., num_iterations=1,
                        target_mean=2., background_mean=1.)
    fake = Fake()
    monkeypatch.setattr(dt, "get_tools_instance", lambda **kw: fake)
    for call in [lambda: dt.decima_predict("A"*200, return_full=True, **kwargs),
                 lambda: dt.decima_optimize("notochord", start_sequence="A"*200, verbose=False, **kwargs)]:
        with pytest.warns(UserWarning, match="minimal promoter was dropped") if implicit else contextlib.nullcontext():
            result = call()
        assert result["minimal_promoter_bp"] == mp_bp == len(fake.mp)
        assert result["cargo_bp"] == cargo_bp == len(fake.cargo)
        assert result["cargo_sha256"] == hashlib.sha256(fake.cargo.encode()).hexdigest()
        assert result["legacy_scaffold"] == (mp_bp == 0)
        assert bool(result["scaffold_warning"]) == implicit
        assert result["insertion_site"] == "pIGLET14a"
        assert result["tss_validation_status"] == "unvalidated_modeling_assumption"


def test_old_leader_remains_reproducible_and_default_sentinel_preserved(monkeypatch):
    import numpy as np
    from agenticcre.sdk.tools import decima_tools as dt
    assert len(build_scaffold(leader="GGAGCGCCAGCTGGAGGTGCAGGTGCAGCA").transcript_body) == 876
    class Fake:
        def predict_activity(self, **kwargs):
            return np.zeros(2)
    monkeypatch.setattr(dt, "get_tools_instance", lambda **kw: Fake())
    result = dt.decima_predict("A"*200, cargo_seq=dt.EBFP_CARGO_SEQ, insertion_site="MHB_default")
    assert result["scaffold"] == "realistic"
    assert result["insertion_site"] == "MHB_default"
    with pytest.raises(ValueError, match="Cannot specify both"):
        dt.decima_predict("A"*200, fp_name="mNeonGreen")


def test_genbank_verifier_rejects_wrong_spacer(tmp_path):
    import importlib.util
    from pathlib import Path
    from Bio import SeqIO
    from Bio.Seq import Seq
    from Bio.SeqRecord import SeqRecord
    script = Path(__file__).resolve().parents[2] / "scripts/constructs/verify_reporter_maps.py"
    spec = importlib.util.spec_from_file_location("verify_reporter_maps", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    scaffold = build_scaffold()
    path = tmp_path / "reporter.gb"
    def write(spacer):
        record = SeqRecord(Seq("ACGT" + scaffold.minimal_promoter_seq + spacer + scaffold.fp.sequence), id="fixture")
        record.annotations["molecule_type"] = "DNA"
        SeqIO.write(record, path, "genbank")
    write("GCAAAC")
    row = module.verify_maps(tmp_path)[0]
    assert (row["minp_start_1based"], row["minp_end_1based"], row["fp_start_1based"]) == (5, 133, 140)
    write("GGAGCGCCAGCTGGAGGTGCAGGTGCAGCA")
    with pytest.raises(ValueError, match="minP-to-FP spacer"):
        module.verify_maps(tmp_path)


@pytest.fixture(autouse=True)
def _pin_zebrahub_checkpoint(monkeypatch):
    """Pin the CONFIGURED checkpoint so a stage default exists at all.

    These tests need A checkpoint, not a particular one. Without one,
    `default_stage()` returns None and every call below raises
    StageCheckpointUndeterminedError, which is the PR #436 guard working
    correctly on a request that never said which checkpoint it meant. CI
    configures no checkpoint, so this file passed only on a machine that
    happened to have one. Zebrahub is the vocabulary this file's stage
    literals are written in.
    """
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_CHECKPOINT", "zebrahub")
