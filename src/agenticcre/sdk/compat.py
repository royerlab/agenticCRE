"""
Backward Compatibility Layer for AgenticCRE SDK.

This module provides a drop-in replacement for the existing MetaAgent,
allowing gradual migration to the new SDK architecture.

Usage:
    # Old code (still works):
    from agenticcre.agents.meta_agent import MetaAgent
    meta = MetaAgent(organism="zebrafish")
    result = meta.design("Design muscle enhancer")

    # New code with compatibility layer:
    from agenticcre.sdk.compat import MetaAgentCompat
    meta = MetaAgentCompat(organism="zebrafish")
    result = meta.design("Design muscle enhancer")

    # Explicitly choose implementation:
    meta = MetaAgentCompat(organism="zebrafish", use_sdk=True)   # SDK
    meta = MetaAgentCompat(organism="zebrafish", use_sdk=False)  # Legacy
"""

from typing import Any, Dict, List, Optional, Union
from pathlib import Path
import warnings

from agenticcre.sdk.result import DesignResult


class MetaAgentCompat:
    """
    Backward-compatible wrapper for MetaAgent.

    This class provides the same interface as the original MetaAgent
    but can use either the new SDK implementation or the legacy one.

    By default, it uses the SDK implementation (use_sdk=True).

    Example:
        >>> # Same interface as MetaAgent
        >>> meta = MetaAgentCompat(organism="zebrafish")
        >>> result = meta.design("Design myotome enhancer at 16hpf")
        >>> print(result.designed_sequence)

        >>> # Explicitly use legacy implementation
        >>> meta = MetaAgentCompat(organism="zebrafish", use_sdk=False)
    """

    def __init__(
        self,
        organism: str = "zebrafish",
        model: str = "claude-opus-4-6",
        use_sdk: str = "new",
        verbose: bool = True,
        **kwargs
    ):
        """
        Initialize MetaAgentCompat.

        Args:
            organism: Target organism (zebrafish, human, mouse)
            model: Claude model ID
            use_sdk: Implementation to use:
                - "new": AgenticCREAgent (Claude Agent SDK, default)
                - "legacy": AgenticCREClient (custom agent loop)
                - True: Same as "new" (backward compat)
                - False: Same as "legacy" (backward compat)
            verbose: Print progress messages
            **kwargs: Additional arguments passed to underlying implementation
        """
        self.organism = organism
        self.model = model
        self.verbose = verbose

        # Normalize use_sdk to string
        if use_sdk is True:
            use_sdk = "new"
        elif use_sdk is False:
            use_sdk = "legacy"

        if use_sdk not in ("new", "legacy"):
            raise ValueError(f"use_sdk must be 'new', 'legacy', True, or False, got: {use_sdk}")

        self.use_sdk = use_sdk
        self._kwargs = kwargs

        # Lazy initialization: agent/client are created on first use by
        # _ensure_ready(). This keeps __init__ lightweight (no CLI launch,
        # no MCP server connections) and makes the class fully testable
        # without mocking heavyweight dependencies.
        self._agent = None
        self._client = None

    def _ensure_ready(self):
        """Lazily initialize the underlying agent or client on first use."""
        if self.use_sdk == "new" and self._agent is None:
            from agenticcre.agent import AgenticCREAgent
            self._agent = AgenticCREAgent(
                organism=self.organism,
                model=self.model,
                verbose=self.verbose,
                **self._kwargs,
            )
        elif self.use_sdk == "legacy" and self._client is None:
            from agenticcre.sdk.client import AgenticCREClient
            self._client = AgenticCREClient(
                organism=self.organism,
                model=self.model,
                verbose=self.verbose,
                **self._kwargs,
            )

    def design(
        self,
        goal_or_text: Union[str, Any],
        max_replanning_attempts: int = 2,
        **kwargs
    ) -> Any:
        """
        Design a regulatory element.

        This method provides the same interface as MetaAgent.design().

        Args:
            goal_or_text: Natural language goal string or DesignGoal object
            max_replanning_attempts: Max replanning attempts (legacy only)
            **kwargs: Additional arguments

        Returns:
            DesignResult
        """
        self._ensure_ready()

        if not isinstance(goal_or_text, str):
            goal_str = self._goal_to_string(goal_or_text)
        else:
            goal_str = goal_or_text

        if self.use_sdk == "new":
            import asyncio
            return asyncio.run(self._agent.run(
                goal_str,
                organism=self.organism,
                model=self._agent.model,
                verbose=self.verbose,
                **kwargs
            ))
        else:
            # Legacy implementation
            max_turns = kwargs.pop("max_turns", 20)
            return self._client.design(goal_str, max_turns=max_turns, **kwargs)

    def _goal_to_string(self, goal: Any) -> str:
        """Convert a DesignGoal object to natural language string."""
        # Handle DesignGoal dataclass from planning module
        parts = []

        if hasattr(goal, "element_type"):
            parts.append(f"Design a {goal.element_type}")
        else:
            parts.append("Design a regulatory element")

        if hasattr(goal, "target_celltype"):
            parts.append(f"for {goal.target_celltype}")

        if hasattr(goal, "timepoint"):
            parts.append(f"at {goal.timepoint}")

        if hasattr(goal, "signal_to_noise") and goal.signal_to_noise:
            parts.append(f"with {goal.signal_to_noise} specificity")

        if hasattr(goal, "offtarget_celltypes") and goal.offtarget_celltypes:
            offtargets = ", ".join(goal.offtarget_celltypes)
            parts.append(f"avoiding {offtargets}")

        return " ".join(parts)

    def export_results(
        self,
        result: Any,
        output_dir: Union[str, Path],
        formats: List[str] = ["fasta", "json", "txt"]
    ):
        """
        Export design results to files.

        Args:
            result: DesignResult to export
            output_dir: Directory to save files
            formats: List of formats (fasta, json, txt, csv)
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        if self.use_sdk == "new":
            # SDK export implementation
            if isinstance(result, DesignResult):
                # FASTA
                if "fasta" in formats and result.designed_sequence:
                    fasta_path = output_dir / "designed_sequence.fasta"
                    with open(fasta_path, 'w') as f:
                        f.write(result.to_fasta())

                # JSON
                if "json" in formats:
                    json_path = output_dir / "results.json"
                    import json
                    with open(json_path, 'w') as f:
                        json.dump(result.to_dict(), f, indent=2, default=str)

                # TXT (reasoning trace)
                if "txt" in formats:
                    txt_path = output_dir / "reasoning_trace.txt"
                    with open(txt_path, 'w') as f:
                        f.write(result.summary())
                        f.write("\n\nREASONING TRACE:\n")
                        f.write("-" * 40 + "\n")
                        for i, step in enumerate(result.reasoning_trace, 1):
                            f.write(f"\n[Step {i}]\n{step}\n")

                if self.verbose:
                    print(f"Results exported to: {output_dir}")
            else:
                warnings.warn(
                    f"Unexpected result type: {type(result)}. "
                    "Expected DesignResult for SDK mode."
                )
        else:
            # Legacy export
            self._client.export_results(result, output_dir, formats)

    def predict(
        self, sequence: str, cargo_seq: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Predict activity for a sequence.

        Args:
            sequence: DNA sequence
            cargo_seq: Cargo sequence. Omit it for the default realistic
                      reporter scaffold; "" asks for the legacy bare element.
                      Defaulting this to "" forwarded a cargo nobody asked for
                      and dropped the minimal promoter (issue #458).

        Returns:
            Prediction results
        """
        if self.use_sdk == "new":
            return self._client.predict(sequence, cargo_seq=cargo_seq)
        else:
            # Legacy doesn't have this method directly
            warnings.warn(
                "predict() not available in legacy mode. "
                "Use the SDK mode or call tools directly."
            )
            return {}

    def list_celltypes(self, timepoint: str = "16hpf") -> List[str]:
        """
        List available cell types.

        Args:
            timepoint: Developmental timepoint

        Returns:
            List of cell type names
        """
        if self.use_sdk == "new":
            return self._client.list_celltypes(timepoint)
        else:
            warnings.warn(
                "list_celltypes() not available in legacy mode."
            )
            return []

    @property
    def available_tools(self) -> List[str]:
        """Get available tools."""
        if self.use_sdk == "new":
            return self._client.available_tools
        else:
            return []


# Convenience alias
MetaAgent = MetaAgentCompat
