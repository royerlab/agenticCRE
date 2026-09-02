"""ledidi_optimize must not pass a batch_size ledidi_edit cannot survive.

ledidi_edit sets batch_size=2 and says why: "Small batch due to large 524kb
genomic context". ledidi_optimize shipped 16 and forwarded it, so every
random-start call raised "RuntimeError: integer out of range" while ledidi_edit
at its own default worked on the identical target and timepoint.

The failure was invisible in two ways, which is why it survived a full pilot:
ledidi_optimize caught the exception and returned {"error": ...}, and the harness
recorded that dict as success=True / is_error=False. A fail-open error path plus a
divergent default is why 37 cells were about to run ISM under a Ledidi label.
"""
import inspect

from agenticcre.sdk.tools.ledidi_tools import ledidi_edit, ledidi_optimize


def _default(fn, name):
    return inspect.signature(fn).parameters[name].default


def test_optimize_batch_size_matches_edit_batch_size():
    assert _default(ledidi_optimize, "batch_size") == _default(ledidi_edit, "batch_size"), (
        "ledidi_optimize forwards batch_size into ledidi_edit; a larger default "
        "raises 'integer out of range' on the 524 kb context"
    )


def test_edit_batch_size_is_small_on_purpose():
    """Pins the documented constraint, so raising it is a deliberate act."""
    assert _default(ledidi_edit, "batch_size") <= 2


def test_shared_forwarded_defaults_do_not_diverge():
    """Every parameter the wrapper forwards verbatim should agree with the callee."""
    forwarded = ("timepoint", "max_iter", "learning_rate", "tau", "l", "batch_size")
    mismatched = {
        n: (_default(ledidi_optimize, n), _default(ledidi_edit, n))
        for n in forwarded
        if _default(ledidi_optimize, n) != _default(ledidi_edit, n)
    }
    assert not mismatched, f"wrapper/callee default mismatch: {mismatched}"
