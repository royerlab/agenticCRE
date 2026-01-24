"""
AgenticCRE SDK Client - Main Entry Point.

This module provides the primary interface for regulatory element design
using the Claude Agent SDK architecture.

The AgenticCREClient:
1. Accepts natural language design goals
2. Uses Claude to orchestrate specialized subagents
3. Calls tools (Decima, GReLU, Atlas) as needed
4. Returns structured DesignResult

Usage:
    from agenticcre.sdk import AgenticCREClient

    client = AgenticCREClient(organism="zebrafish")
    result = client.design("Design a muscle-specific enhancer at 16hpf")

    print(result.designed_sequence)
    print(result.scores)
    print(result.summary())
"""

import json
import uuid
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass

# Anthropic client
try:
    from anthropic import Anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False
    Anthropic = None

# Local imports
from agenticcre.sdk.agent_definitions import get_all_agents, AgentDefinition
from agenticcre.sdk.prompts import get_orchestrator_prompt
from agenticcre.sdk.tools import get_all_tool_schemas, handle_tool_call, get_available_tools
from agenticcre.sdk.result import DesignResult, ToolCallRecord, AgentSession


class AgenticCREClient:
    """
    Main SDK client for regulatory element design.

    This is the new entry point that uses Claude for orchestration with
    tool calling for Decima/GReLU/Atlas integration.

    Example:
        >>> client = AgenticCREClient(organism="zebrafish")
        >>> result = client.design("Design muscle enhancer at 16hpf")
        >>> print(result.designed_sequence)
        >>> print(result.specificity_score)

    Attributes:
        organism: Target organism (zebrafish, human, mouse)
        model: Claude model to use
        verbose: Print progress during execution
    """

    def __init__(
        self,
        organism: str = "zebrafish",
        model: str = "claude-sonnet-4-5-20250929",
        verbose: bool = True,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ):
        """
        Initialize the AgenticCRE client.

        Args:
            organism: Target organism (zebrafish, human, mouse)
            model: Claude model ID (default: claude-sonnet-4-5-20250929)
            verbose: Print progress messages
            max_tokens: Maximum tokens per response
            temperature: Sampling temperature
        """
        if not ANTHROPIC_AVAILABLE:
            raise ImportError(
                "anthropic package is required. Install with: pip install anthropic"
            )

        self.organism = organism
        self.model = model
        self.verbose = verbose
        self.max_tokens = max_tokens
        self.temperature = temperature

        # Initialize Anthropic client
        self._client = Anthropic()

        # Get available tools
        self._tool_schemas = get_all_tool_schemas()
        self._available_tools = get_available_tools()

        # Build system prompt
        self._system_prompt = get_orchestrator_prompt(
            organism=organism,
            available_tools=self._available_tools
        )

        if self.verbose:
            print(f"AgenticCREClient initialized")
            print(f"  Organism: {organism}")
            print(f"  Model: {model}")
            print(f"  Available tools: {', '.join(self._available_tools)}")

    def design(
        self,
        goal: str,
        max_turns: int = 20,
        return_session: bool = False,
    ) -> Union[DesignResult, AgentSession]:
        """
        Design a regulatory element from a natural language goal.

        This is the main entry point for design workflows. The method:
        1. Sends the goal to Claude with the orchestrator prompt
        2. Processes tool calls as Claude requests them
        3. Continues the conversation until design is complete
        4. Parses the final result into a DesignResult

        Args:
            goal: Natural language design goal
                  (e.g., "Design a muscle-specific enhancer at 16hpf")
            max_turns: Maximum conversation turns (safety limit)
            return_session: If True, return full AgentSession instead of DesignResult

        Returns:
            DesignResult with designed sequence, scores, and reasoning trace
            (or AgentSession if return_session=True)

        Example:
            >>> result = client.design(
            ...     "Design a myotome enhancer at 16hpf with high specificity, "
            ...     "avoiding brain and heart expression"
            ... )
            >>> print(f"Sequence: {result.designed_sequence}")
            >>> print(f"Specificity: {result.specificity_score:.4f}")
        """
        # Initialize session tracking
        session = AgentSession(
            session_id=str(uuid.uuid4())[:8],
            goal=goal,
            organism=self.organism,
            model=self.model,
        )

        if self.verbose:
            print("\n" + "=" * 70)
            print("AGENTICCRE DESIGN SESSION")
            print("=" * 70)
            print(f"Goal: {goal}")
            print(f"Session ID: {session.session_id}")
            print()

        # Initialize conversation
        messages = [{"role": "user", "content": goal}]
        session.add_turn("user", goal)

        # Result tracking
        result = DesignResult(
            metadata={
                "session_id": session.session_id,
                "goal": goal,
                "organism": self.organism,
                "model": self.model,
            }
        )

        # Conversation loop
        turn = 0
        while turn < max_turns:
            turn += 1

            if self.verbose:
                print(f"[Turn {turn}/{max_turns}]")

            # Call Claude
            response = self._client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                system=self._system_prompt,
                tools=self._tool_schemas,
                messages=messages,
            )

            # Track token usage
            session.total_tokens += response.usage.input_tokens + response.usage.output_tokens

            # Process response
            assistant_content = []
            tool_use_blocks = []

            for block in response.content:
                if block.type == "text":
                    assistant_content.append({"type": "text", "text": block.text})
                    result.reasoning_trace.append(block.text)

                    if self.verbose:
                        # Print full reasoning text (not truncated)
                        print(f"  Assistant:\n{block.text}\n")

                elif block.type == "tool_use":
                    tool_use_blocks.append(block)
                    assistant_content.append({
                        "type": "tool_use",
                        "id": block.id,
                        "name": block.name,
                        "input": block.input,
                    })

                    if self.verbose:
                        print(f"  Tool call: {block.name}")

            # Add assistant message to conversation
            messages.append({"role": "assistant", "content": assistant_content})
            session.add_turn("assistant", assistant_content)

            # Check if we're done (no tool calls and stop reason is end_turn)
            if response.stop_reason == "end_turn" and not tool_use_blocks:
                if self.verbose:
                    print("  [Design complete]")
                break

            # Process tool calls
            if tool_use_blocks:
                tool_results = []

                for tool_block in tool_use_blocks:
                    tool_name = tool_block.name
                    tool_input = tool_block.input

                    if self.verbose:
                        print(f"  Executing: {tool_name}...")

                    # Execute tool
                    try:
                        tool_output = handle_tool_call(tool_name, tool_input)
                        success = "error" not in tool_output

                        # Record tool call
                        record = ToolCallRecord(
                            tool_name=tool_name,
                            tool_input=tool_input,
                            tool_output=tool_output,
                            success=success,
                            error=tool_output.get("error") if not success else None,
                        )
                        session.add_tool_call(record)
                        result.tool_calls.append(record.__dict__)

                        # Extract key results
                        self._extract_results(tool_name, tool_output, result)

                        if self.verbose:
                            if success:
                                print(f"    ✓ Success")
                            else:
                                print(f"    ✗ Error: {tool_output.get('error')}")

                    except Exception as e:
                        tool_output = {"error": str(e)}
                        if self.verbose:
                            print(f"    ✗ Exception: {e}")

                    # Format result for API
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": tool_block.id,
                        "content": json.dumps(tool_output),
                    })

                # Add tool results to conversation
                messages.append({"role": "user", "content": tool_results})
                session.add_turn("tool", tool_results)

        # Finalize result status
        # Check if this was a design task (decima_optimize was called)
        optimization_called = any(
            tc.get('tool_name') == 'decima_optimize' for tc in result.tool_calls
        )
        has_errors = any(
            not tc.get('success', True) for tc in result.tool_calls
        )

        if result.designed_sequence is not None:
            # Sequence was designed successfully
            result.status = "designed"
            result.success = True
        elif optimization_called and has_errors:
            # Optimization was attempted but failed
            result.status = "failed"
            result.success = False
            if not result.error_message:
                result.error_message = "Optimization failed"
        elif optimization_called:
            # Optimization was called but no sequence returned (shouldn't happen)
            result.status = "failed"
            result.success = False
            if not result.error_message:
                result.error_message = "Optimization completed but no sequence returned"
        elif len(result.tool_calls) > 0 and not has_errors:
            # Analysis task completed successfully (no design expected)
            result.status = "completed"
            result.success = True
        elif has_errors:
            # Task had errors
            result.status = "error"
            result.success = False
            if not result.error_message:
                result.error_message = "Task encountered errors"
        else:
            # No tools were called
            result.status = "completed"
            result.success = True

        session.complete(result)

        if self.verbose:
            print()
            print(result.summary())

        return session if return_session else result

    def _extract_results(
        self,
        tool_name: str,
        tool_output: Dict[str, Any],
        result: DesignResult
    ):
        """Extract key results from tool output into DesignResult."""
        if "error" in tool_output:
            return

        if tool_name == "decima_optimize":
            result.designed_sequence = tool_output.get("best_sequence")
            result.target_celltype = tool_output.get("target_celltype")
            result.timepoint = tool_output.get("timepoint")
            result.scores.update({
                "specificity": tool_output.get("best_score", 0),
                "start_score": tool_output.get("start_score", 0),
                "improvement": tool_output.get("improvement", 0),
                "target_mean": tool_output.get("target_mean", 0),
                "background_mean": tool_output.get("background_mean", 0),
            })

        elif tool_name == "decima_filter_tasks":
            result.metadata["target_task_count"] = tool_output.get("target_count")
            result.metadata["background_task_count"] = tool_output.get("background_count")

        elif tool_name == "decima_predict":
            # Store latest prediction stats
            result.metadata["last_prediction"] = {
                "mean": tool_output.get("mean"),
                "max": tool_output.get("max"),
                "min": tool_output.get("min"),
            }

    def predict(self, sequence: str, cargo_seq: str = "") -> Dict[str, Any]:
        """
        Directly predict activity for a sequence (bypasses agent).

        This is a convenience method for quick predictions without
        going through the full agent workflow.

        Args:
            sequence: DNA sequence to predict
            cargo_seq: Optional cargo sequence

        Returns:
            Prediction results dict
        """
        return handle_tool_call("decima_predict", {
            "sequence": sequence,
            "cargo_seq": cargo_seq,
        })

    def optimize(
        self,
        start_sequence: str,
        target_celltype: str,
        timepoint: str = "16hpf",
        max_iterations: int = 50,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Directly optimize a sequence (bypasses agent).

        This is a convenience method for running optimization without
        going through the full agent workflow.

        Args:
            start_sequence: Starting DNA sequence
            target_celltype: Target cell type
            timepoint: Developmental timepoint
            max_iterations: Maximum optimization rounds
            **kwargs: Additional arguments passed to decima_optimize

        Returns:
            Optimization results dict
        """
        return handle_tool_call("decima_optimize", {
            "start_sequence": start_sequence,
            "target_celltype": target_celltype,
            "timepoint": timepoint,
            "max_iterations": max_iterations,
            **kwargs,
        })

    def list_celltypes(self, timepoint: str = "16hpf") -> List[str]:
        """
        List available cell types at a timepoint.

        Args:
            timepoint: Developmental timepoint

        Returns:
            List of cell type names
        """
        result = handle_tool_call("decima_list_celltypes", {"timepoint": timepoint})
        return result.get("celltypes", [])

    @property
    def available_tools(self) -> List[str]:
        """Get list of available tool names."""
        return self._available_tools

    @property
    def system_prompt(self) -> str:
        """Get the current system prompt."""
        return self._system_prompt
