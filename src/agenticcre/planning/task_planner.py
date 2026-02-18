"""
Task Planner for decomposing high-level design goals into executable subtasks.

This module implements Chain-of-Thought (CoT) reasoning for task decomposition,
using LLM API to:
1. Parse user goals (celltype, timepoint, S/N ratio, dynamics)
2. Break down into subtasks (atlas query, initialization, optimization, validation)
3. Select appropriate tools for each subtask
4. Generate structured execution plan

Supports multiple LLM providers via the backend abstraction layer.

Based on 2025 agent planning research (TDAG, Routine, plan-then-act paradigm).
"""

import json
from typing import Any, Dict, List, Optional, Tuple, TYPE_CHECKING
from dataclasses import dataclass, asdict

if TYPE_CHECKING:
    from agenticcre.llm import LLMBackend


@dataclass
class DesignGoal:
    """
    Structured representation of a regulatory element design goal.

    Attributes:
        target_celltype: Primary cell type to activate (e.g., "myotome")
        timepoint: Developmental stage (e.g., "16hpf")
        offtarget_celltypes: Cell types to minimize (e.g., ["brain", "heart"])
        signal_to_noise: Desired S/N ratio ("low", "medium", "high")
        temporal_dynamics: Expression pattern ("sustained", "increasing", "decreasing", "pulse")
        organism: Target organism (e.g., "zebrafish", "human")
        element_type: Type of regulatory element ("enhancer", "promoter", "silencer")
        additional_constraints: Optional dict of extra requirements
    """
    target_celltype: str
    timepoint: str
    offtarget_celltypes: List[str]
    signal_to_noise: str = "high"  # low, medium, high
    temporal_dynamics: str = "sustained"  # sustained, increasing, decreasing, pulse
    organism: str = "zebrafish"
    element_type: str = "enhancer"
    additional_constraints: Optional[Dict[str, Any]] = None


@dataclass
class Subtask:
    """
    A single subtask in the execution plan.

    Attributes:
        name: Subtask identifier (e.g., "atlas_query", "initialize_sequence")
        description: What this subtask does
        tool: Which tool to use (e.g., "AtlasAgent", "DesignAgent")
        inputs: Required inputs (keys in the workflow state)
        outputs: What this subtask produces
        optional: Whether this subtask can be skipped
        rationale: Why this subtask is needed (from reasoning)
    """
    name: str
    description: str
    tool: str
    inputs: List[str]
    outputs: List[str]
    optional: bool = False
    rationale: str = ""


@dataclass
class ExecutionPlan:
    """
    Structured execution plan for a design goal.

    Attributes:
        goal: Original design goal
        subtasks: Ordered list of subtasks to execute
        reasoning_trace: LLM's reasoning about task decomposition
        estimated_complexity: Complexity assessment ("simple", "medium", "complex")
        required_tools: Set of tools needed
    """
    goal: DesignGoal
    subtasks: List[Subtask]
    reasoning_trace: str
    estimated_complexity: str
    required_tools: List[str]


class TaskPlanner:
    """
    Plans and decomposes regulatory element design tasks using LLM reasoning.

    This class uses LLM API to:
    1. Parse natural language design goals into structured DesignGoal objects
    2. Decompose goals into subtasks with tool selection
    3. Generate executable plans with reasoning traces

    Supports multiple LLM providers via the backend abstraction layer.

    The planner uses Chain-of-Thought prompting to ensure transparent,
    step-by-step reasoning about task decomposition.

    Usage:
        >>> planner = TaskPlanner()
        >>>
        >>> # Natural language input
        >>> goal_text = "Design a myotome enhancer at 16hpf with high specificity"
        >>> goal = planner.parse_goal(goal_text)
        >>>
        >>> # Generate execution plan
        >>> plan = planner.create_plan(goal)
        >>>
        >>> # Inspect plan
        >>> for subtask in plan.subtasks:
        ...     print(f"{subtask.name}: {subtask.description}")
        ...     print(f"  Tool: {subtask.tool}")
        ...     print(f"  Rationale: {subtask.rationale}")

        >>> # Use a different provider
        >>> planner = TaskPlanner(provider="openai", model="gpt-4-turbo")
    """

    def __init__(
        self,
        model: str = "claude-sonnet-4-5-20250929",
        provider: Optional[str] = None,
        backend: Optional["LLMBackend"] = None,
    ):
        """
        Initialize TaskPlanner.

        Args:
            model: LLM model to use for reasoning (default: claude-sonnet-4-5-20250929)
            provider: LLM provider ("claude", "openai", "ollama"). Auto-detected if None.
            backend: Pre-configured LLMBackend instance (for testing/advanced use)
        """
        self.model = model
        self._backend: Optional["LLMBackend"] = None

        # Initialize backend
        if backend is not None:
            self._backend = backend
        else:
            self._provider = provider
            # Lazy initialization - will be created on first use

    @property
    def backend(self) -> "LLMBackend":
        """Lazy load LLM backend."""
        if self._backend is None:
            from agenticcre.llm import create_backend, get_backend_from_model

            if self._provider is not None:
                self._backend = create_backend(
                    provider=self._provider,
                    model=self.model,
                )
            else:
                self._backend = get_backend_from_model(model=self.model)
        return self._backend

    def parse_goal(self, goal_text: str, organism: str = "zebrafish") -> DesignGoal:
        """
        Parse natural language design goal into structured DesignGoal.

        Uses Claude to extract:
        - Target celltype
        - Timepoint
        - Off-target celltypes
        - S/N ratio requirement
        - Temporal dynamics

        Args:
            goal_text: Natural language description of design goal
                       Examples:
                       - "Design myotome enhancer at 16hpf with high specificity"
                       - "Create muscle-specific promoter at 12hpf, avoid brain/heart"
                       - "Enhancer for increasing expression in neurons from 10-14hpf"
            organism: Target organism (default: zebrafish)

        Returns:
            DesignGoal object with structured parameters

        Example:
            >>> planner = TaskPlanner()
            >>> goal = planner.parse_goal(
            ...     "Design myotome enhancer at 16hpf with high S/N, avoid brain"
            ... )
            >>> print(goal.target_celltype)  # "myotome"
            >>> print(goal.signal_to_noise)   # "high"
        """
        prompt = f"""You are a regulatory genomics expert. Parse this design goal into structured parameters.

Design goal: "{goal_text}"
Organism: {organism}

Extract the following information:
1. target_celltype: Primary cell type to activate
2. timepoint: Developmental stage (e.g., "16hpf", "10-12hpf")
3. offtarget_celltypes: Cell types to minimize (list)
4. signal_to_noise: Desired specificity ("low", "medium", "high")
5. temporal_dynamics: Expression pattern ("sustained", "increasing", "decreasing", "pulse")
6. element_type: Type of element ("enhancer", "promoter", "silencer")

Guidelines:
- If off-target celltypes not mentioned, infer common ones (e.g., brain, heart for muscle)
- If S/N not specified, default to "high"
- If temporal dynamics not specified, default to "sustained"
- If element type not specified, default to "enhancer"

Respond in JSON format:
{{
    "target_celltype": "...",
    "timepoint": "...",
    "offtarget_celltypes": ["...", "..."],
    "signal_to_noise": "...",
    "temporal_dynamics": "...",
    "element_type": "..."
}}"""

        response = self.backend.chat(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1024,
            temperature=0.3,  # Lower temperature for structured extraction
        )

        # Parse JSON response
        response_text = response.text
        parsed = self._extract_json(response_text)

        return DesignGoal(
            target_celltype=parsed["target_celltype"],
            timepoint=parsed["timepoint"],
            offtarget_celltypes=parsed["offtarget_celltypes"],
            signal_to_noise=parsed.get("signal_to_noise", "high"),
            temporal_dynamics=parsed.get("temporal_dynamics", "sustained"),
            organism=organism,
            element_type=parsed.get("element_type", "enhancer")
        )

    def create_plan(
        self,
        goal: DesignGoal,
        available_tools: Optional[List[str]] = None
    ) -> ExecutionPlan:
        """
        Create execution plan by decomposing goal into subtasks.

        Uses Chain-of-Thought reasoning to:
        1. Assess task complexity
        2. Identify required data/resources
        3. Break down into subtasks
        4. Select appropriate tools
        5. Order subtasks for execution

        Args:
            goal: Structured design goal
            available_tools: List of available tool names (optional)
                            If None, uses default AgenticCRE tools

        Returns:
            ExecutionPlan with ordered subtasks and reasoning trace

        Example:
            >>> goal = DesignGoal(
            ...     target_celltype="myotome",
            ...     timepoint="16hpf",
            ...     offtarget_celltypes=["brain", "heart"],
            ...     signal_to_noise="high"
            ... )
            >>> plan = planner.create_plan(goal)
            >>> print(f"Complexity: {plan.estimated_complexity}")
            >>> print(f"Number of subtasks: {len(plan.subtasks)}")
        """
        if available_tools is None:
            available_tools = self._get_default_tools()

        # Build prompt for task decomposition
        tools_description = "\n".join(f"- {tool}" for tool in available_tools)

        prompt = f"""You are an expert at planning regulatory element design workflows.

DESIGN GOAL:
{self._format_goal(goal)}

AVAILABLE TOOLS:
{tools_description}

TASK: Create a step-by-step execution plan to achieve this design goal.

Use Chain-of-Thought reasoning:
1. Assess complexity (simple/medium/complex)
2. What data/resources do we need?
3. What are the key subtasks?
4. Which tool is best for each subtask?
5. What's the optimal execution order?
6. Are any subtasks optional?

Common subtasks for regulatory element design:
- Atlas query: Find cell-type markers and expression patterns
- Similarity computation: Calculate cell-type regulatory similarities
- Sequence initialization: Get starting sequence (from genes, motifs, or random)
- Loss function design: Create objective based on targets/off-targets
- Sequence optimization: Run directed evolution/ISM/MCTS
- Validation: Predict activity and check biological plausibility
- Interpretation: Identify key motifs/TFs

Respond in JSON format:
{{
    "reasoning_trace": "Step-by-step reasoning about task decomposition...",
    "estimated_complexity": "simple|medium|complex",
    "subtasks": [
        {{
            "name": "subtask_identifier",
            "description": "What this subtask does",
            "tool": "Which tool to use",
            "inputs": ["required_input_1", "required_input_2"],
            "outputs": ["output_1", "output_2"],
            "optional": false,
            "rationale": "Why this subtask is needed"
        }}
    ]
}}"""

        response = self.backend.chat(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=4096,
            temperature=0.7,  # Higher temperature for creative planning
        )

        # Parse response
        response_text = response.text
        parsed = self._extract_json(response_text)

        # Build ExecutionPlan
        subtasks = [
            Subtask(
                name=st["name"],
                description=st["description"],
                tool=st["tool"],
                inputs=st["inputs"],
                outputs=st["outputs"],
                optional=st.get("optional", False),
                rationale=st.get("rationale", "")
            )
            for st in parsed["subtasks"]
        ]

        required_tools = list(set(st.tool for st in subtasks))

        return ExecutionPlan(
            goal=goal,
            subtasks=subtasks,
            reasoning_trace=parsed["reasoning_trace"],
            estimated_complexity=parsed["estimated_complexity"],
            required_tools=required_tools
        )

    def replan(
        self,
        original_plan: ExecutionPlan,
        failed_subtask: str,
        error_message: str
    ) -> ExecutionPlan:
        """
        Create alternative plan when a subtask fails.

        Uses reasoning to:
        1. Understand why the subtask failed
        2. Propose alternative approaches
        3. Modify the plan to avoid the failure

        Args:
            original_plan: The plan that failed
            failed_subtask: Name of subtask that failed
            error_message: Error message from the failure

        Returns:
            Modified ExecutionPlan with alternative approach

        Example:
            >>> # Original plan failed at optimization step
            >>> new_plan = planner.replan(
            ...     original_plan,
            ...     failed_subtask="sequence_optimization",
            ...     error_message="Optimization stuck in local minimum"
            ... )
        """
        prompt = f"""A regulatory element design workflow has failed. Create an alternative plan.

ORIGINAL GOAL:
{self._format_goal(original_plan.goal)}

ORIGINAL PLAN:
{self._format_plan(original_plan)}

FAILURE:
- Failed subtask: {failed_subtask}
- Error: {error_message}

TASK: Propose an alternative plan that addresses this failure.

Consider:
1. Why did this subtask fail?
2. What alternative approach could work?
3. Should we modify earlier subtasks?
4. Should we use different tools?
5. Are there additional subtasks we need?

Respond in JSON format with the same structure as before:
{{
    "reasoning_trace": "Analysis of failure and alternative approach...",
    "estimated_complexity": "simple|medium|complex",
    "subtasks": [...]
}}"""

        response = self.backend.chat(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=4096,
            temperature=0.8,  # Higher temperature for creative problem-solving
        )

        response_text = response.text
        parsed = self._extract_json(response_text)

        subtasks = [
            Subtask(
                name=st["name"],
                description=st["description"],
                tool=st["tool"],
                inputs=st["inputs"],
                outputs=st["outputs"],
                optional=st.get("optional", False),
                rationale=st.get("rationale", "")
            )
            for st in parsed["subtasks"]
        ]

        required_tools = list(set(st.tool for st in subtasks))

        return ExecutionPlan(
            goal=original_plan.goal,
            subtasks=subtasks,
            reasoning_trace=parsed["reasoning_trace"],
            estimated_complexity=parsed["estimated_complexity"],
            required_tools=required_tools
        )

    def _get_default_tools(self) -> List[str]:
        """Get default AgenticCRE tools."""
        return [
            "AtlasAgent - Query single-cell atlases for cell-type markers and profiles",
            "SimilarityAgent - Compute cell-type regulatory similarities from scRNA-seq/scATAC-seq",
            "DesignAgent - Optimize sequences using ISM/directed evolution/MCTS",
            "ValidationAgent - Predict activity and check biological plausibility",
            "InterpretationAgent - Identify motifs and transcription factors",
            "ZebrafishDecimaTools - Zebrafish-specific predictions with genomic context",
            "GReLUTools - General sequence design and prediction tools"
        ]

    def _format_goal(self, goal: DesignGoal) -> str:
        """Format DesignGoal for prompt."""
        return f"""
- Target: {goal.target_celltype} at {goal.timepoint}
- Off-targets: {', '.join(goal.offtarget_celltypes)}
- S/N ratio: {goal.signal_to_noise}
- Temporal dynamics: {goal.temporal_dynamics}
- Organism: {goal.organism}
- Element type: {goal.element_type}
"""

    def _format_plan(self, plan: ExecutionPlan) -> str:
        """Format ExecutionPlan for prompt."""
        subtasks_str = "\n".join(
            f"{i+1}. {st.name} ({st.tool}): {st.description}"
            for i, st in enumerate(plan.subtasks)
        )
        return f"""
Complexity: {plan.estimated_complexity}
Subtasks:
{subtasks_str}

Original reasoning:
{plan.reasoning_trace}
"""

    def _extract_json(self, text: str) -> Dict[str, Any]:
        """
        Extract JSON from LLM response.

        Handles responses that may have JSON wrapped in markdown code blocks.
        """
        import re

        try:
            # Try direct parsing first
            return json.loads(text)
        except json.JSONDecodeError:
            # Try to extract from code block
            json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(1))

            # Try to find JSON object in text
            json_match = re.search(r'\{.*\}', text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())

            raise ValueError(f"Could not extract JSON from response: {text}")


# Example usage
if __name__ == "__main__":
    # Create planner
    planner = TaskPlanner()

    # Parse natural language goal
    goal_text = "Design a muscle-specific enhancer at 16 hours post fertilization with high specificity, avoiding brain and heart"
    print(f"Input: {goal_text}")
    print()

    goal = planner.parse_goal(goal_text, organism="zebrafish")
    print("Parsed goal:")
    print(f"  Target: {goal.target_celltype} at {goal.timepoint}")
    print(f"  Off-targets: {goal.offtarget_celltypes}")
    print(f"  S/N: {goal.signal_to_noise}")
    print(f"  Dynamics: {goal.temporal_dynamics}")
    print()

    # Create execution plan
    print("Creating execution plan...")
    plan = planner.create_plan(goal)

    print(f"\nComplexity: {plan.estimated_complexity}")
    print(f"Required tools: {plan.required_tools}")
    print()

    print("Execution plan:")
    for i, subtask in enumerate(plan.subtasks, 1):
        print(f"\n{i}. {subtask.name}")
        print(f"   Description: {subtask.description}")
        print(f"   Tool: {subtask.tool}")
        print(f"   Inputs: {subtask.inputs}")
        print(f"   Outputs: {subtask.outputs}")
        print(f"   Rationale: {subtask.rationale}")

    print("\n" + "=" * 70)
    print("REASONING TRACE")
    print("=" * 70)
    print(plan.reasoning_trace)
