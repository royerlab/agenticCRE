import asyncio
from unittest.mock import patch,AsyncMock
from agenticcre.mcp import mammalian_server as ms
async def main():
    with patch.dict('os.environ',{'AGENTICCRE_MAX_OPT_ITERS':'1'}),patch('agenticcre.mcp.mammalian_server.execute_with_slurm',new=AsyncMock(return_value={})) as execute:
        await ms.mammalian_optimize_mcp.handler({'target_celltype':'target','model':'mpra-gosai','max_iterations':100})
        print(execute.call_args.args[1]['max_iterations'])  # 100, expected <=1
asyncio.run(main())

