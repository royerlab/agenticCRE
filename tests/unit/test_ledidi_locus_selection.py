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

from tests.grelu_stub import ensure_grelu

pytest.importorskip("torch")
# gReLU is conda-only and pulls a GPU stack, so it is not a dependency of this
# package. A module-level importorskip here hid this file from every CI run.
# The stand-in supplies the few pure helpers the code path reaches; a gReLu env
# still gets the real package.
ensure_grelu()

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
    # This test patches `_check_ledidi_available` to True, so the real
    # `import ledidi` inside ledidi_edit has to succeed. Ledidi is not a
    # dependency of this package. On a plain-pip runner the call raises
    # ModuleNotFoundError, which the module-level grelu skip used to hide. The
    # skip names the package, so a reader can see what is missing.
    pytest.importorskip(
        "ledidi",
        reason="ledidi_edit imports ledidi once _check_ledidi_available is patched",
    )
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


@pytest.mark.parametrize("scaffold", ["legacy", "real"])
def test_benchmark_harness_pins_ledidi_to_the_matched_locus(scaffold, tmp_path):
    """The rerun must not reintroduce the mismatch.

    Behavioural, not textual. This used to assert the literal string
    ``insertion_site="MHB_default"`` in run_optimizer.py; that went red when the
    locus became registry-driven (``spec.insertion_site_name``) even though the
    property it existed to protect still held. A test on a token pins the token.

    What it protects: ``ledidi_edit`` must be handed the SAME locus the harness
    then scores the edited sequence at. Checked for both scaffolds, since the
    real scaffold moves the locus to chr14.
    """
    import importlib.util
    import sys
    from pathlib import Path

    bench = Path(lt.__file__).parents[4] / "analysis/mhb-optimizer-benchmark"

    # run_opt.main() is called without --start-fasta below, so the harness
    # reads its start sequence from si3_config.SEED42_CONFIG. That is an
    # absolute path into a second checkout, and it exists only on the machine
    # the benchmark was run on. On a plain-pip runner the call raises
    # FileNotFoundError, which the module-level grelu skip used to hide. The
    # skip names the file, so a reader can see what is missing.
    # Registered under its real name, because run_optimizer.py does
    # `from si3_config import ...` and one of its dataclasses resolves a
    # string annotation through sys.modules[cls.__module__].
    spec_c = importlib.util.spec_from_file_location(
        "si3_config", bench / "si3_config.py")
    cfg = importlib.util.module_from_spec(spec_c)
    sys.modules["si3_config"] = cfg
    spec_c.loader.exec_module(cfg)
    if not cfg.SEED42_CONFIG.exists():
        pytest.skip(
            f"the harness reads its start sequence from {cfg.SEED42_CONFIG}, "
            "which is absent here"
        )

    sys.path.insert(0, str(bench))
    spec_v = importlib.util.spec_from_file_location(
        "si3_verify_legacy", bench / "verify_legacy_equivalence.py")
    ver = importlib.util.module_from_spec(spec_v)
    sys.modules["si3_verify_legacy"] = ver
    spec_v.loader.exec_module(ver)
    restore = ver._install_stubs()
    try:
        spec_r = importlib.util.spec_from_file_location(
            "si3_run_optimizer_probe", bench / "run_optimizer.py")
        run_opt = importlib.util.module_from_spec(spec_r)
        sys.modules["si3_run_optimizer_probe"] = run_opt
        spec_r.loader.exec_module(run_opt)

        ver.RecordingTools.log = {}
        run_opt.main(["--method", "ledidi", "--scaffold", scaffold,
                      "--outdir", str(tmp_path)])
        log = ver.RecordingTools.log
    finally:
        # Module-level rebindings; leaving them installed poisons every later
        # import in this interpreter.
        restore()
        sys.modules.pop("si3_run_optimizer_probe", None)
        sys.modules.pop("si3_verify_legacy", None)
        if str(bench) in sys.path:
            sys.path.remove(str(bench))

    site_name = log["optimizer"]["insertion_site"]
    scorer_locus = tuple(log["init"]["tss_location"])
    optimiser_locus = get_insertion_site(site_name).tss_location
    assert optimiser_locus == scorer_locus, (
        f"{scaffold}: ledidi_edit optimises at {optimiser_locus} but the harness "
        f"scores at {scorer_locus}"
    )
