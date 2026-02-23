"""
Type definitions for the LLM backend abstraction layer.

This module provides unified types that normalize responses across different
LLM providers (Claude, OpenAI, Ollama, etc.) into a common format.

Usage:
    from agenticcre.llm.types import LLMResponse, TextBlock, ToolUseBlock

    response = backend.chat(messages=[...])
    print(response.text)  # All text content
    for tool_call in response.tool_calls:
        print(f"Tool: {tool_call.name}")
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union
from enum import Enum


class ContentBlockType(str, Enum):
    """Type of content block in a response."""
    TEXT = "text"
    TOOL_USE = "tool_use"


@dataclass
class TextBlock:
    """
    Text content from the model.

    Attributes:
        type: Always ContentBlockType.TEXT
        text: The text content
    """
    text: str = ""
    type: ContentBlockType = field(default=ContentBlockType.TEXT, repr=False)


@dataclass
class ToolUseBlock:
    """
    Tool call request from the model.

    Attributes:
        type: Always ContentBlockType.TOOL_USE
        id: Unique identifier for this tool call (used for tool_result)
        name: Name of the tool to call
        input: Arguments to pass to the tool
    """
    id: str = ""
    name: str = ""
    input: Dict[str, Any] = field(default_factory=dict)
    type: ContentBlockType = field(default=ContentBlockType.TOOL_USE, repr=False)


# Union type for content blocks
ContentBlock = Union[TextBlock, ToolUseBlock]


@dataclass
class TokenUsage:
    """
    Token usage statistics.

    Attributes:
        input_tokens: Number of tokens in the input/prompt
        output_tokens: Number of tokens in the output/completion
    """
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        """Total tokens used (input + output)."""
        return self.input_tokens + self.output_tokens


@dataclass
class LLMResponse:
    """
    Unified response format across all LLM backends.

    This normalizes responses from different providers (Claude, OpenAI, Ollama)
    into a common format that the rest of AgenticCRE can consume without
    knowing which backend was used.

    Attributes:
        content: List of content blocks (text and/or tool_use)
        stop_reason: Why generation stopped (end_turn, tool_use, max_tokens, stop_sequence)
        usage: Token usage statistics
        model: Model identifier that generated this response
        raw_response: Original response object for debugging (provider-specific)

    Example:
        response = backend.chat(messages=[...])

        # Get all text
        print(response.text)

        # Check for tool calls
        if response.has_tool_calls:
            for tool in response.tool_calls:
                result = execute_tool(tool.name, tool.input)
    """
    content: List[ContentBlock] = field(default_factory=list)
    stop_reason: str = "end_turn"
    usage: TokenUsage = field(default_factory=TokenUsage)
    model: str = ""
    raw_response: Optional[Any] = field(default=None, repr=False)

    @property
    def text(self) -> str:
        """
        Extract all text content as a single string.

        Returns:
            Concatenated text from all TextBlock content blocks
        """
        return "".join(
            block.text for block in self.content
            if isinstance(block, TextBlock)
        )

    @property
    def tool_calls(self) -> List[ToolUseBlock]:
        """
        Extract all tool use blocks.

        Returns:
            List of ToolUseBlock objects
        """
        return [
            block for block in self.content
            if isinstance(block, ToolUseBlock)
        ]

    @property
    def has_tool_calls(self) -> bool:
        """Check if response contains tool calls."""
        return len(self.tool_calls) > 0

    @property
    def first_tool_call(self) -> Optional[ToolUseBlock]:
        """Get the first tool call, if any."""
        calls = self.tool_calls
        return calls[0] if calls else None


@dataclass
class ToolDefinition:
    """
    Unified tool definition format.

    Backends are responsible for converting this to their native format
    (Claude's input_schema, OpenAI's function parameters, etc.).

    Attributes:
        name: Tool identifier (e.g., "decima_predict")
        description: Human-readable description of what the tool does
        parameters: JSON Schema defining the tool's parameters

    Example:
        tool = ToolDefinition(
            name="calculate",
            description="Perform arithmetic calculations",
            parameters={
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "Math expression to evaluate"
                    }
                },
                "required": ["expression"]
            }
        )
    """
    name: str
    description: str
    parameters: Dict[str, Any] = field(default_factory=dict)

    def to_claude_format(self) -> Dict[str, Any]:
        """Convert to Claude/Anthropic tool format."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.parameters,
        }

    def to_openai_format(self) -> Dict[str, Any]:
        """Convert to OpenAI function calling format."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    @classmethod
    def from_claude_format(cls, tool_dict: Dict[str, Any]) -> "ToolDefinition":
        """Create from Claude/Anthropic tool format."""
        return cls(
            name=tool_dict["name"],
            description=tool_dict.get("description", ""),
            parameters=tool_dict.get("input_schema", {}),
        )

    @classmethod
    def from_openai_format(cls, tool_dict: Dict[str, Any]) -> "ToolDefinition":
        """Create from OpenAI function calling format."""
        func = tool_dict.get("function", tool_dict)
        return cls(
            name=func["name"],
            description=func.get("description", ""),
            parameters=func.get("parameters", {}),
        )


@dataclass
class Message:
    """
    A single message in a conversation.

    This provides a structured alternative to using dicts.

    Attributes:
        role: Message role (user, assistant, system, tool)
        content: Message content (string or list of content blocks)
        tool_call_id: For tool role, the ID of the tool call being responded to
        name: For tool role, the name of the tool
    """
    role: str
    content: Union[str, List[ContentBlock]]
    tool_call_id: Optional[str] = None
    name: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict format for API calls."""
        result: Dict[str, Any] = {"role": self.role}

        if isinstance(self.content, str):
            result["content"] = self.content
        else:
            # Convert content blocks to dicts
            result["content"] = [
                {"type": block.type.value, **{k: v for k, v in block.__dict__.items() if k != "type"}}
                for block in self.content
            ]

        if self.tool_call_id:
            result["tool_call_id"] = self.tool_call_id
        if self.name:
            result["name"] = self.name

        return result
