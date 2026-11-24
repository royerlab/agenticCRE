import asyncio
from agenticcre.mcp.analysis_server import compare_to_literature_mcp
asyncio.run(compare_to_literature_mcp.handler({
    "tf_list":["MYOD1"], "target_celltype":"myotome"}))
