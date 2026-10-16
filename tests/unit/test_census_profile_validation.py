"""Fail-closed unit checks for Census profile receipts."""
import copy

import pytest

from scripts.census_profile_validation import validate_expression_result


def _result():
    return {
        "n_cells_matching": 100,
        "n_cells": 64,
        "genes": [{"feature_id": "ENSG1", "mean": 2.0, "variance": 1.5}],
        "sample_joinids_sha256": "a" * 64,
        "sampling_method": "uniform_without_replacement",
    }


def test_accepts_complete_finite_result():
    validate_expression_result(_result(), ["ENSG1"], 64)


@pytest.mark.parametrize("mutate", [
    lambda x: x.update(genes=[]),
    lambda x: x["genes"][0].update(feature_id="ENSG_UNKNOWN"),
    lambda x: x["genes"][0].update(mean=float("nan")),
    lambda x: x["genes"][0].update(variance=None),
    lambda x: x.update(n_cells=63),
    lambda x: x.update(sample_joinids_sha256="not-a-digest"),
])
def test_rejects_missing_unknown_nonfinite_or_malformed_result(mutate):
    result = copy.deepcopy(_result())
    mutate(result)
    with pytest.raises(AssertionError):
        validate_expression_result(result, ["ENSG1"], 64)
