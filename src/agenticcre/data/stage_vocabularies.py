"""Validated model-head stage vocabularies, independent of source sampling stages.

These values identify checkpoint task-table axes, not every stage collected by
an atlas.

WHITESPACE, AND WHAT THE RUNTIME ACTUALLY DOES. The DanioCell V3 stage.group
values are stored right-aligned, so the literal below keeps the padding the
atlas publishes (" 24-34"). An earlier version of this note said the whitespace
"is significant", which describes the opposite of the runtime and is why a test
now asserts that wording is gone.

`ZebrafishDecimaTools._load_model` strips whitespace from every object column of
`task_df` (the strip loop, the only `strip()` in
src/agenticcre/tools/zebrafish_decima_tools.py), so the stored stage values are
UNPADDED by the time anything compares them. Handing a padded " 24-34" to a tool
that compared its argument raw therefore matched ZERO heads and raised "No tasks
found" -- measured on the rep0 head table: " 24-34" gave 0 rows, "24-34" gave 91.

Both spellings now resolve. `_normalize_stage` and `_stage_mask` in
zebrafish_decima_tools.py strip BOTH sides at every comparison site and accept
one stage, a list, or None, so the padded strings below are safe to copy
verbatim and so are their stripped forms. Compare stripped, report as written.
What is still NOT interchangeable is the vocabulary itself: "24hpf" is a
Zebrahub string and matches no DanioCell head in either spelling.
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

# 153 counts RAW `identity.super` strings and includes a whitespace duplicate:
# 'retinal progenitors ' with a trailing space sits beside 'retinal progenitors'.
# The number of distinct BIOLOGICAL labels is 152. Measured on the rep0 head
# table: nunique() is 153 raw and 152 after .str.strip(). Keep both, and never
# print 153 as a cell type count.
DANIOCELL_N_LABELS = 153
DANIOCELL_N_LABELS_DISTINCT = 152

# The four stage bins that fall entirely inside 10-48 hpf. " 48-58" straddles
# the endpoint and is excluded. 274 of the 1047 heads sit in these four bins.
DANIOCELL_STAGES_10_48_HPF = [
    s for s in DANIOCELL_STAGE_GROUPS
    if s.strip() in ("10-12", "14-21", "24-34", "36-46")
]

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
