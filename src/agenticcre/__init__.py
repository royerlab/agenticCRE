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

from importlib.metadata import PackageNotFoundError, version as _installed_version

try:
    __version__ = _installed_version("agenticcre")
except PackageNotFoundError:  # pragma: no cover - checkout that was never installed
    # Only reached when importing from a source tree with no installed
    # distribution to read metadata from. Keep in step with [project].version
    # in pyproject.toml; tests/unit/test_package_version.py asserts they agree.
    __version__ = "0.1.0b1"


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
    "__version__",
    "AgenticCREAgent",
    "AgenticCREClient",
    "DesignResult",
    "ReasoningTrace",
]
