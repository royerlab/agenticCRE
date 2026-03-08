"""
AgenticCRE - Agentic toolkit for cis-regulatory element design.

Primary entry point:
    from agenticcre.agent import AgenticCREAgent

    result = await AgenticCREAgent.run("Design muscle enhancer at 16hpf")

Legacy entry point (still works):
    from agenticcre.sdk.client import AgenticCREClient

    client = AgenticCREClient(organism="zebrafish")
    result = client.design("Design muscle enhancer at 16hpf")
"""


def __getattr__(name):
    """Lazy imports to avoid heavy dependency chains at import time."""
    if name == "AgenticCREAgent":
        from agenticcre.agent import AgenticCREAgent
        return AgenticCREAgent
    elif name == "AgenticCREClient":
        from agenticcre.sdk.client import AgenticCREClient
        return AgenticCREClient
    elif name == "DesignResult":
        from agenticcre.sdk.result import DesignResult
        return DesignResult
    elif name == "ReasoningTrace":
        from agenticcre.sdk.result import ReasoningTrace
        return ReasoningTrace
    raise AttributeError(f"module 'agenticcre' has no attribute {name!r}")


__all__ = [
    "AgenticCREAgent",
    "AgenticCREClient",
    "DesignResult",
    "ReasoningTrace",
]
