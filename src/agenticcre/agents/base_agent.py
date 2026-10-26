"""
Base agent classes for AgenticCRE.

This module provides the foundation for all biological agents in AgenticCRE:
- Agent: metadata (title, expertise, goal, role, model) plus a derived prompt
- BiologicalAgent: adds tool registration, tool selection and execution

Supports multiple LLM providers via the backend abstraction layer.
"""

from typing import Any, Callable, Dict, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from agenticcre.llm import LLMBackend


class Agent:
    """
    Base agent with metadata.

    This is a simple container for agent attributes.
    Subclasses add functionality like tool calling, memory, etc.
    """

    def __init__(
        self,
        title: str,
        expertise: str,
        goal: str,
        role: str,
        model: str = "claude-sonnet-4"
    ):
        """
        Initialize base agent.

        Args:
            title: Agent's title (e.g., "Design Specialist")
            expertise: Agent's domain expertise
            goal: Agent's primary objective
            role: Agent's role in the team
            model: LLM model to use for reasoning
        """
        self.title = title
        self.expertise = expertise
        self.goal = goal
        self.role = role
        self.model = model

        # Build agent prompt from metadata
        self.prompt = self._build_prompt()

    def _build_prompt(self) -> str:
        """Construct agent's system prompt from metadata."""
        return f"""You are {self.title}.

Expertise: {self.expertise}

Goal: {self.goal}

Role: {self.role}

You should act according to your expertise and goal while fulfilling your role.
"""

    def __repr__(self) -> str:
        return f"Agent(title='{self.title}', model='{self.model}')"


class BiologicalAgent(Agent):
    """
    Extends Agent with autonomous tool calling capabilities.

    Agent holds just metadata (title, expertise, goal, role).
    We add: tools dict and reasoning-based execution.

    Supports multiple LLM providers via the backend abstraction layer.

    This enables agents to:
    1. THINK: Reason about which tool to use for a given task
    2. ACT: Execute the selected tool with appropriate arguments
    3. REFLECT: Evaluate results and adapt strategy
    """

    def __init__(
        self,
        title: str,
        expertise: str,
        goal: str,
        role: str,
        model: str = "claude-opus-4-6",
        tools: Optional[Dict[str, Dict[str, Any]]] = None,
        provider: Optional[str] = None,
        backend: Optional["LLMBackend"] = None,
    ):
        """
        Initialize biological agent.

        Args:
            title: Agent's title (e.g., "Design Specialist")
            expertise: Agent's domain expertise
            goal: Agent's primary objective
            role: Agent's role in the team
            model: LLM model to use for reasoning (default: claude-sonnet-4)
            tools: Optional dict of available tools
            provider: LLM provider ("claude", "openai", "ollama"). Auto-detected if None.
            backend: Pre-configured LLMBackend instance (for testing/advanced use)
        """
        super().__init__(title, expertise, goal, role, model)
        self.tools = tools or {}
        self.execution_history = []

        # Initialize LLM backend (lazy loading)
        self._backend: Optional["LLMBackend"] = None

        if backend is not None:
            self._backend = backend
        else:
            self._provider = provider
            # Lazy initialization - will be created on first use

    def add_tool(self, name: str, func: Callable, description: str) -> None:
        """
        Register a tool that this agent can use.

        Args:
            name: Tool identifier
            func: Callable function
            description: Natural language description of what the tool does
        """
        self.tools[name] = {"function": func, "description": description}

    def get_available_tools(self) -> Dict[str, str]:
        """
        Get descriptions of all available tools.

        Returns:
            Dict mapping tool names to descriptions
        """
        return {name: tool["description"] for name, tool in self.tools.items()}

    def reason_and_act(self, task: str) -> Dict[str, Any]:
        """
        Agent reasons about task and autonomously selects/executes tools.

        This is the key method that implements agentic reasoning:
        1. THINK: Use LLM to reason about which tool to use
        2. ACT: Execute selected tool with arguments
        3. REFLECT: Evaluate result and decide if task is complete

        Args:
            task: Natural language description of the task

        Returns:
            Dict containing:
                - reasoning: Why this tool was selected
                - tool_name: Which tool was used
                - arguments: What arguments were passed
                - result: Tool execution result
                - success: Whether task was completed successfully
        """
        # 1. THINK: Reason about which tool to use
        reasoning = self._reason_about_task(task)

        # 2. ACT: Execute selected tool
        tool_name = reasoning["selected_tool"]
        tool_args = reasoning["arguments"]
        result = self._execute_tool(tool_name, tool_args)

        # 3. REFLECT: Evaluate result
        success = self._evaluate_result(result, task)

        # Record execution
        execution_record = {
            "task": task,
            "reasoning": reasoning,
            "tool_name": tool_name,
            "arguments": tool_args,
            "result": result,
            "success": success,
        }
        self.execution_history.append(execution_record)

        return execution_record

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

    def _reason_about_task(self, task: str) -> Dict[str, Any]:
        """
        Use Claude to select appropriate tool for the task.

        This method calls Claude API with:
        - Agent's expertise and role (from self.prompt)
        - Task description
        - Available tools and descriptions
        - Previous execution history (for context)

        Returns:
            Dict containing:
                - selected_tool: Name of the tool to use
                - arguments: Arguments to pass to the tool
                - reasoning_trace: Explanation of why this tool was selected
        """
        # Build prompt for tool selection
        tools_description = "\n".join(
            f"- {name}: {info['description']}"
            for name, info in self.tools.items()
        )

        prompt = f"""
{self.prompt}

Task: {task}

Available tools:
{tools_description}

Based on this task and your expertise, which tool should you use and with what arguments?

Respond in JSON format:
{{
    "selected_tool": "tool_name",
    "arguments": {{"arg1": "value1", "arg2": "value2"}},
    "reasoning_trace": "explanation of why this tool was selected"
}}
"""

        # Call LLM backend
        response = self.backend.chat(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=2048,
            temperature=0.7,
        )

        # Parse JSON response
        import json
        try:
            reasoning = json.loads(response.text)
            return reasoning
        except json.JSONDecodeError as e:
            # Fallback: try to extract JSON from response
            text = response.text
            # Try to find JSON in the response
            import re
            json_match = re.search(r'\{.*\}', text, re.DOTALL)
            if json_match:
                reasoning = json.loads(json_match.group())
                return reasoning
            else:
                raise ValueError(f"Failed to parse LLM response as JSON: {e}\nResponse: {text}")

    def _execute_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        """
        Execute the selected tool with given arguments.

        Args:
            tool_name: Name of tool to execute
            arguments: Arguments to pass to tool

        Returns:
            Tool execution result, or dict with error key if execution failed

        Raises:
            KeyError: If tool_name not in registered tools
        """
        if tool_name not in self.tools:
            raise KeyError(
                f"Tool '{tool_name}' not found. "
                f"Available tools: {list(self.tools.keys())}"
            )

        tool_func = self.tools[tool_name]["function"]

        try:
            result = tool_func(**arguments)
            return result
        except Exception as e:
            # Return error dict instead of raising
            # This allows agent to adapt and try different approach
            return {
                "error": str(e),
                "error_type": type(e).__name__,
                "tool": tool_name,
                "arguments": arguments
            }

    def _evaluate_result(self, result: Any, task: str) -> bool:
        """
        Evaluate if result satisfies the task requirements.

        This can be:
        - Rule-based (check if result meets certain criteria)
        - LLM-based (ask LLM if result addresses the task)
        - Hybrid (combine both approaches)

        Args:
            result: Tool execution result
            task: Original task description

        Returns:
            True if task is completed successfully
        """
        # Simple heuristic evaluation
        # Success if result exists and doesn't contain error key
        if result is None:
            return False

        if isinstance(result, dict) and "error" in result:
            return False

        # Could add LLM-based evaluation here in future:
        # Ask Claude: "Does this result address the task?"
        # For now, assume success if we got a valid result

        return True


# Example usage:
if __name__ == "__main__":
    # Create a simple agent
    agent = BiologicalAgent(
        title="Design Specialist",
        expertise="Sequence optimization and regulatory grammar",
        goal="Design enhancers with precise spatiotemporal control",
        role="Select and apply optimization strategies from gReLU toolkit",
    )

    # Register a simple tool
    def example_tool(sequence: str) -> str:
        """Example tool that reverses a sequence."""
        return sequence[::-1]

    agent.add_tool(
        name="reverse_sequence",
        func=example_tool,
        description="Reverses a DNA sequence",
    )

    # Print available tools
    print("Available tools:")
    for name, desc in agent.get_available_tools().items():
        print(f"  {name}: {desc}")

    # Note: reason_and_act() will raise NotImplementedError
    # until LLM integration is complete
