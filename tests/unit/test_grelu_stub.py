"""Tests for the gReLU stand-in in ``tests/grelu_stub.py``.

Two properties are checked here.

Precedence. A machine with gReLU installed must run the suite against gReLU and
never against the stand-in. Those tests run a probe in a subprocess, so the
answer does not depend on what the rest of the suite already imported into this
process. They run everywhere, with or without gReLU.

Parity. Where gReLU is importable, each helper the stand-in reimplements is run
side by side with the real one. Those tests are skipped where gReLU is absent,
which is the case on the CI runner. The skip names gReLU, and this module still
collects and runs its precedence tests there.

The divergences the parity run found are listed in the ``Fidelity`` section of
``tests/grelu_stub.py``. They are not asserted here, because an assertion that
gReLU still has a given edge-case behaviour would break on a gReLU upgrade for
no reason this suite cares about.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

from pathlib import Path

import numpy as np
import pytest
import torch

from tests.grelu_stub import ensure_grelu, is_stub

REPO_ROOT = Path(__file__).resolve().parents[2]


def _real_grelu_available() -> bool:
    """Report whether the gReLU package itself can be imported here.

    This follows the same rule as ``ensure_grelu()``, and for the same reason.
    A returned False skips the parity comparison, so reading every import
    failure as "gReLU is absent" would skip the comparison quietly on a
    machine where gReLU is installed and broken. Only a missing top-level
    ``grelu`` counts as absent; every other import failure propagates.
    """
    try:
        import grelu  # noqa: F401
    except ModuleNotFoundError as exc:
        if exc.name == "grelu":
            return False
        raise
    return not is_stub()


REAL_GRELU = _real_grelu_available()
needs_grelu = pytest.mark.skipif(
    not REAL_GRELU,
    reason="compares the stand-in against the gReLU package, which is not installed here",
)


# ---------------------------------------------------------------------------
# Precedence: the stand-in must never displace an installed gReLU
# ---------------------------------------------------------------------------

_PROBE = r"""
import json
import sys

if "--block" in sys.argv:
    # Model an absent gReLU: the exception a missing package raises.
    class _NoGrelu:
        def find_spec(self, fullname, path=None, target=None):
            if fullname == "grelu" or fullname.startswith("grelu."):
                raise ModuleNotFoundError("No module named 'grelu'", name="grelu")
            return None

    sys.meta_path.insert(0, _NoGrelu())

from tests.grelu_stub import ensure_grelu, is_stub

first = ensure_grelu()
second = ensure_grelu()

import grelu

print(json.dumps({
    "first": first,
    "second": second,
    "is_stub": is_stub(),
    "file": getattr(grelu, "__file__", None),
    "marker": getattr(grelu, "MARKER", None),
    "stub_attr": hasattr(grelu, "__agenticcre_grelu_stub__"),
    "submodule_installed": "grelu.sequence.format" in sys.modules,
}))
"""


def _probe(extra_path=(), block=False):
    """Run the probe in a fresh interpreter and return its parsed report."""
    # The probe needs the repo root, for `tests.grelu_stub`, and nothing else.
    # The parent PYTHONPATH is dropped on purpose: whatever it points at must
    # not decide which grelu the probe finds.
    path_entries = [str(p) for p in extra_path] + [str(REPO_ROOT)]
    env = dict(os.environ, PYTHONPATH=":".join(path_entries))

    argv = [sys.executable, "-c", _PROBE] + (["--block"] if block else [])
    run = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=300)
    assert run.returncode == 0, f"probe failed:\n{run.stdout}\n{run.stderr}"
    return json.loads(run.stdout.strip().splitlines()[-1])


def test_an_installed_grelu_is_never_replaced(tmp_path):
    """A package named grelu on the path is left in place and reported as real."""
    package = tmp_path / "grelu"
    package.mkdir()
    (package / "__init__.py").write_text("MARKER = 'the-installed-package'\n")

    report = _probe(extra_path=[tmp_path])

    assert report["marker"] == "the-installed-package"
    assert report["file"].startswith(str(tmp_path))
    assert report["stub_attr"] is False
    assert report["is_stub"] is False
    assert report["first"] == "real"
    assert report["second"] == "real"


def test_the_stand_in_installs_only_when_grelu_is_absent():
    """With grelu unimportable, the stand-in is installed and named as such."""
    report = _probe(block=True)

    assert report["stub_attr"] is True
    assert report["is_stub"] is True
    assert report["submodule_installed"] is True
    assert report["first"] == "stub"


def test_ensure_grelu_reports_the_stand_in_on_every_call():
    """Callers after the first are told the stand-in is in use, not gReLU.

    Eight test modules call ensure_grelu() at import time. Only the first one
    installs the stand-in, so a return value derived from that call alone
    reported "real" to the other seven.
    """
    report = _probe(block=True)

    assert report["first"] == "stub"
    assert report["second"] == "stub"


# ---------------------------------------------------------------------------
# A broken gReLU must not be replaced either
# ---------------------------------------------------------------------------

# ensure_grelu() used to catch every ImportError and install the stand-in. An
# environment with gReLU installed but unimportable, because a transitive
# dependency is missing or a shared library will not load, therefore ran the
# whole suite against the stand-in and reported a green summary. These tests
# hold the narrowed rule: only ModuleNotFoundError for the top-level name
# `grelu` means absent, and everything else means present and broken.
#
# This machine shows why the distinction is not academic. Measured 2026-09-17
# in the gReLu conda env, `import grelu` succeeds whatever the library search
# order, but `import grelu.data.dataset` raises OSError("Could not find/load
# shared object file") from llvmlite unless that env's lib directory precedes
# /hpc/apps/r/4.3/lib64 on LD_LIBRARY_PATH, because the system libstdc++.so.6
# has no GLIBCXX_3.4.30. OSError is not an ImportError, so ensure_grelu never
# caught it. The failures below are the ones it did catch.

_FAILURE_PROBE = r"""
import json
import sys

MODE = sys.argv[1]

# Each entry is a failure of `import grelu` on a machine where gReLU IS
# installed. None of them justifies the stand-in.
FAILURES = {
    # A transitive dependency of gReLU is not installed.
    "missing-dependency": ModuleNotFoundError(
        "No module named 'numba'", name="numba"
    ),
    # gReLU's own __init__ imports one of its submodules, and that submodule
    # is not there.
    "missing-submodule": ModuleNotFoundError(
        "No module named 'grelu.data'", name="grelu.data"
    ),
    # Any other import-time failure, such as a renamed symbol in a dependency.
    "broken-import": ImportError(
        "cannot import name 'Tensor' from 'torch.nn'"
    ),
    # The control: gReLU is genuinely absent.
    "absent": ModuleNotFoundError("No module named 'grelu'", name="grelu"),
}


class _FailingFinder:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "grelu" or fullname.startswith("grelu."):
            raise FAILURES[MODE]
        return None


sys.meta_path.insert(0, _FailingFinder())

from tests.grelu_stub import ensure_grelu, is_stub

try:
    returned = ensure_grelu()
except BaseException as exc:
    report = {
        "raised": type(exc).__name__,
        "message": str(exc),
        "cause": type(exc.__cause__).__name__ if exc.__cause__ else None,
        "grelu_in_sys_modules": "grelu" in sys.modules,
    }
else:
    report = {"raised": None, "returned": returned, "is_stub": is_stub()}

print(json.dumps(report))
"""


def _failure_probe(mode):
    """Run the failure probe in a fresh interpreter and return its report."""
    env = dict(os.environ, PYTHONPATH=str(REPO_ROOT))
    argv = [sys.executable, "-c", _FAILURE_PROBE, mode]
    run = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=300)
    assert run.returncode == 0, f"probe failed:\n{run.stdout}\n{run.stderr}"
    return json.loads(run.stdout.strip().splitlines()[-1])


@pytest.mark.parametrize(
    "mode, named",
    [
        ("missing-dependency", "numba"),
        ("missing-submodule", "grelu.data"),
        ("broken-import", "Tensor"),
    ],
)
def test_an_unimportable_grelu_raises_instead_of_being_replaced(mode, named):
    """gReLU present and broken must fail the run, and name what failed."""
    report = _failure_probe(mode)

    assert report["raised"] == "ImportError"
    assert named in report["message"]
    assert "not installed" in report["message"]
    # The stand-in must not be left behind for the next importer to find.
    assert report["grelu_in_sys_modules"] is False


def test_the_message_for_a_broken_grelu_says_gRelu_is_installed():
    """The error must send the reader at the environment, not at the suite."""
    report = _failure_probe("missing-dependency")

    assert "gReLU is installed here" in report["message"]
    assert report["cause"] == "ModuleNotFoundError"


def test_a_missing_grelu_still_installs_the_stand_in():
    """The control: the one failure that does justify the stand-in."""
    report = _failure_probe("absent")

    assert report["raised"] is None
    assert report["returned"] == "stub"
    assert report["is_stub"] is True


@needs_grelu
def test_this_environment_runs_against_real_grelu():
    """On a machine with gReLU, the suite is running against gReLU."""
    import grelu

    assert ensure_grelu() == "real"
    assert is_stub() is False
    assert grelu.__file__ is not None


# ---------------------------------------------------------------------------
# Parity with the installed gReLU
# ---------------------------------------------------------------------------

SEQS = ["ACGT", "NNNN", "ACGTN", "AAAA", "TGCANACGT", "ACGTACGTAC"]
BATCH = ["ACGTN", "NNNNN", "ACGTA"]


def _same(real, stub):
    """Compare two returned values, including shape and dtype where they apply."""
    if isinstance(real, torch.Tensor):
        assert isinstance(stub, torch.Tensor)
        assert real.shape == stub.shape
        assert real.dtype == stub.dtype
        return torch.equal(real, stub)
    if isinstance(real, np.ndarray):
        assert isinstance(stub, np.ndarray)
        assert real.shape == stub.shape
        assert real.dtype == stub.dtype
        return bool((real == stub).all())
    return real == stub


@needs_grelu
def test_format_constants_match():
    import grelu.sequence.format as real

    from tests import grelu_stub as stub

    for name in ("STANDARD_BASES", "ALLOWED_BASES", "BASE_TO_INDEX_HASH", "INDEX_TO_BASE_HASH"):
        assert getattr(real, name) == getattr(stub, name), name


@needs_grelu
@pytest.mark.parametrize("seq", SEQS)
@pytest.mark.parametrize("add_batch_axis", [False, True])
def test_encoding_matches_for_one_sequence(seq, add_batch_axis):
    import grelu.sequence.format as real

    from tests import grelu_stub as stub

    assert _same(
        real.strings_to_indices(seq, add_batch_axis=add_batch_axis),
        stub.strings_to_indices(seq, add_batch_axis=add_batch_axis),
    )
    assert _same(
        real.strings_to_one_hot(seq, add_batch_axis=add_batch_axis),
        stub.strings_to_one_hot(seq, add_batch_axis=add_batch_axis),
    )

    indices = real.strings_to_indices(seq)
    assert _same(
        real.indices_to_one_hot(indices, add_batch_axis=add_batch_axis),
        stub.indices_to_one_hot(indices, add_batch_axis=add_batch_axis),
    )


@needs_grelu
@pytest.mark.parametrize("seq", SEQS + [BATCH])
def test_decoding_matches(seq):
    import grelu.sequence.format as real

    from tests import grelu_stub as stub

    indices = real.strings_to_indices(seq)
    one_hot = real.strings_to_one_hot(seq)

    assert _same(real.indices_to_strings(indices), stub.indices_to_strings(indices))
    assert _same(real.one_hot_to_indices(one_hot), stub.one_hot_to_indices(one_hot))
    assert _same(real.one_hot_to_strings(one_hot), stub.one_hot_to_strings(one_hot))
    assert real.get_input_type(seq) == stub.get_input_type(seq)
    assert real.get_input_type(indices) == stub.get_input_type(indices)
    assert real.get_input_type(one_hot) == stub.get_input_type(one_hot)


@needs_grelu
def test_batch_encoding_matches():
    import grelu.sequence.format as real

    from tests import grelu_stub as stub

    assert _same(real.strings_to_indices(BATCH), stub.strings_to_indices(BATCH))
    assert _same(real.strings_to_one_hot(BATCH), stub.strings_to_one_hot(BATCH))


@needs_grelu
@pytest.mark.parametrize("seq", ["ACGTACGT", "ACGTACGTA"])
@pytest.mark.parametrize("allele", ["G", "GG", "N"])
@pytest.mark.parametrize("pos", [None, 0, 2, 3])
def test_mutate_matches_on_strings(seq, allele, pos):
    import grelu.sequence.mutate as real

    from tests import grelu_stub as stub

    assert _same(real.mutate(seq, allele, pos=pos), stub.mutate(seq, allele, pos=pos))


@needs_grelu
@pytest.mark.parametrize("allele", [2, [2, 3]])
@pytest.mark.parametrize("pos", [None, 0, 3])
def test_mutate_matches_on_indices(allele, pos):
    import grelu.sequence.format as fmt
    import grelu.sequence.mutate as real

    from tests import grelu_stub as stub

    indices = fmt.strings_to_indices("ACGTACGT")
    assert _same(real.mutate(indices, allele, pos=pos), stub.mutate(indices, allele, pos=pos))


@needs_grelu
@pytest.mark.parametrize("seed", [0, 1, 42])
@pytest.mark.parametrize("output_format", ["indices", "strings", "one_hot"])
@pytest.mark.parametrize("n,seq_len", [(1, 10), (5, 8)])
def test_random_sequences_match_for_a_seed(seed, output_format, n, seq_len):
    import grelu.sequence.utils as real

    from tests import grelu_stub as stub

    assert _same(
        real.generate_random_sequences(seq_len, n=n, seed=seed, output_format=output_format),
        stub.generate_random_sequences(seq_len, n=n, seed=seed, output_format=output_format),
    )


@needs_grelu
@pytest.mark.parametrize("seqs", [["AC", "GT"], ["AC", "GTT"], ["A"]])
def test_check_equal_lengths_matches_on_non_empty_input(seqs):
    import grelu.sequence.utils as real

    from tests import grelu_stub as stub

    assert bool(real.check_equal_lengths(seqs)) == bool(stub.check_equal_lengths(seqs))


@needs_grelu
@pytest.mark.parametrize("name", ["divide", "subtract"])
@pytest.mark.parametrize("tensor", [True, False])
def test_compare_func_resolves_to_the_same_object(name, tensor):
    import grelu.transforms.prediction_transforms as real

    from tests import grelu_stub as stub

    assert real.get_compare_func(name, tensor=tensor) is stub.get_compare_func(
        name, tensor=tensor
    )


@needs_grelu
@pytest.mark.parametrize("compare_func", ["divide", "subtract"])
def test_specificity_records_the_arguments_grelu_resolves(compare_func):
    """The attributes a test can observe on the transform agree with gReLU.

    Task indices rather than names, because gReLU needs a model to turn names
    into indices and the stand-in has no model.
    """
    import grelu.transforms.prediction_transforms as gpt

    from tests import grelu_stub as stub

    kwargs = dict(on_tasks=[0], off_tasks=[1], off_weight=0.5, off_thresh=0.1,
                  compare_func=compare_func)
    real = gpt.Specificity(**kwargs)
    stand_in = stub.Specificity(**kwargs)

    assert stand_in.compare_func is real.compare_func
    assert stand_in.compare_func_numpy is real.compare_func_numpy
    assert stand_in.tasks == real.tasks
    assert stand_in.off_weight == real.off_weight
    assert stand_in.off_thresh == real.off_thresh


@pytest.mark.parametrize(
    "call",
    [
        lambda m: m.intervals_to_strings(None),
        lambda m: m.load_model(),
        lambda m: m.evolve(),
        lambda m: m.Specificity(on_tasks=[0])(None),
    ],
)
def test_unreimplemented_helpers_refuse_rather_than_return_a_number(call):
    """Nothing that needs a model or a genome returns a plausible value."""
    from tests import grelu_stub as stub

    with pytest.raises(NotImplementedError, match="grelu_stub"):
        call(stub)
