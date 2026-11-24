import asyncio
from unittest.mock import patch
from agenticcre.mcp import prediction_server as ps
async def main():
    with patch.dict('os.environ',{'AGENTICCRE_EXECUTION_MODE':'slurm'}), patch('agenticcre.sdk.tools.grelu_tools.grelu_predict',return_value={'sentinel':'LOCAL'}) as local, patch('agenticcre.mcp.slurm_wrapper.execute_with_slurm') as routed:
        print(await ps.grelu_predict_mcp.handler({'sequence':'AAAA'}))
        print('local',local.called,'router',routed.called)  # True,False
asyncio.run(main())

