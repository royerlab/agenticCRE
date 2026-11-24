import asyncio
from agenticcre.mcp.discovery_server import atlas_download_mcp
asyncio.run(atlas_download_mcp.handler({
    "atlas_name":"zebrahub","target_dir":"/tmp/agenticcre-audit-download"}))
