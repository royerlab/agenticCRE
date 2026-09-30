"""A pure-torch stand-in for the few gReLU helpers the unit suite needs.

Why this exists
---------------
Eight unit test modules guarded themselves with
``pytest.importorskip("grelu")``. ``grelu`` is declared nowhere in
``pyproject.toml``, so CI never installed it and reported a green summary that
did not name the tests it had dropped. Six of the eight carried the guard at
module level and collected nothing. That is 120 tests, measured in this
worktree as the difference between 1584 collected at 5a1ac91 and 1704 with
those six restored, and they are the numeric core: the optimizers, the Ledidi
encoder and the Decima cell-type guard. The other two,
``test_objective_strictness.py`` and ``test_scaffold_placement.py``, call
``importorskip`` inside a test body, so CI collected their 13 and 6 tests and
skipped 3 of them at run time.

gReLU is a conda-only package that pulls a GPU stack, so it does not belong in
the base dependencies of this package. The helpers those tests reach are small
and pure, so this module reimplements them on numpy and torch, which the
package already depends on.

Fidelity
--------
The format, mutate and utils functions below are transcriptions of the gReLU
implementations they replace. ``tests/unit/test_grelu_stub.py`` runs each one
side by side with the installed gReLU package and compares the value, the shape
and the dtype. Against ``grelu`` 1.1.0, the version in the gReLu conda env on
this machine, all 79 gReLU-dependent tests in that module pass: 78 comparisons
and one check that the run is against gReLU and not this stand-in. The
comparisons cover the strings "ACGT", "NNNN", "ACGTN", "AAAA", "TGCANACGT" and
"ACGTACGTAC", the batch ["ACGTN", "NNNNN", "ACGTA"], both values of
``add_batch_axis``, the ``mutate`` alleles "G", "GG", "N", 2 and [2, 3] at four
positions, and seeds 0, 1 and 42 for ``generate_random_sequences`` in all three
output formats.

Four differences are known, and none is reached by the tests that use this
module. They were observed against ``grelu`` 1.1.0 on 2026-09-11 and are not
asserted by the parity tests, which would then break on a gReLU upgrade:

1. ``one_hot_to_indices`` on a sequence of length 1. gReLU indexes a numpy
   array with a torch mask, and numpy reads a one-element torch tensor as an
   integer index, so gReLU raises ``IndexError``. This module converts the mask
   to numpy first and returns index 4.
2. ``check_equal_lengths([])`` returns True here and False in gReLU. gReLU also
   accepts a DataFrame of genomic intervals; this module takes strings only.
3. ``get_compare_func`` here resolves "divide" and "subtract" only and raises
   ``ValueError`` on any other name. gReLU also resolves "log2FC" and raises
   ``NotImplementedError``. For "divide" this module returns the same function
   object gReLU returns, and the same holds for "subtract"; the two names
   resolve to different objects, as they must.
4. ``Specificity`` is not a transcription. See its own docstring.

``intervals_to_strings``, ``load_model`` and ``evolve`` are not reimplemented
and were not compared against anything. They raise ``NotImplementedError``.

The point is to run the same assertions CI was skipping, so a stand-in that
merely made them pass would be worse than the skip. Two rules keep that honest:

1. ``ensure_grelu()`` installs the stand-in for one reason only: gReLU is not
   installed, which it reads as ``ModuleNotFoundError`` naming the top-level
   ``grelu``. A gReLu-env run therefore still tests against gReLU itself, and
   an installed gReLU that fails to import raises rather than being replaced.
2. Anything that cannot be reimplemented without a model or a genome raises
   ``NotImplementedError`` naming this module, rather than returning a
   plausible-looking value.

Usage, in place of the old skip guard::

    from tests.grelu_stub import ensure_grelu

    ensure_grelu()
"""

from __future__ import annotations

import sys
import types

from typing import Callable, List, Optional, Sequence, Union

import numpy as np

# Channel order and index table, copied from grelu.sequence.format. 'N' maps to
# index 4, which the one-hot step drops, so an N becomes an all-zero column.
STANDARD_BASES: List[str] = ["A", "C", "G", "T"]
BASE_TO_INDEX_HASH = {"A": 0, "C": 1, "G": 2, "T": 3, "N": 4}
ALLOWED_BASES: List[str] = ["A", "C", "G", "T", "N"]
INDEX_TO_BASE_HASH = {0: "A", 1: "C", 2: "G", 3: "T", 4: "N"}


# --------------------------------------------------------------------------
# grelu.sequence.format
# --------------------------------------------------------------------------

def strings_to_indices(
    strings: Union[str, Sequence[str]], add_batch_axis: bool = False
) -> np.ndarray:
    """Integer-encode one sequence or a batch of equal-length sequences."""
    if isinstance(strings, str):
        arr = np.array([BASE_TO_INDEX_HASH[b] for b in strings], dtype=np.int8)
        return np.expand_dims(arr, 0) if add_batch_axis else arr

    lengths = {len(s) for s in strings}
    assert len(lengths) <= 1, "All input sequences must have the same length."
    return np.stack(
        [np.array([BASE_TO_INDEX_HASH[b] for b in s], dtype=np.int8) for s in strings]
    )


def indices_to_one_hot(indices: np.ndarray, add_batch_axis: bool = False):
    """One-hot encode integer-encoded sequences as float32, channels first."""
    import torch

    from torch.nn.functional import one_hot as _one_hot

    indices = np.asarray(indices)
    if indices.ndim == 1:
        out = (
            _one_hot(torch.LongTensor(indices.copy()), num_classes=5)[:, :4]
            .T.type(torch.float32)
        )  # (4, L)
        return out.unsqueeze(0) if add_batch_axis else out

    return (
        _one_hot(torch.LongTensor(indices.copy()), num_classes=5)[:, :, :4]
        .swapaxes(1, 2)
        .type(torch.float32)
    )  # (B, 4, L)


def strings_to_one_hot(
    strings: Union[str, Sequence[str]], add_batch_axis: bool = False
):
    """One-hot encode DNA. Shape is (4, L), or (B, 4, L) for a batch."""
    return indices_to_one_hot(strings_to_indices(strings, add_batch_axis=add_batch_axis))


def one_hot_to_indices(one_hot) -> np.ndarray:
    """Read integer indices back out of a one-hot tensor.

    An all-zero column is an N, not an A. argmax alone returns 0 for it, so the
    second step rewrites those positions to index 4, as gReLU does.
    """
    import torch

    t = one_hot if isinstance(one_hot, torch.Tensor) else torch.as_tensor(one_hot)
    indices = t.argmax(axis=-2).numpy().astype(np.int8)
    indices[t.max(axis=-2).values.numpy() == 0] = 4
    return indices


def indices_to_strings(indices: np.ndarray) -> Union[str, List[str]]:
    """Decode integer indices to a string, or a list of strings for a batch."""
    indices = np.asarray(indices)
    if indices.ndim == 1:
        return "".join(INDEX_TO_BASE_HASH[int(i)] for i in indices)
    return ["".join(INDEX_TO_BASE_HASH[int(i)] for i in row) for row in indices]


def one_hot_to_strings(one_hot) -> Union[str, List[str]]:
    """Decode a one-hot tensor to a string, or a list of strings for a batch."""
    return indices_to_strings(one_hot_to_indices(one_hot))


def get_input_type(seq) -> str:
    """Name the encoding of a sequence: strings, indices or one_hot."""
    if isinstance(seq, str):
        return "strings"
    if isinstance(seq, (list, tuple)) and seq and isinstance(seq[0], str):
        return "strings"
    arr = np.asarray(seq)
    if arr.ndim >= 2 and arr.shape[-2] == 4:
        return "one_hot"
    return "indices"


def intervals_to_strings(*args, **kwargs):
    """Not reimplemented: needs an indexed genome FASTA."""
    raise NotImplementedError(
        "tests.grelu_stub does not reimplement grelu.sequence.format."
        "intervals_to_strings, which reads an indexed genome FASTA. A test that "
        "needs it must install grelu or supply its own sequences."
    )


# --------------------------------------------------------------------------
# grelu.sequence.mutate
# --------------------------------------------------------------------------

def mutate(
    seq: Union[str, np.ndarray],
    allele: Union[str, int],
    pos: Optional[int] = None,
    input_type: Optional[str] = None,
):
    """Substitute ``allele`` into ``seq`` at ``pos``, or at the centre."""
    input_type = input_type or get_input_type(seq)

    try:
        allele_len = len(allele)
    except TypeError:
        allele = [allele]
        allele_len = 1

    if pos is None:
        pos = int(np.floor(len(seq) / 2 - len(allele) / 2))

    if input_type == "strings":
        return seq[:pos] + allele + seq[pos + allele_len:]
    if input_type == "indices":
        return np.concatenate([seq[:pos], allele, seq[pos + allele_len:]])
    raise ValueError("Input should be a string or an integer encoded sequence")


# --------------------------------------------------------------------------
# grelu.sequence.utils
# --------------------------------------------------------------------------

def check_equal_lengths(seqs: Sequence[str]) -> bool:
    """Report whether every sequence has the same length."""
    return len({len(s) for s in seqs}) <= 1


def generate_random_sequences(
    seq_len: int,
    n: int = 1,
    seed: Optional[int] = None,
    output_format: str = "indices",
):
    """Draw ``n`` uniform random sequences of length ``seq_len``.

    The draw matches gReLU exactly (``RandomState(seed).randint(0, 4, n *
    seq_len)`` reshaped to ``(n, seq_len)``), so a seeded test gets the same
    sequences either way.
    """
    rng = np.random.RandomState(seed)
    seqs = rng.randint(0, 4, n * seq_len).astype(np.int8).reshape(n, seq_len)

    if output_format == "indices":
        return seqs
    if output_format == "strings":
        return indices_to_strings(seqs)
    if output_format == "one_hot":
        return indices_to_one_hot(seqs)
    raise ValueError(f"unknown output_format {output_format!r}")


# --------------------------------------------------------------------------
# grelu.transforms.prediction_transforms
# --------------------------------------------------------------------------

def get_compare_func(func: Union[str, Callable], tensor: bool = True) -> Callable:
    """Resolve a comparison name to the callable gReLU would use."""
    if callable(func):
        return func
    if tensor:
        import torch

        table = {"divide": torch.divide, "subtract": torch.subtract}
    else:
        table = {"divide": np.divide, "subtract": np.subtract}
    if func not in table:
        raise ValueError(f"unknown compare_func {func!r}")
    return table[func]


class Specificity:
    """Constructor-compatible stand-in for grelu's Specificity transform.

    This class is not a transcription. gReLU builds two ``Aggregate``
    transforms and needs a model to turn task names into indices; this class
    records the constructor arguments instead. ``GReLUTools.optimize_sequence``
    builds one of these and hands it straight to ``grelu.design.evolve``, which
    every test patches, so only the recorded arguments are observable.

    ``compare_func`` is resolved to a callable exactly as gReLU resolves it, so
    an assertion about that attribute means the same thing against the stand-in
    and against the real package. Checked against ``grelu`` 1.1.0 for task
    indices: ``compare_func``, ``compare_func_numpy``, ``tasks``, ``off_weight``
    and ``off_thresh`` agree. ``length_aggfunc`` does not; gReLU resolves it to
    a callable and this class keeps the name it was given. Scoring needs a
    model, so ``__call__`` refuses.
    """

    def __init__(
        self,
        on_tasks,
        off_tasks=None,
        on_aggfunc: Union[str, Callable] = "mean",
        off_aggfunc: Union[str, Callable] = "mean",
        off_weight: Optional[float] = 1.0,
        off_thresh: Optional[float] = None,
        positions: Optional[List[int]] = None,
        length_aggfunc: Union[str, Callable] = "sum",
        compare_func: Union[str, Callable] = "divide",
        model: Optional[Callable] = None,
    ) -> None:
        self.on_tasks = on_tasks
        self.off_tasks = off_tasks
        self.on_aggfunc = on_aggfunc
        self.off_aggfunc = off_aggfunc
        self.off_weight = off_weight
        self.off_thresh = off_thresh
        self.positions = positions
        self.length_aggfunc = length_aggfunc
        self.compare_func = get_compare_func(compare_func, tensor=True)
        self.compare_func_numpy = get_compare_func(compare_func, tensor=False)
        self.compare_func_name = compare_func
        self.model = model
        self.tasks = list(on_tasks) + list(off_tasks or [])

    def __call__(self, *args, **kwargs):
        raise NotImplementedError(
            "tests.grelu_stub.Specificity does not score predictions; it only "
            "records the arguments grelu.design.evolve was given. Install grelu "
            "to exercise the real transform."
        )


# --------------------------------------------------------------------------
# grelu.resources / grelu.design
# --------------------------------------------------------------------------

def load_model(*args, **kwargs):
    """Not reimplemented: downloads and loads a trained checkpoint."""
    raise NotImplementedError(
        "tests.grelu_stub does not reimplement grelu.resources.load_model, "
        "which downloads a trained checkpoint. Every unit test that reaches it "
        "patches it; an unpatched call is a test bug, not a missing feature."
    )


def evolve(*args, **kwargs):
    """Not reimplemented: runs directed evolution against a real model."""
    raise NotImplementedError(
        "tests.grelu_stub does not reimplement grelu.design.evolve, which runs "
        "directed evolution against a real model. Every unit test that reaches "
        "it patches it; an unpatched call is a test bug, not a missing feature."
    )


def scan_sequences(*args, **kwargs):
    """Not reimplemented: scans sequences against real JASPAR position-weight matrices.

    Present so that `monkeypatch.setattr("grelu.interpret.motifs.scan_sequences", ...)`
    can resolve its dotted target. pytest imports the module to resolve a string
    target, so without this entry the patch call raises ModuleNotFoundError before
    the test body runs, which is what took nine tests in
    tests/unit/test_jaspar_real_api.py red on plain-pip CI.

    It raises rather than returning plausible hits on purpose. The tests that reach
    this guard against FABRICATED motif output -- p-values underflowing to zero,
    hits scored over ambiguous N bases, counts emitted without a basis. A stand-in
    that invented hits would be the defect those tests exist to catch.
    """
    raise NotImplementedError(
        "tests.grelu_stub does not reimplement grelu.interpret.motifs.scan_sequences, "
        "which scans against real JASPAR matrices. Every unit test that reaches it "
        "patches it; an unpatched call is a test bug, not a missing feature. A test "
        "that needs REAL scanning belongs behind @requires_grelu."
    )


# --------------------------------------------------------------------------
# installation
# --------------------------------------------------------------------------

_MODULE_CONTENTS = {
    "grelu": {},
    "grelu.sequence": {},
    "grelu.sequence.format": {
        "STANDARD_BASES": STANDARD_BASES,
        "ALLOWED_BASES": ALLOWED_BASES,
        "BASE_TO_INDEX_HASH": BASE_TO_INDEX_HASH,
        "INDEX_TO_BASE_HASH": INDEX_TO_BASE_HASH,
        "strings_to_indices": strings_to_indices,
        "indices_to_one_hot": indices_to_one_hot,
        "strings_to_one_hot": strings_to_one_hot,
        "one_hot_to_indices": one_hot_to_indices,
        "indices_to_strings": indices_to_strings,
        "one_hot_to_strings": one_hot_to_strings,
        "get_input_type": get_input_type,
        "intervals_to_strings": intervals_to_strings,
    },
    "grelu.sequence.mutate": {"mutate": mutate},
    "grelu.sequence.utils": {
        "check_equal_lengths": check_equal_lengths,
        "generate_random_sequences": generate_random_sequences,
    },
    "grelu.transforms": {},
    "grelu.transforms.prediction_transforms": {
        "Specificity": Specificity,
        "get_compare_func": get_compare_func,
    },
    "grelu.resources": {"load_model": load_model},
    "grelu.design": {"evolve": evolve},
    # Added 2026-09-21. tests/unit/test_jaspar_real_api.py patches
    # "grelu.interpret.motifs.scan_sequences" by DOTTED STRING, and pytest
    # imports the module to resolve that. The table previously declared no
    # grelu.interpret, so `import grelu` succeeded while `import
    # grelu.interpret` failed -- which is why CI reported
    # "No module named 'grelu.interpret'" and not "No module named 'grelu'".
    "grelu.interpret": {},
    "grelu.interpret.motifs": {"scan_sequences": scan_sequences},
}

_BANNER = (
    "stand-in for gReLU installed by tests/grelu_stub.py; the real package is "
    "not importable in this environment"
)


def _install() -> None:
    """Register the stand-in modules in ``sys.modules``."""
    for name, contents in _MODULE_CONTENTS.items():
        mod = types.ModuleType(name)
        mod.__doc__ = _BANNER
        mod.__path__ = []  # mark as a package so submodule imports resolve
        mod.__agenticcre_grelu_stub__ = True
        for key, value in contents.items():
            setattr(mod, key, value)
        sys.modules[name] = mod

    # Attach each child to its parent so `import grelu.sequence.format` leaves
    # `grelu.sequence.format` reachable as an attribute, the way a real package
    # would.
    for name in _MODULE_CONTENTS:
        if "." not in name:
            continue
        parent, _, leaf = name.rpartition(".")
        setattr(sys.modules[parent], leaf, sys.modules[name])


def is_stub() -> bool:
    """Report whether the currently importable ``grelu`` is the stand-in."""
    mod = sys.modules.get("grelu")
    return bool(mod is not None and getattr(mod, "__agenticcre_grelu_stub__", False))


def ensure_grelu() -> str:
    """Make ``grelu`` importable and report which implementation is in use.

    Eight test modules call this at import time. The first call on a runner
    without gReLU installs the stand-in; every later call in the same process
    then finds it in ``sys.modules`` and imports it. So the answer comes from
    ``is_stub()`` and not from whether this call did the installing.

    Only one failure justifies the stand-in: ``ModuleNotFoundError`` for the
    top-level name ``grelu``, which means gReLU is not installed. Any other
    import failure means gReLU is installed and cannot be imported, and this
    function raises instead of substituting. Substituting there would run the
    whole suite against the stand-in and report a green summary, which is the
    failure shape this module exists to remove.

    Returns:
        "real" when ``grelu`` is the gReLU package, "stub" when it is the
        stand-in in this module.

    Raises:
        ImportError: when gReLU is installed and its import failed.
    """
    try:
        import grelu  # noqa: F401
    except ModuleNotFoundError as exc:
        if exc.name == "grelu":
            _install()
            return "stub"
        raise ImportError(
            f"gReLU is installed here, but importing it failed: no module "
            f"named {exc.name!r}. The stand-in in tests/grelu_stub.py was not "
            f"installed, because running the suite against it would report a "
            f"green summary for a broken gReLU. Install the missing module, "
            f"or uninstall gReLU to run against the stand-in on purpose."
        ) from exc
    except ImportError as exc:
        raise ImportError(
            f"gReLU is installed here, but importing it raised "
            f"{type(exc).__name__}: {exc}. The stand-in in "
            f"tests/grelu_stub.py was not installed, because running the "
            f"suite against it would report a green summary for a broken "
            f"gReLU. Repair the environment, or uninstall gReLU to run "
            f"against the stand-in on purpose."
        ) from exc
    return "stub" if is_stub() else "real"
