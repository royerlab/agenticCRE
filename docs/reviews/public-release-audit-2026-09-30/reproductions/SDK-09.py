import asyncio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from agenticcre.mcp.server_runner import get_stdio_mcp_configs
async def main():
    c=get_stdio_mcp_configs()["optimization"]
    async with stdio_client(StdioServerParameters(command=c["command"],args=c["args"],env=c["env"])) as (r,w):
        async with ClientSession(r,w) as s:
            await s.initialize()
            x=await s.call_tool("decima_optimize_seeds_wait",{"run_id":"missing-run"})
            print(x.isError,x.content)
asyncio.run(main())
