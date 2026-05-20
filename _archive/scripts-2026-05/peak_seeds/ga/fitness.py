"""Fitness evaluation wrapper for DanioDecima log-gap scoring."""

import numpy as np
from typing import List, Optional


class FitnessEvaluator:
    """Wraps DanioDecima for batch fitness evaluation of DNA sequences."""

    def __init__(
        self,
        target_celltype: str,
        timepoint: str = "16hpf",
        epsilon: float = 0.01,
        cargo_seq: Optional[str] = None,
    ):
        self.target_celltype = target_celltype
        self.timepoint = timepoint
        self.epsilon = epsilon
        self.cargo_seq = cargo_seq
        self._target_idx = None
        self._bg_idx = None
        self._call_count = 0

    def _init_task_indices(self):
        """Lazily initialize target/background task indices."""
        if self._target_idx is not None:
            return

        from agenticcre.sdk.tools.decima_tools import decima_filter_tasks
        task_info = decima_filter_tasks(
            target_celltype=self.target_celltype,
            timepoint=self.timepoint,
        )
        self._target_idx = task_info["target_indices"]
        self._bg_idx = task_info["background_indices"]

    def evaluate_one(self, sequence: str) -> dict:
        """Evaluate fitness of a single sequence. Returns dict with scores."""
        from agenticcre.sdk.tools.decima_tools import decima_predict

        self._init_task_indices()
        self._call_count += 1

        predict_kwargs = {"sequence": sequence, "return_full": True}
        if self.cargo_seq is not None:
            predict_kwargs["cargo_seq"] = self.cargo_seq

        pred = decima_predict(**predict_kwargs)
        preds = np.array(pred["predictions"])

        target_mean = float(np.mean(preds[self._target_idx]))
        bg_mean = float(np.mean(preds[self._bg_idx]))
        log_gap = float(
            np.log(target_mean + self.epsilon) - np.log(bg_mean + self.epsilon)
        )

        return {
            "log_gap": log_gap,
            "target_mean": target_mean,
            "background_mean": bg_mean,
        }

    def evaluate_batch(self, sequences: List[str]) -> List[dict]:
        """Evaluate fitness of multiple sequences sequentially.

        Each sequence gets its own forward pass. The model is loaded once
        (singleton in decima_tools), so only the prediction cost matters.
        """
        return [self.evaluate_one(seq) for seq in sequences]

    def get_fitness_values(self, sequences: List[str]) -> np.ndarray:
        """Return log-gap scores as a numpy array (convenience method)."""
        results = self.evaluate_batch(sequences)
        return np.array([r["log_gap"] for r in results])

    @property
    def call_count(self) -> int:
        return self._call_count
