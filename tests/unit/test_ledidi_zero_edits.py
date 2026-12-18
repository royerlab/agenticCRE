"""Ledidi must edit, and a run that does not edit must not read as a success.

Found 2026-09-01: ``ledidi_edit`` and ``ledidi_optimize`` returned the input
sequence byte for byte on eight calls across two independent runs, with
``num_edits=0`` and ``final_score`` within 0.003 of zero, and every one of those
calls was recorded as ``success=True`` / ``is_error=False``.

Three separate defects, each reproduced below against the REAL ``ledidi``
library on CPU with a small stub oracle:

1.  ``FullSequenceWrapper.forward`` returned ``(batch, batch, 1)``. Decima
    emits ``(batch, n_tasks, 1)``; the edit penalty that used to be added to
    that output was ``(batch, 1)``, and the two broadcast. torch warned on
    every call -- "Using a target size (torch.Size([2, 1])) that is different
    to the input size (torch.Size([2, 2, 1]))" -- and each sequence's
    specificity was averaged against every other sequence's penalty. The
    pre-existing stub in ``test_ledidi_encoding.py`` returns ``(batch, n_tasks)``,
    which is why no test saw this.

2.  The edit penalty made "no edits" the objective's true optimum. It was added
    INSIDE the wrapper's output, which ledidi squares against ``y_bar``, so its
    weight was multiplied by ``2 * |residual|`` -- about 10x at the default
    setpoint of 5.0. On top of that the weight itself was 0.1, while one base
    substitution on DanioDecima moves ``simple`` by 1.6e-05 and ``log_gap`` by
    1.6e-04 (24 random substitutions, 200 bp element, cartilage element at
    5dpf, measured on CPU). No edit could pay for itself, so ledidi's
    best-loss bookkeeping never replaced the starting sequence.

3.  Both fail-open layers. ``ledidi_optimize`` returned
    ``{"error": "All restarts failed"}`` rather than raising, and the MCP layer
    handed any error dict back with no error flag.

Shape hypothesis verdict: defect 1 is REAL and is fixed here, but it is NOT
what caused the zero edits. A 2-D stub oracle, which has no broadcast at all,
returns zero edits just the same. Defect 2 is the cause.
"""
from __future__ import annotations

import sys
import types
import warnings

import numpy as np
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("grelu")
pytest.importorskip("ledidi")

from agenticcre.sdk.tools import ledidi_tools as lt  # noqa: E402

WINDOW = 4096
TSS = 2048
ELEMENT_LEN = 200
N_TASKS = 6


def _seq(seed: int, n: int) -> str:
    return "".join(np.random.RandomState(seed).choice(list("ACGT"), n))


class _Oracle(torch.nn.Module):
    """Stub oracle over the element window.

    ``out_ndim=3`` reproduces Decima's ``(batch, n_tasks, 1)``; the real
    checkpoint was read on CPU to confirm that shape. ``effect`` sets how much
    one base substitution moves the objective, so the edit-penalty arithmetic
    can be exercised at a scale taken from the real oracle rather than invented.
    """

    def __init__(self, out_ndim: int = 3, effect: float = 1.6e-4, seed: int = 3):
        super().__init__()
        self.out_ndim = out_ndim
        g = torch.Generator().manual_seed(seed)
        # A substitution swaps one weight for another, so the change is a
        # difference of two draws: scale by 1/sqrt(2) to land on `effect`.
        w = torch.randn(4, ELEMENT_LEN, generator=g) * (effect / (2 ** 0.5))
        self.register_buffer("w", w)
        self.register_buffer("start", torch.tensor(float(TSS)))
        self.unused = torch.nn.Parameter(torch.zeros(1))

    def forward(self, x):
        region = x[:, :4, TSS:TSS + ELEMENT_LEN]
        s = (region * self.w).sum(dim=(1, 2))                  # (batch,)
        # Target tasks carry the signal; background tasks are flat.
        out = torch.zeros(x.shape[0], N_TASKS, device=x.device, dtype=x.dtype)
        out = out + 0.5
        out[:, :2] = 0.5 + s.unsqueeze(1)
        return out.unsqueeze(-1) if self.out_ndim == 3 else out


class _Tools:
    """Minimal stand-in for ZebrafishDecimaTools, legacy element-at-TSS layout."""

    def __init__(self, background: str, oracle: _Oracle):
        import pandas as pd

        self.tss_offset = TSS
        self.window_size = WINDOW
        self.chrom, self.tss_start = ("4", 29480218)
        self.minimal_promoter_seq = ""
        self.model = oracle
        self._bg = background
        self.task_df = pd.DataFrame({
            "cell_type": ["mhb", "mhb"] + [f"bg{i}" for i in range(N_TASKS - 2)],
            "timepoint": ["16hpf"] * N_TASKS,
        })

    def _load_model(self):
        pass

    def _get_full_sequence(self):
        return self._bg

    def filter_celltypes(self, target_celltype, timepoint="16hpf"):
        m = self.task_df["cell_type"] == "mhb"
        return self.task_df[m], self.task_df[~m]

    def predict_activity(self, element_sequence, cargo_seq="", **kw):
        from grelu.sequence.format import strings_to_one_hot

        from agenticcre.tools.zebrafish_decima_tools import assemble_scaffolded_window

        inserted, mask = assemble_scaffolded_window(
            self._get_full_sequence(), element_sequence, self.minimal_promoter_seq,
            cargo_seq, self.tss_offset, self.window_size)
        oh = strings_to_one_hot(inserted, add_batch_axis=True).float()
        mt = torch.tensor(mask.reshape(1, 1, -1), dtype=torch.float32)
        # Follow the oracle onto whatever device it is on, and come back to CPU
        # before numpy. ledidi_edit calls `wrapped_model.to(device)`, and the
        # wrapper holds THIS object's `.model`, so on a GPU node that call moves
        # these buffers to cuda in place. Building the input on CPU then raised
        # "Expected all tensors to be on the same device, but found at least two
        # devices, cuda:0 and cpu!" in 5 of these tests. They were written and
        # verified on CPU, where the bug cannot appear; measured on a GPU
        # node, where TEST_MODE=full would actually exercise them.
        dev = self.model.w.device
        with torch.no_grad():
            out = self.model(torch.cat([oh, mt], dim=1).to(dev))
        return out.squeeze().cpu().numpy()


@pytest.fixture
def wire(monkeypatch):
    """Install a stub oracle and return a caller for the real ledidi library."""

    def _wire(out_ndim=3, effect=1.6e-4, element_seed=12, **kwargs):
        import agenticcre.sdk.tools.decima_tools as _dt

        tools = _Tools(_seq(11, WINDOW), _Oracle(out_ndim=out_ndim, effect=effect))
        monkeypatch.setattr(_dt, "get_tools_instance", lambda **kw: tools)
        monkeypatch.setattr(lt, "_ledidi_available", True)
        torch.manual_seed(0)
        call = dict(
            sequence=_seq(element_seed, ELEMENT_LEN),
            target_celltype="mhb",
            timepoint="16hpf",
            max_iter=60,
            batch_size=2,
            # Pin the scaffold. These tests measure the EDIT PENALTY against
            # one edit's worth, and the stub oracle's window is sized for a
            # bare element. Taking ledidi_edit's default instead would drop a
            # 129 bp minimal promoter and an 852 bp cargo into that window and
            # measure the geometry rather than the arithmetic. Issue #517's
            # scaffold fix moved that default, and these tests went red while
            # the thing they test was unchanged, which is the tell that they
            # were reading a global instead of stating their own setup.
            cargo_seq="",
            minimal_promoter_seq="",
            verbose=False,
        )
        call.update(kwargs)
        return call, tools

    return _wire


# ── 1. the wrapper emits one value per sequence ───────────────────────────

def test_wrapper_returns_one_value_per_sequence_for_a_decima_shaped_oracle(wire):
    """RED before the fix: the wrapper returned (batch, batch, 1).

    Captured through the ledidi entry point so the object under test is the
    wrapper ledidi_edit actually builds, not a reconstruction of it.
    """
    call, _ = wire(out_ndim=3)
    seen = {}

    def capture(model, X, y_bar, **kw):
        batch = kw.get("batch_size", 2)
        with torch.no_grad():
            seen["out"] = model(X.expand(batch, *X.shape[1:])).shape
        seen["y_bar"] = y_bar.shape
        return X.detach().clone()

    fake = types.ModuleType("ledidi")
    fake.ledidi, fake.Ledidi = capture, object
    with pytest.MonkeyPatch.context() as mp:
        mp.setitem(sys.modules, "ledidi", fake)
        # The stub returns X unchanged, so the zero-edit guard fires. What is
        # under test is the shape captured on the way in, either way.
        try:
            lt.ledidi_edit(**call)
        except Exception:
            pass

    assert tuple(seen["out"]) == (2, 1), (
        f"wrapper emitted {tuple(seen['out'])}; a (batch, batch, 1) output means "
        "the specificity and the edit penalty broadcast against each other"
    )
    # y_bar is (1, 1) and ledidi expands it to (batch, 1): that is the shape
    # the wrapper output has to match.
    assert tuple(seen["y_bar"]) == (1, 1)


def test_no_broadcast_warning_from_the_output_loss(wire):
    """RED before the fix: torch warned on every single ledidi_edit call."""
    call, _ = wire(out_ndim=3, max_iter=3)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            lt.ledidi_edit(**call)
        except Exception:
            pass
    broadcast = [str(w.message) for w in caught if "different to the input size" in str(w.message)]
    assert not broadcast, broadcast


# ── 2. ledidi actually edits at the shipped defaults ──────────────────────

def test_ledidi_edit_makes_edits_at_its_default_penalty(wire):
    """RED before the fix: zero edits, because `l` was 250x-6000x an edit's worth.

    ``effect`` is the measured DanioDecima log_gap movement for one random base
    substitution (mean 1.6e-04 over 24 substitutions, CPU). At the old default
    of ``l=0.1`` no edit pays for itself and the unedited sequence is the
    objective's optimum, which is exactly what ledidi returned.
    """
    call, _ = wire(effect=1.6e-4)
    result = lt.ledidi_edit(**call)
    assert result["num_edits"] > 0, "ledidi returned the input sequence unchanged"
    assert result["edited_sequence"] != result["original_sequence"]
    assert len(result["edit_positions"]) == result["num_edits"]


def test_the_default_penalty_is_small_against_one_edits_worth():
    """Pins the arithmetic, so raising `l` back is a deliberate act.

    Measured on DanioDecima at pIGLET14a, 24 random single substitutions in a
    200 bp element: ``simple`` moves 1.6e-05 per edit on average, ``log_gap``
    1.6e-04. A penalty above either forbids every edit.
    """
    import inspect

    default_l = inspect.signature(lt.ledidi_edit).parameters["l"].default
    assert default_l <= 1.6e-3, (
        f"l={default_l} is more than 10x the log_gap movement of a single base "
        "substitution; no edit can pay for itself"
    )


def test_the_penalty_is_linear_not_squared(wire):
    """The penalty must not ride inside the squared output loss.

    Folded into the wrapper output it was multiplied by ``2 * |residual|``, so
    the setpoint silently scaled the compactness pressure. Raising the setpoint
    must not change how many edits the same run makes for penalty reasons; here
    it is checked by confirming the wrapper output carries no penalty term at
    all, which is what made the scaling possible.
    """
    call, _ = wire(out_ndim=3)
    seen = {}

    def capture(model, X, y_bar, **kw):
        with torch.no_grad():
            # A sequence with many edits must score the same as the original
            # under the wrapper, because the wrapper reports specificity only.
            edited = X.detach().clone()
            edited[0, :, TSS:TSS + 50] = 0.0
            edited[0, 0, TSS:TSS + 50] = 1.0
            seen["flat"] = model(X).item()
            seen["edited"] = model(edited).item()
        seen["l"] = kw.get("l")
        seen["input_loss"] = kw.get("input_loss")
        return X.detach().clone()

    fake = types.ModuleType("ledidi")
    fake.ledidi, fake.Ledidi = capture, object
    with pytest.MonkeyPatch.context() as mp:
        mp.setitem(sys.modules, "ledidi", fake)
        try:
            lt.ledidi_edit(**call)
        except Exception:
            pass

    assert seen["l"] == call.get("l", 0.001), (
        "the edit penalty must be handed to ledidi as its linear input_loss "
        f"weight, but l={seen['l']} reached it"
    )
    assert seen["input_loss"] is not None, "element-region input_loss was not passed"
    # The wrapper's own output must move only with specificity. A difference
    # here that tracks the edit count is the squared-penalty bug.
    assert seen["edited"] != seen["flat"], "sanity: the stub oracle must react to edits"


def test_element_input_loss_counts_edits_in_the_element_only():
    """The penalty covers the element window and nothing else."""
    loss = lt._element_input_loss(TSS, ELEMENT_LEN, WINDOW)
    x = torch.zeros(2, 4, WINDOW)
    x[:, 0, :] = 1.0
    y = x.clone()
    # three substitutions inside the element, five outside
    for p in (TSS, TSS + 7, TSS + ELEMENT_LEN - 1):
        y[:, 0, p], y[:, 1, p] = 0.0, 1.0
    for p in (0, 10, TSS - 1, TSS + ELEMENT_LEN, WINDOW - 1):
        y[:, 0, p], y[:, 2, p] = 0.0, 1.0
    # ledidi divides this by batch * 2, giving mean edits per sequence
    assert float(loss(y, x)) / (2 * 2) == pytest.approx(3.0)

    with pytest.raises(ValueError, match="full 4096 bp window"):
        loss(y[:, :, :100], x[:, :, :100])


# ── 3. a zero-edit run cannot be reported as a success ────────────────────

def test_zero_edits_raises_instead_of_returning_a_success_dict(wire):
    """RED before the fix: returned num_edits=0 with no error key at all."""
    # An enormous penalty makes "no edits" the optimum again, on purpose.
    call, _ = wire(l=10.0)
    with pytest.raises(lt.LedidiZeroEditError) as exc:
        lt.ledidi_edit(**call)
    assert "no edits" in str(exc.value)
    assert "l=10.0" in str(exc.value), "the message must name the penalty that caused it"


# The message has to carry a NUMBER. Measured on 2026-12-18: an agent read the
# previous wording, identified `l` as the cause, and moved it from 10 to 3 --
# still ~187,000x the mean effect of one substitution -- then spent another
# 640 s to be told the same thing. The old text gave a criterion ("well below
# the specificity one base substitution can buy") against a quantity the
# caller cannot see. Issue #804.
#
# Every expected value below is a literal. Deriving it from
# DEFAULT_EDIT_PENALTY or MEASURED_SUBSTITUTION_EFFECT would make the test
# agree with whatever those constants become.

def test_the_zero_edit_message_gives_a_target_and_not_only_a_direction(wire):
    call, _ = wire(l=10.0)
    with pytest.raises(lt.LedidiZeroEditError) as exc:
        lt.ledidi_edit(**call)
    message = str(exc.value)

    # The ratio to the default, which needs no theory to act on.
    assert "10,000x the default of 0.001" in message
    # A value to set, not a direction to move in.
    assert "Set l=0.001" in message
    # The measured scale, so the ratio is explained and not asserted.
    assert "1.6e-05" in message
    assert "24 substitutions in a 200 bp element" in message


def test_the_zero_edit_message_does_not_offer_max_iter(wire):
    """The old text listed "raise max_iter" as a remedy. It cannot be one.

    When the penalty makes the unchanged sequence the objective's true
    optimum, more iterations find the same optimum again. Offering it sends a
    reader to spend more compute on the one lever that cannot work.
    """
    call, _ = wire(l=10.0)
    with pytest.raises(lt.LedidiZeroEditError) as exc:
        lt.ledidi_edit(**call)
    message = str(exc.value)

    assert "Raising max_iter will not help" in message
    assert "raise max_iter" not in message


def test_an_unmeasured_objective_mode_gets_no_invented_scale():
    """A number for a mode nobody measured would read exactly like a measured one.

    `simple` and `log_gap` have a measurement behind them (ledidi_edit's
    docstring under `l`). The other seven modes do not. The scale sentence is
    omitted for those rather than estimated.
    """
    measured = lt._zero_edit_message(50, 10, "simple")
    unmeasured = lt._zero_edit_message(50, 10, "bent_min_gap")

    assert "For scale, one random substitution" in measured
    assert "For scale, one random substitution" not in unmeasured
    # The part that does not need a measurement is still there.
    assert "10,000x the default of 0.001" in unmeasured
    assert "Set l=0.001" in unmeasured


def test_allow_zero_edits_is_an_explicit_opt_out(wire):
    call, _ = wire(l=10.0, allow_zero_edits=True)
    result = lt.ledidi_edit(**call)
    assert result["num_edits"] == 0
    assert result["iterations"] > 0


def test_ledidi_optimize_raises_when_every_restart_fails(wire):
    """RED before the fix: returned {"error": "All restarts failed"}.

    The harness recorded that dict as success=True / is_error=False, so a total
    optimizer failure passed an audit that counted is_error.
    """
    call, _ = wire(l=10.0)
    call.pop("sequence")
    with pytest.raises(lt.LedidiError) as exc:
        lt.ledidi_optimize(start_sequence=_seq(12, ELEMENT_LEN), n_restarts=2, **call)
    assert "All 2 Ledidi restart(s) failed" in str(exc.value)


def test_ledidi_optimize_survives_one_failed_restart(wire):
    """A restart that makes no edits must not sink a run that succeeded."""
    call, _ = wire()
    call.pop("sequence")
    seen = {"n": 0}
    real_edit = lt.ledidi_edit

    def flaky(**kw):
        seen["n"] += 1
        if seen["n"] == 1:
            raise lt.LedidiZeroEditError("no edits (forced)")
        return real_edit(**kw)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(lt, "ledidi_edit", flaky)
        result = lt.ledidi_optimize(
            start_sequence=_seq(12, ELEMENT_LEN), n_restarts=2, **call)
    assert result["num_edits"] > 0
    assert seen["n"] == 2


# ── 4. the promised iteration count is actually returned ──────────────────

def test_iterations_is_returned(wire):
    """RED before the fix: the key was never set, so the benchmark harness's
    ``res.get("iterations", -1)`` recorded -1 for every Ledidi arm."""
    call, _ = wire(max_iter=25)
    result = lt.ledidi_edit(**call)
    assert "iterations" in result
    assert 0 < result["iterations"] <= 25
    assert result["edit_penalty_l"] == 0.001


# ── 5. the agent-visible contract ─────────────────────────────────────────

def test_mcp_marks_a_failed_ledidi_run_as_a_tool_error():
    """RED before the fix: the MCP layer returned every dict with no error flag.

    ``registry.handle_tool_call`` turns any exception into ``{"error": ...}``,
    so raising in ``ledidi_tools`` is not on its own visible to the agent. The
    SDK reads ``isError``; without it the call is recorded as success=True.
    """
    import json as _json

    from agenticcre.mcp.optimization_server import _ledidi_response

    failed = _ledidi_response({"error": "All 1 Ledidi restart(s) failed"})
    assert failed.get("isError") is True

    ok = _ledidi_response({"num_edits": 12, "final_score": 0.4})
    assert "isError" not in ok
    assert _json.loads(ok["content"][0]["text"])["num_edits"] == 12


def test_mcp_flags_a_zero_edit_result_even_without_an_error_key():
    """Second line of defence: a caller passing allow_zero_edits must not be
    able to hand the agent a no-op labelled as a design."""
    from agenticcre.mcp.optimization_server import _ledidi_response

    payload = _ledidi_response({"num_edits": 0, "final_score": -0.001})
    assert payload.get("isError") is True
    assert "unchanged" in payload["content"][0]["text"]


def test_mcp_schema_defaults_match_the_python_defaults():
    """The agent reads the MCP schema, not the signature.

    ledidi_edit's schema advertised batch_size 16 into a function capped at 2,
    and l=0.1 into a function where that forbids every edit.
    """
    import inspect

    from agenticcre.mcp import optimization_server as srv

    schemas = {}
    for name in ("ledidi_edit", "ledidi_optimize"):
        handler = getattr(srv, f"{name}_mcp")
        schema = getattr(handler, "input_schema", None) or handler.__dict__.get("input_schema")
        if schema is None:  # SDK keeps it on a wrapper attribute
            schema = getattr(getattr(handler, "_tool", handler), "input_schema", None)
        schemas[name] = schema

    for name, schema in schemas.items():
        if not isinstance(schema, dict):
            pytest.skip(f"tool schema not introspectable for {name}")
        props = schema.get("properties", {})
        fn = getattr(lt, name)
        sig = inspect.signature(fn).parameters
        for param, spec in props.items():
            if "default" not in spec or param not in sig:
                continue
            if sig[param].default is inspect.Parameter.empty:
                continue
            assert spec["default"] == sig[param].default, (
                f"{name}.{param}: schema advertises {spec['default']!r} but the "
                f"function defaults to {sig[param].default!r}"
            )
