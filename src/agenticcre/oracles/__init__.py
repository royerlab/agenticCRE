"""External sequence-to-function oracle adapters.

This package is intentionally isolated from the zebrafish AgenticCRE
orchestration hotspots. Mammalian adapters live here and are imported only by
mammalian-specific SDK/MCP wrappers.
"""

from agenticcre.oracles.mammalian_decima import (
    DEFAULT_DECIMA_FILENAME,
    DEFAULT_DECIMA_REPO_ID,
    DecimaEnvUnavailable,
    DecimaWorkerError,
    MammalianDecimaLoader,
    decima_env_name,
    decima_importable,
)

__all__ = [
    "DEFAULT_DECIMA_FILENAME",
    "DEFAULT_DECIMA_REPO_ID",
    "DecimaEnvUnavailable",
    "DecimaWorkerError",
    "MammalianDecimaLoader",
    "decima_env_name",
    "decima_importable",
]
