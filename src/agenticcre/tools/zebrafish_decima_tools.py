"""
Zebrafish-specific Decima tool wrappers for agent use.

This module provides an alternative approach to sequence design using:
1. Full genomic context (524kb windows)
2. Zebrafish-specific Decima checkpoints
3. Custom ISM implementation with early stopping
4. Cell type name + timepoint-based task filtering

Key differences from GReLUTools:
- Uses genomic background sequence (more biologically realistic)
- Supports cargo sequences (EBFP, GFP, etc.) for experimental validation
- Custom ISM that processes one sequence at a time
- Filters tasks by cell type name instead of task indices

Based on the Decima applications sequence-design notebooks.
"""

from typing import Any, Callable, Dict, List, Optional, Tuple, Union
import warnings
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
import sys
import os
import csv
from pathlib import Path
from tqdm import tqdm
import time
from collections import deque

from agenticcre.construct.reporter_import import ReporterCassette
from agenticcre.data import paths


# --- Reference genome resolution (issue #617) --------------------------------
#
# gReLU 1.1.0 `get_genome` (grelu/io/genome.py:86) reads a FILE when
# `os.path.isfile(genome)` holds. For anything else it asks genomepy for an
# assembly by NAME, and downloads it when genomepy holds no copy. Handing it
# the name 'GRCz11' therefore started a multi-gigabyte download inside a
# running design job, and the FASTA `agenticcre fetch-data` stages at
# `genomes/GRCz11/genome.fa` was never read. The two layouts cannot meet by
# accident: genomepy looks under `<genomes_dir>/GRCz11/GRCz11.fa`, so the root
# and the file name both differ.
#
# Resolving to a path here makes the download branch unreachable.
_ZEBRAFISH_ASSEMBLY_NAMES = frozenset({"GRCz11", "danRer11"})

_GENOME_HINT = (
    "Set $AGENTICCRE_GRCZ11_FASTA to an existing GRCz11 genome.fa, or stage "
    "one with `agenticcre fetch-data`. The zebrafish design path reads that "
    "FASTA directly and never downloads a genome."
)


def _manifest_zebrafish_fasta() -> Optional[str]:
    """The manifest's GRCz11 FASTA, or ``None``.

    Second leg of the two-resolver idiom ``extract_promoters`` already uses
    (``sdk/tools/promoter_tools.py``). ``agenticcre.paths`` adds the manifest's
    own environment names and the lab legacy default, and returns only paths
    that exist, so a checkout with lab mounts and no ``configs/paths.yaml``
    keeps resolving with no setup.
    """
    try:
        from agenticcre import paths as manifest_paths

        resolved = manifest_paths.resolve("zebrafish_grcz11_fasta")
    except Exception:  # noqa: BLE001 - a manifest miss must never break a design
        return None
    return str(resolved) if resolved else None


def resolve_zebrafish_genome_fasta(genome: Optional[str] = None) -> str:
    """Resolve the reference FASTA that gReLU reads for the zebrafish path.

    Precedence:

    1. ``genome`` when it names an existing file. An explicit caller path wins
       over everything else.
    2. ``agenticcre.data.paths`` key ``zebrafish_fasta``:
       ``$AGENTICCRE_ZEBRAFISH_FASTA``, this worktree's ``configs/paths.yaml``,
       the user-level shared config, the ``agenticcre fetch-data`` cache, then
       ``$AGENTICCRE_GRCZ11_FASTA``.
    3. The data manifest artifact ``zebrafish_grcz11_fasta``.

    Raises ``FileNotFoundError`` when a value is configured and does not exist,
    and ``RuntimeError`` naming ``agenticcre fetch-data`` and
    ``AGENTICCRE_GRCZ11_FASTA`` when nothing resolves at all.
    """
    if genome:
        if os.path.isfile(genome):
            return genome
        if genome not in _ZEBRAFISH_ASSEMBLY_NAMES:
            raise FileNotFoundError(
                f"genome={genome!r} is neither an existing file nor one of the "
                f"zebrafish assembly names {sorted(_ZEBRAFISH_ASSEMBLY_NAMES)}. "
                f"Pass the path of the GRCz11 FASTA. {_GENOME_HINT}"
            )

    configured = paths.resolve("zebrafish_fasta")
    if configured:
        if not os.path.isfile(configured):
            raise FileNotFoundError(
                f"The configured zebrafish genome FASTA does not exist: "
                f"{configured}. {_GENOME_HINT}"
            )
        return str(configured)

    staged = _manifest_zebrafish_fasta()
    if staged:
        return staged

    # resolve() returned nothing above, so require() raises here. It carries the
    # same actionable shape the checkpoint uses in sdk/tools/decima_tools.py.
    return paths.require("zebrafish_fasta", hint=_GENOME_HINT)


# Objective modes the ISM cascade in optimize_sequence() actually implements.
# Derived from the `use_*` assignments in optimize_sequence(); "simple" has no
# `use_*` flag because it is the cascade's final else-branch. Validated once
# before the loop so an unrecognised name raises instead of silently scoring
# as `simple` (which mislabels the run in every downstream report).
ISM_OBJECTIVE_MODES = frozenset({
    "simple",
    "log_gap",
    "target_only",
    "similarity_weighted",
    "min_gap",
    "hybrid_ratio",
    "hybrid_weighted_ratio",
    "two_phase",
    "bent_min_gap",
    "bent_mean_gap",
    "bent_offtarget_gap",
    "temporal_log_gap",
    "baseline_temporal_log_gap",
})


def _start_score_is_comparable(
    objective_mode: str,
    use_temporal: bool,
    num_rounds: int,
    phase_switch_round: int,
) -> bool:
    """Did the seed and the last round go through the SAME formula?

    `optimize_sequence` scores round 0 and every in-loop round with one local
    scorer, so `best_score - start_score` is a readable gain for every mode,
    with one exception. `two_phase` changes objective at `phase_switch_round`:
    the seed is scored as a simple gap and, once the run crosses the switch,
    the last round is scored as a weighted ratio. Subtracting those mixes two
    formulas, so say so instead.
    """
    if objective_mode == "two_phase" and not use_temporal:
        # The in-loop phase is 'simple' while round_num < phase_switch_round,
        # and the last executed round has round_num == num_rounds - 1.
        return num_rounds <= phase_switch_round
    return True

# ---------------------------------------------------------------------------
# Stage / timepoint argument normalisation
# ---------------------------------------------------------------------------
# DanioCell (V3) `stage.group` values are RIGHT-ALIGNED hpf ranges and the
# padding is part of the stored string: "  3-4", " 24-34", "108-118", "120".
# `sdk/tools/atlas_tools.DANIOCELL_STAGE_GROUPS` hands the agent those verbatim
# padded strings, but `_load_model` strips whitespace from every object column
# of `task_df` (see the strip loop in `_load_model`, the only strip() in this
# module). So a padded argument compared raw matched ZERO heads and the call
# raised "No tasks found" — measured on the real rep0 checkpoint head table:
# " 24-34" -> 0 rows, "24-34" -> 91 rows.
#
# Stripping the incoming argument is strictly more permissive. A padded stage
# now resolves, an unpadded stage keeps working, and a Zebrahub (V2) string
# such as "16hpf" has no padding to lose. The table side is stripped again at
# comparison time as well, so the match holds whether or not the load-time
# strip ran (probes and tests inject `task_df` directly).

def _normalize_stage(
    timepoint: Optional[Union[str, List[str]]],
) -> Optional[Union[str, List[str]]]:
    """Strip padding off a stage/timepoint argument, preserving its shape.

    Accepts None (no stage filter), one stage string, or a list of stage
    strings (this batch targets four DanioCell bins at once). Returns the same
    shape with every string stripped and duplicates removed in caller order.

    De-duplication is right for MATCHING and wrong for a temporal trajectory,
    where a revisited stage is part of the pattern. Use
    `_strip_stage_sequence` for a trajectory.
    """
    if timepoint is None:
        return None
    if isinstance(timepoint, str):
        return timepoint.strip()
    stages: List[str] = []
    for stage in timepoint:
        if stage is None:
            continue
        clean = str(stage).strip()
        if clean and clean not in stages:
            stages.append(clean)
    if not stages:
        raise ValueError(
            "timepoint list is empty after normalisation; pass at least one "
            "stage string or None"
        )
    return stages


# Separator between a cell type name and a stage in a per-stage target group
# key ("notochord @ 24-34"). Written once: `resolve_targets` builds the keys
# with it and `_compute_multitarget_objective` recognises a per-stage key by
# it, so the producer and the consumer of the key cannot drift apart.
STAGE_KEY_SEP = " @ "


def _strip_stage_sequence(timepoints: List[str]) -> List[str]:
    """Strip padding off a stage TRAJECTORY, keeping its order and its repeats.

    `_normalize_stage` de-duplicates because stage MATCHING asks a set
    question: which heads sit at any of these stages. A temporal trajectory
    asks an ordered question instead, and a repeated stage is a real part of a
    pattern such as a plateau, so de-duplicating one silently shortens the
    pattern the caller asked for. Use this for `timepoints` and
    `_normalize_stage` for `timepoint`.
    """
    out = [str(s).strip() for s in timepoints if s is not None]
    out = [s for s in out if s]
    if not out:
        raise ValueError(
            "timepoints is empty after normalisation; a temporal trajectory "
            "needs at least two stage strings"
        )
    return out


def _stage_mask(
    stage_series: pd.Series,
    timepoint: Optional[Union[str, List[str]]],
) -> pd.Series:
    """Boolean mask selecting the rows of `stage_series` at `timepoint`.

    `timepoint` may be None (every row), one stage, or a list of stages. Both
    sides are stripped, so padded and unpadded spellings of the same stage
    select the same heads.
    """
    stripped = stage_series.astype(str).str.strip()
    stage = _normalize_stage(timepoint)
    if stage is None:
        return pd.Series(True, index=stage_series.index)
    if isinstance(stage, str):
        return stripped == stage
    return stripped.isin(stage)


# ---------------------------------------------------------------------------
# Objective epsilon defaults
# ---------------------------------------------------------------------------
# The epsilon every ratio/log objective in this module adds before dividing or
# taking a log. It is named here, once, because the value is a batch decision
# and not a property of the code: the Vera batch is choosing between 0.1 and
# 0.01, and the measurement behind that choice (soft-min bin-ordering accuracy
# against brightness preference) is in docs/reference/objective-harness.md
# section 5 item 9. Applying the answer is an edit to this one line.
#
# NOT CHANGED HERE. 0.1 is what every optimizer except FastSeqProp already
# shipped, and the number is the PI's to set.
DEFAULT_RATIO_EPSILON = 0.1

# FastSeqProp (`optimize_sequence_gradient`) shipped 0.01 while every other
# optimizer shipped 0.1. That split is recorded rather than unified, because
# unifying it would silently move every FastSeqProp score. Two names, so a
# reader can see which number a given optimizer used.
DEFAULT_RATIO_EPSILON_GRADIENT = 0.01

# ---------------------------------------------------------------------------
# Guarded log / ratio arithmetic
# ---------------------------------------------------------------------------
# WHY THIS EXISTS. A log_gap term is log(mean + ratio_epsilon). np.log answers
# a non-positive argument with -inf or nan and a RuntimeWarning, which Python
# prints once per process and pytest swallows, so the objective goes on
# computing with a nan while the suite stays green. Measured on this tree
# before the guard landed:
#
#   * FastSeqProp hard eval, ratio_epsilon 0.01, a negative target or
#     background mean (Decima heads are unconstrained reals): np.log
#     manufactures nan at the hard-eval log_gap, the trajectory CSV stores NaN
#     in `loss` and `hard_score`, and because `nan > best` is False the run
#     returns best_score=-inf with the UNOPTIMIZED start sequence and
#     target_mean/background_mean 0.0 -- placeholder zeros reported as
#     measurements. 29 of 40 seeds of the mock in tests/unit/test_fastseqprop.py
#     reach it.
#   * Multi-target soft-min, ratio_epsilon 0, a background mean of exactly 0:
#     the group's gap is +inf, exp(-beta * inf) is exactly 0.0 in `soft_min`,
#     and the group leaves the score without a trace -- it stops being
#     penalisable at all.
#   * Same, with the target mean 0 as well: the gap is nan and the whole
#     soft-min is nan.
#   * torch.log on the differentiable path emits NO warning whatsoever; a
#     negative mean makes the loss nan, and with a real (grad-carrying) model
#     that nan reaches the logits through backward().
#
# WHAT THE GUARD DOES. It refuses to call a log on an argument that is not
# finite and strictly positive, substitutes a FINITE floor, and returns a
# reason string the caller must carry into its structured output. Finite is the
# point: a floored gap still participates in the soft-min arithmetic, where an
# infinity contributed an exact zero weight and disappeared.
#
# WHAT IT DOES NOT DO. It does not change a well-conditioned term. For a
# finite, strictly-positive argument the guard performs exactly
# np.log(argument) on the caller's own object, so the dtype, the operation and
# the bits are those of the unguarded expression it replaced.
LOG_ARGUMENT_FLOOR = 1e-12


def _log_guarded(argument: Any, role: str) -> Tuple[Any, Optional[str]]:
    """``np.log(argument)``, with the argument required finite and positive.

    Args:
        argument: The value the log is taken OF, epsilon already added. Passed
            pre-summed so the guard cannot change the dtype or the rounding of
            the caller's own `mean + epsilon`.
        role: "target" or "background" -- names which side of a gap this is, so
            the returned reason says which one was degenerate.

    Returns:
        (log value, reason). `reason` is None when the argument was usable, and
        the log value is then bit-for-bit `np.log(argument)`. Otherwise the log
        value is `np.log(LOG_ARGUMENT_FLOOR)` -- finite, never nan, never
        infinite -- and `reason` names the defect. A floored value is NOT a
        measurement and must not be compared against an unfloored one: for a
        floored background the gap is inflated, for a floored target it is
        crushed, and when both are floored the gap is 0.0. Callers therefore
        report the reason and exclude the term from any best/accept comparison.
    """
    if np.isfinite(argument) and float(argument) > 0.0:
        return np.log(argument), None
    if not np.isfinite(argument):
        reason = f"{role}_log_argument_not_finite"
    elif float(argument) == 0.0:
        reason = f"{role}_log_argument_zero"
    else:
        reason = f"{role}_log_argument_negative"
    return float(np.log(LOG_ARGUMENT_FLOOR)), reason


def _log_gap_guarded(
    target_argument: Any,
    background_argument: Any,
) -> Tuple[Any, Optional[str]]:
    """``log(target_argument) - log(background_argument)``, both sides guarded.

    Both arguments arrive with epsilon already added. Returns (gap, reason);
    `reason` is None when both sides were usable, in which case the arithmetic
    is exactly the two-np.log subtraction it replaced. When both sides are
    degenerate the reason names both, joined by "+", because "the background
    was zero" and "both means were zero" are different failures.
    """
    t_log, t_reason = _log_guarded(target_argument, "target")
    b_log, b_reason = _log_guarded(background_argument, "background")
    if t_reason and b_reason:
        reason: Optional[str] = f"{t_reason}+{b_reason}"
    else:
        reason = t_reason or b_reason
    return t_log - b_log, reason


def _ratio_guarded(
    numerator: Any,
    denominator: Any,
    role: str = "background",
) -> Tuple[Any, Optional[str]]:
    """``numerator / denominator``, with the denominator required non-zero.

    The denominator arrives with epsilon already added, which is exactly the
    term that stops protecting anything at ratio_epsilon 0. Returns
    (value, reason); `reason` is None when the division was well posed and the
    value is then bit-for-bit `numerator / denominator`. A degenerate
    denominator substitutes 0.0 -- the worst ratio, so a run cannot be
    flattered by a division it could not perform -- and names the defect.
    """
    if np.isfinite(denominator) and float(denominator) != 0.0:
        return numerator / denominator, None
    reason = (
        f"{role}_denominator_not_finite" if not np.isfinite(denominator)
        else f"{role}_denominator_zero"
    )
    return 0.0, reason


# Import temporal objective (lazy to avoid circular imports)
_TemporalSpecificityObjective = None

def _get_temporal_objective_class():
    """Lazy import of TemporalSpecificityObjective."""
    global _TemporalSpecificityObjective
    if _TemporalSpecificityObjective is None:
        from agenticcre.design.temporal_objective import TemporalSpecificityObjective
        _TemporalSpecificityObjective = TemporalSpecificityObjective
    return _TemporalSpecificityObjective

# Import similarity-weighted loss (lazy to avoid circular imports)
_SimilarityWeightedLoss = None
_load_similarity_data_fn = None

def _get_similarity_loss_class():
    """Lazy import of SimilarityWeightedLoss and load_similarity_data."""
    global _SimilarityWeightedLoss, _load_similarity_data_fn
    if _SimilarityWeightedLoss is None:
        from agenticcre.design.similarity_weighted_loss import (
            SimilarityWeightedLoss, load_similarity_data
        )
        _SimilarityWeightedLoss = SimilarityWeightedLoss
        _load_similarity_data_fn = load_similarity_data
    return _SimilarityWeightedLoss, _load_similarity_data_fn


def assemble_scaffolded_window(full_seq, element, minimal_promoter_seq, cargo_seq,
                               tss_offset, window_size):
    """Place a (scaffolded) construct into the genomic window; return (inserted, mask).

    Promoter-anchored (``minimal_promoter_seq`` non-empty): ``element + minimal_promoter_seq``
    ends AT ``tss_offset`` (an unvalidated anchor, not a measured +1), and ``cargo_seq`` (the transcript
    body: leader + FP + polyA) starts AT ``tss_offset``. Legacy (empty): ``element + cargo_seq``
    starts AT ``tss_offset`` -- the pre-2026-07 element-at-TSS behavior. Substitution
    semantics + total length match ``ZebrafishDecimaTools._place_sequence``.
    """
    mask = np.zeros(window_size)
    if minimal_promoter_seq:
        upstream = element + minimal_promoter_seq
        combined = upstream + cargo_seq
        loc = tss_offset - len(upstream)
        if loc < 0:
            raise ValueError(
                f"scaffold upstream ({len(upstream)} bp) exceeds tss_offset ({tss_offset})"
            )
    else:
        combined = element + cargo_seq
        loc = tss_offset
    if loc + len(combined) > window_size:
        raise ValueError(
            f"scaffolded insert (loc={loc} + {len(combined)}bp) exceeds "
            f"window_size ({window_size})"
        )
    inserted = full_seq[:loc] + combined + full_seq[loc + len(combined):]
    mask[loc:loc + len(combined)] = 1
    return inserted, mask


def scaffold_layout(element_length, minimal_promoter_seq, cargo_seq,
                    tss_offset, window_size):
    """Where the mutable element sits in the window, plus the frozen tail and mask.

    READ BACK OUT of ``assemble_scaffolded_window`` rather than recomputed. The
    gradient optimizers need the same layout as tensors instead of strings, and a
    second copy of the placement arithmetic is exactly how the gradient path came
    to optimize an element-at-TSS construct while the scorer scored a
    promoter-anchored one.

    Args:
        element_length: Length of the mutable element, in bp.
        minimal_promoter_seq: Minimal promoter. '' selects legacy placement.
        cargo_seq: Transcript body placed downstream of the +1.
        tss_offset: Offset of the +1 from the window start.
        window_size: Total model input length.

    Returns:
        ``(element_start, frozen_tail, mask)``. ``element_start`` is the window
        offset where the element begins. ``frozen_tail`` is the fixed string that
        follows it (``minimal_promoter_seq + cargo_seq``). ``mask`` is the insert
        mask, identical to the one ``assemble_scaffolded_window`` returns.

    Raises:
        AssertionError: If the placement no longer matches what this function
            promises, so a change to ``assemble_scaffolded_window`` fails loudly
            here instead of silently desynchronising the gradient path.
    """
    if element_length < 1:
        raise ValueError(f"element_length must be >= 1, got {element_length}")

    mp_seq = minimal_promoter_seq or ''
    cargo = cargo_seq or ''
    probe = 'A' * element_length
    inserted, mask = assemble_scaffolded_window(
        'N' * window_size, probe, mp_seq, cargo, tss_offset, window_size)

    marked = np.flatnonzero(mask)
    element_start = int(marked[0])
    frozen_tail = mp_seq + cargo
    tail_start = element_start + element_length

    if inserted[element_start:tail_start] != probe:
        raise AssertionError(
            "assemble_scaffolded_window no longer starts the insert with the "
            "element; scaffold_layout is out of date"
        )
    if inserted[tail_start:tail_start + len(frozen_tail)] != frozen_tail:
        raise AssertionError(
            "assemble_scaffolded_window no longer places minimal promoter + cargo "
            "immediately after the element; scaffold_layout is out of date"
        )
    if int(marked[-1]) != tail_start + len(frozen_tail) - 1:
        raise AssertionError(
            "the insert mask does not end at the end of the frozen tail; "
            "scaffold_layout is out of date"
        )
    return element_start, frozen_tail, mask


class ZebrafishDecimaTools:
    """
    Wrapper around zebrafish-specific Decima for genomic context design.

    This approach uses full genomic sequences as biological context for
    more realistic regulatory element design.

    Usage:
        tools = ZebrafishDecimaTools(
            checkpoint_dir='/path/to/experiment',
            genome='GRCz11',
            tss_location=('4', 29480218)
        )
        predictions = tools.predict_activity(
            element_sequence='ATCG...',
            cargo_seq='ATGGC...'
        )
    """

    # Class-level defaults so these also work on instances built with __new__
    # (several tests and probes bypass __init__). __init__ shadows them with
    # per-instance values.
    _oracle_calls: int = 0
    _genome_fasta: Optional[str] = None

    def __init__(
        self,
        checkpoint_dir: str,
        genome: str = 'GRCz11',
        tss_location: Tuple[str, int] = ('4', 29480218),
        window_size: int = 524288,
        tss_offset: int = 163840,
        device: str = 'cuda',
        genome_fasta: Optional[str] = None,
    ):
        """
        Initialize zebrafish Decima tools.

        Args:
            checkpoint_dir: Path to Decima experiment directory
            genome: Genome assembly NAME (default: GRCz11 for zebrafish), or the
                path of a FASTA to read. The name labels the assembly the TSS
                coordinates belong to; the FASTA that gReLU reads is resolved
                separately, by ``genome_fasta``.
            tss_location: Tuple of (chromosome, TSS position)
            window_size: Genomic window size in bp (default: 524288)
            tss_offset: Offset from window start to TSS (default: 163840)
            device: Device to use ('cuda' or 'cpu')
            genome_fasta: Path of the reference FASTA. Default ``None`` resolves
                it on first use through ``resolve_zebrafish_genome_fasta``.
        """
        self.checkpoint_dir = checkpoint_dir
        self.genome = genome
        self._genome_fasta = genome_fasta
        self.chrom, self.tss_start = tss_location
        self.window_size = window_size
        self.tss_offset = tss_offset
        self.device = torch.device(device if torch.cuda.is_available() else 'cpu')

        # Lazy loading
        self.model = None
        self.data_params = None
        self.task_df = None
        self.full_sequence = None

        # Scaffold: minimal promoter placed between the (mutable) enhancer and the
        # TSS. '' => legacy element-at-TSS behavior. predict_activity /
        # predict_activity_batch read it as the per-instance default, so the ISM
        # optimize_sequence inherits it. The gradient/FastSeqProp optimizer
        # (_build_gradient_input) reads it too, through scaffold_layout.
        self.minimal_promoter_seq: str = ''

        # Oracle-call counter. Counts SEQUENCES pushed through the model by
        # predict_activity / predict_activity_batch, so an iso-compute budget can
        # be MEASURED instead of derived from a formula. Read-only accounting:
        # nothing in this class branches on it. Gradient-path forward passes
        # (_build_gradient_input -> model.forward) are deliberately NOT counted;
        # a gradient step is not a forward-pass equivalent.
        self._oracle_calls: int = 0

    @property
    def oracle_calls(self) -> int:
        """Sequences scored through predict_activity / predict_activity_batch."""
        return self._oracle_calls

    @property
    def genome_fasta(self) -> str:
        """The reference FASTA path handed to gReLU, resolved on first use.

        ``self.genome`` stays the assembly NAME, because the reporter-cassette
        guard in ``sdk/tools/decima_tools.py`` compares it against
        ``cassette.assembly``. gReLU needs a FILE, so the two are separate
        values.

        Resolution is lazy on purpose. ``decima_filter_tasks`` and
        ``decima_list_celltypes`` read ``task_df`` only, so they must not be
        made to require a genome.
        """
        resolved = getattr(self, "_genome_fasta", None)
        if resolved is None:
            resolved = resolve_zebrafish_genome_fasta(self.genome)
            self._genome_fasta = resolved
        return resolved

    @property
    def checkpoint_provenance(self) -> Dict[str, str]:
        """Identify the weight file actually loaded by this worker."""
        checkpoint_path = getattr(self, "_loaded_checkpoint_path", None)
        if checkpoint_path is None:
            return {"source": "unavailable"}
        return {"source": "loaded_file", "path": checkpoint_path}

    def reset_oracle_calls(self) -> None:
        """Zero the oracle-call counter."""
        self._oracle_calls = 0

    @classmethod
    def from_construct(cls, construct, checkpoint_dir: str, **kwargs):
        """
        Create a ZebrafishDecimaTools instance from a Construct object.

        Args:
            construct: A Construct object from agenticcre.construct
            checkpoint_dir: Path to Decima checkpoint directory
            **kwargs: Additional keyword arguments passed to __init__

        Returns:
            ZebrafishDecimaTools instance configured for the construct's insertion site
        """
        return cls(
            checkpoint_dir=checkpoint_dir,
            tss_location=construct.tss_location,
            **kwargs,
        )

    def _load_model(self):
        """Lazy load the zebrafish Decima model from checkpoint."""
        if self.model is None:
            print("Loading zebrafish-specific Decima model...")

            from agenticcre.model_runtime import require_daniodecima_class
            LightningModel = require_daniodecima_class(paths.resolve("decima_src"))

            # Find checkpoint file only after confirming the model implementation.
            checkpoint_path = str(Path(self._find_checkpoint_file()).resolve())

            # Load checkpoint
            ckpt = torch.load(checkpoint_path, map_location='cpu', weights_only=False)
            state_dict = ckpt['state_dict']
            model_params = ckpt['hyper_parameters']['model_params']
            train_params = ckpt['hyper_parameters']['train_params']
            self.data_params = ckpt['hyper_parameters'].get('data_params', {})

            # Override init_mode to skip WandB loading - we'll load state_dict directly
            # This fixes the "Invalid pretrained source" error for V1 tissue-level checkpoints
            model_params = model_params.copy()  # Don't modify original
            model_params['init_mode'] = 'random'

            # Initialize and load model (init_mode=random skips pretrained weight download)
            self.model = LightningModel(model_params, train_params, self.data_params)

            # Move model to device FIRST, then load state_dict
            # This ensures proper device placement for all parameters
            self.model = self.model.to(self.device)

            # Move state_dict tensors to target device before loading
            state_dict = {k: v.to(self.device) if isinstance(v, torch.Tensor) else v
                         for k, v in state_dict.items()}
            self.model.load_state_dict(state_dict)
            self.model.eval()

            # Freeze parameters
            for param in self.model.parameters():
                param.requires_grad = False

            # Create task dataframe
            self.task_df = pd.DataFrame(self.data_params['tasks'])
            # Strip whitespace from string columns (DanioCell stage.group has leading spaces)
            for col in self.task_df.select_dtypes(include='object').columns:
                self.task_df[col] = self.task_df[col].str.strip()

            self._loaded_checkpoint_path = checkpoint_path
            print(f"✓ Loaded zebrafish Decima model")
            print(f"  Checkpoint: {checkpoint_path}")
            print(f"  Device: {self.device}")
            print(f"  Tasks: {len(self.task_df)}")

    def _find_checkpoint_file(self) -> str:
        """Find the epoch checkpoint file in the experiment directory.

        The ``*epoch*`` glob is the only thing that separates the two zebrafish
        Decima checkpoints. ``epoch=5-step=5514.ckpt`` is the best-validation
        checkpoint this project uses. ``last.ckpt`` is where training stopped,
        and the externally published copy ships that one under a name carrying
        no "epoch". The two are the same size and differ in what they predict:
        on the same rep0, ``last.ckpt`` gives about 22% lower notochord
        activity (``docs/reference/daniodecima-zenodo-checkpoint-mismatch.md``).

        So refuse, and say which checkpoint is present. A fallback to the only
        available file would load the wrong model and return a plausible number
        that matches no published figure.
        """
        import glob

        checkpoint_files = glob.glob(
            os.path.join(self.checkpoint_dir, "**", "*epoch*.ckpt"),
            recursive=True
        )

        if not checkpoint_files:
            raise FileNotFoundError(
                f"No epoch checkpoint files found in {self.checkpoint_dir}"
                + self._wrong_checkpoint_hint()
            )

        # Return first checkpoint (sorted)
        return sorted(checkpoint_files)[0]

    def _wrong_checkpoint_hint(self) -> str:
        """Explain a checkpoint directory that holds .ckpt files but no epoch one.

        Returns the empty string when the directory holds no checkpoint at all,
        because then the plain "not found" message is already the right answer.
        """
        import glob

        present = sorted(
            os.path.basename(p)
            for p in glob.glob(
                os.path.join(self.checkpoint_dir, "**", "*.ckpt"), recursive=True
            )
        )
        if not present:
            return ""

        hint = (
            f". The directory holds {len(present)} checkpoint file(s) and none "
            f"of them matches *epoch*: {', '.join(present)}."
        )
        if "last.ckpt" in present:
            hint += (
                " last.ckpt is the final-epoch checkpoint. This project uses the"
                " best-validation checkpoint, which the *epoch* glob selects."
                " The two zebrafish Decima checkpoints are the same size and"
                " predict different activity, so loading last.ckpt here would"
                " report a number that matches no published figure. Fetch the"
                " best-validation checkpoint with `agenticcre fetch-data"
                " --artifact daniodecima_checkpoint`. Do not rename last.ckpt."
            )
        return hint

    def _get_full_sequence(self) -> str:
        """Get the full genomic sequence for the TSS region."""
        if self.full_sequence is None:
            from grelu.sequence.format import intervals_to_strings

            sequence_start = self.tss_start - self.tss_offset
            sequence_end = sequence_start + self.window_size

            seq_df = pd.DataFrame(
                [[self.chrom, sequence_start, sequence_end]],
                columns=['chrom', 'start', 'end']
            )

            # A PATH, never the assembly name: a name sends gReLU into
            # genomepy.install_genome and downloads a genome mid-run (#617).
            self.full_sequence = intervals_to_strings(
                seq_df, genome=self.genome_fasta
            )[0]

            print(f"✓ Loaded genomic sequence")
            print(f"  Region: chr{self.chrom}:{sequence_start}-{sequence_end}")
            print(f"  Length: {len(self.full_sequence)} bp")

        return self.full_sequence

    def _place_sequence(self, placed_seq: str, loc: int) -> str:
        """Place a sequence at a specific location in the genomic background."""
        full_seq = self._get_full_sequence()
        return full_seq[:loc] + placed_seq + full_seq[loc + len(placed_seq):]

    def predict_activity(
        self,
        element_sequence: str,
        cargo_seq: str = '',
        return_numpy: bool = True,
        minimal_promoter_seq: Optional[str] = None,
    ) -> np.ndarray:
        """
        Predict regulatory activity with genomic context.

        Args:
            element_sequence: Regulatory element sequence (e.g., 200 bp)
            cargo_seq: Cargo sequence to add after element (e.g., EBFP)
            return_numpy: If True, return numpy array

        Returns:
            Activity predictions, shape: (n_tasks,)
        """
        self._load_model()
        self._oracle_calls += 1

        from grelu.sequence.format import strings_to_one_hot

        # Assemble the (scaffolded) construct into genomic context. minimal_promoter_seq
        # defaults to the instance scaffold; '' => legacy element-at-TSS behavior.
        mp_seq = self.minimal_promoter_seq if minimal_promoter_seq is None else minimal_promoter_seq
        full_inserted, mask = assemble_scaffolded_window(
            self._get_full_sequence(), element_sequence, mp_seq, cargo_seq,
            self.tss_offset, self.window_size)

        # One-hot encode sequence
        seq_one_hot = strings_to_one_hot(full_inserted, add_batch_axis=False)

        # Create mask tensor
        mask_tensor = torch.tensor(mask.reshape(1, -1))

        # Concatenate sequence + mask
        input_tensor = torch.cat((seq_one_hot, mask_tensor), dim=0).float()
        input_tensor = input_tensor.to(self.device)

        # Predict
        with torch.no_grad():
            predictions = self.model.forward(input_tensor).detach()

        if return_numpy:
            predictions = predictions.cpu().numpy()

        return predictions.squeeze()

    def predict_activity_batch(
        self,
        element_sequences: list,
        cargo_seq: str = '',
        batch_size: int = 32,
        minimal_promoter_seq: Optional[str] = None,
    ) -> np.ndarray:
        """Predict activity for multiple element sequences in batched GPU forward passes.

        This is ~50-100× faster than calling predict_activity() in a loop because:
        - One-hot encoding is vectorized
        - GPU forward pass processes batch_size sequences simultaneously
        - Model/device transfer happens once, not per-sequence

        Args:
            element_sequences: List of element sequences (all same length).
            cargo_seq: Cargo sequence appended to each element.
            batch_size: GPU batch size (default: 32, tune for GPU memory).

        Returns:
            np.ndarray of shape (n_sequences, n_tasks).
        """
        self._load_model()
        import torch
        from grelu.sequence.format import strings_to_one_hot

        n_seqs = len(element_sequences)
        if n_seqs == 0:
            return np.empty((0, 0))
        self._oracle_calls += n_seqs

        # Build full genomic context strings + a shared mask (element length is fixed
        # across the batch, so the scaffolded insert occupies the same span).
        mp_seq = self.minimal_promoter_seq if minimal_promoter_seq is None else minimal_promoter_seq
        full_strings = []
        mask = None
        for elem_seq in element_sequences:
            full_inserted, m = assemble_scaffolded_window(
                self._get_full_sequence(), elem_seq, mp_seq, cargo_seq,
                self.tss_offset, self.window_size)
            full_strings.append(full_inserted)
            if mask is None:
                mask = m
        mask_tensor = torch.tensor(mask.reshape(1, -1)).float()

        # Process in batches
        all_predictions = []
        for start in range(0, n_seqs, batch_size):
            batch_strings = full_strings[start:start + batch_size]
            bs = len(batch_strings)

            # One-hot encode batch: each string → (5, L), stack → (bs, 5, L)
            batch_onehot = []
            for s in batch_strings:
                oh = strings_to_one_hot(s, add_batch_axis=False).float()  # (4, L)
                # Append mask as 5th channel
                input_t = torch.cat((oh, mask_tensor), dim=0)  # (5, L)
                batch_onehot.append(input_t)
            batch_tensor = torch.stack(batch_onehot, dim=0).to(self.device)  # (bs, 5, L)

            with torch.no_grad():
                preds = self.model.forward(batch_tensor).detach().cpu().numpy()
            all_predictions.append(preds)

        return np.concatenate(all_predictions, axis=0).squeeze()

    def _task_columns(self) -> Tuple[str, str]:
        """Resolve the (celltype, timepoint) column names for this checkpoint.

        Supports V1 (cell_type), V2/Zebrahub
        (zebrafish_anatomy_ontology_class_fine + timepoint) and V3/DanioCell
        (identity.super + stage.group) schemas.
        """
        if 'zebrafish_anatomy_ontology_class_fine' in self.task_df.columns:
            celltype_col = 'zebrafish_anatomy_ontology_class_fine'
        elif 'identity.super' in self.task_df.columns:
            celltype_col = 'identity.super'
        elif 'cell_type' in self.task_df.columns:
            celltype_col = 'cell_type'
        else:
            raise ValueError(f"No cell type column found. Available: {list(self.task_df.columns)}")

        timepoint_col = 'timepoint' if 'timepoint' in self.task_df.columns else 'stage.group'
        return celltype_col, timepoint_col

    # Near-miss thresholds. Measured against the real 16hpf vocabulary on
    # 2026-08-27: string similarity resolves TYPOS reliably (notocord ->
    # notochord 0.941, somites -> somite 0.923, neural tubes -> neural tube
    # 0.957) and SYNONYMS catastrophically (cardiomyocyte -> myotome 0.500,
    # i.e. heart -> skeletal muscle; pancreas -> neural crest 0.500; kidney ->
    # periderm 0.429 while the correct pronephros does not even rank).
    #
    # So auto-substitution is restricted to orthographic matches, and anything
    # below that is surfaced as a suggestion for a caller with biological
    # knowledge to judge. Never raise AUTO_SUBSTITUTE_MIN_SCORE's job to
    # synonym resolution by lowering it.
    NEAR_MISS_SUGGEST_CUTOFF = 0.45
    AUTO_SUBSTITUTE_MIN_SCORE = 0.85
    AUTO_SUBSTITUTE_MIN_MARGIN = 0.10

    def near_misses(
        self,
        name: str,
        vocabulary: List[str],
        n: int = 3,
    ) -> List[Dict[str, Any]]:
        """Rank vocabulary entries by string similarity to `name`.

        Orthographic only. A high score means the strings look alike, NOT that
        the cell types are related — see the class-level note.
        """
        import difflib

        scored = [
            {
                "candidate": c,
                "score": round(
                    difflib.SequenceMatcher(None, name.lower(), c.lower()).ratio(), 3
                ),
            }
            for c in vocabulary
        ]
        scored.sort(key=lambda d: -d["score"])
        return [d for d in scored[:n] if d["score"] >= self.NEAR_MISS_SUGGEST_CUTOFF]

    def _auto_substitution(
        self, candidates: List[Dict[str, Any]]
    ) -> Optional[Dict[str, Any]]:
        """Decide whether a near-miss list justifies an automatic rename.

        Requires a high absolute score AND a clear margin over the runner-up,
        so an ambiguous pair is left for the caller instead of being guessed.
        """
        if not candidates:
            return None
        top = candidates[0]
        if top["score"] < self.AUTO_SUBSTITUTE_MIN_SCORE:
            return None
        runner_up = candidates[1]["score"] if len(candidates) > 1 else 0.0
        margin = round(top["score"] - runner_up, 3)
        if margin < self.AUTO_SUBSTITUTE_MIN_MARGIN:
            return None
        return {
            "substituted": top["candidate"],
            "score": top["score"],
            "runner_up_score": runner_up,
            "margin": margin,
            "match_type": "orthographic",
        }

    def resolve_targets(
        self,
        target_celltypes: Union[str, List[str]],
        timepoint: Optional[Union[str, List[str]]] = '16hpf',
        auto_substitute: bool = True,
    ) -> Dict[str, Any]:
        """Resolve K target cell types to head indices, reporting coverage.

        This is the multi-target entry point. It NEVER silently drops a
        requested cell type: every unresolved name is reported back so a caller
        (or a downstream summarising agent) cannot claim all K targets were
        optimized. Absent targets are dropped from the objective rather than
        substituted with a zero, because an absent head is missing data, not a
        measurement of zero expression.

        Background excludes EVERY target. With the single-target rule
        ("all cell types except the one target") the other K-1 targets would sit
        in the background set and the objective would push them up and down at
        once; with an off-target max-aggregation the background maximum would be
        one of the targets, pinning the score at or below zero regardless of
        sequence quality.

        Args:
            target_celltypes: One cell type name, or a list of them.
            timepoint: One developmental stage, a LIST of stages, or None for
                every stage. Both sides of the comparison are stripped, so the
                padded DanioCell spelling (" 24-34", as published in
                atlas_tools.DANIOCELL_STAGE_GROUPS) and the unpadded one
                ("24-34") select the same heads. See `_normalize_stage`.

                With a list of two or more stages, each (cell type, stage) pair
                becomes its OWN target group, keyed "<cell type> @ <stage>".
                That is what makes the soft-min push every requested stage up
                instead of letting one strong stage carry the score. With one
                stage the groups stay keyed by cell type alone, so single-stage
                runs are unchanged.

        Returns:
            Dict with:
                - target_groups: {name: [head indices]} for resolved targets,
                  in the caller's requested order.
                - target_indices: flat sorted list of all target head indices.
                - background_indices: heads at these stages that are in no
                  target group.
                - background_groups: {group key: background head indices}
                  keyed exactly like target_groups. For a per-stage group this
                  is the other cell types AT THAT SAME STAGE, which is the
                  background its gap must be measured against; pass it to
                  `_compute_multitarget_objective`.
                - background_sizes: {group key: number of background heads}.
                  Always present, so an uneven split across stages (measured
                  on the real rep0 DanioCell table for the four-bin request:
                  12 / 73 / 90 / 95) is visible without a second call.
                - background_thin / background_empty: groups whose own
                  background is below MIN_GROUP_BACKGROUND_HEADS, or zero.
                  Present only when non-empty.
                - requested / resolved / unresolved: name lists.
                - n_requested: requested CELL TYPES, after de-duplication.
                - n_resolved: resolved target GROUPS. With a multi-stage
                  request one cell type owns one group per stage, so this can
                  EXCEED n_requested (1 cell type over 4 bins gives 4). The
                  comparable denominator is n_groups_requested; the cell-type
                  axis is n_celltypes_resolved.
                - n_target_groups: same number as n_resolved, under a name
                  that cannot be misread as a cell-type count.
                - n_groups_requested: cell types x requested stages, the
                  denominator n_resolved belongs over.
                - n_celltypes_resolved: distinct cell types that resolved,
                  which is never more than n_requested.
                - timepoint: the NORMALISED stage or stage list that was
                  matched, not the raw argument.
                - stages_missing: present with a multi-stage request when a
                  resolved cell type has no head at some requested stage, so a
                  partial panel cannot be reported as a full one.
                - available_celltypes: the vocabulary across the requested
                  stages, present only when something failed to resolve (so the
                  error is actionable without a second tool call).
        """
        self._load_model()
        celltype_col, timepoint_col = self._task_columns()

        if isinstance(target_celltypes, str):
            requested = [target_celltypes]
        else:
            requested = list(target_celltypes)

        if not requested:
            raise ValueError("target_celltypes must name at least one cell type")

        # Preserve caller order but drop duplicates. Cell type names are
        # stripped for the same reason stages are: the DanioCell label axis
        # carries a whitespace duplicate ('retinal progenitors ' with a
        # trailing space, which is why the raw label count is 153 against 152
        # distinct labels), and `_load_model` strips the table side.
        seen = set()
        ordered: List[str] = []
        for raw_name in requested:
            name = str(raw_name).strip()
            if name not in seen:
                seen.add(name)
                ordered.append(name)

        stage = _normalize_stage(timepoint)
        stage_col = self.task_df[timepoint_col].astype(str).str.strip()
        at_tp = self.task_df[_stage_mask(self.task_df[timepoint_col], stage)]
        vocabulary = sorted(str(c) for c in at_tp[celltype_col].unique())
        celltype_at_tp = at_tp[celltype_col].astype(str).str.strip()

        # One group per (cell type, stage) once more than one stage is asked
        # for; one group per cell type otherwise.
        per_stage = isinstance(stage, list) and len(stage) > 1
        group_stages: List[Optional[str]] = list(stage) if per_stage else [None]

        def _heads(name: str, at_stage: Optional[str]) -> List[int]:
            mask = celltype_at_tp == name
            if at_stage is not None:
                mask = mask & (stage_col.loc[at_tp.index] == at_stage)
            return [int(i) for i in at_tp.index[mask].tolist()]

        def _add_groups(
            name: str,
        ) -> Tuple[Dict[str, List[int]], List[str], Dict[str, Optional[str]]]:
            """Groups for one cell type, the stages it has no head at, and the
            stage behind each group key.

            The stage is returned rather than parsed back out of the key later,
            so a cell type whose name contains the separator cannot corrupt the
            per-stage background lookup.
            """
            found: Dict[str, List[int]] = {}
            missing: List[str] = []
            stage_of_key: Dict[str, Optional[str]] = {}
            for at_stage in group_stages:
                idx = _heads(name, at_stage)
                key = (
                    name if at_stage is None
                    else f"{name}{STAGE_KEY_SEP}{at_stage}"
                )
                if idx:
                    found[key] = idx
                    stage_of_key[key] = at_stage
                elif at_stage is not None:
                    missing.append(at_stage)
            return found, missing, stage_of_key

        target_groups: Dict[str, List[int]] = {}
        group_stage: Dict[str, Optional[str]] = {}
        stages_missing: List[Dict[str, Any]] = []
        unresolved: List[str] = []
        for name in ordered:
            found, missing, stage_of_key = _add_groups(name)
            if found:
                target_groups.update(found)
                group_stage.update(stage_of_key)
                if missing:
                    stages_missing.append({"celltype": name, "stages": missing})
            else:
                unresolved.append(name)

        # Near-miss suggestions for every unresolved name, and an orthographic
        # auto-substitution where one is unambiguous. A substitution is a
        # DIFFERENT experiment from the one requested, so it is recorded
        # separately and never folded silently into the resolved list.
        near: Dict[str, List[Dict[str, Any]]] = {}
        substituted: List[Dict[str, Any]] = []
        needs_judgement: List[Dict[str, Any]] = []
        still_unresolved: List[str] = []

        duplicates: List[Dict[str, Any]] = []
        # Cell types already in the target set, by name rather than by group
        # key: with per-stage keys one cell type owns several keys, so a
        # duplicate spelling has to be looked up on the name.
        resolved_names = {name for name in ordered if name not in unresolved}

        for name in unresolved:
            candidates = self.near_misses(name, vocabulary)
            if candidates:
                near[name] = candidates
            sub = self._auto_substitution(candidates) if auto_substitute else None

            if sub and sub["substituted"] in resolved_names:
                # A second spelling of a label already in the target set. This
                # needs no biological judgement — it is a duplicate.
                duplicates.append({"requested": name, "duplicate_of": sub["substituted"]})
                continue

            if sub:
                found, missing, stage_of_key = _add_groups(sub["substituted"])
                target_groups.update(found)
                group_stage.update(stage_of_key)
                resolved_names.add(sub["substituted"])
                if missing:
                    stages_missing.append(
                        {"celltype": sub["substituted"], "stages": missing}
                    )
                substituted.append({"requested": name, **sub})
                continue

            # EVERY remaining unresolved name needs biological judgement,
            # whether or not it has a similar-LOOKING candidate. Gating this on
            # the similarity cutoff would use string distance to decide which
            # names deserve biological attention, which is exactly what string
            # distance cannot do: measured on the 16hpf vocabulary, kidney
            # (-> pronephros), eye (-> optic vesicle) and blood
            # (-> hematopoietic system) all score below the suggestion cutoff,
            # while cardiomyocyte scores above it and points at the wrong
            # tissue. `candidates` may therefore be empty.
            needs_judgement.append({"requested": name, "candidates": candidates})
            still_unresolved.append(name)

        target_indices = sorted({i for g in target_groups.values() for i in g})
        background_indices = sorted(
            int(i) for i in at_tp.index if int(i) not in set(target_indices)
        )

        # The background EACH per-target gap is measured against. A group keyed
        # (cell type, stage) asks a specificity question about that stage, so
        # its background is the other cell types AT THAT SAME STAGE. One pooled
        # background across stages does not make the per-stage gaps comparable,
        # it makes them differ by the global stage trend in expression level: a
        # sequence sitting at exactly 5x its same-stage background in all four
        # 10-48 hpf bins scores -0.7551 / +0.7113 / +1.3850 / +2.0683 (log_gap,
        # eps 0.1) against the pooled mean, and the soft-min calls the earliest
        # bin the worst target while specificity is identical in all four.
        #
        # THOSE FOUR NUMBERS ARE NOT MEASURED PREDICTIONS. Real in them are the
        # head indices and the background head counts of the four bins
        # (12 / 73 / 90 / 95 against a pooled 270, read off the rep0 DanioCell
        # head table). The prediction VALUES are a synthetic 20x baseline ladder
        # (B = 0.1 / 0.5 / 1.0 / 2.0 with T = 5B), chosen to make the effect
        # legible; the real per-gene stage trend is smaller, a median 1.54x
        # between the largest and smallest of the four background means over
        # 28,201 gene columns. For the measurement made on real predictions, and
        # for the ratio_epsilon residual that survives this fix, see
        # docs/reference/objective-harness.md section 5 item 9.
        background_groups: Dict[str, List[int]] = {}
        bg_stage = stage_col.loc[background_indices]
        for key in target_groups:
            at_stage = group_stage.get(key)
            if at_stage is None:
                background_groups[key] = list(background_indices)
            else:
                background_groups[key] = [
                    int(i) for i in bg_stage.index[(bg_stage == at_stage).values]
                ]
        background_sizes = {k: len(v) for k, v in background_groups.items()}
        background_thin = [
            {"group": k, "stage": group_stage.get(k), "n_background": n}
            for k, n in background_sizes.items()
            if n < self.MIN_GROUP_BACKGROUND_HEADS
        ]
        background_empty = [d for d in background_thin if d["n_background"] == 0]

        resolved_celltypes = set()
        for key in target_groups:
            at_stage = group_stage.get(key)
            if at_stage is None:
                resolved_celltypes.add(key)
            else:
                resolved_celltypes.add(key[: -len(STAGE_KEY_SEP + at_stage)])
        n_celltypes_resolved = len(resolved_celltypes)
        n_groups_requested = (
            len(ordered) * len(group_stages) if per_stage else len(ordered)
        )

        out: Dict[str, Any] = {
            "target_groups": target_groups,
            "target_indices": target_indices,
            "background_indices": background_indices,
            "background_groups": background_groups,
            "background_sizes": background_sizes,
            "requested": ordered,
            "resolved": list(target_groups.keys()),
            "unresolved": still_unresolved,
            "n_requested": len(ordered),
            # Target GROUPS, which a multi-stage request multiplies past
            # n_requested. See the docstring: n_groups_requested is the
            # denominator, n_celltypes_resolved is the cell-type axis.
            "n_resolved": len(target_groups),
            "n_target_groups": len(target_groups),
            "n_groups_requested": n_groups_requested,
            "n_celltypes_resolved": n_celltypes_resolved,
            "timepoint": stage,
        }
        if background_thin:
            # A mean over this few heads is one head's noise. Reported rather
            # than left to surface as a quiet infinity or NaN in the gap.
            out["background_thin"] = background_thin
        if background_empty:
            out["background_empty"] = background_empty
        if per_stage:
            out["stages"] = list(stage)
        if stages_missing:
            # A cell type present at 3 of 4 requested stages resolved, but the
            # missing stage must not disappear: a partial panel reported as a
            # full one is the failure this field exists to prevent.
            out["stages_missing"] = stages_missing
        if substituted:
            out["targets_substituted"] = substituted
            out["n_targets_substituted"] = len(substituted)
        if duplicates:
            out["targets_duplicate"] = duplicates
        if needs_judgement:
            # The field name is the instruction: a caller must decide, using
            # biology rather than string distance.
            out["needs_biological_judgement"] = needs_judgement
        if near:
            out["near_misses"] = near
        if still_unresolved or needs_judgement:
            out["available_celltypes"] = vocabulary
        return out

    def filter_celltypes(
        self,
        target_celltype: Union[str, List[str]],
        timepoint: Optional[Union[str, List[str]]] = '16hpf'
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Filter tasks by cell type and timepoint.

        Args:
            target_celltype: Target cell type name (e.g., 'myotome'), or a list
                             of names for a multi-target design. With a list,
                             background excludes ALL of them.
            timepoint: One stage, a list of stages, or None for every stage.
                       Padded and unpadded spellings of a DanioCell
                       `stage.group` select the same heads; see
                       `_normalize_stage`.

        Returns:
            Tuple of (target_tasks, background_tasks) DataFrames
        """
        self._load_model()
        celltype_col, timepoint_col = self._task_columns()
        stage = _normalize_stage(timepoint)

        if not isinstance(target_celltype, str):
            res = self.resolve_targets(target_celltype, stage)
            target_tasks = self.task_df.loc[res["target_indices"]]
            background_tasks = self.task_df.loc[res["background_indices"]]
            # n_resolved counts target GROUPS, which a multi-stage request
            # multiplies past n_requested, so the cell-type fraction is printed
            # over the cell-type denominator and the groups are printed beside
            # it rather than over it.
            print(
                f"✓ Filtered tasks for "
                f"{res['n_celltypes_resolved']}/{res['n_requested']} cell types "
                f"({res['n_target_groups']} target groups) at {stage}"
            )
            if res["unresolved"]:
                print(f"  ⚠ unresolved: {res['unresolved']}")
            print(f"  Target tasks: {len(target_tasks)}")
            print(f"  Background tasks: {len(background_tasks)}")
            return target_tasks, background_tasks

        # Both sides stripped: a padded " 24-34" and an unpadded "24-34"
        # select the same heads.
        name = target_celltype.strip()
        at_stage = _stage_mask(self.task_df[timepoint_col], stage)
        is_target = self.task_df[celltype_col].astype(str).str.strip() == name

        # Filter for target
        target_mask = is_target & at_stage

        # Filter for background (all other celltypes at the same stage(s))
        background_mask = (~is_target) & at_stage

        target_tasks = self.task_df[target_mask]
        background_tasks = self.task_df[background_mask]

        print(f"✓ Filtered tasks for {name} at {stage}")
        print(f"  Target tasks: {len(target_tasks)}")
        print(f"  Background tasks: {len(background_tasks)}")

        return target_tasks, background_tasks

    def optimize_sequence(
        self,
        start_sequence: str,
        target_celltype: Union[str, List[str]],
        timepoint: Optional[Union[str, List[str]]] = '16hpf',
        cargo_seq: str = '',
        max_iterations: int = 100,
        early_stopping_patience: int = 50,
        min_improvement: float = 0.001,
        verbose: bool = True,
        output_csv: Optional[str] = None,
        # Temporal objective parameters (optional)
        temporal_pattern: Optional[str] = None,
        timepoints: Optional[List[str]] = None,
        lambda_offtarget: float = 1.0,
        lambda_pattern: float = 0.3,
        lambda_smooth: float = 0.1,
        lambda_magnitude: float = 0.1,
        peak_timepoint: Optional[str] = None,
        # Similarity-weighted objective parameters (optional)
        objective_mode: str = "log_gap",
        # Multi-target: soft-min sharpness over per-target gaps. Ignored for a
        # single target (soft_min of one value is that value).
        softmin_beta: float = 4.0,
        similarity_power: float = 2.0,
        # Min-gap objective parameters (Schema 3)
        min_gap_top_k: int = 1,
        # Hybrid weighted ratio parameters (Schema 5)
        similarity_floor: float = 0.15,
        ratio_epsilon: float = DEFAULT_RATIO_EPSILON,
        # Two-phase parameters
        phase_switch_round: int = 50,
        # Bent min-gap parameters (CODA-style, Gosai et al. Nature 2024)
        bending_factor: float = 1.0,
        target_alpha: float = 1.0,
        # Prediction clamping (general — defaults activate only for bent_min_gap)
        pred_clip_min: Optional[float] = None,
        pred_clip_max: Optional[float] = None,
        reporter_cassette: Optional[ReporterCassette] = None,
    ) -> Dict[str, Any]:
        """
        Optimize sequence using ISM with genomic context.

        Args:
            start_sequence: Starting element sequence
            target_celltype: Target cell type name (e.g., 'myotome')
            timepoint: Developmental timepoint (e.g., '16hpf') - used when temporal_pattern is None
            cargo_seq: Cargo sequence (e.g., EBFP)
            reporter_cassette: Validated reporter whose editable interval supplies the ISM seed.
            max_iterations: Maximum optimization rounds
            early_stopping_patience: Early stopping patience
            min_improvement: Minimum improvement threshold
            verbose: Print progress
            output_csv: Path to save CSV results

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

            # Similarity-weighted objective parameters
            objective_mode: Objective mode. Options:
                           - "log_gap" (default): Log-space gap objective
                                       score = log(target + ε) - log(background + ε)
                                       Best for specificity — only 4/24 off-targets >50% target in MHB benchmark
                           - "simple": Equal off-target penalties (target_mean - background_mean)
                           - "similarity_weighted": Weight off-target penalties by celltype dissimilarity
                           - "min_gap": Optimize against worst-case off-target (Schema 3)
                                       score = target_mean - λ * mean(top_K_background)
                           - "hybrid_weighted_ratio": Ratio-based with similarity floor (Schema 5)
                                       score = target_mean / (weighted_bg + ε)
                                       weights = max(dissimilarity^power, floor)
                           - "two_phase": Simple gap for first N rounds, then hybrid ratio
                                       Phase 1: target_mean - background_mean (build expression)
                                       Phase 2: target_mean / (weighted_bg + ε) (refine specificity)
                           - "bent_min_gap": CODA-style bent min-gap (Gosai et al. Nature 2024)
                                       score = α * g(target) - g(max_offtarget)
                                       g(x) = x - factor * (exp(-x) - 1)
                                       Asymmetrically rewards suppressing off-targets
                           - "bent_mean_gap": Bent mean-gap (bending on both sides)
                                       score = α * g(target_mean) - g(background_mean)
                                       Adapts CODA bending to mean background (many off-targets)
                           - "bent_offtarget_gap": One-sided bending (target linear, off-target bent)
                                       score = α * target_mean - g(worst_offtarget_top_k)
                                       Prevents target collapse by keeping target term linear
            similarity_power: Exponent for dissimilarity weighting (default: 2.0)
                            Higher values amplify differences between similar/dissimilar celltypes
                            Only used when objective_mode="similarity_weighted" or "hybrid_weighted_ratio"
            min_gap_top_k: Number of top off-targets for min-gap objective (default: 1 = pure max)
                          Use K=3 or K=5 to smooth out instability. Only used with objective_mode="min_gap"
            similarity_floor: Minimum weight for any off-target in hybrid_weighted_ratio mode (default: 0.15)
                            Prevents similar celltypes from being "free" of penalty
            ratio_epsilon: Epsilon for numerical stability in ratio scoring (default: 0.1)
            phase_switch_round: Round at which to switch from simple to hybrid ratio in "two_phase" mode
                              (default: 50). Only used when objective_mode="two_phase"
            bending_factor: Controls bending curvature in bent_min_gap: g(x) = x - factor*(exp(-x) - 1).
                          0.0 = linear (equivalent to min_gap). Default: 1.0 (CODA paper value).
            target_alpha: Scales the target term in bent_min_gap. >1.0 biases toward higher target
                        expression. Default: 1.0.
            pred_clip_min: Minimum prediction clamp. None = no lower clamp. bent_min_gap defaults to 0.0.
            pred_clip_max: Maximum prediction clamp. None = no upper clamp. bent_min_gap defaults to 10.0.

        Returns:
            Dict with:
                - best_sequence: Optimized sequence
                - best_score: Best specificity/objective score
                - history: DataFrame of the trajectory. Row 0 is the UNMUTATED
                  seed (round=0, position=-1, base=''); rounds 1..N are the
                  applied mutations. The objective value appears both in the
                  legacy 'specificity' column and in a column named after the
                  objective, and every row carries 'objective_mode'.
                - num_iterations: mutation rounds run, excluding row 0
                - objective_mode: name of the objective that was maximised
                - objective_mode_requested: the caller's own string, which
                  differs for the alias "hybrid_ratio"
                - start_score / start_target_mean / start_background_mean:
                  forward inference on the unmutated seed, scored by the same
                  local scorer that scores the in-loop rounds
                - start_score_objective: the objective start_score is in
                - start_score_comparable: False when the objective changed
                  during the run, so best_score - start_score mixes two
                  formulas
                - temporal_diagnostics: (if temporal_pattern set) Detailed temporal breakdown
        """
        # Determine if using temporal objective
        use_temporal = temporal_pattern is not None

        # Fail loud on an unrecognised objective_mode, BEFORE loading the model
        # or touching a GPU. The scoring cascade below ends in an else-branch
        # that computes T - B (the `simple` objective), so without this check a
        # typo'd or drifted mode name silently produces a `simple` run labelled
        # as the requested one.
        if not use_temporal and objective_mode not in ISM_OBJECTIVE_MODES:
            raise ValueError(
                f"unknown objective_mode {objective_mode!r}; supported: "
                f"{sorted(ISM_OBJECTIVE_MODES)}"
            )

        # Normalise the stage argument ONCE, before anything compares it, and
        # BEFORE the model loads: the temporal branch below validates the
        # request and must refuse an impossible one without paying for a load.
        # The padded DanioCell spelling (" 24-34") is what atlas_tools
        # publishes; the task table is stripped at load time. `_normalize_stage`
        # needs no model, so this costs nothing here.
        timepoint = _normalize_stage(timepoint)
        if timepoints is not None:
            # A TRAJECTORY, not a match set: `_strip_stage_sequence` keeps
            # order and repeats. `_normalize_stage` would de-duplicate, which
            # silently shortens a pattern that revisits a stage (a plateau) and
            # so changes the pattern the caller asked to optimize for.
            timepoints = _strip_stage_sequence(list(timepoints))

        if use_temporal:
            from agenticcre.design.temporal_objective import build_temporal_objective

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

        self._load_model()
        from grelu.sequence.mutate import mutate

        if use_temporal:
            if verbose:
                print(f"Using temporal objective: {temporal_pattern}")
                print(f"  Timepoints: {' → '.join(timepoints)}")
                temporal_objective.summary()

            # For temporal mode, we don't use single-timepoint filtering
            target_indices = None
            background_indices = None
            resolution = None
            target_groups = None
            background_groups = None
            use_multitarget = False
        else:
            # Standard single-timepoint mode
            temporal_objective = None

            # Resolve targets up front, before any scoring, so a dropped target
            # is reported rather than discovered mid-run.
            resolution = self.resolve_targets(target_celltype, timepoint)

            if resolution["n_resolved"] == 0:
                raise ValueError(
                    f"No tasks found for {resolution['requested']} at "
                    f"{timepoint}. Available cell types at {timepoint}: "
                    f"{resolution.get('available_celltypes', [])}"
                )

            target_groups = resolution["target_groups"]
            target_indices = np.array(resolution["target_indices"])
            background_indices = np.array(resolution["background_indices"])
            # The per-group backgrounds. For a multi-stage request each
            # (cell type, stage) group is scored against the other cell types
            # at ITS OWN stage; see `_compute_multitarget_objective`.
            background_groups = resolution["background_groups"]

            if len(background_indices) == 0:
                raise ValueError(
                    f"No background heads left at {timepoint} after excluding "
                    f"{resolution['n_resolved']} target(s). A specificity "
                    "objective needs at least one off-target head."
                )

            # K>1 routes through the soft-min path; K==1 keeps the existing
            # single-target cascade untouched (soft_min of one value is exact).
            use_multitarget = len(target_groups) > 1

            if use_multitarget and objective_mode not in self.MULTITARGET_OBJECTIVES:
                raise ValueError(
                    f"objective_mode {objective_mode!r} does not support "
                    f"{len(target_groups)} targets; supported: "
                    f"{sorted(self.MULTITARGET_OBJECTIVES)}."
                )

            # A stage with no off-target head cannot answer a specificity
            # question. Fail here, before any scoring, rather than in the
            # middle of the ISM loop.
            if resolution.get("background_empty"):
                raise ValueError(
                    "these target groups have ZERO background heads at their "
                    f"own stage: {resolution['background_empty']}. Drop those "
                    "stages from the request or widen the panel; a per-stage "
                    "gap against an empty background is an infinity, not a "
                    "measurement."
                )
            if verbose and resolution.get("background_thin"):
                print(
                    "⚠ thin per-stage background (fewer than "
                    f"{self.MIN_GROUP_BACKGROUND_HEADS} off-target heads): "
                    f"{resolution['background_thin']} — those gaps carry one "
                    "or two heads of noise"
                )

            if verbose and resolution["unresolved"]:
                print(
                    f"⚠ {len(resolution['unresolved'])} of "
                    f"{resolution['n_requested']} requested targets have no "
                    f"head at {timepoint} and were DROPPED (not scored as "
                    f"zero): {resolution['unresolved']}"
                )
            if verbose and use_multitarget:
                print(
                    f"Multi-target soft-min over {len(target_groups)} targets "
                    f"(beta={softmin_beta}): {list(target_groups)}"
                )
                # Print the background each gap is measured against, so an
                # uneven per-stage split is in the run log rather than only in
                # the returned dict.
                print(
                    f"  background heads per target group: "
                    f"{resolution['background_sizes']}"
                )

        # Determine if using similarity-weighted objective
        use_similarity_weighted = (objective_mode == "similarity_weighted") and not use_temporal
        similarity_loss = None

        if use_similarity_weighted:
            SWLoss, load_sim = _get_similarity_loss_class()
            # Resolve through agenticcre.data.paths, which handles a wheel,
            # an editable install and $AGENTICCRE_REPO_ROOT alike.
            sim_matrix, task_map = load_sim()
            similarity_loss = SWLoss(
                target_task_indices=target_indices.tolist(),
                offtarget_task_indices=background_indices.tolist(),
                similarity_matrix=sim_matrix,
                task_to_celltype=task_map,
                lambda_offtarget=lambda_offtarget,
                similarity_power=similarity_power,
            )
            if verbose:
                print(f"Using similarity-weighted objective:")
                print(f"  similarity_power={similarity_power}, lambda_offtarget={lambda_offtarget}")
                similarity_loss.summary(top_k=5)

        # Determine if using min-gap objective (Schema 3)
        use_min_gap = (objective_mode == "min_gap") and not use_temporal

        if use_min_gap:
            if verbose:
                print(f"Using min-gap objective (Schema 3):")
                print(f"  top_k={min_gap_top_k}, lambda_offtarget={lambda_offtarget}")
                print(f"  Optimizing against top-{min_gap_top_k} worst off-targets")

        # Determine if using hybrid weighted ratio (Schema 5) or two-phase
        # Accept both spellings: the canonical docs and _compute_objective use
        # "hybrid_ratio", the MCP enum used "hybrid_weighted_ratio". Matching
        # only the latter sent "hybrid_ratio" to the simple-objective else.
        use_hybrid_ratio = (
            objective_mode in ("hybrid_ratio", "hybrid_weighted_ratio")
        ) and not use_temporal
        use_two_phase = (objective_mode == "two_phase") and not use_temporal
        hybrid_weights = None

        if use_hybrid_ratio or use_two_phase:
            SWLoss, load_sim = _get_similarity_loss_class()
            # Resolve through agenticcre.data.paths, which handles a wheel,
            # an editable install and $AGENTICCRE_REPO_ROOT alike.
            sim_matrix, task_map = load_sim()
            # Create base SWLoss to compute dissimilarity weights
            base_loss = SWLoss(
                target_task_indices=target_indices.tolist(),
                offtarget_task_indices=background_indices.tolist(),
                similarity_matrix=sim_matrix,
                task_to_celltype=task_map,
                lambda_offtarget=lambda_offtarget,
                similarity_power=similarity_power,
            )
            # Apply floor to weights — prevents any off-target from being "free"
            raw_weights = base_loss.offtarget_weights
            hybrid_weights = np.maximum(raw_weights, similarity_floor)
            if verbose:
                n_clamped = np.sum(raw_weights < similarity_floor)
                if use_two_phase:
                    print(f"Using two-phase objective:")
                    print(f"  Phase 1 (rounds 1-{phase_switch_round}): simple (target - bg_mean)")
                    print(f"  Phase 2 (rounds {phase_switch_round+1}-{max_iterations}): hybrid ratio")
                else:
                    print(f"Using hybrid weighted ratio objective (Schema 5):")
                print(f"  similarity_power={similarity_power}, floor={similarity_floor}, epsilon={ratio_epsilon}")
                print(f"  Weights before floor: [{raw_weights.min():.4f}, {raw_weights.max():.4f}]")
                print(f"  Weights after floor:  [{hybrid_weights.min():.4f}, {hybrid_weights.max():.4f}]")
                print(f"  {n_clamped}/{len(raw_weights)} weights clamped to floor")

        # Bent min-gap (CODA-style, Gosai et al. Nature 2024)
        use_bent_min_gap = (objective_mode == "bent_min_gap") and not use_temporal

        if use_bent_min_gap:
            if pred_clip_min is None:
                pred_clip_min = 0.0
            if pred_clip_max is None:
                pred_clip_max = 10.0
            # Define bending function once (not inside inner loop)
            def _bend(x):
                return x - bending_factor * (np.exp(-x) - 1)
            if verbose:
                print(f"Using bent min-gap objective (CODA-style):")
                print(f"  bending_factor={bending_factor}, target_alpha={target_alpha}")
                print(f"  min_gap_top_k={min_gap_top_k}")
                print(f"  pred_clip=[{pred_clip_min}, {pred_clip_max}]")

        # Bent mean-gap: bending on both target and mean background (Option 1)
        use_bent_mean_gap = (objective_mode == "bent_mean_gap") and not use_temporal

        if use_bent_mean_gap:
            if pred_clip_min is None:
                pred_clip_min = 0.0
            if pred_clip_max is None:
                pred_clip_max = 10.0
            if not use_bent_min_gap:
                # Define bending function if not already defined by bent_min_gap
                def _bend(x):  # noqa: F811  (guarded; identical to the first def)
                    return x - bending_factor * (np.exp(-x) - 1)
            if verbose:
                print(f"Using bent mean-gap objective:")
                print(f"  score = α * g(target_mean) - g(background_mean)")
                print(f"  bending_factor={bending_factor}, target_alpha={target_alpha}")
                print(f"  pred_clip=[{pred_clip_min}, {pred_clip_max}]")

        # Bent offtarget-gap: bending only on off-target, target stays linear (Option 4)
        use_bent_offtarget_gap = (objective_mode == "bent_offtarget_gap") and not use_temporal

        if use_bent_offtarget_gap:
            if pred_clip_min is None:
                pred_clip_min = 0.0
            if pred_clip_max is None:
                pred_clip_max = 10.0
            if not use_bent_min_gap and not use_bent_mean_gap:
                def _bend(x):  # noqa: F811  (guarded; identical to the first def)
                    return x - bending_factor * (np.exp(-x) - 1)
            if verbose:
                print(f"Using bent offtarget-gap objective (one-sided bending):")
                print(f"  score = α * target_mean - g(worst_offtarget_top_k)")
                print(f"  bending_factor={bending_factor}, target_alpha={target_alpha}")
                print(f"  min_gap_top_k={min_gap_top_k}")
                print(f"  pred_clip=[{pred_clip_min}, {pred_clip_max}]")

        # Log-gap objective
        use_log_gap = (objective_mode == "log_gap") and not use_temporal

        if use_log_gap and verbose:
            print(f"Using log-gap objective:")
            print(f"  epsilon={ratio_epsilon}")

        # Target-only objective: maximize MHB activity, ignore background.
        use_target_only = (objective_mode == "target_only") and not use_temporal
        if use_target_only and verbose:
            print("Using target-only objective: score = target_mean")

        # Temporal log-gap objective: cell-type specificity + temporal penalty
        use_temporal_log_gap = (objective_mode == "temporal_log_gap") and not use_temporal
        temporal_offtarget_indices = None

        if use_temporal_log_gap:
            # Detect column names
            ct_col = next(c for c in ['zebrafish_anatomy_ontology_class_fine', 'identity.super', 'cell_type']
                          if c in self.task_df.columns)
            tp_col = 'timepoint' if 'timepoint' in self.task_df.columns else 'stage.group'

            # Find target cell type tracks at ALL OTHER timepoints. `timepoint`
            # may be a LIST of stages, so "other" is the complement of the
            # requested set rather than inequality against one string.
            temporal_offtarget_mask = (
                (self.task_df[ct_col].astype(str).str.strip() == str(target_celltype).strip()) &
                (~_stage_mask(self.task_df[tp_col], timepoint))
            )
            temporal_offtarget_indices = self.task_df[temporal_offtarget_mask].index.values

            if verbose:
                n_tp_off = len(temporal_offtarget_indices)
                other_tps = sorted(self.task_df.loc[temporal_offtarget_mask, tp_col].unique())
                print(f"Using temporal log-gap objective:")
                print(f"  Cell-type term: log(target + ε) - log(background + ε)")
                print(f"  Temporal penalty: -λ_temporal * log(max({target_celltype} @ other TPs) + ε)")
                print(f"  lambda_temporal={lambda_offtarget}, epsilon={ratio_epsilon}")
                print(f"  Temporal off-target tracks: {n_tp_off} ({', '.join(other_tps)})")

        # Baseline-normalized temporal log-gap objective
        use_baseline_temporal = (objective_mode == "baseline_temporal_log_gap") and not use_temporal
        baseline_mhb = None
        baseline_bg = None
        temporal_offtarget_tp_indices = None  # dict: tp -> index

        if use_baseline_temporal:
            import json as _json
            ct_col = next(c for c in ['zebrafish_anatomy_ontology_class_fine', 'identity.super', 'cell_type']
                          if c in self.task_df.columns)
            tp_col = 'timepoint' if 'timepoint' in self.task_df.columns else 'stage.group'

            # Load precomputed baseline (repo-relative default; BASELINE_MHB_PATH overrides)
            _baseline_default = str(
                paths.repo_root() / "results" / "ISM-design-daniocell" / "baseline_mhb_temporal.json"
            )
            baseline_path = os.environ.get("BASELINE_MHB_PATH", _baseline_default)
            with open(baseline_path) as _f:
                baseline_data = _json.load(_f)

            baseline_by_tp = baseline_data['baseline_by_timepoint']

            if not isinstance(timepoint, str):
                raise ValueError(
                    "objective_mode 'baseline_temporal_log_gap' reads a "
                    "per-stage baseline keyed by ONE stage; it cannot take a "
                    f"list of stages. Got: {timepoint!r}"
                )

            # The baseline JSON keys are raw file keys: match them stripped so a
            # padded request finds its key.
            baseline_by_tp = {str(k).strip(): v for k, v in baseline_by_tp.items()}

            # Build index mapping: for each timepoint, store MHB index and baseline value
            temporal_offtarget_tp_indices = {}
            if timepoint not in baseline_by_tp:
                raise ValueError(
                    f"no baseline entry for stage {timepoint!r} in "
                    f"{baseline_path}; available: {sorted(baseline_by_tp)}"
                )
            baseline_mhb_target = baseline_by_tp[timepoint]['mhb_mean']
            baseline_bg_target = baseline_by_tp[timepoint]['bg_mean']

            for tp_key, tp_data in baseline_by_tp.items():
                if tp_key == timepoint:
                    continue
                mhb_mask = (
                    (self.task_df[ct_col].astype(str).str.strip() == str(target_celltype).strip())
                    & _stage_mask(self.task_df[tp_col], tp_key)
                )
                mhb_idx = self.task_df[mhb_mask].index.values
                if len(mhb_idx) > 0:
                    temporal_offtarget_tp_indices[tp_key] = {
                        'index': mhb_idx[0],
                        'baseline_mhb': tp_data['mhb_mean'],
                    }

            if verbose:
                print(f"Using baseline-normalized temporal log-gap objective:")
                print(f"  Cell-type term: log(target + ε) - log(background + ε)")
                print(f"  Temporal penalty: -λ * log(max(fold_change_over_baseline @ other TPs) + ε)")
                print(f"  lambda_temporal={lambda_offtarget}, epsilon={ratio_epsilon}")
                print(f"  Baseline MHB @ {timepoint}: {baseline_mhb_target:.4f}")
                print(f"  Temporal off-target timepoints: {len(temporal_offtarget_tp_indices)}")
                for tp_key, tp_info in sorted(temporal_offtarget_tp_indices.items()):
                    print(f"    {tp_key}: baseline={tp_info['baseline_mhb']:.4f}")

        # ------------------------------------------------------------------
        # The one objective cascade, as a local scorer.
        #
        # Round 0 (the unmutated seed) and every in-loop mutation go through
        # this same function, so the trajectory's first row holds the objective
        # it is labelled with. Writing a second formula for a name that already
        # has one is how this repository ended up with three disagreeing
        # definitions of log_gap, 4.07x apart.
        #
        # `round_num` is a parameter because two_phase switches objective on
        # it. Prediction clamping lives inside, so the seed is clamped exactly
        # as an in-loop candidate is.
        #
        # Degenerate-background notes are RETURNED, not recorded here, because
        # the caller owns the trajectory round number they are stamped with.
        # ------------------------------------------------------------------
        def _score_predictions(predictions, round_num):
            """Score one prediction vector. Returns
            (score, target_mean, background_mean, score_guard, degenerate)."""
            # Apply prediction clamping if specified
            if pred_clip_min is not None or pred_clip_max is not None:
                predictions = np.clip(
                    predictions,
                    a_min=pred_clip_min if pred_clip_min is not None else -np.inf,
                    a_max=pred_clip_max if pred_clip_max is not None else np.inf,
                )

            # None unless the objective's own log or ratio was degenerate for
            # THIS prediction, in which case `score` is a finite substitute and
            # must not be compared with a measured one. Pre-guard those scores
            # were nan, and `nan > best` is False, so a degenerate mutation was
            # never accepted; gating on this reproduces that exactly instead of
            # letting a floored value win. The multi-target branch leaves it
            # None on purpose: its soft-min is still taken over the groups that
            # DID measure, which is the number the pre-guard code scored with
            # once the +inf group dropped out, and the degenerate group is
            # reported separately.
            score_guard: Optional[str] = None
            degenerate: Dict[str, Dict[str, Any]] = {}

            # Calculate score based on objective type
            if use_multitarget:
                # Soft-min over per-target gaps: the worst target
                # dominates, so an easy target cannot carry the score.
                (
                    score, target_mean, background_mean, _per_target
                ) = self._compute_multitarget_objective(
                    predictions,
                    target_groups,
                    background_indices,
                    objective_mode=objective_mode,
                    ratio_epsilon=ratio_epsilon,
                    softmin_beta=softmin_beta,
                    background_groups=background_groups,
                )
                for _group, _entry in _per_target.items():
                    _deg = _entry.get("background_degenerate")
                    if _deg is not None:
                        degenerate[_group] = _deg
            elif use_temporal:
                # Use temporal objective
                score = temporal_objective(predictions)
                diag = temporal_objective.get_diagnostics(predictions)
                target_mean = diag['mean_expression']
                background_mean = 0.0  # Not applicable for temporal
            elif use_similarity_weighted:
                # Similarity-weighted off-target penalization
                score = similarity_loss(predictions)
                target_mean = predictions[target_indices].mean()
                background_mean = predictions[background_indices].mean()
            elif use_min_gap:
                # Schema 3: Min-gap (worst-case specificity)
                target_mean = predictions[target_indices].mean()
                bg_activities = predictions[background_indices]
                background_mean = bg_activities.mean()
                if min_gap_top_k >= len(background_indices):
                    background_worst = bg_activities.mean()
                else:
                    # Top-K highest background activities
                    top_k_idx = np.argpartition(bg_activities, -min_gap_top_k)[-min_gap_top_k:]
                    background_worst = bg_activities[top_k_idx].mean()
                score = target_mean - lambda_offtarget * background_worst
            elif use_hybrid_ratio:
                # Schema 5: Hybrid weighted ratio with similarity floor
                target_mean = predictions[target_indices].mean()
                bg_activities = predictions[background_indices]
                background_mean = bg_activities.mean()
                # Weighted background with floor-clamped weights
                weighted_bg = np.sum(hybrid_weights * bg_activities) / np.sum(hybrid_weights)
                score = target_mean / (weighted_bg + ratio_epsilon)
            elif use_two_phase:
                # Two-phase: simple gap first, then hybrid ratio
                target_mean = predictions[target_indices].mean()
                bg_activities = predictions[background_indices]
                background_mean = bg_activities.mean()
                if round_num < phase_switch_round:
                    # Phase 1: simple gap (build expression)
                    score = target_mean - background_mean
                else:
                    # Phase 2: hybrid ratio (refine specificity)
                    weighted_bg = np.sum(hybrid_weights * bg_activities) / np.sum(hybrid_weights)
                    score = target_mean / (weighted_bg + ratio_epsilon)
            elif use_bent_min_gap:
                # CODA-style bent min-gap (Gosai et al. Nature 2024)
                # g(x) = x - factor*(exp(-x) - 1); score = α*g(target) - g(worst_offtarget)
                target_mean = predictions[target_indices].mean()
                bg_activities = predictions[background_indices]
                background_mean = bg_activities.mean()
                if min_gap_top_k >= len(background_indices):
                    bg_worst = bg_activities.mean()
                else:
                    top_k_idx = np.argpartition(bg_activities, -min_gap_top_k)[-min_gap_top_k:]
                    bg_worst = bg_activities[top_k_idx].mean()
                score = target_alpha * _bend(target_mean) - _bend(bg_worst)
            elif use_bent_mean_gap:
                # Bent mean-gap: bending on both target and mean background
                target_mean = predictions[target_indices].mean()
                background_mean = predictions[background_indices].mean()
                score = target_alpha * _bend(target_mean) - _bend(background_mean)
            elif use_bent_offtarget_gap:
                # One-sided bending: linear target, bent worst-case off-target
                target_mean = predictions[target_indices].mean()
                bg_activities = predictions[background_indices]
                background_mean = bg_activities.mean()
                if min_gap_top_k >= len(background_indices):
                    bg_worst = bg_activities.mean()
                else:
                    top_k_idx = np.argpartition(bg_activities, -min_gap_top_k)[-min_gap_top_k:]
                    bg_worst = bg_activities[top_k_idx].mean()
                score = target_alpha * target_mean - _bend(bg_worst)
            elif use_baseline_temporal:
                # Baseline-normalized temporal log-gap
                target_mean = predictions[target_indices].mean()
                background_mean = predictions[background_indices].mean()
                celltype_score, score_guard = _log_gap_guarded(
                    target_mean + ratio_epsilon,
                    background_mean + ratio_epsilon,
                )
                # Compute fold-change over baseline at each off-target timepoint
                max_fold_change = 0.0
                for tp_key, tp_info in temporal_offtarget_tp_indices.items():
                    pred_mhb = predictions[tp_info['index']]
                    baseline_val = tp_info['baseline_mhb']
                    fold_change, _fc_guard = _ratio_guarded(
                        pred_mhb + ratio_epsilon,
                        baseline_val + ratio_epsilon,
                        role="temporal_baseline",
                    )
                    score_guard = score_guard or _fc_guard
                    if fold_change > max_fold_change:
                        max_fold_change = fold_change
                temporal_penalty, _penalty_guard = _log_guarded(
                    max_fold_change + ratio_epsilon, "temporal_fold_change"
                )
                score_guard = score_guard or _penalty_guard
                score = celltype_score - lambda_offtarget * temporal_penalty
            elif use_temporal_log_gap:
                # Temporal log-gap: cell-type specificity + temporal penalty
                target_mean = predictions[target_indices].mean()
                background_mean = predictions[background_indices].mean()
                celltype_score, score_guard = _log_gap_guarded(
                    target_mean + ratio_epsilon,
                    background_mean + ratio_epsilon,
                )
                # Penalize worst temporal off-target (max MHB expression at other timepoints)
                if len(temporal_offtarget_indices) > 0:
                    temporal_max = predictions[temporal_offtarget_indices].max()
                    temporal_penalty, _penalty_guard = _log_guarded(
                        temporal_max + ratio_epsilon, "temporal_offtarget"
                    )
                    score_guard = score_guard or _penalty_guard
                else:
                    temporal_penalty = 0.0
                score = celltype_score - lambda_offtarget * temporal_penalty
            elif use_log_gap:
                # Log-space gap objective
                target_mean = predictions[target_indices].mean()
                background_mean = predictions[background_indices].mean()
                score, score_guard = _log_gap_guarded(
                    target_mean + ratio_epsilon,
                    background_mean + ratio_epsilon,
                )
                if score_guard is not None:
                    degenerate[str(target_celltype)] = {
                        "reason": score_guard,
                        "target_mean": float(target_mean),
                        "background_mean": float(background_mean),
                        "n_background": int(len(background_indices)),
                        "ratio_epsilon": float(ratio_epsilon),
                        "objective_mode": objective_mode,
                        "score_substituted": float(score),
                        "detail": (
                            "log_gap has a non-positive or non-finite "
                            "log argument, so this mutation's score is "
                            "NOT a measurement; it is excluded from the "
                            "best-mutation comparison, which is what "
                            "the pre-guard nan did silently"
                        ),
                    }
            elif use_target_only:
                # Target-only objective: maximize MHB activity, ignore background
                target_mean = predictions[target_indices].mean()
                background_mean = predictions[background_indices].mean()
                score = target_mean
            else:
                # Simple single-timepoint specificity (default)
                target_mean = predictions[target_indices].mean()
                background_mean = predictions[background_indices].mean()
                score = target_mean - background_mean

            return score, target_mean, background_mean, score_guard, degenerate

        # Name of the objective actually being maximised. Both the trajectory
        # rows and the result dict carry it, so a consumer never has to guess
        # which column holds the score it was told about (armA_L6 idx=89 sorted
        # on field 2, `position`, because no column matched "log_gap").
        #
        # Derived from the branch flags, NOT from the objective_mode argument,
        # and `objective_mode_requested` keeps what the caller asked for. The
        # two differ for the advertised alias "hybrid_ratio", which is scored
        # by the weighted-ratio branch.
        if use_temporal:
            effective_objective = f"temporal_{temporal_pattern}"
        elif use_similarity_weighted:
            effective_objective = "similarity_weighted"
        elif use_min_gap:
            effective_objective = "min_gap"
        elif use_hybrid_ratio:
            effective_objective = "hybrid_weighted_ratio"
        elif use_two_phase:
            effective_objective = "two_phase"
        elif use_bent_min_gap:
            effective_objective = "bent_min_gap"
        elif use_bent_mean_gap:
            effective_objective = "bent_mean_gap"
        elif use_bent_offtarget_gap:
            effective_objective = "bent_offtarget_gap"
        elif use_baseline_temporal:
            effective_objective = "baseline_temporal_log_gap"
        elif use_temporal_log_gap:
            effective_objective = "temporal_log_gap"
        elif use_log_gap:
            effective_objective = "log_gap"
        elif use_target_only:
            effective_objective = "target_only"
        else:
            effective_objective = "simple"

        # A multi-target run takes a soft-min over per-target gaps, so the
        # score is NOT a bare gap and a column named `log_gap` would be a new
        # mislabel. The row's `objective_mode` still names the per-target
        # objective; the column says what was done with it.
        objective_column = (
            f"softmin_{effective_objective}" if use_multitarget
            else effective_objective
        )

        # Imported cassettes keep the ISM string confined to the editable
        # interval. The forward call reconstructs the full upstream sequence
        # and supplies the promoter explicitly on every candidate, including
        # round zero and the peak rescore.
        if reporter_cassette is None:
            element_offset = self.tss_offset
            current_sequence = self._place_sequence(start_sequence + cargo_seq, element_offset)
        else:
            if start_sequence != reporter_cassette.element:
                raise ValueError("ISM start must match the imported editable interval.")
            element_offset = 0
            current_sequence = start_sequence

        def predict_element(element):
            if reporter_cassette is None:
                return self.predict_activity(element_sequence=element, cargo_seq=cargo_seq)
            return self.predict_activity(**reporter_cassette.prediction_args(element))

        element_length = len(start_sequence)

        # Track progress
        specificity_history = deque(maxlen=early_stopping_patience * 2)
        results = []
        start_time = time.time()

        # Track the trajectory PEAK, not just the final round. The loop applies
        # its best per-round mutation unconditionally, so a run that plateaus or
        # drifts after peaking would otherwise return a worse sequence than it
        # found. For two_phase the peak is only tracked after the phase switch,
        # because pre- and post-switch scores are on different scales.
        peak = {
            'score': float('-inf'),
            'element': None,
            'target_mean': None,
            'background_mean': None,
            'round': None,
        }

        # Groups whose per-stage gap was not measurable at some point DURING
        # the run, keyed by group. The final per-target block is re-scored on
        # the peak sequence only, so a bin whose background mean passed through
        # zero mid-run (which ratio_epsilon 0 turns into an unselectable +inf)
        # would leave no trace in the result without this.
        degenerate_background_seen: Dict[str, Dict[str, Any]] = {}

        def _note_degenerate(group: str, payload: Dict[str, Any]) -> None:
            """First sighting per group; later rounds add nothing new."""
            if group not in degenerate_background_seen:
                degenerate_background_seen[group] = payload

        # Round 0: forward inference on the UNMUTATED seed, scored by the same
        # local scorer the in-loop rounds use. Without this row the first
        # trajectory row is already a one-base mutant, and armA_P4 idx=90 read
        # exactly that row under its own label "round0 (forward inference of
        # seed)". round_num=0 is passed so two_phase scores the seed in phase 1.
        current_element = current_sequence[element_offset:element_offset + element_length]
        baseline_predictions = predict_element(current_element)
        (
            baseline_score, baseline_target, baseline_background,
            baseline_guard, baseline_degenerate,
        ) = _score_predictions(baseline_predictions, 0)
        # Round 0's score_guard is built exactly as an in-loop round's is: the
        # multi-target branch reports its reasons through `degenerate` and
        # leaves score_guard None, so reading score_guard alone would leave the
        # seed row blank on a run where every mutation round names the floor.
        baseline_guard_reasons = set()
        for _group, _deg in baseline_degenerate.items():
            baseline_guard_reasons.add(_deg["reason"])
            _note_degenerate(_group, {"round": 0, **_deg})
        if baseline_guard is not None:
            baseline_guard_reasons.add(baseline_guard)

        # Pre-loop state, so max_iterations=0 returns the seed instead of
        # raising UnboundLocalError. armA_S5 idx=62 ran verbose=True, where the
        # first unbound read is best_mutation at the "Final score" print.
        best_mutation = {
            'position': element_offset - 1,
            'base': '',
            'specificity': baseline_score,
            'target_mean': baseline_target,
            'background_mean': baseline_background,
        }
        baseline_record = {
            'round': 0,
            'position': -1,
            'base': '',
            'specificity': baseline_score,
            'target_mean': baseline_target,
            'background_mean': baseline_background,
            'sequence': current_element,
            'time_elapsed': 0.0,
            # ism_viewer maps converged -> Convergence_Status and turns False
            # into 'continuing'; any other value marks the run done.
            'converged': False,
            'score_guard': ','.join(sorted(baseline_guard_reasons)),
            'objective_mode': effective_objective,
        }
        # `specificity` is a legacy column name that carries whatever objective
        # was requested. Also expose the value under the objective's own name,
        # so a consumer told "the objective is log_gap" finds a matching column.
        if objective_column not in baseline_record:
            baseline_record[objective_column] = baseline_score
        if use_two_phase:
            baseline_record['phase'] = 'simple'

        if verbose:
            print(f"Starting optimization:")
            print(f"  Element length: {element_length} bp")
            print(f"  Target: {target_celltype} at {timepoint}")
            print(f"  Max iterations: {max_iterations}")

        # Optimization loop
        for round_num in tqdm(range(max_iterations), desc="Optimization", disable=not verbose):
            round_start = time.time()

            # Every guard reason seen while scoring THIS round's candidates,
            # single- or multi-target. The epsilon-0 decision turns on how
            # often the floor fires on the real panels: a floored gap is an
            # artifact, not a measurement, so the per-round column and the
            # run-level totals built from this set are the measurement.
            round_guard_reasons = set()

            best_mutation = {
                'position': -1,
                'base': '',
                'specificity': float('-inf'),
                'target_mean': 0,
                'background_mean': 0
            }

            # Test all mutations
            for position in range(element_offset, element_offset + element_length):
                current_base = current_sequence[position]

                for base in ['A', 'T', 'G', 'C']:
                    if base == current_base:
                        continue

                    # Create mutated sequence
                    mutated_seq = mutate(current_sequence, allele=base, pos=position)
                    current_element = mutated_seq[element_offset:element_offset + element_length]

                    # Predict with genomic context
                    predictions = predict_element(current_element)

                    # Score with the shared cascade above (clamping
                    # included). Round 0 goes through the SAME function, so the
                    # seed row holds the objective it is labelled with.
                    (
                        score, target_mean, background_mean,
                        score_guard, _degenerate,
                    ) = _score_predictions(predictions, round_num)

                    for _group, _deg in _degenerate.items():
                        round_guard_reasons.add(_deg["reason"])
                        _note_degenerate(_group, {"round": round_num + 1, **_deg})

                    if score_guard is not None:
                        round_guard_reasons.add(score_guard)

                    # Track best. A guarded score is a substitute, not a
                    # measurement, so it is not eligible -- the same outcome
                    # the pre-guard nan produced, now for a stated reason.
                    if score_guard is None and score > best_mutation['specificity']:
                        best_mutation.update({
                            'position': position,
                            'base': base,
                            'specificity': score,
                            'target_mean': target_mean,
                            'background_mean': background_mean
                        })

            if reporter_cassette is not None and best_mutation['position'] < 0:
                raise ValueError("No editable-interval mutation had a defined objective score.")
            # Apply best mutation
            current_sequence = mutate(
                current_sequence,
                allele=best_mutation['base'],
                pos=best_mutation['position']
            )
            current_element = current_sequence[element_offset:element_offset + element_length]

            # Track specificity
            specificity_history.append(best_mutation['specificity'])

            # Track the trajectory peak. For two_phase, only rounds at or after
            # the switch are eligible: earlier rounds were scored by `simple`,
            # whose values are not comparable with the post-switch objective.
            peak_eligible = (not use_two_phase) or (round_num >= phase_switch_round)
            if peak_eligible and best_mutation['specificity'] > peak['score']:
                peak = {
                    'score': best_mutation['specificity'],
                    'element': current_element,
                    'target_mean': best_mutation['target_mean'],
                    'background_mean': best_mutation['background_mean'],
                    'round': round_num + 1,
                }

            # Check convergence
            converged = False
            if len(specificity_history) >= early_stopping_patience:
                recent_avg = np.mean(list(specificity_history)[-early_stopping_patience//2:])
                older_avg = np.mean(list(specificity_history)[-early_stopping_patience:-early_stopping_patience//2])
                improvement = recent_avg - older_avg
                converged = improvement < min_improvement

            # Record results
            round_time = time.time() - round_start
            record = {
                'round': round_num + 1,
                'position': best_mutation['position'] - element_offset,
                'base': best_mutation['base'],
                'specificity': best_mutation['specificity'],
                'target_mean': best_mutation['target_mean'],
                'background_mean': best_mutation['background_mean'],
                'sequence': current_element,
                'time_elapsed': time.time() - start_time,
                'converged': converged,
                # '' on a round where every candidate's objective was
                # measured; otherwise the reasons the floor fired, comma
                # joined. The FastSeqProp trajectory has carried this column
                # since the guard landed; the ISM trajectory did not, so a
                # floored round left no mark in the CSV the viewers and the
                # batch dashboard read.
                'score_guard': ','.join(sorted(round_guard_reasons)),
                'objective_mode': effective_objective,
            }
            # The objective's own name beside the legacy `specificity` column,
            # so a consumer told "the objective is log_gap" finds a column that
            # matches instead of guessing a field position.
            if objective_column not in record:
                record[objective_column] = best_mutation['specificity']
            if use_two_phase:
                record['phase'] = 'simple' if round_num < phase_switch_round else 'hybrid_ratio'
            results.append(record)

            # Log phase switch and reset convergence history
            if use_two_phase and round_num == phase_switch_round:
                specificity_history.clear()
                if verbose:
                    print(f"\n>>> Phase switch at round {round_num + 1}: simple -> hybrid_ratio")
                    print(f"    Current target={best_mutation['target_mean']:.4f}, "
                          f"bg={best_mutation['background_mean']:.4f}, "
                          f"gap={best_mutation['target_mean'] - best_mutation['background_mean']:.4f}")
                    print()

            # Incremental CSV save (every round) for live monitoring
            if output_csv:
                pd.DataFrame([baseline_record] + results).to_csv(output_csv, index=False)

            # Progress reporting
            if verbose and (round_num % 10 == 0 or round_num < 5):
                print(f"Round {round_num + 1}: "
                      f"Specificity = {best_mutation['specificity']:.4f}, "
                      f"Position = {best_mutation['position'] - element_offset}, "
                      f"Base = {best_mutation['base']}")

            # Early stopping
            if converged and round_num >= early_stopping_patience:
                if verbose:
                    print(f"Early stopping at round {round_num + 1}")
                break

        # Create history DataFrame. Row 0 is the unmutated seed; rounds 1..N
        # are the applied mutations. `results` keeps mutation rounds only, so
        # num_iterations and floor_fired_rounds below still count those.
        history_df = pd.DataFrame([baseline_record] + results)

        # Final CSV save
        if output_csv:
            history_df.to_csv(output_csv, index=False)
            print(f"✓ Results saved to {output_csv}")

        final_time = time.time() - start_time
        if verbose:
            print(f"✓ Optimization complete in {final_time:.1f}s")
            print(f"  Final score: {best_mutation['specificity']:.4f}")
            print(f"  Iterations: {len(results)}")

        # Build result dict. `best_*` is the trajectory PEAK; `final_round_*`
        # preserves what this function returned before the peak fix, so a run
        # that drifts after peaking no longer reports the drifted sequence as
        # its best. If no round was peak-eligible (a two_phase run that stopped
        # before its switch), fall back to the final round and say so.
        if peak['element'] is None:
            peak = {
                'score': best_mutation['specificity'],
                'element': current_element,
                'target_mean': best_mutation['target_mean'],
                'background_mean': best_mutation['background_mean'],
                'round': len(results),
            }
            peak_is_final_round_fallback = True
        else:
            peak_is_final_round_fallback = False

        result = {
            'best_sequence': peak['element'],
            'best_score': peak['score'],
            'best_round': peak['round'],
            'history': history_df,
            'num_iterations': len(results),
            'target_mean': peak['target_mean'],
            'background_mean': peak['background_mean'],
            'final_round_sequence': current_element,
            'final_round_score': best_mutation['specificity'],
            'final_round_target_mean': best_mutation['target_mean'],
            'final_round_background_mean': best_mutation['background_mean'],
            'peak_is_final_round_fallback': peak_is_final_round_fallback,
            # HOW OFTEN THE FLOOR FIRED. Rounds in which at least one scored
            # candidate had a non-positive or non-finite log argument, out of
            # the rounds that ran. At ratio_epsilon 0 this is the number that
            # says whether the scores mean anything: the guard keeps them
            # finite, it does not make a floored gap a measurement.
            'floor_fired_rounds': sum(
                1 for r in results if r.get('score_guard')
            ),
            'floor_fired_reasons': sorted({
                reason
                for r in results if r.get('score_guard')
                for reason in r['score_guard'].split(',')
            }),
            # THE SEED, SCORED BY THE SAME FORMULA AS THE ROUNDS. History row 0
            # carries the identical number. Before this, the first trajectory
            # row was already a one-base mutant and every seed-to-design
            # improvement was measured from an optimised baseline.
            'start_score': baseline_score,
            'start_score_objective': effective_objective,
            'start_target_mean': baseline_target,
            'start_background_mean': baseline_background,
            'start_score_comparable': _start_score_is_comparable(
                effective_objective, use_temporal, len(results),
                phase_switch_round,
            ),
            # What the caller asked for, beside what ran. The two differ for
            # the advertised alias "hybrid_ratio".
            'objective_mode_requested': objective_mode,
        }

        # Multi-target coverage + per-target activity at the PEAK sequence.
        # These fields exist so a downstream summariser cannot report "optimized
        # for all K cell types" without contradicting a field it can see.
        if resolution is not None:
            # Both counts are (cell type, stage) GROUPS, so the pair is a
            # comparable coverage fraction: a four-bin request for one cell
            # type asks for 4 groups and a cell type absent from one bin
            # returns 3. `targets_optimized` below lists exactly these groups.
            # The cell-type axis is reported separately, because the group
            # count exceeds the cell-type count whenever stages are crossed.
            result['n_targets_requested'] = resolution['n_groups_requested']
            result['n_targets_optimized'] = resolution['n_resolved']
            result['n_target_groups'] = resolution['n_target_groups']
            result['n_celltypes_requested'] = resolution['n_requested']
            result['n_celltypes_optimized'] = resolution['n_celltypes_resolved']
            result['background_sizes'] = resolution['background_sizes']
            if resolution.get('background_thin'):
                result['background_thin'] = resolution['background_thin']
            result['targets_requested'] = resolution['requested']
            result['targets_optimized'] = resolution['resolved']
            result['targets_dropped'] = resolution['unresolved']
            if resolution.get('targets_substituted'):
                result['targets_substituted'] = resolution['targets_substituted']
                result['n_targets_substituted'] = resolution['n_targets_substituted']
            if resolution.get('needs_biological_judgement'):
                result['needs_biological_judgement'] = (
                    resolution['needs_biological_judgement']
                )
            if resolution.get('near_misses'):
                result['near_misses'] = resolution['near_misses']
            if resolution['unresolved']:
                result['targets_dropped_reason'] = (
                    f"no head for this cell type at {timepoint} on the loaded "
                    "checkpoint; dropped from the objective rather than scored "
                    "as zero"
                )
                result['available_celltypes'] = resolution.get(
                    'available_celltypes', []
                )
            result['softmin_beta'] = softmin_beta if use_multitarget else None
            result['multitarget'] = use_multitarget

            # Re-score the peak sequence to report per-target T honestly. This
            # is one extra forward pass AFTER the optimization has finished, so
            # a failure here must not discard a completed run: report the
            # reason and keep best_sequence / best_score.
            per_target = None
            if use_multitarget and peak['element'] is not None:
                try:
                    peak_pred = predict_element(peak['element'])
                    _s, _t, _b, per_target = self._compute_multitarget_objective(
                        peak_pred,
                        target_groups,
                        background_indices,
                        objective_mode=objective_mode,
                        ratio_epsilon=ratio_epsilon,
                        softmin_beta=softmin_beta,
                        background_groups=background_groups,
                    )
                except Exception as exc:  # noqa: BLE001 - never lose the run
                    result['per_target_error'] = (
                        f"peak re-scoring failed ({type(exc).__name__}: {exc}); "
                        "best_sequence and best_score are unaffected, but "
                        "per-target activity is unavailable and the dark-target "
                        "check could not run"
                    )
                    if verbose:
                        print(f"⚠ {result['per_target_error']}")

            if per_target is not None:
                result['per_target'] = per_target
                result['per_target_T'] = {
                    k: v['target_mean'] for k, v in per_target.items()
                }
                t_values = [v['target_mean'] for v in per_target.values()]
                result['min_target_mean'] = min(t_values)
                result['max_target_mean'] = max(t_values)
                # Non-blocking flag: the aggregate floor is the gate (a mean
                # over similar cell types is the intended use), but a target
                # far below the group must not pass unnoticed.
                mean_t = float(np.mean(t_values))
                result['dark_targets'] = [
                    k for k, v in per_target.items()
                    if v['target_mean'] < max(0.5 * mean_t, 0.2)
                ]
                # Every per-target number, with the denominator it was measured
                # over on the same level. `per_target_T` alone let a gap over
                # 12 background heads be read beside a gap over 95 with nothing
                # marking the difference.
                result['per_target_gap'] = {
                    k: v['gap'] for k, v in per_target.items()
                }
                result['per_target_background_heads'] = {
                    k: v['n_background'] for k, v in per_target.items()
                }
                result['background_report'] = self.background_report(per_target)
                degenerate_at_peak = result['background_report'][
                    'degenerate_groups'
                ]
                if degenerate_at_peak:
                    # Top level, not nested: a group whose gap could not be
                    # measured must not need a walk into per_target to notice.
                    result['background_degenerate'] = degenerate_at_peak
            elif use_multitarget:
                # The peak re-score failed, so there are no gaps. The head
                # counts are still known from resolution, and a thin
                # denominator must not be reportable without its size.
                result['background_report'] = self.background_report({
                    group: {'n_background': n_heads}
                    for group, n_heads in resolution['background_sizes'].items()
                })
            if degenerate_background_seen:
                result['background_degenerate_during_run'] = (
                    degenerate_background_seen
                )
            result['score_uses_degenerate_background'] = bool(
                degenerate_background_seen
                or result.get('background_degenerate')
            )

        # Add temporal diagnostics if using temporal objective
        if use_temporal:
            final_predictions = predict_element(current_element)
            result['temporal_diagnostics'] = temporal_objective.get_diagnostics(final_predictions)
            result['temporal_pattern'] = temporal_pattern
            result['timepoints'] = timepoints
            if verbose:
                diag = result['temporal_diagnostics']
                print(f"  Temporal trajectory: {[f'{x:.3f}' for x in diag['trajectory']]}")
                print(f"  Pattern penalty: {diag['pattern_penalty']:.4f}")

        # Add objective-specific metadata. `objective_mode` is stamped ONCE,
        # from the same `effective_objective` the trajectory rows carry, so the
        # payload and the CSV cannot disagree about which formula ran.
        result['objective_mode'] = effective_objective
        if use_similarity_weighted:
            result['similarity_power'] = similarity_power
            result['lambda_offtarget'] = lambda_offtarget
        elif use_min_gap:
            result['min_gap_top_k'] = min_gap_top_k
            result['lambda_offtarget'] = lambda_offtarget
        elif use_hybrid_ratio:
            result['similarity_power'] = similarity_power
            result['similarity_floor'] = similarity_floor
            result['ratio_epsilon'] = ratio_epsilon
            result['lambda_offtarget'] = lambda_offtarget
        elif use_two_phase:
            result['phase_switch_round'] = phase_switch_round
            result['similarity_power'] = similarity_power
            result['similarity_floor'] = similarity_floor
            result['ratio_epsilon'] = ratio_epsilon
            result['lambda_offtarget'] = lambda_offtarget
        elif use_bent_min_gap:
            result['bending_factor'] = bending_factor
            result['target_alpha'] = target_alpha
            result['min_gap_top_k'] = min_gap_top_k
            result['pred_clip_min'] = pred_clip_min
            result['pred_clip_max'] = pred_clip_max
        elif use_bent_mean_gap:
            result['bending_factor'] = bending_factor
            result['target_alpha'] = target_alpha
            result['pred_clip_min'] = pred_clip_min
            result['pred_clip_max'] = pred_clip_max
        elif use_bent_offtarget_gap:
            result['bending_factor'] = bending_factor
            result['target_alpha'] = target_alpha
            result['min_gap_top_k'] = min_gap_top_k
            result['pred_clip_min'] = pred_clip_min
            result['pred_clip_max'] = pred_clip_max
        elif use_log_gap:
            result['ratio_epsilon'] = ratio_epsilon

        return result

    # ========================================================================
    # Shared scoring helper (used by ISM, SA, Stochastic HC)
    # ========================================================================

    def _compute_objective(
        self,
        predictions: 'np.ndarray',
        target_indices: 'np.ndarray',
        background_indices: 'np.ndarray',
        objective_mode: str = "log_gap",
        ratio_epsilon: float = DEFAULT_RATIO_EPSILON,
        return_guard: bool = False,
    ) -> tuple:
        """Compute objective score from DanioDecima predictions.

        Supports the two primary objectives used in AutoDesign:
        - "log_gap": log(T+ε) - log(B+ε) — best for ISM bootstrapping
        - "simple": T - B — ratio in normalized counts (Pareto axis 1)
        - "hybrid_ratio": T / (B+ε) — for expression recovery

        The log and the division are guarded: a non-positive or non-finite
        argument returns a FINITE substitute and a reason instead of an
        infinity, a nan and a RuntimeWarning. Every caller compares the score
        against a running best, and a nan loses every such comparison
        silently — the substitute plus `return_guard` makes that a stated
        outcome. A well-conditioned score is the same arithmetic as before.

        Args:
            return_guard: True returns a 4-tuple whose last element is the
                guard reason (None when the score was measured). The default
                keeps the 3-tuple every existing caller unpacks.

        Returns:
            (score, target_mean, background_mean), plus the guard reason when
            `return_guard` is set.
        """
        target_mean = predictions[target_indices].mean()
        background_mean = predictions[background_indices].mean()
        guard: Optional[str] = None

        if objective_mode == "log_gap":
            score, guard = _log_gap_guarded(
                target_mean + ratio_epsilon, background_mean + ratio_epsilon
            )
        elif objective_mode == "simple":
            score = target_mean - background_mean
        elif objective_mode == "target_only":
            score = target_mean
        elif objective_mode == "hybrid_ratio" or objective_mode == "hybrid_weighted_ratio":
            score, guard = _ratio_guarded(
                target_mean, background_mean + ratio_epsilon
            )
        else:
            raise ValueError(
                f"unknown objective_mode {objective_mode!r} in _compute_objective; "
                "supported: log_gap, simple, target_only, hybrid_ratio"
            )

        if guard is not None and not return_guard:
            # The caller unpacks a 3-tuple, so `guard` has nowhere to go and a
            # finite SUBSTITUTE leaves this function looking exactly like a
            # measured score. Six call sites in this file do that
            # (optimize_sequence_sa, optimize_sequence_stochastic and
            # optimize_sequence_adalead, each for the initial score and for
            # every proposal), and so does the start-sequence score in
            # sdk/tools/decima_tools.py, which keeps element [0] only. The
            # message carries no numbers, so the default warning filter prints
            # it once per call site rather than once per proposal.
            warnings.warn(
                "_compute_objective returned a FINITE SUBSTITUTE for the "
                f"{objective_mode} score, not a measurement ({guard}). The "
                "caller did not pass return_guard=True, so this warning is the "
                "only place the reason appears; the substitute must not be "
                "compared with a measured score or reported as a result.",
                UserWarning,
                stacklevel=2,
            )
        if return_guard:
            return score, target_mean, background_mean, guard
        return score, target_mean, background_mean

    # ========================================================================
    # Multi-target objective (soft-min over per-target gaps)
    # ========================================================================

    # Objectives for which a K-target soft-min is defined. The remaining modes
    # (min_gap, similarity_weighted, two_phase, bent_*) fold the off-target set
    # in ways that are not per-target separable, so multi-target is refused for
    # them rather than approximated.
    MULTITARGET_OBJECTIVES = frozenset({"log_gap", "simple", "target_only"})

    # A per-stage background this small cannot support a mean: the gap it
    # produces is one or two heads of noise. Zero is refused outright in
    # `_compute_multitarget_objective`; between one and this floor the gap is
    # computed and flagged, because a thin bin is still information while a
    # quiet NaN is not. Measured on the real rep0 DanioCell head table: the
    # four-bin 10-48 hpf request carries 12 / 73 / 90 / 95 background heads, so
    # the batch's own request sits above this floor.
    MIN_GROUP_BACKGROUND_HEADS = 5

    @staticmethod
    def soft_min(values: 'np.ndarray', beta: float) -> float:
        """Differentiable minimum: -(1/beta) * log(sum(exp(-beta * v))).

        beta -> 0 approaches the mean; beta -> inf approaches a hard min.
        Exact for a single value (returns it unchanged), which is what keeps
        K=1 runs numerically identical to the single-target path.
        Computed in a shifted form so exp() cannot overflow.
        """
        v = np.asarray(values, dtype=float)
        # A non-finite gap does not survive this aggregation, it EATS it: a
        # +inf gap gives exp(-beta * inf) == 0.0 exactly, so that group leaves
        # the score with no trace, and a nan gap makes every weight nan. Both
        # were reachable before `_compute_multitarget_objective` guarded its
        # log arguments (ratio_epsilon 0 with a zero-mean background gave the
        # first, a zero target mean as well gave the second). The guard means
        # this cannot fire from that path any more, so it stands as an
        # invariant: a caller that computed a gap without guarding it is told
        # so instead of receiving an aggregate it cannot interpret.
        if not np.all(np.isfinite(v)):
            bad = [i for i, x in enumerate(v) if not np.isfinite(x)]
            raise ValueError(
                f"soft_min received non-finite values at positions {bad}: "
                f"{[float(v[i]) for i in bad]}. An infinite gap contributes an "
                "exactly-zero weight and disappears from the aggregate; a nan "
                "gap makes the whole aggregate nan. Guard the log or ratio that "
                "produced it (see _log_gap_guarded) and report the degenerate "
                "group instead of aggregating it."
            )
        if v.size == 1:
            return float(v[0])
        if beta <= 0:
            raise ValueError(f"soft_min beta must be > 0; got {beta}")
        # logsumexp(-beta*v) computed around its max for numerical stability.
        #
        # The argument of THIS log is sum(exp(z - zmax)). Every term of z-zmax
        # is <= 0 and the maximising term is exactly 0, so the sum lies in
        # [1, v.size]: strictly positive and finite whatever ratio_epsilon is,
        # and unaffected by a floored gap, which is finite and therefore just
        # another ordinary value here. It is still taken through `_log_guarded`
        # rather than np.log, so that the guard helper holds the ONLY raw log
        # on this batch's scoring path and a later edit cannot quietly add a
        # second one. `_log_guarded` performs np.log on the caller's own object
        # for a finite positive argument, so this is bit-for-bit the np.log it
        # replaced. A fired guard would mean the invariant above is broken, and
        # a floored logsumexp is not an aggregate of anything, so it raises.
        z = -beta * v
        zmax = float(np.max(z))
        sum_exp = np.sum(np.exp(z - zmax))
        log_sum_exp, lse_reason = _log_guarded(sum_exp, "softmin_logsumexp")
        if lse_reason is not None:
            raise ValueError(
                f"soft_min logsumexp argument is degenerate ({lse_reason}): "
                f"sum(exp(z - max z)) == {float(sum_exp)!r} for beta={beta!r} "
                f"over {v.size} values, and that sum is >= 1 by construction. "
                "beta * value has overflowed; rescale beta or the gaps."
            )
        lse = zmax + float(log_sum_exp)
        return float(-lse / beta)

    def _compute_multitarget_objective(
        self,
        predictions: 'np.ndarray',
        target_groups: Dict[str, List[int]],
        background_indices: 'np.ndarray',
        objective_mode: str = "log_gap",
        ratio_epsilon: float = DEFAULT_RATIO_EPSILON,
        softmin_beta: float = 4.0,
        background_groups: Optional[Dict[str, List[int]]] = None,
    ) -> tuple:
        """Aggregate K per-target gaps with a soft-min.

        Each target's gap is measured against ITS OWN background, which
        `background_groups` names. For a group keyed (cell type, stage) that
        background is the other cell types AT THAT SAME STAGE, because the
        group asks a specificity question about that stage. Measuring every
        stage against one pooled background does NOT make the per-target terms
        comparable; it makes them differ by the global stage trend in
        expression level. A sequence sitting at exactly 5x its same-stage
        background in all four 10-48 hpf bins scores
        -0.7551 / +0.7113 / +1.3850 / +2.0683 (log_gap, eps 0.1) against the
        pooled mean, so the soft-min calls the earliest bin the worst target
        although specificity is identical in all four. Real in those four
        numbers are the head indices and the 12 / 73 / 90 / 95 background head
        counts of the rep0 DanioCell bins; the prediction values are a synthetic
        20x baseline ladder, not measured output. See the comment in
        `resolve_targets` beside `background_groups`, and
        docs/reference/objective-harness.md section 5 item 9 for the equivalent
        measurement on real predictions.

        `ratio_epsilon` leaves a residual in the same direction. The gap is
        log(T/B) only at eps=0; for eps>0 a bin with a small B loses more of its
        gap than a bin with a large B, so the soft-min can still name the dimmest
        bin instead of the least specific one. Measured on real rep0 notochord T
        and real same-stage B over 28,201 gene columns, the soft-min names the
        genuinely least-specific bin for 94.58% of columns at the default
        eps=0.1 and 98.56% at eps=0.01. Item 9 of that doc carries the full
        sweep and the recommendation for a four-bin request.

        With a single stage, or with `background_groups` omitted for
        cell-type-keyed groups, every group shares the whole background set and
        the arithmetic is the pooled one head for head. That is what keeps
        single-target runs unchanged.

        The soft-min then makes the WORST target dominate the score, which is
        what stops the optimizer from abandoning a hard target and going tall
        in an easy one — the failure a mean over targets permits.

        Args:
            background_groups: {group key: background head indices}, as
                `resolve_targets` returns it, keyed exactly like
                `target_groups`. REQUIRED once any group key is per-stage:
                without it there is no same-stage background to use, so the
                call raises instead of quietly answering the pooled question.

        Returns:
            (score, target_mean, background_mean, per_target)
            per_target maps each name to {"target_mean", "gap",
            "background_mean", "n_background", "gap_defined"}, plus
            "background_thin" where that group's background is below
            MIN_GROUP_BACKGROUND_HEADS, and "background_degenerate" where the
            gap could not be measured at all. "n_background" is on EVERY
            group, unconditionally: a gap over 12 heads and a gap over 95 are
            not the same measurement, and the thinnest of the four 10-48 hpf
            bins clears MIN_GROUP_BACKGROUND_HEADS, so no flag marks it.
            "gap_defined" is False exactly when "gap" is a finite SUBSTITUTE
            rather than a measurement -- a background mean of zero or a
            non-finite one, which at ratio_epsilon 0 used to return +inf (an
            exactly-zero soft-min weight, so the group left the score) or nan.
            `background_report` folds all of this into one block, including
            which group set the score and over how many heads.
            target_mean is the mean over all target heads and background_mean
            is the POOLED mean over `background_indices`; both are reported for
            continuity with the single-target path and for the Pareto floor,
            and the pooled mean is NOT what a per-stage gap is measured
            against.
        """
        if objective_mode not in self.MULTITARGET_OBJECTIVES:
            raise ValueError(
                f"objective_mode {objective_mode!r} does not support multiple "
                f"targets; supported: {sorted(self.MULTITARGET_OBJECTIVES)}. "
                "Use a single target_celltype for the other modes."
            )
        if not target_groups:
            raise ValueError("target_groups is empty; nothing to optimize")

        per_stage_keys = [k for k in target_groups if STAGE_KEY_SEP in k]
        if per_stage_keys and background_groups is None:
            raise ValueError(
                "background_groups is required for per-stage target groups "
                f"({per_stage_keys[:4]}): each (cell type, stage) gap has to be "
                "measured against the other cell types AT THAT STAGE, and a "
                "pooled background would rank the bins by the stage trend in "
                "expression level instead of by specificity. Pass "
                "resolve_targets(...)['background_groups']."
            )
        if background_groups is not None:
            missing_bg = [k for k in target_groups if k not in background_groups]
            if missing_bg:
                raise ValueError(
                    f"background_groups does not key {missing_bg}; it must key "
                    "every target group. Pass the dict resolve_targets returned "
                    "beside target_groups."
                )

        pooled = np.asarray(background_indices)
        # WHAT THIS IS: the mean over EVERY non-target head at the requested
        # stages, pooled. WHAT IT IS NOT: the background any per-target gap is
        # measured against. Those are the per-stage means in
        # per_target[key]["background_mean"], and for the batch's four-bin
        # request the pooled set is 270 heads while the four scoring backgrounds
        # are 12 / 73 / 90 / 95 heads. For 9 of the 12 Vera batch tasks no
        # target label has a head in ' 10-12' at all (verified 2026-09-17 from
        # daniocell_target_heads in scripts/vera-design-batch/tasks.jsonl; the
        # exceptions are G07-pacsin3, T02 and T03), so for those 9 the pooled
        # value folds in 12 heads at a stage that no target group scores
        # against. It is a summary of the panel, not a term in the score. It is
        # returned for continuity with the single-target path, where the two are
        # the same heads, and for the Pareto activity floor.
        #
        # WHO READS IT: the per-round trajectory CSV column Background_Mean,
        # written from the `results` records and from `peak`; cli/ism_viewer.py
        # (the background bar, and `_compute_metric`, which recomputes a
        # log_gap from target_mean and this value); cli/stream.py (`snap.background`
        # and the same metric recompute); agent.py's Pareto table. Every one of
        # those recomputes is the POOLED gap, so on a multi-stage run it will not
        # equal `score`, which is the soft-min over the per-stage gaps. Read
        # per_target when the per-stage number is what is wanted.
        #
        # Both viewers also hardcode eps=0.01 in that recompute
        # (cli/ism_viewer.py:199, cli/stream.py:748) while ratio_epsilon
        # defaults to 0.1, so the displayed log_gap differs from the score on a
        # single-target run too. stream.py ranks its lead lock on that value.
        # Treat the viewer number as a progress indicator, not as the score.
        background_mean = float(predictions[pooled].mean())
        # target_only ignores the background entirely, so an empty or thin
        # background is not a defect for it and must not raise.
        uses_background = objective_mode in ("log_gap", "simple")

        per_target: Dict[str, Dict[str, Any]] = {}
        gaps: List[float] = []
        for name, idx in target_groups.items():
            t = float(predictions[idx].mean())
            bg_idx = (
                pooled if background_groups is None
                else np.asarray(background_groups[name], dtype=int)
            )
            n_bg = int(np.size(bg_idx))
            if uses_background and n_bg == 0:
                raise ValueError(
                    f"target group {name!r} has ZERO background heads, so its "
                    f"{objective_mode} gap is undefined and would come back as "
                    "an infinity or a NaN. Drop that stage from the request, or "
                    "widen the panel so the stage has off-target heads."
                )
            bg_mean = float(predictions[bg_idx].mean()) if n_bg else float("nan")
            # `guard` is None for a gap that was measured. Anything else names
            # a degenerate denominator (or target) and marks the gap a
            # substitute, not a measurement.
            guard: Optional[str] = None
            if objective_mode == "log_gap":
                gap_value, guard = _log_gap_guarded(
                    t + ratio_epsilon, bg_mean + ratio_epsilon
                )
                gap = float(gap_value)
            elif objective_mode == "simple":
                gap = t - bg_mean
            else:  # target_only
                gap = t
            if guard is None and not np.isfinite(gap):
                # Reachable for `simple` with a non-finite background mean,
                # where there is no log to floor. Substitute the no-measured-
                # specificity value and say so, rather than handing a nan to
                # the soft-min.
                guard = "gap_not_finite"
                gap = 0.0
            entry: Dict[str, Any] = {
                "target_mean": t,
                "gap": gap,
                "background_mean": bg_mean,
                # The SIZE of the denominator, on every group, always. The
                # four bins of the 10-48 hpf request carry 12 / 73 / 90 / 95
                # background heads and MIN_GROUP_BACKGROUND_HEADS is 5, so the
                # thinnest bin clears the floor, raises no flag, and is still
                # free to set the whole score through the soft-min. A gap can
                # therefore only be read together with the count it was
                # measured over. `background_report` puts the count on the
                # group that actually set the score.
                "n_background": n_bg,
                # False whenever `gap` is a substitute. A False here means the
                # number beside it cannot be compared with any other group's.
                "gap_defined": guard is None,
            }
            if uses_background and n_bg < self.MIN_GROUP_BACKGROUND_HEADS:
                entry["background_thin"] = True
            if guard is not None:
                entry["background_degenerate"] = {
                    "reason": guard,
                    "background_mean": bg_mean,
                    "target_mean": t,
                    "n_background": n_bg,
                    "ratio_epsilon": float(ratio_epsilon),
                    "objective_mode": objective_mode,
                    "gap_substituted": gap,
                    "detail": (
                        "the log or ratio this group's gap needs has a "
                        "non-positive or non-finite argument, so the gap is "
                        "NOT a measurement; a finite substitute keeps the "
                        "group inside the soft-min (an infinity would have "
                        "contributed an exactly-zero weight and vanished) but "
                        "the substitute must not be compared with a measured "
                        "gap or reported as this group's specificity"
                    ),
                }
            per_target[name] = entry
            gaps.append(gap)

        # A CALLER THAT KEEPS ONLY ELEMENT [0] NEVER LEARNS THAT A GROUP'S GAP
        # IS A SUBSTITUTE. `score` alone carries no flag; the reason lives in
        # per_target[group]["background_degenerate"]["reason"] and the marker
        # in per_target[group]["gap_defined"]. One caller does exactly that:
        # the start-sequence score in sdk/tools/decima_tools.py:1318-1337 takes
        # [0] of this tuple, so `start_score` in the agent-facing dict can be a
        # floored value with `start_score_error` None beside it. That cannot be
        # closed from here. It was tried as a warnings.warn on this line and
        # reverted: five tests in tests/unit/test_background_positivity_guard.py
        # and tests/unit/test_ratio_epsilon_stage_bias.py wrap this call in
        # warnings.simplefilter("error") to assert the path is silent, and
        # those files belong to another owner. The fix is one hop downstream:
        # decima_tools must keep per_target from this call and put the reason
        # beside start_score.
        score = self.soft_min(np.array(gaps), beta=softmin_beta)
        all_target_idx = sorted({i for g in target_groups.values() for i in g})
        target_mean = float(predictions[all_target_idx].mean())

        return score, target_mean, background_mean, per_target

    @classmethod
    def background_report(
        cls,
        per_target: Dict[str, Dict[str, Any]],
    ) -> Dict[str, Any]:
        """The per-group background denominator, in one block beside the score.

        Every number `_compute_multitarget_objective` returns is a ratio over a
        denominator of a different size. On the batch's four-bin 10-48 hpf
        request those sizes are 12 / 73 / 90 / 95 heads. MIN_GROUP_BACKGROUND_HEADS
        is 5, so 12 clears the floor, sets no flag, and is still free to be the
        group the soft-min follows -- the whole design's score set by the
        thinnest denominator in the panel, with nothing in the output saying so.
        This block says so: `score_set_by` names the group whose gap the
        soft-min tracked and the number of heads that gap was measured over,
        and `score_set_by_thinnest_background` is the one boolean a summary
        cannot report a score without contradicting.

        Reads only `per_target`; computes nothing from the model. Entries
        carrying only "n_background" are accepted, so the head counts can still
        be reported when the peak re-scoring that produces the gaps failed; the
        `score_set_by` keys are then absent rather than guessed.

        Returns:
            heads_per_group: {group: n_background} for every group.
            min_heads / max_heads / thinnest_group / widest_group.
            head_imbalance_ratio: max/min, or None when min is 0.
            thin_groups: groups below MIN_GROUP_BACKGROUND_HEADS.
            degenerate_groups: groups whose gap is a substitute, with the
                reason -- the field that must be shown rather than letting an
                infinity or a nan pass as a score.
            n_degenerate_groups: its length, so a zero is explicit.
            score_set_by: {group, gap, n_background, gap_defined} for the
                smallest gap, which is the one the soft-min follows.
            score_set_by_thinnest_background: True when that group is also the
                thinnest-backed one.
        """
        heads = {k: int(v.get("n_background", 0)) for k, v in per_target.items()}
        degenerate = [
            {"group": k, **v["background_degenerate"]}
            for k, v in per_target.items()
            if v.get("background_degenerate") is not None
        ]
        report: Dict[str, Any] = {
            "heads_per_group": heads,
            "thin_head_floor": cls.MIN_GROUP_BACKGROUND_HEADS,
            "thin_groups": [
                {"group": k, "n_background": n}
                for k, n in heads.items()
                if n < cls.MIN_GROUP_BACKGROUND_HEADS
            ],
            "degenerate_groups": degenerate,
            "n_degenerate_groups": len(degenerate),
        }
        if heads:
            min_heads = min(heads.values())
            max_heads = max(heads.values())
            thinnest = min(heads, key=lambda k: heads[k])
            report["min_heads"] = min_heads
            report["max_heads"] = max_heads
            report["thinnest_group"] = thinnest
            report["widest_group"] = max(heads, key=lambda k: heads[k])
            report["head_imbalance_ratio"] = (
                round(max_heads / min_heads, 3) if min_heads else None
            )
            if all("gap" in v for v in per_target.values()):
                worst = min(per_target, key=lambda k: per_target[k]["gap"])
                report["score_set_by"] = {
                    "group": worst,
                    "gap": per_target[worst]["gap"],
                    "n_background": heads[worst],
                    "gap_defined": bool(per_target[worst].get("gap_defined", True)),
                }
                report["score_set_by_thinnest_background"] = worst == thinnest
        return report

    # ========================================================================
    # Simulated Annealing optimizer
    # ========================================================================

    def optimize_sequence_sa(
        self,
        start_sequence: str,
        target_celltype: str,
        timepoint: Optional[Union[str, List[str]]] = '16hpf',
        cargo_seq: str = '',
        max_iterations: int = 1000,
        mutations_per_step: int = 3,
        proposals_per_step: int = 32,
        objective_mode: str = "log_gap",
        ratio_epsilon: float = DEFAULT_RATIO_EPSILON,
        temp_init: float = 1.0,
        temp_exponent: float = 0.5,
        output_csv: Optional[str] = None,
        verbose: bool = True,
        seed: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Optimize sequence using batched Simulated Annealing.

        Generates `proposals_per_step` mutant proposals per step and scores
        them all in a single batched GPU forward pass. The best proposal is
        then subject to Metropolis-Hastings acceptance. This is ~30-50×
        faster than sequential SA because DanioDecima's per-prediction
        overhead (~50s) is amortized across the batch.

        Effective exploration: max_iterations × proposals_per_step total
        candidates evaluated (default: 1000 × 32 = 32,000 — comparable to
        ISM's 60,000 per 100 rounds).

        Args:
            start_sequence: Starting 200bp element sequence.
            target_celltype: Target cell type.
            timepoint: Developmental timepoint (default: '16hpf').
            cargo_seq: Reporter cargo sequence.
            max_iterations: Number of SA steps (default: 1000).
            mutations_per_step: Bases to mutate per proposal (default: 3).
            proposals_per_step: Proposals to generate and batch-score per
                               step (default: 32). Higher = more exploration
                               per step but more GPU memory.
            objective_mode: 'log_gap', 'simple', or 'hybrid_ratio'.
            ratio_epsilon: Epsilon for log_gap/ratio objectives.
            temp_init: Initial temperature (default: 1.0).
            temp_exponent: Temperature decay exponent (default: 0.5).
            output_csv: Path to save trajectory CSV.
            verbose: Print progress.
            seed: Random seed for reproducibility.

        Returns:
            Dict with best_sequence, best_score, history, num_iterations,
            target_mean, background_mean, optimizer, accept_rate.
        """
        self._load_model()
        rng = np.random.RandomState(seed)

        # Filter cell types
        target_tasks, background_tasks = self.filter_celltypes(
            target_celltype, timepoint
        )
        if len(target_tasks) == 0:
            raise ValueError(f"No tasks found for {target_celltype} at {timepoint}")
        target_indices = target_tasks.index.values
        background_indices = background_tasks.index.values

        _SUPPORTED_OBJECTIVES = {"log_gap", "simple", "hybrid_ratio"}
        if objective_mode not in _SUPPORTED_OBJECTIVES:
            raise ValueError(
                f"SA optimizer supports {_SUPPORTED_OBJECTIVES}, got '{objective_mode}'. "
                "Use optimize_sequence() (ISM) for bent_min_gap and other modes."
            )

        element_length = len(start_sequence)
        bases = np.array(['A', 'T', 'G', 'C'])

        if mutations_per_step > element_length:
            mutations_per_step = element_length

        # Score initial sequence
        current_seq = start_sequence.upper()
        score, t_mean, b_mean = self._compute_objective(
            self.predict_activity(current_seq, cargo_seq),
            target_indices, background_indices,
            objective_mode, ratio_epsilon,
        )

        best_seq = current_seq
        best_score = score
        best_t, best_b = t_mean, b_mean
        accepts = 0
        results = []
        start_time = time.time()

        if verbose:
            print(f"Batched Simulated Annealing optimization:")
            print(f"  Element length: {element_length} bp")
            print(f"  Target: {target_celltype} at {timepoint}")
            print(f"  Objective: {objective_mode} (ε={ratio_epsilon})")
            print(f"  Mutations/step: {mutations_per_step}")
            print(f"  Proposals/step: {proposals_per_step} (batched GPU)")
            print(f"  Temp schedule: {temp_init} / (1 + step^{temp_exponent})")
            print(f"  Max iterations: {max_iterations}")
            print(f"  Total candidates: {max_iterations * proposals_per_step:,}")
            print(f"  Initial score: {score:.4f}")

        for step in range(max_iterations):
            temperature = temp_init / (1.0 + step ** temp_exponent)

            # Generate batch of proposals from current sequence
            proposals = []
            for _ in range(proposals_per_step):
                seq_arr = np.array(list(current_seq))
                positions = rng.choice(element_length, size=mutations_per_step, replace=False)
                for pos in positions:
                    current_base = seq_arr[pos]
                    alternatives = bases[bases != current_base]
                    seq_arr[pos] = rng.choice(alternatives)
                proposals.append(''.join(seq_arr))

            # Batch-score all proposals in one GPU forward pass
            all_preds = self.predict_activity_batch(proposals, cargo_seq,
                                                     batch_size=proposals_per_step)
            # Handle shape: (n_proposals, n_tasks) or (n_tasks,) if single
            if all_preds.ndim == 1:
                all_preds = all_preds.reshape(1, -1)

            # Score each proposal
            prop_scores = []
            prop_metrics = []
            for i in range(len(proposals)):
                s, t, b = self._compute_objective(
                    all_preds[i], target_indices, background_indices,
                    objective_mode, ratio_epsilon,
                )
                prop_scores.append(s)
                prop_metrics.append((t, b))

            # Pick the best proposal from the batch
            best_idx = int(np.argmax(prop_scores))
            prop_score = prop_scores[best_idx]
            prop_t, prop_b = prop_metrics[best_idx]
            proposal = proposals[best_idx]

            # Metropolis-Hastings acceptance on the best proposal
            delta = prop_score - score
            if delta > 0:
                accept = True
            else:
                accept_prob = np.exp(delta / max(temperature, 1e-10))
                accept = rng.random() < accept_prob

            if accept:
                current_seq = proposal
                score = prop_score
                t_mean, b_mean = prop_t, prop_b
                accepts += 1

                if score > best_score:
                    best_seq = current_seq
                    best_score = score
                    best_t, best_b = t_mean, b_mean

            # Record (one row per step, not per proposal)
            results.append({
                'round': step + 1,
                'specificity': score,
                'target_mean': t_mean,
                'background_mean': b_mean,
                'temperature': temperature,
                'accepted': accept,
                'delta': delta,
                'best_score': best_score,
                'n_proposals': proposals_per_step,
                'batch_best_score': prop_score,
                'sequence': current_seq,
                'time_elapsed': time.time() - start_time,
            })

            # Incremental CSV save
            if output_csv and (step % 10 == 0 or step == max_iterations - 1):
                pd.DataFrame(results).to_csv(output_csv, index=False)

            # Progress
            if verbose and (step % 100 == 0 or step < 5):
                accept_rate = accepts / (step + 1)
                elapsed = time.time() - start_time
                rate = (step + 1) / elapsed if elapsed > 0 else 0
                print(f"Step {step+1}: score={score:.4f} best={best_score:.4f} "
                      f"T={temperature:.4f} accept={accept_rate:.0%} "
                      f"({rate:.1f} steps/s)")

        # Append best-ever as final row so downstream CSV readers get the right sequence.
        # SA's random walk can end on a worse state than the global best. ISM doesn't
        # have this problem (greedy => current IS best). Without this, run_experiment.py's
        # score_result() would read the walk's final state, not the actual best.
        results.append({
            'round': len(results) + 1,
            'specificity': best_score,
            'target_mean': best_t,
            'background_mean': best_b,
            'temperature': 0.0,
            'accepted': True,
            'delta': 0.0,
            'best_score': best_score,
            'sequence': best_seq,
            'time_elapsed': time.time() - start_time,
        })

        # Final save
        history_df = pd.DataFrame(results)
        if output_csv:
            history_df.to_csv(output_csv, index=False)
            if verbose:
                print(f"✓ Results saved to {output_csv}")

        accept_rate = accepts / max_iterations
        if verbose:
            print(f"✓ SA complete in {time.time() - start_time:.1f}s")
            print(f"  Best score: {best_score:.4f}")
            print(f"  Accept rate: {accept_rate:.2%}")

        return {
            'best_sequence': best_seq,
            'best_score': best_score,
            'history': history_df,
            'num_iterations': len(results),
            'target_mean': best_t,
            'background_mean': best_b,
            'optimizer': 'simulated_annealing',
            'accept_rate': accept_rate,
            'objective_mode': objective_mode,
            'ratio_epsilon': ratio_epsilon,
        }

    # ========================================================================
    # Stochastic Hill Climbing optimizer
    # ========================================================================

    def optimize_sequence_stochastic(
        self,
        start_sequence: str,
        target_celltype: str,
        timepoint: Optional[Union[str, List[str]]] = '16hpf',
        cargo_seq: str = '',
        max_iterations: int = 1000,
        mutation_rate: float = 0.01,
        proposals_per_step: int = 32,
        objective_mode: str = "log_gap",
        ratio_epsilon: float = DEFAULT_RATIO_EPSILON,
        output_csv: Optional[str] = None,
        verbose: bool = True,
        seed: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Optimize sequence using batched Stochastic Hill Climbing.

        Generates `proposals_per_step` mutants per step (each with per-base
        mutation probability `mutation_rate`), batch-scores them on GPU, and
        accepts the best if it improves on the current score.

        Args:
            start_sequence: Starting 200bp element sequence.
            target_celltype: Target cell type.
            timepoint: Developmental timepoint.
            cargo_seq: Reporter cargo sequence.
            max_iterations: Number of steps (default: 1000).
            mutation_rate: Per-base mutation probability (default: 0.01).
            proposals_per_step: Proposals to batch-score per step (default: 32).
            objective_mode: 'log_gap', 'simple', or 'hybrid_ratio'.
            ratio_epsilon: Epsilon for log_gap/ratio objectives.
            output_csv: Path to save trajectory CSV.
            verbose: Print progress.
            seed: Random seed.

        Returns:
            Dict with best_sequence, best_score, history, num_iterations,
            target_mean, background_mean, optimizer, improvement_rate.
        """
        self._load_model()
        rng = np.random.RandomState(seed)

        target_tasks, background_tasks = self.filter_celltypes(
            target_celltype, timepoint
        )
        if len(target_tasks) == 0:
            raise ValueError(f"No tasks found for {target_celltype} at {timepoint}")
        target_indices = target_tasks.index.values
        background_indices = background_tasks.index.values

        _SUPPORTED_OBJECTIVES = {"log_gap", "simple", "hybrid_ratio"}
        if objective_mode not in _SUPPORTED_OBJECTIVES:
            raise ValueError(
                f"Stochastic HC supports {_SUPPORTED_OBJECTIVES}, got '{objective_mode}'. "
                "Use optimize_sequence() (ISM) for bent_min_gap and other modes."
            )

        element_length = len(start_sequence)
        bases = np.array(['A', 'T', 'G', 'C'])

        current_seq = start_sequence.upper()
        score, t_mean, b_mean = self._compute_objective(
            self.predict_activity(current_seq, cargo_seq),
            target_indices, background_indices,
            objective_mode, ratio_epsilon,
        )

        best_seq = current_seq
        best_score = score
        best_t, best_b = t_mean, b_mean
        improvements = 0
        results = []
        start_time = time.time()

        if verbose:
            print(f"Batched Stochastic Hill Climbing optimization:")
            print(f"  Element length: {element_length} bp")
            print(f"  Target: {target_celltype} at {timepoint}")
            print(f"  Objective: {objective_mode} (ε={ratio_epsilon})")
            print(f"  Mutation rate: {mutation_rate} (~{mutation_rate * element_length:.1f} bases/proposal)")
            print(f"  Proposals/step: {proposals_per_step} (batched GPU)")
            print(f"  Max iterations: {max_iterations}")
            print(f"  Total candidates: {max_iterations * proposals_per_step:,}")
            print(f"  Initial score: {score:.4f}")

        for step in range(max_iterations):
            # Generate batch of proposals
            proposals = []
            mutation_counts = []
            for _ in range(proposals_per_step):
                seq_arr = np.array(list(current_seq))
                mask = rng.random(element_length) < mutation_rate
                if not mask.any():
                    mask[rng.randint(element_length)] = True
                n_mut = mask.sum()
                for pos in np.where(mask)[0]:
                    alternatives = bases[bases != seq_arr[pos]]
                    seq_arr[pos] = rng.choice(alternatives)
                proposals.append(''.join(seq_arr))
                mutation_counts.append(int(n_mut))

            # Batch-score all proposals
            all_preds = self.predict_activity_batch(proposals, cargo_seq,
                                                     batch_size=proposals_per_step)
            if all_preds.ndim == 1:
                all_preds = all_preds.reshape(1, -1)

            # Score each and find the best improving proposal
            best_prop_score = score  # must beat current to accept
            best_prop_idx = -1
            best_prop_t, best_prop_b = t_mean, b_mean
            for i in range(len(proposals)):
                s, t, b = self._compute_objective(
                    all_preds[i], target_indices, background_indices,
                    objective_mode, ratio_epsilon,
                )
                if s > best_prop_score:
                    best_prop_score = s
                    best_prop_idx = i
                    best_prop_t, best_prop_b = t, b

            # Accept best if it improves
            improved = best_prop_idx >= 0
            n_mutations = mutation_counts[best_prop_idx] if improved else 0
            if improved:
                current_seq = proposals[best_prop_idx]
                score = best_prop_score
                t_mean, b_mean = best_prop_t, best_prop_b
                improvements += 1

                if score > best_score:
                    best_seq = current_seq
                    best_score = score
                    best_t, best_b = t_mean, b_mean

            results.append({
                'round': step + 1,
                'specificity': score,
                'target_mean': t_mean,
                'background_mean': b_mean,
                'n_mutations': n_mutations,
                'n_proposals': proposals_per_step,
                'improved': improved,
                'best_score': best_score,
                'sequence': current_seq,
                'time_elapsed': time.time() - start_time,
            })

            if output_csv and (step % 10 == 0 or step == max_iterations - 1):
                pd.DataFrame(results).to_csv(output_csv, index=False)

            if verbose and (step % 100 == 0 or step < 5):
                imp_rate = improvements / (step + 1)
                elapsed = time.time() - start_time
                rate = (step + 1) / elapsed if elapsed > 0 else 0
                print(f"Step {step+1}: score={score:.4f} best={best_score:.4f} "
                      f"imp_rate={imp_rate:.0%} ({rate:.1f} steps/s)")

        # Final save
        history_df = pd.DataFrame(results)
        if output_csv:
            history_df.to_csv(output_csv, index=False)
            if verbose:
                print(f"✓ Results saved to {output_csv}")

        improvement_rate = improvements / max_iterations
        if verbose:
            print(f"✓ Stochastic HC complete in {time.time() - start_time:.1f}s")
            print(f"  Best score: {best_score:.4f}")
            print(f"  Improvement rate: {improvement_rate:.2%}")

        return {
            'best_sequence': best_seq,
            'best_score': best_score,
            'history': history_df,
            'num_iterations': len(results),
            'target_mean': best_t,
            'background_mean': best_b,
            'optimizer': 'stochastic_hill_climbing',
            'improvement_rate': improvement_rate,
            'objective_mode': objective_mode,
            'ratio_epsilon': ratio_epsilon,
        }

    # ========================================================================
    # Evolutionary optimization (AdaLead)
    # ========================================================================

    def optimize_sequence_adalead(
        self,
        start_sequence,
        target_celltype: str,
        timepoint: Optional[Union[str, List[str]]] = '16hpf',
        cargo_seq: str = '',
        n_population: int = 20,
        n_generations: int = 30,
        mutations_per_offspring: int = 3,
        recombination_rate: float = 0.1,
        top_k: int = 10,
        kappa: Optional[float] = 0.05,
        rollout: bool = True,
        max_rollout_depth: int = 20,
        max_oracle_calls: Optional[int] = None,
        objective_mode: str = "log_gap",
        ratio_epsilon: float = DEFAULT_RATIO_EPSILON,
        output_csv: Optional[str] = None,
        verbose: bool = True,
        seed: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Optimize sequence using AdaLead evolutionary search.

        Implements Algorithm 1 of Sinai et al. Each generation:
          1. Select the parent set adaptively: every sequence scoring within
             ``kappa`` of the current best, so the pool SIZE tracks the score
             distribution. This relative threshold is the "Ada" in AdaLead.
          2. Seed one child per population slot: pick a parent, optionally
             single-point-recombine with a second, then mutate.
          3. **Greedy rollout.** Keep extending each child while the model says it
             improved on its own previous score. All lineages advance in lockstep,
             so each rollout depth costs one batched forward pass. Oracle calls per
             generation are therefore data dependent, not fixed.
          4. Keep the best N from the population plus everything the rollout saw
             (elitist).

        Oracle-call count is data dependent because of step 3. Use
        ``max_oracle_calls`` to cap it exactly for a budget-matched comparison; the
        loop stops mid-generation when the next batch would exceed it, and the
        returned dict reports ``oracle_calls``.

        Based on: Sinai et al. "AdaLead: A simple and robust adaptive greedy
        search algorithm for sequence design." arXiv:2010.02141 (2020).
        Adapted for DanioDecima's batched prediction API.

        Deviation from the paper that remains: mutation applies a fixed count of
        ``mutations_per_offspring`` distinct positions rather than an independent
        per-position rate mu, so the realised edit count is constant instead of
        Binomial(L, mu). Labelled minor in
        docs/reviews/optimizer-implementation-audit-2026-08-11.md section 6b.

        History: before 2026-08-12 neither the rollout nor the adaptive threshold
        existed, which left an elitist (mu+lambda) genetic algorithm carrying
        AdaLead's name. Pass ``kappa=None, rollout=False`` to reproduce that
        earlier behaviour.

        Args:
            start_sequence: Starting sequence(s). Either a single 200bp string, or a
                list of strings to use directly as the initial population (e.g., ISM
                final sequences from multiple seeds). When a list is provided, sequences
                are used as-is; if len(list) < n_population, the gap is filled by
                mutating copies of the provided sequences.
            target_celltype: Target cell type.
            timepoint: Developmental timepoint (default: '16hpf').
            cargo_seq: Reporter cargo sequence.
            n_population: Population size (default: 20).
            n_generations: Number of generations (default: 30).
            mutations_per_offspring: Random base changes per offspring (default: 3).
            recombination_rate: Probability of crossover per offspring (default: 0.1).
            top_k: Fixed parent-pool size, used ONLY when kappa is None (default: 10).
            kappa: Adaptive parent threshold from the paper — parents are every
                sequence scoring >= best - kappa*|best|, which equals (1-kappa)*best
                for positive scores and stays well defined for negative ones
                (log_gap can be negative early). Paper default 0.05. None restores
                the pre-2026-08-12 fixed top_k selection.
            rollout: Run the paper's greedy rollout (default: True). False restores
                the pre-2026-08-12 single-mutant-per-parent behaviour.
            max_rollout_depth: Safety bound on rollout length (default: 20).
            max_oracle_calls: Hard cap on total forward passes, for budget-matched
                comparisons. None means no cap.
            objective_mode: 'log_gap', 'simple', or 'hybrid_ratio'.
            ratio_epsilon: Epsilon for log_gap/ratio objectives.
            output_csv: Path to save per-generation trajectory CSV.
            verbose: Print progress.
            seed: Random seed for reproducibility.

        Returns:
            Dict with best_sequence, best_score, history, num_generations,
            target_mean, background_mean, optimizer.
        """
        self._load_model()
        rng = np.random.RandomState(seed)

        target_tasks, background_tasks = self.filter_celltypes(
            target_celltype, timepoint
        )
        if len(target_tasks) == 0:
            raise ValueError(f"No tasks found for {target_celltype} at {timepoint}")
        target_indices = target_tasks.index.values
        background_indices = background_tasks.index.values

        _SUPPORTED_OBJECTIVES = {"log_gap", "simple", "hybrid_ratio"}
        if objective_mode not in _SUPPORTED_OBJECTIVES:
            raise ValueError(
                f"AdaLead supports {_SUPPORTED_OBJECTIVES}, got '{objective_mode}'."
            )

        bases = np.array(['A', 'T', 'G', 'C'])
        top_k = min(top_k, n_population)

        # ── Initialize population ─────────────────────────────────────────
        if isinstance(start_sequence, list):
            # Multi-seed warm start: use provided sequences directly as initial population.
            # This is the two-step ISM→AdaLead strategy: ISM final sequences seed the
            # population so AdaLead can recombine good motifs across different evolutionary
            # trajectories rather than starting cold.
            seed_seqs = [s.upper() for s in start_sequence]
            element_length = len(seed_seqs[0])
            if verbose:
                print(f"AdaLead warm-start: {len(seed_seqs)} seed sequences provided "
                      f"(n_population={n_population})")
            population = list(seed_seqs)
            # Pad to n_population by mutating copies of the provided seeds
            while len(population) < n_population:
                parent = seed_seqs[rng.randint(0, len(seed_seqs))]
                seq_arr = np.array(list(parent))
                positions = rng.choice(element_length, size=mutations_per_offspring,
                                       replace=False)
                for pos in positions:
                    alternatives = bases[bases != seq_arr[pos]]
                    seq_arr[pos] = rng.choice(alternatives)
                population.append(''.join(seq_arr))
        else:
            # Single seed: start sequence + n_population-1 random mutants of it
            element_length = len(start_sequence)
            population = [start_sequence.upper()]
            for _ in range(n_population - 1):
                seq_arr = np.array(list(start_sequence.upper()))
                positions = rng.choice(element_length, size=mutations_per_offspring,
                                       replace=False)
                for pos in positions:
                    alternatives = bases[bases != seq_arr[pos]]
                    seq_arr[pos] = rng.choice(alternatives)
                population.append(''.join(seq_arr))

        # Score initial population — cap batch_size to avoid OOM with large populations
        _score_batch_size = min(n_population, 8)
        init_preds = self.predict_activity_batch(population, cargo_seq,
                                                  batch_size=_score_batch_size)
        if init_preds.ndim == 1:
            init_preds = init_preds.reshape(1, -1)

        pop_scores = []
        pop_t, pop_b = [], []
        for i in range(n_population):
            s, t, b = self._compute_objective(
                init_preds[i], target_indices, background_indices,
                objective_mode, ratio_epsilon,
            )
            pop_scores.append(s)
            pop_t.append(t)
            pop_b.append(b)

        best_idx = int(np.argmax(pop_scores))
        best_seq = population[best_idx]
        best_score = pop_scores[best_idx]
        best_t, best_b = pop_t[best_idx], pop_b[best_idx]

        results = []
        start_time = time.time()

        if verbose:
            print(f"AdaLead evolutionary optimization:")
            print(f"  Element length: {element_length} bp")
            print(f"  Target: {target_celltype} at {timepoint}")
            print(f"  Objective: {objective_mode} (ε={ratio_epsilon})")
            print(f"  Population: {n_population}, Generations: {n_generations}")
            print(f"  Mutations/offspring: {mutations_per_offspring}, "
                  f"Recomb rate: {recombination_rate}, Top-k: {top_k}")
            print(f"  Total candidates: {n_population * n_generations:,}")
            print(f"  Initial best: {best_score:.4f}")

        def _mutate(seq_list):
            """Change `mutations_per_offspring` distinct positions to other bases."""
            child = list(seq_list)
            positions = rng.choice(element_length, size=mutations_per_offspring,
                                   replace=False)
            for pos in positions:
                child[pos] = rng.choice(bases[bases != child[pos]])
            return child

        def _score_many(seqs):
            """Batch-score sequences; returns (scores, targets, backgrounds)."""
            preds = self.predict_activity_batch(seqs, cargo_seq,
                                                batch_size=_score_batch_size)
            if preds.ndim == 1:
                preds = preds.reshape(1, -1)
            out_s, out_t, out_b = [], [], []
            for i in range(len(seqs)):
                s, t, b = self._compute_objective(
                    preds[i], target_indices, background_indices,
                    objective_mode, ratio_epsilon,
                )
                out_s.append(s)
                out_t.append(t)
                out_b.append(b)
            return out_s, out_t, out_b

        oracle_calls = n_population          # the initial population scoring above
        budget_exhausted = False

        # ── Evolutionary loop ─────────────────────────────────────────────
        for gen in range(n_generations):
            if budget_exhausted:
                break

            # ── Parent selection ──────────────────────────────────────────
            # Paper (Algorithm 1): the parent set is every sequence within kappa of
            # the current best, so its SIZE adapts to the score distribution. That
            # relative threshold is the "Ada" in AdaLead. kappa=None restores the
            # earlier fixed top_k behaviour.
            if kappa is None:
                ranked_idx = np.argsort(pop_scores)[::-1]
                parents = [population[i] for i in ranked_idx[:top_k]]
            else:
                best_now = max(pop_scores)
                # (1 - kappa) * best for positive scores, written sign-safely
                # because log_gap can be negative early on.
                threshold = best_now - kappa * abs(best_now)
                parents = [s for s, sc in zip(population, pop_scores)
                           if sc >= threshold]
                if not parents:                     # degenerate (e.g. NaN) — fall back
                    parents = [population[int(np.argmax(pop_scores))]]

            # ── Seed one child per population slot: recombine, then mutate ──
            seeds, seed_parent_score = [], []
            parent_score_of = dict(zip(population, pop_scores))
            for _ in range(n_population):
                pick = str(rng.choice(parents))
                child = list(pick)
                if (recombination_rate > 0 and len(parents) > 1
                        and rng.random() < recombination_rate):
                    other = list(str(rng.choice(parents)))
                    xover_pt = rng.randint(1, element_length)
                    child = child[:xover_pt] + other[xover_pt:]
                seeds.append(_mutate(child))
                seed_parent_score.append(parent_score_of.get(pick, max(pop_scores)))

            # ── Greedy rollout ────────────────────────────────────────────
            # Paper: keep extending a child while the MODEL says it improved on the
            # previous step, so the number of oracle calls per generation is data
            # dependent. All lineages advance in lockstep so each depth is one
            # batched forward pass.
            gen_seqs, gen_scores, gen_t, gen_b = [], [], [], []
            alive = list(zip([''.join(s) for s in seeds], seed_parent_score))
            depth = 0
            while alive:
                seqs = [s for s, _ in alive]
                if max_oracle_calls is not None and oracle_calls + len(seqs) > max_oracle_calls:
                    budget_exhausted = True
                    break
                s_list, t_list, b_list = _score_many(seqs)
                oracle_calls += len(seqs)
                gen_seqs.extend(seqs)
                gen_scores.extend(s_list)
                gen_t.extend(t_list)
                gen_b.extend(b_list)

                depth += 1
                if not rollout or depth >= max_rollout_depth:
                    break
                # a lineage survives only while it beats its own previous score
                nxt = []
                for (seq, prev), sc in zip(alive, s_list):
                    if sc > prev:
                        nxt.append((''.join(_mutate(list(seq))), sc))
                alive = nxt

            if not gen_seqs:                        # budget ran out before any scoring
                break

            # Elitist selection over the population plus everything the rollout saw
            combined_seqs = population + gen_seqs
            combined_scores = pop_scores + gen_scores
            combined_t = pop_t + gen_t
            combined_b = pop_b + gen_b
            top_idx = np.argsort(combined_scores)[::-1][:n_population]
            population = [combined_seqs[i] for i in top_idx]
            pop_scores = [combined_scores[i] for i in top_idx]
            pop_t = [combined_t[i] for i in top_idx]
            pop_b = [combined_b[i] for i in top_idx]

            # Track global best
            gen_best_idx = int(np.argmax(pop_scores))
            gen_best_score = pop_scores[gen_best_idx]
            gen_best_t = pop_t[gen_best_idx]
            gen_best_b = pop_b[gen_best_idx]

            if gen_best_score > best_score:
                best_seq = population[gen_best_idx]
                best_score = gen_best_score
                best_t, best_b = gen_best_t, gen_best_b

            elapsed = time.time() - start_time
            results.append({
                'round': gen + 1,
                'specificity': gen_best_score,
                'target_mean': gen_best_t,
                'background_mean': gen_best_b,
                'pop_mean_score': float(np.mean(pop_scores)),
                'pop_diversity': len(set(population)),
                'oracle_calls': oracle_calls,
                'n_scored_this_gen': len(gen_seqs),
                'n_parents': len(parents),
                'rollout_depth': depth,
                'best_score': best_score,
                'sequence': population[gen_best_idx],
                'time_elapsed': elapsed,
                'converged': False,
            })

            if output_csv:
                pd.DataFrame(results).to_csv(output_csv, index=False)

            if verbose:
                print(f"Gen {gen+1:3d}: best={gen_best_score:.4f} "
                      f"pop_mean={np.mean(pop_scores):.4f} "
                      f"diversity={len(set(population))}/{n_population} "
                      f"({elapsed:.0f}s)")

        history_df = pd.DataFrame(results)
        if output_csv:
            history_df.to_csv(output_csv, index=False)
            if verbose:
                print(f"✓ Results saved to {output_csv}")

        if verbose:
            print(f"✓ AdaLead complete in {time.time() - start_time:.1f}s")
            print(f"  Best score: {best_score:.4f} (T={best_t:.4f}, B={best_b:.4f})")

        return {
            'best_sequence': best_seq,
            'best_score': best_score,
            'history': history_df,
            'num_generations': len(results),
            'target_mean': best_t,
            'background_mean': best_b,
            'optimizer': 'adalead',
            'oracle_calls': oracle_calls,
            'kappa': kappa,
            'rollout': rollout,
            'objective_mode': objective_mode,
            'ratio_epsilon': ratio_epsilon,
        }

    # ========================================================================
    # Gradient-based optimization (FastSeqProp)
    # ========================================================================

    def _precompute_background(
        self,
        cargo_seq: str = '',
        minimal_promoter_seq: str = '',
        element_length: int = 0,
    ):
        """
        Precompute and cache the frozen (non-differentiable) parts of the input.

        The genomic background on either side of the insert, and the fixed
        ``minimal_promoter_seq + cargo_seq`` tail that follows the element, are
        one-hot encoded once and reused across every gradient step. The placement
        comes from ``scaffold_layout``, i.e. from ``assemble_scaffolded_window``,
        which is the same function the scoring path uses.

        The cache key includes the minimal promoter and the element length,
        because both move the insert: a promoter-anchored construct starts at
        ``tss_offset - len(element + minP)``, not at ``tss_offset``.

        Args:
            cargo_seq: Transcript body placed downstream of the +1.
            minimal_promoter_seq: Minimal promoter. '' selects legacy placement.
            element_length: Length of the mutable element, in bp.
        """
        key = (cargo_seq, minimal_promoter_seq, int(element_length))
        if getattr(self, '_bg_key', None) == key:
            return  # Already cached for this scaffold + element length

        from grelu.sequence.format import strings_to_one_hot

        element_start, frozen_tail, mask = scaffold_layout(
            element_length, minimal_promoter_seq, cargo_seq,
            self.tss_offset, self.window_size,
        )

        # One-hot encode the full genomic background
        # strings_to_one_hot returns (4, L) without batch axis
        bg_onehot = strings_to_one_hot(
            self._get_full_sequence(), add_batch_axis=False
        ).float().to(self.device)

        # Left context (upstream of the element) and right context (downstream of
        # the frozen tail). The element itself is the only differentiable block.
        tail_end = element_start + element_length + len(frozen_tail)
        self._bg_left = bg_onehot[:, :element_start].detach()
        self._bg_right = bg_onehot[:, tail_end:].detach()

        # minP + cargo, one-hot encoded once and frozen.
        if frozen_tail:
            self._bg_tail = strings_to_one_hot(
                frozen_tail, add_batch_axis=False
            ).float().to(self.device).detach()
        else:
            self._bg_tail = None

        self._bg_mask = mask
        self._bg_element_start = element_start
        self._bg_key = key

    def _build_gradient_input(
        self,
        soft_element: torch.Tensor,
        cargo_seq: str = '',
        minimal_promoter_seq: Optional[str] = None,
    ) -> torch.Tensor:
        """
        Build the full model input with the element region differentiable.

        Scaffold-aware. With a non-empty minimal promoter the construct is
        promoter-anchored: ``element + minP`` ends at the +1 and the cargo starts
        at it. With an empty one it is the legacy element-at-TSS layout. Both come
        from ``scaffold_layout`` / ``assemble_scaffolded_window``, so the tensor
        built here decodes to the exact string ``predict_activity`` scores. Before
        this was wired the gradient path always used legacy placement, so on the
        real reporter FastSeqProp optimized one construct and was scored on
        another, 129 bp away.

        Concatenates ``[bg_left | soft_element | minP+cargo | bg_right]`` along the
        position dimension, then appends the insert mask channel.

        Args:
            soft_element: (batch, 4, element_length) - soft one-hot from STE
            cargo_seq: Cargo sequence string
            minimal_promoter_seq: Minimal promoter. ``None`` reads the instance
                scaffold, matching what ``predict_activity`` does.

        Returns:
            (batch, 5, window_size) - ready for model.forward()
        """
        mp_seq = (
            self.minimal_promoter_seq if minimal_promoter_seq is None
            else minimal_promoter_seq
        ) or ''
        batch_size = soft_element.shape[0]
        elem_len = soft_element.shape[2]
        self._precompute_background(cargo_seq, mp_seq, elem_len)

        # Build the window: frozen left | differentiable element | frozen tail |
        # frozen right.
        parts = [self._bg_left.unsqueeze(0).expand(batch_size, -1, -1), soft_element]
        if self._bg_tail is not None:
            parts.append(self._bg_tail.unsqueeze(0).expand(batch_size, -1, -1))
        parts.append(self._bg_right.unsqueeze(0).expand(batch_size, -1, -1))

        seq_tensor = torch.cat(parts, dim=2)  # (batch, 4, L)

        # scaffold_layout already refuses a construct that does not fit, so a
        # length mismatch here means the pieces were assembled wrongly. The old
        # code silently trimmed or zero-padded, which turned an overflowing
        # construct into a plausible-looking wrong input.
        if seq_tensor.shape[2] != self.window_size:
            raise AssertionError(
                f"assembled gradient input is {seq_tensor.shape[2]} bp, expected "
                f"{self.window_size}"
            )

        # Insert mask, taken from the same placement as the sequence.
        mask = torch.as_tensor(
            self._bg_mask, device=soft_element.device, dtype=soft_element.dtype
        ).reshape(1, 1, self.window_size).expand(batch_size, -1, -1)

        # Concatenate sequence + mask → (batch, 5, window_size)
        full_input = torch.cat([seq_tensor, mask], dim=1)

        return full_input

    def _compute_gradient_objective(
        self,
        predictions: torch.Tensor,
        target_indices: np.ndarray,
        background_indices: np.ndarray,
        mode: str,
        **kwargs,
    ) -> torch.Tensor:
        """
        Compute differentiable objective (returns loss to MINIMIZE).

        Args:
            predictions: (n_tasks,) tensor of predicted activities
            target_indices: Indices of target celltype tasks
            background_indices: Indices of background celltype tasks
            mode: Objective function mode ('simple', 'log_gap', 'min_gap')
            **kwargs: Objective-specific parameters

        Returns:
            Scalar loss tensor (minimize this)
        """
        target_preds = predictions[target_indices]
        bg_preds = predictions[background_indices]
        target_mean = target_preds.mean()
        bg_mean = bg_preds.mean()

        if mode == "simple":
            # Maximize target - background → minimize -(target - background)
            return -(target_mean - bg_mean)

        elif mode == "log_gap":
            eps = kwargs.get('ratio_epsilon', DEFAULT_RATIO_EPSILON_GRADIENT)
            # log(target + eps) - log(bg + eps), maximize → minimize negative.
            #
            # torch.log answers a non-positive argument with -inf or nan and
            # emits NO warning of any kind, so this was the quietest of the
            # four sites. Decima heads are unconstrained reals: a mean of -0.30
            # at eps=0.01 gives log(-0.29) = nan, and with a grad-carrying
            # model backward() writes that nan into the logits, after which
            # argmax decodes an all-A sequence for the rest of the run.
            #
            # clamp_min puts the argument back in the log's domain and is the
            # identity on an argument that was already above the floor, so a
            # healthy step is bit-for-bit the step it was. It does NOT rescue a
            # nan (clamp propagates nan), which is why the finiteness check
            # comes first and raises: a non-finite prediction is a model
            # failure, and no floor can repair it.
            t_arg = target_mean + eps
            b_arg = bg_mean + eps
            if not (bool(torch.isfinite(t_arg)) and bool(torch.isfinite(b_arg))):
                raise ValueError(
                    "log_gap received a non-finite prediction mean "
                    f"(target {float(target_mean)!r}, background "
                    f"{float(bg_mean)!r}): the model output is not usable, so "
                    "the loss would be nan and backward() would write that nan "
                    "into the sequence logits. Fix the checkpoint or the input "
                    "window rather than letting the run continue."
                )
            floor = LOG_ARGUMENT_FLOOR
            return -(
                torch.log(t_arg.clamp_min(floor))
                - torch.log(b_arg.clamp_min(floor))
            )

        elif mode == "min_gap":
            top_k = kwargs.get('min_gap_top_k', 3)
            lam = kwargs.get('lambda_offtarget', 1.0)
            # Top-K worst off-targets (differentiable via topk)
            k = min(top_k, len(bg_preds))
            bg_worst = bg_preds.topk(k).values.mean()
            return -(target_mean - lam * bg_worst)

        else:
            raise ValueError(
                f"Unsupported gradient objective mode: {mode}. "
                f"Supported: simple, log_gap, min_gap"
            )

    def optimize_sequence_gradient(
        self,
        start_sequence: str,
        target_celltype: str,
        timepoint: Optional[Union[str, List[str]]] = '16hpf',
        cargo_seq: str = '',
        max_iterations: int = 500,
        learning_rate: float = 0.01,
        objective_mode: str = "log_gap",
        # FastSeqProp-specific params
        temperature: float = 1.0,
        temperature_anneal: float = 0.995,
        logit_normalization: bool = True,
        entropy_weight: float = 0.01,
        use_gumbel: bool = False,
        batch_size: int = 1,
        eval_every: int = 10,
        early_stopping_patience: int = 50,
        # Shared params
        output_csv: Optional[str] = None,
        verbose: bool = True,
        # Objective kwargs
        ratio_epsilon: float = DEFAULT_RATIO_EPSILON_GRADIENT,
        min_gap_top_k: int = 3,
        lambda_offtarget: float = 1.0,
    ) -> Dict[str, Any]:
        """
        Optimize sequence using FastSeqProp gradient-based optimization.

        Uses straight-through gradient estimation on a soft sequence
        representation, requiring only 1 forward + 1 backward pass per step
        (vs. ISM's O(3L) forward passes per iteration).

        Only the ~200bp element region is parameterized; the 524kb genomic
        background is frozen.

        Args:
            start_sequence: Starting element sequence (e.g., 200bp)
            target_celltype: Target cell type name (e.g., 'midbrain hindbrain boundary')
            timepoint: Developmental timepoint (e.g., '16hpf')
            cargo_seq: Cargo sequence (e.g., EBFP)
            max_iterations: Maximum optimization steps
            learning_rate: Adam learning rate
            objective_mode: Objective function ('simple', 'log_gap', 'min_gap')
            temperature: Initial softmax temperature
            temperature_anneal: Multiply temperature by this each step
            logit_normalization: Per-position centering/scaling of logits
            entropy_weight: Regularization weight encouraging sequence diversity
            use_gumbel: Use Gumbel-softmax instead of deterministic STE.
                Adds stochastic noise to gradient estimation, enabling
                exploration of multiple sequence variants per step.
            batch_size: Number of parallel samples (currently unused, reserved)
            eval_every: Steps between hard-sequence evaluations
            early_stopping_patience: Stop if no improvement for this many evals
            output_csv: Path to save trajectory CSV
            verbose: Print progress
            ratio_epsilon: Epsilon for log_gap objective
            min_gap_top_k: K for min_gap objective
            lambda_offtarget: Off-target penalty weight for min_gap

        Returns:
            Dict with:
                - best_sequence: Best optimized element sequence
                - best_score: Best specificity score (from hard eval)
                - best_step: Step at which best was found
                - final_sequence: Sequence at last step
                - history: DataFrame with per-eval-step metrics
                - num_iterations: Total steps run
                - target_mean: Target activity at best step
                - background_mean: Background activity at best step
                - objective_mode: Objective used
                - method: 'fastseqprop' or 'fastseqprop_gumbel'
                - wall_time: Total wall clock time (seconds)
        """
        self._load_model()

        from grelu.sequence.format import strings_to_one_hot

        # Get task filters
        target_tasks, background_tasks = self.filter_celltypes(
            target_celltype, timepoint
        )

        if len(target_tasks) == 0:
            raise ValueError(
                f"No tasks found for {target_celltype} at {timepoint}"
            )

        target_indices = target_tasks.index.values
        background_indices = background_tasks.index.values

        element_length = len(start_sequence)

        # 1. Initialize element logits from start_sequence
        element_onehot = strings_to_one_hot(
            start_sequence, add_batch_axis=False
        ).float().to(self.device)  # (4, L)

        # Scale up for peaked initialization (softmax(5*onehot) ≈ 0.99 at correct base)
        logits = torch.nn.Parameter(element_onehot.clone() * 5.0)

        # 2. Precompute genomic background (fixed, detached). Same scaffold the
        # hard evaluation below scores under: predict_activity reads
        # self.minimal_promoter_seq, and so does _build_gradient_input.
        self._precompute_background(
            cargo_seq, self.minimal_promoter_seq or '', element_length
        )

        # 3. Freeze the model's params. Gradients flow to `logits` regardless of
        # mode, so the oracle stays in eval() throughout.
        #
        # This previously called self.model.train(), on the reasoning that train
        # mode made "batch norm / dropout behave consistently". That is inverted.
        # Train mode activates dropout and makes BatchNorm use batch statistics
        # while MUTATING running_mean / running_var -- buffers, which
        # requires_grad=False does not protect. Two measured consequences:
        #   - absolute activity inflated ~95% (T 0.082716 -> 0.161456 on a control).
        #     That cancels in log_gap only when T and B move together, and it did
        #     NOT cancel on this optimizer's own output: FSP-STE's log_gap was
        #     0.535 as recorded and 0.861 when re-measured in eval mode.
        #   - eval-mode log_gap drifted -0.020359 after 40 train-mode forwards, and
        #     cumulatively. The periodic hard evaluation below runs INSIDE that
        #     window, so `best_result` was a max over ~50 evaluations of a moving
        #     target, and the drifted buffers outlived the call.
        # See docs/reviews/optimizer-implementation-audit-2026-08-11.md section F1b.
        _caller_was_training = self.model.training
        self.model.eval()
        for param in self.model.parameters():
            param.requires_grad = False

        optimizer = torch.optim.Adam([logits], lr=learning_rate)

        # Objective kwargs to pass through
        obj_kwargs = {
            'ratio_epsilon': ratio_epsilon,
            'min_gap_top_k': min_gap_top_k,
            'lambda_offtarget': lambda_offtarget,
        }

        # Tracking
        results = []
        # score -inf and the start sequence mean "nothing has beaten the input
        # yet". The two means are NOT zeros: 0.0 there was reported as
        # target_mean / background_mean of a completed run whenever every hard
        # eval was degenerate, which is a fabricated measurement. They are
        # filled from the first hard eval below and only replaced by an
        # accepted one.
        best_result = {
            'score': float('-inf'),
            'sequence': start_sequence,
            'step': 0,
            'target_mean': None,
            'background_mean': None,
        }
        no_improvement_count = 0
        current_temp = temperature
        start_time = time.time()

        if verbose:
            print(f"Starting FastSeqProp optimization:")
            print(f"  Element length: {element_length} bp")
            print(f"  Target: {target_celltype} at {timepoint}")
            print(f"  Objective: {objective_mode}")
            print(f"  Max iterations: {max_iterations}")
            print(f"  Learning rate: {learning_rate}")
            print(f"  Temperature: {temperature} (anneal={temperature_anneal})")
            print(f"  Logit normalization: {logit_normalization}")
            print(f"  Entropy weight: {entropy_weight}")
            print(f"  Gumbel-softmax: {use_gumbel}")
            print(f"  Eval every: {eval_every} steps")

        try:
            for step in range(max_iterations):
                optimizer.zero_grad()

                # --- Logit normalization (FastSeqProp key innovation) ---
                if logit_normalization:
                    # Per-position centering and scaling across the 4 bases
                    normed = (logits - logits.mean(dim=0, keepdim=True)) / (
                        logits.std(dim=0, keepdim=True) + 1e-8
                    )
                else:
                    normed = logits

                # --- Sequence sampling ---
                soft = torch.softmax(normed / current_temp, dim=0)  # (4, L) for entropy

                if use_gumbel:
                    # Gumbel-softmax: stochastic sampling with STE gradients
                    element_ste = F.gumbel_softmax(normed, tau=current_temp, hard=True, dim=0)
                else:
                    # Deterministic STE (original FastSeqProp)
                    hard = F.one_hot(soft.argmax(dim=0), 4).T.float()  # (4, L) discrete
                    element_ste = hard.detach() + soft - soft.detach()  # STE trick

                # --- Build full 524kb input ---
                full_input = self._build_gradient_input(
                    element_ste.unsqueeze(0), cargo_seq
                )  # (1, 5, 524288)

                # --- Forward pass through Decima ---
                predictions = self.model.forward(full_input).squeeze()  # (n_tasks,)

                # --- Compute differentiable objective ---
                loss = self._compute_gradient_objective(
                    predictions, target_indices, background_indices,
                    objective_mode, **obj_kwargs
                )

                # --- Optional entropy regularization ---
                if entropy_weight > 0:
                    entropy = -(soft * torch.log(soft + 1e-10)).sum()
                    loss = loss - entropy_weight * entropy  # encourage exploration

                # --- Backward + update ---
                loss.backward()
                optimizer.step()

                # --- Temperature annealing ---
                current_temp *= temperature_anneal

                # --- Periodic hard-sequence evaluation ---
                if step % eval_every == 0 or step == max_iterations - 1:
                    with torch.no_grad():
                        # Decode argmax sequence
                        hard_indices = logits.argmax(dim=0)  # (L,)
                        bases = ['A', 'C', 'G', 'T']
                        hard_seq = ''.join(bases[idx.item()] for idx in hard_indices)

                        # Proper hard-sequence evaluation (matches ISM scoring)
                        hard_preds = self.predict_activity(hard_seq, cargo_seq)

                        target_mean = float(hard_preds[target_indices].mean())
                        bg_mean = float(hard_preds[background_indices].mean())

                        # Compute hard-eval score using the same objective
                        # logic. `score_guard` is None for a measured score.
                        score_guard: Optional[str] = None
                        if objective_mode == "simple":
                            hard_score = target_mean - bg_mean
                        elif objective_mode == "log_gap":
                            hard_score, score_guard = _log_gap_guarded(
                                target_mean + ratio_epsilon,
                                bg_mean + ratio_epsilon,
                            )
                        elif objective_mode == "min_gap":
                            bg_acts = hard_preds[background_indices]
                            k = min(min_gap_top_k, len(bg_acts))
                            bg_worst = np.partition(bg_acts, -k)[-k:].mean()
                            hard_score = target_mean - lambda_offtarget * bg_worst
                        elif objective_mode == "target_only":
                            hard_score = target_mean
                        else:
                            hard_score = target_mean - bg_mean

                        # Count edits from start
                        n_edits = sum(
                            1 for a, b in zip(start_sequence, hard_seq) if a != b
                        )

                        record = {
                            'step': step,
                            'loss': float(loss.item()),
                            'hard_score': hard_score,
                            'target_mean': target_mean,
                            'background_mean': bg_mean,
                            'temperature': current_temp,
                            'n_edits': n_edits,
                            'sequence': hard_seq,
                            'time_elapsed': time.time() - start_time,
                            # Empty string on a measured step; the reason on a
                            # step whose objective could not be evaluated. This
                            # column is why the trajectory CSV can no longer
                            # store a bare NaN whose cause is unrecoverable.
                            'score_guard': score_guard or '',
                        }
                        results.append(record)

                        # Incremental CSV save
                        if output_csv:
                            pd.DataFrame(results).to_csv(output_csv, index=False)

                        # The means of the first eval, so a run in which
                        # nothing is ever accepted still reports what it
                        # measured instead of a placeholder.
                        if best_result['target_mean'] is None:
                            best_result['target_mean'] = target_mean
                            best_result['background_mean'] = bg_mean

                        # Update best. A guarded score is a finite substitute,
                        # not a measurement, so it is not eligible -- exactly
                        # what the pre-guard nan achieved through `nan > x`
                        # being False, now for a stated reason.
                        if score_guard is None and hard_score > best_result['score']:
                            best_result = {
                                'score': hard_score,
                                'sequence': hard_seq,
                                'step': step,
                                'target_mean': target_mean,
                                'background_mean': bg_mean,
                            }
                            no_improvement_count = 0
                        else:
                            no_improvement_count += 1

                        # Progress reporting
                        if verbose:
                            print(
                                f"Step {step:4d}: "
                                f"loss={loss.item():.4f}, "
                                f"score={hard_score:.4f}, "
                                f"target={target_mean:.4f}, "
                                f"bg={bg_mean:.4f}, "
                                f"edits={n_edits}, "
                                f"temp={current_temp:.4f}"
                            )

                        # Early stopping
                        if no_improvement_count >= early_stopping_patience:
                            if verbose:
                                print(
                                    f"Early stopping at step {step} "
                                    f"({early_stopping_patience} evals without improvement)"
                                )
                            break

        finally:
            # Mode is state on a process-wide singleton, so restore whatever the
            # caller had even if the loop raised.
            if _caller_was_training:
                self.model.train()
            else:
                self.model.eval()

        # Final results
        history_df = pd.DataFrame(results)
        wall_time = time.time() - start_time

        if output_csv:
            history_df.to_csv(output_csv, index=False)
            if verbose:
                print(f"Results saved to {output_csv}")

        # Steps whose objective could not be evaluated. `history` and the
        # trajectory CSV carry the reason per step in `score_guard`; this is
        # the run-level count, printed rather than added to the returned dict
        # because tests/unit/test_fastseqprop.py pins the exact key set of
        # that dict and this file does not own that test.
        guarded_steps = [r for r in results if r.get('score_guard')]
        if verbose:
            print(f"Optimization complete in {wall_time:.1f}s")
            print(f"  Best score: {best_result['score']:.4f} at step {best_result['step']}")
            t_best = best_result['target_mean']
            b_best = best_result['background_mean']
            print(f"  Target mean: {'unmeasured' if t_best is None else f'{t_best:.4f}'}")
            print(f"  Background mean: {'unmeasured' if b_best is None else f'{b_best:.4f}'}")
        if guarded_steps:
            reasons = sorted({r['score_guard'] for r in guarded_steps})
            warnings.warn(
                f"{len(guarded_steps)} of {len(results)} FastSeqProp hard "
                f"evaluations had a degenerate {objective_mode} objective "
                f"({', '.join(reasons)}) and were excluded from the "
                "best-sequence comparison. The per-step reason is in the "
                "`score_guard` column of `history`. best_score is -inf and "
                "best_sequence is the unmodified start sequence if EVERY "
                "evaluation was excluded.",
                UserWarning,
                stacklevel=2,
            )
            if verbose:
                print(
                    f"  ⚠ {len(guarded_steps)}/{len(results)} evals guarded: "
                    f"{', '.join(reasons)}"
                )

        return {
            'best_sequence': best_result['sequence'],
            'best_score': best_result['score'],
            'best_step': best_result['step'],
            'final_sequence': results[-1]['sequence'] if results else start_sequence,
            'history': history_df,
            'num_iterations': len(results),
            'target_mean': best_result['target_mean'],
            'background_mean': best_result['background_mean'],
            'objective_mode': objective_mode,
            'method': 'fastseqprop_gumbel' if use_gumbel else 'fastseqprop',
            'wall_time': wall_time,
        }


# Example usage
if __name__ == "__main__":
    # EBFP cargo sequence for experimental validation
    EBFP_seq = (
        'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAACGGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCTGCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAGCCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGCACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGAACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTTCAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACAATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTGCTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGTCCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG'
    )

    print("Zebrafish Decima Tools Example")
    print("=" * 70)
    print()
    print("Usage:")
    print("""
    tools = ZebrafishDecimaTools(
        checkpoint_dir='/path/to/experiment',
        genome='GRCz11',
        tss_location=('4', 29480218)
    )

    # Design muscle enhancer
    result = tools.optimize_sequence(
        start_sequence='ATCG' * 50,
        target_celltype='myotome',
        timepoint='16hpf',
        cargo_seq=EBFP_seq,
        max_iterations=50
    )

    print(f"Designed: {result['best_sequence']}")
    print(f"Specificity: {result['best_score']:.4f}")
    """)
