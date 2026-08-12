"""``ledidi_edit`` must optimise at the locus it is scored at.

The benchmark harness scores Ledidi with its own directly-constructed
``ZebrafishDecimaTools`` pinned to the legacy chr4 MHB locus
(``run_optimizer.py:56-65``), while ``ledidi_edit`` obtained its tools from
``get_tools_instance()``. Since 0826546 (PR #218) that resolves to the registry
default, pIGLET14a on chr14. So the optimiser and the scorer sat on different
chromosomes:

    optimiser  get_tools_instance()          -> ('14', 32826253)
    scorer     _make_tools() in the harness  -> ('4',  29480218)

That is a property of the harness rather than of ``ledidi_tools``, and it did not
affect the retracted -0.0174 because the worktree that produced it still had the
old ``if insertion_site is not None`` guard. It would silently invalidate any
rerun on current main, so ``ledidi_edit`` now takes an explicit
``insertion_site``.
"""
from __future__ import annotations

import pytest

pytest.importorskip("torch")
pytest.importorskip("grelu")

from agenticcre.construct import get_insertion_site  # noqa: E402
from agenticcre.sdk.tools import ledidi_tools as lt  # noqa: E402


def test_ledidi_edit_accepts_an_insertion_site():
    import inspect

    params = inspect.signature(lt.ledidi_edit).parameters
    assert "insertion_site" in params
    assert params["insertion_site"].default is None, (
        "default must be None so the registry default still applies"
    )


def test_insertion_site_reaches_get_tools_instance(monkeypatch):
    """The requested site must be forwarded, not dropped."""
    seen = {}

    class _Stub:
        tss_offset = 163840
        window_size = 524288
        minimal_promoter_seq = ""
        model = None

        def _load_model(self):
            pass

        def filter_celltypes(self, **kw):
            import pandas as pd
            empty = pd.DataFrame({"cell_type": []}, index=pd.Index([], dtype=int))
            return empty, empty

    def fake_get_tools_instance(*args, **kwargs):
        seen.update(kwargs)
        return _Stub()

    monkeypatch.setattr(
        "agenticcre.sdk.tools.decima_tools.get_tools_instance",
        fake_get_tools_instance,
    )
    monkeypatch.setattr(lt, "_check_ledidi_available", lambda: True)

    # Returns the "no tasks" error dict before touching a model, which is all we
    # need: the forwarding happens first.
    result = lt.ledidi_edit(
        sequence="ACGT" * 50,
        target_celltype="midbrain hindbrain boundary",
        timepoint="16hpf",
        insertion_site="MHB_default",
        verbose=False,
    )
    assert "error" in result
    assert seen.get("insertion_site") == "MHB_default", (
        f"insertion_site was not forwarded; get_tools_instance saw {seen}"
    )


def test_mhb_default_is_the_legacy_chr4_locus():
    """Pins the name the benchmark rerun will use to the coordinates it means."""
    assert get_insertion_site("MHB_default").tss_location == ("4", 29480218)


def test_registry_default_is_a_different_locus():
    """Guards the premise: the two really do differ, so the mismatch was real."""
    from agenticcre.construct.registry import _get_registry

    default_name = _get_registry().get_default_insertion_site_name()
    assert default_name == "pIGLET14a"
    assert get_insertion_site(default_name).tss_location == ("14", 32826253)
    assert (get_insertion_site(default_name).tss_location
            != get_insertion_site("MHB_default").tss_location)


def test_benchmark_harness_pins_ledidi_to_the_matched_locus():
    """The rerun must not reintroduce the mismatch."""
    from pathlib import Path

    harness = Path(lt.__file__).parents[4] / (
        "analysis/mhb-optimizer-benchmark/run_optimizer.py")
    source = harness.read_text()
    pinned = ('insertion_site="MHB_default"' in source
              or "insertion_site='MHB_default'" in source)
    assert pinned, (
        "run_optimizer.py must pin ledidi_edit to the same locus it scores at"
    )
