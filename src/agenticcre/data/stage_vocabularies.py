"""Validated model-head stage vocabularies, independent of source sampling stages.

These values identify checkpoint task-table axes, not every stage collected by
an atlas. Whitespace in the DanioCell V3 stage.group column is significant.
"""
from copy import deepcopy

ZEBRAHUB_DECIMA_TIMEPOINTS = [
    "10hpf", "12hpf", "14hpf", "16hpf", "19hpf",
    "24hpf", "2dpf", "3dpf", "5dpf", "10dpf",
]
DANIOCELL_STAGE_GROUPS = [
    "  3-4", "  5-6", "  7-9", " 10-12", " 14-21", " 24-34", " 36-46",
    " 48-58", " 60-70", " 72-82", " 84-94", " 96-106", "108-118", "120",
]
DANIOCELL_TOTAL_HEADS = 1047
DANIOCELL_N_LABELS = 153

_MODEL_STAGE_AXES = {
    "zebrahub-decima-v2": {
        "kind": "model_heads", "model": "Decima", "task_schema": "V2",
        "column": "timepoint", "values": ZEBRAHUB_DECIMA_TIMEPOINTS,
        "n_heads": 304, "n_labels": 154,
        "provenance": {
            "source": "checkpoint hyper_parameters.data_params.tasks and sibling data_out_*.h5ad obs",
            "validation": "304 task rows identical; validated 2026-08-11",
            "regression_test": "tests/unit/test_stage_vocabularies.py::test_literal_matches_the_live_checkpoint",
        },
    },
    "daniocell-decima-v3": {
        "kind": "model_heads", "model": "Decima", "task_schema": "V3",
        "column": "stage.group", "values": DANIOCELL_STAGE_GROUPS,
        "n_heads": DANIOCELL_TOTAL_HEADS, "n_labels": DANIOCELL_N_LABELS,
        "provenance": {
            "source": "checkpoint task tables (pretrained rep0/rep1 and random initialization)",
            "validation": "identical 1047 heads, 14 stages and 153 labels across three checkpoints",
            "regression_test": "tests/unit/test_stage_vocabularies.py::test_daniocell_literal_matches_the_live_checkpoint",
        },
    },
}


def model_stage_axis(vocabulary: str) -> dict:
    """Return a fresh versioned axis; reject unknown versions rather than guessing."""
    if not isinstance(vocabulary, str) or vocabulary not in _MODEL_STAGE_AXES:
        raise ValueError(f"Unknown model stage vocabulary {vocabulary!r}")
    return {"vocabulary": vocabulary, **deepcopy(_MODEL_STAGE_AXES[vocabulary])}
