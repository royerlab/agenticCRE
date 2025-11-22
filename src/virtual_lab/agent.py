"""
Base Agent class for Virtual Lab.

Simple dataclass-like agent that holds metadata:
- title: Agent's title
- expertise: Domain expertise
- goal: Primary objective
- role: Role in team
- model: LLM model for reasoning
"""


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
