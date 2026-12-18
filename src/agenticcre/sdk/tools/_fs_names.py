"""Path-safe tokens for arguments that an auto-named trajectory CSV interpolates.

``target_celltype`` and ``timepoint`` both accept a string or a list. An
auto-named CSV that f-strings either one raw puts the Python repr in the path.
Measured twice:

* 2026-09-17, a four-bin DanioCell request through the decima optimizer::

      optimization_history_decima_midbrain-hindbrain boundary_[' 10-12',
      ' 14-21', ' 24-34', ' 36-46']_20260917_170655.csv

* 2026-12-18, a single-stage request through the Ledidi optimizer::

      optimization_history_ledidi_notochord_['24hpf']_20261218_114835.csv

Both names are legal on Linux and on macOS, so nothing raised either time. A
quoted bracket in a path is a hazard for any later glob or copy, and the padded
spelling that ``_normalize_stage`` strips everywhere else comes back in the
name. Two spellings of one run also stop comparing equal, so a run cannot be
found again from the arguments that produced it.

``_fs_token`` was written for the first case and lived in ``decima_tools``,
where it reached one of the four optimizers that auto-name a CSV. It lives here
now so the other three can call the same function. A plain unpadded string
passes through unchanged, so every single-stage filename written before this
module existed is byte-identical to the one written after it. That equality is
asserted in
``tests/unit/test_stage_list_surface.py::test_filename_is_byte_identical_for_a_single_stage_string``
and in
``tests/unit/test_result_scoring_context.py::test_a_plain_string_request_keeps_the_pre_change_filename``.
A space in a cell type is part of that equality and SURVIVES into the
filename: the string branch below only strips. Only a list argument is
tokenised.
"""

import hashlib
from typing import List, Optional, Union

_TOKEN_MAX_LEN = 40


def _safe_part(raw: str) -> str:
    """One list element as a path-safe fragment: spaces to '_', rest dropped."""
    text = str(raw).strip().replace(" ", "_")
    return "".join(c for c in text if c.isalnum() or c in "._-")


def _fs_token(
    value: Optional[Union[str, List[str]]],
    max_len: int = _TOKEN_MAX_LEN,
    fallback: str = "unset",
) -> str:
    """Short, deterministic, path-safe token for a str-or-list argument.

    A string returns itself minus padding. A list is de-duplicated in caller
    order, each element sanitised, and joined with '+', which stays readable
    for four bins:
    [' 10-12', ' 14-21', ' 24-34', ' 36-46'] -> '10-12+14-21+24-34+36-46'.
    A join longer than `max_len` collapses to a count plus an md5 prefix of
    that same join, so the token stays short and stays identical for identical
    input.
    """
    if value is None:
        return fallback
    if isinstance(value, str):
        return value.strip() or fallback
    names: List[str] = []
    for item in value:
        part = _safe_part(item)
        if part and part not in names:
            names.append(part)
    if not names:
        return fallback
    joined = "+".join(names)
    if len(joined) <= max_len:
        return joined
    digest = hashlib.md5(joined.encode("utf-8")).hexdigest()[:8]
    return f"{len(names)}x_{digest}"
