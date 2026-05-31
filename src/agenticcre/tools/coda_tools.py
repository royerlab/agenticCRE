"""
DEPRECATED as of 2026-04-23: use `grelu_optimize(model="mpra-gosai", ...)` /
`grelu_predict(model="mpra-gosai", ...)` / `grelu_list_celltypes(model="mpra-gosai")`
from `agenticcre.sdk.tools.grelu_tools` instead. This module is kept on disk for
benchmark reproducibility; it is no longer registered in the MCP servers or the
tool registry's `register_all_tools()`. See `docs/reference/grelu-doc.md`.

---

CODA/Malinois Tool Wrappers for Human MPRA-Based Sequence Predictions.

This module provides wrappers around the CODA/Malinois model (from boda2 repository)
for predicting regulatory activity in human cell lines (K562, HepG2, SKNSH).

Key features:
1. MPRA-based predictions for human cell types
2. FastSeqProp + MinGapEnergy optimization for cell-type specificity
3. Reverse complement averaging for robust predictions
4. Compatible interface with Decima tools for cross-species analysis

Model Reference:
    Gosai, S.J., Castro, R.I., Fuentes, N. et al.
    "Machine-guided design of cell-type-targeting cis-regulatory elements."
    Nature 634, 1211-1220 (2024).
    DOI: https://doi.org/10.1038/s41586-024-08070-z

Usage:
    tools = CODATools(
        artifact_path='/path/to/malinois_artifacts.tar.gz',
        device='cuda'
    )
    predictions = tools.predict_activity('ATCGATCG...')  # 200bp sequence
"""

import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union, TYPE_CHECKING
import csv

import numpy as np

if TYPE_CHECKING:
    # `torch` is lazy-imported inside `_setup_imports()` (see below) so the
    # module stays importable without a torch install. The forward-ref
    # annotation `'torch.Tensor'` on `_sequence_to_tensor` needs `torch`
    # visible at module scope for static checkers (flake8 F821, mypy).
    import torch  # noqa: F401


class CODATools:
    """
    Wrapper around CODA/Malinois model for human MPRA-based predictions.

    The Malinois model predicts regulatory activity for 200bp sequences in
    three human cell lines: K562 (erythroleukemia), HepG2 (hepatoma), and
    SKNSH (neuroblastoma).

    Model architecture:
    - Input: 600bp (200bp element + 200bp MPRA flanks on each side)
    - Output: 3 activity values [K562, HepG2, SKNSH] (log2 fold change)
    - Architecture: BassetBranched CNN

    Usage:
        tools = CODATools(
            artifact_path='/path/to/malinois_artifacts.tar.gz',
            device='cuda'
        )

        # Single prediction
        result = tools.predict_activity('ATCG' * 50)

        # Cell-type-specific optimization
        result = tools.optimize_sequence(
            target_celltype='HepG2',
            n_steps=100
        )
    """

    # Cell types in order as indexed in Malinois model
    CELL_TYPES = ["K562", "HepG2", "SKNSH"]

    # Cell type indices
    CELL_TYPE_INDEX = {"K562": 0, "HepG2": 1, "SKNSH": 2}

    # Expected sequence length for the element
    ELEMENT_LENGTH = 200

    # Flank length for Malinois model (pads to 600bp total)
    FLANK_LENGTH = 200

    def __init__(
        self,
        artifact_path: Optional[str] = None,
        device: str = 'cuda',
        boda_path: Optional[str] = None
    ):
        """
        Initialize CODA/Malinois tools.

        Args:
            artifact_path: Path to the Malinois model artifacts tar.gz file.
                          If None, uses CODA_ARTIFACT_PATH env var.
            device: Device to use ('cuda' or 'cpu')
            boda_path: Path to boda2 repository. If None, uses BODA_PATH env var
                      or attempts to import from installed package.
        """
        # Get artifact path from env if not provided
        if artifact_path is None:
            artifact_path = os.environ.get(
                "CODA_ARTIFACT_PATH",
                "/hpc/scratch/group.data.science/yang-joon.kim/coda/malinois_artifacts__20211113_021200__287348.tar.gz"
            )
        self.artifact_path = artifact_path

        # Get boda path from env if not provided
        if boda_path is None:
            boda_path = os.environ.get("BODA_PATH", None)
        self.boda_path = boda_path

        self.device = device

        # Lazy loading
        self.model = None
        self.flank_builder = None
        self._torch = None
        self._boda = None

    def _setup_imports(self):
        """Set up imports for boda2 and torch."""
        if self._torch is not None:
            return

        import torch
        self._torch = torch

        # Patch torch.load for PyTorch 2.6+ compatibility
        # The CODA checkpoint requires weights_only=False due to argparse.Namespace
        _original_torch_load = torch.load
        def _patched_torch_load(*args, **kwargs):
            if 'weights_only' not in kwargs:
                kwargs['weights_only'] = False
            return _original_torch_load(*args, **kwargs)
        torch.load = _patched_torch_load

        # Set device
        if self.device == 'cuda' and not torch.cuda.is_available():
            print("Warning: CUDA not available, falling back to CPU")
            self.device = 'cpu'

        # Add boda2 to path if needed
        if self.boda_path is not None and self.boda_path not in sys.path:
            sys.path.insert(0, self.boda_path)

        try:
            import boda
            self._boda = boda
        except ImportError as e:
            raise ImportError(
                f"Could not import boda. Either install it or set BODA_PATH "
                f"environment variable to the boda2 repository path. Error: {e}"
            )

    def _load_model(self):
        """Lazy load the Malinois model from checkpoint."""
        if self.model is not None:
            return

        print("Loading CODA/Malinois model...")
        self._setup_imports()

        # Check if artifact exists
        if not os.path.exists(self.artifact_path):
            raise FileNotFoundError(
                f"Malinois artifact not found at: {self.artifact_path}\n"
                f"Download from: gs://tewhey-public-data/CODA_resources/"
                f"malinois_artifacts__20211113_021200__287348.tar.gz"
            )

        # Load model using boda utilities
        self.model = self._boda.common.utils.load_model(self.artifact_path)
        self.model = self.model.to(self.device)
        self.model.eval()

        # Freeze parameters
        for param in self.model.parameters():
            param.requires_grad = False

        # Create flank builder for adding MPRA context
        # Use boda's MPRA constants, sliced to 200bp each
        left_flank_seq = self._boda.common.constants.MPRA_UPSTREAM[-self.FLANK_LENGTH:]
        right_flank_seq = self._boda.common.constants.MPRA_DOWNSTREAM[:self.FLANK_LENGTH]

        # Convert to one-hot tensors (shape: 4, 200)
        left_flank_tensor = self._sequence_to_tensor(left_flank_seq)
        right_flank_tensor = self._sequence_to_tensor(right_flank_seq)

        # Add batch dimension and move to device (shape: 1, 4, 200)
        left_flank_tensor = left_flank_tensor.unsqueeze(0).to(self.device)
        right_flank_tensor = right_flank_tensor.unsqueeze(0).to(self.device)

        self.flank_builder = self._boda.common.utils.FlankBuilder(
            left_flank_tensor,
            right_flank_tensor
        )

        print(f"  Loaded Malinois model")
        print(f"  Artifact: {self.artifact_path}")
        print(f"  Device: {self.device}")
        print(f"  Cell types: {self.CELL_TYPES}")

    def _sequence_to_tensor(self, sequence: str) -> 'torch.Tensor':
        """Convert DNA sequence to one-hot tensor.

        Args:
            sequence: DNA sequence (uppercase A, T, C, G)

        Returns:
            One-hot encoded tensor of shape (4, len(sequence))
        """
        torch = self._torch

        # Mapping: A=0, C=1, G=2, T=3 (standard boda/grelu convention)
        mapping = {'A': 0, 'C': 1, 'G': 2, 'T': 3}
        seq_upper = sequence.upper()

        # Validate sequence
        invalid_chars = set(seq_upper) - set('ATCG')
        if invalid_chars:
            raise ValueError(f"Invalid characters in sequence: {invalid_chars}")

        # One-hot encode
        indices = torch.tensor([mapping[c] for c in seq_upper])
        one_hot = torch.nn.functional.one_hot(indices, num_classes=4)

        # Transpose to (4, length) format expected by model
        return one_hot.T.float()

    def _reverse_complement(self, sequence: str) -> str:
        """Get reverse complement of DNA sequence."""
        complement = {'A': 'T', 'T': 'A', 'C': 'G', 'G': 'C'}
        return ''.join(complement[b] for b in reversed(sequence.upper()))

    def predict_activity(
        self,
        sequence: str,
        reverse_complement: bool = True,
        return_dict: bool = True
    ) -> Union[np.ndarray, Dict[str, float]]:
        """
        Predict regulatory activity across K562, HepG2, SKNSH cell types.

        Args:
            sequence: DNA sequence (200bp element). If longer/shorter, will be
                     centered or padded.
            reverse_complement: If True, average forward and RC predictions
                              for more robust results.
            return_dict: If True, return dict with cell type names.
                        If False, return numpy array.

        Returns:
            If return_dict=True:
                Dict with keys: K562, HepG2, SKNSH, mean, max, min, specificity
            If return_dict=False:
                Numpy array of shape (3,) with predictions

        Example:
            >>> tools = CODATools()
            >>> result = tools.predict_activity('ATCG' * 50)
            >>> print(f"K562: {result['K562']:.3f}")
            >>> print(f"Specificity: {result['specificity']:.3f}")
        """
        self._load_model()
        torch = self._torch

        # Validate/adjust sequence length
        seq = sequence.upper()
        if len(seq) != self.ELEMENT_LENGTH:
            if len(seq) > self.ELEMENT_LENGTH:
                # Center crop
                start = (len(seq) - self.ELEMENT_LENGTH) // 2
                seq = seq[start:start + self.ELEMENT_LENGTH]
            else:
                # Pad with N (will be converted to 0.25 for each base)
                pad_left = (self.ELEMENT_LENGTH - len(seq)) // 2
                pad_right = self.ELEMENT_LENGTH - len(seq) - pad_left
                seq = 'N' * pad_left + seq + 'N' * pad_right

        # Convert to tensor
        seq_tensor = self._sequence_to_tensor(seq)
        seq_tensor = seq_tensor.unsqueeze(0)  # Add batch dimension
        seq_tensor = seq_tensor.to(self.device)

        # Add MPRA flanks
        prepped_seq = self.flank_builder(seq_tensor)

        # Predict
        with torch.no_grad():
            predictions = self.model(prepped_seq)

        # Optionally average with reverse complement
        if reverse_complement:
            rc_seq = self._reverse_complement(seq)
            rc_tensor = self._sequence_to_tensor(rc_seq)
            rc_tensor = rc_tensor.unsqueeze(0).to(self.device)
            prepped_rc = self.flank_builder(rc_tensor)

            with torch.no_grad():
                rc_predictions = self.model(prepped_rc)

            predictions = (predictions + rc_predictions) / 2

        # Convert to numpy
        predictions = predictions.cpu().numpy().squeeze()

        if not return_dict:
            return predictions

        # Build result dict
        result = {}
        for i, cell_type in enumerate(self.CELL_TYPES):
            result[cell_type] = float(predictions[i])

        # Add summary statistics
        result["mean"] = float(np.mean(predictions))
        result["max"] = float(np.max(predictions))
        result["min"] = float(np.min(predictions))
        result["std"] = float(np.std(predictions))

        # Specificity: max - mean of others
        max_idx = np.argmax(predictions)
        others = [predictions[i] for i in range(3) if i != max_idx]
        result["specificity"] = float(predictions[max_idx] - np.mean(others))
        result["most_active_celltype"] = self.CELL_TYPES[max_idx]

        return result

    def optimize_sequence(
        self,
        target_celltype: str,
        start_sequence: Optional[str] = None,
        n_steps: int = 100,
        learning_rate: float = 0.1,
        temperature: float = 1.0,
        lambda_specificity: float = 1.0,
        verbose: bool = True,
        output_csv: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Optimize sequence for target cell type specificity using gradient-based methods.

        Uses FastSeqProp + MinGapEnergy from boda2 to optimize sequences for
        specificity to the target cell type while minimizing off-target activity.

        Args:
            target_celltype: Target cell type ('K562', 'HepG2', or 'SKNSH')
            start_sequence: Starting DNA sequence (200bp). If None, generates
                           random sequence.
            n_steps: Number of optimization steps
            learning_rate: Learning rate for optimizer
            temperature: Temperature for softmax relaxation
            lambda_specificity: Weight for specificity term in loss
            verbose: Print progress during optimization
            output_csv: Path to save optimization history CSV

        Returns:
            Dict with:
                - best_sequence: Optimized DNA sequence
                - best_score: Best specificity score (lower = more specific)
                - target_activity: Activity in target cell type
                - off_target_max: Maximum off-target activity
                - specificity_gap: target_activity - off_target_max
                - history: List of per-step results
                - output_csv: Path where history was saved

        Example:
            >>> tools = CODATools()
            >>> result = tools.optimize_sequence(
            ...     target_celltype='HepG2',
            ...     n_steps=100
            ... )
            >>> print(f"Best sequence: {result['best_sequence'][:50]}...")
            >>> print(f"Specificity gap: {result['specificity_gap']:.3f}")
        """
        # Validate target cell type BEFORE loading model
        if target_celltype not in self.CELL_TYPES:
            raise ValueError(
                f"Invalid target_celltype: {target_celltype}. "
                f"Must be one of: {self.CELL_TYPES}"
            )

        # Validate sequence BEFORE loading model
        if start_sequence is not None:
            start_sequence = start_sequence.upper()
            if len(start_sequence) != self.ELEMENT_LENGTH:
                raise ValueError(
                    f"start_sequence must be {self.ELEMENT_LENGTH}bp, "
                    f"got {len(start_sequence)}bp"
                )

        # Now load model (requires boda)
        self._load_model()
        torch = self._torch

        target_idx = self.CELL_TYPE_INDEX[target_celltype]
        off_target_indices = [i for i in range(3) if i != target_idx]

        # Initialize sequence
        if start_sequence is None:
            # Generate random sequence
            bases = ['A', 'T', 'G', 'C']
            start_sequence = ''.join(
                np.random.choice(bases) for _ in range(self.ELEMENT_LENGTH)
            )
            if verbose:
                print(f"Generated random starting sequence: {self.ELEMENT_LENGTH}bp")

        # Initialize soft sequence representation (logits)
        # Shape: (1, 4, 200) - batch, bases, positions
        seq_tensor = self._sequence_to_tensor(start_sequence)
        seq_logits = torch.nn.Parameter(
            seq_tensor.unsqueeze(0).clone().to(self.device),
            requires_grad=True
        )

        # Optimizer
        optimizer = torch.optim.Adam([seq_logits], lr=learning_rate)

        # Track results
        history = []
        best_result = {
            'score': float('inf'),
            'sequence': start_sequence,
            'step': 0
        }

        start_time = time.time()

        if verbose:
            print(f"Starting optimization for {target_celltype}")
            print(f"  Steps: {n_steps}")
            print(f"  Learning rate: {learning_rate}")
            print(f"  Lambda specificity: {lambda_specificity}")

        for step in range(n_steps):
            optimizer.zero_grad()

            # Soft sequence via temperature-scaled softmax
            soft_seq = torch.softmax(seq_logits / temperature, dim=1)

            # Add MPRA flanks
            prepped_seq = self.flank_builder(soft_seq)

            # Forward pass
            predictions = self.model(prepped_seq)

            # MinGap energy loss:
            # Maximize gap between target and max off-target
            target_pred = predictions[0, target_idx]
            off_target_preds = predictions[0, off_target_indices]
            max_off_target = torch.max(off_target_preds)

            # Loss: we want target > off_target, so minimize (max_off_target - target)
            # Equivalently: minimize -1 * (target - max_off_target)
            gap_loss = -lambda_specificity * (target_pred - max_off_target)

            # Backward pass
            gap_loss.backward()
            optimizer.step()

            # Decode current best sequence (argmax)
            with torch.no_grad():
                hard_seq_indices = torch.argmax(seq_logits.squeeze(), dim=0)
                bases = ['A', 'C', 'G', 'T']
                current_sequence = ''.join(
                    bases[idx.item()] for idx in hard_seq_indices
                )

                # Get predictions for hard sequence
                hard_predictions = self.predict_activity(
                    current_sequence,
                    reverse_complement=True,
                    return_dict=True
                )

            # Track progress
            score = float(gap_loss.item())
            result_entry = {
                'step': step + 1,
                'score': score,
                'target_activity': hard_predictions[target_celltype],
                'off_target_max': max(
                    hard_predictions[ct] for ct in self.CELL_TYPES if ct != target_celltype
                ),
                'specificity_gap': hard_predictions[target_celltype] - max(
                    hard_predictions[ct] for ct in self.CELL_TYPES if ct != target_celltype
                ),
                'sequence': current_sequence,
                'time_elapsed': time.time() - start_time
            }
            history.append(result_entry)

            # Update best if improved
            if result_entry['specificity_gap'] > best_result.get('specificity_gap', float('-inf')):
                best_result = {
                    'score': score,
                    'sequence': current_sequence,
                    'step': step + 1,
                    'target_activity': result_entry['target_activity'],
                    'off_target_max': result_entry['off_target_max'],
                    'specificity_gap': result_entry['specificity_gap']
                }

            # Progress reporting
            if verbose and (step % 10 == 0 or step < 5 or step == n_steps - 1):
                print(
                    f"Step {step + 1}: "
                    f"gap={result_entry['specificity_gap']:.3f}, "
                    f"target={result_entry['target_activity']:.3f}, "
                    f"off_target={result_entry['off_target_max']:.3f}"
                )

        # Auto-generate output_csv path if not provided
        if output_csv is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_csv = f"optimization_history_coda_{target_celltype}_{timestamp}.csv"

        # Save history to CSV
        if output_csv:
            with open(output_csv, 'w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=history[0].keys())
                writer.writeheader()
                writer.writerows(history)
            if verbose:
                print(f"  History saved to: {output_csv}")

        final_time = time.time() - start_time
        if verbose:
            print(f"  Optimization complete in {final_time:.1f}s")
            print(f"  Best specificity gap: {best_result['specificity_gap']:.3f}")

        return {
            'best_sequence': best_result['sequence'],
            'best_score': best_result['score'],
            'target_celltype': target_celltype,
            'target_activity': best_result['target_activity'],
            'off_target_max': best_result['off_target_max'],
            'specificity_gap': best_result['specificity_gap'],
            'num_steps': n_steps,
            'best_step': best_result['step'],
            'history': history,
            'output_csv': output_csv,
            'time_elapsed': final_time
        }

    def list_celltypes(self) -> Dict[str, Any]:
        """
        List available cell types for CODA predictions.

        Returns:
            Dict with:
                - celltypes: List of cell type names
                - count: Number of cell types
                - descriptions: Dict mapping cell type to description
        """
        return {
            "celltypes": self.CELL_TYPES,
            "count": len(self.CELL_TYPES),
            "descriptions": {
                "K562": "Human erythroleukemia (blood/myeloid)",
                "HepG2": "Human hepatocellular carcinoma (liver)",
                "SKNSH": "Human neuroblastoma (neural)"
            },
            "model": "Malinois (CODA)",
            "species": "human",
            "data_source": "MPRA (Massively Parallel Reporter Assay)"
        }


# Example usage and testing
if __name__ == "__main__":
    print("CODA/Malinois Tools Example")
    print("=" * 70)
    print()
    print("Usage:")
    print("""
    tools = CODATools(
        artifact_path='/path/to/malinois_artifacts.tar.gz',
        device='cuda'
    )

    # Predict activity for a sequence
    result = tools.predict_activity('ATCG' * 50)
    print(f"K562: {result['K562']:.3f}")
    print(f"HepG2: {result['HepG2']:.3f}")
    print(f"SKNSH: {result['SKNSH']:.3f}")

    # Optimize for HepG2 specificity
    result = tools.optimize_sequence(
        target_celltype='HepG2',
        n_steps=100
    )
    print(f"Best sequence: {result['best_sequence']}")
    print(f"Specificity gap: {result['specificity_gap']:.3f}")
    """)
