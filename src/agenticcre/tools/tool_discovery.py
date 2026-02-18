"""
Tool Discovery and Registry for AgenticCRE.

This module provides:
1. Registry of available local tools (gReLU, Decima, similarity computation)
2. External tool discovery (ENCODE API, Ensembl, UCSC Genome Browser)
3. Tool capability matching to task requirements
4. Dynamic tool registration for extensibility

Enables Meta-Agent to:
- Discover what tools are available
- Match tools to subtask requirements
- Access both local and external resources
"""

from typing import Any, Callable, Dict, List, Optional, Set, TYPE_CHECKING
from dataclasses import dataclass, field
from enum import Enum

if TYPE_CHECKING:
    from agenticcre.llm import LLMBackend


class ToolType(Enum):
    """Categories of tools available in AgenticCRE."""
    PREDICTOR = "predictor"  # Activity prediction models
    OPTIMIZER = "optimizer"  # Sequence optimization algorithms
    ATLAS = "atlas"  # Single-cell atlas queries
    SIMILARITY = "similarity"  # Cell-type similarity computation
    VALIDATOR = "validator"  # Sequence validation
    INTERPRETER = "interpreter"  # Motif/TF identification
    DATABASE = "database"  # External databases (ENCODE, Ensembl)
    UTILITY = "utility"  # Helper functions


@dataclass
class ToolCapability:
    """
    Description of what a tool can do.

    Attributes:
        name: Tool identifier
        type: Tool category
        description: What the tool does
        capabilities: List of specific capabilities
        organisms: Supported organisms
        input_types: What inputs the tool accepts
        output_types: What outputs the tool produces
        requires_api_key: Whether external API key is needed
        url: URL for documentation/API endpoint (for external tools)
    """
    name: str
    type: ToolType
    description: str
    capabilities: List[str]
    organisms: Set[str] = field(default_factory=lambda: {"human", "mouse", "zebrafish"})
    input_types: List[str] = field(default_factory=list)
    output_types: List[str] = field(default_factory=list)
    requires_api_key: bool = False
    url: Optional[str] = None


@dataclass
class ToolInstance:
    """
    A registered tool instance that can be called.

    Attributes:
        capability: Tool's capabilities
        instance: Actual tool object (e.g., ZebrafishDecimaTools instance)
        callable_method: Method name to call (e.g., "predict_activity")
    """
    capability: ToolCapability
    instance: Any
    callable_method: str


class ToolRegistry:
    """
    Central registry of available tools.

    Maintains catalog of:
    - Local tools (gReLU, Decima, similarity)
    - External APIs (ENCODE, Ensembl, UCSC)
    - Custom user tools

    Usage:
        >>> registry = ToolRegistry()
        >>> registry.register_local_tools()
        >>>
        >>> # Find tools for prediction
        >>> predictors = registry.find_tools_by_type(ToolType.PREDICTOR)
        >>>
        >>> # Find tools for zebrafish
        >>> zf_tools = registry.find_tools_by_organism("zebrafish")
        >>>
        >>> # Match tool to capability requirement
        >>> tool = registry.match_capability("predict activity for zebrafish")
    """

    def __init__(self):
        """Initialize empty registry."""
        self.tools: Dict[str, ToolInstance] = {}
        self.capabilities: Dict[str, ToolCapability] = {}

    def register_tool(
        self,
        capability: ToolCapability,
        instance: Any,
        callable_method: str = "run"
    ):
        """
        Register a tool instance.

        Args:
            capability: Tool's capabilities
            instance: Tool object
            callable_method: Method to call on the instance

        Example:
            >>> from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
            >>>
            >>> registry = ToolRegistry()
            >>> tools = ZebrafishDecimaTools(...)
            >>>
            >>> capability = ToolCapability(
            ...     name="ZebrafishDecima",
            ...     type=ToolType.PREDICTOR,
            ...     description="Zebrafish activity prediction with genomic context",
            ...     capabilities=["predict", "optimize"],
            ...     organisms={"zebrafish"}
            ... )
            >>>
            >>> registry.register_tool(capability, tools, "predict_activity")
        """
        tool_instance = ToolInstance(
            capability=capability,
            instance=instance,
            callable_method=callable_method
        )
        self.tools[capability.name] = tool_instance
        self.capabilities[capability.name] = capability

    def register_local_tools(self):
        """
        Register all standard AgenticCRE tools.

        This includes:
        - ZebrafishDecimaTools (lazy loaded)
        - GReLUTools (lazy loaded)
        - SimilarityComputer
        - Atlas loaders
        """
        # Zebrafish Decima
        self.capabilities["ZebrafishDecima"] = ToolCapability(
            name="ZebrafishDecima",
            type=ToolType.PREDICTOR,
            description="Zebrafish-specific activity prediction with full genomic context",
            capabilities=[
                "predict activity across 304 cell-types/timepoints",
                "optimize sequences with directed evolution",
                "filter tasks by celltype and timepoint",
                "provide genomic context (524kb window)"
            ],
            organisms={"zebrafish"},
            input_types=["sequence", "celltype", "timepoint"],
            output_types=["predictions", "optimized_sequence"]
        )

        # gReLU Tools
        self.capabilities["GReLUTools"] = ToolCapability(
            name="GReLUTools",
            type=ToolType.PREDICTOR,
            description="General sequence design and prediction toolkit",
            capabilities=[
                "predict activity (Enformer, Borzoi, etc.)",
                "in silico mutagenesis (ISM)",
                "directed evolution",
                "MCTS optimization",
                "motif interpretation"
            ],
            organisms={"human", "mouse", "zebrafish"},
            input_types=["sequence"],
            output_types=["predictions", "variants", "motifs"]
        )

        # Similarity Computer
        self.capabilities["SimilarityComputer"] = ToolCapability(
            name="SimilarityComputer",
            type=ToolType.SIMILARITY,
            description="Compute cell-type regulatory similarities from scRNA-seq/scATAC-seq",
            capabilities=[
                "expression similarity",
                "chromatin accessibility similarity",
                "TFBS similarity",
                "developmental trajectory similarity"
            ],
            organisms={"zebrafish", "human", "mouse"},
            input_types=["atlas", "celltype_profiles"],
            output_types=["similarity_matrix"]
        )

        # Atlas Agent
        self.capabilities["AtlasAgent"] = ToolCapability(
            name="AtlasAgent",
            type=ToolType.ATLAS,
            description="Query single-cell atlases for cell-type markers and profiles",
            capabilities=[
                "load atlas (Zebrahub, Tabula Muris, etc.)",
                "compute cell-type profiles",
                "find marker genes",
                "extract temporal dynamics"
            ],
            organisms={"zebrafish", "human", "mouse"},
            input_types=["celltype", "timepoint"],
            output_types=["markers", "profiles", "trajectories"]
        )

    def register_external_tools(self):
        """
        Register external API tools.

        Note: These require internet access and may need API keys.
        """
        # ENCODE API
        self.capabilities["ENCODE"] = ToolCapability(
            name="ENCODE",
            type=ToolType.DATABASE,
            description="ENCODE database of regulatory elements and ChIP-seq",
            capabilities=[
                "fetch ChIP-seq peaks",
                "get DNase-seq regions",
                "find regulatory elements by cell type",
                "download bigWig tracks"
            ],
            organisms={"human", "mouse"},
            input_types=["celltype", "transcription_factor", "genomic_region"],
            output_types=["peaks", "regions", "bigwig"],
            requires_api_key=False,
            url="https://www.encodeproject.org/api/"
        )

        # Ensembl REST API
        self.capabilities["Ensembl"] = ToolCapability(
            name="Ensembl",
            type=ToolType.DATABASE,
            description="Ensembl genome database and REST API",
            capabilities=[
                "get gene sequences",
                "fetch regulatory features",
                "lookup orthologues",
                "variant annotation"
            ],
            organisms={"human", "mouse", "zebrafish", "fly", "worm"},
            input_types=["gene_id", "genomic_region", "species"],
            output_types=["sequence", "features", "orthologues"],
            requires_api_key=False,
            url="https://rest.ensembl.org/"
        )

        # UCSC Genome Browser
        self.capabilities["UCSC"] = ToolCapability(
            name="UCSC",
            type=ToolType.DATABASE,
            description="UCSC Genome Browser database and API",
            capabilities=[
                "fetch sequences",
                "get conservation scores",
                "download tracks",
                "access annotation"
            ],
            organisms={"human", "mouse", "zebrafish"},
            input_types=["genomic_region", "track_name"],
            output_types=["sequence", "conservation", "annotation"],
            requires_api_key=False,
            url="https://api.genome.ucsc.edu/"
        )

    def find_tools_by_type(self, tool_type: ToolType) -> List[ToolCapability]:
        """
        Find all tools of a given type.

        Args:
            tool_type: Type of tool to find

        Returns:
            List of matching tool capabilities

        Example:
            >>> registry = ToolRegistry()
            >>> registry.register_local_tools()
            >>> predictors = registry.find_tools_by_type(ToolType.PREDICTOR)
            >>> print([p.name for p in predictors])
        """
        return [
            cap for cap in self.capabilities.values()
            if cap.type == tool_type
        ]

    def find_tools_by_organism(self, organism: str) -> List[ToolCapability]:
        """
        Find all tools that support a given organism.

        Args:
            organism: Organism name (e.g., "zebrafish", "human")

        Returns:
            List of matching tool capabilities

        Example:
            >>> registry = ToolRegistry()
            >>> registry.register_local_tools()
            >>> zf_tools = registry.find_tools_by_organism("zebrafish")
        """
        return [
            cap for cap in self.capabilities.values()
            if organism in cap.organisms
        ]

    def match_capability(
        self,
        requirement: str,
        organism: Optional[str] = None
    ) -> List[ToolCapability]:
        """
        Match tools to a capability requirement using keyword search.

        Args:
            requirement: Natural language description of needed capability
                        e.g., "predict activity", "optimize sequence", "find markers"
            organism: Optional organism filter

        Returns:
            List of matching tools, ordered by relevance

        Example:
            >>> registry = ToolRegistry()
            >>> registry.register_local_tools()
            >>> tools = registry.match_capability(
            ...     "predict activity for zebrafish",
            ...     organism="zebrafish"
            ... )
        """
        requirement_lower = requirement.lower()
        matches = []

        for cap in self.capabilities.values():
            # Filter by organism if specified
            if organism and organism not in cap.organisms:
                continue

            # Check if requirement keywords match capabilities
            score = 0
            cap_text = (
                cap.description.lower() +
                " " +
                " ".join(cap.capabilities).lower()
            )

            # Simple keyword matching
            for word in requirement_lower.split():
                if word in cap_text:
                    score += 1

            if score > 0:
                matches.append((cap, score))

        # Sort by relevance (score)
        matches.sort(key=lambda x: x[1], reverse=True)

        return [cap for cap, _ in matches]

    def get_tool(self, name: str) -> Optional[ToolInstance]:
        """
        Get a registered tool instance by name.

        Args:
            name: Tool name

        Returns:
            ToolInstance if found, None otherwise

        Example:
            >>> tool = registry.get_tool("ZebrafishDecima")
            >>> if tool:
            ...     result = getattr(tool.instance, tool.callable_method)(sequence)
        """
        return self.tools.get(name)

    def list_all_tools(self) -> Dict[str, ToolCapability]:
        """
        Get all registered tool capabilities.

        Returns:
            Dict mapping tool names to capabilities

        Example:
            >>> registry = ToolRegistry()
            >>> registry.register_local_tools()
            >>> registry.register_external_tools()
            >>> all_tools = registry.list_all_tools()
            >>> for name, cap in all_tools.items():
            ...     print(f"{name}: {cap.description}")
        """
        return self.capabilities.copy()


class ToolDiscovery:
    """
    High-level interface for tool discovery with LLM reasoning.

    Uses LLM to intelligently match tools to task requirements,
    considering:
    - Task complexity
    - Available resources
    - Performance tradeoffs
    - Biological context

    Supports multiple LLM providers via the backend abstraction layer.

    Usage:
        >>> discovery = ToolDiscovery()
        >>>
        >>> # Let LLM reason about best tool
        >>> recommendation = discovery.recommend_tool(
        ...     task="predict activity for muscle enhancer in zebrafish",
        ...     context={"organism": "zebrafish", "celltype": "myotome"}
        ... )
        >>>
        >>> print(recommendation.tool_name)
        >>> print(recommendation.rationale)

        >>> # Use a different provider
        >>> discovery = ToolDiscovery(provider="openai", model="gpt-4-turbo")
    """

    def __init__(
        self,
        registry: Optional[ToolRegistry] = None,
        model: str = "claude-sonnet-4-5-20250929",
        provider: Optional[str] = None,
        backend: Optional["LLMBackend"] = None,
    ):
        """
        Initialize tool discovery.

        Args:
            registry: ToolRegistry instance (creates default if None)
            model: LLM model to use for recommendations
            provider: LLM provider ("claude", "openai", "ollama"). Auto-detected if None.
            backend: Pre-configured LLMBackend instance (for testing/advanced use)
        """
        if registry is None:
            registry = ToolRegistry()
            registry.register_local_tools()
            registry.register_external_tools()

        self.registry = registry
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

    def recommend_tool(
        self,
        task: str,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Use LLM reasoning to recommend best tool for a task.

        Args:
            task: Description of what needs to be done
            context: Additional context (organism, celltype, constraints, etc.)

        Returns:
            Dict with:
                - tool_name: Recommended tool
                - rationale: Why this tool was chosen
                - alternatives: Other viable options
                - confidence: High/Medium/Low

        Example:
            >>> discovery = ToolDiscovery()
            >>> rec = discovery.recommend_tool(
            ...     task="predict activity for 200bp enhancer in zebrafish myotome",
            ...     context={"organism": "zebrafish", "celltype": "myotome", "length": 200}
            ... )
            >>> print(f"Recommended: {rec['tool_name']}")
            >>> print(f"Rationale: {rec['rationale']}")
        """
        # Get relevant tools
        organism = context.get("organism")
        candidate_tools = self.registry.match_capability(task, organism)

        if not candidate_tools:
            # Fallback to all tools for organism
            if organism:
                candidate_tools = self.registry.find_tools_by_organism(organism)
            else:
                candidate_tools = list(self.registry.capabilities.values())

        # Format tools for prompt
        tools_desc = "\n".join(
            f"- {cap.name}: {cap.description}\n  Capabilities: {', '.join(cap.capabilities[:3])}"
            for cap in candidate_tools[:10]  # Limit to top 10
        )

        context_str = "\n".join(f"- {k}: {v}" for k, v in context.items())

        prompt = f"""You are a computational biology expert. Recommend the best tool for this task.

TASK: {task}

CONTEXT:
{context_str}

AVAILABLE TOOLS:
{tools_desc}

Consider:
1. Which tool best matches the task requirements?
2. Does the organism matter?
3. Are there performance/accuracy tradeoffs?
4. What are viable alternatives?

Respond in JSON:
{{
    "tool_name": "recommended tool name",
    "rationale": "detailed explanation of why this tool is best",
    "alternatives": ["alternative1", "alternative2"],
    "confidence": "high|medium|low"
}}"""

        response = self.backend.chat(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1024,
            temperature=0.3,
        )

        # Parse response
        import json
        import re

        response_text = response.text
        try:
            return json.loads(response_text)
        except json.JSONDecodeError:
            # Try to extract JSON
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            raise ValueError(f"Could not parse response: {response_text}")


# Example usage
if __name__ == "__main__":
    print("=" * 70)
    print("TOOL DISCOVERY DEMO")
    print("=" * 70)
    print()

    # Create registry
    registry = ToolRegistry()
    registry.register_local_tools()
    registry.register_external_tools()

    print("Registered tools:")
    for name, cap in registry.list_all_tools().items():
        print(f"  {name} ({cap.type.value}): {cap.description}")
    print()

    # Find tools by type
    print("Predictors:")
    predictors = registry.find_tools_by_type(ToolType.PREDICTOR)
    for p in predictors:
        print(f"  - {p.name}: {p.organisms}")
    print()

    # Find tools by organism
    print("Zebrafish tools:")
    zf_tools = registry.find_tools_by_organism("zebrafish")
    for t in zf_tools:
        print(f"  - {t.name} ({t.type.value})")
    print()

    # Match capability
    print("Match: 'predict activity for zebrafish'")
    matches = registry.match_capability("predict activity for zebrafish", "zebrafish")
    for m in matches:
        print(f"  - {m.name}: {m.description}")
    print()

    # Tool discovery with LLM
    print("LLM-based tool recommendation:")
    discovery = ToolDiscovery(registry)

    # Note: This requires ANTHROPIC_API_KEY
    # Uncomment to test:
    # rec = discovery.recommend_tool(
    #     task="predict activity for zebrafish muscle enhancer",
    #     context={"organism": "zebrafish", "celltype": "myotome", "timepoint": "16hpf"}
    # )
    # print(f"  Recommended: {rec['tool_name']}")
    # print(f"  Rationale: {rec['rationale']}")
    # print(f"  Confidence: {rec['confidence']}")
