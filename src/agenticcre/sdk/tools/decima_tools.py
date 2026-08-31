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

import json
import logging
import os
import re

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np

from agenticcre.data import paths
from agenticcre.sdk.tools._log_gap import log_gap
from agenticcre.sdk.tools._opt_cap import clamp_opt_iterations

logger = logging.getLogger(__name__)


# =============================================================================
# EBFP CARGO SEQUENCE (717bp)
# =============================================================================
# Enhanced Blue Fluorescent Protein coding sequence used in zebrafish reporter
# constructs. The Decima model was trained on constructs with this cargo downstream
# of the enhancer element. Predictions without EBFP cargo yield different per-celltype
# scores and ISM trajectories, leading to non-reproducible results vs baseline.
#
# Source: 02_evolve_with_start_sequence.py (Mathias Voges baseline scripts)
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

    Uses the same RNG as Mathias' optimization scripts to ensure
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
    **kwargs
) -> Any:
    """
    Get or create ZebrafishDecimaTools singleton instance.

    Args:
        checkpoint_dir: Path to Decima checkpoint directory.
                       Defaults to DECIMA_CHECKPOINT_DIR env var.
        genome: Genome assembly (default: GRCz11)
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

        _tools_instance = ZebrafishDecimaTools(
            checkpoint_dir=checkpoint_dir,
            genome=genome,
            tss_location=tss_location,
            device=device,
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
# STAGE VOCABULARY GUARDS
# =============================================================================
# Every task lookup in this module matches by EXACT STRING against the loaded
# checkpoint's task table. A caller string outside that vocabulary therefore
# selects zero heads, and each tool used to return count 0 (or, in
# decima_predict, a NaN target/background/log_gap triple) as a clean success --
# indistinguishable from a real but empty bin. Resolve the caller string
# against the LIVE task table instead, and raise when it cannot be resolved.
#
# Raising rather than returning count 0 is the mechanism the Run4 triage
# context asks for. It re-labels history: a call that Run3 graded as successful
# now appears in the observation log and the digests as a tool error.

_STAGE_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*(hpf|dpf|h|d)?$", re.IGNORECASE)

# Words too generic to be a spelling signal. Without these, a query for
# "retinal rod cell" matches every label ending in "cell".
_GENERIC_LABEL_WORDS = {"cell", "cells", "type", "types", "tissue", "tissues"}


def _columns(task_df: Any) -> List[str]:
    """Column names of a task table, or [] when it is not a real frame."""
    cols = getattr(task_df, "columns", None)
    if cols is None:
        return []
    try:
        return [str(c) for c in cols]
    except TypeError:
        return []


def _celltype_column(task_df: Any) -> str:
    """The celltype label column for whichever task schema is loaded."""
    cols = _columns(task_df)
    for name in (
        "zebrafish_anatomy_ontology_class_fine",  # Zebrahub (V2)
        "identity.super",                         # DanioCell (V3)
        "cell_type",                              # V1
    ):
        if name in cols:
            return name
    return "cell_type"


def _stage_column(task_df: Any) -> Optional[str]:
    """The stage column for whichever task schema is loaded, or None."""
    cols = _columns(task_df)
    for name in ("timepoint", "stage.group"):
        if name in cols:
            return name
    return None


def _stage_hours(stage: Any) -> Optional[float]:
    """Age in hours post fertilisation for a stage label, or None.

    Replaces the hardcoded hpf/dpf alias table the first draft of this fix
    carried. That table was Zebrahub-only and half dead: 1dpf, 4dpf, 6dpf and
    7dpf are absent from the ten-value Zebrahub vocabulary (10hpf, 12hpf,
    14hpf, 16hpf, 19hpf, 24hpf, 2dpf, 3dpf, 5dpf, 10dpf), and on DanioCell,
    whose stripped stage.group bins run '3-4' ... '108-118', '120', every entry
    misses. Parsing the age instead works on both: '48hpf' and '2dpf' both read
    48.0, and '120hpf' reads 120.0, which matches DanioCell's literal '120'.

    DanioCell range bins take their lower bound, which is enough both to order
    them and to match an hpf query.
    """
    text = str(stage).strip().lower().split("-")[0].strip()
    match = _STAGE_RE.match(text)
    if match is None:
        return None
    value = float(match.group(1))
    unit = match.group(2)
    if unit in ("dpf", "d"):
        return value * 24.0
    return value  # bare numbers and hpf are already hours


def _sorted_stages(values: Any) -> List[str]:
    """Stage labels in DEVELOPMENTAL order, deduplicated.

    A lexical sort puts '10dpf' second in the Zebrahub vocabulary, which reads
    as a real ordering and is not one.
    """
    def key(value: str):
        hours = _stage_hours(value)
        if hours is None:
            return (1, 0.0, value)
        return (0, hours, value)
    return sorted({str(v) for v in values}, key=key)


def available_timepoints(tools: Any) -> List[str]:
    """This checkpoint's real stage vocabulary, read from its task table.

    Reads the live table rather than a hardcoded list, so it is correct for the
    Zebrahub ('timepoint') and DanioCell ('stage.group') schemas alike. Returns
    [] only when the table exposes NEITHER column, which callers must report as
    "unknown", never publish as an empty vocabulary.
    """
    loader = getattr(tools, "_load_model", None)
    if callable(loader):
        loader()  # populate task_df if the model is not loaded yet
    task_df = getattr(tools, "task_df", None)
    column = _stage_column(task_df)
    if column is None:
        return []
    return _sorted_stages(task_df[column].dropna().unique())


def resolve_timepoint(tools: Any, timepoint: str) -> Tuple[str, bool]:
    """Validate a caller stage against this checkpoint's vocabulary.

    Returns (timepoint, timepoint_validated). The string is returned unchanged:
    this function never substitutes a stage. An hpf spelling of a dpf stage
    raises WITH a suggestion, so the agent re-issues the call and names the
    stage itself. Silent substitution would move the stage a design is scored
    at without the agent ever naming it, and this repo already lost 9 of 36
    CRE-DesignBench verdicts to a stage-vocabulary mismatch.

    timepoint_validated is False only in the unknown-schema fallthrough, where
    there is no vocabulary to check against and the call is let through.

    Raises:
        ValueError: naming every legal value, and the equivalent stage when one
            exists, whenever the string is outside a KNOWN vocabulary.
    """
    legal = available_timepoints(tools)
    if not legal:
        logger.warning(
            "Decima task table exposes neither 'timepoint' nor 'stage.group'; "
            "stage validation is disabled for %r and the reply carries "
            "timepoint_validated: False.", timepoint,
        )
        return str(timepoint), False
    if timepoint in legal:
        return str(timepoint), True

    suggestion = ""
    hours = _stage_hours(timepoint)
    if hours is not None:
        same_age = [s for s in legal if _stage_hours(s) == hours]
        if same_age:
            suggestion = (
                f" {timepoint!r} is the same age as {same_age[0]!r} in this "
                f"vocabulary - did you mean {same_age[0]!r}? Re-issue the call "
                "with that spelling. This tool does not substitute a stage on "
                "your behalf, because that would change the stage your design "
                "is scored at without you naming it."
            )
    raise ValueError(
        f"timepoint {timepoint!r} is not in this checkpoint's vocabulary. "
        f"Legal values ({len(legal)}, developmental order): {legal}."
        f"{suggestion} Matching is exact-string, so an unvalidated stage would "
        "otherwise select zero heads and return count 0 as a clean success."
    )


def _labels_at_timepoint(tasks: Any) -> List[str]:
    """Sorted celltype labels present in a task slice.

    Returns [] when the slice carries no recognised label column, so a caller
    with an unexpected schema is never blocked by a KeyError.
    """
    column = _celltype_column(tasks)
    if column not in _columns(tasks):
        return []
    return sorted(str(v) for v in tasks[column].dropna().unique())


def _label_timepoints(tools: Any, label: str) -> List[str]:
    """Stages where this EXACT label exists, in developmental order.

    [] means the label appears nowhere in this checkpoint, which is a different
    answer from "not at the stage you asked about". This is the field that would
    have unblocked three Run3 runs: 'primordial germ cell' exists at 12hpf and
    14hpf and L2 probed only 16/10/24hpf; 'dermal bone' and 'cartilage element'
    exist at 5dpf and N1/N2 probed only 24hpf.
    """
    task_df = getattr(tools, "task_df", None)
    stage_col = _stage_column(task_df)
    ct_col = _celltype_column(task_df)
    if stage_col is None or ct_col not in _columns(task_df):
        return []
    rows = task_df[task_df[ct_col].astype(str) == str(label)]
    return _sorted_stages(rows[stage_col].dropna().unique())


def _spelling_hints(
    tools: Any, query: str, available: List[str], limit: int = 8
) -> Dict[str, List[str]]:
    """Available labels sharing a distinctive word with the query.

    A SPELLING hint only, never a recommendation. On the real Zebrahub
    vocabulary it is empty for 'rod photoreceptor', 'chondrocyte' and
    'osteoblast', and its one hit for 'lateral plate mesoderm' ('posterior
    lateral line ganglion') is a false lead. Each hit carries the stages where
    that label exists, so a hint the caller follows is checkable.
    """
    low_query = str(query).lower().replace("_", " ")
    words = {
        w for w in low_query.split()
        if len(w) > 3 and w not in _GENERIC_LABEL_WORDS
    }
    hints: Dict[str, List[str]] = {}
    for label in available:
        low = str(label).lower()
        if low in low_query or any(w in low for w in words):
            hints[str(label)] = _label_timepoints(tools, label)
        if len(hints) >= limit:
            break
    return hints


def _zero_target_warning(
    target_celltype: Any, timepoint: str, n_available: int
) -> str:
    """The message for celltypes that matched no head at this stage.

    Accepts one label or a list of them, because decima_optimize now resolves K
    targets at once (main / PR #282) while decima_filter_tasks still resolves
    exactly one.

    Says only what is checkable. An earlier draft asserted the label "is not
    spelled this way here - which is not the same as the cell type being
    absent"; that is false for 'retinal rod cell', 'lateral plate mesoderm',
    'chondrocyte' and 'osteoblast' on the Zebrahub vocabulary, and it pushes an
    agent off a correct abstention.
    """
    if isinstance(target_celltype, (list, tuple, set)):
        names = ", ".join(repr(str(n)) for n in target_celltype)
    else:
        names = repr(str(target_celltype))
    return (
        f"target_celltype {names} was not found among the "
        f"{n_available} labels present at {timepoint}. The cell type may "
        "genuinely be absent at this stage. Read available_celltypes before "
        "concluding it is unavailable, and read label_timepoints: it names the "
        "stages where this exact label DOES exist, and is empty when the label "
        "appears nowhere in this checkpoint. spelling_hints is a spelling hint "
        "only, never a recommendation."
    )


# =============================================================================
# START-SCORE PARITY ALLOWLIST — FALLBACK ONLY SINCE D12
# =============================================================================
# decima_optimize reports `improvement` as best_score - start_score, and both
# now come from one place: optimize_sequence scores round 0 (the unmutated seed)
# with the SAME local scorer it uses for every in-loop round and returns that
# value, so decima_optimize republishes it rather than re-deriving one here.
# THE LIBRARY IS THE AUTHORITY. This table is reached only when a producer
# reports no seed score at all — nothing in this repo is such a producer, and it
# is kept so a stubbed or older optimizer degrades to a linear start_score that
# declares itself unreadable instead of raising a KeyError.
#
# The three modes below are the ones this layer can reproduce, each proven
# against the cascade branch AND against the sibling _compute_objective (which
# the ISM loop never calls, and which disagrees with the cascade on
# hybrid_ratio, hybrid_weighted_ratio, min_gap, two_phase, similarity_weighted
# and the bent_* family). Do not extend this table: adding a fourth formula
# here would re-create the second definition D12 removed.
#
# Line numbers are post-merge, in src/agenticcre/tools/zebrafish_decima_tools.py.
# The same three modes are exactly MULTITARGET_OBJECTIVES (:1726), so the
# multi-target branch of decima_optimize needs no second table.
_START_SCORE_ALLOWLIST = {
    # cascade :1386-1390 (ln, ratio_epsilon 0.1) == _compute_objective :1702-1703
    # decima_optimize never passes ratio_epsilon, so both sides use the 0.1
    # default at :798 and :1687, which is the shared helper's default too.
    "log_gap": lambda t, b: log_gap(t, b),
    # cascade :1397-1400 (the final else)        == _compute_objective :1704-1705
    "simple": lambda t, b: t - b,
    # cascade :1391-1396                         == _compute_objective :1706-1707
    "target_only": lambda t, b: t,
}


# =============================================================================
# TOOL FUNCTIONS
# =============================================================================

def decima_predict(
    sequence: str,
    cargo_seq: str = EBFP_CARGO_SEQ,
    fp_name: Optional[str] = None,
    insertion_site: Optional[str] = None,
    include_utr: bool = False,
    return_full: bool = False,
    target_celltype: Optional[str] = None,
    timepoint: str = "16hpf",
    legacy_scaffold: bool = False,
) -> Dict[str, Any]:
    """
    Predict regulatory activity across 304 zebrafish cell types.

    This wraps ZebrafishDecimaTools.predict_activity() with a clean interface
    suitable for API tool calling.

    Args:
        sequence: DNA sequence (e.g., 200bp enhancer element)
        cargo_seq: Cargo sequence appended after element. Defaults to EBFP (717bp)
                  to match training constructs. Pass "" for no cargo.
                  Cannot be used together with fp_name.
        fp_name: Optional fluorescent protein name from construct registry
                (e.g., 'EBFP', 'eGFP'). Resolves cargo sequence automatically.
        insertion_site: Optional preset insertion site name (e.g., 'pIGLET14a').
                       Overrides the default MHB locus.
        include_utr: Whether to append SV40 polyA UTR after the FP cargo.
                    Only used when fp_name is provided.
        return_full: If True, include full predictions array (large!)
        target_celltype: Optional target cell type (e.g., 'midbrain hindbrain
                        boundary'). When provided, the predictions are split into
                        target vs background tasks and target_mean/background_mean/
                        log_gap are added to the result.
        timepoint: Developmental timepoint used for celltype filtering when
                  target_celltype is provided (default: '16hpf'). Validated
                  against the loaded checkpoint's stage vocabulary; a stage
                  outside it raises ValueError naming the legal values.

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
              log_gap is ln(T+0.1) - ln(B+0.1), the optimizer's log_gap
              objective, so it is comparable with a decima_optimize best_score
              run under objective_mode='log_gap'.
            - timepoint_validated (only when target_celltype is provided):
              False when the task table exposes no stage column at all, so the
              stage could not be checked

    Example:
        >>> result = decima_predict("ATCGATCG" * 25)
        >>> print(f"Mean activity: {result['mean']:.4f}")
        >>> # Using construct registry
        >>> result = decima_predict("ATCGATCG" * 25, fp_name="EBFP")
        >>> # Celltype-aware target-vs-background
        >>> result = decima_predict(
        ...     "ATCGATCG" * 25,
        ...     target_celltype="midbrain hindbrain boundary",
        ...     timepoint="16hpf",
        ... )
        >>> print(f"log_gap: {result['log_gap']:.4f}")
    """
    # Resolve cargo from construct registry if fp_name provided
    if fp_name is not None and cargo_seq:
        raise ValueError("Cannot specify both fp_name and cargo_seq. Use one or the other.")
    if fp_name is not None:
        from agenticcre.construct import build_construct
        construct = build_construct(fp_name=fp_name, include_utr=include_utr)
        cargo_seq = construct.cargo_sequence

    tools = get_tools_instance(insertion_site=insertion_site)

    # Realistic reporter scaffold (default), consistent with decima_optimize: score
    # the enhancer UPSTREAM of the beta-globin minimal promoter driving mNeonGreen +
    # SV40 polyA. An explicit fp_name/cargo_seq or legacy_scaffold=True reverts to the
    # legacy element-at-TSS EBFP model. Passed PER-CALL so it never depends on
    # leftover singleton state.
    from agenticcre.construct import build_scaffold
    explicit_cargo = fp_name is not None or cargo_seq != EBFP_CARGO_SEQ
    if legacy_scaffold or explicit_cargo:
        mp_seq = ""
    else:
        scaffold = build_scaffold()
        cargo_seq = scaffold.transcript_body
        mp_seq = scaffold.minimal_promoter_seq
    predictions = tools.predict_activity(
        element_sequence=sequence,
        cargo_seq=cargo_seq,
        minimal_promoter_seq=mp_seq,
    )

    result = {
        "shape": list(predictions.shape),
        "num_tasks": int(predictions.shape[0]) if len(predictions.shape) > 0 else 1,
        "mean": float(np.mean(predictions)),
        "max": float(np.max(predictions)),
        "min": float(np.min(predictions)),
        "std": float(np.std(predictions)),
    }

    # Celltype-aware target-vs-background summary (real MHB T/B/log_gap).
    if target_celltype is not None:
        # filter_celltypes ANDs celltype and stage, so an out-of-vocabulary
        # stage empties BOTH frames and np.mean over an empty slice makes
        # target_mean, background_mean and log_gap all NaN -- returned under a
        # success shape. Guard before the lookup, not after.
        timepoint, timepoint_validated = resolve_timepoint(tools, timepoint)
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
        result["timepoint_validated"] = timepoint_validated
        result["target_count"] = int(len(target_idx))
        result["background_count"] = int(len(background_idx))
        result["target_mean"] = target_mean
        result["background_mean"] = background_mean
        # log_gap = log of the target-vs-background expression ratio (positive
        # when the sequence is more active in the target than the background).
        # The shared helper is the optimizer's definition: natural log,
        # epsilon 0.1. This key previously carried log2 with epsilon 1e-8, a
        # 1.44x different number under the same name, so a predict result could
        # not be compared against an optimizer best_score.
        result["log_gap"] = log_gap(target_mean, background_mean)

    if return_full:
        result["predictions"] = predictions.tolist()

    return result


def decima_filter_tasks(
    target_celltype: str,
    timepoint: str = "16hpf"
) -> Dict[str, Any]:
    """
    Filter Decima prediction tasks by cell type and timepoint.

    This identifies which task indices correspond to the target cell type
    and which are background (all other cell types at same timepoint).

    Args:
        target_celltype: Target cell type name (e.g., 'myotome', 'neural_crest')
        timepoint: Developmental timepoint (e.g., '16hpf', '24hpf'). Validated
                  against the loaded checkpoint's stage vocabulary; a stage
                  outside it raises ValueError naming the legal values.

    Returns:
        Dict with:
            - target_count: Number of target tasks
            - background_count: Number of background tasks
            - target_indices: List of target task indices
            - background_indices: List of background task indices
            - target_celltypes: Unique cell types in target
            - timepoint: The timepoint used
            - timepoint_validated: False when the task table exposes no stage
              column at all, so the stage could not be checked
            - available_celltypes / label_timepoints / spelling_hints /
              warning: only when target_count is 0 (see below)

    Raises:
        ValueError: when timepoint is outside a KNOWN stage vocabulary.

    Example:
        >>> result = decima_filter_tasks("myotome", "16hpf")
        >>> print(f"Found {result['target_count']} target tasks")
    """
    tools = get_tools_instance()
    timepoint, timepoint_validated = resolve_timepoint(tools, timepoint)
    target_tasks, background_tasks = tools.filter_celltypes(
        target_celltype=target_celltype,
        timepoint=timepoint
    )

    # Supports V1 (cell_type), V2 (zebrafish_anatomy_ontology_class_fine) and
    # V3 (identity.super) column names.
    celltype_col = _celltype_column(target_tasks)

    result = {
        "target_count": len(target_tasks),
        "background_count": len(background_tasks),
        "target_indices": target_tasks.index.tolist(),
        "background_indices": background_tasks.index.tolist(),
        "target_celltypes": target_tasks[celltype_col].unique().tolist() if len(target_tasks) > 0 else [],
        "timepoint": timepoint,
        "timepoint_validated": timepoint_validated,
    }

    # A zero target count is a legitimate probe answer, but on its own it names
    # no vocabulary, so the caller cannot find the stage or the spelling that
    # would work. That is what blocked three Run3 runs -- L2 never queried
    # 12hpf or 14hpf, where 'primordial germ cell' exists, and N1/N2 never
    # queried 5dpf, where 'dermal bone' and 'cartilage element' exist.
    if len(target_tasks) == 0:
        available = _labels_at_timepoint(background_tasks)
        result["available_celltypes"] = available
        result["label_timepoints"] = _label_timepoints(tools, target_celltype)
        result["spelling_hints"] = _spelling_hints(tools, target_celltype, available)
        result["warning"] = _zero_target_warning(
            target_celltype, timepoint, len(available)
        )

    return result


def decima_optimize(
    target_celltype: Union[str, List[str]],
    start_sequence: Optional[str] = None,
    timepoint: str = "16hpf",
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
    # Background (off-target) panel scope
    background_timepoints: Optional[List[str]] = None,
    background_celltypes: Optional[List[str]] = None,
    # Multi-target soft-min sharpness (ignored for a single target)
    softmin_beta: float = 6.0,
    # Reporter scaffold: default = realistic (beta-globin minP + mNeonGreen + polyA).
    # legacy_scaffold=True (or an explicit fp_name/cargo_seq) => pre-2026-07 EBFP-at-TSS.
    legacy_scaffold: bool = False,
) -> Dict[str, Any]:
    """
    Optimize DNA sequence for target cell type specificity.

    Uses directed evolution (greedy ISM) to iteratively improve the sequence
    for specificity to the target cell type while minimizing background activity.

    Args:
        target_celltype: Target cell type (e.g., 'myotome'), or a list of them.
                        With more than one, the objective is a soft-min over
                        the per-target gaps, so the worst target dominates. A
                        requested cell type with no head at this stage is
                        DROPPED and reported, never scored as zero.
        start_sequence: Starting DNA sequence. If not provided, generates
                       random sequence of element_length bp.
        timepoint: Developmental timepoint (e.g., '16hpf') - used when
                  temporal_pattern is None. Validated against the loaded
                  checkpoint's stage vocabulary; a stage outside it raises
                  ValueError naming the legal values.
        element_length: Length of sequence to generate if no start_sequence
                       provided (default: 200)
        max_iterations: Maximum optimization rounds (default: 100)
        cargo_seq: Cargo sequence appended after element. Defaults to EBFP (717bp)
                  to match training constructs. Pass "" for no cargo.
                  Cannot be used together with fp_name.
        fp_name: Optional fluorescent protein name from construct registry
                (e.g., 'EBFP', 'eGFP'). Resolves cargo sequence automatically.
        insertion_site: Optional preset insertion site name (e.g., 'pIGLET14a').
                       Overrides the default MHB locus.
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
        timepoints: List of timepoints to optimize over (required if temporal_pattern is set)
                   e.g., ["16hpf", "19hpf", "24hpf", "5dpf", "10dpf"]
        lambda_offtarget: Off-target penalty weight (default: 1.0)
        lambda_pattern: Temporal pattern violation penalty (default: 0.3)
        lambda_smooth: Temporal smoothness penalty (default: 0.1)
        lambda_magnitude: Expression magnitude bonus (default: 0.1)
        peak_timepoint: For "pulse" pattern, the timepoint at which expression peaks
        background_timepoints: Timepoints the off-target panel is drawn from.
                   None (default) = the target timepoint only, which is NOT
                   "all non-target tasks". Pass e.g. ['16hpf', '24hpf'] to
                   score against a cross-timepoint background.
        background_celltypes: Restrict the off-target panel to these cell types.
                   None (default) = every cell type except the target.
        softmin_beta: Soft-min sharpness for a multi-target run. Ignored for a
                     single target, where soft_min of one value is exact.

    Returns:
        Dict with:
            - best_sequence: Optimized DNA sequence
            - best_score: Final objective score, in objective_mode's units
            - start_score: The optimizer's own forward inference on the
              unmutated seed, scored by the same cascade that produced
              best_score (history row 0 carries the identical number)
            - start_score_objective: The objective start_score is measured in,
              as the optimizer itself declared it
            - start_target_mean / start_background_mean: T and B of the
              starting sequence, in raw prediction units. Published either way,
              so the starting point stays visible even when the subtraction
              below is not readable.
            - improvement: best_score - start_score. Read it only when
              improvement_comparable is True.
            - improvement_comparable: False when the objective changed during
              the run (two_phase crossing phase_switch_round), or when the
              optimizer reported no seed score and this layer had to fall back
              to a linear gap, so improvement mixes two formulas
            - objective_mode: the objective the optimizer actually scored
            - objective_mode_requested: what the caller asked for; differs from
              objective_mode when the requested string is not the branch the
              cascade takes (e.g. 'hybrid_ratio' is scored, and reported back,
              as 'hybrid_weighted_ratio')
            - background_timepoints / background_celltypes /
              background_n_tasks: the off-target panel actually scored against
            - n_targets_requested / n_targets_optimized / targets_dropped /
              targets_substituted: multi-target coverage, present on every run
              so a summariser cannot claim K targets were optimized
            - num_iterations: Number of iterations run
            - max_iterations: Ceiling actually applied, after the
              AGENTICCRE_MAX_OPT_ITERS clamp
            - max_iterations_requested: Ceiling the caller asked for
            - stop_reason: 'early_stopping' or 'iteration_cap'
            - target_mean: Mean activity in target cell types
            - background_mean: Mean activity in background
            - converged: Whether optimization converged early
            - timepoint_validated: False when the task table exposes no stage
              column at all, so the stage could not be checked
            - temporal_diagnostics: (if temporal_pattern set) Detailed temporal breakdown
            - temporal_pattern: (if set) The pattern used
            - timepoints: (if set) The timepoints optimized over

    Example:
        >>> # Standard single-timepoint optimization (default)
        >>> result = decima_optimize(
        ...     target_celltype="myotome",
        ...     timepoint="16hpf",
        ...     max_iterations=30
        ... )
        >>> print(f"Specificity: {result['best_score']:.4f}")
        >>>
        >>> # With temporal pattern: increasing expression over development
        >>> result = decima_optimize(
        ...     target_celltype="myotome",
        ...     temporal_pattern="increasing",
        ...     timepoints=["16hpf", "19hpf", "24hpf", "5dpf", "10dpf"],
        ...     max_iterations=30
        ... )
        >>> print(f"Score: {result['best_score']:.4f}")
        >>> print(f"Trajectory: {result['temporal_diagnostics']['trajectory']}")
        >>>
        >>> # Pulse pattern peaking at 19hpf
        >>> result = decima_optimize(
        ...     target_celltype="heart",
        ...     temporal_pattern="pulse",
        ...     timepoints=["16hpf", "19hpf", "24hpf"],
        ...     peak_timepoint="19hpf",
        ...     max_iterations=30
        ... )
    """
    max_iterations_requested = max_iterations
    max_iterations = clamp_opt_iterations(max_iterations)
    # Resolve cargo from construct registry if fp_name provided
    if fp_name is not None and cargo_seq:
        raise ValueError("Cannot specify both fp_name and cargo_seq. Use one or the other.")
    if fp_name is not None:
        from agenticcre.construct import build_construct
        construct = build_construct(fp_name=fp_name, include_utr=include_utr)
        cargo_seq = construct.cargo_sequence
        if verbose:
            print(f"Using {fp_name} cargo from construct registry ({len(cargo_seq)} bp)")

    tools = get_tools_instance(insertion_site=insertion_site)
    timepoint, timepoint_validated = resolve_timepoint(tools, timepoint)

    # Realistic reporter scaffold (default): model the enhancer UPSTREAM of a
    # minimal promoter driving FP+polyA, matching the wet-lab reporter. An explicit
    # fp_name/cargo_seq, or legacy_scaffold=True, reproduces the pre-2026-07
    # element-at-TSS EBFP model (no minimal promoter). Set on the tools instance; the
    # ISM optimize_sequence inherits it (the gradient/FastSeqProp path uses legacy
    # placement and is scaffold-unaware). ISM still mutates only the enhancer.
    # get_tools_instance() resets this to '' on entry, so it never leaks across tools.
    from agenticcre.construct import build_scaffold
    explicit_cargo = fp_name is not None or cargo_seq != EBFP_CARGO_SEQ
    if legacy_scaffold or explicit_cargo:
        tools.minimal_promoter_seq = ''
    else:
        scaffold = build_scaffold()
        cargo_seq = scaffold.transcript_body
        tools.minimal_promoter_seq = scaffold.minimal_promoter_seq
        if verbose:
            print(
                f"Using realistic scaffold: {scaffold.minimal_promoter.full_name} "
                f"+ {scaffold.fp.name} + SV40 polyA "
                f"(minP {len(scaffold.minimal_promoter_seq)}bp, cargo {len(cargo_seq)}bp)"
            )

    # Generate random sequence if not provided
    if start_sequence is None:
        start_sequence = generate_random_sequence(element_length)
        if verbose:
            print(f"Generated random starting sequence: {len(start_sequence)} bp")

    # Get initial score for comparison
    initial_pred = tools.predict_activity(start_sequence, cargo_seq)
    # The off-target panel the optimizer will score against, or the means
    # below would describe a narrower background than the run actually used.
    # Passed only when the caller asked for a panel, so the default call stays
    # exactly the call every pre-D12 run made.
    _panel_kwargs = {}
    if background_timepoints is not None:
        _panel_kwargs["background_timepoints"] = background_timepoints
    if background_celltypes is not None:
        _panel_kwargs["background_celltypes"] = background_celltypes

    # Resolve targets up front. Reports which requested cell types have no head
    # instead of failing with a bare "not found", so the caller can correct the
    # name without a second tool call. This replaces the single-target
    # filter_celltypes call: resolve_targets subsumes it (K=1 is one group) and
    # is the only path that reports per-target coverage, so the earlier call is
    # genuinely superseded. The stage it matches on has already been validated
    # by resolve_timepoint above, which is what keeps its own bare-string
    # equality (zebrafish_decima_tools.py:630) from selecting zero heads.
    resolution = tools.resolve_targets(target_celltype, timepoint)

    if resolution["n_resolved"] == 0:
        available = resolution.get("available_celltypes", []) or []
        # Which names to describe: the ones that survived resolution's own
        # near-miss and substitution passes, else everything requested.
        unmatched = resolution.get("unresolved") or resolution["requested"]
        return {
            "error": (
                f"No tasks found for {resolution['requested']} at {timepoint}. "
                + _zero_target_warning(target_celltype, timepoint, len(available))
            ),
            # Says only what is checkable, and points at the two fields below.
            "warning": _zero_target_warning(unmatched, timepoint, len(available)),
            "targets_requested": resolution["requested"],
            "targets_dropped": resolution["unresolved"],
            "near_misses": resolution.get("near_misses"),
            "needs_biological_judgement": resolution.get(
                "needs_biological_judgement"
            ),
            "available_celltypes": available,
            # The stages where each unmatched label DOES exist, or [] when it
            # exists nowhere in this checkpoint. A zero count alone cannot tell
            # those two apart, and that is what blocked three Run3 runs: L2
            # never queried 12hpf or 14hpf, where 'primordial germ cell'
            # exists, and N1/N2 never queried 5dpf, where 'dermal bone' and
            # 'cartilage element' exist.
            "label_timepoints": {
                str(name): _label_timepoints(tools, name) for name in unmatched
            },
            # A spelling hint only, never a recommendation. Distinct from
            # near_misses above, which scores string similarity: each hint
            # carries the stages where that label exists, so a hint the caller
            # follows is checkable before it costs a tool call.
            "spelling_hints": {
                str(name): _spelling_hints(tools, name, available)
                for name in unmatched
            },
            "timepoint_validated": timepoint_validated,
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

    # resolve_targets scopes the background to the TARGET timepoint only. When
    # the caller asked for a panel, re-derive it the same way optimize_sequence
    # will, or the seed means reported here would describe a narrower
    # background than the run actually scored against.
    if _panel_kwargs:
        _, _panel_tasks = tools.filter_celltypes(
            target_celltype, timepoint, **_panel_kwargs
        )
        background_indices = np.array([int(i) for i in _panel_tasks.index])

    start_target_mean = float(initial_pred[target_indices].mean())
    start_background_mean = float(initial_pred[background_indices].mean())

    # NOTE ON A DROPPED BLOCK: main computed start_score here by calling
    # tools._compute_objective / _compute_multitarget_objective. D12 makes
    # optimize_sequence score round 0 with the SAME local scorer it uses for
    # every in-loop round and RETURN that value, so re-deriving it here would
    # reinstate a second formula for one name -- and _compute_objective is not
    # the formula the ISM loop runs (it disagrees with the cascade on
    # hybrid_ratio, min_gap, two_phase, similarity_weighted and the bent_*
    # family). Main's intent is kept, not dropped: the multi-target soft-min it
    # wanted the seed scored with now runs inside that same scorer, so the
    # republished value below already carries it for K>1. See the start_score
    # block after the optimize_sequence call.

    # Auto-generate output_csv path if not provided. Prefix with the
    # coordinator's scratch dir (AGENTICCRE_SLURM_OUTPUT_DIR) when set so
    # the trajectory CSV lands next to the rest of the run's artifacts —
    # not wherever the MCP server happened to be cwd'd into (which has
    # historically been the repo root, polluting the worktree).
    if output_csv is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = (
            f"optimization_history_decima_{target_celltype}_"
            f"{timepoint}_{timestamp}.csv"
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
        softmin_beta=softmin_beta,
        # Off-target panel scope (absent = the target timepoint only)
        **_panel_kwargs,
    )

    # start_score must be in the SAME units as best_score, and the authority is
    # the objective cascade INSIDE zebrafish_decima_tools.optimize_sequence.
    # Since D12 that cascade scores round 0 with the SAME local scorer it uses
    # for every in-loop round, so this layer republishes the optimizer's own
    # seed score instead of re-deriving one. Re-deriving is what made
    # `improvement` subtract a linear gap from a log ratio: six of sixteen
    # armA_P4 seeds reported a negative improvement on a monotone single-round
    # trajectory. It also left one response carrying two disagreeing seed
    # scores, because the value published here shadowed the inner one.
    #
    # _START_SCORE_ALLOWLIST is now the FALLBACK ONLY, for a producer that
    # reports no seed score at all. No producer in this repo is one; it is kept
    # so a stubbed or older optimizer degrades to the D06 behaviour -- a linear
    # start_score that declares itself unreadable -- rather than a KeyError.
    _lib_start = result.get("start_score")
    if _lib_start is not None and np.isfinite(float(_lib_start)):
        start_score = float(_lib_start)
        start_score_objective = str(
            result.get("start_score_objective")
            or result.get("objective_mode")
            or objective_mode
        )
        # Comparability is the LIBRARY's declaration, not a table here: only it
        # knows whether the objective changed during the run (two_phase does,
        # at phase_switch_round).
        improvement_comparable = bool(result.get("start_score_comparable", True))
        start_target_mean = float(result.get("start_target_mean", start_target_mean))
        start_background_mean = float(
            result.get("start_background_mean", start_background_mean)
        )
    # _multitarget belongs in this guard. The allowlist entries are SCALAR (t, b)
    # functions, but for K>1 start_target_mean is a mean ACROSS targets, so the
    # scalar formula is not the soft-min the optimizer actually scores with. Without
    # this term a multi-target run whose objective_mode is in the allowlist takes the
    # else-branch, computes a scalar start_score, and declares
    # improvement_comparable=True for a number derived by the wrong formula -- the
    # success-shaped wrong answer D06 exists to remove. Lost when the stacked decima
    # PRs merged; present on integration/run4, which is the composition that was
    # verified at 2212 passed.
    elif (
        temporal_pattern is not None
        or _multitarget
        or objective_mode not in _START_SCORE_ALLOWLIST
    ):
        start_score = start_target_mean - start_background_mean
        start_score_objective = "simple"
        improvement_comparable = False
    else:
        start_score = float(
            _START_SCORE_ALLOWLIST[objective_mode](
                start_target_mean, start_background_mean
            )
        )
        start_score_objective = objective_mode
        improvement_comparable = True

    # Check if converged early. max_iterations here is the POST-clamp ceiling,
    # and Run3 shows that ceiling is invisible from the return: 68 paired
    # (num_iterations, converged) occurrences, not one of them true. It reaches
    # that state two ways, and both need the ceiling reported. 65 of the 68 ran
    # at the CALLER'S own max_iterations=1, a deliberate round-0 forward-
    # inference harvest (C3, P4, S5, T1, T4, Z2); only L4 and T2 requested 100
    # and were capped to 20 by AGENTICCRE_MAX_OPT_ITERS. Just one of those is a
    # clamp story, so report both numbers rather than naming a cause.
    converged = result["num_iterations"] < max_iterations
    stop_reason = "early_stopping" if converged else "iteration_cap"

    # Extract history as list of dicts for JSON serialization
    history = result.get("history")
    history_records = None
    if history is not None and hasattr(history, 'to_dict'):
        history_records = history.to_dict('records')

    output = {
        "best_sequence": result["best_sequence"],
        "best_score": float(result["best_score"]),
        "best_round": result.get("best_round"),
        "start_score": start_score,
        # The objective start_score is expressed in, and whether the
        # subtraction below is therefore readable as a gain.
        "start_score_objective": start_score_objective,
        "improvement_comparable": improvement_comparable,
        "start_target_mean": start_target_mean,
        "start_background_mean": start_background_mean,
        "improvement": float(result["best_score"]) - start_score,
        # What the cascade actually ran, which is not always what was asked:
        # 'hybrid_ratio' is reported back as 'hybrid_weighted_ratio'. The
        # requested string is the one start_score_objective was decided from.
        "objective_mode": result.get("objective_mode", objective_mode),
        "objective_mode_requested": objective_mode,
        # The off-target panel that produced background_mean. Reporting a
        # same-timepoint panel with no scope is how armA_L6 came to describe 31
        # heads as "aggregate over all non-target tasks" (303).
        "background_timepoints": result.get("background_timepoints"),
        "background_celltypes": result.get("background_celltypes"),
        "background_n_tasks": result.get("background_n_tasks"),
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
        "per_target_T": result.get("per_target_T"),
        "per_target": result.get("per_target"),
        "min_target_mean": result.get("min_target_mean"),
        "max_target_mean": result.get("max_target_mean"),
        "dark_targets": result.get("dark_targets"),
        "num_iterations": result["num_iterations"],
        "max_iterations": max_iterations,
        "max_iterations_requested": max_iterations_requested,
        "stop_reason": stop_reason,
        "target_mean": float(result["target_mean"]),
        "background_mean": float(result["background_mean"]),
        "final_round_score": result.get("final_round_score"),
        "final_round_sequence": result.get("final_round_sequence"),
        "converged": converged,
        "target_celltype": target_celltype,
        "timepoint": timepoint,
        "timepoint_validated": timepoint_validated,
        "history": history_records,  # Per-round optimization history
        "output_csv": output_csv,  # Path where history was saved
    }

    if "objective_mode_note" in result:
        output["objective_mode_note"] = result["objective_mode_note"]

    # Add temporal fields if using temporal objective
    if temporal_pattern is not None:
        output["temporal_pattern"] = temporal_pattern
        output["timepoints"] = result.get("timepoints", timepoints)
        if "temporal_diagnostics" in result:
            output["temporal_diagnostics"] = result["temporal_diagnostics"]

    return output


def decima_list_celltypes(timepoint: str = "16hpf") -> Dict[str, Any]:
    """
    List all available cell types at a given timepoint.

    Args:
        timepoint: Developmental timepoint (e.g., '16hpf'). Validated against
                  the loaded checkpoint's stage vocabulary; a stage outside it
                  raises ValueError naming the legal values.

    Returns:
        Dict with:
            - celltypes: List of unique cell type names
            - count: Number of unique cell types
            - timepoint: The timepoint queried
            - timepoint_validated: False when the task table exposes no stage
              column at all, so the stage could not be checked
            - available_timepoints: The checkpoint's stage vocabulary, in
              developmental order. ABSENT when timepoint_validated is False --
              never published as [], because an empty vocabulary reads as "this
              checkpoint has no stages", which is the class of wrong answer
              this guard exists to remove. Unknown and empty stay
              distinguishable.

    Raises:
        ValueError: when timepoint is outside a KNOWN stage vocabulary.
    """
    tools = get_tools_instance()
    tools._load_model()  # Ensure model is loaded
    timepoint, timepoint_validated = resolve_timepoint(tools, timepoint)

    # Filter tasks by stage. Supports 'timepoint' (Zebrahub) and 'stage.group'
    # (DanioCell); an unrecognised schema exposes neither, and resolve_timepoint
    # has already declared that fallthrough, so return the whole label set
    # rather than raising KeyError on a column that is not there.
    task_df = tools.task_df
    timepoint_col = _stage_column(task_df)
    timepoint_tasks = task_df if timepoint_col is None else (
        task_df[task_df[timepoint_col] == timepoint]
    )

    # Supports V1 (cell_type), V2 (zebrafish_anatomy_ontology_class_fine) and
    # V3 (identity.super) column names.
    celltype_col = _celltype_column(task_df)
    celltypes = sorted(str(v) for v in timepoint_tasks[celltype_col].dropna().unique())

    result = {
        "celltypes": celltypes,
        "count": len(celltypes),
        "timepoint": timepoint,
        "timepoint_validated": timepoint_validated,
    }
    if timepoint_validated:
        result["available_timepoints"] = available_timepoints(tools)
    return result


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

DECIMA_TOOL_SCHEMAS = [
    {
        "name": "decima_predict",
        "description": (
            "Predict regulatory activity of a DNA sequence across 304 zebrafish "
            "cell types at various developmental timepoints. Returns summary statistics "
            "(mean, max, min, std) of the predicted activity."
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
                }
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
                    "type": "string",
                    "description": "Target cell type name (e.g., 'myotome', 'neural_crest', 'notochord')"
                },
                "timepoint": {
                    "type": "string",
                    "description": "Developmental timepoint (e.g., '16hpf', '24hpf')",
                    "default": "16hpf"
                }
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
                    "type": "string",
                    "description": "Target cell type to optimize for (e.g., 'myotome')"
                },
                "start_sequence": {
                    "type": "string",
                    "description": "Starting DNA sequence to optimize. If not provided, generates random sequence of element_length bp."
                },
                "timepoint": {
                    "type": "string",
                    "description": "Developmental timepoint (used when temporal_pattern is not set)",
                    "default": "16hpf"
                },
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
                    "description": "List of timepoints to optimize over (required if temporal_pattern is set). E.g., ['16hpf', '19hpf', '24hpf', '5dpf', '10dpf']"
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
                "timepoint": {
                    "type": "string",
                    "description": "Developmental timepoint (e.g., '16hpf')",
                    "default": "16hpf"
                }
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
