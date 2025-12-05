"""
Meta-Agent for coordinating regulatory element design workflows.

The Meta-Agent is the top-level orchestrator that:
1. Takes high-level user goals (natural language)
2. Uses TaskPlanner to decompose into subtasks
3. Discovers and selects appropriate tools
4. Coordinates specialist agents (Atlas, Design, Validation)
5. Handles failures and adapts strategy
6. Aggregates results and generates reports

This implements the "plan-then-act" paradigm from 2025 agent research,
with dynamic replanning when subtasks fail.

Example:
    >>> meta = MetaAgent()
    >>>
    >>> # Natural language goal
    >>> result = meta.design(
    ...     "Design myotome enhancer at 16hpf with high specificity, avoid brain/heart"
    ... )
    >>>
    >>> # Access results
    >>> print(result.designed_sequence)
    >>> print(result.reasoning_trace)
    >>> print(result.plan)
"""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
import json
from pathlib import Path

from agenticcre.agents.base_agent import BiologicalAgent
from agenticcre.planning.task_planner import TaskPlanner, ExecutionPlan, DesignGoal
from agenticcre.tools.tool_discovery import ToolRegistry, ToolDiscovery


@dataclass
class DesignResult:
    """
    Complete results from a Meta-Agent design workflow.

    Attributes:
        goal: Original design goal
        plan: Execution plan that was followed
        designed_sequence: Final optimized sequence
        baseline_sequence: Starting sequence
        scores: Dict of scores (baseline, optimized, improvement)
        predictions: Activity predictions
        validation: Validation results
        reasoning_trace: Complete reasoning trace from all steps
        subtask_results: Results from individual subtasks
        success: Whether design succeeded
        error_message: Error message if failed
    """
    goal: DesignGoal
    plan: ExecutionPlan
    designed_sequence: Optional[str] = None
    baseline_sequence: Optional[str] = None
    scores: Dict[str, float] = field(default_factory=dict)
    predictions: Dict[str, Any] = field(default_factory=dict)
    validation: Dict[str, Any] = field(default_factory=dict)
    reasoning_trace: List[str] = field(default_factory=list)
    subtask_results: Dict[str, Any] = field(default_factory=dict)
    success: bool = False
    error_message: Optional[str] = None


class MetaAgent(BiologicalAgent):
    """
    Meta-Agent for orchestrating complete regulatory element design workflows.

    The Meta-Agent:
    - Understands natural language design goals
    - Plans multi-step workflows
    - Coordinates specialist agents
    - Handles failures and replans
    - Maintains full transparency via reasoning traces

    This is the main entry point for users. Instead of manually writing
    scripts, users can simply describe what they want:

        "Design a muscle-specific enhancer at 16 hours post fertilization"

    The Meta-Agent will:
    1. Parse the goal
    2. Create a plan
    3. Execute the plan
    4. Return results with full reasoning trace

    Usage:
        >>> meta = MetaAgent(organism="zebrafish")
        >>>
        >>> # Simple natural language interface
        >>> result = meta.design(
        ...     "Design myotome enhancer at 16hpf with high specificity"
        ... )
        >>>
        >>> # Or use structured goal
        >>> goal = DesignGoal(
        ...     target_celltype="myotome",
        ...     timepoint="16hpf",
        ...     offtarget_celltypes=["brain", "heart"],
        ...     signal_to_noise="high"
        ... )
        >>> result = meta.design(goal)
        >>>
        >>> # Access results
        >>> print(f"Success: {result.success}")
        >>> print(f"Sequence: {result.designed_sequence[:50]}...")
        >>> print(f"Score improvement: {result.scores['improvement']:.4f}")
        >>>
        >>> # Inspect reasoning
        >>> for step in result.reasoning_trace:
        ...     print(f"- {step}")
    """

    def __init__(
        self,
        organism: str = "zebrafish",
        model: str = "claude-sonnet-4-5-20250929",
        tool_registry: Optional[ToolRegistry] = None,
        verbose: bool = True
    ):
        """
        Initialize Meta-Agent.

        Args:
            organism: Target organism (zebrafish, human, mouse)
            model: Claude model for reasoning (default: claude-sonnet-4)
            tool_registry: Optional ToolRegistry (creates default if None)
            verbose: Print progress messages
        """
        super().__init__(
            title="Meta-Agent",
            expertise=(
                f"High-level coordination of regulatory element design workflows for {organism}. "
                "Expert in task decomposition, tool selection, multi-agent orchestration, "
                "and adaptive replanning when subtasks fail."
            ),
            goal=(
                "Transform user goals into designed regulatory sequences through "
                "intelligent orchestration of specialist agents and tools."
            ),
            role=(
                "Understand user intent, plan workflows, coordinate specialists, "
                "handle failures, and deliver complete results with reasoning traces."
            ),
            model=model
        )

        self.organism = organism
        self.verbose = verbose

        # Initialize planner and tool discovery
        self.planner = TaskPlanner(model=model)

        if tool_registry is None:
            tool_registry = ToolRegistry()
            tool_registry.register_local_tools()
            tool_registry.register_external_tools()

        self.tool_registry = tool_registry
        self.tool_discovery = ToolDiscovery(tool_registry)

        # Workflow state (populated during execution)
        self.workflow_state: Dict[str, Any] = {}

    def design(
        self,
        goal_or_text: Any,
        max_replanning_attempts: int = 2
    ) -> DesignResult:
        """
        Main entry point: Design a regulatory element from natural language goal.

        This method orchestrates the complete workflow:
        1. Parse goal (if text) or use structured goal
        2. Create execution plan
        3. Execute plan step-by-step
        4. Handle failures with replanning
        5. Return complete results

        Args:
            goal_or_text: Either:
                         - Natural language string (e.g., "Design muscle enhancer at 16hpf")
                         - DesignGoal object (structured parameters)
            max_replanning_attempts: How many times to replan if subtasks fail

        Returns:
            DesignResult with sequence, scores, predictions, reasoning trace

        Example:
            >>> meta = MetaAgent(organism="zebrafish")
            >>>
            >>> # Natural language
            >>> result = meta.design(
            ...     "Design myotome enhancer at 16hpf, avoid brain and heart"
            ... )
            >>>
            >>> # Structured goal
            >>> goal = DesignGoal(
            ...     target_celltype="myotome",
            ...     timepoint="16hpf",
            ...     offtarget_celltypes=["brain", "heart"]
            ... )
            >>> result = meta.design(goal)
        """
        # Step 1: Parse goal
        if isinstance(goal_or_text, str):
            if self.verbose:
                print("=" * 70)
                print("PARSING DESIGN GOAL")
                print("=" * 70)
                print(f"Input: {goal_or_text}")
                print()

            goal = self.planner.parse_goal(goal_or_text, organism=self.organism)

            if self.verbose:
                print("Parsed goal:")
                print(f"  Target: {goal.target_celltype} at {goal.timepoint}")
                print(f"  Off-targets: {', '.join(goal.offtarget_celltypes)}")
                print(f"  S/N: {goal.signal_to_noise}")
                print(f"  Dynamics: {goal.temporal_dynamics}")
                print(f"  Element type: {goal.element_type}")
                print()
        else:
            goal = goal_or_text

        # Initialize result
        result = DesignResult(goal=goal, plan=None)
        result.reasoning_trace.append(f"Meta-Agent initialized for {self.organism}")
        result.reasoning_trace.append(
            f"Goal: Design {goal.element_type} for {goal.target_celltype} at {goal.timepoint}"
        )

        # Step 2: Create execution plan
        if self.verbose:
            print("=" * 70)
            print("CREATING EXECUTION PLAN")
            print("=" * 70)

        try:
            plan = self.planner.create_plan(goal)
            result.plan = plan

            if self.verbose:
                print(f"Complexity: {plan.estimated_complexity}")
                print(f"Required tools: {', '.join(plan.required_tools)}")
                print(f"Subtasks: {len(plan.subtasks)}")
                print()
                for i, subtask in enumerate(plan.subtasks, 1):
                    print(f"{i}. {subtask.name} ({subtask.tool})")
                print()

            result.reasoning_trace.append(f"Plan created: {len(plan.subtasks)} subtasks")
            result.reasoning_trace.append(f"Estimated complexity: {plan.estimated_complexity}")

        except Exception as e:
            result.success = False
            result.error_message = f"Failed to create plan: {e}"
            result.reasoning_trace.append(f"ERROR: {result.error_message}")
            return result

        # Step 3: Execute plan
        if self.verbose:
            print("=" * 70)
            print("EXECUTING PLAN")
            print("=" * 70)
            print()

        replanning_attempts = 0

        while replanning_attempts <= max_replanning_attempts:
            try:
                # Execute all subtasks
                for i, subtask in enumerate(plan.subtasks, 1):
                    if self.verbose:
                        print(f"[{i}/{len(plan.subtasks)}] {subtask.name}")
                        print(f"  Tool: {subtask.tool}")
                        print(f"  Rationale: {subtask.rationale}")
                        print()

                    result.reasoning_trace.append(
                        f"Executing subtask {i}/{len(plan.subtasks)}: {subtask.name}"
                    )

                    # Execute subtask
                    subtask_result = self._execute_subtask(subtask, result)

                    # Store result
                    result.subtask_results[subtask.name] = subtask_result

                    # Check if failed
                    if isinstance(subtask_result, dict) and subtask_result.get("error"):
                        if subtask.optional:
                            result.reasoning_trace.append(
                                f"Optional subtask {subtask.name} failed, continuing..."
                            )
                            continue
                        else:
                            raise RuntimeError(
                                f"Subtask {subtask.name} failed: {subtask_result['error']}"
                            )

                    if self.verbose:
                        print(f"  ✓ Completed")
                        print()

                # If we get here, all subtasks succeeded
                result.success = True
                break

            except RuntimeError as e:
                result.reasoning_trace.append(f"Execution failed: {e}")

                if replanning_attempts < max_replanning_attempts:
                    replanning_attempts += 1

                    if self.verbose:
                        print("=" * 70)
                        print(f"REPLANNING (Attempt {replanning_attempts}/{max_replanning_attempts})")
                        print("=" * 70)
                        print(f"Reason: {e}")
                        print()

                    result.reasoning_trace.append(
                        f"Replanning attempt {replanning_attempts}/{max_replanning_attempts}"
                    )

                    # Replan
                    try:
                        plan = self.planner.replan(
                            plan,
                            failed_subtask=subtask.name,
                            error_message=str(e)
                        )
                        result.plan = plan

                        if self.verbose:
                            print("New plan:")
                            for i, st in enumerate(plan.subtasks, 1):
                                print(f"{i}. {st.name} ({st.tool})")
                            print()

                        result.reasoning_trace.append(f"Replanned with {len(plan.subtasks)} subtasks")
                    except Exception as replan_error:
                        result.success = False
                        result.error_message = f"Replanning failed: {replan_error}"
                        result.reasoning_trace.append(f"ERROR: {result.error_message}")
                        return result
                else:
                    result.success = False
                    result.error_message = f"Max replanning attempts reached. Last error: {e}"
                    result.reasoning_trace.append(f"ERROR: {result.error_message}")
                    return result

        # Step 4: Aggregate results
        if result.success:
            if self.verbose:
                print("=" * 70)
                print("DESIGN COMPLETE")
                print("=" * 70)
                print()

            result.reasoning_trace.append("Design workflow completed successfully")

            # Extract key results from subtask_results
            # (These would be populated by actual tool executions)
            if "sequence_optimization" in result.subtask_results:
                opt_result = result.subtask_results["sequence_optimization"]
                if isinstance(opt_result, dict):
                    result.designed_sequence = opt_result.get("best_sequence")
                    result.baseline_sequence = opt_result.get("start_sequence")
                    result.scores = {
                        "baseline": opt_result.get("baseline_score", 0),
                        "optimized": opt_result.get("best_score", 0),
                        "improvement": opt_result.get("improvement", 0)
                    }

            if self.verbose:
                if result.designed_sequence:
                    print(f"Designed sequence: {result.designed_sequence[:50]}...")
                    print(f"Score improvement: {result.scores.get('improvement', 0):.4f}")
                print()
                print(f"Reasoning trace: {len(result.reasoning_trace)} steps")
                print()

        return result

    def _execute_subtask(
        self,
        subtask: Any,
        result: DesignResult
    ) -> Any:
        """
        Execute a single subtask.

        This is a placeholder that would dispatch to actual tools/agents.
        In a full implementation, this would:
        1. Load the appropriate tool
        2. Prepare inputs from workflow_state
        3. Execute the tool
        4. Update workflow_state with outputs

        Args:
            subtask: Subtask to execute
            result: DesignResult to update

        Returns:
            Subtask execution result

        Note:
            This is a skeleton implementation. Full implementation would
            integrate with actual DesignAgent, AtlasAgent, etc.
        """
        # Placeholder: In full implementation, this would dispatch to real tools
        # For now, return mock result to demonstrate the flow

        result.reasoning_trace.append(
            f"  Tool: {subtask.tool}, Inputs: {subtask.inputs}, Outputs: {subtask.outputs}"
        )

        # Mock result
        return {
            "subtask": subtask.name,
            "tool": subtask.tool,
            "status": "completed",
            "note": "Placeholder - full implementation would call actual tool here"
        }

    def export_results(
        self,
        result: DesignResult,
        output_dir: Path,
        formats: List[str] = ["fasta", "json", "txt"]
    ):
        """
        Export design results to files.

        Args:
            result: DesignResult to export
            output_dir: Directory to save files
            formats: List of formats to export
                    Options: "fasta", "json", "txt", "csv"

        Creates:
            - designed_sequence.fasta: FASTA format sequence
            - results.json: Complete results as JSON
            - reasoning_trace.txt: Human-readable reasoning trace
            - scores.csv: Scores table

        Example:
            >>> result = meta.design("Design myotome enhancer at 16hpf")
            >>> meta.export_results(result, Path("outputs/myotome_design"))
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # FASTA
        if "fasta" in formats and result.designed_sequence:
            fasta_path = output_dir / "designed_sequence.fasta"
            with open(fasta_path, 'w') as f:
                header = f">{result.goal.target_celltype}_{result.goal.timepoint}_{result.goal.element_type}"
                f.write(f"{header}\n")
                f.write(f"{result.designed_sequence}\n")

        # JSON
        if "json" in formats:
            json_path = output_dir / "results.json"
            with open(json_path, 'w') as f:
                # Convert result to dict (simplified)
                result_dict = {
                    "goal": {
                        "target_celltype": result.goal.target_celltype,
                        "timepoint": result.goal.timepoint,
                        "offtarget_celltypes": result.goal.offtarget_celltypes,
                        "signal_to_noise": result.goal.signal_to_noise,
                        "temporal_dynamics": result.goal.temporal_dynamics,
                        "organism": result.goal.organism
                    },
                    "designed_sequence": result.designed_sequence,
                    "baseline_sequence": result.baseline_sequence,
                    "scores": result.scores,
                    "success": result.success,
                    "error_message": result.error_message,
                    "reasoning_trace": result.reasoning_trace
                }
                json.dump(result_dict, f, indent=2)

        # Reasoning trace (txt)
        if "txt" in formats:
            txt_path = output_dir / "reasoning_trace.txt"
            with open(txt_path, 'w') as f:
                f.write("=" * 70 + "\n")
                f.write("META-AGENT REASONING TRACE\n")
                f.write("=" * 70 + "\n\n")
                for i, step in enumerate(result.reasoning_trace, 1):
                    f.write(f"{i}. {step}\n")

        # Scores (csv)
        if "csv" in formats and result.scores:
            csv_path = output_dir / "scores.csv"
            with open(csv_path, 'w') as f:
                f.write("metric,value\n")
                for metric, value in result.scores.items():
                    f.write(f"{metric},{value}\n")

        if self.verbose:
            print(f"Results exported to: {output_dir}")


# Example usage
if __name__ == "__main__":
    print("=" * 70)
    print("META-AGENT DEMO")
    print("=" * 70)
    print()

    # Create Meta-Agent
    meta = MetaAgent(organism="zebrafish", verbose=True)

    # Natural language design goal
    goal_text = (
        "Design a muscle-specific enhancer at 16 hours post fertilization "
        "with high specificity, avoiding brain and heart"
    )

    print("Design goal:")
    print(f"  {goal_text}")
    print()

    # Note: This requires actual tool implementations
    # For now, it demonstrates the workflow structure
    result = meta.design(goal_text)

    print()
    print("=" * 70)
    print("RESULTS SUMMARY")
    print("=" * 70)
    print(f"Success: {result.success}")
    if result.error_message:
        print(f"Error: {result.error_message}")
    print(f"Reasoning steps: {len(result.reasoning_trace)}")
    print(f"Subtasks executed: {len(result.subtask_results)}")
    print()

    # Export results
    # meta.export_results(result, Path("outputs/demo_design"))
