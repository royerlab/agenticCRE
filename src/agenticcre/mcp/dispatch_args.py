"""Arguments that belong to one backend of a model dispatcher tool.

predict_activity, filter_celltypes, list_celltypes and optimize_sequence each
advertise one input schema. The schema holds the Decima parameters and the gReLU
parameters together, and the ``model`` argument picks the backend. The functions
behind the tools take no **kwargs, so a key that belongs to the other backend
raises TypeError when it reaches the call. On the scheduler route the registry
turns that TypeError into a soft ``{"error": ...}`` result. The caller then sees
a partial answer and no rejection.

This module drops the keys that are foreign to the chosen backend. The tool
reports them in its result as ``ignored_args``, so the caller learns that they
had no effect. Only keys named in a table below are dropped. A misspelled key is
in no table and still raises TypeError.

Each dispatcher family has one table:

- OPTIMIZATION_KEYS for optimize_sequence.
- PREDICTION_KEYS for predict_activity, filter_celltypes and list_celltypes.

Both optimizers take ``target_celltype`` and ``seed``. The gReLU prediction
functions do not take ``target_celltype``, so PREDICTION_KEYS lists it as
Decima-only. That table also retains its existing filtering of ``seed`` on
the Decima prediction path, where no random initialization takes place.
tests/unit/test_dispatch_args.py checks both tables against the real signatures.
"""

from typing import Any, FrozenSet, List, MutableMapping, NamedTuple, Sequence

# The two model names that select Decima. Every other name takes the gReLU side.
DECIMA_MODELS = ("decima", "daniodecima")


class BackendKeys(NamedTuple):
    """The keys that only one backend of a dispatcher family takes."""

    decima_only: FrozenSet[str]
    grelu_only: FrozenSet[str]


OPTIMIZATION_KEYS = BackendKeys(
    decima_only=frozenset({
        "timepoint", "cargo_seq", "fp_name", "insertion_site", "include_utr", "_reporter_cassette",
        "legacy_scaffold", "softmin_beta", "temporal_pattern", "timepoints",
        "lambda_offtarget", "lambda_pattern", "lambda_smooth", "lambda_magnitude",
        # grelu_optimize has no ratio_epsilon parameter (checked against its
        # signature), so passing it through would be a TypeError. It is dropped and
        # reported in ignored_args like every other Decima-only key.
        "peak_timepoint", "ratio_epsilon",
    }),
    grelu_only=frozenset({
        "organism", "off_target_celltypes", "element_window", "batch_size", "device",
    }),
)

PREDICTION_KEYS = BackendKeys(
    decima_only=OPTIMIZATION_KEYS.decima_only | {"return_full", "target_celltype"},
    grelu_only=OPTIMIZATION_KEYS.grelu_only | {
        # Numeric seeds are shared by the optimizers. Preserve prediction
        # dispatchers' existing handling of this unused key.
        "seed",
        "celltypes", "aggregate_length", "contains", "assay", "max_rows",
    },
)


def drop_other_backend_args(
    model: str, payload: MutableMapping[str, Any], keys: BackendKeys,
) -> List[str]:
    """Remove the keys that the backend behind ``model`` does not take.

    ``payload`` changes in place. The result lists the removed keys in sorted
    order, ready for ``report_ignored_args``. An unknown model name takes the
    gReLU branch here. The caller rejects the name afterwards.
    """
    foreign = keys.grelu_only if model in DECIMA_MODELS else keys.decima_only
    dropped = sorted(key for key in payload if key in foreign)
    for key in dropped:
        del payload[key]
    return dropped


def report_ignored_args(result: Any, dropped: Sequence[str], model: str) -> Any:
    """Name the dropped keys in ``result`` and return ``result``.

    Nothing changes when no key was dropped or when ``result`` is not a dict.
    """
    if dropped and isinstance(result, dict):
        result["ignored_args"] = list(dropped)
        result["ignored_args_reason"] = (
            f"not supported by model={model!r} and dropped before the call; "
            "passing them had no effect"
        )
    return result
