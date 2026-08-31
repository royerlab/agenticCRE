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

from agenticcre.data import paths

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

# Import temporal objective (lazy to avoid circular imports)
_TemporalSpecificityObjective = None

def _get_temporal_objective_class():
    """Lazy import of TemporalSpecificityObjective."""
    global _TemporalSpecificityObjective
    if _TemporalSpecificityObjective is None:
        from agenticcre.design.temporal_objective import TemporalSpecificityObjective
        _TemporalSpecificityObjective = TemporalSpecificityObjective
    return _TemporalSpecificityObjective

def _start_score_is_comparable(
    objective_mode: str,
    use_temporal: bool,
    num_rounds: int,
    phase_switch_round: int,
) -> bool:
    """Did the seed and the final round go through the SAME formula?

    optimize_sequence scores round 0 and every in-loop round with one local
    scorer, so `best_score - start_score` is a readable gain for every mode --
    with one exception. two_phase changes objective at phase_switch_round: the
    seed is scored as a simple gap and, once the run crosses the switch, the
    last round is scored as a weighted ratio. Subtracting those is the D06
    defect in a new place, so say so instead.

    Callers publish this as `improvement_comparable`.
    """
    if objective_mode == "two_phase" and not use_temporal:
        # In-loop phase is 'simple' while round_num < phase_switch_round, and
        # the last executed round has round_num == num_rounds - 1.
        return num_rounds <= phase_switch_round
    return True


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
    ends AT ``tss_offset`` (the minP 3' end ~= the +1), and ``cargo_seq`` (the transcript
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

    # Class-level default so the counter also works on instances built with
    # __new__ (several tests and probes bypass __init__). __init__ shadows it
    # with a per-instance zero.
    _oracle_calls: int = 0

    def __init__(
        self,
        checkpoint_dir: str,
        genome: str = 'GRCz11',
        tss_location: Tuple[str, int] = ('4', 29480218),
        window_size: int = 524288,
        tss_offset: int = 163840,
        device: str = 'cuda'
    ):
        """
        Initialize zebrafish Decima tools.

        Args:
            checkpoint_dir: Path to Decima experiment directory
            genome: Genome assembly (default: GRCz11 for zebrafish)
            tss_location: Tuple of (chromosome, TSS position)
            window_size: Genomic window size in bp (default: 524288)
            tss_offset: Offset from window start to TSS (default: 163840)
            device: Device to use ('cuda' or 'cpu')
        """
        self.checkpoint_dir = checkpoint_dir
        self.genome = genome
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

            # Find checkpoint file
            checkpoint_path = self._find_checkpoint_file()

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

            # Add decima source to path (env / configs/paths.yaml; may be None)
            decima_src = paths.resolve("decima_src")
            if decima_src and decima_src not in sys.path:
                sys.path.insert(0, decima_src)

            # Import after adding to path
            from lightning import LightningModel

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

            print(f"✓ Loaded zebrafish Decima model")
            print(f"  Checkpoint: {checkpoint_path}")
            print(f"  Device: {self.device}")
            print(f"  Tasks: {len(self.task_df)}")

    def _find_checkpoint_file(self) -> str:
        """Find the epoch checkpoint file in the experiment directory."""
        import glob

        checkpoint_files = glob.glob(
            os.path.join(self.checkpoint_dir, "**", "*epoch*.ckpt"),
            recursive=True
        )

        if not checkpoint_files:
            raise FileNotFoundError(
                f"No epoch checkpoint files found in {self.checkpoint_dir}"
            )

        # Return first checkpoint (sorted)
        return sorted(checkpoint_files)[0]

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

            self.full_sequence = intervals_to_strings(seq_df, genome=self.genome)[0]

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
        timepoint: str = '16hpf',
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
            timepoint: Developmental timepoint (exact match).

        Returns:
            Dict with:
                - target_groups: {name: [head indices]} for resolved targets,
                  in the caller's requested order.
                - target_indices: flat sorted list of all target head indices.
                - background_indices: heads at this timepoint that are in no
                  target group.
                - requested / resolved / unresolved: name lists.
                - n_requested / n_resolved
                - available_celltypes: the timepoint's full vocabulary, present
                  only when something failed to resolve (so the error is
                  actionable without a second tool call).
        """
        self._load_model()
        celltype_col, timepoint_col = self._task_columns()

        if isinstance(target_celltypes, str):
            requested = [target_celltypes]
        else:
            requested = list(target_celltypes)

        if not requested:
            raise ValueError("target_celltypes must name at least one cell type")

        # Preserve caller order but drop duplicates.
        seen = set()
        ordered: List[str] = []
        for name in requested:
            if name not in seen:
                seen.add(name)
                ordered.append(name)

        at_tp = self.task_df[self.task_df[timepoint_col] == timepoint]
        vocabulary = sorted(str(c) for c in at_tp[celltype_col].unique())

        target_groups: Dict[str, List[int]] = {}
        unresolved: List[str] = []
        for name in ordered:
            idx = at_tp.index[at_tp[celltype_col] == name].tolist()
            if idx:
                target_groups[name] = [int(i) for i in idx]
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

        for name in unresolved:
            candidates = self.near_misses(name, vocabulary)
            if candidates:
                near[name] = candidates
            sub = self._auto_substitution(candidates) if auto_substitute else None

            if sub and sub["substituted"] in target_groups:
                # A second spelling of a label already in the target set. This
                # needs no biological judgement — it is a duplicate.
                duplicates.append({"requested": name, "duplicate_of": sub["substituted"]})
                continue

            if sub:
                idx = at_tp.index[at_tp[celltype_col] == sub["substituted"]].tolist()
                target_groups[sub["substituted"]] = [int(i) for i in idx]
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

        out: Dict[str, Any] = {
            "target_groups": target_groups,
            "target_indices": target_indices,
            "background_indices": background_indices,
            "requested": ordered,
            "resolved": list(target_groups.keys()),
            "unresolved": still_unresolved,
            "n_requested": len(ordered),
            "n_resolved": len(target_groups),
            "timepoint": timepoint,
        }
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
        timepoint: str = '16hpf',
        background_timepoints: Optional[List[str]] = None,
        background_celltypes: Optional[List[str]] = None,
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Filter tasks by cell type and timepoint.

        Args:
            target_celltype: Target cell type name (e.g., 'myotome'), or a list
                             of names for a multi-target design. With a list,
                             background excludes ALL of them.
            timepoint: Developmental timepoint (e.g., '16hpf')
            background_timepoints: Timepoints the background panel is drawn from.
                None (default) = the target timepoint only, which is NOT the same
                thing as "all non-target tasks". Pass a list to widen the panel
                across development, e.g. ['16hpf', '24hpf', '5dpf'].
            background_celltypes: Restrict the background panel to these cell
                types. None (default) = every cell type except the target(s).

        Returns:
            Tuple of (target_tasks, background_tasks) DataFrames

        Raises:
            ValueError: if background_timepoints or background_celltypes were
                given and resolve to an empty background panel.
        """
        self._load_model()
        celltype_col, timepoint_col = self._task_columns()

        curated = (
            background_timepoints is not None or background_celltypes is not None
        )
        # Default = all other celltypes at the TARGET timepoint, which armA_L6
        # then reported as "aggregate over all non-target tasks" (31 heads of
        # 303). background_timepoints widens the panel across development;
        # background_celltypes curates it to a named off-target set.
        bg_timepoints = (
            [timepoint] if background_timepoints is None
            else list(background_timepoints)
        )

        # Targets. A list routes through resolve_targets, which reports the
        # names it could not resolve instead of dropping them silently.
        if isinstance(target_celltype, str):
            resolution = None
            target_labels = [target_celltype]
            target_tasks = self.task_df[
                (self.task_df[celltype_col] == target_celltype) &
                (self.task_df[timepoint_col] == timepoint)
            ]
        else:
            resolution = self.resolve_targets(target_celltype, timepoint)
            target_labels = list(resolution["resolved"])
            target_tasks = self.task_df.loc[resolution["target_indices"]]

        # Background. resolve_targets already excludes every target head, but
        # only at the target timepoint, so a curated panel is re-derived here
        # under the SAME exclusion rule the single-target branch uses: every
        # resolved target LABEL, at every panel timepoint.
        if resolution is not None and not curated:
            background_tasks = self.task_df.loc[resolution["background_indices"]]
        else:
            background_mask = (
                (~self.task_df[celltype_col].isin(target_labels)) &
                (self.task_df[timepoint_col].isin(bg_timepoints))
            )
            if background_celltypes is not None:
                background_mask = background_mask & (
                    self.task_df[celltype_col].isin(list(background_celltypes))
                )
            background_tasks = self.task_df[background_mask]

        if curated and len(background_tasks) == 0:
            # Only on an explicitly requested panel. The default path's
            # behaviour on a degenerate panel is untouched, so this cannot
            # change an existing run.
            raise ValueError(
                "The requested background panel is empty: "
                f"background_timepoints={background_timepoints}, "
                f"background_celltypes={background_celltypes}. "
                f"Available timepoints: {sorted(self.task_df[timepoint_col].unique())}"
            )

        if resolution is None:
            print(f"\u2713 Filtered tasks for {target_celltype} at {timepoint}")
        else:
            print(
                f"\u2713 Filtered tasks for {resolution['n_resolved']}/"
                f"{resolution['n_requested']} targets at {timepoint}"
            )
            if resolution["unresolved"]:
                print(f"  \u26a0 unresolved: {resolution['unresolved']}")
        print(f"  Target tasks: {len(target_tasks)}")
        print(f"  Background tasks: {len(background_tasks)} "
              f"(celltypes not in {target_labels}, timepoints={bg_timepoints})")

        return target_tasks, background_tasks

    def optimize_sequence(
        self,
        start_sequence: str,
        target_celltype: Union[str, List[str]],
        timepoint: str = '16hpf',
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
        softmin_beta: float = 6.0,
        similarity_power: float = 2.0,
        # Min-gap objective parameters (Schema 3)
        min_gap_top_k: int = 1,
        # Hybrid weighted ratio parameters (Schema 5)
        similarity_floor: float = 0.15,
        ratio_epsilon: float = 0.1,
        # Two-phase parameters
        phase_switch_round: int = 50,
        # Bent min-gap parameters (CODA-style, Gosai et al. Nature 2024)
        bending_factor: float = 1.0,
        target_alpha: float = 1.0,
        # Prediction clamping (general — defaults activate only for bent_min_gap)
        pred_clip_min: Optional[float] = None,
        pred_clip_max: Optional[float] = None,
        # Background (off-target) panel scope
        background_timepoints: Optional[List[str]] = None,
        background_celltypes: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Optimize sequence using ISM with genomic context.

        Args:
            start_sequence: Starting element sequence
            target_celltype: Target cell type name (e.g., 'myotome')
            timepoint: Developmental timepoint (e.g., '16hpf') - used when temporal_pattern is None
            cargo_seq: Cargo sequence (e.g., EBFP)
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
            background_timepoints: Timepoints the background panel is drawn from.
                            None (default) = the target timepoint only, which is
                            NOT "all non-target tasks". Pass a list to score
                            against a cross-timepoint background.
            background_celltypes: Restrict the background panel to these cell types.
                            None (default) = every cell type except the target.

        Returns:
            Dict with:
                - best_sequence: Optimized sequence
                - best_score: objective value of the last applied mutation
                  (the round argmax is applied per round, so this is the last
                  round's score, not the maximum over rounds)
                - history: DataFrame with iteration history. Row 0 is the
                  unmutated seed (round=0, position=-1); rounds 1..N are the
                  applied mutations. The objective value appears both in the
                  legacy 'specificity' column and in a column named after the
                  objective, and every row carries 'objective_mode'.
                - num_iterations: Number of mutation rounds run (excludes round 0)
                - objective_mode: name of the objective that was maximised
                - start_score / start_target_mean / start_background_mean:
                  forward inference on the unmutated seed, scored by the same
                  local scorer that scores the in-loop rounds
                - start_score_objective: the objective start_score is measured in
                - start_score_comparable: False when the objective changed
                  during the run, so best_score - start_score mixes two formulas
                - background_timepoints / background_celltypes /
                  background_n_tasks: the background panel actually scored against
                - temporal_diagnostics: (if temporal_pattern set) Detailed temporal breakdown
        """
        # Determine if using temporal objective
        use_temporal = temporal_pattern is not None

        if use_temporal and (background_timepoints is not None
                             or background_celltypes is not None):
            raise ValueError(
                "background_timepoints / background_celltypes control the "
                "single-timepoint background panel and are not read by the "
                "temporal objective. Drop them, or drop temporal_pattern."
            )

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

        self._load_model()
        from grelu.sequence.mutate import mutate

        if use_temporal:
            # Validate temporal parameters
            if timepoints is None or len(timepoints) < 2:
                raise ValueError(
                    "timepoints must be provided with at least 2 timepoints when using temporal_pattern. "
                    f"Got: {timepoints}"
                )
            if temporal_pattern == "pulse" and peak_timepoint is None:
                raise ValueError(
                    "peak_timepoint must be specified for 'pulse' pattern"
                )

            # Create temporal objective
            TemporalSpecificityObjective = _get_temporal_objective_class()
            temporal_objective = TemporalSpecificityObjective(
                target_celltype=target_celltype,
                timepoints=timepoints,
                pattern=temporal_pattern,
                lambda_offtarget=lambda_offtarget,
                lambda_pattern=lambda_pattern,
                lambda_smooth=lambda_smooth,
                lambda_magnitude=lambda_magnitude,
                project_root=Path(__file__).resolve().parent.parent.parent.parent,
            )
            # Set peak_timepoint if pulse pattern
            if temporal_pattern == "pulse":
                temporal_objective.pattern_config.peak_timepoint = peak_timepoint

            if verbose:
                print(f"Using temporal objective: {temporal_pattern}")
                print(f"  Timepoints: {' → '.join(timepoints)}")
                temporal_objective.summary()

            # For temporal mode, we don't use single-timepoint filtering
            target_indices = None
            background_indices = None
            resolution = None
            target_groups = None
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

            # resolve_targets scopes the background to the TARGET timepoint
            # only. A caller-curated panel is re-derived through
            # filter_celltypes -- which owns the scoping rule and the
            # empty-panel raise -- so the objective scores against the panel
            # that was asked for, and background_n_tasks reports it.
            if background_timepoints is not None or background_celltypes is not None:
                _, _panel_tasks = self.filter_celltypes(
                    target_celltype, timepoint,
                    background_timepoints=background_timepoints,
                    background_celltypes=background_celltypes,
                )
                background_indices = np.array(
                    [int(i) for i in _panel_tasks.index]
                )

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

        # Determine if using similarity-weighted objective
        use_similarity_weighted = (objective_mode == "similarity_weighted") and not use_temporal
        similarity_loss = None

        if use_similarity_weighted:
            SWLoss, load_sim = _get_similarity_loss_class()
            sim_matrix, task_map = load_sim(
                project_root=Path(__file__).resolve().parent.parent.parent.parent
            )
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
            sim_matrix, task_map = load_sim(
                project_root=Path(__file__).resolve().parent.parent.parent.parent
            )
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

            # Find target cell type tracks at ALL OTHER timepoints
            temporal_offtarget_mask = (
                (self.task_df[ct_col] == target_celltype) &
                (self.task_df[tp_col] != timepoint)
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

            # Build index mapping: for each timepoint, store MHB index and baseline value
            temporal_offtarget_tp_indices = {}
            baseline_mhb_target = baseline_by_tp[timepoint]['mhb_mean']
            baseline_bg_target = baseline_by_tp[timepoint]['bg_mean']

            for tp_key, tp_data in baseline_by_tp.items():
                if tp_key == timepoint:
                    continue
                mhb_mask = (self.task_df[ct_col] == target_celltype) & (self.task_df[tp_col] == tp_key)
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
        # Round 0 (the unmutated seed) and every in-loop mutation now go
        # through this same function, so the trajectory's first row holds the
        # objective it is labelled with. Writing a second formula for a name
        # that already has one is how this repo ended up with three disagreeing
        # definitions of log_gap, 4.07x apart.
        #
        # round_num is a parameter because two_phase switches objective on it.
        # Prediction clamping lives inside, so the seed is clamped exactly as
        # an in-loop candidate is.
        # ------------------------------------------------------------------
        def _score_predictions(predictions, round_num):
            # Apply prediction clamping if specified
            if pred_clip_min is not None or pred_clip_max is not None:
                predictions = np.clip(
                    predictions,
                    a_min=pred_clip_min if pred_clip_min is not None else -np.inf,
                    a_max=pred_clip_max if pred_clip_max is not None else np.inf,
                )

            # Calculate score based on objective type
            if use_multitarget:
                # Soft-min over per-target gaps: the worst target dominates, so
                # an easy target cannot carry the score. Inside the shared
                # scorer, so round 0 and every in-loop round use it alike.
                (
                    score, target_mean, background_mean, _per_target
                ) = self._compute_multitarget_objective(
                    predictions,
                    target_groups,
                    background_indices,
                    objective_mode=objective_mode,
                    ratio_epsilon=ratio_epsilon,
                    softmin_beta=softmin_beta,
                )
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
                celltype_score = np.log(target_mean + ratio_epsilon) - np.log(background_mean + ratio_epsilon)
                # Compute fold-change over baseline at each off-target timepoint
                max_fold_change = 0.0
                for tp_key, tp_info in temporal_offtarget_tp_indices.items():
                    pred_mhb = predictions[tp_info['index']]
                    baseline_val = tp_info['baseline_mhb']
                    fold_change = (pred_mhb + ratio_epsilon) / (baseline_val + ratio_epsilon)
                    if fold_change > max_fold_change:
                        max_fold_change = fold_change
                temporal_penalty = np.log(max_fold_change + ratio_epsilon)
                score = celltype_score - lambda_offtarget * temporal_penalty
            elif use_temporal_log_gap:
                # Temporal log-gap: cell-type specificity + temporal penalty
                target_mean = predictions[target_indices].mean()
                background_mean = predictions[background_indices].mean()
                celltype_score = np.log(target_mean + ratio_epsilon) - np.log(background_mean + ratio_epsilon)
                # Penalize worst temporal off-target (max MHB expression at other timepoints)
                if len(temporal_offtarget_indices) > 0:
                    temporal_max = predictions[temporal_offtarget_indices].max()
                    temporal_penalty = np.log(temporal_max + ratio_epsilon)
                else:
                    temporal_penalty = 0.0
                score = celltype_score - lambda_offtarget * temporal_penalty
            elif use_log_gap:
                # Log-space gap objective
                target_mean = predictions[target_indices].mean()
                background_mean = predictions[background_indices].mean()
                score = np.log(target_mean + ratio_epsilon) - np.log(background_mean + ratio_epsilon)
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
            return float(score), float(target_mean), float(background_mean)

        # Name of the objective actually being maximised. Both the trajectory
        # rows and the result dict carry it, so a consumer never has to guess
        # which column holds the score it was told about (armA_L6 idx=89 sorted
        # on field 2, `position`, because no column matched "log_gap").
        #
        # Derived from the branch flags, NOT from the objective_mode argument.
        # The two can differ: the cascade keys its ratio branch on the literal
        # 'hybrid_weighted_ratio', so the advertised alias 'hybrid_ratio' falls
        # through to the linear final else and is scored as a simple gap.
        # Labelling that column 'hybrid_ratio' would be the same mislabel this
        # fix removes, so the label names the formula that ran and
        # objective_mode_requested keeps what the caller asked for.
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

        objective_mode_note = None
        if not use_temporal and effective_objective != objective_mode:
            objective_mode_note = (
                f"objective_mode={objective_mode!r} is not a branch of this "
                f"optimizer's cascade; it was scored as "
                f"{effective_objective!r}. The trajectory column and "
                "objective_mode name the formula that ran."
            )
            if verbose:
                print(f"⚠ {objective_mode_note}")

        # Background panel actually scored against (see filter_celltypes).
        resolved_bg_timepoints = (
            None if use_temporal
            else (
                [timepoint] if background_timepoints is None
                else list(background_timepoints)
            )
        )

        # Place initial sequence
        full_inserted = self._place_sequence(
            start_sequence + cargo_seq,
            self.tss_offset
        )

        current_sequence = full_inserted
        element_length = len(start_sequence)
        current_element = current_sequence[self.tss_offset:self.tss_offset + element_length]

        # Round 0: forward inference on the UNMUTATED seed, scored by the same
        # local scorer the in-loop rounds use. Without this row the first
        # trajectory row is already a one-base mutant, and armA_P4 idx=90 read
        # exactly that row under its own label "round0 (forward inference of
        # seed)". round_num=0 is passed so two_phase scores the seed in phase 1.
        baseline_predictions = self.predict_activity(
            element_sequence=current_element,
            cargo_seq=cargo_seq
        )
        baseline_score, baseline_target, baseline_background = _score_predictions(
            baseline_predictions, 0
        )

        # Pre-loop state, so max_iterations=0 returns the seed instead of
        # raising UnboundLocalError. armA_S5 idx=62 ran verbose=True, where the
        # first unbound read is best_mutation at the "Final score" print.
        best_mutation = {
            'position': self.tss_offset - 1,
            'base': '',
            'specificity': baseline_score,
            'target_mean': baseline_target,
            'background_mean': baseline_background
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
            # into 'continuing'; any other value marks the run done at :313.
            'converged': False,
            'objective_mode': effective_objective
        }
        if effective_objective not in baseline_record:
            baseline_record[effective_objective] = baseline_score
        if use_two_phase:
            baseline_record['phase'] = 'simple'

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

        if verbose:
            print(f"Starting optimization:")
            print(f"  Element length: {element_length} bp")
            print(f"  Target: {target_celltype} at {timepoint}")
            print(f"  Max iterations: {max_iterations}")

        # Optimization loop
        for round_num in tqdm(range(max_iterations), desc="Optimization", disable=not verbose):
            round_start = time.time()

            best_mutation = {
                'position': -1,
                'base': '',
                'specificity': float('-inf'),
                'target_mean': 0,
                'background_mean': 0
            }

            # Test all mutations
            for position in range(self.tss_offset, self.tss_offset + element_length):
                current_base = current_sequence[position]

                for base in ['A', 'T', 'G', 'C']:
                    if base == current_base:
                        continue

                    # Create mutated sequence
                    mutated_seq = mutate(current_sequence, allele=base, pos=position)
                    current_element = mutated_seq[self.tss_offset:self.tss_offset + element_length]

                    # Predict with genomic context
                    predictions = self.predict_activity(
                        element_sequence=current_element,
                        cargo_seq=cargo_seq
                    )

                    # Score with the shared cascade above (clamping included).
                    score, target_mean, background_mean = _score_predictions(
                        predictions, round_num
                    )

                    # Track best
                    if score > best_mutation['specificity']:
                        best_mutation.update({
                            'position': position,
                            'base': base,
                            'specificity': score,
                            'target_mean': target_mean,
                            'background_mean': background_mean
                        })

            # Apply best mutation
            current_sequence = mutate(
                current_sequence,
                allele=best_mutation['base'],
                pos=best_mutation['position']
            )
            current_element = current_sequence[self.tss_offset:self.tss_offset + element_length]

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
                'position': best_mutation['position'] - self.tss_offset,
                'base': best_mutation['base'],
                'specificity': best_mutation['specificity'],
                'target_mean': best_mutation['target_mean'],
                'background_mean': best_mutation['background_mean'],
                'sequence': current_element,
                'time_elapsed': time.time() - start_time,
                'converged': converged,
                'objective_mode': effective_objective
            }
            # 'specificity' is a legacy column name that carries whatever
            # objective was requested. Also expose the value under the
            # objective's own name, so a consumer told "the objective is
            # log_gap" finds a column that matches.
            if effective_objective not in record:
                record[effective_objective] = best_mutation['specificity']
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
                      f"Position = {best_mutation['position'] - self.tss_offset}, "
                      f"Base = {best_mutation['base']}")

            # Early stopping
            if converged and round_num >= early_stopping_patience:
                if verbose:
                    print(f"Early stopping at round {round_num + 1}")
                break

        # Create history DataFrame (row 0 = unmutated seed, rounds 1..N = mutations)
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
            # best_* is the trajectory PEAK (main's peak fix), so the
            # headline means come from the peak round; final_round_* keeps what
            # this function returned before that fix.
            'target_mean': peak['target_mean'],
            'background_mean': peak['background_mean'],
            'final_round_sequence': current_element,
            'final_round_score': best_mutation['specificity'],
            'final_round_target_mean': best_mutation['target_mean'],
            'final_round_background_mean': best_mutation['background_mean'],
            'peak_is_final_round_fallback': peak_is_final_round_fallback,
            # D12 result contract: name the objective that ran, publish the
            # round-0 seed score in those same units, and name the off-target
            # panel it was measured against.
            'objective_mode': effective_objective,
            'objective_mode_requested': objective_mode,
            'start_score': baseline_score,
            'start_score_objective': effective_objective,
            'start_score_comparable': _start_score_is_comparable(
                effective_objective, use_temporal, len(results), phase_switch_round
            ),
            'start_target_mean': baseline_target,
            'start_background_mean': baseline_background,
            'background_timepoints': resolved_bg_timepoints,
            'background_celltypes': (
                None if background_celltypes is None else list(background_celltypes)
            ),
            'background_n_tasks': (
                0 if background_indices is None else int(len(background_indices))
            ),
        }
        if objective_mode_note is not None:
            result['objective_mode_note'] = objective_mode_note

        # Multi-target coverage + per-target activity at the PEAK sequence.
        # These fields exist so a downstream summariser cannot report "optimized
        # for all K cell types" without contradicting a field it can see.
        if resolution is not None:
            result['n_targets_requested'] = resolution['n_requested']
            result['n_targets_optimized'] = resolution['n_resolved']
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
                    peak_pred = self.predict_activity(
                        element_sequence=peak['element'], cargo_seq=cargo_seq
                    )
                    _s, _t, _b, per_target = self._compute_multitarget_objective(
                        peak_pred,
                        target_groups,
                        background_indices,
                        objective_mode=objective_mode,
                        ratio_epsilon=ratio_epsilon,
                        softmin_beta=softmin_beta,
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

        # Add temporal diagnostics if using temporal objective
        if use_temporal:
            final_predictions = self.predict_activity(current_element, cargo_seq)
            result['temporal_diagnostics'] = temporal_objective.get_diagnostics(final_predictions)
            result['temporal_pattern'] = temporal_pattern
            result['timepoints'] = timepoints
            if verbose:
                diag = result['temporal_diagnostics']
                print(f"  Temporal trajectory: {[f'{x:.3f}' for x in diag['trajectory']]}")
                print(f"  Pattern penalty: {diag['pattern_penalty']:.4f}")

        # Add objective-specific metadata
        if use_similarity_weighted:
            result['objective_mode'] = 'similarity_weighted'
            result['similarity_power'] = similarity_power
            result['lambda_offtarget'] = lambda_offtarget
        elif use_min_gap:
            result['objective_mode'] = 'min_gap'
            result['min_gap_top_k'] = min_gap_top_k
            result['lambda_offtarget'] = lambda_offtarget
        elif use_hybrid_ratio:
            result['objective_mode'] = 'hybrid_weighted_ratio'
            result['similarity_power'] = similarity_power
            result['similarity_floor'] = similarity_floor
            result['ratio_epsilon'] = ratio_epsilon
            result['lambda_offtarget'] = lambda_offtarget
        elif use_two_phase:
            result['objective_mode'] = 'two_phase'
            result['phase_switch_round'] = phase_switch_round
            result['similarity_power'] = similarity_power
            result['similarity_floor'] = similarity_floor
            result['ratio_epsilon'] = ratio_epsilon
            result['lambda_offtarget'] = lambda_offtarget
        elif use_bent_min_gap:
            result['objective_mode'] = 'bent_min_gap'
            result['bending_factor'] = bending_factor
            result['target_alpha'] = target_alpha
            result['min_gap_top_k'] = min_gap_top_k
            result['pred_clip_min'] = pred_clip_min
            result['pred_clip_max'] = pred_clip_max
        elif use_bent_mean_gap:
            result['objective_mode'] = 'bent_mean_gap'
            result['bending_factor'] = bending_factor
            result['target_alpha'] = target_alpha
            result['pred_clip_min'] = pred_clip_min
            result['pred_clip_max'] = pred_clip_max
        elif use_bent_offtarget_gap:
            result['objective_mode'] = 'bent_offtarget_gap'
            result['bending_factor'] = bending_factor
            result['target_alpha'] = target_alpha
            result['min_gap_top_k'] = min_gap_top_k
            result['pred_clip_min'] = pred_clip_min
            result['pred_clip_max'] = pred_clip_max
        elif use_log_gap:
            result['objective_mode'] = 'log_gap'
            result['ratio_epsilon'] = ratio_epsilon
        elif use_target_only:
            result['objective_mode'] = 'target_only'
        else:
            # Reached by objective_mode == "simple" (the cascade's else-branch)
            # and by temporal_log_gap / baseline_temporal_log_gap, which have
            # use_* flags but were never represented in this chain. Stamping
            # here means every return path carries objective_mode, so a missing
            # key can no longer hide which objective actually scored the run.
            result['objective_mode'] = objective_mode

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
        ratio_epsilon: float = 0.1,
    ) -> tuple:
        """Compute objective score from DanioDecima predictions.

        Supports the two primary objectives used in AutoDesign:
        - "log_gap": log(T+ε) - log(B+ε) — best for ISM bootstrapping
        - "simple": T - B — ratio in normalized counts (Pareto axis 1)
        - "hybrid_ratio": T / (B+ε) — for expression recovery

        Returns:
            (score, target_mean, background_mean)
        """
        target_mean = predictions[target_indices].mean()
        background_mean = predictions[background_indices].mean()

        if objective_mode == "log_gap":
            score = np.log(target_mean + ratio_epsilon) - np.log(background_mean + ratio_epsilon)
        elif objective_mode == "simple":
            score = target_mean - background_mean
        elif objective_mode == "target_only":
            score = target_mean
        elif objective_mode == "hybrid_ratio" or objective_mode == "hybrid_weighted_ratio":
            score = target_mean / (background_mean + ratio_epsilon)
        else:
            raise ValueError(
                f"unknown objective_mode {objective_mode!r} in _compute_objective; "
                "supported: log_gap, simple, target_only, hybrid_ratio"
            )

        return score, target_mean, background_mean

    # ========================================================================
    # Multi-target objective (soft-min over per-target gaps)
    # ========================================================================

    # Objectives for which a K-target soft-min is defined. The remaining modes
    # (min_gap, similarity_weighted, two_phase, bent_*) fold the off-target set
    # in ways that are not per-target separable, so multi-target is refused for
    # them rather than approximated.
    MULTITARGET_OBJECTIVES = frozenset({"log_gap", "simple", "target_only"})

    @staticmethod
    def soft_min(values: 'np.ndarray', beta: float) -> float:
        """Differentiable minimum: -(1/beta) * log(sum(exp(-beta * v))).

        beta -> 0 approaches the mean; beta -> inf approaches a hard min.
        Exact for a single value (returns it unchanged), which is what keeps
        K=1 runs numerically identical to the single-target path.
        Computed in a shifted form so exp() cannot overflow.
        """
        v = np.asarray(values, dtype=float)
        if v.size == 1:
            return float(v[0])
        if beta <= 0:
            raise ValueError(f"soft_min beta must be > 0; got {beta}")
        # logsumexp(-beta*v) computed around its max for numerical stability
        z = -beta * v
        zmax = float(np.max(z))
        lse = zmax + float(np.log(np.sum(np.exp(z - zmax))))
        return float(-lse / beta)

    def _compute_multitarget_objective(
        self,
        predictions: 'np.ndarray',
        target_groups: Dict[str, List[int]],
        background_indices: 'np.ndarray',
        objective_mode: str = "log_gap",
        ratio_epsilon: float = 0.1,
        softmin_beta: float = 6.0,
    ) -> tuple:
        """Aggregate K per-target gaps with a soft-min.

        Each target's gap is computed against the SAME background mean, so the
        per-target terms are directly comparable. The soft-min then makes the
        WORST target dominate the score, which is what stops the optimizer from
        abandoning a hard target and going tall in an easy one — the failure a
        mean over targets permits.

        Returns:
            (score, target_mean, background_mean, per_target)
            where per_target maps each name to {"target_mean", "gap"} and
            target_mean is the mean over all target heads (reported for
            continuity with the single-target path and for the Pareto floor).
        """
        if objective_mode not in self.MULTITARGET_OBJECTIVES:
            raise ValueError(
                f"objective_mode {objective_mode!r} does not support multiple "
                f"targets; supported: {sorted(self.MULTITARGET_OBJECTIVES)}. "
                "Use a single target_celltype for the other modes."
            )
        if not target_groups:
            raise ValueError("target_groups is empty; nothing to optimize")

        background_mean = float(predictions[background_indices].mean())

        per_target: Dict[str, Dict[str, float]] = {}
        gaps: List[float] = []
        for name, idx in target_groups.items():
            t = float(predictions[idx].mean())
            if objective_mode == "log_gap":
                gap = float(
                    np.log(t + ratio_epsilon) - np.log(background_mean + ratio_epsilon)
                )
            elif objective_mode == "simple":
                gap = t - background_mean
            else:  # target_only
                gap = t
            per_target[name] = {"target_mean": t, "gap": gap}
            gaps.append(gap)

        score = self.soft_min(np.array(gaps), beta=softmin_beta)
        all_target_idx = sorted({i for g in target_groups.values() for i in g})
        target_mean = float(predictions[all_target_idx].mean())

        return score, target_mean, background_mean, per_target

    # ========================================================================
    # Simulated Annealing optimizer
    # ========================================================================

    def optimize_sequence_sa(
        self,
        start_sequence: str,
        target_celltype: str,
        timepoint: str = '16hpf',
        cargo_seq: str = '',
        max_iterations: int = 1000,
        mutations_per_step: int = 3,
        proposals_per_step: int = 32,
        objective_mode: str = "log_gap",
        ratio_epsilon: float = 0.1,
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
        timepoint: str = '16hpf',
        cargo_seq: str = '',
        max_iterations: int = 1000,
        mutation_rate: float = 0.01,
        proposals_per_step: int = 32,
        objective_mode: str = "log_gap",
        ratio_epsilon: float = 0.1,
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
        timepoint: str = '16hpf',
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
        ratio_epsilon: float = 0.1,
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
            eps = kwargs.get('ratio_epsilon', 0.01)
            # log(target + eps) - log(bg + eps), maximize → minimize negative
            return -(torch.log(target_mean + eps) - torch.log(bg_mean + eps))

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
        timepoint: str = '16hpf',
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
        ratio_epsilon: float = 0.01,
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
        best_result = {
            'score': float('-inf'),
            'sequence': start_sequence,
            'step': 0,
            'target_mean': 0.0,
            'background_mean': 0.0,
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

                        # Compute hard-eval score using the same objective logic
                        if objective_mode == "simple":
                            hard_score = target_mean - bg_mean
                        elif objective_mode == "log_gap":
                            hard_score = (
                                np.log(target_mean + ratio_epsilon) -
                                np.log(bg_mean + ratio_epsilon)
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
                        }
                        results.append(record)

                        # Incremental CSV save
                        if output_csv:
                            pd.DataFrame(results).to_csv(output_csv, index=False)

                        # Update best
                        if hard_score > best_result['score']:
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

        if verbose:
            print(f"Optimization complete in {wall_time:.1f}s")
            print(f"  Best score: {best_result['score']:.4f} at step {best_result['step']}")
            print(f"  Target mean: {best_result['target_mean']:.4f}")
            print(f"  Background mean: {best_result['background_mean']:.4f}")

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
