"""A result and its CSV must say what produced them.

Two defects, both found on the first end-to-end laptop Ledidi run, 2026-12-18.

1. The auto-named trajectory CSV f-stringed ``target_celltype`` and
   ``timepoint`` raw, so a list landed in the path as its Python repr::

       optimization_history_ledidi_notochord_['24hpf']_20261218_114835.csv

   ``_fs_token`` already fixed exactly this for the decima optimizer in
   September. It reached one of the four optimizers that auto-name a CSV.

2. ``ledidi_optimize`` set ``objective_mode`` on the returned dict only inside
   ``if cassette is not None``. A bare-element run shipped ``best_score``,
   ``target_mean`` and ``background_mean`` with nothing saying how they relate.
   A reader checked 3.2559 against the log-gap formula, got 0.633, and reported
   the score as unreconcilable. The run was ``simple``, where the score is
   T - B and reconciles to the last bit.

Every expected value below is a literal. None is read from the argument or the
constant that sets it, so changing the code under test cannot drag an
expectation along with it.
"""
from __future__ import annotations

import sys
import types

import numpy as np
import pytest

from tests.grelu_stub import ensure_grelu

torch = pytest.importorskip("torch")
ensure_grelu()

from agenticcre.sdk.tools import ledidi_tools as lt  # noqa: E402

WINDOW = 4096
TSS = 2048
N_TASKS = 6
ELEMENT_LEN = 160

#: Characters that must never reach a filename FROM A LIST ARGUMENT. The
#: measured defect put three of them there at once.
#:
#: Not "never appear in a generated filename", which is what this said and
#: which is false. A space reaches the filename whenever the cell type
#: carries one, because `_fs_token` passes a plain string through unchanged
#: to keep every pre-change name byte-identical:
#:   optimization_history_ledidi_midbrain-hindbrain boundary_16hpf_....csv
#: That is deliberate and `test_stage_list_surface.py` pins it.
UNSAFE_IN_A_PATH = set("[]'\" ,")


def _install(monkeypatch):
    background = "".join(np.random.RandomState(1).choice(list("ACGT"), WINDOW))

    class _Model(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.unused = torch.nn.Parameter(torch.zeros(1))

        def forward(self, x):
            per_seq = x[:, :4, :].mean(dim=2).sum(dim=1)
            return per_seq[:, None, None].expand(-1, N_TASKS, 1)

    class _Tools:
        def __init__(self):
            self.tss_offset = TSS
            self.window_size = WINDOW
            self.chrom, self.tss_start = ("4", 29480218)
            self.minimal_promoter_seq = ""
            self.model = _Model()

        def _load_model(self):
            pass

        def _get_full_sequence(self):
            return background

        def filter_celltypes(self, target_celltype, timepoint="16hpf"):
            import pandas as pd
            df = pd.DataFrame({
                "cell_type": ["mhb", "mhb"] + [f"bg{i}" for i in range(N_TASKS - 2)],
                "timepoint": ["16hpf"] * N_TASKS,
            })
            m = df["cell_type"] == "mhb"
            return df[m], df[~m]

        def predict_activity(self, element_sequence, cargo_seq="", **kw):
            return np.linspace(1.0, 0.2, N_TASKS)

    def _edits_one_base(model, X, y_bar, **kwargs):
        weights = kwargs["initial_weights"]
        free = (weights[0].abs().sum(dim=0) == 0).nonzero().flatten()
        pos = int(free[0])
        edited = X.detach().clone()
        col = edited[0, :, pos]
        cur = int(col.argmax())
        col.zero_()
        col[(cur + 1) % 4] = 1.0
        return edited

    fake = types.ModuleType("ledidi")
    fake.ledidi = _edits_one_base
    fake.Ledidi = object
    monkeypatch.setitem(sys.modules, "ledidi", fake)
    monkeypatch.setattr(lt, "_ledidi_available", True)
    from agenticcre.sdk.tools import decima_tools as _dt
    monkeypatch.setattr(_dt, "get_tools_instance", lambda **kw: _Tools())


def _run(monkeypatch, **kw):
    _install(monkeypatch)
    start = "".join(np.random.RandomState(7).choice(list("ACGT"), ELEMENT_LEN))
    kw.setdefault("target_celltype", "mhb")
    kw.setdefault("timepoint", "16hpf")
    return lt.ledidi_optimize(
        start_sequence=start, max_iter=1, n_restarts=1, verbose=False, **kw
    )


# ---------------------------------------------------------------------------
# 1. The filename
# ---------------------------------------------------------------------------

def test_a_list_timepoint_is_not_embedded_in_the_filename_as_a_repr(monkeypatch):
    """The measured defect, reproduced with the argument that produced it."""
    name = _run(monkeypatch, timepoint=["24hpf"])["output_csv"]
    assert not (UNSAFE_IN_A_PATH & set(name)), f"unsafe filename {name!r}"
    assert "['24hpf']" not in name
    assert "_24hpf_" in name


def test_a_list_target_celltype_is_not_embedded_as_a_repr(monkeypatch):
    """Same f-string, the other argument."""
    name = _run(monkeypatch, target_celltype=["mhb", "notochord"])["output_csv"]
    assert not (UNSAFE_IN_A_PATH & set(name)), f"unsafe filename {name!r}"
    assert "mhb+notochord" in name


def test_both_arguments_as_lists_stay_path_safe(monkeypatch):
    name = _run(
        monkeypatch, target_celltype=["mhb", "notochord"],
        timepoint=["16hpf", "24hpf"],
    )["output_csv"]
    assert not (UNSAFE_IN_A_PATH & set(name)), f"unsafe filename {name!r}"
    assert "mhb+notochord" in name
    assert "16hpf+24hpf" in name


def test_a_plain_string_request_keeps_the_pre_change_filename(monkeypatch):
    """Backward compatibility, against the pre-change f-string itself.

    Every CSV written before this change, for an unpadded single string, must
    still be named the same. The timestamp is the only part that moves, so it
    is taken from the name under test rather than from a clock.
    """
    name = _run(monkeypatch, target_celltype="mhb", timepoint="16hpf")["output_csv"]
    assert name.startswith("optimization_history_ledidi_mhb_16hpf_")
    timestamp = name[len("optimization_history_ledidi_mhb_16hpf_"):-len(".csv")]
    target_celltype, timepoint = "mhb", "16hpf"
    pre_change = (
        f"optimization_history_ledidi_{target_celltype}_{timepoint}_{timestamp}.csv"
    )
    assert name == pre_change


def test_a_padded_stage_loses_only_its_padding(monkeypatch):
    """A padded label and its trimmed spelling name the same run."""
    padded = _run(monkeypatch, timepoint=[" 24-34"])["output_csv"]
    assert not (UNSAFE_IN_A_PATH & set(padded)), f"unsafe filename {padded!r}"
    assert "_24-34_" in padded


def test_one_token_function_serves_every_optimizer_that_names_a_csv(monkeypatch):
    """The September fix reached one of four modules. Pin that it reaches all.

    Identity, not equality: four copies of the same body would pass an equality
    check and would drift apart again, which is the failure this test exists to
    stop.
    """
    from agenticcre.sdk.tools import _fs_names
    from agenticcre.sdk.tools import decima_tools, multi_init_tools
    from agenticcre.sdk.tools import similarity_optimize_tools

    for module in (lt, decima_tools, multi_init_tools, similarity_optimize_tools):
        assert module._fs_token is _fs_names._fs_token, module.__name__


# ---------------------------------------------------------------------------
# 2. The objective behind the score
# ---------------------------------------------------------------------------
# A bare-element run cannot choose its objective. `resolve_cassette_ledidi_objective`
# returns None when no cassette is imported, and the loop then passes
# `objective or "simple"`, so the bare-element path is always `simple` and
# `best_score` is always T - B. That is exactly the fact the reader needed and
# could not get. The cassette path, which can be log_gap, already carried the
# field and is covered by tests/unit/test_ledidi_reporter_cassette.py.


def test_a_bare_element_result_names_its_objective(monkeypatch):
    """RED before the fix: the key existed only on the cassette path."""
    result = _run(monkeypatch)
    assert "objective_mode" in result, sorted(result)


def test_the_bare_element_objective_is_simple(monkeypatch):
    """Written as a literal, not read from the argument that sets it."""
    assert _run(monkeypatch)["objective_mode"] == "simple"


def test_the_simple_score_is_the_difference_of_the_two_means_it_ships(monkeypatch):
    """The reconciliation the reader could not make.

    Measured on the live run: best_score 3.2559115886688232, target_mean
    6.843669891357422, background_mean 3.5877583026885986, whose difference is
    the score to the last bit. Asserted here on the stub's own numbers, so the
    relation is checked rather than the memory of one run.
    """
    result = _run(monkeypatch)
    assert result["best_score"] == pytest.approx(
        result["target_mean"] - result["background_mean"], abs=1e-6
    )


def test_the_simple_score_is_not_the_log_gap_of_those_means(monkeypatch):
    """Why the field matters: two modes, one pair of means, two units.

    If this ever fails because the two formulas agree on the stub's numbers,
    the stub has stopped separating them and the test above proves less than
    it reads as.
    """
    import math
    result = _run(monkeypatch)
    t, b = result["target_mean"], result["background_mean"]
    log_gap = math.log(t + 0.1) - math.log(b + 0.1)
    assert result["best_score"] != pytest.approx(log_gap, abs=1e-3)


def test_simple_does_not_ship_an_epsilon_it_does_not_use(monkeypatch):
    """ratio_epsilon defines log_gap and means nothing under simple."""
    assert "ratio_epsilon" not in _run(monkeypatch)


def test_the_new_field_is_not_a_new_knob(monkeypatch):
    """Reporting the objective must not read as permission to choose it.

    `objective_mode=` on a bare-element call still raises, as it did before.
    Pinned here because a result that now names its objective invites the next
    reader to try setting it.
    """
    _install(monkeypatch)
    with pytest.raises(ValueError, match="imported reporter"):
        lt.ledidi_optimize(
            target_celltype="mhb", start_sequence="ACGT" * 40, timepoint="16hpf",
            max_iter=1, n_restarts=1, verbose=False, objective_mode="log_gap",
        )


# ---------------------------------------------------------------------------
# 3. The three call sites this change cannot reach at runtime
# ---------------------------------------------------------------------------
# The tests above drive `ledidi_optimize`. `multi_init` and
# `similarity_optimize` auto-name a CSV from the same two arguments and need a
# model to run, so the identity test above is the only thing holding them --
# and it checks that each module IMPORTS `_fs_token`, not that it CALLS it.
# Deleting the call and keeping the import would leave every test above green.
# This reads the source for the raw interpolation instead. It is a weaker kind
# of evidence than a run, and it is the evidence available here.

def _raw_argument_offenders(text, filename):
    """Every f-string that builds an ``optimization_history_`` name from a
    bare ``target_celltype`` or ``timepoint``.

    Reads the parse tree, not the characters. The regex this replaced was
    ``optimization_history_[^"\\n]*\\{(target_celltype|timepoint)\\}``,
    whose ``[^"\\n]*`` crosses neither a quote nor a newline, so it saw only
    the single-line f-string the defect originally had. A review measured what
    that missed: the multi-line concatenation THIS repository now writes was
    invisible to it, and restoring the exact #773 defect in
    ``multi_init_tools.py`` and ``similarity_optimize_tools.py`` passed the
    whole unit suite -- 4975 tests green with the defect back in two modules.

    Adjacent string literals and f-strings concatenate into one ``JoinedStr``
    node, so the prefix and the interpolation sit in the same node however the
    source is wrapped.

    A ``_PREFIX = "optimization_history_..."`` defined anywhere in the same
    file and interpolated into the f-string counts as naming the CSV too.
    That refactor is plausible here -- #775 already moved the token helper
    into ``_fs_names.py`` for sharing -- and a review measured it passing
    this guard before the constant lookup below existed.

    WHAT THIS STILL DOES NOT CATCH, said plainly so the next reader does not
    assume more than it gives. It reads one f-string at a time, so it sees
    only a name whose own literal, or whose module-level string constant,
    carries ``optimization_history_``. Missed: an argument copied to another
    local first (``tgt = target_celltype``), ``str.format``, percent
    formatting, ``"prefix" + f"{target_celltype}.csv"`` and ``str.join`` in
    one statement, and a name built across separate statements. A prefix
    constant **imported from another module** is missed as well, because this
    reads one file at a time and never resolves the import -- and that is the
    move #775 makes attractive, so it is the gap most worth knowing about.
    Those are caught only by runtime tests, which exist for
    ``ledidi_optimize`` alone.
    """
    import ast

    offenders = []
    tree = ast.parse(text, filename=filename)

    # String constants in this file that carry the token themselves. Walks the
    # whole tree, not tree.body: a review measured the module-level-only form
    # staying silent on a constant defined inside a function, a class body, or
    # under try or if. AnnAssign is here for the same reason -- a reviewer
    # measured `_P: str = "optimization_history_x_"` slipping past an
    # Assign-only lookup.
    prefix_names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign):
            targets, value = [node.target], node.value
        else:
            continue
        if not (isinstance(value, ast.Constant)
                and isinstance(value.value, str)
                and "optimization_history_" in value.value):
            continue
        for target in targets:
            if isinstance(target, ast.Name):
                prefix_names.add(target.id)

    def part_names_a_csv(part):
        if (isinstance(part, ast.Constant)
                and isinstance(part.value, str)
                and "optimization_history_" in part.value):
            return True
        return (isinstance(part, ast.FormattedValue)
                and isinstance(part.value, ast.Name)
                and part.value.id in prefix_names)

    for node in ast.walk(tree):
        if not isinstance(node, ast.JoinedStr):
            continue
        if not any(part_names_a_csv(part) for part in node.values):
            continue
        for part in node.values:
            if not isinstance(part, ast.FormattedValue):
                continue
            if (isinstance(part.value, ast.Name)
                    and part.value.id in {"target_celltype", "timepoint"}):
                # node.lineno, not part.lineno. Adjacent literals concatenate
                # into one node, and on Python <= 3.11 every part of such a
                # group reports the group's first line. Naming the whole
                # expression is true on every version; naming the part is not.
                offenders.append(
                    f"{filename}:{node.lineno}: raw {{{part.value.id}}} "
                    f"in the name built here"
                )
    return offenders


def test_no_optimizer_auto_names_a_csv_from_a_raw_argument():
    """The defect, stated as the expression that produced it.

    A bare ``target_celltype`` or ``timepoint`` interpolated into an
    ``optimization_history_`` name is the exact expression that wrote
    ``..._notochord_['24hpf']_20261218_114835.csv``.

    ``multi_init`` and ``similarity_optimize`` need a model to run, so no test
    here drives them. This reads the source of every module that names such a
    CSV instead. It is a weaker kind of evidence than a run, and it is the
    evidence available.
    """
    import pathlib
    import agenticcre

    # The universe comes from the tree, not from a list kept here. A list
    # would cover only the modules already fixed, so a fifth optimizer
    # carrying the same defect would pass -- which a review measured on an
    # earlier draft of this test, 55 green with the defect in a new file.
    package = pathlib.Path(agenticcre.__file__).parent

    def source_of(path):
        # encoding= is not optional here. read_text() follows the locale, and
        # under LC_ALL=C with PYTHONCOERCECLOCALE=0 a reviewer measured this
        # test dying on the first of the 69 non-ASCII files in the package.
        # The try names the file: the comprehension below reads 158 of them,
        # and a bare UnicodeDecodeError from inside it says which byte failed
        # and not which file.
        try:
            return path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise AssertionError(f"{path} is not valid UTF-8: {exc}") from exc

    universe = sorted(
        path for path in package.rglob("*.py")
        if "optimization_history_" in source_of(path)
    )
    named = {path.name for path in universe}

    # The floor, written out. These four carried the #773 defect. If one
    # stops naming a CSV the guard has lost a module and must say so, rather
    # than passing on a shorter universe.
    assert {
        "decima_tools.py", "ledidi_tools.py",
        "multi_init_tools.py", "similarity_optimize_tools.py",
    } <= named, sorted(named)

    offenders = []
    for path in universe:
        offenders.extend(
            _raw_argument_offenders(
                source_of(path), str(path.relative_to(package))
            )
        )

    assert not offenders, (
        "raw argument in a trajectory CSV name:\n" + "\n".join(offenders)
    )


RAW_SHAPES = {
    "A the measured defect, one line": (
        'output_csv = f"optimization_history_ledidi_'
        '{target_celltype}_{timepoint}_{timestamp}.csv"'
    ),
    "B this repository's own shape, raw argument restored": (
        'output_csv = (\n'
        '    "optimization_history_multi_init_"\n'
        '    f"{target_celltype}_"\n'
        '    f"{timepoint}_"\n'
        '    f"{timestamp}.csv"\n'
        ')'
    ),
    "C adjacent literals on one line": (
        'output_csv = "optimization_history_x_" f"{target_celltype}_{timestamp}.csv"'
    ),
    "E the prefix constant annotated": (
        '_CSV_PREFIX: str = "optimization_history_x_"\n'
        'def run(target_celltype, timestamp):\n'
        '    return f"{_CSV_PREFIX}{target_celltype}_{timestamp}.csv"'
    ),
    "F the prefix constant inside the function": (
        'def run(target_celltype, timestamp):\n'
        '    prefix = "optimization_history_x_"\n'
        '    return f"{prefix}{target_celltype}_{timestamp}.csv"'
    ),
    "D the prefix moved to a module-level constant": (
        '_CSV_PREFIX = "optimization_history_multi_init_"\n'
        'def run(target_celltype, timepoint, timestamp):\n'
        '    return (\n'
        '        f"{_CSV_PREFIX}"\n'
        '        f"{target_celltype}_"\n'
        '        f"{timepoint}_"\n'
        '        f"{timestamp}.csv"\n'
        '    )'
    ),
}

FIXED_SHAPES = {
    "the shipped call": (
        'output_csv = (\n'
        '    "optimization_history_ledidi_"\n'
        '    f"{_fs_token(target_celltype, fallback=\'target\')}_"\n'
        '    f"{_fs_token(timepoint, fallback=\'allstages\')}_"\n'
        '    f"{timestamp}.csv"\n'
        ')'
    ),
    "a name that interpolates neither argument": (
        'output_csv = f"optimization_history_ledidi_{timestamp}.csv"'
    ),
    "the same raw name, but not a trajectory CSV": (
        'path = f"summary_{target_celltype}_{timestamp}.csv"'
    ),
    "a prefix constant, with the fix applied": (
        '_CSV_PREFIX = "optimization_history_multi_init_"\n'
        'def run(target_celltype, timepoint, timestamp):\n'
        '    return (\n'
        '        f"{_CSV_PREFIX}"\n'
        '        f"{_fs_token(target_celltype, fallback=\'target\')}_"\n'
        '        f"{_fs_token(timepoint, fallback=\'allstages\')}_"\n'
        '        f"{timestamp}.csv"\n'
        '    )'
    ),
}


@pytest.mark.parametrize("label", sorted(RAW_SHAPES))
def test_the_guard_fires_on_every_shape_of_the_defect(label):
    """Proves the guard is not a check that matches nothing.

    Shape B is the one that matters. The regex this replaced passed it, and a
    review restored exactly that shape in two modules and watched the suite
    stay green.

    Shape D was green here too, until this guard learned to read a prefix
    constant. A second review wrote it into ``multi_init_tools.py`` and
    measured 55 tests passing with the raw argument back. Shapes E and F are
    the same refactor one step further -- annotated, and scoped inside the
    function -- and a third review measured both staying silent while the
    lookup read ``tree.body`` for ``ast.Assign`` alone.
    """
    assert _raw_argument_offenders(RAW_SHAPES[label], "probe.py"), label


@pytest.mark.parametrize("label", sorted(FIXED_SHAPES))
def test_the_guard_stays_out_of_the_way_of_the_fix(label):
    """The control. A check that fires on everything is not a measurement."""
    assert not _raw_argument_offenders(FIXED_SHAPES[label], "probe.py"), label
