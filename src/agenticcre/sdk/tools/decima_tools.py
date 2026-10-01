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
import os

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np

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
        timepoint: Developmental timepoint used for celltype filtering when
                  target_celltype is provided (default: '16hpf').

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
    provenance = _scaffold_provenance(
        mp_seq, cargo_seq, insertion_site, explicit_cargo, legacy_scaffold)
    predictions = tools.predict_activity(
        element_sequence=sequence,
        cargo_seq=cargo_seq,
        minimal_promoter_seq=mp_seq,
    )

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
    target_celltype: str,
    timepoint: str = "16hpf"
) -> Dict[str, Any]:
    """
    Filter Decima prediction tasks by cell type and timepoint.

    This identifies which task indices correspond to the target cell type
    and which are background (all other cell types at same timepoint).

    Args:
        target_celltype: Target cell type name (e.g., 'myotome', 'neural_crest')
        timepoint: Developmental timepoint (e.g., '16hpf', '24hpf')

    Returns:
        Dict with:
            - target_count: Number of target tasks
            - background_count: Number of background tasks
            - target_indices: List of target task indices
            - background_indices: List of background task indices
            - target_celltypes: Unique cell types in target
            - timepoint: The timepoint used

    Example:
        >>> result = decima_filter_tasks("myotome", "16hpf")
        >>> print(f"Found {result['target_count']} target tasks")
    """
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
    }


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
    # Multi-target soft-min sharpness (ignored for a single target)
    softmin_beta: float = 4.0,
    # Reporter scaffold: default = realistic (beta-globin minP + mNeonGreen + polyA).
    # legacy_scaffold=True (or an explicit fp_name/cargo_seq) => pre-2026-07 EBFP-at-TSS.
    legacy_scaffold: bool = False,
) -> Dict[str, Any]:
    """
    Optimize DNA sequence for target cell type specificity.

    Uses directed evolution (greedy ISM) to iteratively improve the sequence
    for specificity to the target cell type while minimizing background activity.

    Args:
        target_celltype: Target cell type (e.g., 'myotome')
        start_sequence: Starting DNA sequence. If not provided, generates
                       random sequence of element_length bp.
        timepoint: Developmental timepoint (e.g., '16hpf') - used when temporal_pattern is None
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
        timepoints: List of timepoints to optimize over (required if temporal_pattern is set)
                   e.g., ["16hpf", "19hpf", "24hpf", "5dpf", "10dpf"]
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

    provenance = _scaffold_provenance(
        tools.minimal_promoter_seq, cargo_seq, insertion_site, explicit_cargo, legacy_scaffold)

    # Generate random sequence if not provided
    if start_sequence is None:
        start_sequence = generate_random_sequence(element_length)
        if verbose:
            print(f"Generated random starting sequence: {len(start_sequence)} bp")

    temporal_objective = None
    if temporal_pattern is not None:
        from agenticcre.design.temporal_objective import build_temporal_objective

        # Validate the requested stages before prediction; the single-stage
        # timepoint argument does not participate in a temporal experiment.
        temporal_objective = build_temporal_objective(
            target_celltype=target_celltype,
            timepoints=timepoints,
            temporal_pattern=temporal_pattern,
            peak_timepoint=peak_timepoint,
            lambda_offtarget=lambda_offtarget,
            lambda_pattern=lambda_pattern,
            lambda_smooth=lambda_smooth,
            lambda_magnitude=lambda_magnitude,
        )

    initial_pred = tools.predict_activity(start_sequence, cargo_seq)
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
        try:
            if _multitarget:
                start_score = float(
                    tools._compute_multitarget_objective(
                        initial_pred,
                        resolution["target_groups"],
                        background_indices,
                        objective_mode=objective_mode,
                        softmin_beta=softmin_beta,
                    )[0]
                )
            else:
                start_score = float(
                    tools._compute_objective(
                        initial_pred,
                        target_indices,
                        background_indices,
                        objective_mode=objective_mode,
                    )[0]
                )
        except (ValueError, AttributeError):
            start_score = None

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


def decima_list_celltypes(timepoint: str = "16hpf") -> Dict[str, Any]:
    """
    List all available cell types at a given timepoint.

    Args:
        timepoint: Developmental timepoint (e.g., '16hpf')

    Returns:
        Dict with:
            - celltypes: List of unique cell type names
            - count: Number of unique cell types
            - timepoint: The timepoint queried
    """
    tools = get_tools_instance()
    tools._load_model()  # Ensure model is loaded

    # Filter tasks by timepoint (support both 'timepoint' and 'stage.group' column names)
    task_df = tools.task_df
    timepoint_col = 'timepoint' if 'timepoint' in task_df.columns else 'stage.group'
    timepoint_tasks = task_df[task_df[timepoint_col] == timepoint]

    # Support V1 (cell_type), V2 (zebrafish_anatomy_ontology_class_fine), V3 (identity.super) column names
    if 'zebrafish_anatomy_ontology_class_fine' in task_df.columns:
        celltype_col = 'zebrafish_anatomy_ontology_class_fine'
    elif 'identity.super' in task_df.columns:
        celltype_col = 'identity.super'
    else:
        celltype_col = 'cell_type'
    celltypes = sorted(timepoint_tasks[celltype_col].unique().tolist())

    return {
        "celltypes": celltypes,
        "count": len(celltypes),
        "timepoint": timepoint,
    }


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

DECIMA_TOOL_SCHEMAS = [
    {
        "name": "decima_predict",
        "description": (
            "Predict regulatory activity of a DNA sequence across 304 zebrafish "
            "cell types at various developmental timepoints. Returns summary statistics "
            "(mean, max, min, std) of the predicted activity. With a target_celltype "
            "the result also carries log_gap and a log_gap_definition_id / "
            "log_gap_formula / log_gap_epsilon block naming the formula behind the "
            "value. Read that block before comparing a log_gap against any other "
            "number: the name alone has meant four different formulas here."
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
