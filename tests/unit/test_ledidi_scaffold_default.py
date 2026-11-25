"""The scaffold ledidi uses when the caller names none.

Issue #517. ``ledidi_edit`` defaulted ``cargo_seq`` to ``''`` and
``minimal_promoter_seq`` to ``None``, which together select a bare element at
the TSS. ``ledidi_optimize`` took no scaffold arguments at all, so it could
only ever run that path.

A bare element is not a weaker reporter construct. On it the whole specificity
objective spans about 4e-04, the per-edit penalty costs more than any edit can
buy, and zero edits is the optimum. Measured on GPU job 38509573: the default
call returns the input unchanged with ``improvement 0.0``, and the same call
with the reporter cargo makes 84 edits with ``improvement 2.485``.

These tests pin the default to the registry scaffold and tie it to the one
``decima_optimize`` builds, so the two cannot drift apart again. They are pure
and need no GPU; the behavioural proof is the GPU run recorded in the PR.
"""
import inspect

import pytest

from agenticcre.sdk.tools.ledidi_tools import (
    _resolve_scaffold,
    ledidi_edit,
    ledidi_optimize,
)


# --------------------------------------------------------------------------
# The default
# --------------------------------------------------------------------------

def test_naming_neither_part_selects_the_registry_scaffold():
    cargo, minp, source = _resolve_scaffold(None, None)
    assert source == "default_scaffold"
    assert cargo, "the default must carry a cargo, not a bare element"
    assert minp, "the default must carry a minimal promoter"


def test_the_default_is_the_same_scaffold_decima_optimize_builds():
    """Two independent views of one quantity. If they disagree, one has drifted.

    decima_optimize calls build_scaffold() and takes transcript_body and
    minimal_promoter_seq off it. ledidi must land on the same construct, or a
    ledidi result and a decima result describe different molecules while
    carrying the same target and timepoint.
    """
    from agenticcre.construct import build_scaffold

    scaffold = build_scaffold()
    cargo, minp, _ = _resolve_scaffold(None, None)

    assert cargo == scaffold.transcript_body
    assert minp == scaffold.minimal_promoter_seq


def test_the_default_is_mneongreen_and_a_minimal_promoter_not_legacy_ebfp():
    """The registry default is the modern reporter, not the pre-2026-07 one.

    build_scaffold(legacy=True) reproduces the old bare-EBFP, no-promoter
    model. T and B are not comparable across the two, so defaulting to the
    legacy scaffold would silently put ledidi on a different axis from every
    other optimizer.
    """
    from agenticcre.construct import build_scaffold

    cargo, minp, _ = _resolve_scaffold(None, None)
    legacy = build_scaffold(legacy=True)

    assert cargo != legacy.transcript_body
    assert minp != (legacy.minimal_promoter_seq or "")

    modern = build_scaffold()
    assert modern.fp.name == "mNeonGreen"
    assert modern.minimal_promoter is not None


# --------------------------------------------------------------------------
# The opt-out
# --------------------------------------------------------------------------

@pytest.mark.parametrize(
    "cargo_in,minp_in",
    [
        ("", ""),            # the bare element, asked for explicitly
        ("ACGT", None),      # a cargo the caller chose
        (None, "TATAAA"),    # a promoter the caller chose
        ("ACGT", "TATAAA"),  # both
    ],
)
def test_naming_either_part_turns_the_default_off(cargo_in, minp_in):
    cargo, minp, source = _resolve_scaffold(cargo_in, minp_in)
    assert source == "caller"
    assert cargo == cargo_in
    assert minp == minp_in


def test_the_bare_element_is_still_reachable():
    """analysis/mhb-optimizer-benchmark/run_optimizer.py passes both explicitly.

    SI-3's recorded ledidi runs made 62 to 79 edits because that script names
    the whole scaffold and a tiny edit penalty. Changing the default must not
    move those numbers, so the explicit path has to keep returning exactly what
    it was given.
    """
    cargo, minp, source = _resolve_scaffold("", "")
    assert (cargo, minp, source) == ("", "", "caller")


# --------------------------------------------------------------------------
# The signatures, which is where the defect lived
# --------------------------------------------------------------------------

def test_ledidi_edit_no_longer_defaults_its_cargo_to_a_bare_element():
    default = inspect.signature(ledidi_edit).parameters["cargo_seq"].default
    assert default is None, (
        "cargo_seq defaulted to '' here, which is the bare element and the "
        "reason issue #517 saw zero edits at the default"
    )


@pytest.mark.parametrize(
    "name", ["cargo_seq", "insertion_site", "minimal_promoter_seq"],
)
def test_ledidi_optimize_accepts_the_scaffold_arguments(name):
    params = inspect.signature(ledidi_optimize).parameters
    assert name in params, (
        f"ledidi_optimize took no {name}, so every call ran the bare path "
        f"whatever the caller wanted"
    )
    assert params[name].default is None


def test_ledidi_optimize_forwards_the_scaffold_to_ledidi_edit():
    """A parameter that is accepted and dropped is worse than one that is absent."""
    source = inspect.getsource(ledidi_optimize)
    call = source[source.index("ledidi_edit("):]
    call = call[: call.index(")")]
    for name in ("cargo_seq", "insertion_site", "minimal_promoter_seq"):
        assert f"{name}={name}" in call, f"{name} is accepted but not forwarded"


def test_the_two_entry_points_agree_on_every_scaffold_default():
    edit = inspect.signature(ledidi_edit).parameters
    opt = inspect.signature(ledidi_optimize).parameters
    for name in ("cargo_seq", "insertion_site", "minimal_promoter_seq", "l", "batch_size"):
        assert edit[name].default == opt[name].default, (
            f"{name} differs between ledidi_edit and ledidi_optimize; the "
            f"wrapper shipping a different default from the function it wraps "
            f"is how batch_size 16 reached a function capped at 2"
        )
