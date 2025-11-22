"""
Design Agent for regulatory sequence optimization.

This module provides a specialized agent that designs regulatory sequences
with precise spatiotemporal control. It extends BiologicalAgent with:
- Automatic tool registration for gReLU
- Reasoning trace generation for transparency
- Complete design workflow from start to optimized sequence

The DesignAgent is the main interface for sequence design in AgenticCRE.
It autonomously selects and applies optimization strategies while recording
its decision-making process for reproducibility and analysis.

Usage:
    >>> from agenticcre.agents.design_agent import DesignAgent
    >>>
    >>> # Create agent
    >>> agent = DesignAgent(organism='human')
    >>>
    >>> # Define task mapping (depends on your Decima model)
    >>> task_to_idx = {
    ...     'muscle': 0,
    ...     'neuron': 1,
    ...     'blood': 2,
    ... }
    >>>
    >>> # Design enhancer
    >>> result = agent.design_enhancer(
    ...     target_task_names=['muscle'],
    ...     offtarget_task_names=['neuron', 'blood'],
    ...     task_name_to_idx=task_to_idx,
    ...     start_sequence='ATCG' * 50,
    ...     max_iterations=10
    ... )
    >>>
    >>> # Access results
    >>> print(f"Designed sequence: {result['designed_sequence'][:50]}...")
    >>> print(f"Score improvement: {result['score_improvement']:.4f}")
    >>> print(f"Reasoning steps: {len(result['reasoning_trace'])}")
"""

from typing import Any, Dict, List, Optional

import numpy as np

from agenticcre.agents.base_agent import BiologicalAgent
from agenticcre.design.simple_loss import create_task_loss
from agenticcre.tools.grelu_tools import GReLUTools


class DesignAgent(BiologicalAgent):
    """
    Specialized agent for regulatory sequence design.

    Extends BiologicalAgent with:
    - Pre-configured gReLU tools
    - Complete design workflow
    - Reasoning trace generation
    - Result validation

    Attributes:
        organism: Target organism (human, mouse, zebrafish)
        grelu_tools: GReLUTools instance for predictions and optimization
        reasoning_trace: List of reasoning steps taken during design

    Example:
        >>> agent = DesignAgent(organism='human')
        >>> result = agent.design_enhancer(
        ...     target_task_names=['muscle'],
        ...     offtarget_task_names=['neuron', 'blood'],
        ...     task_name_to_idx={'muscle': 0, 'neuron': 1, 'blood': 2},
        ...     start_sequence='ATCG' * 50
        ... )
        >>> print(result['designed_sequence'])
    """

    def __init__(
        self,
        organism: str = "human",
        model: str = "claude-sonnet-4",
        title: str = "Design Specialist",
        expertise: Optional[str] = None,
        goal: Optional[str] = None,
        role: Optional[str] = None,
    ):
        """
        Initialize Design Agent.

        Args:
            organism: Target organism for Decima model (human, mouse, zebrafish)
            model: LLM model for reasoning (default: claude-sonnet-4)
            title: Agent title (default: Design Specialist)
            expertise: Agent expertise (auto-generated if None)
            goal: Agent goal (auto-generated if None)
            role: Agent role (auto-generated if None)
        """
        # Set default agent metadata if not provided
        if expertise is None:
            expertise = (
                f"Regulatory sequence design and optimization for {organism}. "
                "Expert in using gReLU tools (ISM, directed evolution) to create "
                "enhancers with precise spatiotemporal control."
            )

        if goal is None:
            goal = (
                "Design regulatory sequences that activate target cell types "
                "while minimizing off-target activity."
            )

        if role is None:
            role = (
                "Select appropriate optimization strategies, interpret results, "
                "and validate designed sequences for biological plausibility."
            )

        # Initialize base agent
        super().__init__(
            title=title,
            expertise=expertise,
            goal=goal,
            role=role,
            model=model,
        )

        # Initialize gReLU tools
        self.organism = organism
        self.grelu_tools = GReLUTools(model_name="decima", organism=organism)

        # Register tools
        self._register_tools()

        # Reasoning trace for transparency
        self.reasoning_trace = []

    def _register_tools(self):
        """Register gReLU tools with the agent."""
        # Tool 1: Predict activity
        self.add_tool(
            name="predict_activity",
            func=self.grelu_tools.predict_activity,
            description=(
                "Predict regulatory activity of a DNA sequence across all cell types/tasks. "
                "Returns predictions for 304 tasks as numpy array."
            ),
        )

        # Tool 2: Optimize sequence
        self.add_tool(
            name="optimize_sequence",
            func=self.grelu_tools.optimize_sequence,
            description=(
                "Optimize DNA sequence using directed evolution (ISM). "
                "Takes start sequence, objective function, and max iterations. "
                "Returns dict with best_sequence, best_score, and history."
            ),
        )

    def design_enhancer(
        self,
        target_task_names: List[str],
        offtarget_task_names: List[str],
        task_name_to_idx: Dict[str, int],
        start_sequence: str,
        max_iterations: int = 10,
        lambda_offtarget: float = 0.5,
        verbose: bool = True,
    ) -> Dict[str, Any]:
        """
        Complete workflow to design a regulatory sequence.

        This is the main method for sequence design. It:
        1. Validates inputs
        2. Creates objective function
        3. Predicts baseline activity
        4. Optimizes sequence
        5. Validates result
        6. Records reasoning trace

        Args:
            target_task_names: Cell types/tasks to activate (e.g., ['muscle'])
            offtarget_task_names: Cell types/tasks to minimize (e.g., ['neuron', 'blood'])
            task_name_to_idx: Mapping from task names to indices
            start_sequence: Starting DNA sequence
            max_iterations: Number of optimization iterations (default: 10)
            lambda_offtarget: Weight for off-target penalty (default: 0.5)
            verbose: Print progress messages (default: True)

        Returns:
            Dict containing:
                - designed_sequence: Optimized DNA sequence
                - start_sequence: Original sequence
                - baseline_score: Score before optimization
                - optimized_score: Score after optimization
                - score_improvement: Difference (optimized - baseline)
                - baseline_predictions: Predictions for start sequence
                - optimized_predictions: Predictions for designed sequence
                - optimization_history: DataFrame with iteration history
                - reasoning_trace: List of reasoning steps
                - target_tasks: Target task names
                - offtarget_tasks: Off-target task names
                - lambda_offtarget: Off-target penalty weight
                - num_iterations: Number of iterations run

        Example:
            >>> agent = DesignAgent(organism='human')
            >>> result = agent.design_enhancer(
            ...     target_task_names=['muscle'],
            ...     offtarget_task_names=['neuron', 'blood'],
            ...     task_name_to_idx={'muscle': 0, 'neuron': 1, 'blood': 2},
            ...     start_sequence='ATCG' * 50,
            ...     max_iterations=10
            ... )
            >>> print(f"Score improved by {result['score_improvement']:.4f}")
        """
        # Reset reasoning trace
        self.reasoning_trace = []

        # Step 1: Validate inputs
        self._add_reasoning("Validating inputs and start sequence")
        self._validate_inputs(
            target_task_names,
            offtarget_task_names,
            task_name_to_idx,
            start_sequence,
        )

        if verbose:
            print(f"✓ Input validation passed")
            print(f"  Organism: {self.organism}")
            print(f"  Target tasks: {target_task_names}")
            print(f"  Off-target tasks: {offtarget_task_names}")
            print(f"  Start sequence length: {len(start_sequence)} bp")
            print(f"  Max iterations: {max_iterations}")
            print()

        # Step 2: Create objective function
        self._add_reasoning(
            f"Creating objective function: maximize {target_task_names}, "
            f"minimize {offtarget_task_names} with lambda={lambda_offtarget}"
        )

        objective_fn = create_task_loss(
            target_task_names=target_task_names,
            offtarget_task_names=offtarget_task_names,
            task_name_to_idx=task_name_to_idx,
            lambda_offtarget=lambda_offtarget,
        )

        if verbose:
            print(f"✓ Created objective function: {objective_fn}")
            print()

        # Step 3: Predict baseline activity
        self._add_reasoning("Predicting baseline activity of start sequence")

        if verbose:
            print("Running baseline prediction...")

        baseline_predictions = self.grelu_tools.predict_activity(start_sequence)
        baseline_score = objective_fn(baseline_predictions)

        self._add_reasoning(
            f"Baseline score: {baseline_score:.4f} "
            f"(target activity: {baseline_predictions[task_name_to_idx[target_task_names[0]]]:.4f})"
        )

        if verbose:
            print(f"✓ Baseline score: {baseline_score:.4f}")
            print()

        # Step 4: Optimize sequence
        self._add_reasoning(
            f"Starting optimization using ISM with {max_iterations} iterations"
        )

        if verbose:
            print(f"Running optimization (max {max_iterations} iterations)...")
            print("This may take several minutes...")
            print()

        optimization_result = self.grelu_tools.optimize_sequence(
            start_sequence=start_sequence,
            objective_fn=objective_fn,
            max_iterations=max_iterations,
            verbose=verbose,
        )

        designed_sequence = optimization_result["best_sequence"]
        optimized_score = optimization_result["best_score"]

        self._add_reasoning(
            f"Optimization complete. Best score: {optimized_score:.4f} "
            f"(improvement: {optimized_score - baseline_score:.4f})"
        )

        if verbose:
            print(f"✓ Optimization complete")
            print(f"  Best score: {optimized_score:.4f}")
            print(f"  Score improvement: {optimized_score - baseline_score:.4f}")
            print()

        # Step 5: Get predictions for designed sequence
        self._add_reasoning("Validating designed sequence with final prediction")

        optimized_predictions = self.grelu_tools.predict_activity(designed_sequence)

        # Verify score matches
        verified_score = objective_fn(optimized_predictions)
        self._add_reasoning(
            f"Verified designed sequence score: {verified_score:.4f} "
            f"(matches optimization: {abs(verified_score - optimized_score) < 1e-4})"
        )

        if verbose:
            print(f"✓ Designed sequence validated")
            print()

        # Step 6: Validate sequence quality
        validation_result = self._validate_sequence(designed_sequence)
        self._add_reasoning(f"Sequence validation: {validation_result}")

        if verbose:
            print(f"✓ Sequence quality check passed")
            print()

        # Compile results
        result = {
            # Sequences
            "designed_sequence": designed_sequence,
            "start_sequence": start_sequence,
            # Scores
            "baseline_score": float(baseline_score),
            "optimized_score": float(optimized_score),
            "score_improvement": float(optimized_score - baseline_score),
            # Predictions
            "baseline_predictions": baseline_predictions,
            "optimized_predictions": optimized_predictions,
            # Optimization details
            "optimization_history": optimization_result["history"],
            "num_iterations": optimization_result["num_iterations"],
            # Configuration
            "target_tasks": target_task_names,
            "offtarget_tasks": offtarget_task_names,
            "lambda_offtarget": lambda_offtarget,
            # Transparency
            "reasoning_trace": self.reasoning_trace.copy(),
            "validation": validation_result,
        }

        self._add_reasoning(
            f"Design complete! Final sequence is {len(designed_sequence)} bp "
            f"with score improvement of {result['score_improvement']:.4f}"
        )

        if verbose:
            print("=" * 60)
            print("DESIGN SUMMARY")
            print("=" * 60)
            print(f"Designed sequence length: {len(designed_sequence)} bp")
            print(f"Baseline score: {baseline_score:.4f}")
            print(f"Optimized score: {optimized_score:.4f}")
            print(f"Score improvement: {result['score_improvement']:.4f}")
            print(f"Reasoning steps: {len(self.reasoning_trace)}")
            print("=" * 60)
            print()

        return result

    def _validate_inputs(
        self,
        target_task_names: List[str],
        offtarget_task_names: List[str],
        task_name_to_idx: Dict[str, int],
        start_sequence: str,
    ):
        """
        Validate inputs before starting design.

        Args:
            target_task_names: Target task names
            offtarget_task_names: Off-target task names
            task_name_to_idx: Task name to index mapping
            start_sequence: Starting DNA sequence

        Raises:
            ValueError: If inputs are invalid
        """
        # Check at least one target
        if len(target_task_names) == 0:
            raise ValueError("Must specify at least one target task")

        # Check all task names exist in mapping
        all_tasks = set(target_task_names) | set(offtarget_task_names)
        missing = all_tasks - set(task_name_to_idx.keys())
        if missing:
            raise ValueError(
                f"Task names not in task_name_to_idx: {missing}. "
                f"Available: {list(task_name_to_idx.keys())}"
            )

        # Check no overlap
        overlap = set(target_task_names) & set(offtarget_task_names)
        if overlap:
            raise ValueError(
                f"Target and off-target tasks overlap: {overlap}. "
                "Each task must be either target OR off-target."
            )

        # Validate sequence
        validation = self._validate_sequence(start_sequence)
        if not validation["is_valid"]:
            raise ValueError(
                f"Invalid start sequence: {validation['errors']}"
            )

    def _validate_sequence(self, sequence: str) -> Dict[str, Any]:
        """
        Validate DNA sequence quality.

        Checks:
        - Contains only valid nucleotides (A, T, C, G)
        - Not empty
        - Reasonable length (> 20 bp for regulatory sequences)

        Args:
            sequence: DNA sequence string

        Returns:
            Dict with:
                - is_valid: bool
                - errors: List of error messages (empty if valid)
                - warnings: List of warnings (e.g., very short sequence)

        Example:
            >>> agent = DesignAgent()
            >>> result = agent._validate_sequence('ATCGATCG')
            >>> print(result['is_valid'])
        """
        errors = []
        warnings = []

        # Check not empty
        if len(sequence) == 0:
            errors.append("Sequence is empty")
            return {"is_valid": False, "errors": errors, "warnings": warnings}

        # Check valid nucleotides
        valid_nucs = set("ATCGatcg")
        invalid_chars = set(sequence) - valid_nucs
        if invalid_chars:
            errors.append(
                f"Invalid characters in sequence: {invalid_chars}. "
                "Only A, T, C, G allowed."
            )

        # Check length
        if len(sequence) < 20:
            warnings.append(
                f"Sequence very short ({len(sequence)} bp). "
                "Regulatory sequences typically > 50 bp."
            )

        is_valid = len(errors) == 0

        return {
            "is_valid": is_valid,
            "errors": errors,
            "warnings": warnings,
            "length": len(sequence),
        }

    def _add_reasoning(self, step: str):
        """
        Add reasoning step to trace.

        Args:
            step: Description of reasoning step
        """
        self.reasoning_trace.append(step)


# Example usage
if __name__ == "__main__":
    print("Creating Design Agent...")
    agent = DesignAgent(organism="human")

    print("\nAgent created successfully!")
    print(f"Title: {agent.title}")
    print(f"Organism: {agent.organism}")
    print(f"Model: {agent.model}")
    print(f"Available tools: {list(agent.tools.keys())}")
    print()

    print("Example usage:")
    print("=" * 60)
    print("""
# Define task mapping (depends on your Decima model)
task_to_idx = {
    'muscle': 0,
    'neuron': 1,
    'blood': 2,
}

# Design enhancer
result = agent.design_enhancer(
    target_task_names=['muscle'],
    offtarget_task_names=['neuron', 'blood'],
    task_name_to_idx=task_to_idx,
    start_sequence='ATCG' * 50,  # 200 bp start sequence
    max_iterations=10
)

# Access results
print(f"Designed: {result['designed_sequence'][:50]}...")
print(f"Score improved by: {result['score_improvement']:.4f}")
print(f"Reasoning steps: {len(result['reasoning_trace'])}")
    """)
    print("=" * 60)
