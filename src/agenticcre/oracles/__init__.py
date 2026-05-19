"""External sequence-to-function oracle adapters.

This package is intentionally isolated from the zebrafish AgenticCRE
orchestration hotspots. Mammalian adapters live here and are imported only by
mammalian-specific SDK/MCP wrappers.
"""

from agenticcre.oracles.mammalian_decima import (
    DecimaEnvUnavailable,
    MammalianDecimaLoader,
)

__all__ = ["DecimaEnvUnavailable", "MammalianDecimaLoader"]
