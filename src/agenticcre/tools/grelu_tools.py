"""
gReLU tool wrappers for agent use.

This module provides a uniform interface to gReLU's sequence design and prediction tools.
Agents can use these wrappers without needing to know gReLU's internal APIs.

Key gReLU modules:
- grelu.resources: Model zoo (Enformer, Borzoi, etc.)
- grelu.design: Design algorithms (ISM, directed evolution, MCTS)
- grelu.interpret: Interpretation tools (TF-MoDISco, saliency)
"""

from typing import Any, Callable, Dict, List, Optional

import numpy as np


class GReLUTools:
    """
    Wrapper around gReLU functions for agent use.

    Provides uniform interface and handles common errors.

    Usage:
        tools = GReLUTools(model_name='enformer')
        predictions = tools.predict_activity(sequence)
        variants = tools.ism(sequence)
    """

    def __init__(self, model_name: str = "enformer", organism: str = "human"):
        """
        Initialize gReLU tools.

        Args:
            model_name: Name of model from gReLU model zoo
            organism: Organism (human, mouse, zebrafish, etc.)
        """
        self.model_name = model_name
        self.organism = organism
        self.model = None

    def _load_model(self):
        """Lazy load the Decima model from checkpoint when first needed."""
        if self.model is None:
            try:
                from grelu.lightning import LightningModel
                import torch
                import sys
                import os

                # Checkpoint paths for Decima models
                checkpoint_paths = {
                    'human': '/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0/checkpoints/last.ckpt',
                    'zebrafish': '/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0/checkpoints/last.ckpt',  # Same model, trained for zebrafish
                }

                checkpoint_path = checkpoint_paths.get(self.organism)
                if not checkpoint_path:
                    raise ValueError(
                        f"No checkpoint for organism: {self.organism}. "
                        f"Available: {list(checkpoint_paths.keys())}"
                    )

                # Check if CUDA is available
                device = 'cuda' if torch.cuda.is_available() else 'cpu'

                # Load checkpoint manually (compatible with zebrafish checkpoint format)
                print(f"Loading checkpoint from {checkpoint_path}...")
                ckpt = torch.load(checkpoint_path, map_location='cpu', weights_only=False)

                # Extract model parameters
                state_dict = ckpt['state_dict']
                model_params = ckpt['hyper_parameters']['model_params']
                train_params = ckpt['hyper_parameters']['train_params']
                data_params = ckpt['hyper_parameters'].get('data_params', {})

                # Add decima source to path if needed
                decima_src = '/hpc/mydata/mathias.voges/Projects/research/seq2fun/step/decima-main/src/decima/'
                if decima_src not in sys.path:
                    sys.path.insert(0, decima_src)

                # Import after adding to path
                from lightning import LightningModel as DecimaLightningModel

                # Initialize model with parameters
                self.model = DecimaLightningModel(model_params, train_params, data_params)
                self.model.load_state_dict(state_dict)
                self.model = self.model.to(device)
                self.model.eval()

                # Freeze parameters
                for param in self.model.parameters():
                    param.requires_grad = False

                print(f"✓ Loaded Decima model for {self.organism}")
                print(f"  Checkpoint: {checkpoint_path}")
                print(f"  Device: {device}")
                print(f"  Output: 304 tasks/tracks")

            except ImportError as e:
                raise ImportError(
                    f"gReLU not installed or import failed: {e}\n"
                    "Install from: /hpc/projects/data.science/yangjoon.kim/github_repos/gReLU"
                )
            except Exception as e:
                raise RuntimeError(
                    f"Failed to load Decima model from {checkpoint_path}: {e}"
                )

    def predict_activity(self, sequence: str, return_numpy: bool = True) -> np.ndarray:
        """
        Predict regulatory activity of sequence using Decima model.

        Args:
            sequence: DNA sequence string
            return_numpy: If True, return numpy array; if False, return torch tensor

        Returns:
            Activity predictions, shape: (304,) or (304, n_bins)
            304 = number of tasks/tracks predicted by Decima
        """
        self._load_model()

        from grelu.data.dataset import SeqDataset
        import torch

        # Create dataset with single sequence
        ds = SeqDataset([sequence])

        # Predict
        # Note: devices should be [0] for first GPU, or 'cpu' for CPU
        if torch.cuda.is_available():
            devices = [0]  # Use GPU 0
        else:
            devices = 'cpu'

        predictions = self.model.predict_on_dataset(
            dataset=ds,
            devices=devices,
            num_workers=1,
            batch_size=1,
        )

        if return_numpy:
            predictions = predictions.cpu().numpy()

        # Squeeze batch dimension: (1, 304, ...) -> (304, ...)
        predictions = predictions.squeeze(0)

        return predictions

    def optimize_sequence(
        self,
        start_sequence: str,
        objective_fn: Callable,
        max_iterations: int = 10,
        verbose: bool = True
    ) -> Dict[str, Any]:
        """
        Optimize sequence using directed evolution via ISM.

        This wraps gReLU's evolve() function for agent use.

        Args:
            start_sequence: Starting DNA sequence
            objective_fn: Function that takes predictions (np.ndarray) and returns score to maximize
            max_iterations: Number of evolution iterations
            verbose: Print progress

        Returns:
            Dict with:
                - best_sequence: Optimized sequence
                - best_score: Best objective score achieved
                - history: DataFrame with evolution history
                - num_iterations: Number of iterations run

        Example:
            >>> def loss_fn(predictions):
            ...     return predictions[0] - predictions[1].mean()  # Maximize task 0, minimize task 1
            >>> result = grelu.optimize_sequence('ATCG'*50, loss_fn, max_iterations=10)
        """
        self._load_model()

        from grelu.design import evolve
        import pandas as pd
        import torch

        # Create prediction transform that applies objective function
        class ObjectiveTransform(torch.nn.Module):
            def __init__(self, objective_fn):
                super().__init__()
                self.objective_fn = objective_fn

            def forward(self, predictions):
                """Apply objective to each prediction."""
                # predictions shape: (batch, n_tasks) or (batch, n_tasks, n_bins)
                scores = []
                for pred in predictions:
                    # Convert to numpy for objective function
                    pred_np = pred.cpu().numpy() if torch.is_tensor(pred) else pred
                    score = self.objective_fn(pred_np)
                    scores.append(score)

                return torch.tensor(scores, dtype=torch.float32)

        pred_transform = ObjectiveTransform(objective_fn)

        # Run directed evolution using ISM
        results = evolve(
            seqs=[start_sequence],
            model=self.model,
            method='ism',  # In silico mutagenesis
            prediction_transform=pred_transform,
            max_iter=max_iterations,
            verbose=verbose,
            return_seqs='all',
            return_preds=True
        )

        # Extract best sequence
        best_idx = results['prediction_score'].idxmax()
        best_row = results.loc[best_idx]

        # Get final sequence
        # The evolve function returns variants, we need to reconstruct the sequence
        best_sequence = best_row.get('sequence', start_sequence)

        return {
            'best_sequence': best_sequence,
            'best_score': float(best_row['prediction_score']),
            'history': results,
            'num_iterations': max_iterations
        }

    def ism(
        self, sequence: str, positions: Optional[List[int]] = None
    ) -> Dict[str, Any]:
        """
        In silico mutagenesis - fast local optimization.

        Tests all single nucleotide variants and returns their predicted effects.

        Args:
            sequence: DNA sequence to mutate
            positions: Specific positions to mutate (default: all)

        Returns:
            DataFrame with columns: position, original_nt, mutant_nt, effect_size
        """
        # TODO: Implement ISM using gReLU
        # from grelu import design
        # return design.in_silico_mutagenesis(
        #     sequence=sequence,
        #     model=self.model,
        #     positions=positions
        # )
        raise NotImplementedError(
            "ISM not yet implemented. "
            "Will use grelu.design.in_silico_mutagenesis"
        )

    def directed_evolution(
        self,
        sequence: str,
        objective_fn: Callable,
        num_rounds: int = 5,
        population_size: int = 100,
    ) -> str:
        """
        Directed evolution - large sequence search space.

        Iteratively mutates and selects sequences to optimize objective.

        Args:
            sequence: Starting sequence
            objective_fn: Function to maximize (takes sequence, returns score)
            num_rounds: Number of evolution rounds
            population_size: Population size per round

        Returns:
            Optimized sequence
        """
        # TODO: Implement directed evolution using gReLU
        # from grelu import design
        # return design.evolve(
        #     sequence=sequence,
        #     model=self.model,
        #     objective_fn=objective_fn,
        #     num_rounds=num_rounds,
        #     population_size=population_size
        # )
        raise NotImplementedError(
            "Directed evolution not yet implemented. " "Will use grelu.design.evolve"
        )

    def find_motifs(self, sequences: List[str]) -> Dict[str, Any]:
        """
        Discover motifs in sequences using TF-MoDISco.

        Args:
            sequences: List of DNA sequences

        Returns:
            Dict with discovered motifs and their properties
        """
        # TODO: Implement motif discovery using gReLU
        # from grelu import interpret
        # return interpret.tfmodisco(model=self.model, sequences=sequences)
        raise NotImplementedError(
            "Motif discovery not yet implemented. "
            "Will use grelu.interpret.tfmodisco"
        )


# Example usage and registration with agent
if __name__ == "__main__":
    # Create gReLU tools
    grelu_tools = GReLUTools(model_name="enformer")

    # These tools can be registered with an agent:
    # from agenticcre.agents.base_agent import BiologicalAgent
    #
    # agent = BiologicalAgent(
    #     title="Design Specialist",
    #     expertise="Sequence optimization",
    #     goal="Design enhancers",
    #     role="Apply gReLU tools"
    # )
    #
    # agent.add_tool(
    #     name='ism',
    #     func=grelu_tools.ism,
    #     description='Fast in silico mutagenesis for local optimization'
    # )
    #
    # agent.add_tool(
    #     name='directed_evolution',
    #     func=grelu_tools.directed_evolution,
    #     description='Directed evolution for large sequence search space'
    # )

    print("gReLU tools wrapper created successfully")
    print("\nAvailable methods:")
    print("  - predict_activity: Predict regulatory activity")
    print("  - ism: In silico mutagenesis")
    print("  - directed_evolution: Directed evolution")
    print("  - find_motifs: Motif discovery")
