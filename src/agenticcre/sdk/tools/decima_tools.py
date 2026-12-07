"""
Decima Tool Wrappers for Claude Agent SDK Integration.

This module provides simple Python function wrappers around ZebrafishDecimaTools.
These wrappers are designed to work with the Anthropic API tool calling feature.

Key components:
1. Tool functions: decima_predict, decima_filter_tasks, decima_optimize
2. Tool schemas: DECIMA_TOOL_SCHEMAS for Anthropic API
3. Tool dispatcher: handle_tool_call() for routing tool calls

Usage:
    from agenticcre.sdk.tools.decima_tools import (
        decima_predict,
        decima_optimize,
        DECIMA_TOOL_SCHEMAS,
        handle_tool_call
    )

    # Direct function call (EBFP cargo is used by default)
    result = decima_predict("ATCGATCG...")

    # Via dispatcher (for API integration)
    result = handle_tool_call("decima_predict", {"sequence": "ATCGATCG..."})

    # Get schemas for Anthropic API
    tools = DECIMA_TOOL_SCHEMAS
"""

import hashlib
import json
import os

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np

from agenticcre.construct.reporter_import import ReporterCassette, reporter_cassette_from_env
from agenticcre.data import paths
from agenticcre.sdk.tools._opt_cap import clamp_opt_iterations


# =============================================================================
# EBFP CARGO SEQUENCE (717bp)
# =============================================================================
# Enhanced Blue Fluorescent Protein coding sequence used in zebrafish reporter
# constructs. The Decima model was trained on constructs with this cargo downstream
# of the enhancer element. Predictions without EBFP cargo yield different per-celltype
# scores and ISM trajectories, leading to non-reproducible results vs baseline.
#
# Source: 02_evolve_with_start_sequence.py (the baseline directed-evolution
# scripts; contributor credit is in AUTHORS and CITATION.cff)
EBFP_CARGO_SEQ = (
    'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAAC'
    'GGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCT'
    'GCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAG'
    'CCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGC'
    'ACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGA'
    'ACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTT'
    'CAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACA'
    'ATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTG'
    'CTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGT'
    'CCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG'
)

# ---------------------------------------------------------------------------
# Stage / cell-type tokens for auto-named trajectory CSVs
# ---------------------------------------------------------------------------
# `target_celltype` and `timepoint` both accept a list now, and the auto-named
# trajectory CSV used to f-string the argument raw. A stage list therefore
# landed in the path as its Python repr. Measured on this tree 2026-09-17, the
# four-bin DanioCell request produced a 116-character name carrying brackets,
# quotes, commas and spaces:
#
#   optimization_history_decima_midbrain-hindbrain boundary_[' 10-12',
#   ' 14-21', ' 24-34', ' 36-46']_20260917_170655.csv
#
# Legal on Linux, so nothing raised, and it put the padded spelling that
# `_normalize_stage` strips everywhere else back into a filename. `_fs_token`
# is the single place that turns either shape into a short, deterministic,
# path-safe token.
#
# A plain string passes through with only its padding removed, so every
# unpadded single-stage filename is byte-identical to the pre-change one
# (asserted in tests/unit/test_stage_list_surface.py).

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
    for this batch's four bins:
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


# Reused verbatim in every agent-facing description that takes a stage, because
# the description is what the agent reads.
STAGE_LIST_DESCRIPTION = (
    "Developmental stage. Accepts ONE stage string, or a LIST of stage "
    "strings. A list runs the multi-target soft-min: every (cell type, stage) "
    "pair becomes its own target group, the objective takes a soft-min over "
    "the per-group gaps so the weakest group drives the score, and every "
    "target group is excluded from the background. A padded stage string and "
    "its trimmed form resolve to the same heads. The stage strings themselves "
    "are appended per call site from the CONFIGURED checkpoint's vocabulary, "
    "so this text never quotes the other checkpoint's spellings."
)

# ---------------------------------------------------------------------------
# Stage defaults and stage validation are CHECKPOINT-AWARE
# ---------------------------------------------------------------------------
# THE DEFECT THIS SECTION EXISTS FOR, measured on this tree 2026-09-17 with the
# DanioCell checkpoint configured (configs/paths.yaml key `decima_checkpoint`,
# hparams.yaml n_tasks=1047):
#
#     >>> tools.filter_celltypes("midbrain-hindbrain boundary")   # default "16hpf"
#     ✓ Filtered tasks for midbrain-hindbrain boundary at 16hpf
#       Target tasks: 0
#       Background tasks: 0
#
# Zero target heads, zero background heads, a tick, and nothing raised. The
# DanioCell stage vocabulary holds hpf RANGES ('10-12', '14-21', ...) and no
# string of the form '<n>hpf', so the hardcoded "16hpf" default matched no row
# on either axis. The same call at the bin that contains 16 hpf returns
# 1 target / 73 background.
#
# Why the zero is worse than an exception: a grounding call that falls back to
# the default comes back green and empty, which reads as "this cell type has no
# head at this stage". The agent then concludes a real cell type is absent and
# moves on. A wrong answer shaped like a clean measurement.
#
# TWO SEPARATE FIXES LIVE HERE, and the second is the one that matters:
#   1. `default_stage()` resolves the default from the CONFIGURED checkpoint, so
#      the window in which the bug can fire narrows to an explicit bad stage.
#   2. `resolve_stage()` refuses a stage that is not in the configured
#      checkpoint's vocabulary, naming the stage and listing the vocabulary. A
#      genuine zero-of-zero (a real stage where the cell type has no head) stays
#      a zero; a wrong stage string is now an error. Without this, fix 1 only
#      moves the failure one keystroke away.
#
# NO THIRD LITERAL. The vocabularies come from their existing single sources,
# `sdk.tools.atlas_tools.DANIOCELL_STAGE_GROUPS` and
# `sdk.prompts.ZEBRAHUB_DECIMA_TIMEPOINTS`. The default is DERIVED from them by
# one rule — "the label whose hpf span contains the anchor hour" — applied to
# both, so it yields " 14-21" on DanioCell and "16hpf" on Zebrahub without
# either string being written here.

# The anchor hour. It is the biological stage the pre-fix hardcoded default
# named ("16hpf"), kept so the default keeps meaning the same developmental
# stage on either checkpoint. It is a number, not a stage string: every stage
# string is derived from a vocabulary.
_DEFAULT_STAGE_ANCHOR_HPF = 16.0

_HOURS_PER_DAY = 24.0


class StageVocabularyError(ValueError):
    """A stage string that matches no head in the configured checkpoint.

    Raised INSTEAD of returning an empty target/background split, because the
    two are indistinguishable to a caller and only one of them is an answer.
    """


class StageOmittedError(StageVocabularyError):
    """A request whose stage set IS the experiment arrived with no stage.

    `resolve_stage` answers an omitted stage with the configured checkpoint's
    default, which is ONE bin (the label whose hpf span contains the anchor
    hour). For a single target that default is the documented contract and the
    result echoes it. For a MULTI-TARGET request it is not a contract, it is a
    silent narrowing: the panel the caller asked for is scored in one bin, the
    soft-min runs over the cell-type axis alone, and the score comes back the
    same shape and the same magnitude as a four-bin one. Nothing in the result
    says which bins were dropped, because none were ever requested.

    Raised INSTEAD of defaulting, with the configured vocabulary listed, so the
    caller names the bins rather than inheriting one.
    """


class StageCheckpointUndeterminedError(ValueError):
    """Which zebrafish Decima checkpoint will load could not be determined.

    Raised when a stage DEFAULT is needed and the checkpoint is unknown. The
    two checkpoints share no stage strings, so a guessed default is wrong half
    the time and fails as a green zero-of-zero rather than as an error.
    """


class _StageUnset:
    """Sentinel: the caller passed no stage at all.

    Distinct from ``None``, which the runtime already reads as "every stage".
    Keeping them apart is what lets a stage default be checkpoint-aware without
    changing what an explicit ``timepoint=None`` means.
    """

    __slots__ = ()

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return "STAGE_UNSET"


STAGE_UNSET = _StageUnset()

# What a stage argument accepts: one stage, a list of stages, None for every
# stage, or the sentinel meaning "resolve the configured checkpoint's default".
StageArg = Union[str, List[str], None, _StageUnset]


def _detect_checkpoint() -> Dict[str, Any]:
    """Which zebrafish Decima checkpoint is configured.

    Thin indirection over `sdk.prompts.detect_zebrafish_checkpoint`, which
    resolves the same `decima_checkpoint` path key the runtime resolves and
    reads `n_tasks` out of that checkpoint's hparams.yaml. Kept as a named
    module-level function so a test can replace it without a checkpoint file.
    """
    from agenticcre.sdk.prompts import detect_zebrafish_checkpoint

    return detect_zebrafish_checkpoint()


def _stage_span_hpf(label: str) -> Optional[Tuple[float, float]]:
    """The (low, high) hours-post-fertilisation span a stage label covers.

    One rule for both vocabularies, which is what keeps the derived default
    from becoming a third hardcoded literal:

        "16hpf"   -> (16.0, 16.0)      Zebrahub, one hour
        "2dpf"    -> (48.0, 48.0)      Zebrahub, days
        " 14-21"  -> (14.0, 21.0)      DanioCell, an hpf RANGE
        "120"     -> (120.0, 120.0)    DanioCell, a bare hour

    Returns None for a label this rule cannot read, so an unparsable label is
    skipped rather than silently mapped to hour zero.
    """
    text = str(label).strip().lower()
    if not text:
        return None
    scale = 1.0
    if text.endswith("hpf"):
        text = text[:-3].strip()
    elif text.endswith("dpf"):
        text = text[:-3].strip()
        scale = _HOURS_PER_DAY
    if "-" in text:
        lo_text, _, hi_text = text.partition("-")
        try:
            lo = float(lo_text.strip()) * scale
            hi = float(hi_text.strip()) * scale
        except ValueError:
            return None
        return (lo, hi) if lo <= hi else (hi, lo)
    try:
        point = float(text) * scale
    except ValueError:
        return None
    return (point, point)


def _stage_covering_hour(vocabulary: List[str], hour: float) -> Optional[str]:
    """The vocabulary label whose hpf span contains `hour`, verbatim.

    Returns the label with its original padding, because the padded DanioCell
    spelling is the one the checkpoint's own task table carries and the one the
    agent-facing text quotes. Returns None when no label covers the hour, which
    is a refusal, not a fallback.
    """
    for label in vocabulary:
        span = _stage_span_hpf(label)
        if span is not None and span[0] <= hour <= span[1]:
            return label
    return None


def _daniocell_stage_groups() -> Optional[List[str]]:
    """The DanioCell stage vocabulary, from its single source of truth."""
    try:
        from agenticcre.sdk.tools.atlas_tools import DANIOCELL_STAGE_GROUPS
    except Exception:  # pragma: no cover - guarded on purpose
        return None
    return list(DANIOCELL_STAGE_GROUPS)


def _zebrahub_timepoints() -> Optional[List[str]]:
    """The Zebrahub stage vocabulary, from its single source of truth."""
    try:
        from agenticcre.sdk.prompts import ZEBRAHUB_DECIMA_TIMEPOINTS
    except Exception:  # pragma: no cover - guarded on purpose
        return None
    return list(ZEBRAHUB_DECIMA_TIMEPOINTS)


def checkpoint_stage_vocabulary() -> Dict[str, Any]:
    """The stage vocabulary and stage default of the CONFIGURED checkpoint.

    Returns a dict with:
      - ``checkpoint``: "daniocell" / "zebrahub" / "undetermined"
      - ``vocabulary``: the stage strings verbatim, or ``[]`` when undetermined
      - ``default``:    the label whose hpf span contains the anchor hour, or
                        ``None`` when undetermined
      - ``reason``:     why detection landed where it did
      - ``ranges``:     True when the labels are hpf ranges (DanioCell), so a
                        caller can say so in agent-facing text

    Never raises: an undetermined checkpoint is a value here and a refusal at
    the point where a default would be handed out.
    """
    detection = _detect_checkpoint()
    checkpoint = detection.get("checkpoint")
    out: Dict[str, Any] = {
        "checkpoint": checkpoint,
        "vocabulary": [],
        "default": None,
        "reason": detection.get("reason", ""),
        "ranges": False,
        "path": detection.get("path"),
    }
    if checkpoint == "daniocell":
        vocabulary = _daniocell_stage_groups()
        out["ranges"] = True
    elif checkpoint == "zebrahub":
        vocabulary = _zebrahub_timepoints()
    else:
        return out
    if not vocabulary:
        out["checkpoint"] = "undetermined"
        out["reason"] = (
            f"the {checkpoint} stage vocabulary could not be imported from its "
            "single source of truth"
        )
        return out
    out["vocabulary"] = vocabulary
    out["default"] = _stage_covering_hour(vocabulary, _DEFAULT_STAGE_ANCHOR_HPF)
    if out["default"] is None:  # pragma: no cover - vocabulary would have to change
        out["reason"] = (
            f"no {checkpoint} stage label covers {_DEFAULT_STAGE_ANCHOR_HPF:g} hpf, "
            "so there is no defensible default"
        )
    return out


def default_stage() -> Optional[str]:
    """The stage default for the configured checkpoint, or None to refuse.

    " 14-21" under DanioCell (the bin that contains 16 hpf), "16hpf" under
    Zebrahub, None when the checkpoint is undetermined.
    """
    return checkpoint_stage_vocabulary()["default"]


def stage_vocabulary_sentence() -> str:
    """The configured checkpoint's stage vocabulary, as agent-facing text.

    Appended to every tool description that takes a stage, because the
    description is what the agent acts on. A description that quotes the other
    checkpoint's spelling sends the agent to strings that match zero heads.
    """
    info = checkpoint_stage_vocabulary()
    if info["checkpoint"] == "undetermined":
        return (
            " CONFIGURED CHECKPOINT NOT DETERMINED (" + str(info["reason"]) +
            "): this tool has no stage default and will REFUSE rather than "
            "guess one. The two zebrafish Decima checkpoints share no stage "
            "strings. Read the live vocabulary with list_celltypes and pass "
            "`timepoint` explicitly."
        )
    # `' 24-34'/'24-34'` for a padded label, `'16hpf'` for an unpadded one. A
    # padded and a trimmed spelling select the same heads, so showing the pair
    # is the shortest way to say so without naming one checkpoint's example in
    # the other's description.
    vocabulary = ", ".join(
        (f"{s!r}/{s.strip()!r}" if s != s.strip() else repr(s))
        for s in info["vocabulary"]
    )
    ranges = (
        " These labels are hpf RANGES, not single hours: no single hour is "
        "expressible on this checkpoint, and a design scored in a bin is a "
        "claim about the whole bin."
        if info["ranges"] else ""
    )
    return (
        f" CONFIGURED CHECKPOINT: {info['checkpoint']}. Its stage vocabulary, "
        f"verbatim and complete ({len(info['vocabulary'])} labels): "
        f"{vocabulary}. Default: {info['default']!r}.{ranges} A stage outside "
        "this vocabulary is REFUSED with an error, not scored as zero."
    )


def checkpoint_head_phrase() -> str:
    """How to describe the zebrafish Decima task axis, for the CONFIGURED model.

    The pre-fix descriptions said "304 zebrafish cell types". 304 is the
    ZEBRAHUB head count, DanioCell has 1047, and on both checkpoints a head is
    a (cell type, stage) pair rather than a cell type, so the phrase was the
    wrong number AND the wrong unit.
    """
    info = checkpoint_stage_vocabulary()
    if info["checkpoint"] == "undetermined":
        return (
            "the configured zebrafish Decima checkpoint's prediction heads "
            "(one head is a cell type x stage pair; WHICH checkpoint is loaded "
            "could not be determined, so read the live vocabulary with "
            "decima_list_celltypes before relying on any label or stage)"
        )
    return (
        f"the {info['checkpoint']} zebrafish Decima checkpoint's prediction "
        "heads (one head is a cell type x stage pair, over "
        f"{len(info['vocabulary'])} stage bins; the panel is sparse, so never "
        "assume a label exists at a given stage)"
    )


# What the schema cannot say in a `default` key. JSON Schema has one default
# per property, and the stage default is CONDITIONAL: it applies to a single
# target and is refused for a multi-target request (see `StageOmittedError`).
# The condition therefore goes in the description, which is the part an agent
# reads. Deliberately quotes NO stage literal: `stage_vocabulary_sentence()`
# already lists the configured vocabulary verbatim, and a literal written here
# would be one checkpoint's spelling in both checkpoints' descriptions.
_STAGE_REQUIRED_FOR_MULTITARGET = (
    " REQUIRED when target_celltype is a LIST of two or more cell types: the "
    "default above applies to a single target only, and a multi-target "
    "request with no stage is REFUSED rather than scored in the one default "
    "bin. State every bin you want scored."
)


def stage_schema_fields(
    description: str,
    multi_target_note: bool = False,
) -> Dict[str, Any]:
    """A JSON-schema `timepoint` property for the configured checkpoint.

    The ``default`` key is OMITTED when the checkpoint is undetermined, so the
    schema cannot advertise a stage nobody has checked. The accepted type stays
    ``["string", "array"]`` at every call site: all twelve tasks in this batch
    pass a stage LIST, and a default change must never narrow the surface back
    to a single string.

    ``multi_target_note`` appends `_STAGE_REQUIRED_FOR_MULTITARGET` and is set
    on the OPTIMIZER schemas only. It adds text; it does not remove the
    ``default`` key, because the default is still what a single-target call
    resolves to and dropping it would advertise "no default" to a caller for
    whom one exists. Left False, this function returns exactly the dict it
    returned before the argument existed.
    """
    info = checkpoint_stage_vocabulary()
    text = description + stage_vocabulary_sentence()
    if multi_target_note:
        text += _STAGE_REQUIRED_FOR_MULTITARGET
    prop: Dict[str, Any] = {
        "type": ["string", "array"],
        "items": {"type": "string"},
        "description": text,
    }
    if info["default"] is not None:
        prop["default"] = info["default"]
    return prop


def _stage_shape(
    value: Union[str, List[str]],
    arg_name: str,
) -> Union[str, List[str]]:
    """Check a stage argument's SHAPE, keeping the caller's spelling.

    Deliberately does NOT strip the returned value. Padding is irrelevant to
    matching — `tools.zebrafish_decima_tools._normalize_stage` and `_stage_mask`
    strip both sides at every comparison — so rewriting the caller's spelling
    would buy nothing and would change what every existing caller gets back in
    `result["timepoint"]` and in an auto-named trajectory CSV. Validation
    compares the STRIPPED form; the value travels on as it was written.

    A ``None`` element is dropped, an empty result is a refusal.
    """
    if isinstance(value, str):
        if not value.strip():
            raise StageVocabularyError(
                f"{arg_name} is an empty string. Pass a stage from the "
                "configured checkpoint's vocabulary, or None for every stage."
                + stage_vocabulary_sentence()
            )
        return value
    if isinstance(value, (list, tuple)):
        stages: List[str] = [
            str(item) for item in value
            if item is not None and str(item).strip()
        ]
        if not stages:
            raise StageVocabularyError(
                f"{arg_name} list holds no usable stage string; pass at least "
                "one, or None for every stage."
                + stage_vocabulary_sentence()
            )
        return stages
    raise StageVocabularyError(
        f"{arg_name} must be a stage string, a list of stage strings, or None "
        f"for every stage; got {type(value).__name__}."
    )


def resolve_stage(
    value: StageArg = STAGE_UNSET,
    arg_name: str = "timepoint",
    require_explicit: bool = False,
    requirement: str = "",
) -> Optional[Union[str, List[str]]]:
    """Resolve a stage argument against the CONFIGURED checkpoint.

    Three inputs, three behaviours:

      - ``STAGE_UNSET`` (the caller passed nothing): return the configured
        checkpoint's default, or raise `StageCheckpointUndeterminedError` when
        the checkpoint is unknown. Refusing beats guessing: the two
        vocabularies share no strings.
      - ``None``: return ``None``, the runtime's "every stage". Not validated,
        because it names no stage.
      - a stage string or list: shape-checked, then every element checked
        against the configured vocabulary. An element that is not in it raises
        `StageVocabularyError` naming the stage and listing the vocabulary.

    The caller's spelling and shape both survive: a padded list in is the same
    padded list out, so the multi-target soft-min path, the returned
    `timepoint` field and the auto-named trajectory CSV are byte-for-byte what
    they were before this check existed. Only a WRONG stage changes behaviour.

    When the checkpoint is undetermined an EXPLICIT stage passes through
    unchecked — there is no vocabulary to check it against, and the caller
    named it deliberately. Only the default is refused.

    ``require_explicit`` turns the first behaviour off: ``STAGE_UNSET`` then
    raises `StageOmittedError` with the vocabulary listed, instead of handing
    back one bin. It changes nothing for ``None`` and nothing for an explicit
    stage, so a caller that names its stages is byte-for-byte unaffected.
    ``requirement`` is the one sentence saying WHY this call cannot take a
    default; it is quoted into the error.
    """
    info = checkpoint_stage_vocabulary()
    if isinstance(value, _StageUnset):
        if require_explicit:
            raise StageOmittedError(
                f"{arg_name} was omitted and this call cannot take a stage "
                f"default. {requirement} Refusing to substitute the "
                f"configured default {info['default']!r}, which is ONE bin: "
                "the run would return a normal-looking score for a panel "
                "nobody asked for, and no field in the result would say which "
                "bins are missing, because none were requested."
                + stage_vocabulary_sentence()
            )
        if info["default"] is None:
            raise StageCheckpointUndeterminedError(
                f"Refusing to supply a default {arg_name}: which zebrafish "
                f"Decima checkpoint will load could not be determined "
                f"({info['reason']}). The two checkpoints share NO stage "
                "strings, so a guessed default matches zero heads and comes "
                "back as a green zero-target/zero-background result instead of "
                f"an error. Pass {arg_name} explicitly, or set "
                "$AGENTICCRE_ZEBRAFISH_CHECKPOINT=daniocell|zebrahub, or "
                "configure the decima_checkpoint path key."
            )
        return info["default"]
    if value is None:
        return None
    stage = _stage_shape(value, arg_name)
    vocabulary = info["vocabulary"]
    if not vocabulary:
        # Undetermined checkpoint, explicit stage: nothing to check it against.
        return stage
    allowed = {s.strip() for s in vocabulary}
    requested = [stage] if isinstance(stage, str) else list(stage)
    # Compared stripped, reported as written.
    unknown = [s for s in requested if s.strip() not in allowed]
    if unknown:
        rendered = ", ".join(repr(s) for s in vocabulary)
        span_hint = (
            " These labels are hpf RANGES; the bin that contains "
            f"{_DEFAULT_STAGE_ANCHOR_HPF:g} hpf is {info['default']!r}, and "
            "there is no single-hour label on this checkpoint."
            if info["ranges"] else ""
        )
        raise StageVocabularyError(
            f"{arg_name}={unknown if len(unknown) > 1 else unknown[0]!r} is "
            f"not in the stage vocabulary of the configured "
            f"{info['checkpoint']} checkpoint, so it matches ZERO prediction "
            "heads. Refused instead of returning an empty target/background "
            "split, which is indistinguishable from 'this cell type has no "
            f"head at this stage'. Valid stages ({len(vocabulary)}), verbatim: "
            f"{rendered}.{span_hint}"
        )
    return stage


def validate_stage_sequence(
    timepoints: List[str],
    arg_name: str = "timepoints",
) -> List[str]:
    """Check a stage TRAJECTORY against the configured vocabulary.

    Keeps order, repeats and the caller's spelling: a temporal pattern asks an
    ordered question and a revisited stage is part of a plateau, so
    de-duplicating one silently shortens the pattern the caller asked for.
    Pairs with `tools.zebrafish_decima_tools._strip_stage_sequence`, which owns
    the stripping for the runtime; this adds only the vocabulary check.

    Raises `StageVocabularyError` when any stage is outside the configured
    checkpoint's vocabulary.
    """
    if isinstance(timepoints, str):
        raise StageVocabularyError(
            f"{arg_name} is a stage TRAJECTORY and needs a list, not the "
            f"single string {timepoints!r}."
        )
    ordered = [str(t) for t in timepoints if t is not None and str(t).strip()]
    if not ordered:
        raise StageVocabularyError(
            f"{arg_name} is empty after normalisation; a temporal trajectory "
            "needs at least two stage strings." + stage_vocabulary_sentence()
        )
    info = checkpoint_stage_vocabulary()
    vocabulary = info["vocabulary"]
    if vocabulary:
        allowed = {v.strip() for v in vocabulary}
        unknown = sorted({t for t in ordered if t.strip() not in allowed})
        if unknown:
            rendered = ", ".join(repr(v) for v in vocabulary)
            raise StageVocabularyError(
                f"{arg_name} contains {unknown}, which are not in the stage "
                f"vocabulary of the configured {info['checkpoint']} "
                "checkpoint and therefore match ZERO prediction heads. "
                f"Valid stages ({len(vocabulary)}), verbatim: {rendered}."
            )
    return ordered


# ---------------------------------------------------------------------------
# ratio_epsilon: first-class wherever the objective is reachable
# ---------------------------------------------------------------------------
# The log_gap and ratio objectives add an epsilon before taking the log, so it
# sets how a near-zero background is treated and therefore the ranking. It was
# reachable only from a direct Python call into
# `tools.zebrafish_decima_tools.optimize_sequence`: no MCP schema exposed it and
# no wrapper here forwarded it, so the value could not be changed without
# editing code in several files, and no run recorded which value it used.
#
# `default_ratio_epsilon()` reads the runtime's own signature default, so this
# module adds no second copy of the number. `$AGENTICCRE_RATIO_EPSILON`
# overrides it for a whole run.
#
# KNOWN DISAGREEMENT, NOT FIXED HERE: cli/ism_viewer.py:199 and
# cli/stream.py:748 hardcode eps=0.01 in the log_gap they recompute for the
# display, while the objective default is 0.1. Those two files are outside this
# module; the display and the score therefore disagree on epsilon in every run,
# and the viewer number is a progress indicator, not the score.

RATIO_EPSILON_ENV = "AGENTICCRE_RATIO_EPSILON"

# Used ONLY when the runtime signature cannot be introspected. Kept out of the
# normal path so there is one authoritative default, not two.
_RATIO_EPSILON_FALLBACK = 0.1


def default_ratio_epsilon() -> float:
    """The objective's epsilon default: env override, else the package default.

    The package default is read from
    `tools.zebrafish_decima_tools.ZebrafishDecimaTools.optimize_sequence`, the
    function that consumes it, so changing it there is still a one-line change
    and this module never disagrees with it.
    """
    raw = (os.environ.get(RATIO_EPSILON_ENV) or "").strip()
    if raw:
        try:
            return float(raw)
        except ValueError:
            raise ValueError(
                f"${RATIO_EPSILON_ENV}={raw!r} is not a number. Unset it or "
                "give it a float such as 0.1 or 0.01."
            )
    try:
        import inspect

        from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

        param = inspect.signature(
            ZebrafishDecimaTools.optimize_sequence
        ).parameters["ratio_epsilon"]
        return float(param.default)
    except Exception:  # pragma: no cover - guarded on purpose
        return _RATIO_EPSILON_FALLBACK


def ratio_epsilon_schema_field() -> Dict[str, Any]:
    """A JSON-schema `ratio_epsilon` property carrying the live default."""
    return {
        "type": "number",
        "default": default_ratio_epsilon(),
        "description": (
            "Epsilon added to the target and background means before the log "
            "in the log_gap and ratio objectives. It sets how a near-zero "
            "background is treated, so it changes the RANKING, not just the "
            "scale. Default "
            f"{default_ratio_epsilon()!r} (override for a whole run with "
            f"${RATIO_EPSILON_ENV}). The value used is echoed back as "
            "`ratio_epsilon` in the result."
        ),
    }

# Lazy import to avoid loading heavy dependencies at module import
_tools_instance: Optional[Any] = None

# Legacy chr4 MHB locus. Kept only as the sentinel default for the deprecated
# get_tools_instance(tss_location=...) parameter: any value other than this one
# means the caller passed a locus explicitly, and gets a DeprecationWarning
# because the registry decides the locus (0826546 / PR #218).
_DEFAULT_TSS_LOCATION: Tuple[str, int] = ("4", 29480218)


def generate_random_sequence(length: int = 200, seed: int = 42) -> str:
    """
    Generate random DNA sequence using grelu's sequence generator.

    Uses the same RNG as the baseline optimization scripts to ensure
    starting sequences land in favorable regions of the fitness landscape.
    See docs/design/muscle-enhancer-diagnosis.md for why this matters.

    Args:
        length: Length of sequence to generate (default: 200)
        seed: Random seed for reproducibility (default: 42)

    Returns:
        Random DNA sequence string
    """
    try:
        from grelu.sequence.utils import generate_random_sequences
        return generate_random_sequences(length, seed=seed, output_format='strings')[0]
    except ImportError:
        # Fallback matching grelu's implementation: randint(0,4) → ACGT mapping
        import numpy as np
        rng = np.random.RandomState(seed)
        indices = rng.randint(0, 4, length)
        alphabet = 'ACGT'
        return ''.join(alphabet[i] for i in indices)


def get_tools_instance(
    checkpoint_dir: Optional[str] = None,
    genome: str = "GRCz11",
    tss_location: Tuple[str, int] = _DEFAULT_TSS_LOCATION,
    device: str = "cuda",
    insertion_site: Optional[str] = None,
    genome_fasta: Optional[str] = None,
    **kwargs
) -> Any:
    """
    Get or create ZebrafishDecimaTools singleton instance.

    Args:
        checkpoint_dir: Path to Decima checkpoint directory.
                       Defaults to DECIMA_CHECKPOINT_DIR env var.
        genome: Genome assembly NAME (default: GRCz11). It labels the assembly
                the insertion-site coordinates belong to. It is NOT the file
                gReLU reads; see genome_fasta.
        genome_fasta: Path of the reference FASTA gReLU reads. Default None
                resolves it on first use through
                ``resolve_zebrafish_genome_fasta``, which reads
                ``$AGENTICCRE_GRCZ11_FASTA``, ``configs/paths.yaml``, the shared
                config, or what ``agenticcre fetch-data`` staged. An explicit
                path here wins over all of them.
        tss_location: DEPRECATED AND IGNORED. The locus always comes from the
                      construct registry: ``insertion_site`` when given, else the
                      registry default (pIGLET14a, chr14:32826253). Passing a
                      value here has no effect and emits a DeprecationWarning.
                      Use ``insertion_site`` instead, or add a named site to
                      configs/constructs.yaml.
        device: Device to use ('cuda' or 'cpu')
        insertion_site: Optional preset insertion site name from construct
                       registry (e.g., 'pIGLET14a'). Selects the locus.

    Note:
        The registry became the sole source of the locus in 0826546 (PR #218),
        which made the realistic reporter scaffold the default. The docstring
        continued to claim ``tss_location`` was honoured unless
        ``insertion_site`` was given. It is ignored either way. The old guard is
        deliberately NOT restored: reinstating it would silently move every
        caller's scaffold back to chr4, roughly a 10x shift in absolute target
        activity, and would invalidate committed figures.

    Returns:
        ZebrafishDecimaTools instance
    """
    global _tools_instance

    # Resolve insertion site. When unspecified, use the registry default
    # (pIGLET14a) instead of the hardcoded chr4 fallback, keeping the two
    # defaults in sync with configs/constructs.yaml.
    #
    # This overwrites any caller-supplied tss_location unconditionally, which is
    # deliberate (0826546 / PR #218) but was undocumented: the docstring claimed
    # tss_location applied unless insertion_site was given. Warn rather than
    # silently discard, so a caller passing a locus finds out.
    from agenticcre.construct import get_insertion_site
    from agenticcre.construct.registry import _get_registry
    if tss_location != _DEFAULT_TSS_LOCATION:
        import warnings
        warnings.warn(
            f"tss_location={tss_location!r} is ignored; the locus comes from the "
            f"construct registry. Pass insertion_site=<name> instead, or add a "
            f"named site to configs/constructs.yaml.",
            DeprecationWarning,
            stacklevel=2,
        )
    if insertion_site is None:
        insertion_site = _get_registry().get_default_insertion_site_name()
    tss_location = get_insertion_site(insertion_site).tss_location

    # Invalidate singleton if tss_location changed
    if _tools_instance is not None:
        current_tss = (_tools_instance.chrom, _tools_instance.tss_start)
        if current_tss != tss_location:
            _tools_instance = None

    if _tools_instance is None:
        import torch
        # Match baseline torch optimizations for ~3.5x speedup
        # (see 02_evolve_with_start_sequence.py lines 402-407)
        torch.set_float32_matmul_precision("medium")
        torch.backends.cudnn.benchmark = True
        torch.backends.cuda.matmul.allow_tf32 = True

        from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

        # Resolve the DanioDecima checkpoint (env var / per-worktree
        # configs/paths.yaml / user-level shared config). require() raises a
        # clear, actionable error if it is unconfigured — instead of a None
        # flowing into glob/torch.load as a cryptic "not NoneType".
        if checkpoint_dir is None:
            checkpoint_dir = paths.require(
                "decima_checkpoint",
                hint="Point it at the DanioDecima checkpoint dir containing version_0/.",
            )

        # The genome gets the same treatment as the checkpoint above, one step
        # later: ZebrafishDecimaTools.genome_fasta resolves it on first read and
        # raises the same actionable error when nothing is staged or configured.
        # Resolving it here instead would make decima_filter_tasks and
        # decima_list_celltypes require a genome they never read.
        _tools_instance = ZebrafishDecimaTools(
            checkpoint_dir=checkpoint_dir,
            genome=genome,
            tss_location=tss_location,
            device=device,
            genome_fasta=genome_fasta,
            **kwargs
        )

    # Reset per-call scaffold state so it never leaks across tool calls (a prior
    # decima_optimize must not silently scaffold a later decima_predict). Each tool
    # sets its own scaffold after obtaining the instance.
    _tools_instance.minimal_promoter_seq = ""
    return _tools_instance


def reset_tools_instance():
    """Reset the tools instance (useful for testing)."""
    global _tools_instance
    _tools_instance = None


# =============================================================================
# CANONICAL log_gap DEFINITION
# =============================================================================
# Sixteen sites under src/agenticcre/ compute a target-vs-background log gap.
# Count them with
#
#     python scripts/maintenance/audit_log_gap_sites.py
#
# which parses the files and reports each site's log base and epsilon. Do not
# re-derive the count with grep. The count of fifteen that this comment carried
# earlier came from grepping for a log call and filtering the matching lines for
# the words "target" or "background", which drops
# sdk/tools/pareto_tools.py:80, whose operands are named t and b, and which
# needed hand corrections for expressions split over two lines. The grep also
# reached fifteen by subtracting a sequence-entropy line that its own filter had
# already excluded, so two errors cancelled.
#
# What the auditor reports, run against this tree and against the base commit
# 9c11580 (--root on an extracted base tree):
#
#   base 9c11580   15 log-difference sites, 4 distinct written forms; plus this
#                  module's log2-of-a-ratio, which is a log gap but not a
#                  difference of logs, for 16 sites in total
#   this branch    16 log-difference sites, 6 distinct written forms
#
# The written-form count went up because this branch replaced two hardcoded
# 0.01 literals with named constants and named one of its own. No new quantity
# appeared; the two CLI sites moved onto the canonical epsilon.
#
# A written form is not a quantity. Several sites write a parameter name, so
# the quantity a run gets is fixed by the entry point and not by the call site.
# Reading the entry-point defaults out of the signatures:
#
#   D1  log2(max(T,1e-8) / max(B,1e-8))   this module, before this change.
#                                         Gone: no site computes it now.
#   D2  ln(T+0.1)  - ln(B+0.1)            THE CANONICAL ONE. this module,
#                                         optimize_sequence
#                                         (zebrafish_decima_tools.py:798,
#                                         ratio_epsilon=0.1),
#                                         _compute_objective (:1687, 0.1),
#                                         pareto_tools.rank_pareto (EPS=0.1),
#                                         ledidi_tools.py (0.1),
#                                         result.py (0.1), and, after this
#                                         change, cli/ism_viewer.py and
#                                         cli/stream.py, which recompute a
#                                         displayed curve for a run the
#                                         optimizer is scoring at 0.1
#   D3  ln(T+0.01) - ln(B+0.01)           qc.py (QC_LOG_GAP_EPSILON; stays
#                                         0.01 because its thresholds are
#                                         calibrated there, and it now declares
#                                         the formula in its own report) and
#                                         optimize_sequence_gradient
#                                         (:2787, ratio_epsilon=0.01)
#   D4  ln(T+1e-6) - ln(B+1e-6)           grelu_tools.py:591
#
# zebrafish_decima_tools.py:2999 is one source line that yields D2 or D3
# depending on which entry point called it.
#
# D4 is only the trajectory-CSV fallback in grelu_tools.py. The gReLU optimizer
# scores with a Specificity transform built at grelu_tools.py:378 with
# compare_func="subtract" and off_aggfunc="max", and returns its
# prediction_score at :468 — target mean minus the LARGEST background, with no
# logarithm — under objective="log_gap". That is a fifth quantity shipped under
# this name. It is not fixed here; it is in the PR body as open.
#
# Only D2 reproduces the published ``log_gap`` column. Check it against the
# committed artifact, without a model or a GPU:
#
#     PYTHONPATH=src python scripts/maintenance/verify_published_log_gap.py
#
# That recomputes all seven rows of
# analysis/mhb-optimizer-benchmark/sequences/si3_rederived.csv from their own
# target_mean and background_mean columns. Maximum absolute difference
# 2.302e-08. The same run reports D1 reading 1.5841x to 2.2638x the canonical
# value on those rows, a spread wider than the 1/ln(2) = 1.4427x the log base
# alone explains, because D1 clamps its operands instead of adding an epsilon
# and a clamp does not regularise a small background: on (T=0.01, B=0.001) D1
# gives 3.321928 where D2 gives 0.085360. For a fixed T the clamp does bound
# the result, at log2(T/1e-8), which is 26.575425 at T=1. D1 is the wrong
# quantity because of its shape at small B, not because it diverges.
#
# D2 is therefore canonical. It is also the form specified in
# docs/lessons/objective-function-evaluation-protocol.md ("log(T+e) - log(B+e)")
# and the form the flagship campaign ran
# (analysis/mhb-optimizer-benchmark/si3_config.py: RATIO_EPSILON = 0.1).
#
# Reproduce the table with tests/regression/test_log_gap_canonical.py.

#: Epsilon of the canonical definition. Additive, inside each log. Matches the
#: optimizer default (tools/zebrafish_decima_tools.py ``_compute_objective``)
#: and the published campaign's ``RATIO_EPSILON``.
LOG_GAP_EPSILON = 0.1

#: Identifier for the FORMULA FAMILY: natural log, epsilon added inside each
#: log. It does not identify the epsilon, and it is deliberately the same
#: string for the 0.1 and 0.01 variants, which differ by up to 1.4846x on the
#: published pairs. A consumer must read ``log_gap_epsilon`` as well, or
#: ``log_gap_is_canonical``, which is True only at ``LOG_GAP_EPSILON``. Branch
#: on those fields rather than on the presence of the ``log_gap`` key: the key
#: name alone has named several different quantities in this repository.
LOG_GAP_DEFINITION_ID = "ln_additive_eps"

#: Human-readable formula for the canonical definition.
LOG_GAP_FORMULA = "ln(target_mean + eps) - ln(background_mean + eps)"


def canonical_log_gap(
    target_mean: float,
    background_mean: float,
    epsilon: float = LOG_GAP_EPSILON,
) -> float:
    """Return the canonical ``log_gap``: ``ln(T+eps) - ln(B+eps)``.

    This is the quantity the optimizer maximises, the quantity the Pareto
    ranker sorts on, and the quantity the paper reports. Use it for any new
    specificity number so a fifth definition does not appear.

    Args:
        target_mean: Mean predicted activity over the target tasks.
        background_mean: Mean predicted activity over the background tasks.
        epsilon: Additive regulariser inside each log. Defaults to
            ``LOG_GAP_EPSILON``; pass another value only to reproduce a run
            that used one, and record which value you passed.

    Returns:
        The log gap, in natural-log units. Positive when the sequence is more
        active in the target than in the background.

    Raises:
        ValueError: If ``epsilon`` is not positive, or if either mean is below
            ``-epsilon``, which would make a log argument non-positive. Both
            are reported rather than silently clamped: a clamp is what let the
            previous definition return a value unbounded in the background.
    """
    if epsilon <= 0:
        raise ValueError(f"epsilon must be > 0; got {epsilon!r}")
    t_arg = float(target_mean) + epsilon
    b_arg = float(background_mean) + epsilon
    if t_arg <= 0 or b_arg <= 0:
        raise ValueError(
            f"log_gap undefined: target_mean={target_mean!r}, "
            f"background_mean={background_mean!r} with epsilon={epsilon!r} "
            f"gives a non-positive log argument. Decima activities are "
            f"non-negative, so this indicates an upstream problem."
        )
    return float(np.log(t_arg) - np.log(b_arg))


def log_gap_provenance(epsilon: float = LOG_GAP_EPSILON) -> Dict[str, Any]:
    """Return the identity block that accompanies a ``log_gap`` in a payload.

    A consumer reading the payload alone can then tell which of the
    repository's definitions the value holds, without consulting a docstring.

    Merged in by exactly three call sites, which are the ones that emit a
    canonical value: ``decima_predict`` when a target_celltype is given,
    ``decima_optimize`` on a single-target non-temporal ``log_gap`` run, and
    ``pareto_tools.rank_pareto``. It is NOT merged everywhere a ``log_gap`` key
    appears. ``qc.py`` reports its own epsilon=0.01 variant and declares it with
    its own ``log_gap_*`` fields; ``grelu_tools.py`` reports an unrelated
    quantity under ``objective="log_gap"`` and declares nothing. Both are in the
    PR body as open.

    Args:
        epsilon: The epsilon the reported value actually used. Pass the run's
            own value; the returned ``log_gap_is_canonical`` is then False and
            a consumer is warned rather than misled.
    """
    return {
        "log_gap_definition_id": LOG_GAP_DEFINITION_ID,
        "log_gap_formula": LOG_GAP_FORMULA,
        "log_gap_epsilon": float(epsilon),
        "log_gap_log_base": "e",
        "log_gap_is_canonical": epsilon == LOG_GAP_EPSILON,
    }


#: Formula for each objective_mode, for the modes where the two scorers on the
#: ``decima_optimize`` path compute the same expression. ``best_score`` comes
#: from ``optimize_sequence``'s own scoring loop and ``start_score`` from
#: ``_compute_objective``, both in tools/zebrafish_decima_tools.py, and
#: ``improvement`` is their difference. A mode belongs here only when those two
#: agree, which was checked line by line for each entry:
#:
#:   log_gap      loop :1390, helper :1703   both ln(T+eps) - ln(B+eps)
#:   simple       loop :1400, helper :1705   both target_mean - background_mean
#:   target_only  loop :1395, helper :1707   both target_mean
#:
#: A mode absent from this map reports ``objective_formula = None`` rather than
#: a guess, and ``OBJECTIVE_FORMULA_CAVEATS`` says why when the reason is known.
OBJECTIVE_FORMULAS = {
    "log_gap": LOG_GAP_FORMULA,
    "simple": "target_mean - background_mean",
    "target_only": "target_mean",
}

#: Why a mode has no single nameable formula. Emitted as
#: ``objective_formula_caveat`` so a payload refusing to name a formula says
#: what it found instead of going silent.
OBJECTIVE_FORMULA_CAVEATS = {
    "hybrid_ratio": (
        "best_score uses a similarity-weighted background "
        "(zebrafish_decima_tools.py:1317: target_mean / (weighted_bg + eps)) "
        "while start_score uses the plain background mean "
        "(:1709: target_mean / (background_mean + eps)), so improvement "
        "subtracts two different quantities. Do not compare either against a "
        "log_gap."
    ),
    "hybrid_weighted_ratio": (
        "best_score uses a similarity-weighted background "
        "(zebrafish_decima_tools.py:1317: target_mean / (weighted_bg + eps)) "
        "while start_score uses the plain background mean "
        "(:1709: target_mean / (background_mean + eps)), so improvement "
        "subtracts two different quantities. Do not compare either against a "
        "log_gap."
    ),
    "two_phase": (
        "best_score switches formula at phase_switch_round, from "
        "target_mean - background_mean to "
        "target_mean / (weighted_bg + eps), so one run's scores are not on "
        "one scale."
    ),
}


#: Formula for a temporal run, which does not score a target-vs-background gap
#: at all. ``optimize_sequence`` sets ``use_temporal`` from ``temporal_pattern``
#: (zebrafish_decima_tools.py:888) and then scores with the temporal objective
#: at :1290, bypassing the objective_mode cascade entirely. Every
#: ``use_<mode>`` flag is defined with ``and not use_temporal``, so the
#: cascade's stamping chain falls through to its else-branch, which echoes the
#: REQUESTED objective_mode (:1673). With the default objective_mode="log_gap",
#: a temporal run therefore returns objective_mode="log_gap" for a score that is
#: not a log gap, and it reports background_mean=0.0 (:1293). Naming the
#: temporal objective here, and withholding the log_gap identity block, is what
#: stops that echo becoming a false canonical claim.
TEMPORAL_OBJECTIVE_FORMULA = (
    "temporal_objective(predictions): pattern-matched trajectory score, "
    "not a target-vs-background gap; background_mean is reported as 0.0"
)


def _objective_formula(
    objective_mode: str,
    multitarget: bool,
    temporal: bool = False,
) -> Optional[str]:
    """Name the formula ``best_score`` was computed with.

    A temporal run is named first, because ``objective_mode`` in its payload is
    the mode the caller asked for and not the one that scored the run.

    A K-target run does not return a bare gap. ``_compute_multitarget_objective``
    computes one gap per target against the shared background mean and then
    takes a soft-min, so the worst target dominates. Reporting that score under
    the single-target formula would be a new mislabelling of exactly the kind
    this module now guards against, so the multi-target wrapper is named.

    Returns None when no single expression describes the score. The caller then
    emits ``objective_formula_caveat`` if ``OBJECTIVE_FORMULA_CAVEATS`` has a
    reason, so the payload says what it found rather than going quiet.
    """
    if temporal:
        return TEMPORAL_OBJECTIVE_FORMULA
    inner = OBJECTIVE_FORMULAS.get(objective_mode)
    if inner is None or not multitarget:
        return inner
    return f"soft_min_over_targets(beta) of per-target ({inner})"


def _resolved_objective_epsilon(result: Dict[str, Any]) -> float:
    """Return the epsilon the optimizer actually used for this run.

    ``optimize_sequence`` echoes ``ratio_epsilon`` into its result on the paths
    that take one. ``decima_optimize`` never overrides the parameter, so the
    fallback is the optimizer's own default, which equals ``LOG_GAP_EPSILON``.
    Reading the echoed value keeps the payload honest if that default moves.
    """
    echoed = result.get("ratio_epsilon")
    return float(echoed) if echoed is not None else LOG_GAP_EPSILON


# =============================================================================
# TOOL FUNCTIONS
# =============================================================================

def _scaffold_provenance(mp_seq, cargo_seq, insertion_site, explicit_cargo, legacy_scaffold):
    """Describe the actual modeled construct without changing historical placement."""
    import hashlib
    import warnings
    from agenticcre.construct.registry import _get_registry

    implicit = explicit_cargo and not legacy_scaffold
    warning = (
        "cargo_seq/fp_name disabled the realistic reporter scaffold: the minimal "
        "promoter was dropped. Scores are not comparable with default-scaffold "
        "runs. Pass legacy_scaffold=True to request this explicitly."
    ) if implicit else None
    if warning:
        warnings.warn(warning, UserWarning, stacklevel=3)
    return {
        "scaffold": "realistic" if mp_seq else "legacy",
        "legacy_scaffold": not bool(mp_seq),
        "minimal_promoter_bp": len(mp_seq),
        "cargo_bp": len(cargo_seq),
        "minimal_promoter_sha256": hashlib.sha256(mp_seq.encode()).hexdigest(),
        "cargo_sha256": hashlib.sha256(cargo_seq.encode()).hexdigest(),
        "insertion_site": insertion_site or _get_registry().get_default_insertion_site_name(),
        "scaffold_warning": warning,
        "placement_anchor": "minimal_promoter_3prime_end" if mp_seq else "element_5prime_start",
        "tss_validation_status": "unvalidated_modeling_assumption",
    }


def _resolve_reporter_scaffold(
    cassette: Optional[ReporterCassette],
    cargo_seq: str,
    fp_name: Optional[str],
    insertion_site: Optional[str],
    include_utr: bool,
    legacy_scaffold: bool,
) -> Tuple[str, str, Optional[str], Dict[str, Any]]:
    """Resolve the same actual placement and provenance for prediction and ISM."""
    from agenticcre.construct import build_construct, build_scaffold

    if cassette is not None:
        if (cargo_seq != EBFP_CARGO_SEQ or fp_name is not None or include_utr
                or legacy_scaffold or insertion_site not in (None, cassette.insertion_site)):
            raise ValueError("The imported reporter fixes the promoter, cargo and insertion site.")
        provenance = _scaffold_provenance(
            cassette.promoter_seq, cassette.transcript_body, cassette.insertion_site, False, False
        )
        provenance.update(scaffold="imported_reporter", reporter_cassette=cassette.metadata)
        return cassette.promoter_seq, cassette.transcript_body, cassette.insertion_site, provenance

    if fp_name is not None and cargo_seq:
        raise ValueError("Cannot specify both fp_name and cargo_seq. Use one or the other.")
    if fp_name is not None:
        cargo_seq = build_construct(fp_name=fp_name, include_utr=include_utr).cargo_sequence
    explicit_cargo = fp_name is not None or cargo_seq != EBFP_CARGO_SEQ
    mp_seq = ""
    if not (legacy_scaffold or explicit_cargo):
        scaffold = build_scaffold()
        mp_seq = scaffold.minimal_promoter_seq
        cargo_seq = scaffold.transcript_body
    provenance = _scaffold_provenance(mp_seq, cargo_seq, insertion_site, explicit_cargo, legacy_scaffold)
    return mp_seq, cargo_seq, insertion_site, provenance


def _get_scoring_instance(insertion_site: Optional[str], cassette: Optional[ReporterCassette]):
    tools = get_tools_instance(insertion_site=insertion_site)
    if cassette is not None and (tools.genome, tools.chrom, tools.tss_start) != (
        cassette.assembly, cassette.chromosome, cassette.site_position
    ):
        raise ValueError("Decima genomic context does not match the imported reporter site.")
    return tools


def decima_predict(
    sequence: Optional[str] = None,
    cargo_seq: str = EBFP_CARGO_SEQ,
    fp_name: Optional[str] = None,
    insertion_site: Optional[str] = None,
    include_utr: bool = False,
    return_full: bool = False,
    target_celltype: Optional[Union[str, List[str]]] = None,
    # STAGE_UNSET, not a stage literal: the default comes from the CONFIGURED
    # checkpoint (`resolve_stage`), because "16hpf" matches zero heads on
    # DanioCell and the miss came back as a green zero-of-zero.
    timepoint: StageArg = STAGE_UNSET,
    legacy_scaffold: bool = False,
    *,
    _reporter_cassette: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Predict regulatory activity across the configured checkpoint's heads.

    This wraps ZebrafishDecimaTools.predict_activity() with a clean interface
    suitable for API tool calling.

    Args:
        sequence: DNA sequence (e.g., 200bp enhancer element). With an imported
                  reporter, omit to score its input interval or pass an equal-length variant.
        cargo_seq: Cargo sequence appended after element. Defaults to EBFP (717bp)
                  as a compatibility sentinel for the realistic scaffold. Any other value
                  (including "") removes the minimal promoter and emits a warning.
                  Set legacy_scaffold=True to explicitly request bare-element placement.
                  Cannot be used together with fp_name.
        fp_name: Optional fluorescent protein name from construct registry
                (e.g., 'EBFP', 'eGFP'). Requires cargo_seq=""; resolves bare
                FP cargo and removes the minimal promoter (see scaffold_warning).
        insertion_site: Optional preset insertion site name (e.g., 'pIGLET14a').
                       Overrides the registry default (pIGLET14a).
        include_utr: Whether to append SV40 polyA UTR after the FP cargo.
                    Only used when fp_name is provided.
        return_full: If True, include full predictions array (large!)
        target_celltype: Optional target cell type (e.g., 'midbrain hindbrain
                        boundary'). When provided, the predictions are split into
                        target vs background tasks and target_mean/background_mean/
                        log_gap are added to the result.
        timepoint: Developmental stage used for celltype filtering when
                  target_celltype is provided. ONE stage string, or a LIST of
                  stage strings to pool the heads at every listed stage into
                  the target set. Padded (' 24-34') and trimmed ('24-34')
                  spellings resolve to the same heads. Omit it to take the
                  CONFIGURED checkpoint's default (' 14-21' on DanioCell,
                  '16hpf' on Zebrahub); pass None for every stage. A stage
                  outside the configured vocabulary raises
                  StageVocabularyError rather than matching zero heads.

    Returns:
        Dict with:
            - shape: Predictions array shape
            - mean: Mean activity across all tasks
            - max: Maximum activity
            - min: Minimum activity
            - std: Standard deviation
            - predictions: Full array (only if return_full=True)
            - target_mean / background_mean / log_gap (only when target_celltype
              is provided): celltype-specific target-vs-background summary.
              ``log_gap`` is the canonical ``ln(T+eps) - ln(B+eps)`` with
              eps=0.1, the quantity a single-target ``decima_optimize`` run
              with objective_mode="log_gap" maximises. A multi-target run
              maximises a soft-min over per-target gaps, which is a different
              quantity; see decima_optimize's ``objective_formula``.
            - log_gap_definition_id / log_gap_formula / log_gap_epsilon /
              log_gap_log_base / log_gap_is_canonical (alongside log_gap):
              which definition the value holds. Branch on
              ``log_gap_definition_id``, not on the key name.

    Example:
        >>> result = decima_predict("ATCGATCG" * 25)
        >>> print(f"Mean activity: {result['mean']:.4f}")
        >>> # Using construct registry
        >>> result = decima_predict("ATCGATCG" * 25, fp_name="EBFP", cargo_seq="", legacy_scaffold=True)
        >>> # Celltype-aware target-vs-background
        >>> # DanioCell spells the region with a HYPHEN and stages it in bins
        >>> result = decima_predict(
        ...     "ATCGATCG" * 25,
        ...     target_celltype="midbrain-hindbrain boundary",
        ...     timepoint=" 14-21",
        ... )
        >>> print(f"log_gap: {result['log_gap']:.4f}")
    """
    # Stage first: a bad stage must fail before anything expensive runs, and
    # before it can come back as an empty target/background split.
    timepoint = resolve_stage(timepoint)

    cassette = reporter_cassette_from_env(_reporter_cassette)
    mp_seq, cargo_seq, insertion_site, provenance = _resolve_reporter_scaffold(
        cassette, cargo_seq, fp_name, insertion_site, include_utr, legacy_scaffold
    )
    if cassette is not None:
        args = cassette.prediction_args(cassette.element if sequence is None else sequence)
    else:
        if sequence is None:
            raise ValueError("A sequence is required for Decima prediction.")
        args = dict(element_sequence=sequence, cargo_seq=cargo_seq, minimal_promoter_seq=mp_seq)
    tools = _get_scoring_instance(insertion_site, cassette)
    predictions = tools.predict_activity(**args)
    if cassette is not None:
        provenance["checkpoint_provenance"] = tools.checkpoint_provenance

    result = {
        **provenance,
        "shape": list(predictions.shape),
        "num_tasks": int(predictions.shape[0]) if len(predictions.shape) > 0 else 1,
        "mean": float(np.mean(predictions)),
        "max": float(np.max(predictions)),
        "min": float(np.min(predictions)),
        "std": float(np.std(predictions)),
    }

    # Celltype-aware target-vs-background summary (real MHB T/B/log_gap).
    if target_celltype is not None:
        target_tasks, background_tasks = tools.filter_celltypes(
            target_celltype=target_celltype,
            timepoint=timepoint,
        )
        target_idx = target_tasks.index.values
        background_idx = background_tasks.index.values
        # Fail loud on an unresolvable pair. filter_celltypes matches by exact
        # equality against a sparse panel (the Zebrahub checkpoint fills 19.7% of
        # 154 labels x 10 timepoints), so an absent combination is ordinary.
        # np.mean of an empty selection returns NaN with only a RuntimeWarning,
        # and a NaN then wins any downstream argmax, so silence here produces a
        # normal-looking result dict that poisons whatever ranks it.
        if len(target_idx) == 0:
            raise ValueError(
                f"No tasks found for target_celltype={target_celltype!r} at "
                f"timepoint={timepoint!r}. Call decima_filter_tasks or "
                f"list_celltypes to see the pairs this checkpoint exposes."
            )
        if len(background_idx) == 0:
            raise ValueError(
                f"No background tasks at timepoint={timepoint!r}: cannot form a "
                f"specificity comparison for {target_celltype!r}."
            )
        target_mean = float(np.mean(predictions[target_idx]))
        background_mean = float(np.mean(predictions[background_idx]))
        result["target_celltype"] = target_celltype
        result["timepoint"] = timepoint
        result["target_count"] = int(len(target_idx))
        result["background_count"] = int(len(background_idx))
        result["target_mean"] = target_mean
        result["background_mean"] = background_mean
        # Canonical log_gap: the quantity the optimizer maximises and the paper
        # reports. This key previously held log2(max(T,1e-8)/max(B,1e-8)),
        # which read 1.5841x to 2.2638x larger on the published pairs. The
        # provenance block names the formula in the payload so the two can
        # never be confused again.
        result["log_gap"] = canonical_log_gap(target_mean, background_mean)
        result.update(log_gap_provenance())

    if return_full:
        result["predictions"] = predictions.tolist()

    return result


def decima_filter_tasks(
    target_celltype: Union[str, List[str]],
    timepoint: StageArg = STAGE_UNSET,
) -> Dict[str, Any]:
    """
    Filter Decima prediction tasks by cell type and timepoint.

    This identifies which task indices correspond to the target cell type
    and which are background (all other cell types at same timepoint).

    Args:
        target_celltype: Target cell type name (e.g., 'myotome', 'neural_crest'),
                        or a list of names.
        timepoint: Developmental stage. ONE stage string, or a LIST of stage
                  strings to report the heads at every listed stage. Padded
                  (' 24-34') and trimmed ('24-34') spellings resolve to the
                  same heads. Omit it to take the CONFIGURED checkpoint's
                  default; pass None for every stage. A stage outside the
                  configured vocabulary raises StageVocabularyError instead of
                  returning target_count=0 AND background_count=0, which is
                  what the pre-fix '16hpf' default did on DanioCell.

    Returns:
        Dict with:
            - target_count: Number of target tasks
            - background_count: Number of background tasks
            - target_indices: List of target task indices
            - background_indices: List of background task indices
            - target_celltypes: Unique cell types in target
            - timepoint: The RESOLVED stage or stage list that was matched
        - checkpoint: Which checkpoint's vocabulary the stage was checked against

    Example:
        >>> result = decima_filter_tasks("myotome", " 14-21")
        >>> print(f"Found {result['target_count']} target tasks")
    """
    timepoint = resolve_stage(timepoint)
    tools = get_tools_instance()
    target_tasks, background_tasks = tools.filter_celltypes(
        target_celltype=target_celltype,
        timepoint=timepoint
    )

    # Support V1 (cell_type), V2 (zebrafish_anatomy_ontology_class_fine), V3 (identity.super) column names
    if 'zebrafish_anatomy_ontology_class_fine' in target_tasks.columns:
        celltype_col = 'zebrafish_anatomy_ontology_class_fine'
    elif 'identity.super' in target_tasks.columns:
        celltype_col = 'identity.super'
    else:
        celltype_col = 'cell_type'

    return {
        "target_count": len(target_tasks),
        "background_count": len(background_tasks),
        "target_indices": target_tasks.index.tolist(),
        "background_indices": background_tasks.index.tolist(),
        "target_celltypes": target_tasks[celltype_col].unique().tolist() if len(target_tasks) > 0 else [],
        "timepoint": timepoint,
        # Which vocabulary the stage was checked against. A zero here is now a
        # measurement ("this cell type has no head in this real bin"), not a
        # possible stage-string typo, because a typo raised above.
        "checkpoint": checkpoint_stage_vocabulary()["checkpoint"],
    }


def decima_optimize(
    target_celltype: Union[str, List[str]],
    start_sequence: Optional[str] = None,
    # STAGE_UNSET, not a stage literal. See `resolve_stage`.
    timepoint: StageArg = STAGE_UNSET,
    element_length: int = 200,
    max_iterations: int = 100,
    cargo_seq: str = EBFP_CARGO_SEQ,
    fp_name: Optional[str] = None,
    insertion_site: Optional[str] = None,
    include_utr: bool = False,
    early_stopping_patience: int = 50,
    min_improvement: float = 0.001,
    verbose: bool = True,  # Enable progress output
    output_csv: Optional[str] = None,
    # Temporal objective parameters (optional - all disabled by default)
    temporal_pattern: Optional[str] = None,
    timepoints: Optional[List[str]] = None,
    lambda_offtarget: float = 1.0,
    lambda_pattern: float = 0.3,
    lambda_smooth: float = 0.1,
    lambda_magnitude: float = 0.1,
    peak_timepoint: Optional[str] = None,
    # Objective function mode
    objective_mode: str = "log_gap",
    # Epsilon inside log_gap / ratio objectives. None = the package default
    # (`default_ratio_epsilon()`), which reads the runtime's own signature so
    # there is no second copy of the number. Resolved, used AND echoed back in
    # the result, so a run records which epsilon produced its score.
    ratio_epsilon: Optional[float] = None,
    # Multi-target soft-min sharpness (ignored for a single target)
    softmin_beta: float = 4.0,
    # Reporter scaffold: default = realistic (beta-globin minP + mNeonGreen + polyA).
    # legacy_scaffold=True (or an explicit fp_name/cargo_seq) => pre-2026-07 EBFP-at-TSS.
    legacy_scaffold: bool = False,
    seed: int = 42,
    *,
    _reporter_cassette: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Optimize DNA sequence for target cell type specificity.

    Uses directed evolution (greedy ISM) to iteratively improve the sequence
    for specificity to the target cell type while minimizing background activity.

    Args:
        target_celltype: Target cell type (e.g., 'myotome')
        start_sequence: Starting DNA sequence. If not provided, generates
                       random sequence of element_length bp using seed.
        seed: Random seed for initial DNA generation (default: 42). Ignored
              when start_sequence is supplied; does not seed model execution.
        timepoint: Developmental stage - used when temporal_pattern is None.
                  Omit it to take the CONFIGURED checkpoint's default
                  (' 14-21' on DanioCell, '16hpf' on Zebrahub); a stage
                  outside the configured vocabulary raises
                  StageVocabularyError. ONE stage string, or a LIST of
                  stage strings. With a list of two or more stages each
                  (cell type, stage) pair becomes its own target group and the
                  objective takes a soft-min over the per-group gaps, so the
                  weakest group drives the score instead of one strong stage
                  carrying it; every target group is excluded from the
                  background. Padded (' 24-34') and trimmed ('24-34')
                  spellings resolve to the same heads. Multi-stage supports
                  objective_mode log_gap/simple/target_only only, the same
                  restriction a multi-target cell-type list carries. Example
                  (the four DanioCell bins inside 10-48 hpf):
                  [' 10-12', ' 14-21', ' 24-34', ' 36-46']
        element_length: Length of sequence to generate if no start_sequence
                       provided (default: 200)
        max_iterations: Maximum optimization rounds (default: 100)
        cargo_seq: Cargo sequence appended after element. Defaults to EBFP (717bp)
                  as a compatibility sentinel for the realistic scaffold. Any other value
                  (including "") removes the minimal promoter and emits a warning.
                  Set legacy_scaffold=True to explicitly request bare-element placement.
                  Cannot be used together with fp_name.
        fp_name: Optional fluorescent protein name from construct registry
                (e.g., 'EBFP', 'eGFP'). Requires cargo_seq=""; resolves bare
                FP cargo and removes the minimal promoter (see scaffold_warning).
        insertion_site: Optional preset insertion site name (e.g., 'pIGLET14a').
                       Overrides the registry default (pIGLET14a).
        include_utr: Whether to append SV40 polyA UTR after the FP cargo.
                    Only used when fp_name is provided.
        early_stopping_patience: Rounds without improvement before stopping
        min_improvement: Minimum improvement threshold
        verbose: Print progress during optimization
        output_csv: Optional path to save optimization history

        # Temporal objective parameters (optional - all disabled by default)
        temporal_pattern: Temporal pattern to optimize for. Options:
                         - None (default): Simple single-timepoint optimization
                         - "increasing": Expression increases over timepoints
                         - "decreasing": Expression decreases over timepoints
                         - "pulse": Expression peaks at peak_timepoint
                         - "sustained": Expression rises then maintains
        timepoints: Ordered stage trajectory to optimize over (required if
                   temporal_pattern is set). Order and repeats are kept, so a
                   plateau stays a plateau. Every stage is checked against the
                   CONFIGURED checkpoint's vocabulary. DanioCell example:
                   [" 14-21", " 24-34", " 36-46"].
        lambda_offtarget: Off-target penalty weight (default: 1.0)
        lambda_pattern: Temporal pattern violation penalty (default: 0.3)
        lambda_smooth: Temporal smoothness penalty (default: 0.1)
        lambda_magnitude: Expression magnitude bonus (default: 0.1)
        peak_timepoint: For "pulse" pattern, the timepoint at which expression peaks

    Returns:
        Dict with:
            - best_sequence: Optimized DNA sequence
            - best_score: Final objective score, in the units of objective_mode
            - start_score: Initial objective score, same units
            - improvement: Score improvement (best - start)
            - objective_formula: The formula best_score was computed with, or
              None when no single expression describes it
            - objective_formula_caveat: Why objective_formula is None, when the
              reason is known. The hybrid and two_phase modes score
              best_score and start_score with different expressions, so their
              improvement subtracts two different quantities.
            - objective_epsilon: The epsilon that formula used
            - log_gap_definition_id / log_gap_formula / log_gap_epsilon /
              log_gap_log_base / log_gap_is_canonical: present only on a
              single-target, non-temporal run with objective_mode ==
              "log_gap", which is the case where best_score IS a log_gap.
              Same block decima_predict emits, so the two are comparable.
              A multi-target run scores a soft-min over per-target gaps and a
              temporal run scores the temporal objective while echoing the
              requested objective_mode, so neither carries the block; read
              objective_formula for those.
            - num_iterations: Number of iterations run
            - target_mean: Mean activity in target cell types
            - background_mean: Mean activity in background
            - converged: Whether optimization converged early
            - temporal_diagnostics: (if temporal_pattern set) Detailed temporal breakdown
            - temporal_pattern: (if set) The pattern used
            - timepoints: (if set) The timepoints optimized over

    Example:
        >>> # One stage bin (DanioCell spellings; omit timepoint to take the
        >>> # configured checkpoint's default)
        >>> result = decima_optimize(
        ...     target_celltype="myotome",
        ...     timepoint=" 14-21",
        ...     max_iterations=30
        ... )
        >>> print(f"Specificity: {result['best_score']:.4f}")
        >>>
        >>> # Four DanioCell stage bins at once: one target group per
        >>> # (cell type, stage), soft-min over the four gaps.
        >>> result = decima_optimize(
        ...     target_celltype="midbrain-hindbrain boundary",
        ...     timepoint=[" 10-12", " 14-21", " 24-34", " 36-46"],
        ...     objective_mode="log_gap",
        ...     max_iterations=30
        ... )
        >>> print(result["per_target"])
        >>>
        >>> # With temporal pattern: increasing expression over development
        >>> result = decima_optimize(
        ...     target_celltype="myotome",
        ...     temporal_pattern="increasing",
        ...     timepoints=[" 14-21", " 24-34", " 36-46", " 48-58"],
        ...     max_iterations=30
        ... )
        >>> print(f"Score: {result['best_score']:.4f}")
        >>> print(f"Trajectory: {result['temporal_diagnostics']['trajectory']}")
        >>>
        >>> # Pulse pattern peaking in the 24-34 hpf bin
        >>> result = decima_optimize(
        ...     target_celltype="heart",
        ...     temporal_pattern="pulse",
        ...     timepoints=[" 14-21", " 24-34", " 36-46"],
        ...     peak_timepoint=" 24-34",
        ...     max_iterations=30
        ... )
    """
    max_iterations = clamp_opt_iterations(max_iterations)

    # Stage first: a stage outside the configured checkpoint's vocabulary must
    # fail here, not silently become a zero-target/zero-background run. The
    # temporal trajectory and the pulse peak carry stage strings too, and they
    # reach a different code path, so all three are checked.
    # WHICH CALLS MAY INHERIT A STAGE, AND WHICH MAY NOT.
    #
    # `resolve_stage()` answers an omitted stage with the configured
    # checkpoint's default: ONE bin. Two cases, judged separately.
    #
    #   single target, no stage   -> the default stands. A single-target run
    #       at the checkpoint's default bin is a complete experiment, the bin
    #       is echoed back in result["timepoint"], and the schema advertises
    #       it. Callers rely on this: `decima_optimize_seeds_mcp` with one
    #       cell type, and the two pass-through MCP handlers, all forward an
    #       absent key on purpose.
    #
    #   MULTI-TARGET, no stage    -> refused. A list of cell types is a PANEL
    #       request, and a panel has no defensible single bin. The run would
    #       soft-min over the cell-type axis inside the one default bin and
    #       return a score of the same shape and magnitude as the four-bin one
    #       the caller meant. `targets_dropped` stays empty and
    #       `n_target_groups` equals the number of cell types, so no field in
    #       the result contradicts it. That is the silent-wrong-number shape.
    #
    # The temporal path is exempt: `temporal_pattern` carries its stage
    # contract in `timepoints`, which is validated on the next line, and
    # `timepoint` is unused there.
    _multi_target_request = (
        isinstance(target_celltype, (list, tuple, set))
        and len({str(t) for t in target_celltype}) > 1
    )
    timepoint = resolve_stage(
        timepoint,
        require_explicit=_multi_target_request and temporal_pattern is None,
        requirement=(
            "target_celltype is a list of "
            f"{len({str(t) for t in target_celltype}) if _multi_target_request else 0}"
            " cell types, so this is a multi-target panel and the stage set is "
            "part of the experiment, not a setting with a sensible default."
        ),
    )
    if timepoints is not None:
        timepoints = validate_stage_sequence(timepoints, arg_name="timepoints")
    if peak_timepoint is not None:
        peak_timepoint = resolve_stage(peak_timepoint, arg_name="peak_timepoint")
    if ratio_epsilon is None:
        ratio_epsilon = default_ratio_epsilon()
    ratio_epsilon = float(ratio_epsilon)

    cassette = reporter_cassette_from_env(_reporter_cassette)
    mp_seq, cargo_seq, insertion_site, provenance = _resolve_reporter_scaffold(
        cassette, cargo_seq, fp_name, insertion_site, include_utr, legacy_scaffold
    )
    if cassette is not None:
        if start_sequence is not None and cassette.validate_element(start_sequence) != cassette.element:
            raise ValueError("ISM must start from the editable interval of the imported reporter.")
        start_sequence = cassette.element
    elif start_sequence is None:
        start_sequence = generate_random_sequence(element_length, seed=seed)
        if verbose:
            print(f"Generated random starting sequence: {len(start_sequence)} bp")

    tools = _get_scoring_instance(insertion_site, cassette)
    if cassette is None:
        tools.minimal_promoter_seq = mp_seq
    if verbose:
        print(f"Using {provenance['scaffold']} scaffold "
              f"(minP {len(mp_seq)}bp, cargo {len(cargo_seq)}bp)")

    temporal_objective = None
    if temporal_pattern is not None:
        from agenticcre.design.temporal_objective import build_temporal_objective
        from agenticcre.tools.zebrafish_decima_tools import _strip_stage_sequence

        # Strip for MATCHING, report as written. The DanioCell bins the atlas
        # publishes are padded (" 24-34") and the task table is stripped at
        # load time, so a padded stage reaches
        # `temporal_objective.celltype_timepoint_to_tasks` as a key that cannot
        # match. `optimize_sequence` strips its own arguments, but this call
        # happens BEFORE that and so bypassed it: a padded request raised
        # "not found at timepoints" with an empty available list.
        # `_strip_stage_sequence` keeps order and repeats, which `_normalize_stage`
        # would not -- a pattern that revisits a stage is a plateau, not a
        # duplicate. `timepoints` itself is left alone so the result echoes the
        # caller's own spelling.
        _match_timepoints = (
            None if timepoints is None else _strip_stage_sequence(list(timepoints))
        )

        # Validate the requested stages before prediction; the single-stage
        # timepoint argument does not participate in a temporal experiment.
        temporal_objective = build_temporal_objective(
            target_celltype=target_celltype,
            timepoints=_match_timepoints,
            temporal_pattern=temporal_pattern,
            peak_timepoint=peak_timepoint,
            lambda_offtarget=lambda_offtarget,
            lambda_pattern=lambda_pattern,
            lambda_smooth=lambda_smooth,
            lambda_magnitude=lambda_magnitude,
        )

    # Declared for BOTH paths. The guard fields below are populated only by the
    # non-temporal branch, and the result dict reads them unconditionally, so
    # leaving them to that branch raised UnboundLocalError on every temporal
    # run. None here means "no guard information", which is distinct from the
    # False the non-temporal path sets when it measured a clean gap.
    start_score_error = None
    start_score_floored = None
    start_score_floor_reasons = None
    start_background_report = None
    # The temporal path carries its stage contract in `timepoints` and never
    # calls `resolve_targets`, so there is no resolution to read `stages_missing`
    # off. Empty rather than None: the result dict calls `.get` on it.
    resolution: Dict[str, Any] = {}

    if cassette is None:
        initial_pred = tools.predict_activity(start_sequence, cargo_seq)
    else:
        initial_pred = tools.predict_activity(**cassette.prediction_args(start_sequence))
        provenance["checkpoint_provenance"] = tools.checkpoint_provenance
    if temporal_objective is not None:
        initial_diagnostics = temporal_objective.get_diagnostics(initial_pred)
        start_score = float(initial_diagnostics["total_score"])
        # Equal stage weighting matches the temporal objective, even where
        # the number of background heads differs across stages.
        start_target_mean = float(np.mean(initial_diagnostics["target_means"]))
        start_background_mean = float(np.mean(initial_diagnostics["offtarget_means"]))
    else:
        # Resolve targets up front. Reports which requested cell types have no head
        # instead of failing with a bare "not found", so the caller can correct the
        # name without a second tool call.
        resolution = tools.resolve_targets(target_celltype, timepoint)

        if resolution["n_resolved"] == 0:
            return {
                **provenance,
                "error": (
                    f"No tasks found for {resolution['requested']} at {timepoint}"
                ),
                "targets_requested": resolution["requested"],
                "targets_dropped": resolution["unresolved"],
                "near_misses": resolution.get("near_misses"),
                "needs_biological_judgement": resolution.get(
                    "needs_biological_judgement"
                ),
                "available_celltypes": resolution.get("available_celltypes", []),
                "hint": (
                    "Cell type names must match the checkpoint vocabulary exactly. "
                    "See near_misses for similar-LOOKING names, but note the score "
                    "is string similarity, not biological relatedness: at 16hpf "
                    "'cardiomyocyte' scores highest against 'myotome' (heart vs "
                    "skeletal muscle). Pick the biologically correct label from "
                    "available_celltypes, then retry."
                ),
                "best_sequence": start_sequence,
                "best_score": 0.0,
            }

        target_indices = np.array(resolution["target_indices"])
        background_indices = np.array(resolution["background_indices"])
        _multitarget = resolution["n_resolved"] > 1

        start_target_mean = float(initial_pred[target_indices].mean())
        start_background_mean = float(initial_pred[background_indices].mean())

        # Score the starting sequence with the SAME objective the run will use.
        # This was previously hardcoded to the `simple` formula (T - B), so for a
        # log_gap run `improvement` subtracted a raw difference from a log ratio.
        # Where the objective does not support the mode, report None rather than a
        # number that mixes scales.
        #
        # `background_groups` is NOT optional here. A multi-stage request keys each
        # target group (cell type, stage), and `_compute_multitarget_objective`
        # raises on a per-stage key without it rather than answer the pooled
        # question. Omitting it turned that guard into a silent null: every run in
        # the four-bin 10-48 hpf batch returned start_score=None and therefore
        # improvement=None, which is the headline number of the report.
        #
        # The catch is ValueError ONLY, and it records what it caught. A ValueError
        # out of these two helpers is a structural refusal they document (a mode
        # with no K-target form, a target group with zero background heads), so a
        # None here is an answer. Anything else — an AttributeError from a missing
        # method, a TypeError from a signature change — is a bug, and it now
        # propagates instead of being reported as "no start score available".
        # KEEPING ONLY ELEMENT [0] IS WHAT LOSES THE REASON. Both objectives
        # return the guard beside the score -- `per_target[group]["gap_defined"]`
        # and `["background_degenerate"]["reason"]` from the K-target form,
        # `reason` from element [3] of the single-target form under
        # `return_guard=True`. A floored gap is a FINITE SUBSTITUTE, so a caller
        # that drops those reads it as an ordinary number: `start_score` arrived
        # with `start_score_error` None beside it, and `improvement` was computed
        # from it. The reason is now carried out with the score.
        #
        # Read by INDEX, not by unpacking. The real methods return 4-tuples; a
        # test double that returns a 1-tuple stays exactly as unaffected as it was
        # before this block existed, rather than turning into a swallowed
        # "not enough values to unpack" ValueError and a null start_score.
        start_score = None
        try:
            if _multitarget:
                _returned = tools._compute_multitarget_objective(
                    initial_pred,
                    resolution["target_groups"],
                    background_indices,
                    objective_mode=objective_mode,
                    softmin_beta=softmin_beta,
                    background_groups=resolution.get("background_groups"),
                    ratio_epsilon=ratio_epsilon,
                )
                start_score = float(_returned[0])
                _start_per_target = _returned[3] if len(_returned) >= 4 else None
                if _start_per_target is not None:
                    start_score_floor_reasons = sorted({
                        v["background_degenerate"]["reason"]
                        for v in _start_per_target.values()
                        if v.get("background_degenerate") is not None
                    })
                    # The per-group head counts at the START sequence, in the same
                    # block that names which group set the score. The PI's rule is
                    # that a thin denominator is printed beside its gap, and the
                    # start score has denominators too.
                    from agenticcre.tools.zebrafish_decima_tools import (
                        ZebrafishDecimaTools as _ZDT,
                    )
                    start_background_report = _ZDT.background_report(
                        _start_per_target
                    )
            else:
                _returned = tools._compute_objective(
                    initial_pred,
                    target_indices,
                    background_indices,
                    objective_mode=objective_mode,
                    ratio_epsilon=ratio_epsilon,
                    # Element [3] is the guard reason, or None for a measured gap.
                    # Without this the same floored score comes back bare, and the
                    # UserWarning the 3-tuple form raises is not something a JSON
                    # tool result can carry to an agent.
                    return_guard=True,
                )
                start_score = float(_returned[0])
                if len(_returned) >= 4:
                    _guard = _returned[3]
                    start_score_floor_reasons = [] if _guard is None else [_guard]
            if start_score_floor_reasons is not None:
                start_score_floored = bool(start_score_floor_reasons)
        except ValueError as exc:
            start_score = None
            start_score_error = f"{type(exc).__name__}: {exc}"
            if verbose:
                print(
                    "WARNING: could not score the starting sequence with "
                    f"objective_mode={objective_mode!r}; start_score and "
                    f"improvement will be null. {start_score_error}"
                )

    # Auto-generate output_csv path if not provided. Prefix with the
    # coordinator's scratch dir (AGENTICCRE_SLURM_OUTPUT_DIR) when set so
    # the trajectory CSV lands next to the rest of the run's artifacts —
    # not wherever the MCP server happened to be cwd'd into (which has
    # historically been the repo root, polluting the worktree).
    if output_csv is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        # Both fields go through _fs_token: either may be a list, and a raw
        # f-string put the Python repr (brackets, quotes, commas, spaces) into
        # the path. The token is a pure function of the argument, so the same
        # request always yields the same stage/target part of the name.
        filename = (
            f"optimization_history_decima_{_fs_token(target_celltype, fallback='target')}_"
            f"{_fs_token(timepoint, fallback='allstages')}_{timestamp}.csv"
        )
        out_dir = os.environ.get("AGENTICCRE_SLURM_OUTPUT_DIR")
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
            output_csv = os.path.join(out_dir, filename)
        else:
            output_csv = filename
        if verbose:
            print(f"Saving optimization history to: {output_csv}")

    # Run optimization
    result = tools.optimize_sequence(
        start_sequence=start_sequence,
        target_celltype=target_celltype,
        timepoint=timepoint,
        max_iterations=max_iterations,
        cargo_seq=cargo_seq,
        early_stopping_patience=early_stopping_patience,
        min_improvement=min_improvement,
        verbose=verbose,
        output_csv=output_csv,
        # Temporal parameters (None by default = standard single-timepoint mode)
        temporal_pattern=temporal_pattern,
        timepoints=timepoints,
        lambda_offtarget=lambda_offtarget,
        lambda_pattern=lambda_pattern,
        lambda_smooth=lambda_smooth,
        lambda_magnitude=lambda_magnitude,
        peak_timepoint=peak_timepoint,
        # Objective function mode
        objective_mode=objective_mode,
        ratio_epsilon=ratio_epsilon,
        softmin_beta=softmin_beta,
        **({"reporter_cassette": cassette} if cassette is not None else {}),
    )

    # Check if converged early
    converged = result["num_iterations"] < max_iterations

    # Extract history as list of dicts for JSON serialization
    history = result.get("history")
    history_records = None
    if history is not None and hasattr(history, 'to_dict'):
        history_records = history.to_dict('records')

    output = {
        **provenance,
        "best_sequence": result["best_sequence"],
        "best_score": float(result["best_score"]),
        "best_round": result.get("best_round"),
        "start_score": start_score,
        "start_target_mean": start_target_mean,
        "start_background_mean": start_background_mean,
        "improvement": (
            None if start_score is None
            else float(result["best_score"]) - start_score
        ),
        # Why start_score is null, when it is. Absent on a successful scoring.
        # A null improvement with no reason attached is indistinguishable from
        # a run that was never scored, which is how the four-bin batch shipped
        # twelve reports with no headline number and no complaint.
        "start_score_error": start_score_error,
        # A FLOORED START SCORE IS NOT AN ERROR AND MUST NOT ARRIVE BARE.
        # `start_score_error` is None for it, because the objective answered;
        # it answered with a substitute. True here means `start_score` -- and
        # therefore `improvement`, which is derived from it -- rests on at
        # least one gap that was not measured. None means no guard information
        # was available (a test double that returns a short tuple), which is
        # distinct from False.
        "start_score_floored": start_score_floored,
        "start_score_floor_reasons": start_score_floor_reasons,
        "start_background_report": start_background_report,
        "objective_mode": result.get("objective_mode", objective_mode),
        # best_score / start_score / improvement are in the units of
        # objective_mode. Name that unit in the payload: "log_gap" alone has
        # meant four different formulas in this repository.
        "objective_epsilon": _resolved_objective_epsilon(result),
        "objective_formula": _objective_formula(
            result.get("objective_mode", objective_mode),
            bool(result.get("multitarget")),
            temporal=temporal_pattern is not None,
        ),
        "objective_formula_caveat": (
            None
            if temporal_pattern is not None
            else OBJECTIVE_FORMULA_CAVEATS.get(
                result.get("objective_mode", objective_mode)
            )
        ),
        # The epsilon that produced every score in this run. Recorded because
        # log_gap's ranking depends on it and because the live ISM display
        # recomputes its own log_gap with a DIFFERENT hardcoded epsilon
        # (cli/ism_viewer.py:199, cli/stream.py:748 use 0.01), so the displayed
        # number and the score do not agree and only this field says which
        # epsilon the score used.
        "ratio_epsilon": result.get("ratio_epsilon", ratio_epsilon),
        # Multi-target coverage. Present for every run so a summariser cannot
        # claim all K targets were optimized without contradicting these.
        "n_targets_requested": result.get("n_targets_requested"),
        "n_targets_optimized": result.get("n_targets_optimized"),
        "targets_requested": result.get("targets_requested"),
        "targets_optimized": result.get("targets_optimized"),
        "targets_dropped": result.get("targets_dropped"),
        "targets_dropped_reason": result.get("targets_dropped_reason"),
        # A substitution is a DIFFERENT experiment from the one requested; it is
        # reported separately so it can never be read as an exact match.
        "targets_substituted": result.get("targets_substituted"),
        "n_targets_substituted": result.get("n_targets_substituted"),
        "needs_biological_judgement": result.get("needs_biological_judgement"),
        "near_misses": result.get("near_misses"),
        "multitarget": result.get("multitarget"),
        "softmin_beta": result.get("softmin_beta"),
        # Per-group background accounting, straight from the runtime
        # (zebrafish_decima_tools.py:1875-1880). Without these the agent cannot
        # report a thin-background caveat, because it is never shown one: a
        # (cell type, stage) gap measured against fewer than
        # MIN_GROUP_BACKGROUND_HEADS off-target heads is one head's noise, and
        # it reads exactly like a good gap.
        "background_sizes": result.get("background_sizes"),
        "background_thin": result.get("background_thin"),
        # WHY A SCORE MAY NOT BE A MEASUREMENT. Every field below is computed
        # by the runtime (zebrafish_decima_tools.py:2101-2229) and used to stop
        # one hop short of here, so the agent was handed a score and no way to
        # learn that a group's gap is a finite SUBSTITUTE rather than a
        # measurement. An agent cannot caveat what it is not shown.
        #
        # `background_report` is the one block: heads per group, the thin-head
        # floor, the degenerate groups with their reasons, and `score_set_by`
        # -- which group the soft-min followed and over how many background
        # heads. `per_target_background_heads` puts that denominator beside
        # every gap, which is the PI's reporting rule for this batch: the
        # thinnest of the four 10-48 hpf bins carries 12 heads against 90-95
        # in the others, clears MIN_GROUP_BACKGROUND_HEADS, raises no flag,
        # and is still free to set the whole score.
        "background_report": result.get("background_report"),
        "background_degenerate": result.get("background_degenerate"),
        "background_degenerate_during_run": result.get(
            "background_degenerate_during_run"
        ),
        "score_uses_degenerate_background": result.get(
            "score_uses_degenerate_background"
        ),
        "per_target_gap": result.get("per_target_gap"),
        "per_target_background_heads": result.get(
            "per_target_background_heads"
        ),
        # Why the per-group block is absent when it is: the peak re-scoring
        # forward pass failed. Without it, a null `per_target` is
        # indistinguishable from a single-target run.
        "per_target_error": result.get("per_target_error"),
        # How often the floor fired across the rounds that ran, and for which
        # reasons. At ratio_epsilon 0 this is the number that says whether the
        # trajectory means anything; the guard keeps the scores finite, it does
        # not make a floored gap a measurement.
        "floor_fired_rounds": result.get("floor_fired_rounds"),
        "floor_fired_reasons": result.get("floor_fired_reasons"),
        # The GROUP axis, which a multi-stage request multiplies past the cell
        # -type axis: 3 cell types x 4 stages is 12 groups. n_targets_* above
        # count groups; these name the cell-type denominator separately so a
        # partial stage panel cannot be reported as a full one.
        "n_target_groups": result.get("n_target_groups"),
        "n_celltypes_requested": result.get("n_celltypes_requested"),
        "n_celltypes_optimized": result.get("n_celltypes_optimized"),
        # Which requested stages a cell type has no head at. Same omission
        # class as the five above, one layer further back: `resolve_targets`
        # produces it (zebrafish_decima_tools.py:960-964) but the runtime never
        # copies it onto its result, so it is taken from the resolution this
        # wrapper already holds. It is not cosmetic for this batch:
        # 'midbrain-hindbrain boundary' has no head in ' 10-12' on the rep0
        # DanioCell table, so its four-bin request silently becomes a three-bin
        # one and the group counts alone do not say which bin went.
        "stages_missing": (
            result.get("stages_missing") or resolution.get("stages_missing")
        ),
        "per_target_T": result.get("per_target_T"),
        "per_target": result.get("per_target"),
        "min_target_mean": result.get("min_target_mean"),
        "max_target_mean": result.get("max_target_mean"),
        "dark_targets": result.get("dark_targets"),
        "num_iterations": result["num_iterations"],
        "target_mean": float(result["target_mean"]),
        "background_mean": float(result["background_mean"]),
        "final_round_score": result.get("final_round_score"),
        "final_round_sequence": result.get("final_round_sequence"),
        "converged": converged,
        "target_celltype": target_celltype,
        "timepoint": timepoint,
        "history": history_records,  # Per-round optimization history
        "output_csv": output_csv,  # Path where history was saved
    }

    if cassette is not None:
        optimized_cassette = cassette.with_element(output["best_sequence"])
        output["optimized_cassette_sequence"] = optimized_cassette
        output["optimized_cassette_sha256"] = hashlib.sha256(optimized_cassette.encode("ascii")).hexdigest()

    # On a single-target, non-temporal log_gap run, best_score IS a log_gap, so
    # it carries the same identity block decima_predict emits and the two
    # numbers are directly comparable. Two cases are deliberately excluded
    # because their objective_mode says "log_gap" while the score is something
    # else:
    #   multi-target: the score is a soft-min over per-target gaps, so the
    #       worst target dominates and the value is not a gap.
    #   temporal: temporal_pattern makes optimize_sequence score with the
    #       temporal objective and then echo the requested objective_mode, so
    #       "log_gap" in the payload is the request and not the formula.
    # objective_formula names the actual formula in both cases.
    if (
        output["objective_mode"] == "log_gap"
        and not output.get("multitarget")
        and temporal_pattern is None
    ):
        output.update(log_gap_provenance(output["objective_epsilon"]))

    # Add temporal fields if using temporal objective
    if temporal_pattern is not None:
        output["temporal_pattern"] = temporal_pattern
        output["timepoints"] = result.get("timepoints", timepoints)
        if "temporal_diagnostics" in result:
            output["temporal_diagnostics"] = result["temporal_diagnostics"]

    return output


def decima_list_celltypes(
    timepoint: StageArg = STAGE_UNSET,
) -> Dict[str, Any]:
    """
    List all available cell types at a given developmental stage.

    Args:
        timepoint: Developmental stage. ONE stage string, or a LIST of stage
                  strings to get the union of the vocabularies at those
                  stages. Padded (' 24-34') and trimmed ('24-34') spellings
                  resolve to the same heads. Omit it to take the CONFIGURED
                  checkpoint's default; pass None for every stage. A stage
                  outside the configured vocabulary raises
                  StageVocabularyError instead of returning count=0, which a
                  caller reads as "this checkpoint has no cell types here".

    Returns:
        Dict with:
            - celltypes: List of unique cell type names
            - count: Number of unique cell types
            - timepoint: The NORMALISED stage or stage list that was matched
            - checkpoint: Which checkpoint's vocabulary the stage came from
            - stage_vocabulary: That checkpoint's stage strings, verbatim
    """
    timepoint = resolve_stage(timepoint)
    tools = get_tools_instance()
    tools._load_model()  # Ensure model is loaded

    # Filter tasks by stage (support both 'timepoint' and 'stage.group' column
    # names). `_stage_mask` / `_normalize_stage` own this comparison: a raw
    # `== timepoint` matched zero padded DanioCell stages, and raised
    # "Lengths must match" outright on a stage list.
    from agenticcre.tools.zebrafish_decima_tools import (
        _normalize_stage,
        _stage_mask,
    )
    task_df = tools.task_df
    timepoint_col = 'timepoint' if 'timepoint' in task_df.columns else 'stage.group'
    stage = _normalize_stage(timepoint)
    timepoint_tasks = task_df[_stage_mask(task_df[timepoint_col], stage)]

    # Support V1 (cell_type), V2 (zebrafish_anatomy_ontology_class_fine), V3 (identity.super) column names
    if 'zebrafish_anatomy_ontology_class_fine' in task_df.columns:
        celltype_col = 'zebrafish_anatomy_ontology_class_fine'
    elif 'identity.super' in task_df.columns:
        celltype_col = 'identity.super'
    else:
        celltype_col = 'cell_type'
    celltypes = sorted(timepoint_tasks[celltype_col].unique().tolist())

    info = checkpoint_stage_vocabulary()
    return {
        "celltypes": celltypes,
        "count": len(celltypes),
        "timepoint": stage,
        "checkpoint": info["checkpoint"],
        "stage_vocabulary": info["vocabulary"],
    }


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

DECIMA_TOOL_SCHEMAS = [
    {
        "name": "decima_predict",
        "description": (
            "Predict regulatory activity of a DNA sequence across "
            + checkpoint_head_phrase()
            + ". Returns summary statistics (mean, max, min, std) of the "
            "predicted activity. With a target_celltype the result also "
            "carries log_gap and a log_gap_definition_id / log_gap_formula / "
            "log_gap_epsilon block naming the formula behind the value. Read "
            "that block before comparing a log_gap against any other number: "
            "the name alone has meant four different formulas here."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sequence": {
                    "type": "string",
                    "description": "DNA sequence to predict (e.g., 200bp enhancer). Must contain only A, T, C, G characters."
                },
                "cargo_seq": {
                    "type": "string",
                    "description": "Cargo sequence appended after element. Defaults to EBFP (717bp) to match training constructs. Pass empty string for no cargo. Cannot be used with fp_name.",
                },
                "fp_name": {
                    "type": "string",
                    "description": "Fluorescent protein name from construct registry (e.g., 'EBFP', 'eGFP', 'mCherry'). Alternative to cargo_seq."
                },
                "insertion_site": {
                    "type": "string",
                    "description": "Preset insertion site name (e.g., 'MHB_default', 'pIGLET14a', 'pIGLET24b'). Overrides default MHB locus."
                },
                "include_utr": {
                    "type": "boolean",
                    "description": "Whether to append SV40 polyA UTR after the FP cargo. Only used with fp_name.",
                    "default": False
                },
                "target_celltype": {
                    "type": ["string", "array"],
                    "items": {"type": "string"},
                    "description": (
                        "Optional target cell type, or a LIST of them. When "
                        "given, the prediction is split into target vs "
                        "background heads and target_mean / background_mean / "
                        "log_gap are added to the result."
                    )
                },
                "timepoint": stage_schema_fields(
                    "Developmental stage for the target-vs-background "
                    "split. ONE stage string, or a LIST of stage strings "
                    "to pool the heads at every listed stage into the "
                    "target set. A padded stage string and its trimmed "
                    "form resolve to the same heads. Only read when "
                    "target_celltype is given."
                )
            },
            "required": ["sequence"]
        }
    },
    {
        "name": "decima_filter_tasks",
        "description": (
            "Filter Decima prediction tasks by cell type and timepoint. "
            "Returns indices of target cell type tasks and background (all other) tasks. "
            "Use this before optimization to identify which tasks to optimize for."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "target_celltype": {
                    "type": ["string", "array"],
                    "items": {"type": "string"},
                    "description": (
                        "Target cell type name (e.g., 'myotome', "
                        "'neural_crest', 'notochord'), or a LIST of names."
                    )
                },
                "timepoint": stage_schema_fields(
                    "Developmental stage. ONE stage string, or a LIST of "
                    "stage strings to report the heads at every listed "
                    "stage. A padded stage string and its trimmed form "
                    "resolve to the same heads."
                )
            },
            "required": ["target_celltype"]
        }
    },
    {
        "name": "decima_optimize",
        "description": (
            "Optimize a DNA sequence for target cell type specificity using directed evolution. "
            "Iteratively mutates the sequence to maximize activity in target cells while "
            "minimizing activity in background cells. If no start_sequence is provided, "
            "generates a random sequence of the specified length (default: 200bp). "
            "Optionally supports temporal pattern optimization (increasing, decreasing, pulse, sustained) "
            "across multiple developmental timepoints."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "target_celltype": {
                    "type": ["string", "array"],
                    "items": {"type": "string"},
                    "description": (
                        "Target cell type to optimize for (e.g., 'myotome'), "
                        "or a LIST for a multi-target design (soft-min over "
                        "per-target gaps, all targets excluded from the "
                        "background)."
                    )
                },
                "start_sequence": {
                    "type": "string",
                    "description": "Starting DNA sequence to optimize. If not provided, generates random sequence of element_length bp."
                },
                "seed": {
                    "type": "integer",
                    "default": 42,
                    "description": "Seed for random initial DNA (default: 42). Ignored when start_sequence is supplied; does not seed model execution."
                },
                "timepoint": stage_schema_fields(
                    STAGE_LIST_DESCRIPTION
                    + " Used when temporal_pattern is not set; for a "
                    "shaped trajectory over stages use temporal_pattern "
                    "+ timepoints instead.",
                    multi_target_note=True,
                ),
                "ratio_epsilon": ratio_epsilon_schema_field(),
                "element_length": {
                    "type": "integer",
                    "description": "Length of sequence to generate if no start_sequence provided (default: 200)",
                    "default": 200
                },
                "max_iterations": {
                    "type": "integer",
                    "description": "Maximum optimization rounds (default: 100)",
                    "default": 100
                },
                "cargo_seq": {
                    "type": "string",
                    "description": "Cargo sequence appended after element. Defaults to EBFP (717bp) to match training constructs. Pass empty string for no cargo. Cannot be used with fp_name.",
                },
                "fp_name": {
                    "type": "string",
                    "description": "Fluorescent protein name from construct registry (e.g., 'EBFP', 'eGFP', 'mCherry'). Alternative to cargo_seq."
                },
                "insertion_site": {
                    "type": "string",
                    "description": "Preset insertion site name (e.g., 'MHB_default', 'pIGLET14a', 'pIGLET24b'). Overrides default MHB locus."
                },
                "include_utr": {
                    "type": "boolean",
                    "description": "Whether to append SV40 polyA UTR after the FP cargo. Only used with fp_name.",
                    "default": False
                },
                "output_csv": {
                    "type": "string",
                    "description": "Path to save optimization history CSV with per-iteration scores."
                },
                "temporal_pattern": {
                    "type": "string",
                    "enum": ["increasing", "decreasing", "pulse", "sustained"],
                    "description": "Optional temporal pattern to optimize for. If set, optimizes across multiple timepoints with the specified pattern constraint."
                },
                "timepoints": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Ordered stage trajectory to optimize over (required "
                        "if temporal_pattern is set). Order and repeats are "
                        "kept. Every stage must be in the configured "
                        "checkpoint's vocabulary."
                        + stage_vocabulary_sentence()
                    )
                },
                "lambda_pattern": {
                    "type": "number",
                    "description": "Weight for temporal pattern violation penalty (default: 0.3)",
                    "default": 0.3
                },
                "peak_timepoint": {
                    "type": "string",
                    "description": "For 'pulse' pattern, the timepoint at which expression should peak"
                }
            },
            "required": ["target_celltype"]
        }
    },
    {
        "name": "decima_list_celltypes",
        "description": (
            "List all available cell types at a given developmental timepoint. "
            "Use this to discover what cell types can be targeted for optimization."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "timepoint": stage_schema_fields(
                    "Developmental stage. ONE stage string, or a LIST of "
                    "stage strings to get the union of the vocabularies at "
                    "those stages. A padded stage string and its trimmed "
                    "form resolve to the same heads."
                )
            },
            "required": []
        }
    }
]


# =============================================================================
# TOOL DISPATCHER
# =============================================================================

TOOL_FUNCTIONS = {
    "decima_predict": decima_predict,
    "decima_filter_tasks": decima_filter_tasks,
    "decima_optimize": decima_optimize,
    "decima_list_celltypes": decima_list_celltypes,
}


def handle_tool_call(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """
    Dispatch a tool call to the appropriate function.

    This is the main entry point for handling tool calls from the Anthropic API.

    Args:
        tool_name: Name of the tool to call
        tool_input: Dictionary of tool input parameters

    Returns:
        Tool result as a dictionary

    Raises:
        ValueError: If tool_name is not recognized

    Example:
        >>> result = handle_tool_call("decima_predict", {"sequence": "ATCG" * 50})
        >>> print(result["mean"])
    """
    if tool_name not in TOOL_FUNCTIONS:
        raise ValueError(
            f"Unknown tool: {tool_name}. "
            f"Available tools: {list(TOOL_FUNCTIONS.keys())}"
        )

    try:
        return TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }


def get_tool_schemas() -> List[Dict[str, Any]]:
    """Get all Decima tool schemas for Anthropic API."""
    return DECIMA_TOOL_SCHEMAS


def get_available_tool_names() -> List[str]:
    """Get list of available tool names."""
    return list(TOOL_FUNCTIONS.keys())
