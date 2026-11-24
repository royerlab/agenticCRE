import asyncio,json
from datetime import datetime
from unittest.mock import patch
from agenticcre.mcp import optimization_server as s
class Clock:
    @staticmethod
    def now(): return datetime(2026,9,30,12,0,0)
async def fake(*args): return {"best_sequence":"ACGT","best_score":1}
async def main():
    with patch.object(s,"datetime",Clock),patch.object(s,"execute_with_slurm",fake):
        p={"target_celltype":"myotome","seeds":[{}]}
        a=json.loads((await s.decima_optimize_seeds_mcp.handler(p))["content"][0]["text"])
        b=json.loads((await s.decima_optimize_seeds_mcp.handler(p))["content"][0]["text"])
        print(a["run_id"],b["run_id"],a["csv_paths"]==b["csv_paths"])
        for x in (a,b): await s.decima_optimize_seeds_wait_mcp.handler({"run_id":x["run_id"]})
asyncio.run(main())
