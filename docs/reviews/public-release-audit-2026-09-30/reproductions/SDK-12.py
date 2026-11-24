import asyncio,json
from agenticcre.mcp import optimization_server as s
async def main():
    t=asyncio.create_task(asyncio.sleep(0))
    t.cancel()
    s._pending_seed_tasks["r"]=[t]
    s._pending_seed_meta["r"]={"csv_paths":["never-written.csv"],"n_seeds":1}
    x=await s.decima_optimize_seeds_wait_mcp.handler({"run_id":"r"})
    print(json.loads(x["content"][0]["text"]))
asyncio.run(main())
